"""Usage: python -I export_map_json.py <map> <out.json>
Writes the fully parsed level (header, header2, sky, sectors, walls, sprites incl. decoded
extended records, loops, areas) as JSON."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import blood_map
import map_analysis as ma

NOTES = [
    "Extended-record field order and widths come from NBlood db.cpp dbLoadMap (reference), "
    "not from the bytes. The bytes confirm them only indirectly: the summed widths equal "
    "8*record size exactly (sector 480, wall 192, sprite 448 bits; sprite includes the final "
    "skipped 32 bits) and every reference field equals its owner index.",
    "Sector extended order of Underwater/Depth vs panVel/panAngle cannot be distinguished by "
    "E1M1 data: Underwater, Depth, panAngle and windVel are zero in all 101 XSECTORs.",
    "Fields marked unused*/skipped32 are zero in every E1M1 record (consistent, not proof of meaning).",
    "'busy' equals state<<16 in every record (NBlood recomputes it at load).",
    "Blood names: sector/wall/sprite lotag=type; sector/wall hitag=hitag, sprite hitag=flags; "
    "sprite xvel slot=index, zvel slot=inittype; sector filler slot=fogpal, sprite filler slot=blend "
    "(from the NBlood endian-swap block in dbLoadMap). Meanings of type values are NOT decoded here.",
    "Sector floorz/ceilingz are Build z units (y-down convention: larger z is lower). No slope "
    "(heinum) interpretation is applied here.",
    "Loops: found by following point2 from the lowest unvisited wall index; outer loop is the loop "
    "that encloses all others (see outer_how). Area = outer minus holes, in map units squared.",
    "Sprite angle 0..2047: 0 = +x, increasing toward +y (clockwise on screen with y down); confirmed "
    "from NBlood build.cpp movement code (x += cos(ang), y += sin(ang)), not from the bytes.",
    "Meaning of cstat bits, picanm, and animation are not decoded here.",
]


def build(m, source_name):
    owner = ma.wall_owner(m)
    h = m.header
    out = {
        "source": {"file": source_name, "bytes": m.size, "version": hex(m.version),
                   "crc_stored": m.stored_crc, "crc_matches": m.stored_crc == m.computed_crc},
        "header": dict(h),
        "header2": {"raw_hex": m.header2_raw.hex(),
                    "ext_record_sizes": dict(m.ext_size),
                    "copyright_text": m.header2_raw[:0x40].rstrip(b"\0").decode("latin1")},
        "sky_offsets": list(m.sky_offsets),
        "counts": {"sectors": len(m.sectors), "walls": len(m.walls), "sprites": len(m.sprites),
                   "xsectors": m.ext_counts["sector"], "xwalls": m.ext_counts["wall"],
                   "xsprites": m.ext_counts["sprite"]},
        "ext_field_bits": {k: blood_map.field_bits(k) for k in blood_map.EXT_FIELDS},
        "start": {"x": h["x"], "y": h["y"], "z": h["z"], "ang": h["ang"], "sector": h["sect"]},
    }
    sectors, loop_of_wall = [], {}
    for s in m.sectors:
        an = ma.analyse_sector(m, s)
        d = s.asdict()
        d["index"] = s.index
        d["blood"] = {al: d[b] for b, al in blood_map.BLOOD_ALIASES["sector"].items()}
        d["blood"]["flags"] = d["hitag"]
        d["ext"] = s.xd
        d["loops"] = [l["walls"] for l in an["loops"]]
        d["loop_info"] = [{k: v for k, v in l.items() if k != "walls"} for l in an["loops"]]
        d["outer_loop"] = an["outer_loop"]
        d["outer_how"] = an["outer_how"]
        d["area"] = an["area"]
        d["bbox"] = an["bbox"]
        for li, l in enumerate(an["loops"]):
            for w in l["walls"]:
                loop_of_wall[w] = li
        sectors.append(d)
    walls = []
    for w in m.walls:
        d = w.asdict()
        d["index"] = w.index
        d["sector"] = owner[w.index]
        d["loop"] = loop_of_wall.get(w.index)
        d["is_portal"] = w.nextwall >= 0
        d["blood"] = {al: d[b] for b, al in blood_map.BLOOD_ALIASES["wall"].items()}
        d["ext"] = w.xd
        walls.append(d)
    sprites = []
    for p in m.sprites:
        d = p.asdict()
        d["index"] = p.index
        d["blood"] = {al: d[b] for b, al in blood_map.BLOOD_ALIASES["sprite"].items()}
        d["ext"] = p.xd
        sprites.append(d)
    out["sectors"], out["walls"], out["sprites"] = sectors, walls, sprites
    out["notes"] = NOTES
    return out


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return 2
    m = blood_map.load(argv[1])
    out = build(m, os.path.basename(argv[1]))
    os.makedirs(os.path.dirname(os.path.abspath(argv[2])), exist_ok=True)
    with open(argv[2], "w") as f:
        json.dump(out, f, indent=1)
    print("wrote", argv[2], os.path.getsize(argv[2]), "bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
