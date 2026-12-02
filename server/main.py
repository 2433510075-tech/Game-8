# -*- coding: utf-8 -*-
"""Điểm vào FastAPI.  Chạy:  uvicorn server.main:app --reload --port 8001
Tài liệu API tự sinh: /docs"""
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError

from .config import get_settings
from .db import init_db
from .routers import admin, analytics, auth, events, health, leaderboard, me, players, scenarios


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
    app.include_router(scenarios.admin_router, prefix="/api")
    app.include_router(players.router, prefix="/api")
    app.include_router(auth.router, prefix="/api")
    app.include_router(admin.router, prefix="/api")
    app.include_router(me.router, prefix="/api")
    app.include_router(leaderboard.router, prefix="/api")
    app.include_router(events.router, prefix="/api")
    app.include_router(analytics.router, prefix="/api")

    @app.exception_handler(OperationalError)
    async def db_down(request: Request, exc: OperationalError):
        return JSONResponse(status_code=503, content={"detail": "Không kết nối được database"})

    try:
        init_db()
    except Exception as e:   # DB chưa sẵn sàng thì API vẫn lên; /api/health sẽ báo db=error
        print("Không khởi tạo được DB:", type(e).__name__)
    return app


app = create_app()
