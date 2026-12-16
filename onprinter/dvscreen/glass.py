"""
Glass panels that behave like glass, worked out from the look's own wall (the screen draws the wall itself, so it
knows exactly what sits behind every panel):

1. Backdrop blur with a colour lift: the wall is shrunk, blurred, made a little more saturated and grown back once
   per look ("frost"). A panel shows the frost behind it, so the wall's glow and lines show through softly.
2. Edge lensing: within a few pixels of the edge, each pixel shows the frost from a little further out, so the wall
   visibly bends round the panel's edge the way it does through a thick pane.
3. A highlight: the top of the panel catches light and fades down, strongest on the light-facing top edge.
4. A bright rim: a one-pixel edge, brighter on top, faint at the sides, moderate at the bottom.
5. Two shadows: a tight contact shadow and a wider soft one under the panel, so it sits above the wall.

Everything is worked out once per look and panel size and kept, then copied a row at a time each frame, so the
printer pays for the maths only the first time a panel appears. Panels that sit on other panels (a button in a
card) stay plain fills: glass cannot see other glass, so nested parts share one surface.
"""

import math

_FROST = {}
_TILES = {}
_LIFT = {}


def _lift_table(k):
    t = _LIFT.get(k)
    if t is None:
        t = _LIFT[k] = bytes(min(255, v + k) for v in range(256))
    return t


def _blur_line(vals, n, r):
    """One pass of a running-sum box blur over a list (edges clamp)."""
    out = [0.0] * n
    acc = vals[0] * (r + 1) + sum(vals[min(n - 1, i)] for i in range(1, r + 1))
    for i in range(n):
        out[i] = acc / (2 * r + 1)
        acc += vals[min(n - 1, i + r + 1)] - vals[max(0, i - r)]
    return out


def frost(wall_key, wall_buf, w, h, order, tint, strength, saturation=1.45, scale=4):
    """The wall blurred, a little more colourful and tinted, at full size, in the canvas's byte order."""
    key = (wall_key, tint, round(strength, 3), saturation)
    got = _FROST.get(key)
    if got is not None:
        return got
    sw, sh = w // scale, h // scale
    ch = [[0.0] * (sw * sh) for _ in range(3)]
    area = scale * scale
    for sy in range(sh):
        for sx in range(sw):
            tot = [0, 0, 0]
            for yy in range(sy * scale, sy * scale + scale):
                o = (yy * w + sx * scale) * 4
                row = wall_buf[o:o + scale * 4]
                tot[0] += sum(row[0::4])
                tot[1] += sum(row[1::4])
                tot[2] += sum(row[2::4])
            i = sy * sw + sx
            for c in range(3):
                ch[c][i] = tot[c] / area
    for c in range(3):
        a = ch[c]
        for _ in range(3):
            for sy in range(sh):
                a[sy * sw:(sy + 1) * sw] = _blur_line(a[sy * sw:(sy + 1) * sw], sw, 2)
            for sx in range(sw):
                col = _blur_line(a[sx::sw], sh, 2)
                for sy in range(sh):
                    a[sy * sw + sx] = col[sy]
    tint_b = (tint[2], tint[1], tint[0]) if order != "rgbx" else tuple(tint)
    for i in range(sw * sh):
        r0, g0, b0 = ch[0][i], ch[1][i], ch[2][i]
        lum = (r0 + g0 + b0) / 3.0
        for c, v in enumerate((r0, g0, b0)):
            v = lum + (v - lum) * saturation
            ch[c][i] = v + (tint_b[c] - v) * strength
    out = bytearray(w * h * 4)
    for y in range(h):
        fy = min(sh - 1.0, max(0.0, (y + 0.5) / scale - 0.5))
        y0 = int(fy)
        y1 = min(sh - 1, y0 + 1)
        ty = fy - y0
        for x in range(w):
            fx = min(sw - 1.0, max(0.0, (x + 0.5) / scale - 0.5))
            x0 = int(fx)
            x1 = min(sw - 1, x0 + 1)
            tx = fx - x0
            o = (y * w + x) * 4
            for c in range(3):
                a = ch[c]
                top = a[y0 * sw + x0] + (a[y0 * sw + x1] - a[y0 * sw + x0]) * tx
                bot = a[y1 * sw + x0] + (a[y1 * sw + x1] - a[y1 * sw + x0]) * tx
                v = int(top + (bot - top) * ty + 0.5)
                out[o + c] = 0 if v < 0 else (255 if v > 255 else v)
            out[o + 3] = 255
    got = bytes(out)
    if len(_FROST) > 6:
        _FROST.clear()
    _FROST[key] = got
    return got


def _sd(px, py, cx, cy, hx, hy, r):
    """Signed distance to a rounded box (negative inside) and the outward normal."""
    qx, qy = abs(px - cx) - hx, abs(py - cy) - hy
    ox, oy = max(qx, 0.0), max(qy, 0.0)
    out = math.hypot(ox, oy)
    d = out + min(max(qx, qy), 0.0) - r
    if out > 0:
        nx, ny = ox / out, oy / out
    elif qx > qy:
        nx, ny = 1.0, 0.0
    else:
        nx, ny = 0.0, 1.0
    return d, (nx if px >= cx else -nx), (ny if py >= cy else -ny)


def tile(cv, wall_key, wall_buf, frost_buf, x, y, w, h, r, light, rim=None, shadow=1.0, lens=6.0):
    """Work out (once) and draw a glass panel. light: True on a pale look (softer shadow, gentler highlight)."""
    x, y, w, h = int(x), int(y), int(w), int(h)
    r = max(0, min(int(r), w // 2, h // 2))
    key = (wall_key, id(frost_buf), x, y, w, h, r, light, rim, round(shadow, 2), lens)
    rows = _TILES.get(key)
    if rows is None:
        rows = _build(cv, wall_buf, frost_buf, x, y, w, h, r, light, rim, shadow, lens)
        if len(_TILES) > 220:
            _TILES.clear()
        _TILES[key] = rows
    buf = cv.buf
    cx0, cy0, cx1, cy1 = cv.clip
    for yy, xx, data in rows:
        if yy < cy0 or yy >= cy1:
            continue
        a, b = max(xx, cx0), min(xx + len(data) // 4, cx1)
        if b > a:
            o = (yy * cv.w + a) * 4
            buf[o:o + (b - a) * 4] = data[(a - xx) * 4:(b - xx) * 4]


def _build(cv, wall_buf, frost_buf, x, y, w, h, r, light, rim, shadow, lens):
    W, H = cv.w, cv.h
    order = cv.order
    if rim is not None:
        rim_b = (rim[2], rim[1], rim[0]) if order != "rgbx" else tuple(rim)
    else:
        rim_b = (255, 255, 255)
    cx, cy = x + w / 2.0, y + h / 2.0
    hx, hy = w / 2.0 - r, h / 2.0 - r
    band = max(3.0, min(8.0, h / 4.0, w / 4.0))
    lens = min(lens, band)
    spec = 6 if light else 16
    spec_h = max(1.0, h * 0.5)
    sh_a = (0.10 if light else 0.26) * shadow
    m_side, m_top, m_bot = 3, 1, 7
    rows = []
    for yy in range(max(0, y - m_top), min(H, y + h + m_bot)):
        x0, x1 = max(0, x - m_side), min(W, x + w + m_side)
        row = bytearray(wall_buf[(yy * W + x0) * 4:(yy * W + x1) * 4])
        lift = int(spec * max(0.0, 1.0 - (yy - y) / spec_h) ** 1.6) if y <= yy < y + h else 0
        # the fully inside run: frost copied in one slice, lifted by the highlight for this row
        if y + band <= yy < y + h - band:
            a, b = int(x + band), int(x + w - band)
            seg = frost_buf[(yy * W + a) * 4:(yy * W + b) * 4]
            if lift:
                seg = seg.translate(_lift_table(lift))
            row[(a - x0) * 4:(b - x0) * 4] = seg
            xs = list(range(x0, a)) + list(range(b, x1))
        else:
            xs = range(x0, x1)
        py = yy + 0.5
        for xx in xs:
            px = xx + 0.5
            d, nx, ny = _sd(px, py, cx, cy, hx, hy, r)
            o = (xx - x0) * 4
            if d > 0.5:
                # outside: the wall, darkened by the two shadows (the panel lifted 2 and 5 pixels above it)
                dc = _sd(px, py - 1.5, cx, cy, hx, hy, r)[0]
                da = _sd(px, py - 4.0, cx, cy, hx, hy, r)[0]
                s = 0.0
                if dc < 3.0:
                    s += 0.55 * max(0.0, 1.0 - dc / 3.0) ** 2
                if da < 7.0:
                    s += 0.45 * max(0.0, 1.0 - da / 7.0) ** 2
                if s > 0.0:
                    k = 1.0 - min(1.0, s) * sh_a
                    for c in range(3):
                        row[o + c] = int(row[o + c] * k)
                continue
            depth = -d
            t = max(0.0, 1.0 - depth / band)
            push = lens * t * t
            sx = min(W - 1, max(0, int(px + nx * push)))
            sy = min(H - 1, max(0, int(py + ny * push)))
            so = (sy * W + sx) * 4
            pix = [frost_buf[so + c] + lift for c in range(3)]
            glow = 0.07 * t * t
            edge = 0.0
            if depth < 1.6:
                edge = (0.08 + 0.62 * max(0.0, -ny) + 0.30 * max(0.0, ny)) * (1.0 - depth / 1.6)
                if light:
                    edge *= 0.8
            k = min(1.0, glow + edge)
            cover = min(1.0, 0.5 + depth)
            for c in range(3):
                v = pix[c] + (rim_b[c] - pix[c]) * k
                if cover < 1.0:
                    v = row[o + c] + (v - row[o + c]) * cover
                row[o + c] = 0 if v < 0 else (255 if v > 255 else int(v))
        rows.append((yy, x0, bytes(row)))
    return rows
