# -*- coding: utf-8 -*-
"""Vòng lặp game: menu -> thư viện -> chơi -> phản hồi -> tổng kết. Tương thích pygbag (async)."""
import asyncio
import sys

import pygame

from . import analysis, ui
from .engine import StoryEngine, DeadNodeError
from .library import Library
from .save_api import SaveAPI
from .ui import W, H, WHITE

AUTO = "auto"
SLOT1 = "slot1"
GRADE_COLOR = {"A": (110, 214, 140), "B": (130, 190, 255), "C": (255, 196, 84), "D": (240, 108, 108)}


class Game:
    def __init__(self, library=None, api=None):
        pygame.init()
        pygame.display.set_caption("Game Visual Novel Rèn Giao Tiếp Công Sở Với Nhánh Hậu Quả")
        self.screen = pygame.display.set_mode((W, H))
        self.clock = pygame.time.Clock()
        self.fonts = ui.Fonts()
        self.library = library or Library()
        self.api = api or SaveAPI()
        self.scn = None
        self.engine = None
        self.state = "menu"
        self.t = 0.0
        self.shown = 0.0
        self.cur_id = None
        self.choice_buttons = []
        self.feedback = None
        self.analysis = None
        self.toast = ""
        self.toast_t = 0.0
        self.disp = {}          # điểm đang hiển thị (chạy mượt về điểm thật)
        self.hud_d = {}         # {chỉ số: [chênh lệch, thời gian còn lại]} cho chip +/-
        self._hud_engine = None
        self._hud_last = {}
        self.running = True
        self.menu_buttons = []
        self.lib_items = []
        self.lib_buttons = []
        self.pager = ui.Pager(4)
        self._end_replay = ui.Button((150, 628, 300, 52), "Chơi lại  (R)")
        self._end_menu = ui.Button((480, 628, 300, 52), "Về menu  (Esc)")
        self._build_menu()

    # ------------------------------------------------------------------ menu
    def _build_menu(self):
        items = [("new", "Chọn tình huống  (N)")]
        if self.api.exists(AUTO):
            items.append(("continue", "Tiếp tục  (C)"))
        if sys.platform != "emscripten":
            items.append(("quit", "Thoát"))
        self.menu_buttons = []
        y = 340
        for key, text in items:
            b = ui.MenuButton((W // 2 - 220, y, 440, 64), text, key)
            b.key = key
            self.menu_buttons.append(b)
            y += 84

    def _menu_action(self, key):
        if key == "new":
            self.open_library()
        elif key == "continue":
            self.load(AUTO)
        elif key == "quit":
            self.running = False

    # ------------------------------------------------------------- thư viện
    def open_library(self):
        self.lib_items = self.library.refresh()
        self.pager.page = 0
        self._build_library()
        self.state = "library"

    def _build_library(self):
        self.lib_buttons = []
        y = 150
        for it in self.pager.slice(self.lib_items):
            b = ui.Button((140, y, 1000, 104), it["title"], str(len(self.lib_buttons) + 1))
            b.item = it
            self.lib_buttons.append(b)
            y += 122

    def _lib_page(self, d):
        self.pager.page += d
        self._build_library()

    # ------------------------------------------------------------- điều khiển
    def start_scenario(self, sid):
        scn = self.library.get(sid)
        if not scn:
            self._toast("Không tìm thấy tình huống")
            return
        self.scn = scn
        self.engine = StoryEngine(scn)
        self.api.delete(AUTO)
        self.cur_id = None
        self._after_move()
        if not self.engine.is_end:
            self.state = "play"

    def load(self, slot):
        data = self.api.load(slot)
        if not data:
            self._toast("Chưa có dữ liệu lưu")
            return
        scn = self.library.get(data.get("scenario_id", "")) if isinstance(data, dict) else None
        if not scn:
            self._toast("Tình huống của bản lưu không còn trong thư viện")
            return
        try:
            eng = StoryEngine(scn)
            eng.restore(data)
        except (ValueError, KeyError, TypeError, DeadNodeError):
            self._toast("Dữ liệu lưu bị lỗi")
            return
        self.scn, self.engine = scn, eng
        self.cur_id = None
        self._after_move(save=False)
        self.state = "end" if eng.is_end else "play"
        self._toast("Đã tải tiến độ")

    def _toast(self, msg):
        self.toast, self.toast_t = msg, 2.2

    def _autosave(self):
        if self.engine is None:
            return
        if self.engine.is_end:
            self.api.delete(AUTO)
        else:
            self.api.save(AUTO, self.engine.snapshot())

    def _after_move(self, save=True):
        if save:
            self._autosave()
        self.shown = 0.0
        self.choice_buttons = []
        if self.engine.is_end:
            self.state = "end"
            self.analysis = analysis.analyze(self.engine.stats, self.scn["stats"], self.engine.history,
                                             (self.scn.get("analysis") or {}).get("comments"))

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
            if ev.key == pygame.K_F9 and self.state in ("menu", "library", "play", "feedback"):
                self.load(SLOT1)
                return
        if self.state == "menu":
            self._handle_menu(ev)
        elif self.state == "library":
            self._handle_library(ev)
        elif self.state == "play":
            self._handle_play(ev)
        elif self.state == "feedback":
            if (ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1) or \
               (ev.type == pygame.KEYDOWN and ev.key in (pygame.K_SPACE, pygame.K_RETURN)):
                self.state = "play"
        elif self.state == "end":
            self._handle_end(ev)

    def _to_menu(self):
        self._build_menu()
        self.state = "menu"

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

    def _handle_library(self, ev):
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            for b in self.lib_buttons:
                if b.hit(ev.pos):
                    self.start_scenario(b.item["id"])
                    return
        if ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_ESCAPE:
                self._to_menu()
            elif ev.key == pygame.K_RIGHT:
                self._lib_page(1)
            elif ev.key == pygame.K_LEFT:
                self._lib_page(-1)
            else:
                k = ev.key - pygame.K_1
                if 0 <= k < len(self.lib_buttons):
                    self.start_scenario(self.lib_buttons[k].item["id"])

    def _handle_play(self, ev):
        n = self.engine.node
        if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
            self._autosave()
            self._to_menu()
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
                self.start_scenario(self.scn["id"])
            elif ev.key == pygame.K_ESCAPE:
                self._to_menu()
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            if self._end_replay.hit(ev.pos):
                self.start_scenario(self.scn["id"])
            elif self._end_menu.hit(ev.pos):
                self._to_menu()

    # ------------------------------------------------------------------ vẽ
    def _speaker(self, n):
        sp = n.get("speaker")
        if sp is None:
            return None, (80, 90, 130)
        if sp == "minh":
            return self.scn["player"], (96, 112, 176)
        c = self.scn["characters"][sp]
        return c["name"], c["color"]

    def _draw_scene(self, n):
        ui.draw_background(self.screen, n["scene"])
        speaker = n.get("speaker")
        for cid, pos in n["chars"].items():
            c = self.scn["characters"][cid]
            active = (cid == speaker)
            mood = n.get("mood", "neutral") if active else "neutral"
            ui.draw_character(self.screen, c["color"], c["name"].split()[-1][0],
                              pos, mood, active, self.t)

    def _update_hud(self, dt):
        """Cho số điểm trên HUD chạy mượt và hiện chip +/- sau mỗi lựa chọn."""
        eng = self.engine
        if eng is None:
            return
        if eng is not self._hud_engine:
            self._hud_engine = eng
            self.disp = {k: float(v) for k, v in eng.stats.items()}
            self._hud_last = dict(eng.stats)
            self.hud_d = {}
            return
        for k, v in eng.stats.items():
            d = v - self._hud_last.get(k, v)
            if d:
                old = self.hud_d.get(k)
                self.hud_d[k] = [d + (old[0] if old else 0), 2.4]
            self._hud_last[k] = v
        for k in list(self.hud_d):
            self.hud_d[k][1] -= dt
            if self.hud_d[k][1] <= 0:
                del self.hud_d[k]
        for k, v in eng.stats.items():
            cur = self.disp.get(k, float(v))
            cur += (v - cur) * min(1.0, dt * 8)
            self.disp[k] = float(v) if abs(v - cur) < 0.5 else cur

    def _draw_hud(self, n):
        deltas = {k: v[0] for k, v in self.hud_d.items()}
        ui.draw_stat_bars(self.screen, self.fonts, self.engine.stats, self.scn["stats"],
                          self.disp, deltas)
        ui.draw_info_chip(self.screen, self.fonts, n["time"], W - 130, 12, 40)
        title = self.scn["title"]
        tw = self.fonts.small.size(title)[0] + 58
        ui.draw_info_chip(self.screen, self.fonts, title, W // 2 - tw // 2 + 60, 12, 40, dot=ui.DAY_ORANGE)

    def draw_menu(self):
        ui.draw_background(self.screen, "title")
        ui.draw_text(self.screen, self.fonts.small, "VISUAL NOVEL  \u2022  SOFT SKILLS",
                     (W // 2, 96), ui.DAY_TEAL, True)
        ui.draw_text(self.screen, self.fonts.title, "Rèn Giao Tiếp Công Sở", (W // 2, 150), ui.DAY_INK, True)
        ui.draw_text(self.screen, self.fonts.h2, "Với Nhánh Hậu Quả", (W // 2, 212), ui.DAY_ORANGE, True)
        pygame.draw.line(self.screen, ui.DAY_INK, (W // 2 - 180, 252), (W // 2 + 180, 252), 2)
        ui.draw_text(self.screen, self.fonts.small,
                     "Nhóm 10 - Game 8",
                     (W // 2, 282), ui.DAY_MUTED, True)
        mp = pygame.mouse.get_pos()
        for b in self.menu_buttons:
            b.draw(self.screen, self.fonts, b.hit(mp))
        ui.draw_key_hints(self.screen, self.fonts,
                          [("Click / Space", "Tiếp tục lời thoại"), ("1-4", "Chọn"),
                           ("F5", "Lưu"), ("F9", "Tải"), ("Esc", "Menu")], H - 44)

    def draw_library(self):
        ui.draw_background(self.screen, "title")
        ui.draw_text(self.screen, self.fonts.h2, "Thư viện tình huống", (W // 2, 66), ui.DAY_INK, True)
        half = self.fonts.h2.size("Thư viện tình huống")[0] // 2
        ui.draw_star(self.screen, W // 2 - half - 36, 64, 13, ui.DAY_ORANGE)
        ui.draw_star(self.screen, W // 2 - half - 62, 78, 7, ui.WHITE)
        ui.draw_star(self.screen, W // 2 + half + 36, 64, 13, ui.DAY_TEAL)
        ui.draw_star(self.screen, W // 2 + half + 62, 50, 7, ui.WHITE)
        total = len(self.lib_items)
        ui.pill_text(self.screen, self.fonts.small,
                     "%d tình huống  |  trang %d/%d  |  ←/→ đổi trang  |  Esc: về menu" % (
                         total, self.pager.page + 1, self.pager.pages(total)),
                     W // 2, 112, ui.DAY_MUTED, alpha=175, h=34)
        mp = pygame.mouse.get_pos()
        for b in self.lib_buttons:
            it = b.item
            ui.draw_library_card(self.screen, self.fonts, tuple(b.rect), int(b.key_hint) - 1,
                                 it["title"], it["summary"], "của bạn" if it["source"] == "user" else "",
                                 b.hit(mp))
        if not self.lib_buttons:
            ui.draw_text(self.screen, self.fonts.body, "Chưa có tình huống hợp lệ nào.",
                         (W // 2, 300), ui.DAY_MUTED, True)
        ui.pill_text(self.screen, self.fonts.small,
                     "Thêm tình huống mới: mở trang quản trị (admin.html)", W // 2, H - 38,
                     ui.DAY_INK, alpha=205, h=36)

    def draw_play(self, dt):
        n = self.engine.node
        if n["id"] != self.cur_id:
            self.cur_id = n["id"]
            self.shown = 0.0
            self.choice_buttons = []
        self._draw_scene(n)
        if n["type"] == "line":
            self._draw_hud(n)
            self.shown = min(len(n["text"]), self.shown + dt * 55)
            name, color = self._speaker(n)
            ui.draw_dialog(self.screen, self.fonts, name, color, n["text"], self.shown,
                           self.shown >= len(n["text"]), self.t)
        elif n["type"] == "choice":
            ui.veil(self.screen, (24, 32, 70, 120))
            self._draw_hud(n)
            bottom = ui.draw_prompt_card(self.screen, self.fonts, n.get("prompt", ""), top=164)
            if not self.choice_buttons:
                self.choice_buttons = ui.layout_choices(self.fonts, n["options"], bottom + 18)
            mp = pygame.mouse.get_pos()
            for b in self.choice_buttons:
                b.draw(self.screen, self.fonts, b.hit(mp))

    def draw_feedback(self):
        n = self.engine.node
        self._draw_scene(n)
        ui.veil(self.screen, (24, 32, 70, 140))
        self._draw_hud(n)
        f = self.fonts
        cw = 920
        x = (W - cw) // 2
        inner = cw - 80
        choice = ui.short(self.feedback.get("choice", ""), 150)
        ch_h = (ui.text_height(f.small, choice, inner - 36, 2, 3) + 44) if choice else 0
        fb_h = ui.text_height(f.body, self.feedback["feedback"], inner, 6, 6)
        labels = self.scn["stats"]
        strip_h = 56
        h = 34 + (ch_h + 18 if choice else 0) + fb_h + 20 + strip_h + 16 + 26 + 14
        y0 = max(160, (H - h) // 2 + 34)
        ui.light_card(self.screen, (x, y0, cw, h), 26)
        tag = "PHẢN HỒI TỪ LỰA CHỌN"
        ui.chip(self.screen, f.small, tag, (x + 32, y0 - 15, f.small.size(tag)[0] + 40, 32), ui.DAY_TEAL, WHITE)
        y = y0 + 34
        if choice:
            ui.rounded_panel(self.screen, (x + 40, y, inner, ch_h), ui.TINT, 255, 14)
            pygame.draw.rect(self.screen, ui.DAY_TEAL, (x + 40, y + 10, 5, ch_h - 20), border_radius=3)
            ui.draw_text(self.screen, f.small, "Bạn đã chọn", (x + 58, y + 8), ui.DAY_TEAL)
            ui.draw_wrapped(self.screen, f.small, choice, (x + 58, y + 32, inner - 36, 80), ui.DAY_MUTED, 2,
                            max_lines=3)
            y += ch_h + 18
        y = ui.draw_wrapped(self.screen, f.body, self.feedback["feedback"], (x + 40, y, inner, 200), ui.DAY_INK, 6,
                            max_lines=6)
        y += 20
        ui.draw_delta_strip(self.screen, f, (x + 40, y, inner, strip_h), labels, self.feedback["deltas"])
        if int(self.t * 2) % 2 == 0:
            hint = "Nhấn Space / Click để tiếp tục"
            ui.draw_text(self.screen, f.small, hint, (x + cw - 40 - f.small.size(hint)[0], y + strip_h + 16),
                         ui.DAY_MUTED)

    def draw_end(self):
        n = self.engine.node
        f = self.fonts
        labels = self.scn["stats"]
        stats = self.engine.stats
        start = self.scn.get("stat_start", 50)
        an = self.analysis
        ui.draw_background(self.screen, n["scene"])
        ui.veil(self.screen, (24, 32, 70, 170))
        ui.light_card(self.screen, (40, 12, 1200, 696), 28)
        # tiêu đề + tóm tắt bên trái; hạng + điểm trung bình bên phải (không còn gì đè lên nhau)
        ui.draw_text(self.screen, f.small, "TỔNG KẾT  \u2022  " + self.scn["title"].upper(), (80, 34), ui.DAY_TEAL)
        ui.draw_text(self.screen, f.h2, n["title"], (80, 58), ui.DAY_INK)
        ui.draw_wrapped(self.screen, f.body, n.get("summary", ""), (80, 112, 900, 90), ui.DAY_INK, 4, max_lines=3)
        g = n["grade"]
        pygame.draw.circle(self.screen, WHITE, (1138, 84), 50)
        pygame.draw.circle(self.screen, GRADE_COLOR[g], (1138, 84), 44)
        ui.draw_text(self.screen, f.title, g, (1138, 82), ui.DAY_INK, True)
        ui.draw_text(self.screen, f.small, "Điểm trung bình %d" % an["overall"], (1138, 150), ui.DAY_MUTED, True)
        # ba thẻ chỉ số: điểm lớn, so với lúc bắt đầu, thanh có vạch mốc, nhận xét
        keys = list(labels)
        gap = 18
        cw = (1120 - gap * (len(keys) - 1)) // len(keys)
        cy, ch = 210, 250
        for i, k in enumerate(keys):
            x = 80 + i * (cw + gap)
            col = ui.stat_color(k, i)
            lv = an["levels"][k]
            ui.rounded_panel(self.screen, (x, cy, cw, ch), ui.CARD, 255, 18, border=ui.CARD_EDGE)
            pygame.draw.circle(self.screen, col, (x + 26, cy + 28), 8)
            ui.draw_text(self.screen, f.name, labels[k], (x + 44, cy + 14), ui.DAY_INK)
            lname = analysis.LEVEL_NAME[lv]
            lw = f.small.size(lname)[0] + 28
            fill, ink = {"high": (ui.OK_FILL, ui.OK_INK), "mid": (ui.MID_FILL, ui.MID_INK),
                         "low": (ui.BAD_FILL, ui.BAD_INK)}[lv]
            ui.chip(self.screen, f.small, lname, (x + cw - lw - 16, cy + 14, lw, 30), fill, ink)
            # điểm lớn + chênh lệch so với lúc bắt đầu
            big = f.title.render(str(stats[k]), True, ui.DAY_INK)
            self.screen.blit(big, (x + 20, cy + 50))
            d = stats[k] - start
            dtxt = "%+d so với lúc đầu" % d if d else "Giữ nguyên so với lúc đầu"
            dink = ui.OK_INK if d > 0 else ui.BAD_INK if d < 0 else ui.DAY_MUTED
            ui.draw_text(self.screen, f.small, dtxt, (x + 20 + big.get_width() + 12,
                                                      cy + 50 + big.get_height() - 36), dink)
            ui.draw_progress(self.screen, (x + 20, cy + 124, cw - 40, 12), stats[k], col, start)
            ui.draw_wrapped(self.screen, f.small, an["comments"][k], (x + 20, cy + 148, cw - 40, 98),
                            ui.DAY_INK, 2, max_lines=4)
        ui.draw_text(self.screen, f.small, "Vạch đen trên thanh = điểm lúc bắt đầu (%d)" % start,
                     (80, cy + ch + 6), ui.DAY_MUTED)
        # lựa chọn tốt nhất / cần xem lại: hiện đủ nội dung, không cắt ngang
        notes = []
        if an["best"]:
            gain = "  ".join("%s %+d" % (labels[k], d) for k, d in an["best"]["deltas"].items() if d)
            notes.append(("Lựa chọn tốt nhất", gain, an["best"]["choice"], ui.OK_FILL, ui.OK_INK))
        if an["worst"] and an["worst"] is not an["best"]:
            loss = "  ".join("%s %+d" % (labels[k], d) for k, d in an["worst"]["deltas"].items() if d)
            notes.append(("Cần xem lại", loss, an["worst"]["choice"], ui.BAD_FILL, ui.BAD_INK))
        if notes:
            ny, nh = cy + ch + 34, 118
            nw = (1120 - 18 * (len(notes) - 1)) // len(notes)
            for i, (head, delta, choice, fill, ink) in enumerate(notes):
                x = 80 + i * (nw + 18)
                ui.rounded_panel(self.screen, (x, ny, nw, nh), fill, 255, 16)
                ui.draw_text(self.screen, f.name, head, (x + 18, ny + 10), ink)
                dw = f.small.size(delta)[0]
                ui.draw_text(self.screen, f.small, delta, (x + nw - 18 - dw, ny + 14), ink)
                ui.draw_wrapped(self.screen, f.small, ui.short(choice, 170), (x + 18, ny + 44, nw - 36, 66),
                                ui.DAY_INK, 2, max_lines=3)
        self._end_replay = ui.Button((80, 642, 300, 46), "Chơi lại  (R)")
        self._end_menu = ui.Button((400, 642, 300, 46), "Về menu  (Esc)")
        mp = pygame.mouse.get_pos()
        self._end_replay.draw(self.screen, f, self._end_replay.hit(mp))
        self._end_menu.draw(self.screen, f, self._end_menu.hit(mp))

    # --------------------------------------------------------------- vòng lặp
    def tick(self, dt):
        """Một khung hình (tách riêng để test/xuất ảnh headless)."""
        self.t += dt
        for ev in pygame.event.get():
            self.handle(ev)
        self._update_hud(dt)
        if self.state == "menu":
            self.draw_menu()
        elif self.state == "library":
            self.draw_library()
        elif self.state == "play":
            self.draw_play(dt)
        elif self.state == "feedback":
            self.draw_feedback()
        elif self.state == "end":
            self.draw_end()
        if self.toast_t > 0:
            self.toast_t -= dt
            tw = self.fonts.small.size(self.toast)[0] + 60
            ui.light_card(self.screen, (W // 2 - tw // 2, H - 72, tw, 44), 22)
            ui.draw_text(self.screen, self.fonts.small, self.toast, (W // 2, H - 50), ui.DAY_INK, True)
        pygame.display.flip()

    async def run(self):
        while self.running:
            self.tick(self.clock.tick(60) / 1000.0)
            await asyncio.sleep(0)   # bắt buộc để pygbag không treo trình duyệt
        pygame.quit()
