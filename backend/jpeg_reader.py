"""
Reads a JPEG camera picture with the standard library alone, for the layer-one check (layer_check.py).

It reads what printer cameras write: baseline and extended sequential JPEG (SOF0, SOF1), 8 bits, grey or
YCbCr with any sampling factors, restart markers. A progressive file is refused in words. `scale` 2, 4 or 8
keeps only the lowest frequencies of each 8 by 8 block and gives a picture that many times smaller, several
times faster than the whole picture and plenty for areas a few millimetres across. tests/test_jpeg_reader.py
compares it with pictures made by another encoder.
"""

import math
import re

# a 4000 x 3000 picture; anything bigger is not a camera on a printer
MAX_PIXELS = 12_000_000
MAX_BYTES = 8 * 1024 * 1024

# Zigzag position to row-major position in the 8 x 8 block.
_ZIGZAG = (
    0, 1, 8, 16, 9, 2, 3, 10, 17, 24, 32, 25, 18, 11, 4, 5,
    12, 19, 26, 33, 40, 48, 41, 34, 27, 20, 13, 6, 7, 14, 21, 28,
    35, 42, 49, 56, 57, 50, 43, 36, 29, 22, 15, 23, 30, 37, 44, 51,
    58, 59, 52, 45, 38, 31, 39, 46, 53, 60, 61, 54, 47, 55, 62, 63)

_MARKER = re.compile(rb"\xff[^\x00\xd0-\xd7\xff]")
_RESTART = re.compile(rb"\xff[\xd0-\xd7]")

_CR_R = [int(round(1.402 * (i - 128))) for i in range(256)]
_CB_B = [int(round(1.772 * (i - 128))) for i in range(256)]
_CB_G = [-0.344136 * (i - 128) for i in range(256)]
_CR_G = [-0.714136 * (i - 128) for i in range(256)]


def _clamp(v):
    return 0 if v < 0 else 255 if v > 255 else v


class Picture:
    """A decoded picture, `width` by `height` after scaling; `full` is the camera's own size."""

    def __init__(self, width, height, full, planes):
        self.width = width
        self.height = height
        self.full = full
        # [(bytearray, stride, num_x, den_x, num_y, den_y)]: Y, then Cb and Cr if colour
        self.planes = planes

    def pixel(self, x, y):
        """(r, g, b) at a point of the (scaled) picture."""
        data, stride, nx, dx, ny, dy = self.planes[0]
        luma = data[(y * ny // dy) * stride + x * nx // dx]
        if len(self.planes) == 1:
            return luma, luma, luma
        data, stride, nx, dx, ny, dy = self.planes[1]
        cb = data[(y * ny // dy) * stride + x * nx // dx]
        data, stride, nx, dx, ny, dy = self.planes[2]
        cr = data[(y * ny // dy) * stride + x * nx // dx]
        return (_clamp(luma + _CR_R[cr]), _clamp(luma + int(round(_CB_G[cb] + _CR_G[cr]))),
                _clamp(luma + _CB_B[cb]))

    def rgb(self):
        """The whole picture as packed R, G, B bytes."""
        out = bytearray(self.width * self.height * 3)
        i = 0
        for y in range(self.height):
            for x in range(self.width):
                out[i], out[i + 1], out[i + 2] = self.pixel(x, y)
                i += 3
        return out


# Cameras that stream Motion JPEG often leave the decoding tables out and count on the standard ones from the JPEG
# standard (ITU-T T.81, Annex K.3). These are the four of them, written as a DHT segment holds them.
_STANDARD_TABLES = bytes.fromhex(
    "0000010501010101010100000000000000000102030405060708090a0b"
    "100002010303020403050504040000017d01020300041105122131410613516107227114328191a1082342b1c11552d1"
    "f02433627282090a161718191a25262728292a3435363738393a434445464748494a535455565758595a636465666768"
    "696a737475767778797a838485868788898a92939495969798999aa2a3a4a5a6a7a8a9aab2b3b4b5b6b7b8b9bac2c3c4"
    "c5c6c7c8c9cad2d3d4d5d6d7d8d9dae1e2e3e4e5e6e7e8e9eaf1f2f3f4f5f6f7f8f9fa"
    "0100030101010101010101010000000000000102030405060708090a0b"
    "1100020102040403040705040400010277000102031104052131061241510761711322328108144291a1b1c109233352"
    "f0156272d10a162434e125f11718191a262728292a35363738393a434445464748494a535455565758595a6364656667"
    "68696a737475767778797a82838485868788898a92939495969798999aa2a3a4a5a6a7a8a9aab2b3b4b5b6b7b8b9bac2"
    "c3c4c5c6c7c8c9cad2d3d4d5d6d7d8d9dae2e3e4e5e6e7e8e9eaf2f3f4f5f6f7f8f9fa")


def _huffman(counts, values):
    """A 16-bit peek table: entry = (symbol << 8) | code length."""
    table = [0] * 65536
    code = 0
    k = 0
    for length in range(1, 17):
        for _ in range(counts[length - 1]):
            start = code << (16 - length)
            span = 1 << (16 - length)
            if start + span > 65536 or k >= len(values):
                raise ValueError("The camera picture has a damaged code table")
            table[start:start + span] = [(values[k] << 8) | length] * span
            k += 1
            code += 1
        code <<= 1
    return table


def _read_tables(body, dc_tables, ac_tables):
    """The Huffman tables of one DHT segment (or of the standard set) into the two dictionaries."""
    i = 0
    while i < len(body):
        kind, ident = body[i] >> 4, body[i] & 15
        counts = list(body[i + 1:i + 17])
        total = sum(counts)
        values = list(body[i + 17:i + 17 + total])
        i += 17 + total
        (ac_tables if kind else dc_tables)[ident] = _huffman(counts, values)


def _fill_standard(dc_tables, ac_tables):
    """Adds the standard tables for any number the picture left out; the picture's own tables win."""
    dc, ac = {}, {}
    _read_tables(_STANDARD_TABLES, dc, ac)
    for found, standard in ((dc_tables, dc), (ac_tables, ac)):
        for ident, table in standard.items():
            found.setdefault(ident, table)


def _basis(n):
    """The reduced inverse transform: sample x from frequency u, for an n by n output of an 8 by 8 block."""
    return [[
        0.5 * (math.sqrt(0.5) if u == 0 else 1.0) * math.cos((2 * x + 1) * u * math.pi / (2 * n))
        for u in range(n)
    ]
            for x in range(n)]


def _idct4(b):
    c, d, e = 0.35355339059327373, 0.46193976625564337, 0.19134171618254492
    t = [0.0] * 16
    for col in range(4):
        f0, f1, f2, f3 = b[col], b[4 + col], b[8 + col], b[12 + col]
        e0, e1 = c * (f0 + f2), c * (f0 - f2)
        o0, o1 = d * f1 + e * f3, e * f1 - d * f3
        t[col], t[4 + col], t[8 + col], t[12 + col] = e0 + o0, e1 + o1, e1 - o1, e0 - o0
    out = [0] * 16
    for row in (0, 4, 8, 12):
        f0, f1, f2, f3 = t[row], t[row + 1], t[row + 2], t[row + 3]
        e0, e1 = c * (f0 + f2), c * (f0 - f2)
        o0, o1 = d * f1 + e * f3, e * f1 - d * f3
        v0, v1, v2, v3 = (
            int(e0 + o0 + 128.5),
            int(e1 + o1 + 128.5),
            int(e1 - o1 + 128.5),
            int(e0 - o0 + 128.5),
        )
        out[row] = 0 if v0 < 0 else 255 if v0 > 255 else v0
        out[row + 1] = 0 if v1 < 0 else 255 if v1 > 255 else v1
        out[row + 2] = 0 if v2 < 0 else 255 if v2 > 255 else v2
        out[row + 3] = 0 if v3 < 0 else 255 if v3 > 255 else v3
    return out


def _idct(b, n, basis):
    if n == 4:
        return _idct4(b)
    t = [sum(basis[x][u] * b[u * n + col] for u in range(n)) for x in range(n) for col in range(n)]
    out = []
    for y in range(n):
        row = t[y * n:y * n + n]
        for x in range(n):
            out.append(_clamp(int(math.floor(sum(basis[x][u] * row[u] for u in range(n)) + 128.5))))
    return out


def _parse(data):
    """The headers: tables, frame, restart interval and where the entropy-coded data starts."""
    if len(data) > MAX_BYTES or data[:2] != b"\xff\xd8":
        raise ValueError("The camera gave something that is not a JPEG picture")
    quant, dc_tables, ac_tables = {}, {}, {}
    frame = None
    restart = 0
    pos = 2
    while pos + 4 <= len(data):
        if data[pos] != 0xFF:
            raise ValueError("The camera picture is damaged")
        while pos + 1 < len(data) and data[pos + 1] == 0xFF:
            pos += 1
        marker = data[pos + 1]
        pos += 2
        if marker in (0x01, 0xD8) or 0xD0 <= marker <= 0xD7:
            continue
        if marker == 0xD9:
            break
        length = (data[pos] << 8) | data[pos + 1]
        body = data[pos + 2:pos + length]
        pos += length
        if marker == 0xDB:
            i = 0
            while i < len(body):
                precision, ident = body[i] >> 4, body[i] & 15
                i += 1
                if precision:
                    quant[ident] = [(body[i + 2 * k] << 8) | body[i + 2 * k + 1] for k in range(64)]
                    i += 128
                else:
                    quant[ident] = list(body[i:i + 64])
                    i += 64
        elif marker == 0xC4:
            _read_tables(body, dc_tables, ac_tables)
        elif marker in (0xC0, 0xC1):
            if body[0] != 8:
                raise ValueError("Only 8-bit camera pictures are read")
            height, width, parts = (body[1] << 8) | body[2], (body[3] << 8) | body[4], body[5]
            if parts not in (1, 3) or not width or not height or width * height > MAX_PIXELS:
                raise ValueError("This camera picture's size or colours are not read")
            comps = []
            for c in range(parts):
                ident, sampling, q = body[6 + 3 * c], body[7 + 3 * c], body[8 + 3 * c]
                comps.append({"id": ident, "h": sampling >> 4, "v": sampling & 15, "q": q})
            frame = (width, height, comps)
        elif 0xC2 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            raise ValueError(
                "The camera writes a progressive JPEG, which the layer check does not read")
        elif marker == 0xDD:
            restart = (body[0] << 8) | body[1]
        elif marker == 0xDA:
            if frame is None:
                raise ValueError("The camera picture is damaged")
            count = body[0]
            if count != len(frame[2]):
                raise ValueError("This camera picture's layout is not read")
            for s in range(count):
                ident, tables = body[1 + 2 * s], body[2 + 2 * s]
                comp = next((c for c in frame[2] if c["id"] == ident), None)
                if comp is None:
                    raise ValueError("The camera picture is damaged")
                if tables >> 4 not in dc_tables or tables & 15 not in ac_tables:
                    _fill_standard(dc_tables, ac_tables)
                comp["dc"], comp["ac"] = dc_tables[tables >> 4], ac_tables[tables & 15]
            for comp in frame[2]:
                comp["quant"] = quant[comp["q"]]
            return frame, restart, pos
    raise ValueError("The camera picture ends before its image data")


def decode(data, scale=1):
    """A Picture from JPEG bytes, `scale` (1, 2, 4 or 8) times smaller than the camera's own."""
    if scale not in (1, 2, 4, 8):
        raise ValueError("scale is 1, 2, 4 or 8")
    try:
        return _decode(bytes(data), scale)
    except (IndexError, KeyError, ZeroDivisionError, TypeError):
        raise ValueError("The camera picture is damaged") from None


def _decode(data, scale):
    (width, height, comps), restart, start = _parse(data)
    n = 8 // scale
    basis = _basis(n)
    hmax, vmax = max(c["h"] for c in comps), max(c["v"] for c in comps)
    if not (1 <= hmax <= 4 and 1 <= vmax <= 4) or any(c["h"] < 1 or c["v"] < 1 for c in comps):
        raise ValueError("This camera picture's layout is not read")
    mcus_x, mcus_y = (width + 8 * hmax - 1) // (8 * hmax), (height + 8 * vmax - 1) // (8 * vmax)
    keep = []
    for k in range(64):
        row, col = divmod(_ZIGZAG[k], 8)
        keep.append(row * n + col if row < n and col < n else -1)
    for comp in comps:
        comp["stride"] = mcus_x * comp["h"] * n
        comp["plane"] = bytearray(comp["stride"] * mcus_y * comp["v"] * n)

    found = _MARKER.search(data, start)
    segment = data[start:found.start() if found else len(data)]
    chunks = [c.replace(b"\xff\x00", b"\xff") for c in _RESTART.split(segment)]
    per_chunk = restart or (mcus_x * mcus_y)
    mcu = 0
    total = mcus_x * mcus_y
    for chunk in chunks:
        if mcu >= total:
            break
        count = min(per_chunk, total - mcu)
        _scan(chunk, comps, mcu, count, mcus_x, n, keep, basis)
        mcu += count
    if mcu < total:
        raise ValueError("The camera picture is cut short")

    out_w, out_h = -(-width * n // 8), -(-height * n // 8)
    planes = [(c["plane"], c["stride"], c["h"], hmax, c["v"], vmax) for c in comps]
    return Picture(out_w, out_h, (width, height), planes)


def _scan(data, comps, first, count, mcus_x, n, keep, basis):
    """`count` MCUs from one restart interval's bytes (already unstuffed)."""
    size = len(data)
    pos = 0
    acc = 0
    nb = 0
    preds = [0] * len(comps)
    nn = n * n
    for mcu in range(first, first + count):
        my, mx = divmod(mcu, mcus_x)
        for ci, comp in enumerate(comps):
            dc_table, ac_table, quant = comp["dc"], comp["ac"], comp["quant"]
            stride, plane = comp["stride"], comp["plane"]
            for by in range(comp["v"]):
                for bx in range(comp["h"]):
                    # DC: the difference from the last block of this component.
                    if nb < 16:
                        while nb <= 24:
                            acc = ((acc << 8) | (data[pos] if pos < size else 0xFF)) & 0xFFFFFFFF
                            pos += 1
                            nb += 8
                    entry = dc_table[(acc >> (nb - 16)) & 0xFFFF]
                    length = entry & 0xFF
                    if not length:
                        raise ValueError("The camera picture is damaged")
                    nb -= length
                    bits = entry >> 8
                    if bits:
                        if nb < bits:
                            while nb <= 24:
                                acc = ((acc << 8) |
                                       (data[pos] if pos < size else 0xFF)) & 0xFFFFFFFF
                                pos += 1
                                nb += 8
                        value = (acc >> (nb - bits)) & ((1 << bits) - 1)
                        nb -= bits
                        if value < (1 << (bits - 1)):
                            value -= (1 << bits) - 1
                        preds[ci] += value
                    block = [0] * nn
                    block[0] = preds[ci] * quant[0]
                    flat = True
                    k = 1
                    while k < 64:
                        if nb < 16:
                            while nb <= 24:
                                acc = ((acc << 8) |
                                       (data[pos] if pos < size else 0xFF)) & 0xFFFFFFFF
                                pos += 1
                                nb += 8
                        entry = ac_table[(acc >> (nb - 16)) & 0xFFFF]
                        length = entry & 0xFF
                        if not length:
                            raise ValueError("The camera picture is damaged")
                        nb -= length
                        symbol = entry >> 8
                        bits = symbol & 15
                        if not bits:
                            if symbol != 0xF0:
                                break                     # end of block
                            k += 16
                            continue
                        k += symbol >> 4
                        if nb < bits:
                            while nb <= 24:
                                acc = ((acc << 8) |
                                       (data[pos] if pos < size else 0xFF)) & 0xFFFFFFFF
                                pos += 1
                                nb += 8
                        value = (acc >> (nb - bits)) & ((1 << bits) - 1)
                        nb -= bits
                        if k < 64:
                            index = keep[k]
                            if index >= 0:
                                if value < (1 << (bits - 1)):
                                    value -= (1 << bits) - 1
                                block[index] = value * quant[k]
                                flat = False
                        k += 1
                    top = (my * comp["v"] + by) * n * stride + (mx * comp["h"] + bx) * n
                    if flat:
                        level = (block[0] + 4 >> 3) + 128
                        row = bytes((0 if level < 0 else 255 if level > 255 else level,)) * n
                        for y in range(n):
                            plane[top + y * stride:top + y * stride + n] = row
                    else:
                        samples = _idct(block, n, basis)
                        for y in range(n):
                            plane[top + y * stride : top + y * stride + n] = bytes(
                                samples[y * n : y * n + n]
                            )
