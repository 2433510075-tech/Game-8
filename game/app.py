# -*- coding: utf-8 -*-
"""Vòng lặp game: menu -> thư viện -> chơi -> phản hồi -> tổng kết. Tương thích pygbag (async)."""
import asyncio
import sys

import pygame

from . import analysis, ui
from .analytics import Tracker
from .engine import StoryEngine, DeadNodeError
from .library import Library
from .cloud import CloudError, CloudSaveAPI
from .save_api import MemoryBackend, SaveAPI, default_backend
from .ui import W, H, WHITE

AUTO = "auto"
SLOT1 = "slot1"
GRADE_COLOR = {"A": (110, 214, 140), "B": (130, 190, 255), "C": (255, 196, 84), "D": (240, 108, 108)}


class Game:
    def __init__(self, library=None, api=None, tracker=None):
        pygame.init()
        pygame.display.set_caption("Game Visual Novel Rèn Giao Tiếp Công Sở Với Nhánh Hậu Quả")
        self.screen = pygame.display.set_mode((W, H))
        self.clock = pygame.time.Clock()
        self.fonts = ui.Fonts()
        self.library = library or Library()
        self.api = api or CloudSaveAPI()
        if library is None and getattr(self.api, "client", None) is not None:
            self.library.remote = self.api.client.server_scenarios   # mục 10: kịch bản admin thêm trên server
        if tracker is None:   # api được truyền vào (test, xuất ảnh) thì không ghi id ra đĩa
            tracker = Tracker(getattr(self.api, "client", None),
                              default_backend("meta") if api is None else MemoryBackend())
        self.tracker = tracker
        self._flush_due = False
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
        self.login = {"mode": "login", "user": "", "pw": "", "focus": 0, "msg": "", "busy": False, "go": False}
        self.board = {"items": [], "total": 0, "msg": "", "busy": False, "go": False, "filter": 0}
        self.profile = {"data": None, "msg": "", "busy": False, "go": False}
        self.lib_go = False      # đang chờ cập nhật danh sách kịch bản từ server
        self.run_result = None   # trạng thái gửi điểm ở màn tổng kết: {"msg", "ok", "pending"}
        self._wake()   # đánh thức máy chủ ngay khi mở game, để lúc cần dùng không phải chờ
        self._build_menu()

    def _wake(self):
        """Ping /health bất đồng bộ (tự giới hạn 10 phút/lần). Client giả trong test không có hàm này thì bỏ qua."""
        wake = getattr(getattr(self.api, "client", None), "wake", None)
        if wake is not None:
            wake()

    # ------------------------------------------------------------------ menu
    def _build_menu(self):
        items = [("new", "Chọn tình huống  (N)")]
        if self.api.exists(AUTO):
            items.append(("continue", "Tiếp tục  (C)"))
        items.append(("board", "Bảng xếp hạng  (L)"))
        if hasattr(self.api, "client") and self.api.client.logged_in:
            items.append(("profile", "Hồ sơ của tôi  (P)"))
        if hasattr(self.api, "client"):   # chỉ có khi dùng CloudSaveAPI
            u = self.api.client.user
            items.append(("account", "Đăng xuất - %s" % u["username"] if u else "Đăng nhập để lưu online"))
        if sys.platform != "emscripten":
            items.append(("quit", "Thoát"))
        self.menu_buttons = []
        y, step = 316, (68 if len(items) <= 5 else 62)   # nhiều nút thì xích lại cho vừa màn hình
        for key, text in items:
            b = ui.MenuButton((W // 2 - 220, y, 440, 56), text, key)
            b.key = key
            self.menu_buttons.append(b)
            y += step

    def _menu_action(self, key):
        if key == "new":
            self.open_library()
        elif key == "continue":
            self.load(AUTO)
        elif key == "board":
            self.open_board()
        elif key == "profile":
            self.open_profile()
        elif key == "account":
            if self.api.client.logged_in:
                self.api.client.logout()
                self._toast("Đã đăng xuất. Tiến độ vẫn được lưu trên máy này")
                self._build_menu()
            else:
                self.open_login()
        elif key == "quit":
            self.running = False

    # ------------------------------------------------------------- đăng nhập
    LOGIN_CARD = pygame.Rect(W // 2 - 270, 130, 540, 460)

    def _login_rects(self):
        c = self.LOGIN_CARD
        return {
            "user": pygame.Rect(c.x + 40, c.y + 112, 460, 50),
            "pw": pygame.Rect(c.x + 40, c.y + 200, 460, 50),
            "go": ui.Button((c.x + 40, c.y + 318, 460, 52), ""),
            "switch": ui.Button((c.x + 40, c.y + 388, 220, 44), ""),
            "guest": ui.Button((c.x + 280, c.y + 388, 220, 44), "Chơi khách"),
        }

    def open_login(self):
        self.login.update(user="", pw="", focus=0, msg="", busy=False, go=False)
        try:
            pygame.key.start_text_input()
        except Exception:
            pass
        self.state = "login"

    def _login_switch(self):
        lg = self.login
        lg["mode"] = "register" if lg["mode"] == "login" else "login"
        lg["msg"] = ""

    def _login_submit(self):
        lg = self.login
        if lg["busy"]:
            return
        if not lg["user"].strip() or not lg["pw"]:
            lg["msg"] = "Hãy nhập tên đăng nhập và mật khẩu"
            return
        lg["busy"], lg["go"], lg["msg"] = True, True, ""

    def _login_run(self):
        """Gọi server (chặn vài giây). Được gọi sau khi đã vẽ khung 'Đang kết nối' lên màn hình."""
        lg = self.login
        lg["go"] = False
        try:
            c = self.api.client
            (c.login if lg["mode"] == "login" else c.register)(lg["user"].strip(), lg["pw"])
        except CloudError as e:
            lg["busy"], lg["msg"] = False, str(e)
            return
        pulled, _ = self.api.sync()
        name = self.api.client.user["username"]
        lg.update(busy=False, pw="", msg="")
        self._to_menu()
        self._toast("Xin chào %s%s" % (name, " - đã tải %d bản lưu" % pulled if pulled else ""))

    def _handle_login(self, ev):
        lg = self.login
        if ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_ESCAPE:
                self._to_menu()
            elif ev.key == pygame.K_TAB:
                lg["focus"] = 1 - lg["focus"]
            elif ev.key == pygame.K_RETURN or ev.key == pygame.K_KP_ENTER:
                if lg["focus"] == 0 and lg["pw"] == "":
                    lg["focus"] = 1
                else:
                    self._login_submit()
            elif ev.key == pygame.K_BACKSPACE:
                k = "user" if lg["focus"] == 0 else "pw"
                lg[k] = lg[k][:-1]
        elif ev.type == pygame.TEXTINPUT:
            k = "user" if lg["focus"] == 0 else "pw"
            if len(lg[k]) < (32 if k == "user" else 128):
                lg[k] += ev.text.replace("\n", "").replace("\r", "")
        elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            r = self._login_rects()
            if r["user"].collidepoint(ev.pos):
                lg["focus"] = 0
            elif r["pw"].collidepoint(ev.pos):
                lg["focus"] = 1
            elif r["go"].hit(ev.pos):
                self._login_submit()
            elif r["switch"].hit(ev.pos):
                self._login_switch()
            elif r["guest"].hit(ev.pos):
                self._to_menu()

    def draw_login(self):
        lg, f, scr = self.login, self.fonts, self.screen
        ui.draw_background(scr, "title")
        c = self.LOGIN_CARD
        ui.light_card(scr, tuple(c), 28)
        reg = lg["mode"] == "register"
        ui.draw_text(scr, f.h2, "Đăng ký tài khoản" if reg else "Đăng nhập", (c.centerx, c.y + 44), ui.DAY_INK, True)
        ui.draw_text(scr, f.small, "Lưu tiến độ online, đổi máy vẫn chơi tiếp được",
                     (c.centerx, c.y + 72), ui.DAY_MUTED, True)
        rects = self._login_rects()
        for key, label, val in (("user", "Tên đăng nhập", lg["user"]), ("pw", "Mật khẩu", "\u2022" * len(lg["pw"]))):
            r = rects[key]
            focus = (lg["focus"] == 0) == (key == "user")
            ui.draw_text(scr, f.small, label, (r.x + 4, r.y - 22), ui.DAY_MUTED)
            ui.rounded_panel(scr, tuple(r), ui.WHITE, 255, 12, border=ui.DAY_ORANGE if focus else ui.CARD_EDGE)
            shown = val
            while shown and f.button.size(shown)[0] > r.w - 28:
                shown = shown[1:]
            ui.draw_text(scr, f.button, shown, (r.x + 14, r.centery - f.button.get_height() // 2), ui.DAY_INK)
            if focus and int(self.t * 2) % 2 == 0:
                cx = r.x + 14 + f.button.size(shown)[0] + 2
                pygame.draw.line(scr, ui.DAY_INK, (cx, r.y + 12), (cx, r.bottom - 12), 2)
        if reg:
            ui.draw_text(scr, f.small, "Tên 3-32 ký tự (chữ, số, _ . -), mật khẩu từ 8 ký tự",
                         (c.x + 44, c.y + 262), ui.DAY_MUTED)
        if lg["busy"]:
            ui.draw_wrapped(scr, f.small, "Đang kết nối máy chủ... lần đầu có thể mất khoảng 50 giây nếu server đang ngủ.",
                            (c.x + 44, c.y + 266, 452, 48), ui.DAY_TEAL, 2, max_lines=2)
        elif lg["msg"]:
            ui.draw_wrapped(scr, f.small, lg["msg"], (c.x + 44, c.y + 284, 452, 30), ui.BAD_INK, 2, max_lines=1)
        rects["go"].text = "Tạo tài khoản" if reg else "Đăng nhập"
        rects["switch"].text = "Đã có tài khoản" if reg else "Tạo tài khoản mới"
        mp = pygame.mouse.get_pos()
        for k in ("go", "switch", "guest"):
            rects[k].draw(scr, f, rects[k].hit(mp) and not lg["busy"])
        ui.draw_key_hints(scr, f, [("Tab", "Đổi ô nhập"), ("Enter", "Gửi"), ("Esc", "Về menu")], H - 44)

    # ------------------------------------------------------------- thư viện
    def open_library(self):
        self.lib_items = self.library.refresh()      # hiện ngay danh sách đang có, không chờ mạng
        self.pager.page = 0
        self._build_library()
        self.lib_go = self.library.remote is not None   # rồi cập nhật từ server sau khi vẽ khung hình
        self.state = "library"

    def _lib_run(self):
        self.lib_go = False
        before = {i["id"] for i in self.lib_items}
        self.lib_items = self.library.refresh(fetch=True)
        self._build_library()
        if self.library.remote_ok is False:
            self._toast("Không cập nhật được kịch bản từ server, dùng bản đã có")
        elif {i["id"] for i in self.lib_items} - before:
            self._toast("Có tình huống mới từ server")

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

    # ------------------------------------------------------------ xếp hạng
    def _board_filters(self):
        """None = tất cả tình huống, còn lại là id từng tình huống trong thư viện."""
        return [None] + [it["id"] for it in self.library.list()]

    def open_board(self):
        self.board.update(items=[], total=0, msg="", busy=True, go=True, filter=0)
        self.state = "board"

    def _board_run(self):
        """Gọi server (chặn vài giây) sau khi đã vẽ khung 'Đang tải'."""
        b = self.board
        b["go"] = False
        flt = self._board_filters()
        b["filter"] %= len(flt)
        try:
            js = self.api.client.leaderboard(flt[b["filter"]], 8)
            b.update(items=js["items"], total=js["total_players"], msg="", busy=False)
        except CloudError as e:
            b.update(items=[], total=0, msg=str(e), busy=False)

    def _board_move(self, d):
        b = self.board
        if b["busy"]:
            return
        b["filter"] = (b["filter"] + d) % len(self._board_filters())
        b.update(busy=True, go=True, items=[], msg="")

    def _handle_board(self, ev):
        if ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_ESCAPE:
                self._to_menu()
            elif ev.key == pygame.K_RIGHT:
                self._board_move(1)
            elif ev.key == pygame.K_LEFT:
                self._board_move(-1)
            elif ev.key == pygame.K_r and not self.board["busy"]:
                self.board.update(busy=True, go=True, items=[], msg="")

    def draw_board(self):
        f, scr, b = self.fonts, self.screen, self.board
        ui.draw_background(scr, "title")
        ui.light_card(scr, (150, 40, 980, 640), 28)
        ui.draw_text(scr, f.h2, "Bảng xếp hạng", (W // 2, 84), ui.DAY_INK, True)
        flt = self._board_filters()
        sid = flt[b["filter"] % len(flt)]
        scn = self.library.get(sid) if sid else None
        ui.pill_text(scr, f.small, "←/→ đổi:  " + (scn["title"] if scn else "Tất cả tình huống"),
                     W // 2, 130, ui.DAY_MUTED, alpha=175, h=34)
        ui.draw_text(scr, f.small, ("Điểm = trung bình 3 chỉ số của lượt tốt nhất (0-100). Bằng điểm: ít lượt hơn xếp trên."
                                    if scn else "Điểm tổng = cộng điểm tốt nhất của từng tình huống (mỗi tình huống tối đa 100)."),
                     (W // 2, 168), ui.DAY_MUTED, True)
        top = 196
        ui.draw_text(scr, f.small, "Hạng", (190, top), ui.DAY_MUTED)
        ui.draw_text(scr, f.small, "Người chơi", (270, top), ui.DAY_MUTED)
        ui.draw_text(scr, f.small, "Kết cục" if scn else "Tình huống", (790, top), ui.DAY_MUTED)
        ui.draw_text(scr, f.small, "Điểm", (900, top), ui.DAY_MUTED)
        ui.draw_text(scr, f.small, "Lượt", (1010, top), ui.DAY_MUTED)
        me = (self.api.client.user or {}).get("username")
        y = top + 30
        for it in b["items"]:
            mine = it["username"] == me
            ui.rounded_panel(scr, (176, y, 928, 40), (255, 236, 200) if mine else ui.CARD, 255, 12,
                             border=ui.DAY_ORANGE if mine else ui.CARD_EDGE)
            ui.draw_text(scr, f.name, "#%d" % it["rank"], (190, y + 6), ui.DAY_INK)
            ui.draw_text(scr, f.body, ui.short(it["username"] + ("  (bạn)" if mine else ""), 30),
                         (270, y + 6), ui.DAY_INK)
            if it.get("ending"):
                ui.draw_text(scr, f.name, it["ending"], (810, y + 6), GRADE_COLOR.get(it["ending"], ui.DAY_INK))
            else:
                ui.draw_text(scr, f.small, "%d/%d" % (it.get("scenarios_played", 0), max(len(flt) - 1, 1)),
                             (806, y + 10), ui.DAY_MUTED)
            ui.draw_text(scr, f.name, "%g" % it["score"], (900, y + 6), ui.DAY_INK)
            ui.draw_text(scr, f.small, str(it["runs"]), (1020, y + 10), ui.DAY_MUTED)
            y += 46
        if b["busy"]:
            ui.draw_text(scr, f.body, "Đang tải... lần đầu có thể mất khoảng 50 giây nếu server đang ngủ.",
                         (W // 2, 330), ui.DAY_TEAL, True)
        elif b["msg"]:
            ui.draw_text(scr, f.body, b["msg"], (W // 2, 330), ui.BAD_INK, True)
            ui.draw_text(scr, f.small, "Nhấn R để thử lại", (W // 2, 366), ui.DAY_MUTED, True)
        elif not b["items"]:
            ui.draw_text(scr, f.body, "Chưa có ai trên bảng. Hãy đăng nhập và chơi xong một tình huống!",
                         (W // 2, 330), ui.DAY_MUTED, True)
        if not self.api.client.logged_in:
            ui.draw_text(scr, f.small, "Bạn đang chơi khách: đăng nhập từ menu để điểm của bạn lên bảng.",
                         (W // 2, 650), ui.DAY_TEAL, True)
        ui.draw_key_hints(scr, f, [("←/→", "Đổi tình huống"), ("R", "Tải lại"), ("Esc", "Về menu")], H - 44)

    # ---------------------------------------------------------------- hồ sơ
    def open_profile(self):
        if not self.api.client.logged_in:
            self._toast("Đăng nhập để xem hồ sơ")
            return
        self.profile.update(data=None, msg="", busy=True, go=True)
        self.state = "profile"

    def _profile_run(self):
        """Gọi server (chặn vài giây) sau khi đã vẽ khung 'Đang tải'."""
        p = self.profile
        p["go"] = False
        try:
            p.update(data=self.api.client.my_stats(), msg="", busy=False)
        except CloudError as e:
            p.update(data=None, msg=str(e), busy=False)
            if not self.api.client.logged_in:    # token hết hạn: client đã tự xóa token
                self._build_menu()

    def _handle_profile(self, ev):
        if ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_ESCAPE:
                self._to_menu()
            elif ev.key == pygame.K_r and not self.profile["busy"] and self.api.client.logged_in:
                self.profile.update(data=None, msg="", busy=True, go=True)

    def _scn_title(self, sid):
        scn = self.library.get(sid)
        return scn["title"] if scn else sid

    def draw_profile(self):
        f, scr, p = self.fonts, self.screen, self.profile
        ui.draw_background(scr, "title")
        ui.light_card(scr, (150, 40, 980, 640), 28)
        ui.draw_text(scr, f.h2, "Hồ sơ của tôi", (W // 2, 84), ui.DAY_INK, True)
        d = p["data"]
        if p["busy"]:
            ui.draw_text(scr, f.body, "Đang tải... lần đầu có thể mất khoảng 50 giây nếu server đang ngủ.",
                         (W // 2, 330), ui.DAY_TEAL, True)
        elif p["msg"]:
            ui.draw_text(scr, f.body, p["msg"], (W // 2, 330), ui.BAD_INK, True)
            ui.draw_text(scr, f.small, "Nhấn R để thử lại" if self.api.client.logged_in
                         else "Hãy đăng nhập lại từ menu", (W // 2, 366), ui.DAY_MUTED, True)
        elif d:
            joined = (d.get("joined_at") or "")[:10]
            who = "%s  |  %s%s" % (d["username"], "Quản trị viên" if d.get("role") == "admin" else "Người chơi",
                                   ("  |  tham gia " + joined) if joined else "")
            ui.draw_text(scr, f.body, who, (W // 2, 128), ui.DAY_MUTED, True)
            kpis = [("Lượt chơi", str(d["total_runs"])), ("Điểm cao nhất", "%g" % d["best_score"]),
                    ("Điểm trung bình", ("%g" % d["avg_score"])),
                    ("Hạng", ("%s/%s" % (d["rank"], d["total_players"])) if d.get("rank") else "-")]
            x = 190
            for label, val in kpis:
                ui.rounded_panel(scr, (x, 160, 210, 84), ui.CARD, 255, 14, border=ui.CARD_EDGE)
                ui.draw_text(scr, f.h2, val, (x + 105, 190), ui.DAY_INK, True)
                ui.draw_text(scr, f.small, label, (x + 105, 226), ui.DAY_MUTED, True)
                x += 226
            if d["total_runs"] == 0:
                ui.draw_text(scr, f.body, "Bạn chưa hoàn thành tình huống nào. Chơi tới kết cục để có thống kê!",
                             (W // 2, 400), ui.DAY_MUTED, True)
            else:
                ui.draw_text(scr, f.name, "Kết cục đã đạt", (190, 270), ui.DAY_INK)
                y = 304
                for g in "ABCD":
                    n = d["endings"].get(g, 0)
                    ui.draw_text(scr, f.name, g, (190, y), GRADE_COLOR[g])
                    ui.draw_progress(scr, (226, y + 6, 240, 16), 100.0 * n / d["total_runs"], GRADE_COLOR[g])
                    ui.draw_text(scr, f.small, "%d lượt" % n, (480, y + 2), ui.DAY_MUTED)
                    y += 44
                ui.draw_text(scr, f.name, "Theo tình huống (điểm cao nhất)", (600, 270), ui.DAY_INK)
                y = 304
                for it in d["scenarios"][:6]:
                    ui.draw_text(scr, f.small, ui.short(self._scn_title(it["scenario_id"]), 28), (600, y), ui.DAY_INK)
                    ui.draw_text(scr, f.name, it["best_ending"], (880, y - 4), GRADE_COLOR.get(it["best_ending"], ui.DAY_INK))
                    ui.draw_text(scr, f.small, "%g điểm  |  %d lượt" % (it["best_score"], it["runs"]), (920, y), ui.DAY_MUTED)
                    y += 44
        ui.draw_key_hints(scr, f, [("R", "Tải lại"), ("Esc", "Về menu")], H - 44)

    # --------------------------------------------------------- gửi điểm
    def _submit_run(self):
        """Gọi sau khi vẽ màn tổng kết lần đầu. Khách thì không gửi; mất mạng thì báo và cho gửi lại (phím G)."""
        rr = self.run_result
        rr["go"] = False
        if not self.api.client.logged_in:
            rr.update(pending=False, ok=False, msg="Đăng nhập (ở menu) để điểm của bạn lên bảng xếp hạng")
            return
        try:
            js = self.api.client.post_run(self.scn["id"], self.engine.node["grade"], self.engine.stats)
        except CloudError as e:
            rr.update(pending=False, ok=False, msg="Chưa gửi được điểm: %s  (nhấn G để gửi lại)" % e)
            return
        extra = "  Kỷ lục mới của bạn!" if js.get("personal_best") else ""
        rr.update(pending=False, ok=True, score=js["score"],
                  msg="Điểm %g  |  Hạng %s/%s  (L ở menu để xem bảng)%s" % (
                      js["score"], js.get("rank") or "?", js.get("total_players") or "?", extra))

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
        self.tracker.start(sid)
        self._after_move()
        if not self.engine.is_end:
            self.state = "play"

    def load(self, slot):
        data = self.api.load(slot)
        if not data:
            self._toast("Chưa có dữ liệu lưu")
            return
        sid = data.get("scenario_id", "") if isinstance(data, dict) else ""
        scn = self.library.get(sid)
        if not scn and sid and self.library.remote is not None:
            self.library.refresh(fetch=True)    # bản lưu của kịch bản server mà thư viện chưa kịp tải
            scn = self.library.get(sid)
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
        self.run_result = None   # xem lại kết cục đã lưu: không gửi điểm lần nữa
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
            if save:   # vừa chơi tới kết cục (không phải tải bản lưu)
                self._log_ending()
                self.run_result = {"msg": "Đang gửi điểm...", "ok": False, "pending": True, "go": True}
            self.analysis = analysis.analyze(self.engine.stats, self.scn["stats"], self.engine.history,
                                             (self.scn.get("analysis") or {}).get("comments"))

    def _log_ending(self):
        """Analytics: ghi kết cục (chỉ khi vừa chơi tới, không tính khi tải bản lưu đã xong)."""
        n = self.engine.node
        grade = str(n.get("grade", "")).upper()
        if grade in ("A", "B", "C", "D"):
            self.tracker.ending(self.scn["id"], n["id"], grade)
            self._flush_due = True   # gửi sau khi vẽ màn kết thúc, người chơi không phải chờ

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
        node_id = self.engine.node["id"]
        res = self.engine.choose(idx)
        self.tracker.choice(self.scn["id"], node_id, idx)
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
        elif self.state == "login":
            self._handle_login(ev)
        elif self.state == "board":
            self._handle_board(ev)
        elif self.state == "profile":
            self._handle_profile(ev)
        elif self.state == "play":
            self._handle_play(ev)
        elif self.state == "feedback":
            if (ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1) or \
               (ev.type == pygame.KEYDOWN and ev.key in (pygame.K_SPACE, pygame.K_RETURN)):
                self.state = "play"
        elif self.state == "end":
            self._handle_end(ev)

    def _to_menu(self):
        self._flush_due = self._flush_due or bool(self.tracker.buffer)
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
            elif ev.key == pygame.K_l:
                self._menu_action("board")
            elif ev.key == pygame.K_p and any(b.key == "profile" for b in self.menu_buttons):
                self._menu_action("profile")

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
            elif ev.key == pygame.K_g and self.run_result and not self.run_result["ok"] \
                    and not self.run_result["pending"] and self.api.client.logged_in:
                self.run_result.update(msg="Đang gửi điểm...", pending=True, go=True)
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
        if self.lib_go:
            ui.draw_text(self.screen, self.fonts.small, "Đang cập nhật tình huống từ server...",
                         (W // 2, 140), ui.DAY_TEAL, True)
        mp = pygame.mouse.get_pos()
        for b in self.lib_buttons:
            it = b.item
            ui.draw_library_card(self.screen, self.fonts, tuple(b.rect), int(b.key_hint) - 1,
                                 it["title"], it["summary"], {"user": "của bạn", "server": "từ server"}.get(it["source"], ""),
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
        rr = self.run_result
        if rr:
            ink = ui.OK_INK if rr["ok"] else ui.DAY_TEAL if rr["pending"] else ui.BAD_INK
            ui.draw_wrapped(self.screen, f.small, rr["msg"], (730, 642, 470, 48), ink, 2, max_lines=2)

    # --------------------------------------------------------------- vòng lặp
    def tick(self, dt):
        """Một khung hình (tách riêng để test/xuất ảnh headless)."""
        self.t += dt
        self._wake()
        for ev in pygame.event.get():
            self.handle(ev)
        self._update_hud(dt)
        if self.state == "menu":
            self.draw_menu()
        elif self.state == "library":
            self.draw_library()
        elif self.state == "login":
            self.draw_login()
        elif self.state == "board":
            self.draw_board()
        elif self.state == "profile":
            self.draw_profile()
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
        busy = (self.state == "board" and self.board["go"]) or \
               (self.state == "end" and self.run_result and self.run_result.get("go")) or \
               (self.state == "login" and self.login["go"]) or \
               (self.state == "profile" and self.profile["go"]) or \
               (self.state == "library" and self.lib_go)
        if self.state == "profile" and self.profile["go"]:
            self._profile_run()
        if self.state == "library" and self.lib_go:
            self._lib_run()
        if self.state == "board" and self.board["go"]:
            self._board_run()
        if self.state == "end" and self.run_result and self.run_result.get("go"):
            self._submit_run()
        if self.state == "login" and self.login["go"]:
            self._login_run()   # sau flip để người chơi thấy dòng "Đang kết nối" trước khi chờ server
        if not busy and (self._flush_due or self.tracker.should_flush):
            self._flush_due = False
            self.tracker.flush()   # analytics: sau flip và không cùng khung hình với lệnh gọi server khác

    async def run(self):
        while self.running:
            self.tick(self.clock.tick(60) / 1000.0)
            await asyncio.sleep(0)   # bắt buộc để pygbag không treo trình duyệt
        self.tracker.flush()
        pygame.quit()
