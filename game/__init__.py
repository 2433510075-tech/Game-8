# -*- coding: utf-8 -*-
import os

# Một số bản pygame-ce (nhất là trên Mac) vẽ sai ảnh nửa trong suốt: chữ và nút bo góc
# bị tô thành khối đặc ở hai đầu. Dùng cách pha trộn alpha chuẩn của SDL để tránh lỗi này.
# Phải đặt trước khi import pygame.
os.environ.setdefault("PYGAME_BLEND_ALPHA_SDL2", "1")
