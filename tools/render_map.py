"""Usage: python -I render_map.py <map> [<out_dir>]
Writes <out_dir>/<stem>_topdown.png, <stem>_topdown.svg and <stem>_start_crop.png
(default out_dir = tools/out/maps).

Orientation (same as Build/MAPEDIT 2D view, no flip): +x to the right, +y DOWN on screen.
Basis: NBlood build.cpp ovhscrcoords(): scrx = cx + (x-posx)*zoom, scry = cy + (y-posy)*zoom.
Sprite/player angle 0..2047: 0 = +x, direction = (cos a, sin a) in map coords, so with y down the
angle increases clockwise on screen (NBlood build.cpp: xvect += vel*sin[(ang+2560)&2047] = cos(ang),
yvect += vel*sin[(ang+2048)&2047] = sin(ang)).
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import blood_map
import map_analysis as ma
from PIL import Image, ImageDraw

LONG_SIDE = 4096
MARGIN = 0.02
GRID = 1024
BG = (0, 0, 0)
C_GRID = (28, 28, 40)
C_WALL = (255, 255, 255)
C_PORTAL = (230, 40, 40)
C_SPR = (60, 220, 230)
C_SPR_INV = (80, 80, 110)
C_START = (255, 215, 0)
C_CAM = (150, 150, 150)
SW = 2  # wall stroke px at full scale


class View:
    def __init__(self, minx, miny, maxx, maxy, scale, pad=0.0):
        self.minx, self.miny, self.scale, self.pad = minx, miny, scale, pad
        self.w = int(round((maxx - minx) * scale + 2 * pad))
        self.h = int(round((maxy - miny) * scale + 2 * pad))

    def p(self, x, y):
        return ((x - self.minx) * self.scale + self.pad, (y - self.miny) * self.scale + self.pad)


def arrow_pts(x, y, ang, L):
    a = ang * 2 * math.pi / 2048.0
    return [(x + L * math.cos(a), y + L * math.sin(a)),
            (x + L * 0.5 * math.cos(a + 2.5), y + L * 0.5 * math.sin(a + 2.5)), (x, y),
            (x + L * 0.5 * math.cos(a - 2.5), y + L * 0.5 * math.sin(a - 2.5))]


def full_view(m):
    xs = [w.x for w in m.walls]
    ys = [w.y for w in m.walls]
    minx, maxx, miny, maxy = min(xs), max(xs), min(ys), max(ys)
    span = max(maxx - minx, maxy - miny)
    margin_px = LONG_SIDE * MARGIN
    scale = (LONG_SIDE - 2 * margin_px) / span
    return View(minx, miny, maxx, maxy, scale, pad=margin_px)


def dashed(draw, p1, p2, fill, width, on=10, off=6):
    x1, y1 = p1
    x2, y2 = p2
    L = math.hypot(x2 - x1, y2 - y1)
    if L == 0:
        return
    ux, uy = (x2 - x1) / L, (y2 - y1) / L
    t = 0.0
    while t < L:
        e = min(t + on, L)
        draw.line([(x1 + ux * t, y1 + uy * t), (x1 + ux * e, y1 + uy * e)], fill=fill, width=width)
        t += on + off


def wall_list(m):
    """Each physical wall once: (idx, p1, p2, kind) kind in solid/portal; masked flag separately."""
    out = []
    for w in m.walls:
        if w.nextwall >= 0 and w.nextwall < w.index:
            continue  # the reverse side was/will be drawn
        p2 = m.walls[w.point2]
        masked = bool(w.cstat & 0x10) or (w.nextwall >= 0 and bool(m.walls[w.nextwall].cstat & 0x10))
        out.append((w.index, (w.x, w.y), (p2.x, p2.y), w.nextwall >= 0, masked))
    return out


def draw_png(m, view, clip=None, sw=SW, spr_r=6, tick=16):
    im = Image.new("RGB", (view.w, view.h), BG)
    d = ImageDraw.Draw(im)
    # grid
    gx = math.ceil(view.minx / GRID) * GRID
    while view.p(gx, 0)[0] < view.w:
        x = view.p(gx, 0)[0]
        d.line([(x, 0), (x, view.h)], fill=C_GRID, width=1)
        gx += GRID
    gy = math.ceil(view.miny / GRID) * GRID
    while view.p(0, gy)[1] < view.h:
        y = view.p(0, gy)[1]
        d.line([(0, y), (view.w, y)], fill=C_GRID, width=1)
        gy += GRID
    for idx, a, b, portal, masked in wall_list(m):
        pa, pb = view.p(*a), view.p(*b)
        col = C_PORTAL if portal else C_WALL
        if masked:
            dashed(d, pa, pb, col, sw)
        else:
            d.line([pa, pb], fill=col, width=sw)
    for p in m.sprites:
        x, y = view.p(p.x, p.y)
        if not (-20 <= x <= view.w + 20 and -20 <= y <= view.h + 20):
            continue
        a = p.ang * 2 * math.pi / 2048.0
        inv = bool(p.cstat & 0x8000)
        col = C_SPR_INV if inv else C_SPR
        if inv:
            r = spr_r
            d.line([(x - r, y - r), (x + r, y + r)], fill=col, width=1)
            d.line([(x - r, y + r), (x + r, y - r)], fill=col, width=1)
            d.line([(x, y), (x + tick * 0.7 * math.cos(a), y + tick * 0.7 * math.sin(a))], fill=col, width=1)
        else:
            d.ellipse([x - spr_r, y - spr_r, x + spr_r, y + spr_r], outline=col, width=1)
            d.line([(x, y), (x + tick * math.cos(a), y + tick * math.sin(a))], fill=col, width=1)
    # MAPEDIT camera (hollow grey arrow), then the real start (filled yellow arrow)
    hd = ma.editor_camera(m)
    d.polygon(arrow_pts(*view.p(hd["x"], hd["y"]), hd["ang"], tick * 2.6), outline=C_CAM, width=2)
    st = ma.find_player_start(m)
    d.polygon(arrow_pts(*view.p(st["x"], st["y"]), st["ang"], tick * 2.6), fill=C_START, outline=C_START)
    return im


def svg_text_escape(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def draw_svg(m, view, path):
    S = m.sectors
    an = [ma.analyse_sector(m, s) for s in S]
    o = []
    o.append('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
             % (view.w, view.h, view.w, view.h))
    o.append('<rect width="100%" height="100%" fill="#000"/>')
    o.append('<g stroke="#1c1c28" stroke-width="1">')
    gx = math.ceil(view.minx / GRID) * GRID
    while view.p(gx, 0)[0] < view.w:
        x = view.p(gx, 0)[0]
        o.append('<line x1="%.1f" y1="0" x2="%.1f" y2="%d"/>' % (x, x, view.h))
        gx += GRID
    gy = math.ceil(view.miny / GRID) * GRID
    while view.p(0, gy)[1] < view.h:
        y = view.p(0, gy)[1]
        o.append('<line x1="0" y1="%.1f" x2="%d" y2="%.1f"/>' % (y, view.w, y))
        gy += GRID
    o.append("</g>")
    # sector polygons (tooltip carriers)
    o.append('<g id="sectors" fill="none" stroke="none" pointer-events="all" fill-rule="evenodd">')
    for s, a in zip(S, an):
        dparts = []
        for l in a["loops"]:
            pts = [view.p(m.walls[i].x, m.walls[i].y) for i in l["walls"]]
            dparts.append("M" + " L".join("%.1f %.1f" % p for p in pts) + " Z")
        e = s.xd or {}
        tip = ("sector %d | type(lotag)=%d hitag=%d | ceilingz=%d floorz=%d | ceilingpic=%d floorpic=%d"
               " | walls=%d area=%.0f%s" % (s.index, s.lotag, s.hitag, s.ceilingz, s.floorz, s.ceilingpicnum,
                                           s.floorpicnum, s.wallnum, a["area"],
                                           (" | txID=%d rxID=%d" % (e["txID"], e["rxID"])) if e else ""))
        o.append('<path d="%s" data-sector="%d"><title>%s</title></path>' % (" ".join(dparts), s.index,
                                                                            svg_text_escape(tip)))
    o.append("</g>")
    o.append('<g id="walls" fill="none" stroke-width="%d" stroke-linecap="round">' % SW)
    for idx, a_, b_, portal, masked in wall_list(m):
        pa, pb = view.p(*a_), view.p(*b_)
        o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s"%s/>' % (
            pa[0], pa[1], pb[0], pb[1], "#e62828" if portal else "#fff",
            ' stroke-dasharray="10 6"' if masked else ""))
    o.append("</g>")
    o.append('<g id="sprites" fill="none" stroke-width="1">')
    for p in m.sprites:
        x, y = view.p(p.x, p.y)
        a = p.ang * 2 * math.pi / 2048.0
        inv = bool(p.cstat & 0x8000)
        tip = svg_text_escape("sprite %d | pic=%d | type(lotag)=%d flags(hitag)=%d | ang=%d | sect=%d%s" % (
            p.index, p.picnum, p.lotag, p.hitag, p.ang, p.sectnum, " | invisible" if inv else ""))
        if inv:
            o.append('<g stroke="#505070"><title>%s</title><line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f"/>'
                     '<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f"/><line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f"/></g>'
                     % (tip, x - 6, y - 6, x + 6, y + 6, x - 6, y + 6, x + 6, y - 6,
                        x, y, x + 11.2 * math.cos(a), y + 11.2 * math.sin(a)))
        else:
            o.append('<g stroke="#3cdce6"><title>%s</title><circle cx="%.1f" cy="%.1f" r="6"/>'
                     '<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f"/></g>'
                     % (tip, x, y, x, y, x + 16 * math.cos(a), y + 16 * math.sin(a)))
    o.append("</g>")
    hd = ma.editor_camera(m)
    st = ma.find_player_start(m)
    pts = arrow_pts(*view.p(hd["x"], hd["y"]), hd["ang"], 16 * 2.6)
    o.append('<polygon id="editor_camera" fill="none" stroke="#969696" stroke-width="2" points="%s">'
             '<title>MAPEDIT camera (map header), not the player start: x=%d y=%d ang=%d sector=%d</title></polygon>'
             % (" ".join("%.1f,%.1f" % q for q in pts), hd["x"], hd["y"], hd["ang"], hd["sector"]))
    pts = arrow_pts(*view.p(st["x"], st["y"]), st["ang"], 16 * 2.6)
    o.append('<polygon id="player_start" fill="#ffd700" points="%s"><title>player start: sprite %s (%s) x=%d y=%d ang=%d sector=%d</title></polygon>'
             % (" ".join("%.1f,%.1f" % q for q in pts), st["sprite"], st["source"], st["x"], st["y"], st["ang"], st["sector"]))
    # legend
    o.append('<g id="legend" font-family="monospace" font-size="16" fill="#ddd">'
             '<polygon fill="#ffd700" points="%s"/><text x="70" y="40">player start (type 1 sprite, data1 0)</text>'
             '<polygon fill="none" stroke="#969696" stroke-width="2" points="%s"/><text x="70" y="80">MAPEDIT camera (map header), not the start</text></g>'
             % (" ".join("%.1f,%.1f" % q for q in arrow_pts(20, 36, 0, 40)),
                " ".join("%.1f,%.1f" % q for q in arrow_pts(20, 76, 0, 40))))
    o.append('<g id="sector_labels" font-family="monospace" font-size="14" fill="#c8b400" text-anchor="middle" '
             'dominant-baseline="central" pointer-events="none">')
    for s, a_ in zip(S, an):
        lp = ma.label_point(m, s, a_)
        if lp is None:
            continue
        lx, ly = view.p(*lp)
        o.append('<text x="%.1f" y="%.1f" data-sector="%d">%d</text>' % (lx, ly, s.index, s.index))
    o.append("</g></svg>")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(o))


def render(map_path, out_dir):
    m = blood_map.load(map_path)
    stem = os.path.splitext(os.path.basename(map_path))[0]
    os.makedirs(out_dir, exist_ok=True)
    v = full_view(m)
    png = os.path.join(out_dir, stem + "_topdown.png")
    draw_png(m, v).save(png)
    svg = os.path.join(out_dir, stem + "_topdown.svg")
    draw_svg(m, v, svg)
    # start crop: 4x the full-image scale, window centred on the start, grown to include the whole start sector
    st = ma.find_player_start(m)
    sec = m.sectors[st["sector"]]
    x0, y0, x1, y1 = ma.analyse_sector(m, sec)["bbox"]
    cx, cy = st["x"], st["y"]
    half = max(2048, max(abs(x0 - cx), abs(x1 - cx), abs(y0 - cy), abs(y1 - cy)) + 256)
    cv = View(cx - half, cy - half, cx + half, cy + half, v.scale * 4, pad=0)
    crop = os.path.join(out_dir, stem + "_start_crop.png")
    draw_png(m, cv, sw=SW + 1, spr_r=7, tick=18).save(crop)
    return {"png": png, "svg": svg, "crop": crop, "full_size": (v.w, v.h), "crop_size": (cv.w, cv.h),
            "scale_px_per_unit": v.scale}


def main(argv):
    if len(argv) not in (2, 3):
        print(__doc__)
        return 2
    out_dir = argv[2] if len(argv) == 3 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "maps")
    r = render(argv[1], out_dir)
    for k, v in r.items():
        print(k, v)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
