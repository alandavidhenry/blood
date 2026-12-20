"""Reader for the Blood installer .SHR volumes (InstallShield-style, DCL-imploded)."""
import datetime
import hashlib
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import blast

HDR_SIZE = 0x3A
ENT_SIZE = 0xA8


class ShrError(Exception):
    pass


class UnsafePath(ShrError):
    pass


class Entry:
    def __init__(self, archive, index, name, attrs, stored, date, time, data_off):
        self.archive, self.index, self.name = archive, index, name
        self.attrs, self.stored, self.dos_date, self.dos_time = attrs, stored, date, time
        self.data_off = data_off

    @property
    def mtime(self):
        d, t = self.dos_date, self.dos_time
        return datetime.datetime(1980 + (d >> 9), max(1, (d >> 5) & 15), max(1, d & 31),
                                 min(23, t >> 11), min(59, (t >> 5) & 63), min(58, (t & 31) * 2))


def check_header(buf):
    if len(buf) < HDR_SIZE:
        raise ShrError("file too short for volume header")
    if buf[:14] != bytes(14):
        raise ShrError("header bytes 0-13 are not zero")
    a, count, b = struct.unpack_from("<HHH", buf, 0x0E)
    if a != 0x74 or b != 0x74:
        raise ShrError("unexpected header constants 0x%04X/0x%04X" % (a, b))
    if buf[0x14:HDR_SIZE] != bytes(HDR_SIZE - 0x14):
        raise ShrError("header bytes 0x14-0x39 are not zero")
    return count


def read_entries(path):
    """Return (buf, [Entry]). Asserts entry count and exact EOF."""
    with open(path, "rb") as f:
        buf = f.read()
    count = check_header(buf)
    name = os.path.basename(path)
    ents, pos = [], HDR_SIZE
    for i in range(count):
        if pos + ENT_SIZE > len(buf):
            raise ShrError("%s: entry %d header past EOF" % (name, i))
        h = buf[pos:pos + ENT_SIZE]
        nul = h.index(b"\0", 0, 0x80)
        fname = h[:nul].decode("latin-1")
        attrs, = struct.unpack_from("<I", h, 0x80)
        stored, = struct.unpack_from("<I", h, 0x88)
        date, = struct.unpack_from("<H", h, 0x8C)
        tm, = struct.unpack_from("<H", h, 0x90)
        off = pos + ENT_SIZE
        if off + stored > len(buf):
            raise ShrError("%s: entry %d (%s) data past EOF" % (name, i, fname))
        ents.append(Entry(name, i, fname, attrs, stored, date, tm, off))
        pos = off + stored
    if pos != len(buf):
        raise ShrError("%s: %d bytes after last entry (expected EOF)" % (name, len(buf) - pos))
    return buf, ents


def safe_relpath(name):
    """Validate an archive entry name; return a list of path parts. Raises UnsafePath."""
    if not name:
        raise UnsafePath("empty name")
    if "\0" in name or ":" in name:
        raise UnsafePath("drive letter / colon in name: %r" % name)
    if name[0] in "\\/":
        raise UnsafePath("absolute name: %r" % name)
    parts = name.replace("\\", "/").split("/")
    for p in parts:
        if p in ("", ".", ".."):
            raise UnsafePath("bad component %r in %r" % (p, name))
    return parts


def decompress(buf, ent):
    """Returns (data, consumed, lit_mode, dict_bits). Raises on any inconsistency."""
    data, consumed = blast.explode(buf, ent.data_off, ent.data_off + ent.stored)
    if consumed != ent.stored:
        raise ShrError("%s/%s: consumed %d of %d stored bytes (%s)" % (
            ent.archive, ent.name, consumed, ent.stored,
            "leftover" if consumed < ent.stored else "overrun"))
    return data, consumed, buf[ent.data_off], buf[ent.data_off + 1]


def unpack(path, outdir, written, index_records, log=print):
    """Unpack one archive into outdir. `written` is a set of lower-case relpaths
    already produced in this run (collision detection). Returns (n, bytes, problems)."""
    buf, ents = read_entries(path)
    total, problems = 0, []
    for e in ents:
        try:
            parts = safe_relpath(e.name)
            key = "/".join(parts).lower()
            if key in written:
                raise ShrError("collision: %s already written in this run" % e.name)
            data, _, lit, dbits = decompress(buf, e)
        except (ShrError, blast.BlastError) as ex:
            problems.append("%s[%d] %s: %s" % (e.archive, e.index, e.name, ex))
            log("  PROBLEM " + problems[-1])
            continue
        dest = os.path.join(outdir, *parts)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "xb") as f:
            f.write(data)
        written.add(key)
        mt = e.mtime.timestamp()
        os.utime(dest, (mt, mt))
        total += len(data)
        index_records.append({
            "archive": e.archive, "entry": e.index, "name": e.name,
            "attributes": e.attrs, "stored_size": e.stored, "unpacked_size": len(data),
            "datetime": e.mtime.isoformat(), "sha1": hashlib.sha1(data).hexdigest(),
            "literal_mode": lit, "dict_bits": dbits,
        })
    return len(ents), total, problems
