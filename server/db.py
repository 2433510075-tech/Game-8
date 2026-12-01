# -*- coding: utf-8 -*-
"""Kết nối database.

DATABASE_URL để trống  -> SQLite file game8.db (chạy máy, test)
DATABASE_URL = postgresql://...  -> PostgreSQL (Supabase, dùng chuỗi Session pooler)
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import get_settings


class Base(DeclarativeBase):
    pass


def normalize_url(url):
    if not url:
        return "sqlite:///game8.db"
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg2://" + url[len("postgresql://"):]
    return url


def make_engine(url):
    url = normalize_url(url)
    if url.startswith("sqlite"):
        return create_engine(url, connect_args={"check_same_thread": False})
    # pool nhỏ vì Supabase gói free giới hạn số kết nối; pre_ping tự nối lại khi server ngủ dậy
    return create_engine(url, pool_size=3, max_overflow=2, pool_pre_ping=True, pool_recycle=300)


engine = make_engine(get_settings().database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def init_db():
    """Tạo bảng nếu chưa có."""
    from . import models  # noqa: F401  (đăng ký bảng vào Base)
    Base.metadata.create_all(engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
