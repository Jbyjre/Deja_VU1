"""Colour arithmetic for the bench test: CIELAB, the CIEDE2000 difference and plain words for both. No printer, no files.

sRGB is turned into CIELAB with the D65 white point; the difference is CIEDE2000 (Sharma, Wu and Dalal, 2005), the
measure most colour work uses because equal numbers look about equally different. The words are a rough guide only.
"""

import math

_WHITE = (0.95047, 1.0, 1.08883)
_TO_XYZ = ((0.4124564, 0.3575761, 0.1804375),
           (0.2126729, 0.7151522, 0.0721750),
           (0.0193339, 0.1191920, 0.9503041))

# (upper limit, short words, key): the key is what the page colours the chip by.
VERDICTS = ((3.0, "Very close", "great"), (6.0, "Close", "good"),
            (12.0, "Noticeably different", "fair"), (float("inf"), "Far off", "poor"))


def rgb(hex_colour):
    value = hex_colour.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def lab(hex_colour):
    """CIELAB (L, a, b) of an sRGB hex colour."""
    linear = []
    for channel in rgb(hex_colour):
        c = channel / 255.0
        linear.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    xyz = [sum(m * v for m, v in zip(row, linear)) / w for row, w in zip(_TO_XYZ, _WHITE)]
    f = [t**(1.0 / 3) if t > (6.0 / 29)**3 else t / (3 * (6.0 / 29)**2) + 4.0 / 29 for t in xyz]
    return (116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2]))


def lab_to_hex(value):
    """The sRGB hex nearest a CIELAB colour (out-of-range parts are clipped)."""
    L, a, b = value
    fy = (L + 16) / 116.0
    f = (fy + a / 500.0, fy, fy - b / 200.0)
    xyz = [
        w * (t**3 if t > 6.0 / 29 else 3 * (6.0 / 29)**2 * (t - 4.0 / 29))
        for t, w in zip(f, _WHITE)
    ]
    inverse = ((3.2404542, -1.5371385, -0.4985314), (-0.9692660, 1.8760108, 0.0415560),
               (0.0556434, -0.2040259, 1.0572252))
    out = []
    for row in inverse:
        c = min(1.0, max(0.0, sum(m * v for m, v in zip(row, xyz))))
        c = 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055
        out.append(round(min(1.0, max(0.0, c)) * 255))
    return "#%02x%02x%02x" % tuple(out)


# How much a lightness step counts against a hue or strength step when a strand is matched to a colour. A strand sits a
# little nearer to or further from the sensor each time, which changes how bright it reads and leaves its hue alone.
# 2 is the published weighting for materials like that (CIEDE2000 2:1:1, used for textiles since CIE 142-2001).
STRAND_LIGHTNESS = 2.0


def de2000(first, second, k_lightness=1.0):
    """CIEDE2000 difference between two CIELAB colours. `k_lightness` 2 halves the weight of a lightness step."""
    L1, a1, b1 = first
    L2, a2, b2 = second
    mean_c = (math.hypot(a1, b1) + math.hypot(a2, b2)) / 2
    g = 0.5 * (1 - math.sqrt(mean_c ** 7 / (mean_c ** 7 + 25.0 ** 7)))
    a1p, a2p = (1 + g) * a1, (1 + g) * a2
    c1p, c2p = math.hypot(a1p, b1), math.hypot(a2p, b2)
    h1p = math.degrees(math.atan2(b1, a1p)) % 360 if (a1p or b1) else 0.0
    h2p = math.degrees(math.atan2(b2, a2p)) % 360 if (a2p or b2) else 0.0
    d_lightness = L2 - L1
    d_chroma = c2p - c1p
    d_hue = 0.0
    if c1p * c2p:
        d_hue = h2p - h1p
        if d_hue > 180:
            d_hue -= 360
        elif d_hue < -180:
            d_hue += 360
    d_big_hue = 2 * math.sqrt(c1p * c2p) * math.sin(math.radians(d_hue) / 2)
    mean_l = (L1 + L2) / 2
    mean_cp = (c1p + c2p) / 2
    mean_h = h1p + h2p
    if c1p * c2p:
        if abs(h1p - h2p) <= 180:
            mean_h = (h1p + h2p) / 2
        elif h1p + h2p < 360:
            mean_h = (h1p + h2p + 360) / 2
        else:
            mean_h = (h1p + h2p - 360) / 2
    t = (1 - 0.17 * math.cos(math.radians(mean_h - 30)) + 0.24 * math.cos(math.radians(2 * mean_h))
         + 0.32 * math.cos(math.radians(3 * mean_h + 6))
         - 0.20 * math.cos(math.radians(4 * mean_h - 63)))
    theta = 30 * math.exp(-(((mean_h - 275) / 25.0) ** 2))
    r_c = 2 * math.sqrt(mean_cp ** 7 / (mean_cp ** 7 + 25.0 ** 7))
    s_l = 1 + 0.015 * (mean_l - 50) ** 2 / math.sqrt(20 + (mean_l - 50) ** 2)
    s_c = 1 + 0.045 * mean_cp
    s_h = 1 + 0.015 * mean_cp * t
    r_t = -math.sin(math.radians(2 * theta)) * r_c
    return math.sqrt((d_lightness / (k_lightness * s_l))**2 + (d_chroma / s_c)**2
                     + (d_big_hue / s_h)**2 + r_t * (d_chroma / s_c) * (d_big_hue / s_h))


def strand_difference(measured_hex, reference_hex):
    """How far a strand's reading is from a colour, for deciding which spool it is (0 is identical)."""
    return de2000(lab(reference_hex), lab(measured_hex), STRAND_LIGHTNESS)


def compare(measured_hex, reference_hex):
    """Everything said about one reading against its reference colour."""
    seen, want = lab(measured_hex), lab(reference_hex)
    total = de2000(want, seen)
    words, key = next((w, k) for limit, w, k in VERDICTS if total <= limit)
    c_seen, c_want = math.hypot(seen[1], seen[2]), math.hypot(want[1], want[2])
    hue = None
    if c_seen >= 8 and c_want >= 8:
        hue = (math.degrees(math.atan2(seen[2], seen[1]))
               - math.degrees(math.atan2(want[2], want[1]))) % 360
        hue = hue - 360 if hue > 180 else hue
    return {
        "de": round(total, 2),
        "words": words,
        "key": key,
        # The same difference with the lightness taken out: "the colour is right, only the brightness is off".
        "de_hue_only": round(de2000(want, (want[0], seen[1], seen[2])), 2),
        "d_lightness": round(seen[0] - want[0], 1),
        "d_chroma": round(c_seen - c_want, 1),
        "d_hue": None if hue is None else round(hue, 1),
    }


def hue_family(hex_colour):
    L, a, b = lab(hex_colour)
    if math.hypot(a, b) < 12:
        return "grey, black or white"
    hue = math.degrees(math.atan2(b, a)) % 360
    for limit, name in ((20, "pink or purple"), (45, "red"), (72, "orange"), (105, "yellow"),
                        (180, "green"), (312, "blue"), (361, "pink or purple")):
        if hue < limit:
            return name
    return "pink or purple"


def lightness_band(hex_colour):
    L = lab(hex_colour)[0]
    return "dark" if L < 40 else "mid" if L < 70 else "light"
