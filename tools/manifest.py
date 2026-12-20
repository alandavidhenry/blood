"""Usage: python -I manifest.py <install_dir> <out_dir>   (reads out_dir/tiles/_art_meta_all.json)"""
import collections, json, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image


def main(argv):
    inst, out = argv[1], argv[2]
    meta = json.load(open(os.path.join(out, "tiles", "_art_meta_all.json")))
    surf = open(os.path.join(inst, "SURFACE.DAT"), "rb").read()
    vox = open(os.path.join(inst, "VOXEL.DAT"), "rb").read()
    assert len(surf) == 4096 and len(vox) == 8192
    voxv = struct.unpack("<4096h", vox)
    tiles = {}
    for tid in range(4096):
        m = meta[str(tid)]
        if m["png"]:
            with Image.open(os.path.join(out, m["png"])) as im:
                assert im.size == (m["width"], m["height"]), tid
        tiles[str(tid)] = {
            "name": "tile_%05d" % tid, "name_source": "generated",
            "width": m["width"], "height": m["height"], "masked": m["masked"],
            "transparent_pixels": m["transparent_pixels"], "art_file": m["art_file"],
            "png": m["png"], "picanm_raw": m["picanm_raw"], "picanm": m["picanm"],
            "surface_raw": surf[tid], "voxel_raw": voxv[tid]}
    assert sorted(map(int, tiles)) == list(range(4096))
    empty = sum(1 for t in tiles.values() if t["png"] is None)
    masked = sum(1 for t in tiles.values() if t["masked"])
    sc = collections.Counter(surf)
    vc = collections.Counter(voxv)
    man = {"palette_source": "out/rff/BLOOD/BLOOD.PAL (CD has no PALETTE.DAT)",
           "palette_transparent_index": 255, "tile_count": 4096,
           "id_range": [0, 4095],
           "names_note": "no tile-name list found in BLOOD.RFF TXT or install docs; names generated",
           "surface_raw_note": "SURFACE.DAT 1 byte/tile; meaning unverified",
           "voxel_raw_note": "VOXEL.DAT int16 LE/tile; meaning unverified",
           "counts": {"empty": empty, "non_empty": 4096 - empty, "masked": masked},
           "surface_distribution": {str(k): v for k, v in sorted(sc.items())},
           "voxel_distribution": {"minus_one": vc[-1], "other": 4096 - vc[-1]},
           "tiles": tiles}
    json.dump(man, open(os.path.join(out, "manifest.json"), "w"), indent=1)
    print("empty", empty, "non_empty", 4096 - empty, "masked", masked)
    print("surface", dict(sorted(sc.items())))
    print("voxel -1:", vc[-1], "other:", 4096 - vc[-1], "distinct other:", len([k for k in vc if k != -1]))
    print("voxel other sample:", sorted(k for k in vc if k != -1)[:10], "max", max(voxv))


if __name__ == "__main__":
    main(sys.argv)
