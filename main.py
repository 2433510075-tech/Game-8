# -*- coding: utf-8 -*-
"""Điểm vào của game (pygbag yêu cầu file tên main.py ở thư mục gốc)."""
import asyncio
import os

os.environ.setdefault("PYGAME_BLEND_ALPHA_SDL2", "1")  # tránh lỗi vẽ khối đặc trên một số bản pygame-ce

from game.app import Game


async def main():
    await Game().run()


asyncio.run(main())
