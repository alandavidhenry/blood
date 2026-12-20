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
Extended records: .ext = raw bytes, .xd = decoded dict (see XSECTOR_FIELDS etc.).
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


# ---- Extended (Blood) records: bit-packed, LSB first (BitReader semantics: bit i of
# the value is the next bit in the stream; byte 0 bit 0 is first). Field order/widths
# come from NBlood dbLoadMap (reference), NOT from the bytes; the bytes confirm them via
# the size sum and the reference==owner-index check (see validate_map.py).
# (name, bits, signed)
def _f(spec):
    out = []
    for it in spec.split(","):
        n, b = it.split()
        sg = b.startswith("s")
        out.append((n, int(b.lstrip("s")), sg))
    return tuple(out)


XSECTOR_FIELDS = _f(
    "reference s14,state 1,busy 17,data 16,txID 10,busyWaveA 3,busyWaveB 3,rxID 10,command 8,"
    "triggerOn 1,triggerOff 1,busyTimeA 12,waitTimeA 12,restState 1,interruptable 1,amplitude s8,"
    "freq 8,reTriggerA 1,reTriggerB 1,phase 8,wave 4,shadeAlways 1,shadeFloor 1,shadeCeiling 1,"
    "shadeWalls 1,shade s8,panAlways 1,panFloor 1,panCeiling 1,Drag 1,Underwater 1,Depth 3,"
    "panVel 8,panAngle 11,unused1 1,decoupled 1,triggerOnce 1,isTriggered 1,Key 3,Push 1,"
    "Vector 1,Reserved 1,Enter 1,Exit 1,Wallpush 1,color 1,unused2 1,busyTimeB 12,waitTimeB 12,"
    "stopOn 1,stopOff 1,ceilpal 4,offCeilZ s32,onCeilZ s32,offFloorZ s32,onFloorZ s32,"
    "marker0 16,marker1 16,Crush 1,ceilXPanFrac 8,ceilYPanFrac 8,floorXPanFrac 8,damageType 3,"
    "floorpal 4,floorYPanFrac 8,locked 1,windVel 10,windAng 11,windAlways 1,dudeLockout 1,"
    "bobTheta 11,bobZRange 5,bobSpeed s12,bobAlways 1,bobFloor 1,bobCeiling 1,bobRotate 1")
XWALL_FIELDS = _f(
    "reference s14,state 1,busy 17,data s16,txID 10,unused1 6,rxID 10,command 8,triggerOn 1,"
    "triggerOff 1,busyTime 12,waitTime 12,restState 1,interruptable 1,panAlways 1,panXVel s8,"
    "panYVel s8,decoupled 1,triggerOnce 1,isTriggered 1,key 3,triggerPush 1,triggerVector 1,"
    "triggerTouch 1,unused2 2,xpanFrac 8,ypanFrac 8,locked 1,dudeLockout 1,unused3 4,unused4 32")
XSPRITE_FIELDS = _f(
    "reference s14,state 1,busy 17,txID 10,rxID 10,command 8,triggerOn 1,triggerOff 1,wave 2,"
    "busyTime 12,waitTime 12,restState 1,Interruptable 1,unused1 2,respawnPending 2,unused2 1,"
    "lT 1,dropMsg 8,Decoupled 1,triggerOnce 1,isTriggered 1,key 3,Push 1,Vector 1,Impact 1,"
    "Pickup 1,Touch 1,Sight 1,Proximity 1,unused3 2,lSkill 5,lS 1,lB 1,lC 1,DudeLockout 1,"
    "data1 s16,data2 s16,data3 s16,goalAng 11,dodgeDir s2,locked 1,medium 2,respawn 2,data4 16,"
    "unused4 6,lockMsg 8,health 12,dudeDeaf 1,dudeAmbush 1,dudeGuard 1,dudeFlag4 1,target s16,"
    "targetX s32,targetY s32,targetZ s32,burnTime 16,burnSource s16,height 16,stateTimer 16,"
    "skipped32 32")
EXT_FIELDS = {"sector": XSECTOR_FIELDS, "wall": XWALL_FIELDS, "sprite": XSPRITE_FIELDS}
EXT_DECLARED_SIZE = {"sector": 60, "wall": 24, "sprite": 56}


def field_bits(kind):
    return sum(b for _, b, _ in EXT_FIELDS[kind])


def decode_ext(kind, raw):
    """Decode a raw extended record to an ordered dict. Raises MapError if the field
    widths do not fit exactly in the record."""
    need = field_bits(kind)
    if need != 8 * len(raw):
        raise MapError("%s ext: field widths sum %d bits != 8*%d" % (kind, need, len(raw)))
    big = int.from_bytes(raw, "little")  # LSB-first stream == little-endian integer
    out, pos = {}, 0
    for name, bits, signed in EXT_FIELDS[kind]:
        v = (big >> pos) & ((1 << bits) - 1)
        if signed and v >> (bits - 1):
            v -= 1 << bits
        out[name] = v
        pos += bits
    return out


# Blood's names for base fields (db.cpp / endian block: sector.type, wall.type, sprite.type
# are the lotag slot; hitag slot is `hitag` (sector, wall) or `flags` (sprite); sprite xvel
# slot is `index`, zvel slot is `inittype`; sector `filler` slot is fogpal, sprite `filler`
# slot is `blend`).
BLOOD_ALIASES = {
    "sector": {"lotag": "type", "filler": "fogpal"},
    "wall": {"lotag": "type"},
    "sprite": {"lotag": "type", "hitag": "flags", "xvel": "index", "zvel": "inittype",
               "filler": "blend"},
}


class MapError(Exception):
    pass


class Rec:
    """Simple record: base fields as attributes, plus .index and .ext (bytes or None)."""
    __slots__ = ("index", "ext", "xd", "_names", "__dict__")

    def __init__(self, names, values, index, ext, xd=None):
        self.index = index
        self.ext = ext
        self.xd = xd  # decoded extended record (dict) or None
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
            ext = xd = None
            if vals[names.index("extra")] > 0:
                ext = data[pos:pos + esz]
                pos += esz
                xd = decode_ext(kind, ext)
                self.ext_counts[kind] += 1
                self.ext_bytes[kind] += esz
            out.append(Rec(names, vals, i, ext, xd))
        return out, pos


def load(path):
    with open(path, "rb") as f:
        return BloodMap(f.read())
