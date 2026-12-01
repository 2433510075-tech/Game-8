# -*- coding: utf-8 -*-
"""Vòng lặp game: menu -> chơi -> phản hồi lựa chọn -> kết thúc. Tương thích pygbag (async)."""
import asyncio
import sys

import pygame

from . import story, ui
from .engine import StoryEngine
from .save_api import SaveAPI
from .ui import W, H, WHITE, ACCENT, MUTED, GOOD, BAD, PANEL

AUTO = "auto"
SLOT1 = "slot1"
GRADE_COLOR = {"A": (110, 214, 140), "B": (130, 190, 255), "C": (255, 196, 84), "D": (240, 108, 108)}
STAT_SHORT = {"trust": "Tin tưởng", "team": "Đồng nghiệp", "pro": "Chuyên nghiệp"}


class Game:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Sao Mai Tech - Ngày đầu đi làm (Nhóm 10 - Game 8)")
        self.screen = pygame.display.set_mode((W, H))
        self.clock = pygame.time.Clock()
        self.fonts = ui.Fonts()
        self.engine = StoryEngine()
        self.api = SaveAPI()
        self.state = "menu"
        self.t = 0.0
        self.shown = 0.0
        self.cur_id = None
        self.choice_buttons = []
        self.feedback = None
        self.toast = ""
        self.toast_t = 0.0
        self.running = True
        self.menu_buttons = []
        self._build_menu()

    # ------------------------------------------------------------------ menu
    def _build_menu(self):
        has_save = self.api.exists(AUTO)
        items = [("new", "Bắt đầu mới  (N)")]
        if has_save:
            items.append(("continue", "Tiếp tục  (C)"))
        if sys.platform != "emscripten":
            items.append(("quit", "Thoát"))
        self.menu_buttons = []
        y = 360
        for key, text in items:
            b = ui.Button((W // 2 - 220, y, 440, 64), text)
            b.key = key
            self.menu_buttons.append(b)
            y += 84

    def _menu_action(self, key):
        if key == "new":
            self.start_new()
        elif key == "continue":
            self.load(AUTO)
        elif key == "quit":
            self.running = False

    # ------------------------------------------------------------- điều khiển
    def start_new(self):
        self.engine.new_game()
        self.api.delete(AUTO)
        self._after_move()
        self.state = "play"

    def load(self, slot):
        data = self.api.load(slot)
        if not data:
            self._toast("Chưa có dữ liệu lưu")
            return
        try:
            self.engine.restore(data)
        except (ValueError, KeyError, AssertionError):
            self._toast("Dữ liệu lưu bị lỗi")
            return
        self.cur_id = None
        self.state = "end" if self.engine.is_end else "play"
        self._toast("Đã tải tiến độ")

    def _toast(self, msg):
        self.toast, self.toast_t = msg, 2.2

    def _autosave(self):
        if self.engine.is_end:
            self.api.delete(AUTO)
        else:
            self.api.save(AUTO, self.engine.snapshot())

    def _after_move(self):
        self._autosave()
        self.shown = 0.0
        self.choice_buttons = []
        if self.engine.is_end:
            self.state = "end"

    def _click_or_key_advance(self):
        n = self.engine.node
        if n["type"] != "line":
            return
        text = n["text"]
        if self.shown < len(text):
            self.shown = float(len(text))
            return
        self.engine.advance()
        self._after_move()

    def _pick(self, idx):
        res = self.engine.choose(idx)
        self.feedback = res
        self._after_move()
        self.state = "feedback" if not self.engine.is_end else "end"

    # ----------------------------------------------------------------- sự kiện
    def handle(self, ev):
        if ev.type == pygame.QUIT:
            self.running = False
            return
        if ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_F5 and self.state in ("play", "feedback"):
                self.api.save(SLOT1, self.engine.snapshot())
                self._toast("Đã lưu vào ô 1 (F5)")
                return
            if ev.key == pygame.K_F9:
                self.load(SLOT1)
                return
        if self.state == "menu":
            self._handle_menu(ev)
        elif self.state == "play":
            self._handle_play(ev)
        elif self.state == "feedback":
            if (ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1) or \
               (ev.type == pygame.KEYDOWN and ev.key in (pygame.K_SPACE, pygame.K_RETURN)):
                self.state = "play"
        elif self.state == "end":
            self._handle_end(ev)

    def _handle_menu(self, ev):
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            for b in self.menu_buttons:
                if b.hit(ev.pos):
                    self._menu_action(b.key)
                    return
        if ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_n:
                self._menu_action("new")
            elif ev.key == pygame.K_c and any(b.key == "continue" for b in self.menu_buttons):
                self._menu_action("continue")

    def _handle_play(self, ev):
        n = self.engine.node
        if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
            self._autosave()
            self._build_menu()
            self.state = "menu"
            return
        if n["type"] == "line":
            if (ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1) or \
               (ev.type == pygame.KEYDOWN and ev.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_RIGHT)):
                self._click_or_key_advance()
        elif n["type"] == "choice":
            if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                for i, b in enumerate(self.choice_buttons):
                    if b.hit(ev.pos):
                        self._pick(i)
                        return
            if ev.type == pygame.KEYDOWN:
                k = ev.key - pygame.K_1
                if 0 <= k < len(n["options"]):
                    self._pick(k)

    def _handle_end(self, ev):
        if ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_r:
                self.start_new()
                self.state = "play"
            elif ev.key == pygame.K_ESCAPE:
                self._build_menu()
                self.state = "menu"
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            if self._end_replay.hit(ev.pos):
                self.start_new()
                self.state = "play"
            elif self._end_menu.hit(ev.pos):
                self._build_menu()
                self.state = "menu"

    # ------------------------------------------------------------------ vẽ
    def _speaker(self, n):
        sp = n.get("speaker")
        if sp is None:
            return None, (80, 90, 130)
        if sp == "minh":
            return story.PLAYER_NAME, (96, 112, 176)
        c = story.CHARACTERS[sp]
        return c["name"], c["color"]

    def _draw_scene(self, n):
        ui.draw_background(self.screen, n["scene"])
        speaker = n.get("speaker")
        for cid, pos in n["chars"].items():
            c = story.CHARACTERS[cid]
            active = (cid == speaker)
            mood = n.get("mood", "neutral") if active else "neutral"
            ui.draw_character(self.screen, c["color"], c["name"][0], pos, mood, active, self.t)

    def _draw_hud(self, n):
        ui.draw_stat_bars(self.screen, self.fonts, self.engine.stats, story.STATS)
        ui.rounded_panel(self.screen, (W - 150, 12, 134, 44), PANEL, 190, 12)
        ui.draw_text(self.screen, self.fonts.name, n["time"], (W - 83, 34), WHITE, center=True)

    def draw_menu(self):
        ui.draw_background(self.screen, "title")
        ui.draw_text(self.screen, self.fonts.title, "Ngày đầu đi làm", (W // 2, 150), WHITE, True)
        ui.draw_text(self.screen, self.fonts.h2, "Sao Mai Tech  -  Chương 1", (W // 2, 215), ACCENT, True)
        ui.draw_text(self.screen, self.fonts.small,
                     "Visual novel rèn kỹ năng giao tiếp công sở  |  Nhóm 10 - Game 8",
                     (W // 2, 262), MUTED, True)
        mp = pygame.mouse.get_pos()
        for b in self.menu_buttons:
            b.draw(self.screen, self.fonts, b.hit(mp))
        ui.draw_text(self.screen, self.fonts.small,
                     "Click / Space: tiếp tục lời thoại   1-3: chọn   F5: lưu   F9: tải   Esc: menu",
                     (W // 2, H - 40), MUTED, True)

    def draw_play(self, dt):
        n = self.engine.node
        if n["id"] != self.cur_id:
            self.cur_id = n["id"]
            self.shown = 0.0
            self.choice_buttons = []
        self._draw_scene(n)
        self._draw_hud(n)
        if n["type"] == "line":
            self.shown = min(len(n["text"]), self.shown + dt * 55)
            name, color = self._speaker(n)
            ui.draw_dialog(self.screen, self.fonts, name, color, n["text"], self.shown,
                           self.shown >= len(n["text"]), self.t)
        elif n["type"] == "choice":
            if not self.choice_buttons:
                self.choice_buttons = ui.layout_choices(self.fonts, n["options"])
            shade = pygame.Surface((W, H), pygame.SRCALPHA)
            shade.fill((10, 12, 24, 150))
            self.screen.blit(shade, (0, 0))
            ui.draw_text(self.screen, self.fonts.h2, n["prompt"], (W // 2, 110), ACCENT, True)
            mp = pygame.mouse.get_pos()
            for b in self.choice_buttons:
                b.draw(self.screen, self.fonts, b.hit(mp))

    def draw_feedback(self):
        n = self.engine.node
        self._draw_scene(n)
        shade = pygame.Surface((W, H), pygame.SRCALPHA)
        shade.fill((10, 12, 24, 190))
        self.screen.blit(shade, (0, 0))
        ui.rounded_panel(self.screen, (190, 150, 900, 380), PANEL, 245, 20, border=ACCENT)
        ui.draw_text(self.screen, self.fonts.h2, "Phản hồi từ lựa chọn", (W // 2, 190), ACCENT, True)
        y = ui.draw_wrapped(self.screen, self.fonts.body, self.feedback["feedback"],
                            (230, 235, 820, 160), WHITE, 6)
        x = 230
        y = max(y + 14, 420)
        for key, d in self.feedback["deltas"].items():
            if d == 0:
                continue
            col = GOOD if d > 0 else BAD
            label = "%s %+d" % (STAT_SHORT[key], d)
            r = ui.draw_text(self.screen, self.fonts.name, label, (x, y), col)
            x = r.right + 36
        if int(self.t * 2) % 2 == 0:
            ui.draw_text(self.screen, self.fonts.small, "Nhấn Space / Click để tiếp tục",
                         (W // 2, 500), MUTED, True)

    def draw_end(self):
        n = self.engine.node
        ui.draw_background(self.screen, n["scene"])
        shade = pygame.Surface((W, H), pygame.SRCALPHA)
        shade.fill((10, 12, 24, 190))
        self.screen.blit(shade, (0, 0))
        ui.rounded_panel(self.screen, (110, 30, 1060, 660), PANEL, 248, 20, border=ACCENT)
        ui.draw_text(self.screen, self.fonts.h2, n["title"], (150, 52), WHITE)
        g = n["grade"]
        pygame.draw.circle(self.screen, GRADE_COLOR[g], (1090, 84), 38)
        ui.draw_text(self.screen, self.fonts.title, g, (1090, 84), PANEL, True)
        y = ui.draw_wrapped(self.screen, self.fonts.body, n["summary"], (150, 108, 880, 120), MUTED, 5)
        # chỉ số cuối
        x = 150
        y = max(y + 8, 200)
        for key in story.STATS:
            v = self.engine.stats[key]
            col = GOOD if v >= 60 else ACCENT if v >= 35 else BAD
            r = ui.draw_text(self.screen, self.fonts.name, "%s: %d" % (STAT_SHORT[key], v), (x, y), col)
            x = r.right + 40
        ui.draw_text(self.screen, self.fonts.name, "Bài học từ các lựa chọn của bạn", (150, y + 44), ACCENT)
        yy = y + 84
        for i, h in enumerate(self.engine.history, 1):
            yy = ui.draw_wrapped(self.screen, self.fonts.small, "%d. %s" % (i, h["feedback"]),
                                 (150, yy, 960, 60), WHITE, 3, max_lines=2) + 6
        self._end_replay = ui.Button((150, 620, 300, 52), "Chơi lại  (R)")
        self._end_menu = ui.Button((480, 620, 300, 52), "Về menu  (Esc)")
        mp = pygame.mouse.get_pos()
        self._end_replay.draw(self.screen, self.fonts, self._end_replay.hit(mp))
        self._end_menu.draw(self.screen, self.fonts, self._end_menu.hit(mp))

    # --------------------------------------------------------------- vòng lặp
    async def run(self):
        while self.running:
            dt = self.clock.tick(60) / 1000.0
            self.t += dt
            for ev in pygame.event.get():
                self.handle(ev)
            if self.state == "menu":
                self.draw_menu()
            elif self.state == "play":
                self.draw_play(dt)
            elif self.state == "feedback":
                self.draw_feedback()
            elif self.state == "end":
                self.draw_end()
            if self.toast_t > 0:
                self.toast_t -= dt
                ui.rounded_panel(self.screen, (W // 2 - 170, H - 70, 340, 44), PANEL, 235, 12, border=ACCENT)
                ui.draw_text(self.screen, self.fonts.small, self.toast, (W // 2, H - 48), WHITE, True)
            pygame.display.flip()
            await asyncio.sleep(0)   # bắt buộc để pygbag không treo trình duyệt
        pygame.quit()
