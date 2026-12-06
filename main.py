#!/usr/bin/env python3
"""One Egg, One Legendary Breakfast.

Renders a top-down shakshuka skillet: a single egg poached in spiced
tomato sauce with pantry peppers, onion and herbs, plus torn bread for
dipping. Pure standard library; the PNG is encoded by hand with zlib.
Deterministic: the same bytes come out on every run.
"""

import math
import os
import random
import struct
import zlib

W = 1024
H = 1024
CX, CY = 500, 462          # skillet centre
PAN_R = 362                # cast-iron outer radius
SAUCE_R = 316              # sauce radius inside the rim
EGG_X, EGG_Y = 468, 452    # egg white centre
YOLK_X, YOLK_Y = 482, 458  # yolk centre
YOLK_R = 64

img = bytearray(W * H * 3)
rng = random.Random(20261206)


def clamp(v, lo=0, hi=255):
    return lo if v < lo else hi if v > hi else int(v)


def blend(x, y, color, alpha):
    """Alpha-blend one pixel; alpha in [0, 1]."""
    if alpha <= 0.0 or x < 0 or y < 0 or x >= W or y >= H:
        return
    if alpha > 1.0:
        alpha = 1.0
    i = (y * W + x) * 3
    keep = 1.0 - alpha
    img[i] = clamp(img[i] * keep + color[0] * alpha)
    img[i + 1] = clamp(img[i + 1] * keep + color[1] * alpha)
    img[i + 2] = clamp(img[i + 2] * keep + color[2] * alpha)


def mix(c1, c2, t):
    return (c1[0] + (c2[0] - c1[0]) * t,
            c1[1] + (c2[1] - c1[1]) * t,
            c1[2] + (c2[2] - c1[2]) * t)


def hash2(x, y):
    """Deterministic 0..1 value noise from integer coordinates."""
    n = (x * 374761393 + y * 668265263) & 0xFFFFFFFF
    n = (n ^ (n >> 13)) & 0xFFFFFFFF
    n = (n * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


def soft_disc(cx, cy, r, color, alpha=1.0, feather=6.0):
    """Filled disc with a soft edge."""
    x0, x1 = int(cx - r - feather), int(cx + r + feather)
    y0, y1 = int(cy - r - feather), int(cy + r + feather)
    for y in range(max(0, y0), min(H, y1)):
        dy = y - cy
        for x in range(max(0, x0), min(W, x1)):
            d = math.hypot(x - cx, dy)
            if d >= r + feather:
                continue
            a = alpha if d <= r - feather else alpha * (r + feather - d) / (2 * feather)
            blend(x, y, color, a)


def gradient_disc(cx, cy, r, inner, outer, feather=5.0):
    """Disc whose colour runs from inner (centre) to outer (rim)."""
    x0, x1 = int(cx - r - feather), int(cx + r + feather)
    y0, y1 = int(cy - r - feather), int(cy + r + feather)
    for y in range(max(0, y0), min(H, y1)):
        dy = y - cy
        for x in range(max(0, x0), min(W, x1)):
            d = math.hypot(x - cx, dy)
            if d >= r + feather:
                continue
            t = min(1.0, d / r)
            a = 1.0 if d <= r - feather else (r + feather - d) / (2 * feather)
            blend(x, y, mix(inner, outer, t * t * 0.7 + t * 0.3), a)


def ellipse(cx, cy, rx, ry, color, alpha=1.0, feather=0.12):
    """Soft-edged ellipse; feather is a fraction of the normalised radius."""
    x0, x1 = int(cx - rx - 3), int(cx + rx + 3)
    y0, y1 = int(cy - ry - 3), int(cy + ry + 3)
    for y in range(max(0, y0), min(H, y1)):
        dy = (y - cy) / ry
        for x in range(max(0, x0), min(W, x1)):
            dx = (x - cx) / rx
            q = math.sqrt(dx * dx + dy * dy)
            if q >= 1.0 + feather:
                continue
            a = alpha if q <= 1.0 - feather else alpha * (1.0 + feather - q) / (2 * feather)
            blend(x, y, color, a)


def blob(cx, cy, r, color, alpha=1.0, wobble=0.16, seed=7, feather=7.0):
    """Irregular round blob: radius modulated by a few angular harmonics."""
    harm = [(k, rng.uniform(0.3, 1.0), rng.uniform(0, 6.283)) for k in (2, 3, 5, 8)]
    reach = r * (1.0 + wobble) + feather
    x0, x1 = int(cx - reach), int(cx + reach)
    y0, y1 = int(cy - reach), int(cy + reach)
    for y in range(max(0, y0), min(H, y1)):
        dy = y - cy
        for x in range(max(0, x0), min(W, x1)):
            dx = x - cx
            d = math.hypot(dx, dy)
            ang = math.atan2(dy, dx)
            edge = r * (1.0 + wobble * sum(a * math.sin(k * ang + p) for k, a, p in harm) / 2.2)
            if d >= edge + feather:
                continue
            a = alpha if d <= edge - feather else alpha * (edge + feather - d) / (2 * feather)
            blend(x, y, color, a)


def table():
    """Warm wooden table: horizontal planks with grain and knots."""
    plank_h = 146
    tints = [(122, 82, 52), (134, 92, 58), (116, 76, 48), (128, 86, 54),
             (120, 80, 50), (136, 94, 60), (118, 78, 49), (126, 84, 53)]
    sin_tab = [math.sin(i * 0.01) for i in range(629)]
    xt = [((x - 300) ** 2) / (W * W) for x in range(W)]
    for y in range(H):
        plank = min(len(tints) - 1, y // plank_h)
        base = tints[plank]
        seam = 1.0 - 0.35 * max(0.0, 1.0 - abs(y % plank_h - 2) / 3.0)
        phase = 90 * math.sin(y * 0.05 + plank * 2.0) * 0.055
        yt = ((y - 220) ** 2) / (W * W)
        knots = [0.97 + 0.05 * hash2(kx, y // 3) for kx in range(W // 3 + 1)]
        row = y * W * 3
        for x in range(W):
            grain = 0.94 + 0.06 * sin_tab[int(x * 4.95 + phase * 100) % 629]
            shade = seam * grain * knots[x // 3] * (1.0 - 0.16 * (xt[x] + yt))
            i = row + x * 3
            img[i] = clamp(base[0] * shade)
            img[i + 1] = clamp(base[1] * shade)
            img[i + 2] = clamp(base[2] * shade)


def skillet():
    """Cast-iron pan: handle, soft shadow, rim and dark iron body."""
    # Handle running to the lower right.
    ang = math.radians(38)
    hx, hy = CX + math.cos(ang) * PAN_R, CY + math.sin(ang) * PAN_R
    ex, ey = CX + math.cos(ang) * (PAN_R + 190), CY + math.sin(ang) * (PAN_R + 190)
    steps = 60
    for s in range(steps + 1):
        t = s / steps
        soft_disc(hx + (ex - hx) * t, hy + (ey - hy) * t, 34 - 6 * t, (28, 26, 27), 1.0, 3)
    soft_disc(ex, ey, 15, (96, 64, 40), 1.0, 2)  # hanging hole shows the table
    # Shadow under the pan.
    ellipse(CX + 16, CY + 26, PAN_R + 8, PAN_R + 2, (40, 26, 16), 0.45, 0.05)
    # Iron body and rim.
    gradient_disc(CX, CY, PAN_R, (52, 50, 52), (24, 23, 25), 4)
    gradient_disc(CX, CY, PAN_R - 26, (40, 38, 40), (20, 19, 21), 4)
    # Rim light along the upper-left edge.
    for deg in range(150, 315, 2):
        a = math.radians(deg)
        soft_disc(CX + math.cos(a) * (PAN_R - 8), CY + math.sin(a) * (PAN_R - 8),
                  7, (150, 148, 152), 0.20, 6)


def sauce():
    """Spiced tomato sauce: base, bubbles, peppers, onion, oil sheen."""
    gradient_disc(CX, CY, SAUCE_R, (206, 74, 38), (150, 44, 26), 6)
    # Mottled tomato body.
    for _ in range(260):
        a = rng.uniform(0, 6.283)
        rr = SAUCE_R * math.sqrt(rng.uniform(0, 0.97))
        x, y = CX + math.cos(a) * rr, CY + math.sin(a) * rr
        tone = rng.choice([(222, 96, 48), (188, 58, 32), (232, 118, 58), (168, 48, 30)])
        soft_disc(x, y, rng.uniform(9, 30), tone, rng.uniform(0.10, 0.22), 10)
    # Tomato chunks with a glossy top.
    for _ in range(46):
        a = rng.uniform(0, 6.283)
        rr = SAUCE_R * math.sqrt(rng.uniform(0.05, 0.95))
        x, y = CX + math.cos(a) * rr, CY + math.sin(a) * rr
        r = rng.uniform(8, 17)
        soft_disc(x, y, r, (196, 52, 30), 0.85, 3)
        soft_disc(x - r * 0.3, y - r * 0.35, r * 0.45, (238, 120, 66), 0.55, 5)
    # Diced peppers and onion.
    for _ in range(90):
        a = rng.uniform(0, 6.283)
        rr = SAUCE_R * math.sqrt(rng.uniform(0.05, 0.96))
        x, y = CX + math.cos(a) * rr, CY + math.sin(a) * rr
        tone = rng.choice([(74, 140, 62), (96, 158, 66), (238, 178, 74),
                           (240, 214, 170), (214, 120, 60)])
        ellipse(x, y, rng.uniform(4, 9), rng.uniform(2.5, 5), tone, 0.9, 0.3)
    # Simmer bubbles: pale rings with a bright centre.
    for _ in range(70):
        a = rng.uniform(0, 6.283)
        rr = SAUCE_R * math.sqrt(rng.uniform(0.05, 0.96))
        x, y = CX + math.cos(a) * rr, CY + math.sin(a) * rr
        r = rng.uniform(3, 8)
        soft_disc(x, y, r, (240, 150, 84), 0.35, 2)
        soft_disc(x, y, r * 0.45, (252, 196, 128), 0.5, 2)
    # Chilli-oil sheen.
    for _ in range(26):
        a = rng.uniform(0, 6.283)
        rr = SAUCE_R * math.sqrt(rng.uniform(0.1, 0.95))
        x, y = CX + math.cos(a) * rr, CY + math.sin(a) * rr
        ellipse(x, y, rng.uniform(10, 24), rng.uniform(4, 8), (246, 132, 52), 0.20, 0.5)


def egg():
    """One egg: a soft white blob with a glossy domed yolk."""
    # Gentle shadow the white casts on the sauce.
    blob(EGG_X + 8, EGG_Y + 12, 150, (120, 36, 22), 0.35, 0.16, 11, 14)
    # White, layered for a set-but-tender look.
    blob(EGG_X, EGG_Y, 152, (246, 238, 222), 0.96, 0.17, 7, 8)
    blob(EGG_X - 6, EGG_Y - 5, 128, (252, 248, 238), 0.9, 0.14, 13, 12)
    ellipse(EGG_X - 40, EGG_Y - 46, 62, 30, (255, 253, 246), 0.5, 0.6)
    # Yolk dome.
    gradient_disc(YOLK_X, YOLK_Y, YOLK_R, (250, 176, 44), (222, 116, 20), 4)
    soft_disc(YOLK_X, YOLK_Y + YOLK_R - 6, YOLK_R * 0.8, (196, 92, 16), 0.35, 10)
    ellipse(YOLK_X - 20, YOLK_Y - 24, 20, 11, (255, 226, 150), 0.85, 0.5)
    soft_disc(YOLK_X - 26, YOLK_Y - 30, 6, (255, 250, 230), 0.9, 3)
    # A few set-white bubbles around the yolk.
    for _ in range(16):
        a = rng.uniform(0, 6.283)
        rr = rng.uniform(YOLK_R + 12, 128)
        soft_disc(EGG_X + math.cos(a) * rr, EGG_Y + math.sin(a) * rr,
                  rng.uniform(3, 7), (255, 252, 242), 0.6, 3)


def herbs():
    """Scattered coriander and parsley flecks over the sauce."""
    placed = 0
    while placed < 130:
        a = rng.uniform(0, 6.283)
        rr = SAUCE_R * math.sqrt(rng.uniform(0.04, 0.97))
        x, y = CX + math.cos(a) * rr, CY + math.sin(a) * rr
        if math.hypot(x - YOLK_X, y - YOLK_Y) < YOLK_R + 16:
            continue
        tone = rng.choice([(52, 124, 54), (70, 148, 62), (40, 104, 48), (92, 164, 74)])
        ellipse(x, y, rng.uniform(3.5, 7), rng.uniform(2, 3.5), tone, 0.95, 0.35)
        placed += 1


def bread():
    """Two torn pieces of bread for dipping, lower left of the pan."""
    pieces = [(196, 806, 92, 58, 21), (268, 856, 76, 50, 33)]
    for cx, cy, rx, ry, seed in pieces:
        ellipse(cx + 6, cy + 10, rx, ry, (46, 30, 18), 0.4, 0.08)       # shadow
        blob(cx, cy, rx, (176, 118, 66), 1.0, 0.10, seed, 4)            # crust
        blob(cx - 4, cy - 4, rx - 14, (238, 206, 152), 1.0, 0.10, seed + 1, 5)
        for _ in range(26):                                              # crumb pores
            a = rng.uniform(0, 6.283)
            rr = math.sqrt(rng.uniform(0, 0.8))
            soft_disc(cx + math.cos(a) * rx * rr, cy + math.sin(a) * ry * rr,
                      rng.uniform(2, 5), (214, 176, 118), 0.7, 2)
        ellipse(cx - rx * 0.3, cy - ry * 0.4, rx * 0.4, ry * 0.3,
                (250, 226, 176), 0.35, 0.6)                              # toasted light


def lemon():
    """A lemon wedge on the table, upper right, for a colour accent."""
    cx, cy, r = 862, 196, 54
    soft_disc(cx + 5, cy + 8, r, (46, 30, 18), 0.35, 5)
    soft_disc(cx, cy, r, (240, 196, 52), 1.0, 3)
    soft_disc(cx, cy, r - 9, (250, 226, 120), 1.0, 3)
    for deg in (20, 80, 140, 200, 260, 320):
        a = math.radians(deg)
        soft_disc(cx + math.cos(a) * (r - 20), cy + math.sin(a) * (r - 20),
                  13, (252, 238, 158), 0.9, 4)
    soft_disc(cx, cy, 8, (252, 240, 170), 0.9, 3)


def steam():
    """Three soft steam wisps rising from the hot sauce."""
    for base_x, sway, phase in ((430, 16, 0.0), (512, 22, 1.7), (592, 14, 3.1)):
        for step in range(15):
            t = step / 14.0
            x = base_x + math.sin(phase + t * 4.2) * sway * t
            y = 430 - t * 240
            r = 13 + t * 30
            soft_disc(x, y, r, (255, 252, 246), 0.075 * (1.0 - t * 0.55), r * 0.8)


def finish():
    """Warm light, gentle vignette and a whisper of grain."""
    xt = [((x - 430) ** 2) / (W * W) for x in range(W)]
    for y in range(H):
        yt = ((y - 360) ** 2) / (W * W)
        row = y * W * 3
        grain = 0.995 + 0.01 * hash2(0, y // 2)
        for x in range(W):
            if x % 2 == 0:
                grain = 0.995 + 0.01 * hash2(x // 2, y // 2)
            light = (1.04 - 0.30 * (xt[x] + yt)) * grain
            i = row + x * 3
            img[i] = clamp(img[i] * light)
            img[i + 1] = clamp(img[i + 1] * light)
            img[i + 2] = clamp(img[i + 2] * light)


def _filter_row(kind, row, prev):
    stride = len(row)
    out = bytearray(stride)
    if kind == 1:  # Sub
        for i in range(stride):
            out[i] = (row[i] - (row[i - 3] if i >= 3 else 0)) & 0xFF
    elif kind == 2:  # Up
        for i in range(stride):
            out[i] = (row[i] - prev[i]) & 0xFF
    else:  # Paeth
        for i in range(stride):
            a = row[i - 3] if i >= 3 else 0
            b = prev[i]
            c = prev[i - 3] if i >= 3 else 0
            p = a + b - c
            pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
            pred = a if (pa <= pb and pa <= pc) else b if pb <= pc else c
            out[i] = (row[i] - pred) & 0xFF
    return out


def write_png(path):
    """Encode the framebuffer as a PNG, picking the best filter per row."""
    raw = bytearray()
    stride = W * 3
    prev = bytes(stride)
    for y in range(H):
        row = bytes(img[y * stride:(y + 1) * stride])
        best_kind, best, best_score = 1, None, None
        for kind in (1, 2, 4):
            cand = _filter_row(kind, row, prev)
            score = sum(b if b < 128 else 256 - b for b in cand)
            if best_score is None or score < best_score:
                best_kind, best, best_score = kind, cand, score
        raw.append(best_kind)
        raw.extend(best)
        prev = row
    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    table()
    skillet()
    sauce()
    egg()
    herbs()
    bread()
    lemon()
    steam()
    finish()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"))


if __name__ == "__main__":
    main()
