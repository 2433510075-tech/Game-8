# -*- coding: utf-8 -*-
"""Mục 8: ghi điểm theo tài khoản đăng nhập và bảng xếp hạng.

- POST /api/me/runs      (cần đăng nhập) ghi kết quả một lượt chơi; điểm do SERVER tính từ ending + 3 chỉ số.
- GET  /api/me/runs      (cần đăng nhập) lịch sử các lượt của mình.
- GET  /api/me/stats     (cần đăng nhập) hồ sơ + thống kê cá nhân: số lượt, điểm cao/trung bình, kết cục A-D, từng tình huống.
- GET  /api/leaderboard  (công khai) mỗi người một dòng = lượt điểm cao nhất; lọc theo tình huống bằng ?scenario_id=.
Bảng runs dùng player_id dạng "u:<id>" cho người đã đăng nhập; lượt ẩn danh (/players/{pid}/runs) KHÔNG vào bảng xếp hạng.
"""
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from game.scoring import compute_score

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
    return compute_score(r.ending, r.empathy, r.professionalism, r.trust)


def _best_per_user(db, scenario_id=None):
    """Trả về list (user_id, run_tốt_nhất, số_lượt), đã sắp xếp: điểm cao trước, bằng điểm thì ai đạt sớm hơn xếp trên.
    Chỉ tính tài khoản còn hoạt động (người bị khóa không nằm trên bảng)."""
    q = select(Run).where(Run.player_id.like("u:%"))
    if scenario_id:
        q = q.where(Run.scenario_id == scenario_id)
    best, count = {}, {}
    for r in db.scalars(q.order_by(Run.id)):
        try:
            uid = int(r.player_id[2:])
        except ValueError:
            continue
        count[uid] = count.get(uid, 0) + 1
        if uid not in best or _score(r) > _score(best[uid]):   # bằng điểm thì giữ lượt cũ hơn
            best[uid] = r
    users = {u.id: u for u in db.scalars(select(User).where(User.id.in_(list(best) or [0])))}
    rows = [(uid, r, count[uid]) for uid, r in best.items() if uid in users and users[uid].is_active]
    rows.sort(key=lambda x: (-_score(x[1]), x[1].id))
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
    rank = next((i + 1 for i, (uid, _r, _c) in enumerate(rows) if uid == user.id), None)
    best = max((x for x in rows if x[0] == user.id), key=lambda x: _score(x[1]), default=None)
    return {"id": row.id, "score": _score(row), "rank": rank, "total_players": len(rows),
            "personal_best": best is not None and best[1].id == row.id}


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
    rank = next((i + 1 for i, (uid, _r, _c) in enumerate(rows) if uid == user.id), None)
    return {"username": user.username, "role": user.role,
            "joined_at": user.created_at.isoformat() if user.created_at else None,
            "total_runs": len(runs), "best_score": max(scores) if scores else 0,
            "avg_score": round(sum(scores) / len(scores), 1) if scores else 0.0,
            "rank": rank, "total_players": len(rows), "endings": endings,
            "scenarios": sorted(per.values(), key=lambda x: x["scenario_id"])}


@router.get("/leaderboard")
def leaderboard(scenario_id: Optional[str] = Query(None, max_length=64), limit: int = Query(10, ge=1, le=100),
                db: Session = Depends(get_db)):
    rows, users = _best_per_user(db, scenario_id)
    items = [{"rank": i + 1, "username": users[uid].username, "score": _score(r), "ending": r.ending,
              "scenario_id": r.scenario_id, "runs": n, "created_at": r.created_at.isoformat()}
             for i, (uid, r, n) in enumerate(rows[:limit])]
    return {"scenario_id": scenario_id, "total_players": len(rows), "items": items}
