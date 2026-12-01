# -*- coding: utf-8 -*-
"""Vẽ giao diện bằng pygame: nền, nhân vật, hộp thoại, nút, thanh chỉ số.
Không dùng file ảnh: mọi thứ vẽ bằng hình học để game nhẹ và chạy được trên web.
Font: Fira Sans (hỗ trợ đủ dấu tiếng Việt), DejaVu Sans làm dự phòng."""
import math
import os

import pygame

W, H = 1280, 720
DIALOG_Y = 500
FONT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "assets", "fonts")

# Bảng màu: xanh đêm + tím mận, điểm nhấn vàng hổ phách và xanh ngọc
WHITE = (255, 255, 255)
TEXT = (238, 241, 250)
INK = (38, 34, 52)
PANEL = (21, 24, 46)
PANEL_LIGHT = (38, 44, 82)
ACCENT = (255, 194, 112)
TEAL = (98, 208, 196)
MUTED = (176, 182, 208)
GOOD = (112, 218, 160)
BAD = (244, 114, 114)
EDGE = (96, 108, 168)
DAY_INK = (26, 38, 84)       # chữ tiêu đề trên nền trời sáng
DAY_MUTED = (70, 84, 124)
DAY_TEAL = (14, 116, 128)
DAY_ORANGE = (222, 108, 44)
TINT = (238, 243, 255)        # nền nhạt trong thẻ
CARD = (250, 251, 255)        # thẻ sáng
CARD_EDGE = (206, 214, 238)
OK_FILL, OK_INK = (214, 244, 226), (20, 104, 64)
BAD_FILL, BAD_INK = (252, 223, 223), (158, 36, 36)
MID_FILL, MID_INK = (255, 236, 196), (138, 86, 6)
STAT_COLORS = {"empathy": (236, 98, 140), "professionalism": (64, 112, 224), "trust": (22, 160, 140)}
STAT_FALLBACK = [(22, 160, 140), (222, 108, 44), (124, 92, 214), (64, 112, 224)]


class SafeFont:
    """Bọc pygame Font: nếu một chuỗi chữ bị vẽ hỏng (thành ô đặc không có hình chữ)
    thì tự vẽ lại bằng font dự phòng để game luôn đọc được."""

    def __init__(self, main, fallback):
        self.main = main
        self.fb = fallback

    def size(self, text):
        return self.main.size(text)

    def get_linesize(self):
        return self.main.get_linesize()

    def get_height(self):
        return self.main.get_height()

    def __getattr__(self, name):
        # các hàm khác của pygame Font (get_ascent, ...) chuyển thẳng cho font chính
        return getattr(self.main, name)

    @staticmethod
    def _solid(img):
        w, h = img.get_size()
        if w < 8 or h < 8 or not (img.get_flags() & pygame.SRCALPHA):
            return False
        xs = (1, w // 4, w // 2, (3 * w) // 4, w - 2)
        return all(img.get_at((x, 1))[3] > 200 for x in xs)

    def render(self, text, antialias, color):
        img = self.main.render(text, antialias, color)
        if self._solid(img):
            img = self.fb.render(text, antialias, color)
        return img


class Fonts:
    def __init__(self):
        def load(f, size):
            try:
                return pygame.font.Font(os.path.join(FONT_DIR, f), size)
            except Exception:
                return pygame.font.SysFont("arial,dejavusans", size)

        def mk(f, size, fb="DejaVuSans.ttf"):
            return SafeFont(load(f, size), load(fb, size))

        self.small = mk("FiraSans-Regular.ttf", 18)
        self.body = mk("FiraSans-Regular.ttf", 24)
        self.name = mk("FiraSans-SemiBold.ttf", 24, "DejaVuSans-Bold.ttf")
        self.button = mk("FiraSans-Medium.ttf", 22)
        self.title = mk("FiraSans-Bold.ttf", 60, "DejaVuSans-Bold.ttf")
        self.h2 = mk("FiraSans-SemiBold.ttf", 36, "DejaVuSans-Bold.ttf")
        self.h3 = mk("FiraSans-SemiBold.ttf", 30, "DejaVuSans-Bold.ttf")


def wrap_text(font, text, max_w):
    """Ngắt dòng theo từ, đo bằng font để đúng với tiếng Việt."""
    lines = []
    for para in text.split("\n"):
        words = para.split(" ")
        cur = ""
        for w in words:
            test = w if not cur else cur + " " + w
            if font.size(test)[0] <= max_w or not cur:
                cur = test
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
    return lines


def draw_text(surf, font, text, pos, color=WHITE, center=False):
    img = font.render(text, True, color)
    r = img.get_rect()
    if center:
        r.center = pos
    else:
        r.topleft = pos
    surf.blit(img, r)
    return r


def draw_wrapped(surf, font, text, rect, color=WHITE, line_gap=6, max_lines=None):
    lines = wrap_text(font, text, rect[2])
    if max_lines:
        lines = lines[:max_lines]
    y = rect[1]
    for ln in lines:
        draw_text(surf, font, ln, (rect[0], y), color)
        y += font.get_linesize() + line_gap
    return y


def rounded_panel(surf, rect, color, alpha=230, radius=16, border=None):
    panel = pygame.Surface((rect[2], rect[3]), pygame.SRCALPHA)
    pygame.draw.rect(panel, tuple(color) + (alpha,), (0, 0, rect[2], rect[3]), border_radius=radius)
    if border:
        pygame.draw.rect(panel, border, (0, 0, rect[2], rect[3]), 2, border_radius=radius)
    surf.blit(panel, (rect[0], rect[1]))


def soft_shadow(surf, rect, radius=16, spread=10, alpha=70, dy=6):
    """Bóng đổ mềm: vài lớp bo tròn chồng nhau, càng vào trong càng đậm."""
    x, y, w, h = rect
    layer = pygame.Surface((w + spread * 2, h + spread * 2), pygame.SRCALPHA)
    steps = 4
    for i in range(steps):
        inset = (spread * i) // steps
        pygame.draw.rect(layer, (10, 14, 40, max(3, alpha * (i + 1) // steps)),
                         (inset, inset, w + 2 * (spread - inset), h + 2 * (spread - inset)),
                         border_radius=radius + spread - inset)
    surf.blit(layer, (x - spread, y - spread + dy))


def pill_text(surf, font, text, cx, cy, color, fill=WHITE, alpha=190, padx=26, h=38, border=None):
    """Viên thuốc bo tròn chứa một dòng chữ, căn giữa tại (cx, cy)."""
    w = font.size(text)[0] + padx * 2
    rect = (cx - w // 2, cy - h // 2, w, h)
    rounded_panel(surf, rect, fill, alpha, h // 2, border=border)
    draw_text(surf, font, text, (cx, cy), color, center=True)
    return pygame.Rect(rect)



# ------------------------------------------------------- thẻ sáng, chip, tiện ích
def veil(surf, rgba):
    """Phủ một lớp màu mờ lên toàn màn hình."""
    layer = pygame.Surface((W, H), pygame.SRCALPHA)
    layer.fill(rgba)
    surf.blit(layer, (0, 0))


def light_card(surf, rect, radius=24):
    """Thẻ sáng bo tròn có bóng đổ mềm."""
    soft_shadow(surf, rect, radius, 12, 60, 6)
    rounded_panel(surf, rect, CARD, 244, radius, border=CARD_EDGE)


def chip(surf, font, text, rect, fill, ink):
    """Viên thuốc màu chứa chữ căn giữa."""
    rounded_panel(surf, rect, fill, 255, rect[3] // 2)
    draw_text(surf, font, text, (rect[0] + rect[2] // 2, rect[1] + rect[3] // 2), ink, center=True)


def short(text, n):
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[:n - 1].rstrip() + "\u2026"


def text_height(font, text, width, gap=6, max_lines=None):
    """Chiều cao khối chữ khi ngắt dòng, khớp với draw_wrapped."""
    lines = wrap_text(font, text, width)
    if max_lines:
        lines = lines[:max_lines]
    return len(lines) * (font.get_linesize() + gap)


def stat_color(key, i=0):
    return STAT_COLORS.get(key) or STAT_FALLBACK[i % len(STAT_FALLBACK)]


def draw_info_chip(surf, fonts, text, x, y, h=40, dot=None):
    """Chip trắng: chấm màu + một dòng chữ. x, y là góc trên trái; rộng = chữ + 58."""
    w = fonts.small.size(text)[0] + 58
    soft_shadow(surf, (x, y, w, h), h // 2, 6, 40, 3)
    rounded_panel(surf, (x, y, w, h), WHITE, 238, h // 2, border=CARD_EDGE)
    pygame.draw.circle(surf, dot or DAY_TEAL, (x + 24, y + h // 2), 6)
    draw_text(surf, fonts.small, text, (x + 40, y + (h - fonts.small.get_height()) // 2), DAY_INK)
    return pygame.Rect(x, y, w, h)


def draw_prompt_card(surf, fonts, prompt, top=164):
    """Thẻ câu hỏi ở màn chọn. Trả về toạ độ y đáy thẻ."""
    w = 1000
    x = (W - w) // 2
    inner = w - 72
    lines = wrap_text(fonts.name, prompt, inner)[:2]
    h = 20 + 24 + len(lines) * (fonts.name.get_linesize() + 4) + 16
    light_card(surf, (x, top, w, h), 22)
    draw_text(surf, fonts.small, "CHỌN CÁCH ỨNG XỬ", (x + 36, top + 14), DAY_TEAL)
    y = top + 14 + 24
    for ln in lines:
        draw_text(surf, fonts.name, ln, (x + 36, y), DAY_INK)
        y += fonts.name.get_linesize() + 4
    return top + h


# ---------------------------------------------------------------- nền cảnh
def _gradient(surf, top, bottom, rect):
    x, y, w, h = rect
    for i in range(h):
        t = i / max(1, h - 1)
        c = tuple(int(top[k] + (bottom[k] - top[k]) * t) for k in range(3))
        pygame.draw.line(surf, c, (x, y + i), (x + w - 1, y + i))


def _glow(surf, cx, cy, r, color, alpha=60):
    """Vòng sáng mềm: nhiều vòng tròn trong suốt chồng lên nhau."""
    layer = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
    steps = 10
    for i in range(steps):
        rr = int(r * (1 - i / steps))
        pygame.draw.circle(layer, color + (max(2, alpha // steps),), (r, r), rr)
    surf.blit(layer, (cx - r, cy - r))


def _floor(surf, floor_y, top, bottom):
    _gradient(surf, top, bottom, (0, floor_y, W, H - floor_y))
    for i in range(1, 9):  # vạch gạch sàn có phối cảnh nhẹ
        x = int(W * i / 9)
        pygame.draw.line(surf, tuple(max(0, c - 12) for c in top), (W // 2 + (x - W // 2) // 3, floor_y),
                         (x - (W // 2 - x) // 2, H), 1)
    pygame.draw.line(surf, tuple(min(255, c + 30) for c in top), (0, floor_y), (W, floor_y), 3)


def _vignette(surf):
    """Tối dần ở mép dưới để hộp thoại dễ đọc."""
    layer = pygame.Surface((W, H), pygame.SRCALPHA)
    for i in range(260):
        a = int(150 * (i / 260) ** 2)
        pygame.draw.line(layer, (10, 12, 28, a), (0, H - 260 + i), (W, H - 260 + i))
    surf.blit(layer, (0, 0))


def _cloud(s, x, y, k=1.0):
    layer = pygame.Surface((int(300 * k), int(110 * k)), pygame.SRCALPHA)
    for dx, dy, w, h in ((20, 40, 150, 50), (70, 14, 130, 62), (140, 36, 140, 52), (50, 52, 190, 44)):
        pygame.draw.ellipse(layer, (255, 255, 255, 190),
                            (int(dx * k), int(dy * k), int(w * k), int(h * k)))
    s.blit(layer, (x, y))


def _skyline(s, colors, win, hmin, hmax, seed, base_off=0):
    rnd = seed
    x = -20
    while x < W:
        rnd = (rnd * 1103515245 + 12345) & 0x7FFFFFFF
        bw = 70 + rnd % 70
        bh = hmin + (rnd >> 8) % (hmax - hmin)
        col = colors[(rnd >> 5) % len(colors)]
        top = H - bh + base_off
        pygame.draw.rect(s, col, (x, top, bw - 4, bh), border_top_left_radius=4, border_top_right_radius=4)
        for wy in range(top + 14, H - 14, 26):
            for wx in range(x + 10, x + bw - 18, 20):
                rnd = (rnd * 1103515245 + 12345) & 0x7FFFFFFF
                if rnd % 5 < 3:
                    pygame.draw.rect(s, win, (wx, wy, 8, 12), border_radius=2)
        x += bw


def _bg_title(s):
    """Menu ban ngày: bầu trời xanh, nắng, mây và đường chân trời thành phố."""
    _gradient(s, (96, 168, 236), (222, 238, 252), (0, 0, W, H - 120))
    _gradient(s, (222, 238, 252), (255, 238, 208), (0, H - 120, W, 120))
    _glow(s, 1090, 110, 280, (255, 244, 200), 110)
    pygame.draw.circle(s, (255, 248, 220), (1090, 110), 46)
    _cloud(s, 90, 90, 1.0)
    _cloud(s, 880, 250, 0.8)
    _cloud(s, 300, 360, 0.7)
    _skyline(s, ((170, 196, 232), (156, 184, 226), (182, 206, 238)), (228, 240, 252), 150, 300, 11, 0)
    _skyline(s, ((104, 132, 188), (92, 120, 178), (116, 142, 196)), (206, 226, 250), 90, 200, 29, 0)


def _bg_lobby(s):
    fy = 470
    _gradient(s, (178, 204, 230), (240, 228, 214), (0, 0, W, fy))
    _glow(s, 1000, 120, 360, (255, 236, 190), 80)
    # trần + đèn dải
    pygame.draw.rect(s, (214, 220, 232), (0, 0, W, 44))
    for i in range(5):
        pygame.draw.rect(s, (255, 252, 236), (120 + i * 250, 16, 160, 10), border_radius=5)
    _floor(s, fy, (112, 120, 142), (62, 66, 88))
    for i in range(4):  # cửa kính nhìn ra bầu trời
        x = 120 + i * 230
        _gradient(s, (120, 176, 232), (214, 234, 250), (x, 90, 190, 340))
        pygame.draw.rect(s, (246, 250, 255), (x, 90, 190, 340), 5, border_radius=6)
        pygame.draw.line(s, (246, 250, 255), (x + 95, 90), (x + 95, 430), 3)
    # quầy lễ tân
    pygame.draw.rect(s, (96, 70, 56), (860, 410, 330, 70), border_radius=8)
    pygame.draw.rect(s, (176, 134, 100), (850, 388, 350, 28), border_radius=8)
    pygame.draw.rect(s, (255, 214, 140), (880, 432, 290, 6), border_radius=3)
    # cây xanh trong chậu
    pygame.draw.rect(s, (214, 206, 196), (1210, 420, 56, 56), border_radius=10)
    for dx, dy, r in ((1238, 360, 38), (1216, 386, 28), (1262, 384, 28)):
        pygame.draw.circle(s, (62, 156, 104), (dx, dy), r)
    pygame.draw.circle(s, (92, 190, 128), (1238, 350), 26)


def _bg_office(s):
    fy = 470
    _gradient(s, (236, 234, 226), (212, 218, 226), (0, 0, W, fy))
    _floor(s, fy, (136, 140, 154), (84, 88, 108))
    # cửa sổ lớn có ánh nắng
    _gradient(s, (132, 186, 238), (224, 238, 250), (80, 70, 360, 230))
    pygame.draw.rect(s, (252, 252, 252), (80, 70, 360, 230), 6, border_radius=8)
    pygame.draw.line(s, (252, 252, 252), (260, 70), (260, 300), 4)
    _glow(s, 280, 330, 200, (255, 238, 190), 50)
    # bảng ghi chú trên tường
    pygame.draw.rect(s, (250, 250, 246), (940, 90, 240, 150), border_radius=6)
    pygame.draw.rect(s, (170, 150, 120), (940, 90, 240, 150), 5, border_radius=6)
    for i, c in enumerate(((255, 200, 120), (140, 210, 190), (240, 150, 150))):
        pygame.draw.rect(s, c, (962 + i * 70, 112, 56, 44), border_radius=4)
    for i in range(3):  # dãy bàn làm việc
        x = 500 + i * 250
        pygame.draw.rect(s, (92, 70, 58), (x + 12, 422, 186, 56), border_radius=4)
        pygame.draw.rect(s, (186, 146, 108), (x, 400, 210, 24), border_radius=6)
        pygame.draw.rect(s, (36, 40, 56), (x + 55, 320, 100, 70), border_radius=6)
        pygame.draw.rect(s, (112, 190, 240), (x + 62, 327, 86, 54), border_radius=3)
        pygame.draw.rect(s, (36, 40, 56), (x + 98, 388, 14, 14))


def _bg_pantry(s):
    fy = 470
    _gradient(s, (250, 238, 214), (238, 222, 196), (0, 0, W, fy))
    _glow(s, 300, 200, 300, (255, 230, 170), 60)
    _floor(s, fy, (206, 192, 170), (160, 146, 128))
    # kệ treo + cốc
    pygame.draw.rect(s, (176, 134, 100), (90, 150, 460, 14), border_radius=6)
    for i, c in enumerate(((240, 140, 120), (120, 190, 220), (250, 210, 110), (150, 210, 160))):
        pygame.draw.rect(s, c, (120 + i * 100, 112, 44, 40), border_radius=8)
    # quầy bếp + máy pha cà phê
    pygame.draw.rect(s, (122, 92, 70), (60, 410, 520, 70), border_radius=6)
    pygame.draw.rect(s, (190, 150, 112), (50, 384, 540, 28), border_radius=8)
    pygame.draw.rect(s, (54, 58, 72), (120, 290, 84, 96), border_radius=8)
    pygame.draw.rect(s, (255, 120, 100), (134, 304, 12, 12), border_radius=6)
    pygame.draw.rect(s, (240, 244, 250), (150, 350, 28, 30), border_radius=4)
    # tủ lạnh
    pygame.draw.rect(s, (226, 232, 240), (980, 120, 220, 350), border_radius=14)
    pygame.draw.line(s, (164, 172, 186), (980, 290), (1200, 290), 4)
    pygame.draw.rect(s, (150, 158, 172), (1170, 170, 8, 70), border_radius=4)
    pygame.draw.rect(s, (150, 158, 172), (1170, 320, 8, 90), border_radius=4)


def _bg_meeting(s):
    fy = 470
    _gradient(s, (216, 222, 236), (194, 202, 222), (0, 0, W, fy))
    _floor(s, fy, (92, 100, 122), (54, 58, 80))
    # màn hình trình chiếu
    pygame.draw.rect(s, (30, 34, 50), (380, 70, 520, 270), border_radius=10)
    _gradient(s, (80, 140, 220), (120, 180, 240), (400, 90, 480, 230))
    for i in range(4):  # biểu đồ cột
        pygame.draw.rect(s, (255, 196, 110), (440 + i * 100, 260 - i * 30, 60, 60 + i * 30), border_radius=4)
    _glow(s, 640, 200, 320, (150, 190, 255), 40)
    # bàn họp
    pygame.draw.ellipse(s, (92, 66, 52), (180, 420, 920, 140))
    pygame.draw.ellipse(s, (160, 120, 88), (180, 396, 920, 130))
    pygame.draw.ellipse(s, (190, 150, 112), (230, 408, 820, 96))


_BUILDERS = {"title": _bg_title, "lobby": _bg_lobby, "office": _bg_office,
             "pantry": _bg_pantry, "meeting": _bg_meeting}
_BG_CACHE = {}


def draw_background(surf, scene):
    """Mỗi nền chỉ vẽ một lần rồi giữ trong bộ nhớ, các khung sau chỉ blit."""
    key = scene if scene in _BUILDERS else "title"
    img = _BG_CACHE.get(key)
    if img is None:
        img = pygame.Surface((W, H))
        _BUILDERS[key](img)
        if key != "title":
            _vignette(img)
        _BG_CACHE[key] = img
    surf.blit(img, (0, 0))


# ----------------------------------------------------------------- nhân vật
POS_X = {"left": 300, "center": 640, "right": 980}
SKIN = (248, 218, 192)
HAIR = [(52, 40, 40), (92, 58, 40), (34, 36, 52), (128, 78, 50)]


def draw_character(surf, color, name_initial, pos, mood, active, t):
    from . import art
    art.draw_character(surf, color, name_initial, POS_X.get(pos, 640), mood, active, t)


# ---------------------------------------------------------------- thành phần
def draw_stat_bars(surf, fonts, stats, labels, disp=None, deltas=None):
    """Thẻ sáng góc trái trên: mỗi chỉ số một thanh màu, số chạy mượt (disp) và chip +/- (deltas)."""
    deltas = deltas or {}
    rh = 40
    light_card(surf, (16, 12, 300, 18 + rh * len(labels)), 20)
    y = 26
    for i, key in enumerate(labels):
        v = disp.get(key, stats[key]) if disp else stats[key]
        col = stat_color(key, i)
        pygame.draw.circle(surf, col, (34, y + 11), 6)
        draw_text(surf, fonts.small, labels[key], (48, y), DAY_INK)
        vimg = fonts.small.render(str(int(round(v))), True, DAY_MUTED)
        surf.blit(vimg, (300 - vimg.get_width(), y))
        d = deltas.get(key, 0)
        if d:
            txt = "%+d" % d
            cw = fonts.small.size(txt)[0] + 16
            chip(surf, fonts.small, txt, (300 - vimg.get_width() - 10 - cw, y - 1, cw, 24),
                 OK_FILL if d > 0 else BAD_FILL, OK_INK if d > 0 else BAD_INK)
        bar = (30, y + 28, 256, 10)
        pygame.draw.rect(surf, (219, 225, 242), bar, border_radius=5)
        if v > 0.5:
            pygame.draw.rect(surf, col, (bar[0], bar[1], max(10, int(bar[2] * v / 100)), bar[3]),
                             border_radius=5)
        y += rh


def draw_dialog(surf, fonts, speaker_name, speaker_color, text, shown, show_hint, t):
    light_card(surf, (40, DIALOG_Y, W - 80, 190), 26)
    if speaker_name:
        tag_w = fonts.name.size(speaker_name)[0] + 44
        chip(surf, fonts.name, speaker_name, (66, DIALOG_Y - 22, tag_w, 44), speaker_color, WHITE)
    draw_wrapped(surf, fonts.body, text[:int(shown)], (76, DIALOG_Y + 36, W - 152, 130), DAY_INK, 6)
    if show_hint and int(t * 2) % 2 == 0:
        r = draw_text(surf, fonts.small, "Nhấn Space / Click để tiếp tục", (W - 340, DIALOG_Y + 156), DAY_MUTED)
        tx, ty = r.right + 14, r.centery - 3
        pygame.draw.polygon(surf, DAY_ORANGE, [(tx - 7, ty - 5), (tx + 7, ty - 5), (tx, ty + 6)])


class Button:
    def __init__(self, rect, text, key_hint=""):
        self.rect = pygame.Rect(rect)
        self.text = text
        self.key_hint = key_hint

    def hit(self, pos):
        return self.rect.collidepoint(pos)

    def draw(self, surf, fonts, hover):
        r = self.rect
        soft_shadow(surf, tuple(r), 16, 8, 45, 4)
        rounded_panel(surf, tuple(r), (255, 244, 226) if hover else CARD, 255, 16,
                      border=DAY_ORANGE if hover else CARD_EDGE)
        if self.key_hint:
            pygame.draw.circle(surf, DAY_ORANGE if hover else DAY_TEAL, (r.x + 36, r.centery), 18)
            draw_text(surf, fonts.name, self.key_hint, (r.x + 36, r.centery), WHITE, center=True)
            tx, inner_w = r.x + 70, r.w - 90
        else:
            tx, inner_w = r.x + 20, r.w - 40
        lines = wrap_text(fonts.button, self.text, inner_w)
        lh = fonts.button.get_linesize() + 2
        y = r.y + (r.h - lh * len(lines)) // 2
        for ln in lines:
            if self.key_hint:
                draw_text(surf, fonts.button, ln, (tx, y), DAY_INK)
            else:
                draw_text(surf, fonts.button, ln, (r.centerx, y + lh // 2), DAY_INK, center=True)
            y += lh


def layout_choices(fonts, options, top=190):
    """Xếp các nút lựa chọn theo chiều dọc từ y = top, chiều cao tuỳ số dòng chữ."""
    w = 1000
    x = (W - w) // 2
    heights = []
    for o in options:
        n = len(wrap_text(fonts.button, o["text"], w - 90))
        heights.append(max(64, n * (fonts.button.get_linesize() + 2) + 28))
    gap = 14
    if top + sum(heights) + gap * (len(options) - 1) > H - 16:
        gap = 8
    y = top
    buttons = []
    for i, (o, h) in enumerate(zip(options, heights)):
        buttons.append(Button((x, y, w, h), o["text"], str(i + 1)))
        y += h + gap
    return buttons


def draw_delta_strip(surf, fonts, rect, labels, deltas):
    """Dải điểm thay đổi: luôn đủ mọi chỉ số, chia cột đều, cùng màu chấm với thanh HUD.
    Chỉ số không đổi hiện '0' mờ để các cột luôn thẳng hàng."""
    x, y, w, h = rect
    rounded_panel(surf, rect, TINT, 255, 16)
    n = len(labels)
    cw = w // n
    for i, k in enumerate(labels):
        cx = x + i * cw
        if i:
            pygame.draw.line(surf, CARD_EDGE, (cx, y + 12), (cx, y + h - 12), 2)
        d = deltas.get(k, 0)
        pygame.draw.circle(surf, stat_color(k, i), (cx + 24, y + h // 2), 6)
        draw_text(surf, fonts.small, labels[k], (cx + 40, y + (h - fonts.small.get_height()) // 2), DAY_INK)
        ink = OK_INK if d > 0 else BAD_INK if d < 0 else DAY_MUTED
        img = fonts.h3.render("%+d" % d if d else "0", True, ink)
        surf.blit(img, (cx + cw - 22 - img.get_width(), y + (h - img.get_height()) // 2))


def draw_progress(surf, rect, value, color, start=None):
    """Thanh tiến độ 0..100; vạch đứng đánh dấu điểm lúc bắt đầu để thấy tăng hay giảm."""
    x, y, w, h = rect
    pygame.draw.rect(surf, (219, 225, 242), rect, border_radius=h // 2)
    if value > 0:
        pygame.draw.rect(surf, color, (x, y, max(h, int(w * value / 100)), h), border_radius=h // 2)
    if start is not None:
        sx = x + int(w * start / 100)
        pygame.draw.line(surf, DAY_INK, (sx, y - 4), (sx, y + h + 3), 2)


# ------------------------------------------------------------------- radar
def draw_radar(surf, fonts, cx, cy, r, labels, stats, color=DAY_ORANGE):
    """Biểu đồ radar các chỉ số (0..100) ở tâm (cx, cy), bán kính r."""
    from . import radar
    keys = list(labels)
    n = len(keys)
    for frac in (0.25, 0.5, 0.75, 1.0):
        pts = radar.grid_polygon(n, cx, cy, r, frac)
        pygame.draw.polygon(surf, (176, 187, 220), pts, 1 if frac < 1 else 2)
    for i in range(n):
        pygame.draw.line(surf, (176, 187, 220), (cx, cy), radar.axis_point(i, n, cx, cy, r), 1)
    pts = radar.polygon([stats[k] for k in keys], cx, cy, r)
    shape = pygame.Surface((surf.get_width(), surf.get_height()), pygame.SRCALPHA)
    pygame.draw.polygon(shape, color + (90,), pts)
    surf.blit(shape, (0, 0))
    pygame.draw.polygon(surf, color, pts, 3)
    for p in pts:
        pygame.draw.circle(surf, color, (int(p[0]), int(p[1])), 5)
    for i, k in enumerate(keys):
        lx, ly = radar.label_point(i, n, cx, cy, r, pad=30)
        draw_text(surf, fonts.small, "%s %d" % (labels[k], stats[k]), (lx, ly), DAY_INK, center=True)


class Pager:
    """Danh sách có phân trang, dùng cho thư viện tình huống."""

    def __init__(self, per_page):
        self.per_page = per_page
        self.page = 0

    def pages(self, total):
        return max(1, (total + self.per_page - 1) // self.per_page)

    def slice(self, items):
        self.page = max(0, min(self.page, self.pages(len(items)) - 1))
        a = self.page * self.per_page
        return items[a:a + self.per_page]


# ------------------------------------------------------- nút menu dễ thương
PASTEL = {"new": (255, 176, 150), "continue": (150, 222, 192), "quit": (198, 186, 246),
          "account": (160, 210, 250), "board": (255, 218, 140)}


class MenuButton(Button):
    """Nút menu hình viên thuốc màu pastel, có biểu tượng tròn, nhấc lên khi rê chuột."""

    def __init__(self, rect, text, icon="new"):
        Button.__init__(self, rect, text)
        self.icon = icon
        left, sep, tail = text.rpartition("(")
        if sep and tail.endswith(")") and len(tail) <= 4:
            self.label, self.key_letter = left.strip(), tail[:-1]
        else:
            self.label, self.key_letter = text, ""

    def draw(self, surf, fonts, hover):
        base = PASTEL.get(self.icon, PASTEL["new"])
        col = tuple(min(255, c + 22) for c in base) if hover else base
        r = self.rect.move(0, -4 if hover else 0)
        rad = r.h // 2
        rounded_panel(surf, (r.x, r.y + 7, r.w, r.h), (30, 44, 100), 70, rad)       # bóng đổ
        rounded_panel(surf, tuple(r), col, 255, rad, border=WHITE)
        # biểu tượng trong vòng tròn trắng
        cx, cy = r.x + 40, r.centery
        pygame.draw.circle(surf, WHITE, (cx, cy), 21)
        deep = tuple(max(0, c - 90) for c in base)
        if self.icon == "new":
            pygame.draw.polygon(surf, deep, [(cx - 6, cy - 10), (cx - 6, cy + 10), (cx + 10, cy)])
        elif self.icon == "continue":
            for dx in (-9, 2):
                pygame.draw.polygon(surf, deep, [(cx + dx, cy - 8), (cx + dx, cy + 8), (cx + dx + 11, cy)])
        elif self.icon == "board":
            for dx, h in ((-9, 8), (-3, 18), (3, 12)):
                pygame.draw.rect(surf, deep, (cx + dx, cy + 9 - h, 6, h))
        elif self.icon == "account":
            pygame.draw.circle(surf, deep, (cx, cy - 5), 6)
            pygame.draw.ellipse(surf, deep, (cx - 10, cy + 2, 20, 12))
        else:
            pygame.draw.line(surf, deep, (cx - 8, cy - 8), (cx + 8, cy + 8), 4)
            pygame.draw.line(surf, deep, (cx - 8, cy + 8), (cx + 8, cy - 8), 4)
        # chữ
        img = fonts.name.render(self.label, True, DAY_INK)
        surf.blit(img, (r.x + 76, cy - img.get_height() // 2))
        if self.key_letter:
            chip = pygame.Rect(0, 0, 34, 30)
            chip.center = (r.right - 40, cy)
            rounded_panel(surf, tuple(chip), WHITE, 235, 10)
            draw_text(surf, fonts.small, self.key_letter, chip.center, DAY_INK, center=True)


def draw_key_hints(surf, fonts, items, cy):
    """Hàng phím tắt: mỗi phím là một ô nhỏ, nằm trong thanh trắng mờ bo tròn."""
    widths = [(fonts.small.size(k)[0] + 20, fonts.small.size(t)[0]) for k, t in items]
    total = sum(kw + 8 + lw for kw, lw in widths) + 26 * (len(items) - 1) + 52
    x0 = (W - total) // 2
    rounded_panel(surf, (x0, cy - 24, total, 48), WHITE, 185, 24)
    x = x0 + 26
    for (k, t), (kw, lw) in zip(items, widths):
        rounded_panel(surf, (x, cy - 14, kw, 28), DAY_INK, 255, 8)
        draw_text(surf, fonts.small, k, (x + kw // 2, cy), WHITE, center=True)
        draw_text(surf, fonts.small, t, (x + kw + 8, cy - fonts.small.get_height() // 2), DAY_INK)
        x += kw + 8 + lw + 26


# ------------------------------------------------------- thẻ thư viện tình huống (kiểu dễ thương)
LIB_PASTELS = [(255, 176, 150), (150, 222, 192), (198, 186, 246), (255, 218, 140)]   # đào, bạc hà, tím nhạt, bơ


def draw_star(surf, cx, cy, r, color):
    """Ngôi sao 5 cánh nhỏ để trang trí."""
    pts = []
    for i in range(10):
        ang = -math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.45
        pts.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
    pygame.draw.polygon(surf, color, pts)


def draw_library_card(surf, fonts, rect, idx, title, summary, tag, hover):
    """Thẻ pastel bo tròn như nút menu: huy hiệu số trắng, chữ xanh đậm, nút mũi tên tròn."""
    base = LIB_PASTELS[idx % len(LIB_PASTELS)]
    deep = tuple(max(0, c - 100) for c in base)
    col = tuple(min(255, c + 20) for c in base) if hover else base
    r = pygame.Rect(rect).move(0, -5 if hover else 0)
    rounded_panel(surf, (r.x, r.y + 7, r.w, r.h), (30, 44, 100), 70, 34)          # bóng đổ
    rounded_panel(surf, tuple(r), col, 255, 34, border=WHITE)
    # huy hiệu số
    cx, cy = r.x + 56, r.centery
    pygame.draw.circle(surf, WHITE, (cx, cy), 30)
    draw_text(surf, fonts.h3, str(idx + 1), (cx, cy), deep, center=True)
    # chữ
    tx = r.x + 108
    tr = draw_text(surf, fonts.name, title, (tx, r.y + 14), DAY_INK)
    if tag:
        tw = fonts.small.size(tag)[0] + 24
        chip = (tr.right + 14, r.y + 16, tw, 26)
        rounded_panel(surf, chip, WHITE, 240, 13)
        draw_text(surf, fonts.small, tag, (chip[0] + tw // 2, chip[1] + 13), deep, center=True)
    draw_wrapped(surf, fonts.small, summary, (tx, r.y + 48, r.w - 108 - 90, 50), (52, 62, 104), 3, max_lines=2)
    # nút mũi tên tròn bên phải
    ax, ay = r.right - 52, r.centery
    pygame.draw.circle(surf, WHITE, (ax, ay), 22)
    pygame.draw.polygon(surf, deep, [(ax - 5, ay - 9), (ax - 5, ay + 9), (ax + 8, ay)])
    # tia sáng nhỏ trang trí
    draw_star(surf, r.right - 100, r.y + 20, 7, WHITE)
    draw_star(surf, r.right - 118, r.y + 34, 4, WHITE)


# nền cảnh mới (art.py) ghi đè các nền cũ
from . import art as _art  # noqa: E402
_BUILDERS.update(_art.BUILDERS)
