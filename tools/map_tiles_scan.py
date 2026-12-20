"""Usage: python -I map_tiles_scan.py <map> <manifest.json> <out_dir>
Writes <out_dir>/maps/E1M1_tiles.json and <out_dir>/contact_sheets/E1M1_tiles.png
(file stem comes from the map name)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import blood_map


def point_in_sector(m, sec, px, py):
    """Even-odd crossing test over all wall loops of the sector."""
    inside = False
    for w in m.walls[sec.wallptr:sec.wallptr + sec.wallnum]:
        x1, y1 = w.x, w.y
        w2 = m.walls[w.point2]
        x2, y2 = w2.x, w2.y
        if (y1 > py) != (y2 > py):
            xc = x1 + (py - y1) * (x2 - x1) / (y2 - y1)
            if px < xc:
                inside = not inside
    return inside


def run_checks(m):
    h = m.header
    S, W, P = m.sectors, m.walls, m.sprites
    c = {}
    c["1_consumed_exactly_to_crc"] = {"ok": m.end_pos == m.size - 4, "end_pos": m.end_pos,
                                      "crc_offset": m.size - 4,
                                      "crc_matches": m.stored_crc == m.computed_crc}
    run, bad = 0, []
    for s in S:
        if s.wallptr != run:
            bad.append(s.index)
        run += s.wallnum
    c["2_wallptr_running_sum"] = {"ok": not bad and run == h["numwalls"], "total_wallnum": run,
                                  "numwalls": h["numwalls"], "bad_sectors": bad[:20]}
    owner = [None] * len(W)
    for s in S:
        for i in range(s.wallptr, s.wallptr + s.wallnum):
            if 0 <= i < len(W):
                owner[i] = s.index
    bad, unclosed = [], []
    for s in S:
        lo, hi = s.wallptr, s.wallptr + s.wallnum
        for i in range(lo, hi):
            if not lo <= W[i].point2 < hi:
                bad.append(i)
        # loops close: follow point2 from each wall, must return within wallnum steps
        for i in range(lo, hi):
            j, n = W[i].point2, 1
            while j != i and n <= s.wallnum and lo <= j < hi:
                j = W[j].point2
                n += 1
            if j != i:
                unclosed.append(i)
    c["3_point2_in_sector_and_loops_close"] = {"ok": not bad and not unclosed,
                                               "bad_point2": bad[:20], "unclosed": unclosed[:20]}
    bad = []
    for w in W:
        if w.nextwall >= 0:
            if not (w.nextwall < len(W) and W[w.nextwall].nextwall == w.index
                    and owner[w.nextwall] == w.nextsector):
                bad.append(w.index)
        elif w.nextsector != -1:
            bad.append(w.index)
    c["4_nextwall_symmetry"] = {"ok": not bad, "bad_walls": bad[:20], "bad_count": len(bad),
                                "portal_walls": sum(1 for w in W if w.nextwall >= 0)}
    c["5_start_in_sector"] = {"ok": point_in_sector(m, S[h["sect"]], h["x"], h["y"]),
                              "sect": h["sect"], "x": h["x"], "y": h["y"]}
    exc = [{"sprite": p.index, "sectnum": p.sectnum, "statnum": p.statnum}
           for p in P if not 0 <= p.sectnum < h["numsectors"]]
    c["6_sprite_sectnum_in_range"] = {"ok": not exc, "exceptions": exc[:50], "exception_count": len(exc)}
    bad = []
    for s in S:
        for f in ("ceilingpicnum", "floorpicnum"):
            if not 0 <= getattr(s, f) <= 4095:
                bad.append(("sector", s.index, f, getattr(s, f)))
    for w in W:
        for f in ("picnum", "overpicnum"):
            if not 0 <= getattr(w, f) <= 4095:
                bad.append(("wall", w.index, f, getattr(w, f)))
    for p in P:
        if not 0 <= p.picnum <= 4095:
            bad.append(("sprite", p.index, "picnum", p.picnum))
    c["7_picnums_0_4095"] = {"ok": not bad, "bad": bad[:20], "bad_count": len(bad)}
    return c


def used_tiles(m):
    roles = {"floor": {}, "ceiling": {}, "wall_picnum": {}, "wall_overpicnum_all": {},
             "wall_overpicnum_portal_or_cstat10": {}, "sprite": {}}

    def add(role, t):
        roles[role][t] = roles[role].get(t, 0) + 1
    for s in m.sectors:
        add("floor", s.floorpicnum)
        add("ceiling", s.ceilingpicnum)
    for w in m.walls:
        add("wall_picnum", w.picnum)
        add("wall_overpicnum_all", w.overpicnum)
        if w.nextwall >= 0 or w.cstat & 0x10:
            add("wall_overpicnum_portal_or_cstat10", w.overpicnum)
    for p in m.sprites:
        add("sprite", p.picnum)
    return roles


def direct_set(roles):
    s = set(roles["floor"]) | set(roles["ceiling"]) | set(roles["wall_picnum"]) | set(roles["sprite"])
    s |= set(roles["wall_overpicnum_portal_or_cstat10"])
    return s


def contact_sheet(ids, man, out_dir, path):
    from PIL import Image, ImageDraw
    CW, CH, T = 72, 84, 64
    ids = sorted(ids)
    cols = 16
    rows = (len(ids) + cols - 1) // cols
    checker = Image.new("RGB", (T, T))
    d = ImageDraw.Draw(checker)
    for y in range(0, T, 8):
        for x in range(0, T, 8):
            c = (150, 150, 150) if (x // 8 + y // 8) % 2 else (105, 105, 105)
            d.rectangle((x, y, x + 7, y + 7), fill=c)
    sheet = Image.new("RGB", (cols * CW, max(1, rows) * CH), (30, 30, 30))
    dr = ImageDraw.Draw(sheet)
    for k, tid in enumerate(ids):
        t = man["tiles"][str(tid)]
        cx, cy = (k % cols) * CW, (k // cols) * CH
        cell = checker.copy()
        if t["png"]:
            im = Image.open(os.path.join(out_dir, t["png"])).convert("RGBA")
            w, h = im.size
            if max(w, h) <= T:
                sc = T // max(w, h)
                nw, nh = w * sc, h * sc
            else:
                r = T / max(w, h)
                nw, nh = max(1, round(w * r)), max(1, round(h * r))
            im = im.resize((nw, nh), Image.NEAREST)
            cell.paste(im, ((T - nw) // 2, (T - nh) // 2), im)
        else:
            ImageDraw.Draw(cell).text((26, 26), "-", fill=(255, 255, 255))
        sheet.paste(cell, (cx + (CW - T) // 2, cy + 2))
        dr.text((cx + 14, cy + 70), "%d" % tid, fill=(255, 255, 0))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    sheet.save(path)


def scan(map_path, manifest_path, out_dir):
    m = blood_map.load(map_path)
    man = json.load(open(manifest_path))
    h = m.header
    checks = run_checks(m)
    roles = used_tiles(m)
    direct = direct_set(roles)
    all_vals = set()
    for r in roles.values():
        all_vals |= set(r)
    tiles = {}
    for t in sorted(all_vals):
        e = man["tiles"].get(str(t))
        tiles[str(t)] = {"present": e is not None,
                         "non_empty": bool(e and e["png"]),
                         "masked": bool(e and e["masked"]),
                         "directly_used": t in direct,
                         "roles": [r for r in roles if t in roles[r]]}
    anim = []
    for t in sorted(direct):
        e = man["tiles"].get(str(t))
        if e and e["picanm"]["anim_frames"] > 0:
            n, ty = e["picanm"]["anim_frames"], e["picanm"]["anim_type"]
            if ty == 3:
                ids = list(range(t - n, t))
            else:
                ids = list(range(t + 1, t + n + 1))
            anim.append({"tile": t, "anim_frames": n, "anim_type": ty, "implied_ids": ids,
                         "implied_missing_from_manifest": [i for i in ids if str(i) not in man["tiles"]]})
    res = {
        "source": {"map": os.path.basename(map_path), "bytes": m.size, "version": hex(m.version)},
        "header": h,
        "header2": {"ext_record_sizes": m.ext_size, "copyright_text": m.header2_raw[:0x40].rstrip(b"\0").decode("latin1")},
        "counts": {"sectors": len(m.sectors), "walls": len(m.walls), "sprites": len(m.sprites)},
        "extended_records": {"counts": m.ext_counts, "bytes": m.ext_bytes,
                             "total_ext_bytes": sum(m.ext_bytes.values())},
        "byte_accounting": {"magic_version": 6, "header": 37, "header2": 128,
                            "sky_table": 2 * (1 << h["pskybits"]),
                            "sectors": 40 * len(m.sectors), "walls": 32 * len(m.walls),
                            "sprites": 44 * len(m.sprites),
                            "extended": sum(m.ext_bytes.values()), "crc": 4,
                            "sum": 6 + 37 + 128 + 2 * (1 << h["pskybits"]) + 40 * len(m.sectors)
                            + 32 * len(m.walls) + 44 * len(m.sprites) + sum(m.ext_bytes.values()) + 4,
                            "file_size": m.size},
        "checks": checks,
        "all_checks_ok": all(v["ok"] for v in checks.values()),
        "used_tiles": {
            "per_role_unique": {r: len(v) for r, v in roles.items()},
            "per_role_counts": {r: {str(k): c for k, c in sorted(v.items())} for r, v in roles.items()},
            "directly_used_ids": sorted(direct),
            "directly_used_count": len(direct),
            "note": "directly used = floor, ceiling, wall picnum, sprite picnum, and wall overpicnum on portal walls or cstat&0x10 walls. wall_overpicnum_all also lists values on solid walls (usually 0, unused).",
            "all_values_incl_unused_overpicnum": sorted(all_vals),
            "tiles": tiles,
            "directly_used_empty": [t for t in sorted(direct) if not tiles[str(t)]["non_empty"]],
            "directly_used_missing": [t for t in sorted(direct) if not tiles[str(t)]["present"]],
        },
        "animation_candidates": {"label": "picanm decoding unverified for Blood", "candidates": anim,
                                 "count": len(anim)},
    }
    stem = os.path.splitext(os.path.basename(map_path))[0]
    os.makedirs(os.path.join(out_dir, "maps"), exist_ok=True)
    jp = os.path.join(out_dir, "maps", stem + "_tiles.json")
    json.dump(res, open(jp, "w"), indent=1)
    cp = os.path.join(out_dir, "contact_sheets", stem + "_tiles.png")
    contact_sheet(direct, man, out_dir, cp)
    return res, jp, cp


def main(argv):
    if len(argv) != 4:
        print(__doc__)
        return 2
    res, jp, cp = scan(argv[1], argv[2], argv[3])
    print("wrote", jp)
    print("wrote", cp)
    for k, v in res["checks"].items():
        print(k, "OK" if v["ok"] else "FAIL")
    print("directly used:", res["used_tiles"]["directly_used_count"],
          "empty:", res["used_tiles"]["directly_used_empty"],
          "missing:", res["used_tiles"]["directly_used_missing"],
          "anim candidates:", res["animation_candidates"]["count"])
    return 0 if res["all_checks_ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
