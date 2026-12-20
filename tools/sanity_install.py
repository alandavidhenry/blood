"""Sanity checks on out/install. Usage: python -I sanity_install.py"""
import os, struct, sys
root = r"C:\blood\tools\out\install"
bad = []
rows = []
for dp, _, fs in os.walk(root):
    for f in sorted(fs):
        if f.startswith("_shr_index"): continue
        p = os.path.join(dp, f); ext = f.rsplit(".", 1)[-1].upper() if "." in f else ""
        d = open(p, "rb").read()
        ok = None
        if ext == "EXE": ok = d[:2] == b"MZ"
        elif ext in ("TXT", "INI"):
            pr = sum(1 for b in d if 32 <= b < 127 or b in (9, 10, 13)); ok = pr / max(1, len(d)) > 0.95
        elif ext == "RFF": ok = d[:4] == b"RFF\x1a"
        elif ext == "SMK": ok = d[:4] in (b"SMK2", b"SMK4")
        elif ext == "ART": ok = struct.unpack_from("<i", d, 0)[0] == 1
        if ok is not None:
            rows.append((os.path.relpath(p, root), ext, ok))
            if not ok: bad.append(p)
from collections import Counter
c = Counter((e, ok) for _, e, ok in rows)
for k, v in sorted(c.items()): print(k, v)
print("FAILED:", bad)
prev_end = None
for i in range(16):
    d = open(os.path.join(root, "TILES%03d.ART" % i), "rb").read()
    ver, n, s, e = struct.unpack_from("<iiii", d, 0)
    exp = e - s + 1
    size_ok = len(d) >= 16 + exp * 8
    contig = prev_end is None and s == 0 or prev_end + 1 == s
    print("TILES%03d.ART ver=%d numtiles=%d start=%d end=%d count=%d(match numtiles=%s) contiguous=%s hdrfits=%s" %
          (i, ver, n, s, e, exp, n == exp, contig, size_ok))
    prev_end = e
