"""Blood (Build v7 'BLM\\x1a', version 0x07xx) map reader. No rendering.

Layout (see map_tiles_scan report for what was verified from bytes):
  0   'BLM\\x1a'   4 u16 version   6 header(37, XOR key 0x7474614D)
  43  header2 (128, XOR key numwalls)  - copyright text, then u32 at 0x40/0x44/0x48
      = extended record sizes for sprite/wall/sector (56/24/60 here)
  171 sky offsets int16 x (1<<pskybits), XOR key (1<<pskybits)*2
  sectors(40, XOR key rev*40), walls(32, XOR key (rev*40)|0x7474614D),
  sprites(44, XOR key (rev*44)|0x7474614D); a record with extra > 0 is
  followed by its raw (unencrypted) extended record of the header2 size.
  last 4 bytes: crc32 of all preceding bytes.
Extended records are returned as raw bytes only.
"""
import struct
import zlib

HDR_KEY = 0x7474614D
HDR_FMT = "<iiihhhiiBihhh"
HDR_NAMES = ("x", "y", "z", "ang", "sect", "pskybits", "visibility", "songid",
             "parallax", "revision", "numsectors", "numwalls", "numsprites")
SEC_FMT = "<hhiihhhhbBBBhhbBBBBBhhh"
SEC_NAMES = ("wallptr", "wallnum", "ceilingz", "floorz", "ceilingstat", "floorstat",
             "ceilingpicnum", "ceilingheinum", "ceilingshade", "ceilingpal",
             "ceilingxpanning", "ceilingypanning", "floorpicnum", "floorheinum",
             "floorshade", "floorpal", "floorxpanning", "floorypanning",
             "visibility", "filler", "lotag", "hitag", "extra")
WALL_FMT = "<iihhhhhhbBBBBBhhh"
WALL_NAMES = ("x", "y", "point2", "nextwall", "nextsector", "cstat", "picnum",
              "overpicnum", "shade", "pal", "xrepeat", "yrepeat", "xpanning",
              "ypanning", "lotag", "hitag", "extra")
SPR_FMT = "<iiihhbBBBBBbbhhhhhhhhhh"
SPR_NAMES = ("x", "y", "z", "cstat", "picnum", "shade", "pal", "clipdist", "filler",
             "xrepeat", "yrepeat", "xoffset", "yoffset", "sectnum", "statnum", "ang",
             "owner", "xvel", "yvel", "zvel", "lotag", "hitag", "extra")
SEC_SIZE, WALL_SIZE, SPR_SIZE = 40, 32, 44
for _f, _s in ((SEC_FMT, SEC_SIZE), (WALL_FMT, WALL_SIZE), (SPR_FMT, SPR_SIZE)):
    assert struct.calcsize(_f) == _s


class MapError(Exception):
    pass


class Rec:
    """Simple record: base fields as attributes, plus .index and .ext (bytes or None)."""
    __slots__ = ("index", "ext", "_names", "__dict__")

    def __init__(self, names, values, index, ext):
        self.index = index
        self.ext = ext
        self._names = names
        self.__dict__.update(zip(names, values))

    def asdict(self):
        return {n: getattr(self, n) for n in self._names}

    def __repr__(self):
        return "Rec(%s)" % ", ".join("%s=%r" % kv for kv in list(self.asdict().items())[:6])


def crypt(buf, key):
    return bytes(b ^ ((key + i) & 0xFF) for i, b in enumerate(buf))


class BloodMap:
    def __init__(self, data):
        self.size = len(data)
        if data[:4] != b"BLM\x1a":
            raise MapError("bad signature %r" % data[:4])
        self.version = struct.unpack_from("<H", data, 4)[0]
        if self.version >> 8 != 7:
            raise MapError("unsupported version 0x%04x" % self.version)
        self.header = dict(zip(HDR_NAMES, struct.unpack(HDR_FMT, crypt(data[6:43], HDR_KEY))))
        h = self.header
        self.header2_raw = crypt(data[43:171], h["numwalls"])
        self.ext_size = {"sprite": struct.unpack_from("<I", self.header2_raw, 0x40)[0],
                         "wall": struct.unpack_from("<I", self.header2_raw, 0x44)[0],
                         "sector": struct.unpack_from("<I", self.header2_raw, 0x48)[0]}
        nsky = 1 << h["pskybits"]
        pos = 171
        self.sky_offsets = list(struct.unpack_from("<%dh" % nsky, crypt(data[pos:pos + 2 * nsky], nsky * 2)))
        pos += 2 * nsky
        rev = h["revision"]
        self.ext_counts = {"sector": 0, "wall": 0, "sprite": 0}
        self.ext_bytes = {"sector": 0, "wall": 0, "sprite": 0}
        self.sectors, pos = self._read("sector", h["numsectors"], SEC_SIZE, SEC_FMT, SEC_NAMES,
                                       rev * SEC_SIZE, data, pos)
        self.walls, pos = self._read("wall", h["numwalls"], WALL_SIZE, WALL_FMT, WALL_NAMES,
                                     (rev * SEC_SIZE) | HDR_KEY, data, pos)
        self.sprites, pos = self._read("sprite", h["numsprites"], SPR_SIZE, SPR_FMT, SPR_NAMES,
                                       (rev * SPR_SIZE) | HDR_KEY, data, pos)
        self.end_pos = pos
        self.stored_crc = struct.unpack_from("<I", data, len(data) - 4)[0]
        self.computed_crc = zlib.crc32(data[:-4]) & 0xFFFFFFFF

    def _read(self, kind, n, size, fmt, names, key, data, pos):
        out = []
        esz = self.ext_size[kind]
        for i in range(n):
            if pos + size > len(data):
                raise MapError("%s %d runs past end" % (kind, i))
            vals = struct.unpack(fmt, crypt(data[pos:pos + size], key))
            pos += size
            ext = None
            if vals[names.index("extra")] > 0:
                ext = data[pos:pos + esz]
                pos += esz
                self.ext_counts[kind] += 1
                self.ext_bytes[kind] += esz
            out.append(Rec(names, vals, i, ext))
        return out, pos


def load(path):
    with open(path, "rb") as f:
        return BloodMap(f.read())
