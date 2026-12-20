"""Usage: python -I extract_rff.py <archive.rff> <out_dir>   (out_dir = e.g. out\\rff\\BLOOD)"""
import collections
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rff

EXPECTED_BLOOD = {"SEQ": 309, "QAV": 127, "KVX": 64, "MAP": 43, "PLU": 15, "PAL": 5,
                  "QFN": 5, "DAT": 3, "CLU": 3, "TXT": 1, "FLU": 1, "TLU": 1}


def safe(name):
    if any(c in name for c in "/\\:") or ".." in name or not name:
        raise rff.RffError(f"unsafe name {name!r}")


def main(argv):
    src, out = argv[1], argv[2]
    r = rff.Rff(src)
    os.makedirs(out, exist_ok=True)
    seen = collections.Counter(e.filename for e in r.entries)
    flags = collections.Counter(e.flags for e in r.entries)
    types = collections.Counter(e.type for e in r.entries)
    dups, used, idx = [], set(), []
    total = 0
    for e in r.entries:
        safe(e.name); safe(e.type)
        fn = e.filename
        if seen[fn] > 1:
            fn = f"{e.name}_id{e.id}.{e.type}"
            dups.append(e.filename)
        if fn in used:
            raise rff.RffError("collision " + fn)
        used.add(fn)
        data = r.read(e)
        with open(os.path.join(out, fn), "wb") as f:
            f.write(data)
        total += len(data)
        d = e.to_dict(); d["file"] = fn
        idx.append(d)
    arch = os.path.basename(src)
    meta = {"archive": arch, "version": f"0x{r.version:04x}", "pad": r.pad,
            "dir_offset": r.dir_offset, "count": r.count,
            "header_bytes_16_32_hex": r.header_tail_hex,
            "dir_ends_at_eof": r.dir_ends_at_eof,
            "flag_bits_note": "0x10 = encrypted (first 256 bytes XOR); 0x01/0x04/0x08 recorded, meaning unverified",
            "flags_distribution": {f"0x{k:02x}": v for k, v in sorted(flags.items())},
            "type_counts": dict(types), "duplicate_names": sorted(set(dups)),
            "extracted_bytes": total, "entries": idx}
    with open(os.path.join(out, "_index.json"), "w") as f:
        json.dump(meta, f, indent=1)
    if arch.upper() == "BLOOD.RFF":
        assert dict(types) == EXPECTED_BLOOD, (dict(types), EXPECTED_BLOOD)
    print(arch, "entries", r.count, "bytes", total, "flags", meta["flags_distribution"],
          "dups", meta["duplicate_names"], "dir_ends_at_eof", r.dir_ends_at_eof)
    print("types", dict(types))


if __name__ == "__main__":
    main(sys.argv)
