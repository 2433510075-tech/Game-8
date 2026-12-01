# -*- coding: utf-8 -*-
"""Cấu hình đọc từ biến môi trường (xem .env.example)."""
import os


def _split(v):
    return [x.strip() for x in v.split(",") if x.strip()]


class Settings:
    def __init__(self):
        self.app_name = "Game 8 API"
        self.version = "0.1.0"
        # Các origin được phép gọi API từ trình duyệt (trang game trên GitHub Pages, localhost khi dev).
        self.allowed_origins = _split(os.environ.get(
            "ALLOWED_ORIGINS",
            "https://2433510075-tech.github.io,http://localhost:8000,http://127.0.0.1:8000"))
        self.database_url = os.environ.get("DATABASE_URL", "")      # dùng ở mục 3
        self.jwt_secret = os.environ.get("JWT_SECRET", "")          # dùng ở mục 4


def get_settings():
    return Settings()
