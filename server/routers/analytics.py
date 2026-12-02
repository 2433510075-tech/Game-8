# -*- coding: utf-8 -*-
"""Mục 9 (phần đọc): thống kê cho trang quản trị. Chỉ admin (401 nếu chưa đăng nhập, 403 nếu là player).

GET /api/admin/analytics?days=30&scenario_id=...
  totals    : lượt chơi, lượt hoàn thành, tỉ lệ hoàn thành, số lựa chọn, số người chơi khác nhau
  endings   : tỉ lệ kết cục A-D (toàn bộ hoặc theo scenario_id)
  scenarios : từng kịch bản - lượt chơi, hoàn thành, phân bố A-D
  choices   : các lựa chọn phổ biến (kèm nội dung câu hỏi/phương án), mỗi phương án có số lượt và %
  daily     : lượt bắt đầu / hoàn thành theo ngày
days=0 nghĩa là toàn bộ thời gian.

Lưu ý khi đọc số: người tải lại bản lưu rồi chọn lại sẽ được đếm thêm một lần chọn.
"""
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from game import scenario as scn_mod
from game.library import Library
from game.save_api import MemoryBackend

from ..auth import require_admin
from ..db import get_db
from ..models import PlayEvent, ScenarioRow

router = APIRouter(prefix="/admin/analytics", tags=["analytics"], dependencies=[Depends(require_admin)])

GRADES = ("A", "B", "C", "D")


def _pct(part, whole):
    return round(100.0 * part / whole, 1) if whole else 0.0


def scenario_meta(db):
    """{scenario_id: {"title": ..., "nodes": {node_id: node}}} gồm kịch bản có sẵn và kịch bản trong DB."""
    meta = {}
    lib = Library(user_backend=MemoryBackend())
    for item in lib.list():
        s = lib.get(item["id"])
        if s:
            meta[item["id"]] = {"title": s.get("title", item["id"]), "nodes": s["nodes"]}
    for row in db.scalars(select(ScenarioRow)).all():
        if row.id in meta:
            continue
        try:
            s = scn_mod.loads(row.data)
            meta[row.id] = {"title": s.get("title", row.title), "nodes": s["nodes"]}
        except (ValueError, KeyError, TypeError, AttributeError):
            meta[row.id] = {"title": row.title, "nodes": {}}
    return meta


def _choice_view(sid, title, node_id, counts, nodes):
    node = nodes.get(node_id) or {}
    options = node.get("options") or []
    total = sum(counts.values())
    seen = set()
    out = []
    for i, opt in enumerate(options):
        c = counts.get(str(i), 0)
        seen.add(str(i))
        out.append({"index": i, "text": opt.get("text", ""), "count": c, "pct": _pct(c, total)})
    for k in sorted(set(counts) - seen, key=lambda x: int(x) if x.isdigit() else 0):   # phương án đã bị sửa/xóa
        out.append({"index": int(k) if k.isdigit() else -1, "text": "(phương án không còn trong kịch bản)",
                    "count": counts[k], "pct": _pct(counts[k], total)})
    return {"scenario_id": sid, "scenario_title": title, "node_id": node_id,
            "prompt": node.get("prompt", ""), "total": total, "options": out}


@router.get("")
def analytics(days: int = Query(30, ge=0, le=3650), scenario_id: Optional[str] = Query(None, max_length=64),
              limit: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    conds = []
    if days:
        conds.append(PlayEvent.created_at >= datetime.now(timezone.utc) - timedelta(days=days))
    if scenario_id:
        conds.append(PlayEvent.scenario_id == scenario_id)

    def q(*cols):
        stmt = select(*cols)
        for c in conds:
            stmt = stmt.where(c)
        return stmt

    meta = scenario_meta(db)

    # lượt bắt đầu / kết thúc theo kịch bản
    per = {}
    for sid, etype, n in db.execute(q(PlayEvent.scenario_id, PlayEvent.event_type, func.count())
                                    .group_by(PlayEvent.scenario_id, PlayEvent.event_type)).all():
        d = per.setdefault(sid, {"start": 0, "choice": 0, "ending": 0})
        d[etype] = n

    # phân bố kết cục
    grades = {}
    for sid, g, n in db.execute(q(PlayEvent.scenario_id, PlayEvent.choice_id, func.count())
                                .where(PlayEvent.event_type == "ending")
                                .group_by(PlayEvent.scenario_id, PlayEvent.choice_id)).all():
        grades.setdefault(sid, {k: 0 for k in GRADES})
        if g in GRADES:
            grades[sid][g] += n

    scenarios = []
    for sid in sorted(set(meta) | set(per), key=lambda s: (meta.get(s, {}).get("title", s))):
        d = per.get(sid, {"start": 0, "choice": 0, "ending": 0})
        g = grades.get(sid, {k: 0 for k in GRADES})
        scenarios.append({
            "scenario_id": sid, "title": meta.get(sid, {}).get("title", sid),
            "starts": d["start"], "completions": d["ending"],
            "completion_rate": min(100.0, _pct(d["ending"], d["start"])),
            "choices": d["choice"], "endings": g,
        })
    if scenario_id:
        scenarios = [s for s in scenarios if s["scenario_id"] == scenario_id]

    total_starts = sum(s["starts"] for s in scenarios)
    total_end = sum(s["completions"] for s in scenarios)
    ending_total = {k: sum(s["endings"][k] for s in scenarios) for k in GRADES}
    graded = sum(ending_total.values())
    players = db.scalar(q(func.count(func.distinct(PlayEvent.player_id)))) or 0

    # lựa chọn phổ biến
    by_node = {}
    for sid, nid, cid, n in db.execute(q(PlayEvent.scenario_id, PlayEvent.node_id, PlayEvent.choice_id, func.count())
                                       .where(PlayEvent.event_type == "choice")
                                       .group_by(PlayEvent.scenario_id, PlayEvent.node_id, PlayEvent.choice_id)).all():
        by_node.setdefault((sid, nid), {})[cid] = n
    choices = [_choice_view(sid, meta.get(sid, {}).get("title", sid), nid, counts,
                            meta.get(sid, {}).get("nodes", {}))
               for (sid, nid), counts in by_node.items()]
    choices.sort(key=lambda c: (-c["total"], c["scenario_id"], c["node_id"]))

    # theo ngày
    daily = {}
    for day, etype, n in db.execute(q(func.date(PlayEvent.created_at), PlayEvent.event_type, func.count())
                                    .where(PlayEvent.event_type.in_(("start", "ending")))
                                    .group_by(func.date(PlayEvent.created_at), PlayEvent.event_type)).all():
        d = daily.setdefault(str(day), {"date": str(day), "starts": 0, "completions": 0})
        d["starts" if etype == "start" else "completions"] += n

    return {
        "period_days": days,
        "scenario_id": scenario_id,
        "totals": {
            "starts": total_starts, "completions": total_end,
            "completion_rate": min(100.0, _pct(total_end, total_starts)),
            "choices": sum(s["choices"] for s in scenarios), "players": players,
        },
        "endings": {k: {"count": ending_total[k], "pct": _pct(ending_total[k], graded)} for k in GRADES},
        "scenarios": scenarios,
        "choices": choices[:limit],
        "daily": [daily[k] for k in sorted(daily)],
    }
