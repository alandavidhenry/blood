"""Usage: python -I extract_art.py <install_dir> <BLOOD.PAL> <out_dir> [file_numbers...]
Writes out_dir/tiles/NNNNN.png and out_dir/tiles/_art_meta.json"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
import art
import palette


def main(argv):
    inst, palp, out = argv[1], argv[2], argv[3]
    files = [int(x) for x in argv[4:]] or range(16)
    pal, _ = palette.load_pal(palp)
    flat = [v for c in pal for v in c]
    tdir = os.path.join(out, "tiles")
    os.makedirs(tdir, exist_ok=True)
    meta = {}
    for fi in files:
        a = art.ArtFile(os.path.join(inst, "TILES%03d.ART" % fi))
        assert a.start == fi * 256 and a.end == fi * 256 + 255, (fi, a.start, a.end)
        for i in range(a.n):
            tid = a.start + i
            arr = a.tile(i)
            rec = {"art_file": "TILES%03d.ART" % fi, "width": a.w[i], "height": a.h[i],
                   "picanm_raw": a.picanm[i], "picanm": art.decode_picanm(a.picanm[i]),
                   "png": None, "masked": False, "transparent_pixels": 0}
            if arr is not None:
                tp = int((arr == 255).sum())
                rec.update(masked=tp > 0, transparent_pixels=tp, png="tiles/%05d.png" % tid)
                im = Image.fromarray(arr, "P")
                im.putpalette(flat)
                im.save(os.path.join(tdir, "%05d.png" % tid), transparency=b"\xff" * 255 + b"\x00")
            meta[str(tid)] = rec
        print("TILES%03d.ART" % fi, "ok n=%d size_identity=ok" % a.n)
    json.dump(meta, open(os.path.join(tdir, "_art_meta_%s.json" % ("all" if len(files) == 16 else "part")), "w"))


if __name__ == "__main__":
    main(sys.argv)
