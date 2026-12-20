"""Build ART reader. Layout verified by size identity: 16 + 8n + sum(w*h)."""
import struct
import numpy as np


class ArtError(Exception):
    pass


class ArtFile:
    def __init__(self, path):
        d = open(path, "rb").read()
        self.path = path
        ver, self.numtiles_hdr, self.start, self.end = struct.unpack_from("<iiii", d, 0)
        if ver != 1:
            raise ArtError("version %d" % ver)
        n = self.end - self.start + 1
        self.n = n
        self.w = struct.unpack_from("<%dh" % n, d, 16)
        self.h = struct.unpack_from("<%dh" % n, d, 16 + 2 * n)
        self.picanm = struct.unpack_from("<%dI" % n, d, 16 + 4 * n)
        total = sum(a * b for a, b in zip(self.w, self.h))
        if 16 + 8 * n + total != len(d):
            raise ArtError("size identity failed")
        self.size_ok = True
        off = 16 + 8 * n
        self.offsets = []
        for a, b in zip(self.w, self.h):
            self.offsets.append(off)
            off += a * b
        self.data = d

    def tile(self, i):
        """Return row-major uint8 array (h, w) for local index i."""
        w, h = self.w[i], self.h[i]
        if w <= 0 or h <= 0:
            return None
        raw = np.frombuffer(self.data, np.uint8, w * h, self.offsets[i])
        return raw.reshape(w, h).T.copy()   # column-major -> row-major


def decode_picanm(v):
    def s8(x):
        return x - 256 if x >= 128 else x
    return {"decoding": "standard Build, unverified for Blood",
            "anim_frames": v & 63, "anim_type": (v >> 6) & 3,
            "x_offset": s8((v >> 8) & 255), "y_offset": s8((v >> 16) & 255),
            "anim_speed": (v >> 24) & 15, "upper_bits": (v >> 28) & 15}
