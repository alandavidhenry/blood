"""Reader for Monolith RFF archives (version 0x03xx only)."""
import struct

ENTRY_SIZE = 48


class RffError(Exception):
    pass


class Entry:
    def __init__(self, index, raw, dir_offset):
        self.index = index
        self.unk_a = raw[0:16].hex()
        self.offset, self.size = struct.unpack_from("<II", raw, 16)
        self.unk_b = raw[24:32].hex()
        self.flags = raw[32]
        self.type = raw[33:36].replace(b"\0", b"").decode("ascii").strip()
        self.name = raw[36:44].replace(b"\0", b"").decode("ascii").strip()
        self.id = struct.unpack_from("<i", raw, 44)[0]
        self.encrypted = bool(self.flags & 0x10)

    @property
    def filename(self):
        return f"{self.name}.{self.type}"

    def to_dict(self):
        return {"index": self.index, "name": self.name, "type": self.type,
                "id": self.id, "offset": self.offset, "size": self.size,
                "flags": self.flags, "flags_hex": f"0x{self.flags:02x}",
                "decrypted": self.encrypted,
                "unknown_0_16_hex": self.unk_a, "unknown_24_32_hex": self.unk_b}


def xor_head(data, n_limit=256):
    n = min(n_limit, len(data))
    b = bytearray(data)
    for i in range(n):
        b[i] ^= (i >> 1) & 0xFF
    return bytes(b)


class Rff:
    def __init__(self, path):
        self.path = path
        with open(path, "rb") as f:
            self.data = f.read()
        d = self.data
        if d[:4] != b"RFF\x1a":
            raise RffError("bad magic")
        self.version, self.pad, self.dir_offset, self.count = struct.unpack_from("<HHII", d, 4)
        self.header_tail_hex = d[16:32].hex()
        if (self.version >> 8) != 0x03:
            raise RffError(f"unsupported version 0x{self.version:04x}")
        dsize = self.count * ENTRY_SIZE
        if self.dir_offset + dsize > len(d):
            raise RffError("directory out of bounds")
        self.dir_ends_at_eof = self.dir_offset + dsize == len(d)
        enc = d[self.dir_offset:self.dir_offset + dsize]
        dec = bytes(b ^ (((self.dir_offset + i) >> 1) & 0xFF) for i, b in enumerate(enc))
        self.entries = [Entry(i, dec[i * ENTRY_SIZE:(i + 1) * ENTRY_SIZE], self.dir_offset)
                        for i in range(self.count)]
        for e in self.entries:
            if e.offset + e.size > self.dir_offset:
                raise RffError(f"entry {e.filename} out of bounds")

    def read(self, e):
        raw = self.data[e.offset:e.offset + e.size]
        return xor_head(raw) if e.encrypted else raw
