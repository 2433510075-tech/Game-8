# -*- coding: utf-8 -*-
"""Chạy: python tests/test_login.py  (cần pygame, chạy headless; không cần server thật)"""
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
    print("BỎ QUA test_login: chưa cài pygame")
    raise SystemExit(0)

from game.app import Game  # noqa: E402
from game.cloud import CloudClient, CloudSaveAPI  # noqa: E402
from game.library import Library  # noqa: E402
from game.save_api import MemoryBackend  # noqa: E402
from test_cloud import FakeServer  # noqa: E402


def key(k):
    return pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode="")


def type_text(g, text):
    g.handle(pygame.event.Event(pygame.TEXTINPUT, text=text))


def menu_keys(g):
    return [b.key for b in g.menu_buttons]


def main():
    srv = FakeServer()
    api = CloudSaveAPI(MemoryBackend(), CloudClient("http://x/api", srv))
    g = Game(library=Library(user_backend=MemoryBackend()), api=api)
    assert "account" in menu_keys(g)
    print("OK LOGIN: menu có nút đăng nhập")

    # sai mật khẩu -> báo lỗi, vẫn ở màn đăng nhập
    g._menu_action("account")
    assert g.state == "login"
    type_text(g, "an")
    g.handle(key(pygame.K_TAB))
    type_text(g, "saimatkhau")
    g.handle(key(pygame.K_RETURN))
    assert g.login["busy"] and g.login["go"]
    g.tick(0.016)
    assert g.state == "login" and "Sai tên" in g.login["msg"] and not g.login["busy"]
    print("OK LOGIN: sai mật khẩu hiện lỗi tiếng Việt")

    # đúng mật khẩu -> về menu, nút đổi thành Đăng xuất
    g.login["pw"] = ""
    type_text(g, "matkhau123")
    g.handle(key(pygame.K_RETURN))
    g.tick(0.016)
    assert g.state == "menu" and api.client.logged_in and g.login["pw"] == ""
    assert any("Đăng xuất" in b.text for b in g.menu_buttons)
    g.tick(0.016)
    print("OK LOGIN: đăng nhập thành công, menu đổi thành Đăng xuất")

    # đăng xuất; chơi khách; Esc quay về
    g._menu_action("account")
    assert not api.client.logged_in
    g._menu_action("account")
    g.handle(key(pygame.K_ESCAPE))
    assert g.state == "menu"
    g._menu_action("account")
    g.tick(0.016)
    g.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=g._login_rects()["guest"].rect.center))
    assert g.state == "menu"
    print("OK LOGIN: đăng xuất, Esc và Chơi khách về menu")


if __name__ == "__main__":
    main()
