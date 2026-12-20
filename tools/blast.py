"""Pure-Python PKWARE DCL "explode" decompressor (written from the algorithm).

Stream: byte0 = literal mode (0 raw 8-bit literals, 1 Huffman-coded literals),
byte1 = dictionary bits (4..6). Then, LSB-first bit stream of items:
  bit 0 -> literal; bit 1 -> match: length symbol (Huffman, + extra bits),
  end code when length == 519; then distance (6-bit Huffman symbol + low bits).
All Huffman codes are canonical (by length, then symbol), sent with inverted bits.
"""

class BlastError(Exception):
    pass

# Code length tables, run-length packed: low nibble = code length,
# high nibble + 1 = repeat count.
_LIT = bytes([11,124,8,7,28,7,188,13,76,4,10,8,12,10,12,10,8,23,8,9,7,6,7,8,7,6,55,8,23,24,12,11,7,9,11,12,6,7,22,5,7,24,6,11,9,6,7,22,7,11,38,7,9,8,25,11,8,11,9,12,8,12,5,38,5,38,5,11,7,5,6,21,6,10,53,8,7,24,10,27,44,253,253,253,252,252,252,13,12,45,12,45,12,61,12,45,44,173])
_LEN = bytes([2,35,36,53,38,23])
_DIST = bytes([2,20,53,230,247,151,248])
_LBASE = (3,2,4,5,6,7,8,9,10,12,16,24,40,72,136,264)
_LEXTRA = (0,0,0,0,0,0,0,0,1,2,3,4,5,6,7,8)


def _lengths(packed, nsym):
    out = []
    for b in packed:
        out.extend([b & 15] * ((b >> 4) + 1))
    if len(out) != nsym:
        raise AssertionError("bad table")
    return out


def _build(lengths):
    """Return (table, maxlen). table[idx] = (symbol << 4) | codelen, idx = next
    maxlen stream bits (LSB-first)."""
    maxlen = max(lengths)
    count = [0] * (maxlen + 1)
    for l in lengths:
        count[l] += 1
    # Kraft completeness check
    if sum(count[l] << (maxlen - l) for l in range(1, maxlen + 1)) != 1 << maxlen:
        raise AssertionError("incomplete/oversubscribed code table")
    syms = sorted((l, s) for s, l in enumerate(lengths) if l)
    table = [0] * (1 << maxlen)
    code = 0
    prev = syms[0][0]
    for l, s in syms:
        code <<= (l - prev)
        prev = l
        # stream bits: MSB of code first, each inverted
        v = 0
        for i in range(l):
            bit = ((code >> (l - 1 - i)) & 1) ^ 1
            v |= bit << i
        ent = (s << 4) | l
        step = 1 << l
        for idx in range(v, 1 << maxlen, step):
            table[idx] = ent
        code += 1
    return table, maxlen


_LITT, _LITM = _build(_lengths(_LIT, 256))
_LENT, _LENM = _build(_lengths(_LEN, 16))
_DISTT, _DISTM = _build(_lengths(_DIST, 64))


def explode(src, offset=0, limit=None):
    """Decompress one DCL stream from src[offset:limit].
    Returns (data, bytes_consumed). bytes_consumed counts whole bytes touched
    (header + stream up to and including the byte holding the last end-code bit)."""
    end = len(src) if limit is None else limit
    if end - offset < 3:
        raise BlastError("stream too short")
    lit = src[offset]
    dbits = src[offset + 1]
    if lit not in (0, 1):
        raise BlastError("bad literal-mode byte %d" % lit)
    if not 4 <= dbits <= 6:
        raise BlastError("bad dictionary bits %d" % dbits)
    pos = offset + 2
    bitbuf = 0
    nbits = 0
    out = bytearray()
    litt, litm, lent, lenm, dt, dm = _LITT, _LITM, _LENT, _LENM, _DISTT, _DISTM
    litmask = (1 << litm) - 1
    lenmask = (1 << lenm) - 1
    dmask = (1 << dm) - 1
    lbase, lextra = _LBASE, _LEXTRA
    append = out.append
    try:
        while True:
            if nbits < 40:
                chunk = src[pos:pos + 8]
                if pos + 8 > end:
                    chunk = src[pos:end]
                n = len(chunk)
                if n:
                    bitbuf |= int.from_bytes(chunk, "little") << nbits
                    nbits += 8 * n
                    pos += n
            if nbits < 1:
                raise BlastError("unexpected end of stream")
            if not bitbuf & 1:
                # literal
                bitbuf >>= 1
                nbits -= 1
                if lit:
                    e = litt[bitbuf & litmask]
                    l = e & 15
                    if l == 0 or l > nbits:
                        raise BlastError("bad literal code / truncated")
                    bitbuf >>= l
                    nbits -= l
                    append(e >> 4)
                else:
                    if nbits < 8:
                        raise BlastError("truncated literal")
                    append(bitbuf & 255)
                    bitbuf >>= 8
                    nbits -= 8
                continue
            bitbuf >>= 1
            nbits -= 1
            e = lent[bitbuf & lenmask]
            l = e & 15
            if l == 0 or l > nbits:
                raise BlastError("bad length code / truncated")
            bitbuf >>= l
            nbits -= l
            sym = e >> 4
            ex = lextra[sym]
            if ex:
                if ex > nbits:
                    raise BlastError("truncated length extra")
                ln = lbase[sym] + (bitbuf & ((1 << ex) - 1))
                bitbuf >>= ex
                nbits -= ex
            else:
                ln = lbase[sym]
            if ln == 519:
                break
            e = dt[bitbuf & dmask]
            l = e & 15
            if l == 0 or l > nbits:
                raise BlastError("bad distance code / truncated")
            bitbuf >>= l
            nbits -= l
            db = 2 if ln == 2 else dbits
            if db > nbits:
                raise BlastError("truncated distance")
            dist = ((e >> 4) << db) + (bitbuf & ((1 << db) - 1)) + 1
            bitbuf >>= db
            nbits -= db
            olen = len(out)
            if dist > olen:
                raise BlastError("distance %d too far back (have %d)" % (dist, olen))
            if dist >= ln:
                out += out[olen - dist:olen - dist + ln]
            else:
                pat = out[olen - dist:]
                out += (pat * (ln // dist + 1))[:ln]
    except IndexError:
        raise BlastError("internal table index error (corrupt stream)")
    # pos counts bytes loaded; give back whole unread bytes
    consumed = pos - offset - (nbits // 8)
    return bytes(out), consumed
