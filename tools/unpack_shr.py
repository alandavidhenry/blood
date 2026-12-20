"""Usage: python -I unpack_shr.py OUTDIR ARCHIVE [ARCHIVE ...]
Unpacks .SHR volumes into OUTDIR and writes OUTDIR/_shr_index.json (merged with
an existing index if present, replacing records of re-run archives)."""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shr


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    outdir = os.path.abspath(argv[1])
    if os.path.abspath(outdir).lower().startswith("c:\\bloodcd"):
        print("refusing to write inside C:\\BloodCD")
        return 2
    os.makedirs(outdir, exist_ok=True)
    idx_path = os.path.join(outdir, "_shr_index.json")
    records = []
    if os.path.exists(idx_path):
        records = json.load(open(idx_path))
    written = {r["name"].replace("\\", "/").lower() for r in records}
    bad = 0
    for a in argv[2:]:
        base = os.path.basename(a)
        records = [r for r in records if r["archive"] != base]
        written = {r["name"].replace("\\", "/").lower() for r in records}
        new = []
        t = time.time()
        n, total, probs = shr.unpack(a, outdir, written, new)
        dt = time.time() - t
        records += new
        status = "PASS" if not probs else "FAIL"
        bad += bool(probs)
        print("%s: entries=%d unpacked=%d time=%.1fs %s" % (base, n, total, dt, status))
        json.dump(records, open(idx_path, "w"), indent=1)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
