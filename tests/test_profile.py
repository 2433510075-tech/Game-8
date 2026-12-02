# -*- coding: utf-8 -*-
"""Mục 11 phía game: màn Hồ sơ và cập nhật Thư viện từ server. Cần pygame (headless), không cần server thật."""
import json
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

try:
    import pygame
except ImportError:
    print("BỎ QUA test_profile: chưa cài pygame")
    raise SystemExit(0)

from game.app import Game  # noqa: E402
from game.cloud import CloudClient, CloudSaveAPI  # noqa: E402
from game.library import Library  # noqa: E402
from game.save_api import MemoryBackend  # noqa: E402
from test_cloud import FakeServer  # noqa: E402

STATS = {"username": "an", "role": "player", "joined_at": "2026-11-01T10:00:00+00:00", "total_runs": 3,
         "best_score": 330, "avg_score": 193.3, "rank": 1, "total_players": 2,
         "endings": {"A": 1, "B": 1, "C": 0, "D": 1},
         "scenarios": [{"scenario_id": "khach_hang_noi_gian", "runs": 2, "best_score": 220, "best_ending": "B"},
                       {"scenario_id": "da_bi_xoa", "runs": 1, "best_score": 330, "best_ending": "A"}]}


class Srv(FakeServer):
    def __init__(self):
        super().__init__()
        self.stats = dict(STATS)
        self.stats_status = 200
        self.scn_down = False

    def __call__(self, method, url, headers, body, timeout=0):
        path = url.split("/api", 1)[1]
        if path.startswith("/scenarios"):
            if self.scn_down:
                raise OSError("mất mạng")
            return 200, json.dumps({"items": []})
        if path == "/me/stats":
            if not headers.get("Authorization"):
                return 401, json.dumps({"detail": "Chưa đăng nhập"})
            if self.stats_status != 200:
                return self.stats_status, json.dumps({"detail": "Lỗi thử"})
            return 200, json.dumps(self.stats)
        return super().__call__(method, url, headers, body, timeout)


def key(k):
    return pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode="")


def main():
    srv = Srv()
    api = CloudSaveAPI(MemoryBackend(), CloudClient("http://x/api", srv))
    g = Game(library=Library(user_backend=MemoryBackend(), remote=api.client.server_scenarios), api=api)

    # khách: không có nút Hồ sơ, bấm P và gọi trực tiếp đều không vào màn hồ sơ
    assert "profile" not in [b.key for b in g.menu_buttons]
    g.handle(key(pygame.K_p))
    g.open_profile()
    assert g.state == "menu"
    print("OK PROFILE: khách không vào được màn Hồ sơ")

    api.client.login("an", "matkhau123")
    g._build_menu()
    keys = [b.key for b in g.menu_buttons]
    assert "profile" in keys and keys.index("profile") < keys.index("account")
    assert all(b.rect.bottom <= 720 for b in g.menu_buttons)
    g.handle(key(pygame.K_p))
    assert g.state == "profile" and g.profile["busy"] and g.profile["go"]
    g.tick(0.016)                       # vẽ khung "Đang tải" rồi mới gọi server
    assert not g.profile["busy"] and g.profile["data"]["total_runs"] == 3
    g.tick(0.016)                       # vẽ được với dữ liệu thật, kể cả tình huống không còn trong thư viện
    assert g._scn_title("da_bi_xoa") == "da_bi_xoa"
    g.handle(key(pygame.K_ESCAPE))
    assert g.state == "menu"
    print("OK PROFILE: đăng nhập thì vào được, hiện dữ liệu, Esc về menu")

    # người mới chưa chơi
    srv.stats = dict(STATS, total_runs=0, best_score=0, avg_score=0.0, rank=None, endings={"A": 0, "B": 0, "C": 0, "D": 0},
                     scenarios=[])
    g.open_profile(); g.tick(0.016); g.tick(0.016)
    assert g.profile["data"]["total_runs"] == 0 and g.state == "profile"
    print("OK PROFILE: chưa chơi lần nào vẫn vẽ được")

    # lỗi server -> báo lỗi, R thử lại thành công
    srv.stats_status = 500
    g.handle(key(pygame.K_ESCAPE)); g.open_profile(); g.tick(0.016); g.tick(0.016)
    assert g.profile["msg"] and g.profile["data"] is None and not g.profile["busy"]
    srv.stats_status = 200
    g.handle(key(pygame.K_r)); g.tick(0.016)
    assert g.profile["data"] is not None and not g.profile["msg"]
    print("OK PROFILE: lỗi server hiện thông báo, nhấn R thử lại được")

    # token hết hạn (server trả 401 dù client có token)
    g.handle(key(pygame.K_ESCAPE))
    api.client.token = "tokhong-hop-le"
    orig = srv.stats_status
    srv.stats_status = 401
    g.open_profile(); g.tick(0.016); g.tick(0.016)
    assert not api.client.logged_in and "đăng nhập lại" in g.profile["msg"]
    assert "profile" not in [b.key for b in g.menu_buttons]
    srv.stats_status = orig
    print("OK PROFILE: phiên hết hạn thì báo đăng nhập lại và menu bỏ nút Hồ sơ")

    # thư viện: hiện ngay, cập nhật sau; mất mạng thì báo
    g.handle(key(pygame.K_ESCAPE))
    g.open_library()
    assert g.state == "library" and g.lib_go and len(g.lib_items) >= 4
    g.tick(0.016)
    assert not g.lib_go and g.library.remote_ok is True
    srv.scn_down = True
    g.open_library(); g.tick(0.016)
    assert g.library.remote_ok is False and "Không cập nhật" in g.toast
    print("OK LIBRARY: hiện ngay danh sách có sẵn, cập nhật từ server sau; mất mạng thì báo")


if __name__ == "__main__":
    main()
