"""
A small QR code maker (byte mode, medium error correction, versions 1 to 9), written for the printer screen so a
phone can open an address without typing it. Standard library only. Follows the QR code standard (ISO/IEC 18004).
"""

# version: (ecc codewords per block, [(block count, data codewords per block), ...]) for level M
_BLOCKS = {
    1: (10, [(1, 16)]),
    2: (16, [(1, 28)]),
    3: (26, [(1, 44)]),
    4: (18, [(2, 32)]),
    5: (24, [(2, 43)]),
    6: (16, [(4, 27)]),
    7: (18, [(4, 31)]),
    8: (22, [(2, 38), (2, 39)]),
    9: (22, [(3, 36), (2, 37)]),
}
_ALIGN = {
    1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30], 6: [6, 34], 7: [6, 22, 38],
    8: [6, 24, 42], 9: [6, 26, 46]
}
_REMAINDER = {1: 0, 2: 7, 3: 7, 4: 7, 5: 7, 6: 7, 7: 0, 8: 0, 9: 0}

_EXP = [0] * 512
_LOG = [0] * 256
_v = 1
for _i in range(255):
    _EXP[_i] = _v
    _LOG[_v] = _i
    _v <<= 1
    if _v & 0x100:
        _v ^= 0x11D
for _i in range(255, 512):
    _EXP[_i] = _EXP[_i - 255]


def _gmul(a, b):
    return 0 if a == 0 or b == 0 else _EXP[_LOG[a] + _LOG[b]]


def _rs_ecc(data, n):
    gen = [1]
    for i in range(n):
        nxt = [0] * (len(gen) + 1)
        for j, g in enumerate(gen):
            nxt[j] ^= g
            nxt[j + 1] ^= _gmul(g, _EXP[i])
        gen = nxt
    rem = [0] * n
    for byte in data:
        factor = byte ^ rem[0]
        rem = rem[1:] + [0]
        for j in range(n):
            rem[j] ^= _gmul(gen[j + 1], factor)
    return rem


def _capacity(v):
    return sum(c * d for c, d in _BLOCKS[v][1])


def _codewords(data, v):
    bits = []

    def put(val, n):
        for i in range(n - 1, -1, -1):
            bits.append((val >> i) & 1)
    put(0b0100, 4)
    put(len(data), 8)
    for b in data:
        put(b, 8)
    cap = _capacity(v) * 8
    put(0, min(4, cap - len(bits)))
    while len(bits) % 8:
        bits.append(0)
    words = [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
    pad = 0xEC
    while len(words) < _capacity(v):
        words.append(pad)
        pad = 0x11 if pad == 0xEC else 0xEC
    ecc_n, groups = _BLOCKS[v]
    blocks, pos = [], 0
    for count, size in groups:
        for _ in range(count):
            blocks.append(words[pos:pos + size])
            pos += size
    eccs = [_rs_ecc(b, ecc_n) for b in blocks]
    out = []
    for i in range(max(len(b) for b in blocks)):
        out += [b[i] for b in blocks if i < len(b)]
    for i in range(ecc_n):
        out += [e[i] for e in eccs]
    return out


def _format_bits(mask):
    data = (0 << 3) | mask          # level M = 00
    rem = data
    for _ in range(10):
        rem = (rem << 1) ^ ((rem >> 9) * 0x537)
    return ((data << 10) | rem) ^ 0x5412


def _version_bits(v):
    rem = v
    for _ in range(12):
        rem = (rem << 1) ^ ((rem >> 11) * 0x1F25)
    return (v << 12) | rem


_MASKS = [
    lambda x, y: (x + y) % 2 == 0,
    lambda x, y: y % 2 == 0,
    lambda x, y: x % 3 == 0,
    lambda x, y: (x + y) % 3 == 0,
    lambda x, y: (x // 3 + y // 2) % 2 == 0,
    lambda x, y: x * y % 2 + x * y % 3 == 0,
    lambda x, y: (x * y % 2 + x * y % 3) % 2 == 0,
    lambda x, y: ((x + y) % 2 + x * y % 3) % 2 == 0,
]


def _build(v, words, mask):
    size = 17 + 4 * v
    m = [[0] * size for _ in range(size)]
    fn = [[False] * size for _ in range(size)]

    def setf(x, y, on):
        m[y][x] = 1 if on else 0
        fn[y][x] = True
    for i in range(size):
        setf(6, i, i % 2 == 0)
        setf(i, 6, i % 2 == 0)
    for cx, cy in ((3, 3), (size - 4, 3), (3, size - 4)):
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                x, y = cx + dx, cy + dy
                if 0 <= x < size and 0 <= y < size:
                    d = max(abs(dx), abs(dy))
                    setf(x, y, d not in (2, 4))
    pos = _ALIGN[v]
    for i, ay in enumerate(pos):
        for j, ax in enumerate(pos):
            if ((i == 0 and j == 0) or (i == 0 and j == len(pos) - 1)
                    or (i == len(pos) - 1 and j == 0)):
                continue
            for dy in range(-2, 3):
                for dx in range(-2, 3):
                    setf(ax + dx, ay + dy, max(abs(dx), abs(dy)) != 1)
    # reserve format areas (written after masking)
    fb = _format_bits(mask)

    def bit(val, i):
        return (val >> i) & 1
    for i in range(6):
        setf(8, i, bit(fb, i))
    setf(8, 7, bit(fb, 6))
    setf(8, 8, bit(fb, 7))
    setf(7, 8, bit(fb, 8))
    for i in range(9, 15):
        setf(14 - i, 8, bit(fb, i))
    for i in range(8):
        setf(size - 1 - i, 8, bit(fb, i))
    for i in range(8, 15):
        setf(8, size - 15 + i, bit(fb, i))
    setf(8, size - 8, True)
    if v >= 7:
        vb = _version_bits(v)
        for i in range(18):
            a, b = size - 11 + i % 3, i // 3
            setf(a, b, bit(vb, i))
            setf(b, a, bit(vb, i))
    bits = []
    for w in words:
        bits += [(w >> (7 - k)) & 1 for k in range(8)]
    bits += [0] * _REMAINDER[v]
    i = 0
    right = size - 1
    while right >= 1:
        if right == 6:
            right = 5
        for vert in range(size):
            for j in range(2):
                x = right - j
                upward = ((right + 1) & 2) == 0
                y = size - 1 - vert if upward else vert
                if not fn[y][x] and i < len(bits):
                    m[y][x] = bits[i]
                    i += 1
        right -= 2
    f = _MASKS[mask]
    for y in range(size):
        for x in range(size):
            if not fn[y][x] and f(x, y):
                m[y][x] ^= 1
    return m


def _penalty(m):
    n = len(m)
    score = 0
    for lines in (m, [list(col) for col in zip(*m)]):
        for row in lines:
            run, prev = 0, None
            for v in row:
                if v == prev:
                    run += 1
                else:
                    if run >= 5:
                        score += 3 + run - 5
                    run, prev = 1, v
            if run >= 5:
                score += 3 + run - 5
    for y in range(n - 1):
        for x in range(n - 1):
            if m[y][x] == m[y][x + 1] == m[y + 1][x] == m[y + 1][x + 1]:
                score += 3
    dark = sum(map(sum, m))
    score += abs(dark * 20 - n * n * 10) // (n * n) * 10
    return score


def encode(text):
    """A list of rows (1 = dark) for text, or None when it is too long for version 9."""
    data = str(text).encode("utf-8")
    for v in range(1, 10):
        if len(data) + 2 <= _capacity(v):
            words = _codewords(data, v)
            best = min((_build(v, words, k) for k in range(8)), key=_penalty)
            return best
    return None
