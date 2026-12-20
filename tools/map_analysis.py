"""Geometry helpers on a parsed BloodMap (loops, areas, point tests). No rendering, no 3D.

Build coordinates: x right, y DOWN on screen. With y down, a positive shoelace sum
(sum x1*y2 - x2*y1) is a clockwise polygon as seen on screen.
"""
import math


def wall_owner(m):
    """owner[w] = sector index containing wall w (from wallptr/wallnum)."""
    owner = [None] * len(m.walls)
    for s in m.sectors:
        for i in range(s.wallptr, s.wallptr + s.wallnum):
            if 0 <= i < len(m.walls):
                owner[i] = s.index
    return owner


def sector_loops(m, sec):
    """Wall loops of a sector as lists of wall indices.
    Loops are found by following point2 from the lowest unvisited wall index in the
    sector's range (this is how Build stores them: each loop is contiguous in index)."""
    lo, hi = sec.wallptr, sec.wallptr + sec.wallnum
    seen = set()
    loops = []
    for start in range(lo, hi):
        if start in seen:
            continue
        loop, j = [], start
        while j not in seen and lo <= j < hi:
            seen.add(j)
            loop.append(j)
            j = m.walls[j].point2
            if j == start:
                break
        loops.append(loop)
    return loops


def loop_points(m, loop):
    return [(m.walls[i].x, m.walls[i].y) for i in loop]


def signed_area2(pts):
    """Twice the shoelace area: sum(x1*y2 - x2*y1). Positive = clockwise on screen (y down)."""
    a = 0
    n = len(pts)
    for k in range(n):
        x1, y1 = pts[k]
        x2, y2 = pts[(k + 1) % n]
        a += x1 * y2 - x2 * y1
    return a


def point_in_poly(pts, px, py):
    """Return 1 inside, 0 outside, -1 on boundary (integer-exact on boundary test)."""
    inside = False
    n = len(pts)
    for k in range(n):
        x1, y1 = pts[k]
        x2, y2 = pts[(k + 1) % n]
        cross = (x2 - x1) * (py - y1) - (y2 - y1) * (px - x1)
        if cross == 0 and min(x1, x2) <= px <= max(x1, x2) and min(y1, y2) <= py <= max(y1, y2):
            return -1
        if (y1 > py) != (y2 > py):
            xc = x1 + (py - y1) * (x2 - x1) / (y2 - y1)
            if px < xc:
                inside = not inside
    return 1 if inside else 0


def loop_encloses(outer_pts, inner_pts):
    """True if every vertex of inner is inside-or-on outer and at least one is strictly inside
    (or the polygons are otherwise not identical)."""
    res = [point_in_poly(outer_pts, x, y) for x, y in inner_pts]
    return all(r != 0 for r in res) and any(r == 1 for r in res)


def analyse_sector(m, sec):
    loops = sector_loops(m, sec)
    info = []
    for lp in loops:
        pts = loop_points(m, lp)
        a2 = signed_area2(pts)
        info.append({"walls": lp, "signed_area2": a2, "abs_area": abs(a2) / 2.0,
                     "winding_on_screen": "cw" if a2 > 0 else ("ccw" if a2 < 0 else "degenerate")})
    # outer loop = the loop that encloses all others; fallback: largest |area| (flagged)
    outer = None
    encl = []
    for i, li in enumerate(loops):
        pi = loop_points(m, li)
        if all(loop_encloses(pi, loop_points(m, lj)) for j, lj in enumerate(loops) if j != i):
            encl.append(i)
    if len(encl) == 1:
        outer, how = encl[0], "encloses_all_others"
    elif len(loops) == 1:
        outer, how = 0, "only_loop"
    else:
        outer = max(range(len(loops)), key=lambda i: info[i]["abs_area"]) if loops else None
        how = "fallback_largest_area" if not encl else "ambiguous_multiple_enclose"
    area = 0.0
    if outer is not None:
        area = info[outer]["abs_area"] - sum(inf["abs_area"] for i, inf in enumerate(info) if i != outer)
    xs = [m.walls[i].x for lp in loops for i in lp]
    ys = [m.walls[i].y for lp in loops for i in lp]
    return {"loops": info, "outer_loop": outer, "outer_how": how,
            "enclosing_loop_count": len(encl), "area": area,
            "bbox": [min(xs), min(ys), max(xs), max(ys)] if xs else None}


def _seg_dist2(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    L = dx * dx + dy * dy
    if L == 0:
        return (px - x1) ** 2 + (py - y1) ** 2
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / L))
    qx, qy = x1 + t * dx, y1 + t * dy
    return (px - qx) ** 2 + (py - qy) ** 2


def label_point(m, sec, an=None, grid=24):
    """A point inside the sector (not in a hole): pole-of-inaccessibility approximation by
    sampling a grid and keeping the inside point farthest from every wall of the sector;
    refined once around the best cell. Falls back to a scanline midpoint."""
    an = an or analyse_sector(m, sec)
    if an["outer_loop"] is None:
        return None
    outer = loop_points(m, an["loops"][an["outer_loop"]]["walls"])
    holes = [loop_points(m, l["walls"]) for i, l in enumerate(an["loops"]) if i != an["outer_loop"]]
    segs = []
    for l in an["loops"]:
        pts = loop_points(m, l["walls"])
        for k in range(len(pts)):
            segs.append((*pts[k], *pts[(k + 1) % len(pts)]))

    def inside(x, y):
        if point_in_poly(outer, x, y) != 1:
            return False
        return all(point_in_poly(h, x, y) != 1 for h in holes)

    def mind(x, y):
        return min(_seg_dist2(x, y, *s) for s in segs)

    x0, y0, x1, y1 = an["bbox"]
    best, bd = None, -1.0

    def scan(xa, ya, xb, yb, n):
        nonlocal best, bd
        for iy in range(n):
            y = ya + (yb - ya) * (iy + 0.5) / n
            for ix in range(n):
                x = xa + (xb - xa) * (ix + 0.5) / n
                if inside(x, y):
                    d = mind(x, y)
                    if d > bd:
                        best, bd = (x, y), d
    scan(x0, y0, x1, y1, grid)
    if best is not None:
        cx, cy = best
        w = max(x1 - x0, y1 - y0) / grid
        scan(cx - w, cy - w, cx + w, cy + w, 12)
    if best is None:  # thin sector: scanline through bbox middle, midpoint of a crossing pair
        for fy in (0.5, 0.4, 0.6, 0.3, 0.7, 0.2, 0.8):
            y = y0 + (y1 - y0) * fy + 0.5
            xs = sorted(x1_ + (y - y1_) * (x2_ - x1_) / (y2_ - y1_)
                        for x1_, y1_, x2_, y2_ in segs if (y1_ > y) != (y2_ > y))
            for a, b in zip(xs[0::2], xs[1::2]):
                if inside((a + b) / 2, y):
                    return ((a + b) / 2, y)
        return None
    return best


def segments_cross(a, b, c, d):
    """Classify segments ab and cd: 'cross' (proper interior intersection), 'touch'
    (endpoint of one lies in the interior of other, or collinear overlap), or None.
    Segments sharing only an endpoint are None. Integer-exact."""
    def orient(p, q, r):
        v = (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
        return (v > 0) - (v < 0)

    def on_seg(p, q, r):  # r collinear with pq; is r within the bbox of pq
        return min(p[0], q[0]) <= r[0] <= max(p[0], q[0]) and min(p[1], q[1]) <= r[1] <= max(p[1], q[1])
    o1, o2, o3, o4 = orient(a, b, c), orient(a, b, d), orient(c, d, a), orient(c, d, b)
    if o1 * o2 < 0 and o3 * o4 < 0:
        return "cross"
    shared = {a, b} & {c, d}
    kind = None
    for o, p, q, r in ((o1, a, b, c), (o2, a, b, d), (o3, c, d, a), (o4, c, d, b)):
        if o == 0 and on_seg(p, q, r) and r not in shared:
            kind = "touch"
    # collinear overlap sharing one endpoint, e.g. a-b and a-c along the same ray
    if kind is None and len(shared) == 1 and o1 == o2 == 0:
        (s,) = shared
        u = c if d == s else d
        v = a if b == s else b
        # directions from s to u and s to v
        ux, uy, vx, vy = u[0] - s[0], u[1] - s[1], v[0] - s[0], v[1] - s[1]
        if ux * vy - uy * vx == 0 and ux * vx + uy * vy > 0:
            kind = "touch"
    return kind


def find_player_start(m):
    """Single-player start as Blood spawns it: first sprite with Blood type (lotag) 1 and
    xsprite data1 == 0. Returns dict x,y,z,ang (& 2047),sector,sprite,source; falls back to the
    map header (editor camera) when no such sprite exists."""
    for p in m.sprites:
        if p.lotag == 1 and p.xd is not None and p.xd.get("data1") == 0:
            return {"x": p.x, "y": p.y, "z": p.z, "ang": p.ang & 2047, "sector": p.sectnum,
                    "sprite": p.index, "source": "type 1 sprite, data1 0"}
    print("WARNING: no type-1 data1-0 sprite; using map header as start")
    h = m.header
    return {"x": h["x"], "y": h["y"], "z": h["z"], "ang": h["ang"] & 2047, "sector": h["sect"],
            "sprite": None, "source": "map header (no type-1 data1-0 sprite)"}


def editor_camera(m):
    h = m.header
    return {"x": h["x"], "y": h["y"], "z": h["z"], "ang": h["ang"], "sector": h["sect"]}
