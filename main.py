# -*- coding: utf-8 -*-
# /// script
# dependencies = [
#     "pygame-ce",
# ]
# ///
"""Điểm vào của game (pygbag yêu cầu file tên main.py ở thư mục gốc)."""
import asyncio
import os

# Đặt biến môi trường TRƯỚC khi import pygame (pygame đọc biến này lúc nạp module).
os.environ.setdefault("PYGAME_BLEND_ALPHA_SDL2", "1")  # tránh lỗi vẽ khối đặc trên một số bản pygame-ce

import pygame  # noqa: F401  (pygbag chỉ quét main.py để biết cần nạp thư viện nào)

from game.app import Game


async def main():
    await Game().run()


asyncio.run(main())
