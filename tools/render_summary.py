# -*- coding: utf-8 -*-
"""Xuất ảnh PNG màn tổng kết (headless) cho một dãy lựa chọn - dùng để demo 2 cách chơi.

  python tools/render_summary.py khach_hang_noi_gian "0,0,0" out_a.png
"""
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pygame  # noqa: E402
from game.app import Game  # noqa: E402
from game.library import Library  # noqa: E402
from game.save_api import MemoryBackend, SaveAPI  # noqa: E402


def play_to_end(game, sid, picks):
    game.library.refresh()
    game.start_scenario(sid)
    it = iter(picks)
    for _ in range(500):
        if game.engine.is_end:
            break
        if game.engine.node["type"] == "choice":
            game._pick(next(it))
        else:
            game.engine.advance()
            game._after_move()
    game.state = "end"


def render(sid, picks, out):
    g = Game(library=Library(user_backend=MemoryBackend()), api=SaveAPI(MemoryBackend()))
    play_to_end(g, sid, picks)
    g.tick(0.016)
    pygame.image.save(g.screen, out)
    return g.engine.node["grade"], dict(g.engine.stats)


if __name__ == "__main__":
    sid, picks, out = sys.argv[1], [int(x) for x in sys.argv[2].split(",")], sys.argv[3]
    print(render(sid, picks, out))
