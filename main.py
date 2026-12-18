#!/usr/bin/env python3
"""Robot Bread -- one friendly robot, one loaf that baked into its likeness.

Pure-stdlib rasterizer: shapes are drawn supersampled at 2048x2048 with
scanline fills, box-downsampled to 1024x1024, and written as a PNG via
zlib/struct. No network, no third-party packages, fully deterministic.
"""
import math
import os
import struct
import sys
import zlib

SS = 2                      # supersample factor
W = H = 1024                # final size
SW = W * SS                 # supersampled size

# palette (warm cream kitchen, teal robot, golden loaf)
INK = (74, 52, 40)          # warm brown outline
CREAM = (255, 243, 214)
TEAL = (43, 158, 152)
TEAL_D = (27, 116, 112)
TEAL_L = (120, 205, 196)
FACE = (255, 248, 232)
GOLD = (232, 164, 76)
GOLD_D = (196, 116, 44)
GOLD_L = (250, 205, 130)
SCORE = (122, 66, 30)
PINK = (244, 150, 138)
WHITE = (255, 255, 255)

buf = bytearray(SW * SW * 3)


def blend_span(y, x0, x1, color, alpha=255):
    """Fill horizontal span [x0, x1) on row y (supersampled coords)."""
    if y < 0 or y >= SW:
        return
    x0 = max(0, int(x0)); x1 = min(SW, int(x1))
    if x1 <= x0:
        return
    r, g, b = color
    i = (y * SW + x0) * 3
    n = x1 - x0
    if alpha >= 255:
        buf[i:i + n * 3] = bytes((r, g, b)) * n
    else:
        a = alpha / 255.0
        ia = 1.0 - a
        for k in range(i, i + n * 3, 3):
            buf[k] = int(buf[k] * ia + r * a)
            buf[k + 1] = int(buf[k + 1] * ia + g * a)
            buf[k + 2] = int(buf[k + 2] * ia + b * a)


def rect(x, y, w, h, color, alpha=255):
    for yy in range(int(y * SS), int((y + h) * SS)):
        blend_span(yy, x * SS, (x + w) * SS, color, alpha)


def ellipse(cx, cy, rx, ry, color, alpha=255):
    y0, y1 = int((cy - ry) * SS), int((cy + ry) * SS)
    for yy in range(y0, y1 + 1):
        dy = ((yy + 0.5) / SS - cy) / ry
        if abs(dy) >= 1:
            continue
        dx = rx * math.sqrt(1 - dy * dy)
        blend_span(yy, (cx - dx) * SS, (cx + dx) * SS, color, alpha)


def ellipse_grad(cx, cy, rx, ry, top, bottom):
    """Ellipse filled with a vertical gradient."""
    y0, y1 = int((cy - ry) * SS), int((cy + ry) * SS)
    for yy in range(y0, y1 + 1):
        fy = (yy + 0.5) / SS
        dy = (fy - cy) / ry
        if abs(dy) >= 1:
            continue
        t = (fy - (cy - ry)) / (2 * ry)
        color = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        dx = rx * math.sqrt(1 - dy * dy)
        blend_span(yy, (cx - dx) * SS, (cx + dx) * SS, color)


def rounded_rect(x, y, w, h, rad, color, alpha=255):
    rect(x + rad, y, w - 2 * rad, h, color, alpha)
    rect(x, y + rad, w, h - 2 * rad, color, alpha)
    for cx, cy in ((x + rad, y + rad), (x + w - rad, y + rad),
                   (x + rad, y + h - rad), (x + w - rad, y + h - rad)):
        ellipse(cx, cy, rad, rad, color, alpha)


def polygon(points, color=None, alpha=255, grad=None):
    """Scanline polygon fill; grad=(top_color, bottom_color, y_top, y_bot)."""
    ys = [p[1] for p in points]
    y0, y1 = int(min(ys) * SS), int(max(ys) * SS)
    n = len(points)
    for yy in range(y0, y1 + 1):
        fy = (yy + 0.5) / SS
        xs = []
        for i in range(n):
            x1, yy1 = points[i]
            x2, yy2 = points[(i + 1) % n]
            if (yy1 <= fy < yy2) or (yy2 <= fy < yy1):
                xs.append(x1 + (fy - yy1) / (yy2 - yy1) * (x2 - x1))
        xs.sort()
        if grad:
            top, bot, gt, gb = grad
            t = min(1.0, max(0.0, (fy - gt) / (gb - gt)))
            color = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
        for i in range(0, len(xs) - 1, 2):
            blend_span(yy, xs[i] * SS, xs[i + 1] * SS, color, alpha)


def capsule(x1, y1, x2, y2, rad, color, alpha=255):
    """Thick line segment with round caps (distance test in its bbox)."""
    minx = int((min(x1, x2) - rad) * SS); maxx = int((max(x1, x2) + rad) * SS)
    miny = int((min(y1, y2) - rad) * SS); maxy = int((max(y1, y2) + rad) * SS)
    dx, dy = x2 - x1, y2 - y1
    length2 = dx * dx + dy * dy or 1.0
    for yy in range(miny, maxy + 1):
        fy = (yy + 0.5) / SS
        run_start = None
        for xx in range(minx, maxx + 2):
            inside = False
            if xx <= maxx:
                fx = (xx + 0.5) / SS
                t = max(0.0, min(1.0, ((fx - x1) * dx + (fy - y1) * dy) / length2))
                px, py = x1 + t * dx, y1 + t * dy
                inside = (fx - px) ** 2 + (fy - py) ** 2 <= rad * rad
            if inside and run_start is None:
                run_start = xx
            elif not inside and run_start is not None:
                blend_span(yy, run_start, xx, color, alpha)
                run_start = None


def polyline(points, rad, color, alpha=255):
    for i in range(len(points) - 1):
        capsule(points[i][0], points[i][1], points[i + 1][0],
                points[i + 1][1], rad, color, alpha)
    for px, py in points:
        ellipse(px, py, rad, rad, color, alpha)


def bezier(p0, p1, p2, p3, steps=28):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1 - t
        x = mt**3 * p0[0] + 3 * mt**2 * t * p1[0] + 3 * mt * t**2 * p2[0] + t**3 * p3[0]
        y = mt**3 * p0[1] + 3 * mt**2 * t * p1[1] + 3 * mt * t**2 * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def arc_points(cx, cy, rx, ry, a0, a1, steps=24):
    return [(cx + rx * math.cos(a0 + (a1 - a0) * i / steps),
             cy + ry * math.sin(a0 + (a1 - a0) * i / steps))
            for i in range(steps + 1)]


def scale_about(points, cx, cy, s):
    return [(cx + (x - cx) * s, cy + (y - cy) * s) for x, y in points]


# ---------------------------------------------------------------- scene
def draw():
    # background: warm vertical gradient
    for yy in range(SW):
        t = yy / SW
        top, bot = (255, 240, 205), (246, 205, 150)
        blend_span(yy, 0, SW, tuple(int(top[i] + (bot[i] - top[i]) * t)
                                    for i in range(3)))

    # arched window glow behind the pair
    arch = (arc_points(512, 470, 400, 400, math.pi, 2 * math.pi, 48)
            + [(912, 830), (112, 830)])
    polygon(scale_about(arch, 512, 560, 1.035), (233, 178, 110))
    polygon(arch, grad=((255, 250, 224), (252, 226, 170), 70, 830))
    # soft sun disc inside arch
    ellipse(512, 400, 300, 300, (255, 246, 205), 90)

    # counter
    rect(0, 828, 1024, 196, (176, 116, 74))
    rect(0, 828, 1024, 26, (205, 145, 95))
    rect(0, 854, 1024, 8, (150, 95, 58))
    # soft shadow under robot + loaf
    ellipse(512, 872, 400, 46, (120, 72, 40), 70)
    ellipse(512, 866, 330, 36, (110, 64, 36), 70)

    # ---- props (low contrast, max two) ----
    # bowl of flour, bottom left
    ellipse(182, 772, 58, 26, WHITE)               # flour mound
    ellipse(182, 758, 38, 20, WHITE)
    bowl = arc_points(182, 792, 96, 74, 0, math.pi, 32)
    polygon(scale_about(bowl, 182, 820, 1.06), INK)
    polygon(bowl, grad=((90, 178, 170), (38, 128, 124), 792, 866))
    ellipse(182, 792, 96, 20, INK)
    ellipse(182, 792, 88, 15, (240, 226, 198))
    ellipse(182, 790, 74, 12, WHITE)
    # rolling pin, bottom right on counter (handles behind body)
    capsule(766, 882, 820, 882, 12, INK)
    capsule(766, 882, 820, 882, 8, (198, 142, 90))
    capsule(930, 882, 984, 882, 12, INK)
    capsule(930, 882, 984, 882, 8, (198, 142, 90))
    capsule(816, 882, 934, 882, 33, INK)
    capsule(816, 882, 934, 882, 26, (228, 186, 130))
    capsule(824, 872, 926, 872, 8, (242, 210, 160))

    # ================= LOAF (drawn first, robot arms wrap in front) ====
    # hilariously lopsided: the dough rose into one huge bulge high on the
    # right, the left shoulder sags low by the robot, whole loaf tilts up
    # toward the bulge; flat-ish base still sits in the robot's hands
    loaf = []
    loaf += bezier((505, 632), (452, 548), (482, 438), (555, 378))   # sagging left
    loaf += bezier((555, 378), (618, 348), (652, 232), (745, 238))   # rise to bulge
    loaf += bezier((745, 238), (845, 244), (902, 318), (908, 432))   # bulge crest/flank
    loaf += bezier((908, 432), (912, 532), (888, 592), (838, 626))   # droopy right base
    loaf += bezier((838, 626), (742, 664), (588, 668), (505, 632))   # flat base
    # ear-like side knobs (mirror robot ear discs, but lopsided): one big
    # on the bulge flank, one small riding high on the sagging shoulder
    ellipse(552, 358, 34, 34, INK)
    ellipse(552, 358, 27, 27, GOLD_D)
    ellipse(552, 358, 14, 14, GOLD)
    ellipse(900, 442, 52, 52, INK)
    ellipse(900, 442, 44, 44, GOLD_D)
    ellipse(900, 442, 23, 23, GOLD)
    # crust antenna nub leaning with the tilt (mirror robot antenna)
    capsule(738, 258, 768, 182, 17, INK)
    capsule(738, 258, 768, 182, 11, GOLD_D)
    ellipse(771, 168, 34, 34, INK)
    ellipse(771, 168, 27, 27, GOLD)
    ellipse(761, 158, 10, 10, GOLD_L)
    # loaf body: outline pass then gradient fill
    polygon(scale_about(loaf, 690, 452, 1.026), INK)
    polygon(loaf, grad=((247, 193, 104), (212, 134, 56), 215, 668))
    # baked shading kept inside the silhouette, highlight on the bulge
    ellipse(790, 590, 92, 42, GOLD_D, 45)
    ellipse(725, 330, 88, 46, GOLD_L, 100)
    ellipse(712, 314, 48, 25, (255, 228, 164), 110)
    # scoring-slash face, tilted with the loaf: right eye rides higher on
    # the bulge, smile slants up toward it
    for pts, rad in ((bezier((552, 458), (584, 426), (630, 420), (656, 452)), 16),
                     (bezier((714, 424), (746, 392), (792, 392), (816, 426)), 16),
                     (bezier((588, 534), (646, 592), (738, 586), (786, 518)), 15)):
        polyline(pts, rad, SCORE)
        polyline(pts, rad * 0.42, (252, 222, 168))
    # plain scoring slashes on the bulge flank, away from the face, so the
    # crust reads as scored sourdough rather than a second head
    for pts in (bezier((822, 478), (848, 516), (860, 556), (856, 596)),
                bezier((772, 300), (808, 282), (842, 288), (862, 318))):
        polyline(pts, 11, SCORE)
        polyline(pts, 5, (252, 222, 168))
    # flour dusting on crust
    ellipse(706, 272, 46, 13, WHITE, 90)
    ellipse(560, 392, 26, 10, WHITE, 55)

    # ================= ROBOT =================
    # feet
    ellipse(300, 856, 62, 24, INK)
    ellipse(300, 850, 54, 19, TEAL_D)
    ellipse(448, 856, 62, 24, INK)
    ellipse(448, 850, 54, 19, TEAL_D)
    # legs
    capsule(312, 790, 308, 842, 24, INK)
    capsule(312, 790, 308, 842, 17, TEAL)
    capsule(436, 790, 440, 842, 24, INK)
    capsule(436, 790, 440, 842, 17, TEAL)

    # body: round teal torso
    ellipse(374, 692, 142, 150, INK)
    ellipse_grad(374, 692, 133, 141, TEAL_L, TEAL)
    ellipse(374, 764, 120, 70, TEAL_D, 80)
    # apron
    apron = (bezier((300, 624), (286, 720), (300, 796), (340, 818))
             + bezier((340, 818), (386, 832), (430, 820), (452, 792))
             + bezier((452, 792), (468, 712), (458, 652), (446, 624))
             + bezier((446, 624), (398, 606), (344, 606), (300, 624)))
    polygon(scale_about(apron, 376, 716, 1.045), INK)
    polygon(apron, grad=((255, 250, 238), (240, 226, 198), 606, 832))
    # apron pocket + flour smudges on apron
    rounded_rect(338, 738, 78, 58, 14, (226, 210, 180))
    polyline([(338, 752), (416, 752)], 4, (196, 176, 146))
    ellipse(330, 676, 30, 18, WHITE, 200)
    ellipse(428, 700, 24, 15, WHITE, 190)
    ellipse(376, 806, 34, 14, WHITE, 170)
    # neckerchief knot
    ellipse(374, 614, 30, 22, INK)
    ellipse(374, 612, 24, 17, PINK)

    # both arms reach right with bent elbows, presenting the loaf (ta-da)
    polyline([(455, 638), (522, 694), (582, 638)], 29, INK)
    polyline([(455, 638), (522, 694), (582, 638)], 21, TEAL)
    polyline([(440, 714), (566, 764), (720, 688)], 29, INK)
    polyline([(440, 714), (566, 764), (720, 688)], 21, TEAL)
    ellipse(590, 632, 38, 30, INK)                 # mitten hands on loaf base
    ellipse(590, 632, 31, 23, FACE)
    ellipse(730, 682, 38, 30, INK)
    ellipse(730, 682, 31, 23, FACE)
    ellipse(720, 670, 12, 10, WHITE, 160)          # flour on hand

    # head: big round cream dome
    # ear discs
    ellipse(222, 452, 40, 40, INK)
    ellipse(222, 452, 32, 32, TEAL)
    ellipse(222, 452, 16, 16, TEAL_L)
    ellipse(526, 452, 40, 40, INK)
    ellipse(526, 452, 32, 32, TEAL)
    ellipse(526, 452, 16, 16, TEAL_L)
    # antenna (mirrored by loaf nub)
    capsule(374, 300, 374, 224, 13, INK)
    capsule(374, 300, 374, 224, 8, TEAL_D)
    ellipse(374, 204, 34, 34, INK)
    ellipse(374, 204, 27, 27, PINK)
    ellipse(363, 193, 10, 10, (255, 205, 196))
    # head shell
    ellipse(374, 452, 164, 158, INK)
    ellipse_grad(374, 452, 155, 149, (255, 252, 240), (246, 232, 204))
    # teal cap band across top of head
    cap = (arc_points(374, 452, 155, 149, math.pi * 1.08, math.pi * 1.92, 40)
           + bezier((512, 396), (440, 352), (308, 352), (236, 396)))
    polygon(cap, TEAL)
    ellipse(374, 340, 60, 18, TEAL_L, 120)
    # face screen
    ellipse(374, 478, 126, 104, INK)
    ellipse_grad(374, 478, 118, 97, (70, 84, 92), (44, 58, 68))
    # eyes gazing up-right at the loaf, adoring
    for ex in (322, 428):
        ellipse(ex, 462, 30, 38, WHITE)
        ellipse(ex + 11, 448, 17, 22, (30, 34, 40))
        ellipse(ex + 17, 438, 7, 9, WHITE)
    # raised happy brows
    polyline(arc_points(322, 420, 34, 20, math.pi * 1.15, math.pi * 1.85), 7, FACE)
    polyline(arc_points(428, 420, 34, 20, math.pi * 1.15, math.pi * 1.85), 7, FACE)
    # open delighted smile
    smile = (arc_points(380, 516, 40, 34, 0.05 * math.pi, 0.95 * math.pi)
             + bezier((340, 516), (362, 502), (398, 502), (420, 516)))
    polygon(smile, (255, 240, 220))
    ellipse(380, 538, 24, 12, PINK)
    # rosy cheeks (on screen edge)
    ellipse(288, 522, 24, 15, PINK, 200)
    ellipse(466, 522, 24, 15, PINK, 200)
    # flour smudges on face shell: forehead + cheek
    ellipse(300, 372, 44, 20, WHITE, 215)
    ellipse(272, 388, 26, 14, WHITE, 200)
    ellipse(504, 562, 26, 14, WHITE, 200)
    ellipse(520, 548, 15, 9, WHITE, 180)

    # sparkle accents (tiny, warm) around the ta-da moment
    for sx, sy, sr in ((150, 300, 20), (930, 210, 17), (540, 150, 14)):
        star = []
        for i in range(8):
            ang = i * math.pi / 4
            rr = sr if i % 2 == 0 else sr * 0.36
            star.append((sx + rr * math.cos(ang), sy + rr * math.sin(ang)))
        polygon(star, (240, 178, 84), 220)


def downsample():
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            i00 = ((2 * y) * SW + 2 * x) * 3
            o = (y * W + x) * 3
            for c in range(3):
                out[o + c] = (buf[i00 + c] + buf[i00 + 3 + c]
                              + buf[i00 + SW * 3 + c]
                              + buf[i00 + SW * 3 + 3 + c] + 2) // 4
    return bytes(out)


def write_png(path, pixels):
    raw = b"".join(b"\x00" + pixels[y * W * 3:(y + 1) * W * 3]
                   for y in range(H))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    draw()
    write_png(out, downsample())


if __name__ == "__main__":
    main()
