"""Usage: python -I palette.py <BLOOD.PAL> <out_dir>"""
import json, os, sys
from PIL import Image


def load_pal(path):
    d = open(path, "rb").read()
    if len(d) != 768:
        raise ValueError("PAL must be 768 bytes")
    return [tuple(d[i * 3:i * 3 + 3]) for i in range(256)], d


def main(argv):
    pal, raw = load_pal(argv[1])
    out = argv[2]
    os.makedirs(out, exist_ok=True)
    img = Image.new("RGB", (256, 256))
    for i, c in enumerate(pal):
        x, y = (i % 16) * 16, (i // 16) * 16
        img.paste(c, (x, y, x + 16, y + 16))
    img.save(os.path.join(out, "BLOOD_palette.png"))
    meta = {"source": "out/rff/BLOOD/BLOOD.PAL (extracted from BLOOD.RFF)",
            "note": "CD has no PALETTE.DAT; BLOOD.PAL is used as the game palette",
            "format": "256 x RGB, 8-bit per channel (not 6-bit VGA)",
            "max_value": max(raw), "transparent_index": 255,
            "transparent_color": list(pal[255]),
            "first_four": [list(c) for c in pal[:4]],
            "colors": [list(c) for c in pal]}
    json.dump(meta, open(os.path.join(out, "BLOOD.pal.json"), "w"), indent=1)
    print("max", max(raw), "first4", pal[:4], "idx255", pal[255])
    assert pal[:4] == [(0, 0, 0), (11, 11, 11), (19, 19, 19), (27, 27, 27)] and pal[255] == (191, 0, 163)


if __name__ == "__main__":
    main(sys.argv)
