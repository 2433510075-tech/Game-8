# -*- coding: utf-8 -*-
"""Điểm vào FastAPI.  Chạy:  uvicorn server.main:app --reload --port 8001
Tài liệu API tự sinh: /docs"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .routers import health, scenarios


def create_app():
    s = get_settings()
    app = FastAPI(title=s.app_name, version=s.version)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=s.allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(health.router, prefix="/api")
    app.include_router(scenarios.router, prefix="/api")
    return app


app = create_app()
