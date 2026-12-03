# -*- coding: utf-8 -*-
"""Nhân vật vẽ bằng hình học, supersample 2x rồi thu nhỏ cho mịn răng cưa.
Mỗi (màu áo, kiểu, cảm xúc) chỉ vẽ một lần rồi cache."""
import math

import pygame

K = 2                      # hệ số supersample
CW, CH = 300, 520          # kích thước ô nhân vật (1x)
INK = (38, 34, 52)

SKINS = [(247, 214, 186), (243, 207, 178), (232, 190, 156), (250, 222, 198)]
HAIRS = [(46, 36, 38), (96, 60, 42), (30, 32, 48), (122, 74, 50)]
TIE = (196, 72, 84)


def shade(c, d):
    return tuple(max(0, min(255, v + d)) for v in c[:3])


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class _D:
    """Bút vẽ làm việc ở toạ độ 1x, tự nhân K."""

    def __init__(self, surf):
        self.s = surf

    def ell(self, col, x, y, w, h, width=0):
        pygame.draw.ellipse(self.s, col, (x * K, y * K, w * K, h * K), width * K)

    def circ(self, col, x, y, r):
        pygame.draw.circle(self.s, col, (round(x * K), round(y * K)), round(r * K))

    def poly(self, col, pts):
        pygame.draw.polygon(self.s, col, [(x * K, y * K) for x, y in pts])

    def line(self, col, a, b, w):
        pygame.draw.line(self.s, col, (a[0] * K, a[1] * K), (b[0] * K, b[1] * K), max(1, round(w * K)))
        if w >= 3:  # đầu nét tròn
            self.circ(col, a[0], a[1], w / 2)
            self.circ(col, b[0], b[1], w / 2)

    def rect(self, col, x, y, w, h, r=0):
        pygame.draw.rect(self.s, col, (x * K, y * K, w * K, h * K), border_radius=r * K)

    def arc(self, col, x, y, w, h, a0, a1, wd):
        pygame.draw.arc(self.s, col, (x * K, y * K, w * K, h * K), a0, a1, max(1, round(wd * K)))


def _mirror(pts, cx):
    return [(2 * cx - x, y) for x, y in pts]


def _hair_top(d, col, cx, inner):
    """Mảng tóc phủ đỉnh đầu: cung ngoài + đường chân tóc `inner` (từ phải sang trái)."""
    outer = []
    for deg in range(180, 361, 6):
        a = math.radians(deg)
        outer.append((cx + 78 * math.cos(a), 126 + 88 * math.sin(a)))
    d.poly(col, outer + inner)


# Mỗi nhân vật: nữ?, kiểu tóc, màu tóc, màu da, trang phục
LOOKS = {
    "Lan":  (True,  "chignon", (38, 30, 36),    0, "scarf"),
    "Mai":  (True,  "long",    (88, 54, 44),    3, "lanyard"),
    "Hùng": (False, "short",   (66, 44, 34),    1, "lanyard"),
    "Dũng": (False, "side",    (30, 28, 38),    0, "tie"),
    "Tuấn": (False, "side",    (150, 150, 160), 1, "boss"),
    "Bảo":  (False, "short",   (92, 88, 92),    2, "tie"),
    "Phong": (False, "spiky",  (36, 32, 44),    0, "tie"),
}
FALLBACK = ["Hùng", "Mai", "Dũng", "Lan"]   # nhân vật của kịch bản tự thêm


def _outline(img, col=(58, 40, 52), r=4):
    """Viền đậm quanh cả nhân vật, kiểu tranh hoạt hình."""
    sil = pygame.mask.from_surface(img).to_surface(setcolor=col + (255,), unsetcolor=(0, 0, 0, 0))
    out = pygame.Surface(img.get_size(), pygame.SRCALPHA)
    for deg in range(0, 360, 30):
        a = math.radians(deg)
        out.blit(sil, (round(r * math.cos(a)), round(r * math.sin(a))))
    out.blit(img, (0, 0))
    return out


def _smooth(pts, closed=True, steps=8):
    """Nối các điểm bằng đường cong Catmull-Rom."""
    n, out = len(pts), []
    for i in range(n if closed else n - 1):
        p0, p1, p2, p3 = (pts[j % n] if closed else pts[max(0, min(n - 1, j))] for j in range(i - 1, i + 3))
        for k in range(steps):
            t = k / steps
            out.append(tuple(0.5 * (2 * p1[a] + (p2[a] - p0[a]) * t
                                    + (2 * p0[a] - 5 * p1[a] + 4 * p2[a] - p3[a]) * t * t
                                    + (3 * p1[a] - p0[a] - 3 * p2[a] + p3[a]) * t ** 3) for a in (0, 1)))
    if not closed:
        out.append(pts[-1])
    return out


def _build(color, name, mood):
    female, style, hair, tone, outfit = LOOKS[name]
    surf = pygame.Surface((CW * K, CH * K), pygame.SRCALPHA)
    d = _D(surf)
    cx = 150
    skin = SKINS[tone]
    line = (74, 48, 52)
    hair_d = shade(hair, -18)
    hair_hi = shade(hair, 34)
    jacket = (52, 62, 96) if outfit != "boss" else (56, 60, 78)
    jacket = {"Bảo": (112, 82, 66), "Mai": (206, 188, 160), "Phong": (70, 62, 100)}.get(name, jacket)
    dark = shade(jacket, -22)
    white = (248, 249, 253)
    shirt = (176, 206, 240) if female or outfit == "lanyard" else white

    # --- tóc phía sau
    if style == "long":       # tóc dài ôm vai, đuôi cụp vào
        d.poly(hair, _smooth([(cx, 32), (cx + 58, 46), (cx + 84, 98), (cx + 88, 170), (cx + 102, 236),
                              (cx + 90, 276), (cx + 62, 290), (cx, 262), (cx - 62, 290), (cx - 90, 276),
                              (cx - 102, 236), (cx - 88, 170), (cx - 84, 98), (cx - 58, 46)]))
    elif style == "chignon":  # búi tròn gọn
        d.circ(line, cx, 42, 34)
        d.circ(hair, cx, 42, 32)
        d.arc(hair_hi, cx - 22, 18, 44, 36, 0.6, 2.5, 3)

    # --- thân: vai xuôi, tay, vest
    w = 94 if female else 108
    body = [(cx - 30, 202), (cx - w + 26, 220), (cx - w, 252), (cx - w - 10, 520),
            (cx + w + 10, 520), (cx + w, 252), (cx + w - 26, 220), (cx + 30, 202)]
    d.poly(jacket, body)
    for s in (-1, 1):
        d.line(dark, (cx + s * (w - 30), 280), (cx + s * (w - 24), 520), 3)
        if outfit == "boss":
            for k in (14, 44):
                d.line(shade(jacket, 30), (cx + s * k, 330), (cx + s * k, 520), 1)

    # --- cổ, sơ mi
    d.rect(shade(skin, -14), cx - 18, 168, 36, 50, 12)
    d.poly(shirt, [(cx - 34, 204), (cx + 34, 204), (cx, 312)])
    d.poly(shade(skin, -14), [(cx - 17, 204), (cx + 17, 204), (cx, 228)])
    for s in (-1, 1):   # cổ áo
        d.poly(white if not female else shade(shirt, 18),
               [(cx + s * 19, 198), (cx, 228), (cx + s * 24, 244), (cx + s * 36, 208)])

    if outfit in ("tie", "boss"):
        tie = {"Dũng": (176, 48, 62), "Bảo": (196, 150, 70), "Phong": shade(color, 20)}.get(name, (112, 118, 138))
        d.poly(tie, [(cx - 9, 228), (cx + 9, 228), (cx + 6, 242), (cx - 6, 242)])
        d.poly(tie, [(cx - 6, 242), (cx + 6, 242), (cx + 14, 300), (cx, 320), (cx - 14, 300)])

    # --- ve áo
    for s in (-1, 1):
        d.poly(dark, [(cx + s * 34, 204), (cx + s * 66, 222), (cx + s * 54, 262),
                      (cx + s * 66, 270), (cx + s * 4, 346), (cx + s * 16, 296)])
    d.circ(shade(jacket, 60), cx, 364, 5)

    if outfit == "lanyard":
        for s in (-1, 1):
            d.line(color, (cx + s * 28, 208), (cx + s * 5, 300), 4)
        d.rect(color, cx - 22, 298, 44, 54, 6)
        d.rect(white, cx - 17, 308, 34, 38, 3)
        d.circ(shade(color, -30), cx, 320, 7)
        d.line((150, 156, 176), (cx - 10, 335), (cx + 10, 335), 3)
    elif outfit == "scarf":
        silk = mix(color, white, 0.65)
        d.poly(silk, [(cx - 30, 204), (cx + 30, 204), (cx + 12, 232), (cx - 12, 232)])
        d.poly(silk, [(cx - 4, 226), (cx - 30, 288), (cx - 6, 276)])
        d.poly(shade(silk, -20), [(cx + 4, 226), (cx + 26, 272), (cx + 4, 268)])
        d.circ(color, cx, 228, 10)
    elif outfit == "boss":
        d.poly(white, [(cx + 52, 292), (cx + 62, 280), (cx + 68, 290), (cx + 76, 284), (cx + 78, 296)])

    # --- tai + khuôn mặt tròn kiểu chibi
    for s in (-1, 1):
        d.circ(line, cx + s * 70, 136, 16)
        d.circ(skin, cx + s * 70, 136, 14)
        d.circ(shade(skin, -26), cx + s * 72, 137, 6)
    d.ell(line, cx - 73, 51, 146, 148)
    d.ell(skin, cx - 71, 52, 142, 145)

    # --- má hồng, mắt, mày
    blush = mix(skin, (248, 112, 116), 0.42 if mood != "angry" else 0.62)
    for s in (-1, 1):
        d.ell(blush, cx + s * 45 - 15, 148, 30, 19)
    brow = shade(hair, -10) if outfit != "boss" else (118, 116, 126)
    for s in (-1, 1):
        ex, ey = cx + s * 31, 133
        if outfit == "boss":   # mắt hẹp, điềm đạm
            d.ell((46, 32, 34), ex - 7, ey - 6, 14, 14)
            d.circ(white, ex + 2, ey - 2, 1.6)
            d.line((74, 54, 54), (ex - 11, ey - 5), (ex + 11, ey - 5), 3)
        else:
            d.ell((46, 28, 32), ex - 11, ey - 15, 22, 30)
            d.ell((112, 66, 48), ex - 8, ey - 2, 16, 15)
            d.circ(white, ex + 4, ey - 7, 4.5)
            d.circ(white, ex - 4, ey + 6, 2)
        if female:
            d.line((46, 28, 32), (ex - 11, ey - 10), (ex + 11, ey - 10), 3)
            d.line((46, 28, 32), (ex + s * 9, ey - 10), (ex + s * 17, ey - 15), 3)
        inner, outer, by = ex - s * 11, ex + s * 13, 106
        lift = {"angry": (6, -4), "worried": (-6, 3)}.get(mood, (0, 1))
        d.line(brow, (inner, by + lift[0]), (outer, by + lift[1]), 4)

    d.line(shade(skin, -46), (cx - 3, 156), (cx + 3, 156), 3)
    if mood == "smile":
        d.ell((150, 54, 62), cx - 18, 156, 36, 28)
        d.rect(skin, cx - 20, 154, 40, 15)
        d.line(line, (cx - 18, 169), (cx + 18, 169), 3)
    elif mood in ("angry", "worried"):
        d.arc(line, cx - 15, 170, 30, 20, 0.3, math.pi - 0.3, 3.5)
    else:
        d.arc(line, cx - 18, 154, 36, 22, math.pi + 0.5, 2 * math.pi - 0.5, 3.5)

    # --- tóc phía trước
    def strands(*paths):
        for path in paths:
            pts = _smooth([(cx + x, y) for x, y in path], closed=False)
            for p0, p1 in zip(pts, pts[1:]):
                d.line(hair_hi, p0, p1, 2.5)

    if style == "long":       # mái bay rẽ lệch, hai lọn ôm má
        d.poly(hair, _smooth([(cx + x, y) for x, y in (
            (-76, 140), (-80, 90), (-54, 52), (0, 36), (54, 52), (80, 90), (76, 140),
            (64, 120), (50, 96), (38, 80), (22, 96), (-6, 108), (-38, 110), (-58, 106), (-66, 126))]))
        for k in (-1, 1):
            d.poly(hair, _smooth([(cx + k * x, y) for x, y in (
                (62, 84), (80, 124), (82, 178), (76, 214), (62, 232), (66, 196), (68, 150), (58, 110))]))
        strands([(34, 62), (14, 84), (-20, 98), (-52, 100)], [(40, 60), (60, 78), (70, 104)],
                [(24, 52), (-18, 54), (-52, 74)])
    elif style == "chignon":  # chải mượt rẽ ngôi lệch, vén sau tai
        d.poly(hair, _smooth([(cx + x, y) for x, y in (
            (-74, 134), (-78, 94), (-52, 60), (0, 48), (52, 60), (78, 94), (74, 134),
            (66, 128), (58, 104), (42, 84), (28, 72), (12, 88), (-18, 102), (-48, 106), (-64, 120))]))
        strands([(28, 66), (2, 80), (-34, 90), (-64, 108)], [(32, 66), (54, 82), (68, 112)])
    else:                     # tóc nam: mái rẽ lệch, nét cong mềm
        top = {"side": 30, "short": 38, "spiky": 34}[style]
        flip = -1 if style == "short" else 1
        # đường bao ngoài (trái -> phải) rồi mái (phải -> trái)
        pts = [(-71, 138), (-80, 98), (-68, 62), (-40, top + 6), (-4, top), (36, top + 2),
               (66, top + 24), (79, 80), (77, 110), (71, 138), (64, 134), (61, 108),
               (50, 90), (30, 98), (4, 102), (-22, 100), (-4, 92), (12, 78),
               (-14, 88), (-42, 94), (-59, 110), (-64, 134)]
        if style == "spiky":  # mái xuống thấp, có lọn
            pts[12:19] = [(48, 94), (34, 110), (24, 90), (6, 108), (-6, 88), (-28, 104), (-32, 86)]
        if outfit == "boss":     # chân tóc cao, lộ trán
            pts[12:20] = [(52, 76), (34, 76), (14, 74), (-8, 72), (0, 66), (10, 62), (-24, 68), (-48, 76)]
        d.poly(hair, _smooth([(cx + flip * x, y) for x, y in pts]))
        for strand in ([(14, 74), (-12, 66), (-42, 76), (-60, 98)],
                       [(22, 68), (40, 66), (58, 78), (68, 100)],
                       [(20, 62), (0, top + 14), (-30, top + 18)]):
            line_pts = _smooth([(cx + flip * x, y) for x, y in strand], closed=False)
            for p0, p1 in zip(line_pts, line_pts[1:]):
                d.line(hair_hi, p0, p1, 3)

    if name in ("Tuấn", "Bảo"):   # nếp nhăn: trán, đuôi mắt, bọng mắt, rãnh mũi má
        wr = shade(skin, -70)
        for y, half in ((82, 22), (91, 30)) if name == "Tuấn" else ((91, 22),):
            d.arc(wr, cx - half, y, half * 2, 14, 0.5, math.pi - 0.5, 2)
        d.line(wr, (cx - 4, 112), (cx - 6, 122), 2)
        d.line(wr, (cx + 4, 112), (cx + 6, 122), 2)
        for k in (-1, 1):
            d.line(wr, (cx + k * 55, 132), (cx + k * 65, 127), 2)
            d.line(wr, (cx + k * 55, 139), (cx + k * 65, 141), 2)
            d.line(wr, (cx + k * 22, 149), (cx + k * 40, 148), 1.5)
            d.line(wr, (cx + k * 16, 158), (cx + k * 28, 180), 2.5)
    if name == "Bảo":             # ria mép
        d.poly((92, 88, 92), _smooth([(cx - 24, 170), (cx - 8, 160), (cx, 163), (cx + 8, 160),
                                      (cx + 24, 170), (cx, 167)]))
    if name in ("Tuấn", "Hùng"):  # kính
        for s in (-1, 1):
            d.ell((84, 70, 74), cx + s * 31 - 23, 114, 46, 38, 2)
        d.line((84, 70, 74), (cx - 8, 131), (cx + 8, 131), 2.5)

    return _outline(pygame.transform.smoothscale(surf, (CW, CH)), r=3)


_CACHE = {}
_DIM = {}


def draw_character(surf, color, name_initial, pos_x, mood, active, t):
    name = next((n for n in LOOKS if n[0] == name_initial), None)
    if name is None:
        name = FALLBACK[ord(name_initial[:1] or "A") % len(FALLBACK)]
    key = (tuple(color), name, mood)
    img = _CACHE.get(key)
    if img is None:
        img = _CACHE[key] = _build(tuple(color), name, mood)
    if not active:
        dim = _DIM.get(key)
        if dim is None:
            dim = img.copy()
            dim.fill((168, 172, 192, 255), special_flags=pygame.BLEND_RGBA_MULT)
            _DIM[key] = dim
        img = dim
    bob = int(math.sin(t * 5) * 4) if active else 0
    surf.blit(img, (pos_x - CW // 2, 136 + bob))


# =============================================================== BỐI CẢNH
from . import ui  # noqa: E402  (dùng lại các hàm gradient/glow)

W, H = ui.W, ui.H
FY = 470  # đường sàn


def _ceiling(s):
    ui._gradient(s, (238, 240, 246), (208, 212, 226), (0, 0, W, 48))
    pygame.draw.line(s, (186, 192, 208), (0, 48), (W, 48), 2)
    for i in range(5):
        x = 90 + i * 255
        ui._glow(s, x + 85, 40, 120, (255, 246, 210), 46)
        pygame.draw.rect(s, (255, 253, 242), (x, 14, 170, 14), border_radius=7)


def _wall(s, top, bot, rail=None):
    ui._gradient(s, top, bot, (0, 48, W, FY - 48))
    line = shade(top, -10)
    for x in range(0, W, 160):  # khe ốp tường
        pygame.draw.line(s, line, (x, 48), (x, FY), 1)
    if rail:
        pygame.draw.rect(s, rail, (0, FY - 150, W, 150))
        pygame.draw.rect(s, shade(rail, 26), (0, FY - 154, W, 6))
        pygame.draw.line(s, shade(rail, -18), (0, FY - 148), (W, FY - 148), 2)
        for x in range(80, W, 160):
            pygame.draw.rect(s, shade(rail, -9), (x - 56, FY - 128, 112, 100), 2, border_radius=4)
    pygame.draw.rect(s, shade(bot, -70), (0, FY - 14, W, 14))
    pygame.draw.line(s, shade(bot, -40), (0, FY - 14), (W, FY - 14), 2)


def _carpet(s, top, bot):
    ui._floor(s, FY, top, bot)
    y, step = FY, 14
    while y < H:  # đường gạch ngang, thưa dần theo phối cảnh
        y += step
        step += 5
        pygame.draw.line(s, shade(top, -14), (0, y), (W, y), 1)


def _plant(s, x, y, k=1.0, pot=(214, 206, 196)):
    pygame.draw.rect(s, pot, (x - 26 * k, y - 46 * k, 52 * k, 46 * k), border_radius=int(10 * k))
    pygame.draw.rect(s, shade(pot, -26), (x - 26 * k, y - 46 * k, 52 * k, 8 * k), border_radius=int(4 * k))
    for ang, L, col in ((-58, 70, (52, 140, 96)), (-30, 96, (70, 164, 110)), (0, 110, (86, 182, 124)),
                        (30, 96, (62, 152, 102)), (58, 70, (52, 140, 96))):
        a = math.radians(ang)
        bx, by = x, y - 44 * k
        tx, ty = bx + L * k * math.sin(a), by - L * k * math.cos(a)
        nx, ny = math.cos(a) * 14 * k, math.sin(a) * 14 * k
        mx, my = (bx + tx) / 2, (by + ty) / 2
        pygame.draw.polygon(s, col, [(bx, by), (mx - nx, my - ny), (tx, ty), (mx + nx, my + ny)])


def _window(s, x, y, w, h, seed=7):
    sub = pygame.Surface((w, h))
    ui._gradient(sub, (118, 176, 234), (226, 240, 252), (0, 0, w, h))
    ui._glow(sub, int(w * .75), int(h * .25), 90, (255, 244, 200), 90)
    rnd = seed
    px = -10
    while px < w:
        rnd = (rnd * 1103515245 + 12345) & 0x7FFFFFFF
        bw, bh = 34 + rnd % 36, 50 + (rnd >> 7) % 110
        c = (150 + (rnd >> 4) % 30, 176 + (rnd >> 6) % 24, 214)
        pygame.draw.rect(sub, c, (px, h - bh, bw - 3, bh))
        for wy in range(h - bh + 8, h - 8, 14):
            for wx in range(px + 6, px + bw - 12, 12):
                pygame.draw.rect(sub, (236, 246, 255), (wx, wy, 5, 7))
        px += bw
    s.blit(sub, (x, y))
    pygame.draw.rect(s, (250, 250, 250), (x, y, w, h), 7, border_radius=6)
    pygame.draw.line(s, (250, 250, 250), (x + w // 2, y), (x + w // 2, y + h), 4)
    pygame.draw.rect(s, (226, 228, 234), (x - 10, y + h, w + 20, 10), border_radius=4)


def _screen(s, x, y, w, h):
    pygame.draw.rect(s, (24, 28, 44), (x, y, w, h), border_radius=12)
    ui._glow(s, x + w // 2, y + h // 2, w // 2 + 60, (140, 184, 255), 36)
    ix, iy, iw, ih = x + 16, y + 16, w - 32, h - 32
    ui._gradient(s, (70, 128, 214), (130, 184, 244), (ix, iy, iw, ih))
    for i in range(1, 4):
        pygame.draw.line(s, (176, 208, 248), (ix + 10, iy + ih * i // 4), (ix + iw - 10, iy + ih * i // 4), 1)
    n = 5
    pts = []
    for i in range(n):
        bw = iw // (n * 2)
        bx = ix + 24 + i * (iw - 48) // n
        bh = int(ih * (0.28 + 0.12 * i))
        pygame.draw.rect(s, (255, 200, 118), (bx, iy + ih - 12 - bh, bw, bh), border_radius=5)
        pts.append((bx + bw // 2, iy + ih - 12 - bh - 16))
    pygame.draw.lines(s, (255, 255, 255), False, pts, 3)
    for p in pts:
        pygame.draw.circle(s, (255, 255, 255), p, 5)
    pygame.draw.rect(s, (24, 28, 44), (x + w // 2 - 6, y + h, 12, 10))


def _lamp_glow(s):
    ui._glow(s, W // 2, 220, 420, (255, 240, 205), 34)


def _bg_meeting_new(s):
    _ceiling(s)
    _wall(s, (228, 232, 242), (200, 208, 226), rail=(142, 152, 182))
    _window(s, 36, 92, 250, 230, 11)
    _screen(s, 400, 74, 480, 250)
    # tranh + bảng nội quy bên phải
    pygame.draw.rect(s, (252, 252, 248), (1000, 100, 220, 140), border_radius=6)
    pygame.draw.rect(s, (176, 150, 116), (1000, 100, 220, 140), 6, border_radius=6)
    for i in range(4):
        pygame.draw.line(s, (170, 176, 196), (1022, 130 + i * 24), (1198 - (i % 2) * 40, 130 + i * 24), 4)
    _carpet(s, (104, 112, 140), (58, 62, 86))
    # ghế sau bàn
    for cxp in (170, 360, 920, 1110):
        pygame.draw.rect(s, (52, 58, 82), (cxp - 44, 336, 88, 120), border_radius=24)
        pygame.draw.rect(s, (74, 82, 112), (cxp - 36, 344, 72, 70), border_radius=18)
    # bóng bàn + bàn họp
    sh = pygame.Surface((1100, 190), pygame.SRCALPHA)
    pygame.draw.ellipse(sh, (10, 12, 28, 90), (0, 40, 1100, 140))
    s.blit(sh, (90, 440))
    pygame.draw.ellipse(s, (86, 60, 46), (170, 424, 940, 144))
    pygame.draw.ellipse(s, (150, 110, 80), (170, 400, 940, 136))
    pygame.draw.ellipse(s, (186, 146, 108), (214, 412, 852, 104))
    pygame.draw.ellipse(s, (206, 168, 128), (330, 424, 500, 36))
    # đồ trên bàn: laptop, giấy, cốc
    for lx in (520, 700):
        pygame.draw.rect(s, (60, 66, 84), (lx, 440, 70, 44), border_radius=4)
        pygame.draw.rect(s, (136, 200, 246), (lx + 5, 445, 60, 32), border_radius=2)
        pygame.draw.rect(s, (176, 182, 196), (lx - 6, 484, 82, 7), border_radius=3)
    pygame.draw.polygon(s, (250, 250, 246), [(610, 470), (660, 466), (668, 488), (616, 492)])
    pygame.draw.rect(s, (240, 244, 250), (806, 458, 20, 24), border_radius=5)
    pygame.draw.rect(s, (240, 244, 250), (436, 462, 20, 24), border_radius=5)
    _plant(s, 1210, 466, 1.0, (200, 196, 190))
    _plant(s, 62, 466, 0.8, (200, 196, 190))


def _desk(s, x, y, k=1.0, lit=(112, 190, 240)):
    # bàn + màn hình + bàn phím + cốc
    pygame.draw.rect(s, (84, 62, 52), (x + 14 * k, y + 22 * k, 182 * k, 56 * k), border_radius=4)
    pygame.draw.rect(s, (186, 146, 108), (x, y, 210 * k, 24 * k), border_radius=int(6 * k))
    pygame.draw.rect(s, (214, 176, 136), (x, y, 210 * k, 7 * k), border_radius=int(4 * k))
    mx, my, mw, mh = x + 52 * k, y - 84 * k, 106 * k, 74 * k
    pygame.draw.rect(s, (34, 38, 54), (mx, my, mw, mh), border_radius=int(7 * k))
    ui._gradient(s, lit, shade(lit, 40), (int(mx + 6 * k), int(my + 6 * k), int(mw - 12 * k), int(mh - 12 * k)))
    for i in range(3):
        pygame.draw.line(s, (236, 246, 255), (mx + 14 * k, my + (20 + i * 16) * k),
                         (mx + (70 + 14 * (i % 2)) * k, my + (20 + i * 16) * k), max(1, int(2 * k)))
    pygame.draw.rect(s, (34, 38, 54), (x + 98 * k, y - 10 * k, 14 * k, 12 * k))
    pygame.draw.rect(s, (60, 66, 84), (x + 70 * k, y - 4 * k, 70 * k, 6 * k), border_radius=3)
    pygame.draw.rect(s, (236, 240, 248), (x + 168 * k, y - 20 * k, 16 * k, 20 * k), border_radius=4)


def _bg_office_new(s):
    _ceiling(s)
    _wall(s, (238, 236, 228), (214, 220, 228), rail=(176, 170, 156))
    _window(s, 70, 84, 380, 240, 23)
    ui._glow(s, 260, 380, 220, (255, 238, 190), 44)
    # đồng hồ + bảng ghi chú
    pygame.draw.circle(s, (250, 250, 250), (640, 130), 40)
    pygame.draw.circle(s, (70, 76, 96), (640, 130), 40, 5)
    pygame.draw.line(s, (50, 54, 70), (640, 130), (640, 104), 4)
    pygame.draw.line(s, (50, 54, 70), (640, 130), (660, 138), 3)
    pygame.draw.rect(s, (250, 250, 246), (930, 90, 250, 156), border_radius=6)
    pygame.draw.rect(s, (170, 150, 120), (930, 90, 250, 156), 6, border_radius=6)
    for i, c in enumerate(((255, 200, 120), (140, 210, 190), (240, 150, 150))):
        pygame.draw.rect(s, c, (952 + i * 74, 112, 58, 46), border_radius=4)
        pygame.draw.line(s, (120, 120, 120), (960 + i * 74, 178), (1000 + i * 74, 178), 3)
    _carpet(s, (128, 134, 152), (78, 82, 104))
    # hàng bàn phía sau (nhỏ hơn) tạo chiều sâu
    for i in range(5):
        _desk(s, 90 + i * 240, 392, 0.62, (150, 204, 240))
    # vách ngăn
    pygame.draw.rect(s, (150, 158, 178), (0, 300, 30, 170))
    # bàn phía trước
    for i in range(3):
        _desk(s, 500 + i * 250, 400, 1.0)
    # bóng bàn trên sàn
    _plant(s, 40, 468, 1.0)
    _plant(s, 1240, 468, 0.9)


def _bg_title_new(s):
    ui._gradient(s, (92, 164, 234), (226, 240, 252), (0, 0, W, H - 130))
    ui._gradient(s, (226, 240, 252), (255, 236, 206), (0, H - 130, W, 130))
    ui._glow(s, 1090, 110, 300, (255, 244, 200), 110)
    pygame.draw.circle(s, (255, 250, 224), (1090, 110), 48)
    ui._cloud(s, 90, 90, 1.0)
    ui._cloud(s, 880, 250, 0.8)
    ui._cloud(s, 300, 380, 0.7)
    ui._skyline(s, ((176, 200, 234), (162, 188, 228), (188, 210, 240)), (232, 242, 253), 150, 300, 11, 0)
    ui._skyline(s, ((112, 140, 194), (98, 126, 184), (122, 148, 200)), (210, 228, 250), 90, 210, 29, 0)
    # toà nhà chính kính phản chiếu ở giữa-phải
    bx, by, bw, bh = 880, 190, 220, H - 190
    ui._gradient(s, (70, 108, 176), (112, 150, 214), (bx, by, bw, bh))
    for gy in range(by + 12, H, 30):
        for gx in range(bx + 12, bx + bw - 14, 34):
            pygame.draw.rect(s, (190, 220, 250) if (gx + gy) % 3 else (255, 238, 190), (gx, gy, 22, 18), border_radius=2)
    pygame.draw.rect(s, (54, 84, 144), (bx - 8, by - 12, bw + 16, 14), border_radius=4)
    pygame.draw.line(s, (54, 84, 144), (bx + bw // 2, by - 12), (bx + bw // 2, by - 60), 4)
    # cây xanh + đường phía dưới
    for tx in range(30, W, 170):
        pygame.draw.rect(s, (110, 82, 62), (tx - 5, H - 92, 10, 40))
        pygame.draw.circle(s, (70, 160, 108), (tx, H - 112), 30)
        pygame.draw.circle(s, (96, 188, 130), (tx - 8, H - 122), 18)
    pygame.draw.rect(s, (92, 98, 120), (0, H - 50, W, 50))
    pygame.draw.rect(s, (214, 220, 232), (0, H - 54, W, 6))
    for lx in range(20, W, 120):
        pygame.draw.rect(s, (250, 240, 200), (lx, H - 26, 60, 6), border_radius=3)


def _decorate_room(builder):
    """Thêm trần đèn + len chân tường cho nền lobby/pantry cũ."""
    def run(s):
        builder(s)
        _ceiling(s)
        pygame.draw.rect(s, (96, 100, 118), (0, FY - 12, W, 12))
        pygame.draw.line(s, (150, 154, 170), (0, FY - 12), (W, FY - 12), 2)
    return run


BUILDERS = {
    "title": _bg_title_new,
    "office": _bg_office_new,
    "meeting": _bg_meeting_new,
    "lobby": _decorate_room(ui._bg_lobby),
    "pantry": _decorate_room(ui._bg_pantry),
}
