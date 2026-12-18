#!/usr/bin/env python3
"""World's Worst Alarm Clock: Wake the Cat.

Pure standard-library renderer. Draws a 1024x1024 PNG with no text at all:
a frantic red alarm clock screams through a megaphone at a blissfully
sleeping orange cat that refuses to wake up.
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2  # supersampling factor for smooth edges
CW, CH = W * SS, H * SS

# Palette
INK = (43, 32, 54)
NAVY_TOP = (24, 34, 74)
NAVY_BOT = (52, 72, 122)
MOON = (250, 231, 168)
STAR = (255, 244, 200)
CREAM = (255, 243, 214)
RED = (226, 59, 59)
RED_DARK = (168, 34, 44)
GOLD = (250, 190, 60)
GOLD_DARK = (214, 145, 32)
ORANGE = (245, 145, 52)
ORANGE_DARK = (214, 106, 32)
ORANGE_LIGHT = (255, 190, 105)
PINK = (248, 130, 150)
TEAL = (45, 168, 166)
TEAL_DARK = (30, 128, 132)
TEAL_LIGHT = (120, 216, 205)
WHITE = (255, 252, 244)
MOUTH = (96, 32, 48)
TONGUE = (240, 110, 130)
SWEAT = (140, 210, 250)
WOOD = (122, 78, 58)
WOOD_DARK = (92, 56, 42)


class Canvas:
    def __init__(self):
        self.px = bytearray(CW * CH * 3)

    def span(self, y, x1, x2, color, alpha=255):
        """Fill a horizontal span in supersampled coordinates."""
        if y < 0 or y >= CH:
            return
        x1 = max(0, int(x1))
        x2 = min(CW - 1, int(x2))
        if x2 < x1:
            return
        base = (y * CW + x1) * 3
        n = x2 - x1 + 1
        if alpha >= 255:
            self.px[base:base + n * 3] = bytes(color) * n
        else:
            a = alpha / 255.0
            ia = 1.0 - a
            r, g, b = color
            for i in range(base, base + n * 3, 3):
                self.px[i] = int(r * a + self.px[i] * ia)
                self.px[i + 1] = int(g * a + self.px[i + 1] * ia)
                self.px[i + 2] = int(b * a + self.px[i + 2] * ia)

    def gradient_bg(self, top, bottom):
        for y in range(CH):
            t = y / (CH - 1)
            c = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
            self.span(y, 0, CW - 1, c)

    def ellipse(self, cx, cy, rx, ry, color, alpha=255):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        y1, y2 = int(cy - ry), int(cy + ry)
        for y in range(y1, y2 + 1):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self.span(y, cx - dx, cx + dx, color, alpha)

    def circle(self, cx, cy, r, color, alpha=255):
        self.ellipse(cx, cy, r, r, color, alpha)

    def rect(self, x, y, w, h, color, alpha=255):
        for yy in range(int(y * SS), int((y + h) * SS)):
            self.span(yy, x * SS, (x + w) * SS, color, alpha)

    def rounded_rect(self, x, y, w, h, rad, color, alpha=255):
        self.rect(x + rad, y, w - 2 * rad, h, color, alpha)
        self.rect(x, y + rad, w, h - 2 * rad, color, alpha)
        for cx, cy in ((x + rad, y + rad), (x + w - rad, y + rad),
                       (x + rad, y + h - rad), (x + w - rad, y + h - rad)):
            self.circle(cx, cy, rad, color, alpha)

    def polygon(self, pts, color, alpha=255):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(y, nodes[i], nodes[i + 1], color, alpha)

    def line(self, x1, y1, x2, y2, width, color, alpha=255):
        """Thick round-capped line made of stamped circles."""
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(1, int(dist * SS / 2))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                        width / 2, color, alpha)

    def polyline(self, pts, width, color, alpha=255):
        for i in range(len(pts) - 1):
            self.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                      width, color, alpha)

    def arc(self, cx, cy, r, a1, a2, width, color, alpha=255):
        """Arc from angle a1 to a2 in degrees (0 = right, clockwise)."""
        steps = max(8, int(abs(a2 - a1) * r / 60))
        pts = []
        for i in range(steps + 1):
            a = math.radians(a1 + (a2 - a1) * i / steps)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        self.polyline(pts, width, color, alpha)

    def ellipse_arc(self, cx, cy, rx, ry, a1, a2, width, color, alpha=255):
        steps = max(8, int(abs(a2 - a1) * max(rx, ry) / 60))
        pts = []
        for i in range(steps + 1):
            a = math.radians(a1 + (a2 - a1) * i / steps)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.polyline(pts, width, color, alpha)

    def drop(self, cx, cy, size, color):
        """Teardrop (sweat) shape."""
        self.polygon([(cx, cy - size * 1.6), (cx - size * 0.75, cy + size * 0.3),
                      (cx + size * 0.75, cy + size * 0.3)], color)
        self.circle(cx, cy + size * 0.35, size * 0.75, color)


def draw_scene(c):
    c.gradient_bg(NAVY_TOP, NAVY_BOT)

    # --- Night window dressing: moon + stars (dots only, no text) ---
    c.circle(892, 128, 62, MOON)
    c.circle(862, 108, 54, NAVY_TOP)  # crescent bite
    for sx, sy, sr in ((90, 90, 7), (210, 60, 5), (420, 84, 6), (560, 52, 5),
                       (700, 96, 7), (790, 210, 5), (120, 220, 5),
                       (640, 180, 4), (330, 150, 4), (960, 300, 5)):
        c.circle(sx, sy, sr, STAR)
        c.line(sx - sr * 2.2, sy, sx + sr * 2.2, sy, 3, STAR, 160)
        c.line(sx, sy - sr * 2.2, sx, sy + sr * 2.2, 3, STAR, 160)

    # --- Bed ---
    c.rounded_rect(30, 742, 964, 150, 46, INK)               # mattress outline
    c.rounded_rect(42, 752, 940, 128, 38, CREAM)             # mattress
    c.rounded_rect(30, 858, 964, 96, 30, WOOD_DARK)          # bed base

    # ================= THE CAT (blissfully asleep, right) =================
    # Body sprawled on its back.
    c.ellipse(712, 700, 292, 168, INK)
    c.ellipse(712, 692, 278, 156, ORANGE)
    c.ellipse(716, 716, 196, 108, ORANGE_LIGHT)              # belly
    c.ellipse(716, 726, 150, 82, CREAM)
    # Body stripes.
    for sx in (560, 640, 800, 868):
        c.arc(sx, 618, 44, 200, 340, 15, ORANGE_DARK)

    # Hind paw kicked up in total relaxation (right).
    c.line(872, 668, 928, 578, 74, INK)
    c.line(872, 668, 928, 578, 58, ORANGE)
    c.ellipse(936, 562, 46, 54, INK)
    c.ellipse(936, 560, 38, 46, ORANGE)
    for px in (914, 936, 958):
        c.circle(px, 532, 11, PINK)
    c.ellipse(936, 572, 17, 13, PINK)

    # Head resting toward the clock.
    hx, hy = 642, 498
    # Ears.
    for ex, flip in ((540, -1), (740, 1)):
        c.polygon([(ex - 52, hy - 88), (ex + flip * 6, hy - 196),
                   (ex + 58, hy - 70)], INK)
        c.polygon([(ex - 36, hy - 92), (ex + flip * 4, hy - 172),
                   (ex + 42, hy - 78)], ORANGE)
        c.polygon([(ex - 18, hy - 98), (ex + flip * 2, hy - 148),
                   (ex + 26, hy - 86)], PINK)
    c.circle(hx, hy, 158, INK)
    c.circle(hx, hy, 146, ORANGE)
    # Forehead stripes.
    for sx in (590, 642, 694):
        c.line(sx, hy - 140, sx, hy - 96, 15, ORANGE_DARK)
    # Cheek fluff.
    c.ellipse(hx - 118, hy + 62, 52, 42, ORANGE)
    c.ellipse(hx + 118, hy + 62, 52, 42, ORANGE)
    # Muzzle.
    c.ellipse(hx, hy + 66, 86, 58, ORANGE_LIGHT)
    c.ellipse(hx, hy + 78, 64, 42, CREAM)
    # Sleep mask pushed up on the forehead.
    c.rounded_rect(hx - 108, hy - 148, 216, 58, 29, INK)
    c.rounded_rect(hx - 98, hy - 140, 196, 44, 22, TEAL)
    c.circle(hx - 52, hy - 118, 9, TEAL_LIGHT)
    c.circle(hx + 8, hy - 118, 9, TEAL_LIGHT)
    c.circle(hx + 62, hy - 118, 9, TEAL_LIGHT)
    # Blissfully closed eyes: happy downward arcs.
    c.arc(hx - 66, hy - 6, 36, 15, 165, 13, INK)
    c.arc(hx + 66, hy - 6, 36, 15, 165, 13, INK)
    # Rosy cheeks.
    c.ellipse(hx - 104, hy + 44, 30, 18, PINK, 190)
    c.ellipse(hx + 104, hy + 44, 30, 18, PINK, 190)
    # Nose + contented little smile with tongue tip.
    c.polygon([(hx - 17, hy + 34), (hx + 17, hy + 34), (hx, hy + 54)], PINK)
    c.arc(hx - 24, hy + 52, 25, 10, 150, 9, INK)
    c.arc(hx + 24, hy + 52, 25, 30, 170, 9, INK)
    c.ellipse(hx, hy + 92, 18, 13, TONGUE)
    # Whiskers.
    for wy, tilt in ((40, -14), (62, 2), (84, 18)):
        c.line(hx - 78, hy + wy, hx - 146, hy + wy + tilt, 6, WHITE, 220)
        c.line(hx + 78, hy + wy, hx + 162, hy + wy + tilt, 6, WHITE, 220)

    # Blanket pulled up over the belly with a soft curved top edge.
    drape = [(448, 884), (448, 796), (520, 736), (640, 704), (790, 702),
             (906, 732), (968, 788), (968, 884)]
    c.polygon(drape, INK)
    inner = [(462, 872), (462, 794), (528, 742), (642, 716), (786, 714),
             (896, 742), (954, 790), (954, 872)]
    c.polygon(inner, TEAL)
    for bx, by in ((560, 796), (664, 772), (776, 772), (876, 800),
                   (614, 840), (728, 836), (840, 846)):
        c.circle(bx, by, 13, TEAL_LIGHT)
    c.polyline([(462, 794), (528, 742), (642, 716), (786, 714),
                (896, 742), (954, 790)], 14, TEAL_DARK)
    # Blanket fold lines so it reads as cloth, not a box.
    c.polyline([(580, 748), (574, 862)], 9, TEAL_DARK, 170)
    c.polyline([(800, 740), (812, 860)], 9, TEAL_DARK, 170)

    # Front paw draped over the blanket, utterly unbothered.
    c.line(560, 640, 500, 726, 70, INK)
    c.line(560, 640, 500, 726, 54, ORANGE)
    c.ellipse(492, 742, 44, 36, INK)
    c.ellipse(492, 740, 36, 29, ORANGE)
    for px in (468, 492, 516):
        c.circle(px, 724, 9, PINK)

    # Striped tail curled across the blanket, tip flopped over.
    c.polyline([(806, 856), (902, 844), (962, 796), (956, 728)], 54, INK)
    c.polyline([(806, 856), (902, 844), (962, 796), (956, 728)], 40, ORANGE)
    for tx, ty in ((936, 818), (960, 766)):
        c.circle(tx, ty, 16, ORANGE_DARK)
    c.circle(956, 728, 21, ORANGE_LIGHT)

    # Sleep bubbles drifting from the cat's nose (no letters, just bubbles).
    for bx, by, br in ((742, 452, 13), (786, 404, 19), (842, 344, 27)):
        c.circle(bx, by, br, WHITE, 70)
        c.arc(bx, by, br, 0, 360, 5, WHITE, 200)
        c.circle(bx - br // 3, by - br // 3, max(3, br // 4), WHITE, 230)

    # ============ THE ALARM CLOCK (frantic, left) ============
    cx, cy = 252, 540
    # Legs mid-jump, kicking.
    c.line(cx - 84, cy + 150, cx - 138, cy + 238, 30, INK)
    c.line(cx + 84, cy + 150, cx + 146, cy + 222, 30, INK)
    c.ellipse(cx - 150, cy + 246, 40, 18, INK)
    c.ellipse(cx + 158, cy + 230, 40, 18, INK)
    # Left arm flailing up (kept inside the frame).
    c.line(cx - 150, cy + 30, cx - 198, cy - 88, 34, INK)
    c.line(cx - 150, cy + 30, cx - 198, cy - 88, 24, RED_DARK)
    c.circle(cx - 202, cy - 100, 32, INK)
    c.circle(cx - 202, cy - 100, 24, GOLD)
    # Bells sitting close on top of the body like twin domes.
    for bx, tilt in ((cx - 122, -1), (cx + 122, 1)):
        c.line(cx + tilt * 58, cy - 132, bx, cy - 172, 26, INK)
        c.ellipse(bx, cy - 182, 84, 64, INK)
        c.ellipse(bx, cy - 188, 74, 55, GOLD)
        c.ellipse(bx - 22, cy - 208, 30, 16, (255, 224, 140))
        c.arc(bx, cy - 182, 74, 25, 155, 10, GOLD_DARK)
    # Hammer between the bells, mid-ring.
    c.line(cx, cy - 148, cx + 42, cy - 222, 20, INK)
    c.circle(cx + 48, cy - 230, 27, INK)
    c.circle(cx + 48, cy - 230, 20, RED)
    # Ringing motion arcs hugging the bells.
    for bx in (cx - 122, cx + 122):
        c.arc(bx, cy - 186, 102, 195, 325, 12, GOLD, 235)
        c.arc(bx, cy - 186, 128, 212, 308, 10, GOLD, 150)
    # Body + face.
    c.circle(cx, cy, 178, INK)
    c.circle(cx, cy, 166, RED)
    c.circle(cx, cy, 140, INK)
    c.circle(cx, cy, 130, CREAM)
    # Tick dots instead of numerals.
    for i in range(12):
        a = math.radians(i * 30 - 90)
        big = (i % 3 == 0)
        c.circle(cx + 112 * math.cos(a), cy + 112 * math.sin(a),
                 10 if big else 6, INK)
    # Hands pointing up-ish: it is way past wake-up time.
    c.line(cx, cy, cx + 8, cy - 88, 17, INK)
    c.line(cx, cy, cx + 74, cy - 40, 13, INK)
    c.circle(cx, cy, 15, RED)
    # Squeezed-shut screaming eyes (>< shape) above the hands.
    c.polyline([(cx - 86, cy - 66), (cx - 48, cy - 44), (cx - 86, cy - 22)],
               14, INK)
    c.polyline([(cx + 86, cy - 66), (cx + 48, cy - 44), (cx + 86, cy - 22)],
               14, INK)
    # Wide-open shouting mouth.
    c.ellipse(cx, cy + 72, 56, 48, INK)
    c.ellipse(cx, cy + 70, 47, 40, MOUTH)
    c.ellipse(cx, cy + 92, 30, 17, TONGUE)
    c.rounded_rect(cx - 34, cy + 34, 68, 17, 8, WHITE)  # top teeth
    # Flushed cheeks + sweat flying off.
    c.ellipse(cx - 102, cy + 34, 24, 15, PINK, 200)
    c.ellipse(cx + 102, cy + 34, 24, 15, PINK, 200)
    c.drop(cx - 196, cy - 60, 17, SWEAT)
    c.drop(cx - 168, cy + 66, 14, SWEAT)
    c.drop(cx + 30, cy - 300, 15, SWEAT)

    # Right arm thrusting the megaphone up at the cat's ear.
    c.line(cx + 148, cy + 44, 424, 442, 34, INK)
    c.line(cx + 148, cy + 44, 424, 442, 24, RED_DARK)
    # Megaphone cone aimed at the ear, clear of the cat's face.
    c.polygon([(416, 408), (416, 480), (538, 512), (538, 376)], INK)
    c.polygon([(426, 416), (426, 472), (526, 498), (526, 390)], GOLD)
    c.ellipse(534, 444, 25, 76, INK)
    c.ellipse(534, 444, 17, 66, RED)
    c.ellipse(534, 444, 8, 42, RED_DARK)
    c.rounded_rect(394, 422, 36, 46, 12, INK)
    c.rounded_rect(400, 428, 24, 34, 9, RED)
    c.circle(424, 446, 24, INK)      # gripping hand
    c.circle(424, 446, 17, GOLD)

    # Short sound arcs that stop at the ear instead of crossing the face.
    for r, alpha in ((34, 255), (60, 205)):
        c.arc(534, 444, r, -44, 44, 14, GOLD, alpha)
    # Burst ticks where the blast bounces off the unbothered ear.
    for x1, y1, x2, y2 in ((566, 330, 552, 300), (612, 318, 610, 286),
                           (524, 344, 500, 322)):
        c.line(x1, y1, x2, y2, 10, GOLD)


def downsample(c):
    """Box-downsample the supersampled canvas to 1024x1024 RGB rows."""
    rows = []
    px = c.px
    for y in range(H):
        row = bytearray(W * 3)
        for x in range(W):
            r = g = b = 0
            for dy in range(SS):
                base = ((y * SS + dy) * CW + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += px[i]
                    g += px[i + 1]
                    b += px[i + 2]
            n = SS * SS
            o = x * 3
            row[o] = r // n
            row[o + 1] = g // n
            row[o + 2] = b // n
        rows.append(bytes(row))
    return rows


def encode_png(rows):
    raw = b"".join(b"\x00" + row for row in rows)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    canvas = Canvas()
    draw_scene(canvas)
    png = encode_png(downsample(canvas))
    try:
        os.makedirs("/output", exist_ok=True)
        with open("/output/entry.png", "wb") as f:
            f.write(png)
    except OSError:
        with open("preview.png", "wb") as f:
            f.write(png)


if __name__ == "__main__":
    main()
