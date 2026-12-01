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


def _build(color, style, mood):
    surf = pygame.Surface((CW * K, CH * K), pygame.SRCALPHA)
    d = _D(surf)
    cx = 150
    skin = SKINS[style]
    skin_d = shade(skin, -22)
    hair = HAIRS[style]
    hair_hi = shade(hair, 38)
    jacket = color
    dark = shade(color, -26)
    mid = shade(color, -16)
    female = style in (1, 3)
    white = (246, 248, 252)

    # --- tóc phía sau
    if style == 1:
        d.rect(hair, cx - 86, 66, 172, 250, 74)
    elif style == 3:
        d.rect(hair, cx - 84, 66, 168, 176, 62)
        d.circ(hair, cx, 36, 24)
        d.circ(hair_hi, cx - 8, 28, 7)

    # --- thân: vai, tay áo, vest
    d.rect(jacket, cx - 114, 214, 228, 420, 74)
    d.rect(mid, cx - 114, 250, 40, 300, 20)       # bóng tay áo trái
    d.rect(mid, cx + 74, 250, 40, 300, 20)        # bóng tay áo phải
    d.line(dark, (cx - 76, 262), (cx - 80, 520), 3)
    d.line(dark, (cx + 76, 262), (cx + 80, 520), 3)
    # ve áo
    d.poly(dark, [(cx - 46, 206), (cx - 98, 234), (cx - 72, 346), (cx - 18, 300)])
    d.poly(dark, [(cx + 46, 206), (cx + 98, 234), (cx + 72, 346), (cx + 18, 300)])
    # áo sơ mi
    d.poly(white, [(cx - 34, 204), (cx + 34, 204), (cx, 296)])

    # --- cổ
    d.rect(shade(skin, -16), cx - 20, 166, 40, 50, 14)
    d.ell(shade(skin, -34), cx - 22, 190, 44, 24)  # bóng dưới cằm

    if female:
        d.poly(skin, [(cx - 24, 204), (cx + 24, 204), (cx, 252)])
        d.line((226, 190, 120), (cx - 22, 216), (cx, 256), 2)
        d.line((226, 190, 120), (cx + 22, 216), (cx, 256), 2)
        d.circ((246, 214, 140), cx, 258, 5)
    else:
        d.poly(white, [(cx - 42, 204), (cx - 2, 232), (cx - 30, 264)])
        d.poly(white, [(cx + 42, 204), (cx + 2, 232), (cx + 30, 264)])
        d.poly(shade(white, -26), [(cx - 42, 204), (cx - 2, 232), (cx - 8, 238), (cx - 36, 210)])
        d.poly(shade(white, -26), [(cx + 42, 204), (cx + 2, 232), (cx + 8, 238), (cx + 36, 210)])
        d.poly(TIE, [(cx - 10, 238), (cx + 10, 238), (cx + 15, 300), (cx, 324), (cx - 15, 300)])
        d.rect(shade(TIE, -30), cx - 11, 230, 22, 14, 5)

    # --- tai
    d.ell(shade(skin, -8), cx - 84, 116, 24, 34)
    d.ell(shade(skin, -8), cx + 60, 116, 24, 34)
    d.ell(skin_d, cx - 78, 124, 10, 18)
    d.ell(skin_d, cx + 68, 124, 10, 18)

    # --- đầu
    d.ell(skin, cx - 70, 50, 140, 154)
    d.ell(mix(skin, (255, 255, 255), 0.18), cx - 40, 66, 70, 40)  # sáng trán

    # --- tóc phía trước
    if style == 0:
        _hair_top(d, hair, cx, [(cx + 68, 128), (cx + 64, 96), (cx + 40, 80), (cx + 10, 76),
                                (cx - 16, 88), (cx - 42, 102), (cx - 62, 114), (cx - 68, 130)])
        d.line(hair_hi, (cx - 40, 62), (cx + 6, 54), 5)
    elif style == 1:
        arch = [(cx + 68, 130), (cx + 60, 100), (cx + 34, 78), (cx + 4, 66),
                (cx - 4, 66), (cx - 34, 78), (cx - 60, 100), (cx - 68, 130)]
        _hair_top(d, hair, cx, arch)
        lock = [(cx + 58, 98), (cx + 80, 130), (cx + 84, 204), (cx + 66, 214), (cx + 58, 150), (cx + 46, 110)]
        d.poly(hair, lock)
        d.poly(hair, _mirror(lock, cx))
        d.line(hair_hi, (cx - 36, 70), (cx - 8, 64), 5)
    elif style == 2:
        _hair_top(d, hair, cx, [(cx + 68, 126), (cx + 66, 92), (cx + 40, 84), (cx, 90),
                                (cx - 40, 84), (cx - 66, 92), (cx - 68, 126)])
        for tri in ([(cx - 36, 52), (cx - 18, 24), (cx + 2, 46)], [(cx - 8, 46), (cx + 12, 20), (cx + 32, 46)],
                    [(cx + 16, 50), (cx + 40, 32), (cx + 52, 62)]):
            d.poly(hair, tri)
        d.line(hair_hi, (cx - 40, 68), (cx - 8, 62), 4)
    else:
        _hair_top(d, hair, cx, [(cx + 68, 128), (cx + 64, 98), (cx + 40, 102), (cx, 106),
                                (cx - 40, 102), (cx - 64, 98), (cx - 68, 128)])
        lock = [(cx + 60, 100), (cx + 78, 130), (cx + 80, 184), (cx + 64, 192), (cx + 58, 140)]
        d.poly(hair, lock)
        d.poly(hair, _mirror(lock, cx))
        d.line(hair_hi, (cx - 34, 66), (cx + 4, 62), 5)

    # --- má hồng (trộn sẵn với màu da)
    blush = mix(skin, (250, 130, 140), 0.45 if mood != "angry" else 0.7)
    for dx in (-44, 44):
        d.ell(blush, cx + dx - 14, 142, 28, 18)

    # --- mắt
    ey = 130
    for dx in (-30, 30):
        ex = cx + dx
        d.ell((255, 255, 255), ex - 15, ey - 14, 30, 28)
        d.circ((84, 60, 52), ex, ey + 1, 11)
        d.circ((20, 18, 28), ex, ey + 1, 6)
        d.circ((255, 255, 255), ex + 4, ey - 4, 3.4)
        d.circ((255, 255, 255), ex - 4, ey + 6, 1.8)
        d.ell(INK, ex - 15, ey - 14, 30, 28, 2)
        d.line(INK, (ex - 16, ey - 10), (ex + 16, ey - 10), 3)  # mi trên
        inner = ex + (13 if dx < 0 else -13)
        outer = ex + (-13 if dx < 0 else 13)
        by = ey - 28
        if mood == "angry":
            a, b = (inner, by + 7), (outer, by - 4)
        elif mood == "worried":
            a, b = (inner, by - 7), (outer, by + 3)
        else:
            a, b = (inner, by - 1), (outer, by + 1)
        d.line(shade(hair, -6), a, b, 5)

    # --- mũi + miệng
    d.circ(shade(skin, -34), cx, 156, 3)
    my = 172
    if mood == "smile":
        d.arc(INK, cx - 22, my - 14, 44, 28, math.pi, 2 * math.pi, 4)
        d.line(INK, (cx - 22, my), (cx - 25, my - 4), 3)
        d.line(INK, (cx + 22, my), (cx + 25, my - 4), 3)
    elif mood in ("angry", "worried"):
        d.arc(INK, cx - 18, my + 2, 36, 22, 0, math.pi, 4)
    else:
        d.line(INK, (cx - 14, my + 2), (cx + 14, my + 2), 4)

    return pygame.transform.smoothscale(surf, (CW, CH))


_CACHE = {}
_DIM = {}


def draw_character(surf, color, name_initial, pos_x, mood, active, t):
    style = ord(name_initial[:1] or "A") % 4
    key = (tuple(color), style, mood)
    img = _CACHE.get(key)
    if img is None:
        img = _CACHE[key] = _build(tuple(color), style, mood)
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
