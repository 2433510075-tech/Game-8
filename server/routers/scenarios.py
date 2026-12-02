# -*- coding: utf-8 -*-
"""Mục 10: kịch bản trên server.

Công khai (game đọc, không cần đăng nhập):
  GET /api/scenarios[?full=true]   danh sách: kịch bản có sẵn (bundled) + kịch bản admin thêm (db)
                                   full=true: mỗi kịch bản db kèm "data" (JSON đầy đủ) để game nạp một lần
  GET /api/scenarios/{id}          một kịch bản

Chỉ admin (401 chưa đăng nhập, 403 không phải admin):
  GET    /api/admin/scenarios      danh sách kèm ngày sửa và số cảnh báo
  POST   /api/admin/scenarios      thêm (body = JSON kịch bản)       -> 201
  PUT    /api/admin/scenarios/{id} sửa (id trong body phải trùng URL)
  DELETE /api/admin/scenarios/{id} xóa

Kịch bản có sẵn trong scenarios/*.json chỉ đọc (sửa/xóa -> 409). Mọi kịch bản ghi vào DB đều qua
validator của game (cú pháp, node chết, mô phỏng mọi đường đi); không qua -> 422 kèm danh sách lỗi.
"""
import json
from datetime import datetime, timezone

from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from game import scenario as scn_mod
from game import validator
from game.library import ID_RE, Library
from game.save_api import MemoryBackend

from ..auth import require_admin
from ..db import get_db
from ..models import ScenarioRow, User

router = APIRouter(prefix="/scenarios", tags=["scenarios"])
admin_router = APIRouter(prefix="/admin/scenarios", tags=["scenarios-admin"],
                         dependencies=[Depends(require_admin)])

MAX_BYTES = 500_000      # kịch bản dài nhất hiện có chỉ vài chục KB


def _bundled_load():
    """{id: (scn, report)} của kịch bản có sẵn; không đụng thư mục scenarios/user của máy chơi."""
    lib = Library(user_backend=MemoryBackend())
    out = {}
    for it in lib.list():
        out[it["id"]] = (lib.get(it["id"]), lib._cache[it["id"]][2])
    return out


_BUNDLED = None


def _bundled():
    """Kịch bản có sẵn là file tĩnh nên chỉ đọc và mô phỏng một lần cho tới khi server khởi động lại."""
    global _BUNDLED
    if _BUNDLED is None:
        _BUNDLED = _bundled_load()
    return _BUNDLED


def _check(raw):
    """Chuẩn hóa + kiểm tra một kịch bản (dict). Trả về (scn hoặc None, report)."""
    rep = validator.Report()
    if not isinstance(raw, dict):
        rep.err("Kịch bản phải là một object JSON")
        return None, rep
    try:
        scn = scn_mod.from_dict(raw)
        rep = validator.validate(scn)
    except (ValueError, KeyError, TypeError, AttributeError) as e:
        rep.err("Cấu trúc kịch bản không đúng (%s)" % type(e).__name__)
        return None, rep
    sid = scn.get("id")
    if not isinstance(sid, str) or not ID_RE.match(sid):
        rep.err("'id' chỉ gồm chữ thường không dấu, số, gạch dưới (2-60 ký tự)")
    return (scn if rep.ok else None), rep


def endings_of(db, sid):
    """Tập hạng (A-D) mà kịch bản `sid` thật sự đạt được, tính cả kịch bản admin trong DB.
    Trả về None nếu không có kịch bản đó hoặc dữ liệu trong DB bị hỏng. Dùng để chặn điểm giả ở /me/runs."""
    b = _bundled().get(sid)
    if b:
        return set(b[1].info.get("grades", {}))
    row = db.get(ScenarioRow, sid)
    if row is None:
        return None
    try:
        scn, rep = _check(json.loads(row.data))
    except ValueError:
        return None
    if scn is None:
        return None
    return set(rep.info.get("grades", {}))


_CHECK_CACHE = {}


def _check_cached(data):
    """Như _check(json.loads(data)) nhưng nhớ kết quả theo đúng nội dung JSON, nên sửa kịch bản thì tự tính lại."""
    hit = _CHECK_CACHE.get(data)
    if hit is None:
        hit = _check(json.loads(data))
        if len(_CHECK_CACHE) >= 64:
            _CHECK_CACHE.clear()
        _CHECK_CACHE[data] = hit
    return hit


def _fail(rep):
    return HTTPException(status_code=422, detail={
        "message": "Kịch bản chưa hợp lệ", "errors": rep.errors, "warnings": rep.warnings})


def _item(scn, rep, source, row=None, with_data=False):
    d = {"id": scn["id"], "title": scn.get("title", scn["id"]), "summary": scn.get("summary", ""),
         "source": source, "endings": sorted(rep.info.get("grades", {})), "paths": rep.info.get("paths", 0)}
    if row is not None:
        d["updated_at"] = row.updated_at.isoformat() if row.updated_at else None
        d["warnings"] = len(rep.warnings)
        if with_data:
            d["data"] = json.loads(row.data)
    return d


def _db_items(db, with_data=False, skip=()):
    out = []
    for row in db.scalars(select(ScenarioRow).order_by(ScenarioRow.id)).all():
        if row.id in skip:
            continue
        try:
            scn, rep = _check_cached(row.data)
        except ValueError:
            continue
        if scn is None:        # dữ liệu hỏng trong DB: không đưa cho người chơi
            continue
        out.append(_item(scn, rep, "db", row, with_data))
    return out


# ------------------------------------------------------------------ công khai
@router.get("")
def list_scenarios(full: bool = False, db: Session = Depends(get_db)):
    bundled = _bundled()
    items = [_item(s, r, "bundled") for s, r in bundled.values()]
    items += _db_items(db, with_data=full, skip=set(bundled))
    return {"items": items}


@router.get("/{sid}")
def get_scenario(sid: str, db: Session = Depends(get_db)):
    b = _bundled().get(sid)
    if b:
        return b[0]
    row = db.get(ScenarioRow, sid)
    if row is not None:
        try:
            scn, _ = _check_cached(row.data)
        except ValueError:
            scn = None
        if scn is not None:
            return scn
    raise HTTPException(status_code=404, detail="Không có kịch bản '%s'" % sid)


# --------------------------------------------------------------------- admin
@admin_router.get("")
def admin_list(db: Session = Depends(get_db)):
    bundled = _bundled()
    items = [_item(s, r, "bundled") for s, r in bundled.values()]
    items += _db_items(db, skip=set(bundled))
    # kịch bản trong DB nhưng hỏng (không qua validator) vẫn hiện để admin sửa/xóa
    ok = {i["id"] for i in items}
    for row in db.scalars(select(ScenarioRow).order_by(ScenarioRow.id)).all():
        if row.id not in ok and row.id not in bundled:
            items.append({"id": row.id, "title": row.title, "summary": "", "source": "db", "endings": [],
                          "paths": 0, "updated_at": row.updated_at.isoformat() if row.updated_at else None,
                          "warnings": 0, "broken": True})
    return {"items": items}


@admin_router.get("/{sid}")
def admin_get(sid: str, db: Session = Depends(get_db)):
    """Trả JSON gốc (dạng admin đã nhập) để nạp lại vào ô soạn thảo."""
    b = _bundled().get(sid)
    if b:
        return scn_mod.raw_of(b[0])
    row = db.get(ScenarioRow, sid)
    if row is None:
        raise HTTPException(status_code=404, detail="Không có kịch bản '%s'" % sid)
    return json.loads(row.data)


def _too_big(raw):
    return len(json.dumps(raw, ensure_ascii=False)) > MAX_BYTES


@admin_router.post("", status_code=201)
def admin_create(raw: dict = Body(...), admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if _too_big(raw):
        raise HTTPException(status_code=413, detail="Kịch bản quá lớn (tối đa 500 KB)")
    scn, rep = _check(raw)
    if scn is None:
        raise _fail(rep)
    sid = scn["id"]
    if sid in _bundled() or db.get(ScenarioRow, sid) is not None:
        raise HTTPException(status_code=409, detail="Đã có kịch bản id '%s'. Dùng Sửa để cập nhật." % sid)
    now = datetime.now(timezone.utc)
    row = ScenarioRow(id=sid, title=str(scn.get("title", sid))[:200], data=json.dumps(raw, ensure_ascii=False),
                      created_by=admin.id, created_at=now, updated_at=now)
    db.add(row)
    db.commit()
    return _item(scn, rep, "db", row)


@admin_router.put("/{sid}")
def admin_update(sid: str, raw: dict = Body(...), db: Session = Depends(get_db)):
    if sid in _bundled():
        raise HTTPException(status_code=409, detail="Kịch bản có sẵn của game, chỉ đọc. Hãy lưu thành id mới.")
    row = db.get(ScenarioRow, sid)
    if row is None:
        raise HTTPException(status_code=404, detail="Không có kịch bản '%s'" % sid)
    if _too_big(raw):
        raise HTTPException(status_code=413, detail="Kịch bản quá lớn (tối đa 500 KB)")
    scn, rep = _check(raw)
    if scn is None:
        raise _fail(rep)
    if scn["id"] != sid:
        raise HTTPException(status_code=422, detail="id trong kịch bản ('%s') phải trùng id trên đường dẫn ('%s')"
                            % (scn["id"], sid))
    row.title = str(scn.get("title", sid))[:200]
    row.data = json.dumps(raw, ensure_ascii=False)
    row.updated_at = datetime.now(timezone.utc)
    db.commit()
    return _item(scn, rep, "db", row)


@admin_router.delete("/{sid}", status_code=204)
def admin_delete(sid: str, db: Session = Depends(get_db)):
    if sid in _bundled():
        raise HTTPException(status_code=409, detail="Kịch bản có sẵn của game, không xóa được")
    row = db.get(ScenarioRow, sid)
    if row is None:
        raise HTTPException(status_code=404, detail="Không có kịch bản '%s'" % sid)
    db.delete(row)
    db.commit()
