# -*- coding: utf-8 -*-
"""Mục 8: ghi điểm theo tài khoản đăng nhập và bảng xếp hạng.

- POST /api/me/runs      (cần đăng nhập) ghi kết quả một lượt chơi; điểm do SERVER tính = trung bình 3 chỉ số (0-100).
- GET  /api/me/runs      (cần đăng nhập) lịch sử các lượt của mình.
- GET  /api/me/stats     (cần đăng nhập) hồ sơ + thống kê cá nhân: số lượt, điểm cao/trung bình, kết cục A-D, từng tình huống.
- GET  /api/leaderboard  (công khai) không lọc = bảng tổng (cộng điểm tốt nhất của từng tình huống); lọc bằng ?scenario_id= = bảng của tình huống đó.
Bảng runs dùng player_id dạng "u:<id>" cho người đã đăng nhập; lượt ẩn danh (/players/{pid}/runs) KHÔNG vào bảng xếp hạng.
"""
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from game.scoring import compute_score, rank_users

from ..auth import get_current_user
from ..db import get_db
from ..run_guard import check_run
from ..models import Run, User
from .players import RunIn
from .scenarios import endings_of

router = APIRouter(tags=["leaderboard"])


def _pid(user):
    return "u:%d" % user.id


def _score(r):
    return compute_score(r.empathy, r.professionalism, r.trust)


def _best_per_user(db, scenario_id=None):
    """Trả về (rows, users). rows đã xếp hạng theo game.scoring.rank_users:
    điểm cao trước; bằng điểm thì ít lượt chơi hơn trên; vẫn bằng thì ai đạt trước trên.
    Không lọc scenario_id = bảng tổng (cộng điểm tốt nhất của từng tình huống).
    Chỉ tính tài khoản còn hoạt động (người bị khóa không nằm trên bảng)."""
    q = select(Run).where(Run.player_id.like("u:%"))
    if scenario_id:
        q = q.where(Run.scenario_id == scenario_id)
    runs = []
    for r in db.scalars(q.order_by(Run.id)):
        try:
            uid = int(r.player_id[2:])
        except ValueError:
            continue
        runs.append(SimpleNamespace(id=r.id, user_id=uid, scenario_id=r.scenario_id, empathy=r.empathy,
                                    professionalism=r.professionalism, trust=r.trust, run=r))
    ranked = rank_users(runs, scenario_id)
    ids = [x["user_id"] for x in ranked]
    users = {u.id: u for u in db.scalars(select(User).where(User.id.in_(ids or [0])))}
    rows = [x for x in ranked if x["user_id"] in users and users[x["user_id"]].is_active]
    return rows, users


def _run_out(r):
    return {"id": r.id, "scenario_id": r.scenario_id, "ending": r.ending, "empathy": r.empathy,
            "professionalism": r.professionalism, "trust": r.trust, "score": _score(r),
            "created_at": r.created_at.isoformat()}


@router.post("/me/runs", status_code=201)
def add_my_run(body: RunIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_run(db, body)
    # Chặn điểm giả: kịch bản phải có thật (có sẵn hoặc admin thêm) và hạng phải nằm trong các kết cục của nó.
    ends = endings_of(db, body.scenario_id)
    if ends is None:
        raise HTTPException(status_code=404, detail="Không có kịch bản '%s' trên máy chủ" % body.scenario_id)
    if body.ending not in ends:
        raise HTTPException(status_code=422, detail="Kịch bản '%s' không có kết cục '%s'" % (body.scenario_id, body.ending))
    row = Run(player_id=_pid(user), scenario_id=body.scenario_id, ending=body.ending,
              empathy=body.empathy, professionalism=body.professionalism, trust=body.trust,
              created_at=datetime.now(timezone.utc))
    db.add(row)
    db.commit()
    rows, _ = _best_per_user(db, body.scenario_id)
    rank = next((i + 1 for i, x in enumerate(rows) if x["user_id"] == user.id), None)
    mine = next((x for x in rows if x["user_id"] == user.id), None)
    return {"id": row.id, "score": _score(row), "rank": rank, "total_players": len(rows),
            "personal_best": mine is not None and mine["best"][body.scenario_id].id == row.id}


@router.get("/me/runs")
def list_my_runs(limit: int = Query(20, ge=1, le=100), user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    rows = db.scalars(select(Run).where(Run.player_id == _pid(user)).order_by(Run.id.desc()).limit(limit)).all()
    return {"items": [_run_out(r) for r in rows]}


@router.get("/me/stats")
def my_stats(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    runs = db.scalars(select(Run).where(Run.player_id == _pid(user)).order_by(Run.id)).all()
    endings = {g: 0 for g in "ABCD"}
    per = {}
    for r in runs:
        endings[r.ending] = endings.get(r.ending, 0) + 1
        sc = _score(r)
        cur = per.get(r.scenario_id)
        if cur is None:
            per[r.scenario_id] = {"scenario_id": r.scenario_id, "runs": 1, "best_score": sc, "best_ending": r.ending}
        else:
            cur["runs"] += 1
            if sc > cur["best_score"]:
                cur["best_score"], cur["best_ending"] = sc, r.ending
    scores = [_score(r) for r in runs]
    rows, _ = _best_per_user(db)
    rank = next((i + 1 for i, x in enumerate(rows) if x["user_id"] == user.id), None)
    total_score = round(sum(v["best_score"] for v in per.values()), 1)
    return {"username": user.username, "role": user.role, "total_score": total_score,
            "joined_at": user.created_at.isoformat() if user.created_at else None,
            "total_runs": len(runs), "best_score": max(scores) if scores else 0,
            "avg_score": round(sum(scores) / len(scores), 1) if scores else 0.0,
            "rank": rank, "total_players": len(rows), "endings": endings,
            "scenarios": sorted(per.values(), key=lambda x: x["scenario_id"])}


@router.get("/leaderboard")
def leaderboard(scenario_id: Optional[str] = Query(None, max_length=64), limit: int = Query(10, ge=1, le=100),
                db: Session = Depends(get_db)):
    rows, users = _best_per_user(db, scenario_id)
    items = []
    for i, x in enumerate(rows[:limit]):
        one = next(iter(x["best"].values())).run if scenario_id else None     # bảng theo tình huống: lượt tốt nhất
        last = max((b.run for b in x["best"].values()), key=lambda r: r.id)  # lượt đạt kết quả hiện tại
        items.append({"rank": i + 1, "username": users[x["user_id"]].username, "score": x["score"],
                      "ending": one.ending if one else None, "scenario_id": scenario_id,
                      "scenarios_played": len(x["best"]), "runs": x["runs"],
                      "created_at": last.created_at.isoformat()})
    return {"scenario_id": scenario_id, "total_players": len(rows), "items": items}
