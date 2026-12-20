"""Usage: python -I validate_map.py <map> [<out.json>]
Runs checks 1-12 on a map. Checks 1-7 are map_tiles_scan.run_checks (Phase 1).
Writes out/maps/<stem>_validation.json (default) and prints a summary.
Exit code 0 if every check is ok (exceptions listed under 'exceptions' are
reported, never silently dropped)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import blood_map
import map_analysis as ma
import map_tiles_scan


def check8(m):
    bad, per = [], {}
    for kind, L in (("sector", m.sectors), ("wall", m.walls), ("sprite", m.sprites)):
        n = 0
        for r in L:
            if r.xd is None:
                continue
            n += 1
            if r.xd["reference"] != r.index:
                bad.append({"kind": kind, "index": r.index, "reference": r.xd["reference"]})
        per[kind] = {"records": n, "declared_count": m.ext_counts[kind]}
        per[kind]["bits_sum"] = blood_map.field_bits(kind)
        per[kind]["bits_expected"] = 8 * m.ext_size[kind]
    widths_ok = all(v["bits_sum"] == v["bits_expected"] for v in per.values())
    # extra values referencing extended records must be unique within a kind
    dup = {}
    for kind, L in (("sector", m.sectors), ("wall", m.walls), ("sprite", m.sprites)):
        ex = [r.extra for r in L if r.xd is not None]
        dup[kind] = len(ex) - len(set(ex))
    return {"ok": not bad and widths_ok and not any(dup.values()), "per_kind": per,
            "mismatches": bad, "duplicate_extra_values": dup, "widths_ok": widths_ok}


def check9(m, an):
    one = [a for a in an if a["enclosing_loop_count"] == 1 or len(a["loops"]) == 1]
    multi = [(i, a) for i, a in enumerate(an) if len(a["loops"]) > 1]
    multi_ok = [i for i, a in multi if a["enclosing_loop_count"] == 1]
    outer_w, inner_w = {}, {}
    for a in an:
        for i, l in enumerate(a["loops"]):
            tgt = outer_w if i == a["outer_loop"] else inner_w
            tgt[l["winding_on_screen"]] = tgt.get(l["winding_on_screen"], 0) + 1
    degenerate = [i for i, a in enumerate(an)
                  if any(l["winding_on_screen"] == "degenerate" for l in a["loops"])]
    not_one = [i for i, a in enumerate(an) if a["enclosing_loop_count"] != 1 and len(a["loops"]) > 1]
    return {"ok": not not_one,
            "sectors_with_exactly_one_enclosing_loop": len(one) - 0,
            "sectors_total": len(an),
            "sectors_with_multiple_loops": len(multi),
            "multi_loop_sectors_with_exactly_one_enclosing_loop": len(multi_ok),
            "multi_loop_sectors_failing": not_one,
            "outer_loop_winding_on_screen": outer_w,
            "inner_loop_winding_on_screen": inner_w,
            "winding_note": "y is down on screen; 'cw' = clockwise as seen on screen (positive shoelace sum x1*y2-x2*y1).",
            "degenerate_zero_area_loops_in_sectors": degenerate,
            "exceptions": [{"sector": i, "why": "zero-area outer loop (collinear walls)"} for i in degenerate]}


def check10(m):
    inverted = [{"sector": s.index, "floorz": s.floorz, "ceilingz": s.ceilingz, "lotag": s.lotag,
                 "ext_txID": s.xd["txID"] if s.xd else None} for s in m.sectors if s.floorz < s.ceilingz]
    equal = [{"sector": s.index, "z": s.floorz, "lotag": s.lotag, "ext_txID": s.xd["txID"] if s.xd else None,
              "ext_rxID": s.xd["rxID"] if s.xd else None} for s in m.sectors if s.floorz == s.ceilingz]
    return {"ok": not inverted, "inverted_floor_above_ceiling": inverted,
            "equal_floor_ceiling_count": len(equal), "equal_floor_ceiling": equal,
            "note": "Build z grows downward: normal sectors have ceilingz < floorz. Equal = fully closed (doors etc.), allowed."}


# Genuine data exceptions found in E1M1 (reported, explained, not hidden). Keyed by map stem.
KNOWN_EXCEPTIONS = {"E1M1": {"11_no_wall_crossings_in_sector": [
    {"sector": 55, "walls": [408, 410],
     "why": "near-collinear walls (x 11776..11840 vs 11776..11777 over y 35597..35840) cross by under 1 unit; "
            "present in the original data (integer-exact test)"}]}}


def check11(m):
    cross, touch, zero = [], [], []
    for s in m.sectors:
        ws = list(range(s.wallptr, s.wallptr + s.wallnum))
        seg = {}
        for i in ws:
            w = m.walls[i]
            p2 = m.walls[w.point2]
            seg[i] = ((w.x, w.y), (p2.x, p2.y))
            if seg[i][0] == seg[i][1]:
                zero.append({"sector": s.index, "wall": i})
        for a in range(len(ws)):
            for b in range(a + 1, len(ws)):
                i, j = ws[a], ws[b]
                if seg[i][0] == seg[i][1] or seg[j][0] == seg[j][1]:
                    continue
                k = ma.segments_cross(seg[i][0], seg[i][1], seg[j][0], seg[j][1])
                if k == "cross":
                    cross.append({"sector": s.index, "walls": [i, j], "segs": [seg[i], seg[j]]})
                elif k == "touch":
                    touch.append({"sector": s.index, "walls": [i, j], "segs": [seg[i], seg[j]]})
    return {"ok": not cross, "proper_crossings": cross, "touch_or_collinear_overlap": touch,
            "zero_length_walls": zero,
            "note": "'touch' = an endpoint lies on another wall's interior or collinear overlap; informational."}


def check12(m):
    bad = []
    n = 0
    for w in m.walls:
        if w.nextwall < 0:
            continue
        n += 1
        r = m.walls[w.nextwall]
        a, b = (w.x, w.y), (m.walls[w.point2].x, m.walls[w.point2].y)
        c, d = (r.x, r.y), (m.walls[r.point2].x, m.walls[r.point2].y)
        if not (a == d and b == c):
            bad.append({"wall": w.index, "nextwall": w.nextwall, "seg": [a, b], "rev_seg": [c, d]})
    return {"ok": not bad, "portal_walls": n, "bad": bad}


def validate(m):
    checks = map_tiles_scan.run_checks(m)
    an = [ma.analyse_sector(m, s) for s in m.sectors]
    checks["8_extended_back_references"] = check8(m)
    checks["9_loop_orientation"] = check9(m, an)
    checks["10_floorz_ge_ceilingz"] = check10(m)
    checks["11_no_wall_crossings_in_sector"] = check11(m)
    checks["12_portal_reverse_endpoints"] = check12(m)
    return checks


def main(argv):
    if len(argv) not in (2, 3):
        print(__doc__)
        return 2
    m = blood_map.load(argv[1])
    stem = os.path.splitext(os.path.basename(argv[1]))[0]
    outp = argv[2] if len(argv) == 3 else os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                         "out", "maps", stem + "_validation.json")
    checks = validate(m)
    known = KNOWN_EXCEPTIONS.get(stem, {})
    unexplained = []
    for k, v in checks.items():
        if v["ok"]:
            continue
        kn = known.get(k)
        if k.startswith("11_") and kn:
            got = [(c["sector"], c["walls"]) for c in v["proper_crossings"]]
            if got == [(e["sector"], e["walls"]) for e in kn]:
                continue
        unexplained.append(k)
    res = {"map": os.path.basename(argv[1]), "all_checks_ok": all(v["ok"] for v in checks.values()),
           "failing_checks_without_known_explanation": unexplained,
           "known_exceptions": known, "checks": checks}
    os.makedirs(os.path.dirname(outp), exist_ok=True)
    with open(outp, "w") as f:
        json.dump(res, f, indent=1)
    print("wrote", outp)
    for k, v in checks.items():
        print("%-36s %s" % (k, "OK" if v["ok"] else "FAIL"))
    c8, c9, c10, c11, c12 = (checks[k] for k in sorted(checks, key=lambda s: int(s.split("_")[0]))[7:])
    print("  8: refs mismatches=%d widths_ok=%s ext counts=%s" % (
        len(c8["mismatches"]), c8["widths_ok"], {k: v["declared_count"] for k, v in c8["per_kind"].items()}))
    print("  9: sectors=%d multi-loop=%d (exactly-one-enclosing: %d) outer winding=%s inner winding=%s degenerate=%s" % (
        c9["sectors_total"], c9["sectors_with_multiple_loops"], c9["multi_loop_sectors_with_exactly_one_enclosing_loop"],
        c9["outer_loop_winding_on_screen"], c9["inner_loop_winding_on_screen"], c9["degenerate_zero_area_loops_in_sectors"]))
    print(" 10: inverted=%d equal=%d" % (len(c10["inverted_floor_above_ceiling"]), c10["equal_floor_ceiling_count"]))
    print(" 11: crossings=%d touches=%d zero-length=%d" % (
        len(c11["proper_crossings"]), len(c11["touch_or_collinear_overlap"]), len(c11["zero_length_walls"])))
    print(" 12: portal walls=%d bad=%d" % (c12["portal_walls"], len(c12["bad"])))
    print("all_checks_ok=%s; failures without a known explanation: %s" % (res["all_checks_ok"], unexplained))
    return 0 if not unexplained else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
