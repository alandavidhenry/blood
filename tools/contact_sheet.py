"""Usage: python -I contact_sheet.py <out_dir>   (reads out_dir/manifest.json + tiles, writes out_dir/contact_sheets)"""
import json, os, sys
from PIL import Image, ImageDraw

CW, CH, T = 72, 84, 64


def main(argv):
    out = argv[1]
    man = json.load(open(os.path.join(out, "manifest.json")))
    os.makedirs(os.path.join(out, "contact_sheets"), exist_ok=True)
    checker = Image.new("RGB", (T, T))
    d = ImageDraw.Draw(checker)
    for y in range(0, T, 8):
        for x in range(0, T, 8):
            c = (150, 150, 150) if (x // 8 + y // 8) % 2 else (105, 105, 105)
            d.rectangle((x, y, x + 7, y + 7), fill=c)
    for s in range(16):
        sheet = Image.new("RGB", (16 * CW, 16 * CH), (30, 30, 30))
        dr = ImageDraw.Draw(sheet)
        for k in range(256):
            tid = s * 256 + k
            t = man["tiles"][str(tid)]
            cx, cy = (k % 16) * CW, (k // 16) * CH
            ox, oy = cx + (CW - T) // 2, cy + 2
            cell = checker.copy()
            if t["png"]:
                im = Image.open(os.path.join(out, t["png"])).convert("RGBA")
                w, h = im.size
                if max(w, h) <= T:
                    sc = T // max(w, h)
                    nw, nh = w * sc, h * sc
                else:  # downscale, fit to 64
                    r = T / max(w, h)
                    nw, nh = max(1, round(w * r)), max(1, round(h * r))
                im = im.resize((nw, nh), Image.NEAREST)
                cell.paste(im, ((T - nw) // 2, (T - nh) // 2), im)
            else:
                ImageDraw.Draw(cell).text((26, 26), "-", fill=(255, 255, 255))
            sheet.paste(cell, (ox, oy))
            dr.text((cx + 14, cy + 70), "%d" % tid, fill=(255, 255, 0))
        sheet.save(os.path.join(out, "contact_sheets", "sheet_%02d.png" % s))
    print("wrote 16 sheets")


if __name__ == "__main__":
    main(sys.argv)
