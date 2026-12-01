# -*- coding: utf-8 -*-
"""Vẽ giao diện bằng pygame: nền, nhân vật, hộp thoại, nút, thanh chỉ số.
Không dùng file ảnh: mọi thứ vẽ bằng hình học để game nhẹ và chạy được trên web."""
import math
import os

import pygame

W, H = 1280, 720
DIALOG_Y = 500
FONT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "assets", "fonts")

WHITE = (255, 255, 255)
INK = (34, 38, 52)
PANEL = (24, 28, 44)
ACCENT = (255, 196, 84)
MUTED = (170, 176, 196)
GOOD = (110, 214, 140)
BAD = (240, 108, 108)


class Fonts:
    def __init__(self):
        reg = os.path.join(FONT_DIR, "DejaVuSans.ttf")
        bold = os.path.join(FONT_DIR, "DejaVuSans-Bold.ttf")

        def mk(path, size):
            try:
                return pygame.font.Font(path, size)
            except Exception:
                return pygame.font.SysFont("arial,dejavusans", size)

        self.small = mk(reg, 17)
        self.body = mk(reg, 23)
        self.name = mk(bold, 24)
        self.button = mk(reg, 22)
        self.title = mk(bold, 54)
        self.h2 = mk(bold, 32)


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
    pygame.draw.rect(panel, color + (alpha,), (0, 0, rect[2], rect[3]), border_radius=radius)
    if border:
        pygame.draw.rect(panel, border, (0, 0, rect[2], rect[3]), 2, border_radius=radius)
    surf.blit(panel, (rect[0], rect[1]))


# ---------------------------------------------------------------- nền cảnh
def _gradient(surf, top, bottom, rect):
    x, y, w, h = rect
    for i in range(h):
        t = i / max(1, h - 1)
        c = tuple(int(top[k] + (bottom[k] - top[k]) * t) for k in range(3))
        pygame.draw.line(surf, c, (x, y + i), (x + w, y + i))


def draw_background(surf, scene):
    floor_y = 470
    if scene == "lobby":
        _gradient(surf, (196, 214, 230), (226, 232, 238), (0, 0, W, floor_y))
        pygame.draw.rect(surf, (96, 104, 120), (0, floor_y, W, H - floor_y))
        for i in range(4):  # cửa kính
            x = 120 + i * 230
            pygame.draw.rect(surf, (150, 190, 224), (x, 90, 190, 340), border_radius=6)
            pygame.draw.rect(surf, (230, 240, 250), (x, 90, 190, 340), 4, border_radius=6)
        pygame.draw.rect(surf, (150, 112, 82), (860, 390, 330, 90), border_radius=8)  # quầy
        pygame.draw.rect(surf, (60, 140, 90), (1200, 360, 40, 110))                   # cây
        pygame.draw.circle(surf, (70, 170, 105), (1220, 350), 46)
    elif scene == "office":
        _gradient(surf, (232, 232, 224), (214, 218, 222), (0, 0, W, floor_y))
        pygame.draw.rect(surf, (120, 124, 134), (0, floor_y, W, H - floor_y))
        pygame.draw.rect(surf, (170, 206, 236), (80, 70, 360, 230), border_radius=8)    # cửa sổ
        pygame.draw.rect(surf, (250, 250, 250), (80, 70, 360, 230), 5, border_radius=8)
        pygame.draw.line(surf, (250, 250, 250), (260, 70), (260, 300), 4)
        for i in range(3):  # dãy bàn
            x = 500 + i * 250
            pygame.draw.rect(surf, (180, 140, 100), (x, 400, 210, 22))
            pygame.draw.rect(surf, (40, 44, 58), (x + 55, 320, 100, 70), border_radius=4)
            pygame.draw.rect(surf, (120, 190, 240), (x + 62, 327, 86, 54))
    elif scene == "pantry":
        _gradient(surf, (246, 236, 214), (232, 220, 196), (0, 0, W, floor_y))
        pygame.draw.rect(surf, (200, 190, 170), (0, floor_y, W, H - floor_y))
        pygame.draw.rect(surf, (170, 130, 96), (60, 380, 520, 100))                       # quầy
        pygame.draw.rect(surf, (60, 64, 76), (120, 290, 80, 90), border_radius=6)         # máy cà phê
        pygame.draw.rect(surf, (222, 226, 232), (980, 120, 220, 350), border_radius=10)   # tủ lạnh
        pygame.draw.line(surf, (160, 166, 176), (980, 290), (1200, 290), 4)
    elif scene == "meeting":
        _gradient(surf, (214, 220, 232), (196, 204, 220), (0, 0, W, floor_y))
        pygame.draw.rect(surf, (88, 96, 112), (0, floor_y, W, H - floor_y))
        pygame.draw.rect(surf, (30, 34, 48), (380, 70, 520, 270), border_radius=8)         # màn hình
        pygame.draw.rect(surf, (96, 160, 226), (400, 90, 480, 230))
        for i in range(4):
            pygame.draw.rect(surf, (226, 168, 84), (440 + i * 100, 260 - i * 30, 60, 60 + i * 30))
        pygame.draw.ellipse(surf, (126, 92, 64), (180, 400, 920, 130))                     # bàn
    else:
        _gradient(surf, (44, 52, 90), (110, 90, 140), (0, 0, W, H))


# ----------------------------------------------------------------- nhân vật
POS_X = {"left": 300, "center": 640, "right": 980}
SKIN = (246, 214, 186)


def draw_character(surf, color, name_initial, pos, mood, active, t):
    cx = POS_X.get(pos, 640)
    bob = int(math.sin(t * 5) * 4) if active else 0
    top = 150 + bob
    # thân
    pygame.draw.rect(surf, color, (cx - 90, top + 190, 180, 260), border_radius=60)
    pygame.draw.rect(surf, (255, 255, 255), (cx - 22, top + 190, 44, 70), border_radius=10)
    # đầu
    pygame.draw.circle(surf, SKIN, (cx, top + 120), 78)
    pygame.draw.circle(surf, (58, 44, 40), (cx, top + 78), 80, draw_top_right=True, draw_top_left=True)
    # mắt
    eye_y = top + 118
    for dx in (-28, 28):
        if mood == "angry":
            pygame.draw.circle(surf, INK, (cx + dx, eye_y), 8)
            pygame.draw.line(surf, INK, (cx + dx - 14, eye_y - 18 + (6 if dx < 0 else 0)),
                             (cx + dx + 14, eye_y - 18 + (0 if dx < 0 else 6)), 5)
        elif mood == "worried":
            pygame.draw.circle(surf, INK, (cx + dx, eye_y), 8)
            pygame.draw.line(surf, INK, (cx + dx - 14, eye_y - 18 + (0 if dx < 0 else 6)),
                             (cx + dx + 14, eye_y - 18 + (6 if dx < 0 else 0)), 4)
        else:
            pygame.draw.circle(surf, INK, (cx + dx, eye_y), 8)
    # miệng
    my = top + 158
    if mood == "smile":
        pygame.draw.arc(surf, INK, (cx - 28, my - 24, 56, 40), math.pi, 2 * math.pi, 5)
    elif mood in ("angry", "worried"):
        pygame.draw.arc(surf, INK, (cx - 24, my, 48, 30), 0, math.pi, 5)
    else:
        pygame.draw.line(surf, INK, (cx - 18, my + 4), (cx + 18, my + 4), 5)
    if not active:  # làm mờ nhân vật không nói
        shade = pygame.Surface((220, 460), pygame.SRCALPHA)
        shade.fill((20, 24, 40, 70))
        surf.blit(shade, (cx - 110, top - 10))


# ---------------------------------------------------------------- thành phần
def draw_stat_bars(surf, fonts, stats, labels, deltas=None):
    from .story import STATS  # tránh vòng import khi test
    y = 16
    rounded_panel(surf, (16, 12, 300, 108), PANEL, 190, 12)
    for key in STATS:
        v = stats[key]
        draw_text(surf, fonts.small, labels[key], (28, y + 4), WHITE)
        bar = (28, y + 26, 220, 10)
        pygame.draw.rect(surf, (70, 76, 100), bar, border_radius=5)
        col = GOOD if v >= 60 else ACCENT if v >= 35 else BAD
        pygame.draw.rect(surf, col, (bar[0], bar[1], int(bar[2] * v / 100), bar[3]), border_radius=5)
        draw_text(surf, fonts.small, str(v), (258, y + 18), WHITE)
        y += 33


def draw_dialog(surf, fonts, speaker_name, speaker_color, text, shown, show_hint, t):
    rounded_panel(surf, (40, DIALOG_Y, W - 80, 190), PANEL, 232, 18, border=(80, 90, 130))
    if speaker_name:
        tag_w = fonts.name.size(speaker_name)[0] + 40
        rounded_panel(surf, (70, DIALOG_Y - 22, tag_w, 42), speaker_color, 255, 12)
        draw_text(surf, fonts.name, speaker_name, (90, DIALOG_Y - 17), WHITE)
    draw_wrapped(surf, fonts.body, text[:int(shown)], (74, DIALOG_Y + 34, W - 150, 130), WHITE, 6)
    if show_hint and int(t * 2) % 2 == 0:
        draw_text(surf, fonts.small, "Nhấn Space / Click để tiếp tục  ▼", (W - 330, DIALOG_Y + 160), MUTED)


class Button:
    def __init__(self, rect, text, key_hint=""):
        self.rect = pygame.Rect(rect)
        self.text = text
        self.key_hint = key_hint

    def hit(self, pos):
        return self.rect.collidepoint(pos)

    def draw(self, surf, fonts, hover):
        col = (66, 78, 128) if hover else (40, 46, 78)
        rounded_panel(surf, tuple(self.rect), col, 240, 14,
                      border=ACCENT if hover else (96, 108, 160))
        inner_w = self.rect.w - 90
        lines = wrap_text(fonts.button, self.text, inner_w)
        lh = fonts.button.get_linesize() + 2
        y = self.rect.y + (self.rect.h - lh * len(lines)) // 2
        if self.key_hint:
            draw_text(surf, fonts.name, self.key_hint, (self.rect.x + 22, self.rect.centery - 14), ACCENT)
        for ln in lines:
            draw_text(surf, fonts.button, ln, (self.rect.x + 64, y), WHITE)
            y += lh


def layout_choices(fonts, options):
    """Xếp các nút lựa chọn theo chiều dọc, chiều cao tuỳ số dòng chữ."""
    w = 1000
    x = (W - w) // 2
    heights = []
    for o in options:
        n = len(wrap_text(fonts.button, o["text"], w - 90))
        heights.append(max(64, n * (fonts.button.get_linesize() + 2) + 28))
    total = sum(heights) + 16 * (len(options) - 1)
    y = max(150, (DIALOG_Y + 20 - total) // 2 + 40)
    buttons = []
    for i, (o, h) in enumerate(zip(options, heights)):
        buttons.append(Button((x, y, w, h), o["text"], str(i + 1)))
        y += h + 16
    return buttons
