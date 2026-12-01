# -*- coding: utf-8 -*-
"""Cấu hình đọc từ biến môi trường (xem .env.example). Khi chạy máy, tự đọc file .env ở thư mục gốc."""
import os


def _load_dotenv():
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
    try:
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))   # biến đã có sẵn thì giữ nguyên
    except OSError:
        pass


_load_dotenv()


def _split(v):
    return [x.strip() for x in v.split(",") if x.strip()]


class Settings:
    def __init__(self):
        self.app_name = "Game 8 API"
        self.version = "0.2.0"
        # Các origin được phép gọi API từ trình duyệt (trang game trên GitHub Pages, localhost khi dev).
        self.allowed_origins = _split(os.environ.get(
            "ALLOWED_ORIGINS",
            "https://2433510075-tech.github.io,http://localhost:8000,http://127.0.0.1:8000"))
        self.database_url = os.environ.get("DATABASE_URL", "")      # trống = SQLite game8.db
        self.jwt_secret = os.environ.get("JWT_SECRET", "")          # dùng ở mục 4


def get_settings():
    return Settings()
