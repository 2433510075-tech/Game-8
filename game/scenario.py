# -*- coding: utf-8 -*-
"""Nạp kịch bản JSON thành dữ liệu dùng được cho engine.

Định dạng file kịch bản (JSON):
{
  "id": "khach_hang_noi_gian", "title": "...", "summary": "...",
  "player": "Minh",
  "stats": {"empathy": "Đồng cảm", "professionalism": "Chuyên nghiệp", "trust": "Tin tưởng"},
  "stat_start": 50,
  "characters": {"lan": {"name": "Chị Lan", "role": "...", "color": [214, 102, 120]}},
  "start": "start",
  "nodes": [
    {"id": "start", "type": "line", "scene": "office", "time": "09:00", "chars": {"lan": "center"},
     "speaker": "lan", "text": "...", "mood": "smile", "next": "c1", "effects": {}, "flags": {}},
    {"id": "c1", "type": "choice", "prompt": "...", "options": [
        {"text": "...", "effects": {"trust": 5}, "flags": {"polite": true}, "feedback": "...", "next": "r1"}]},
    {"id": "r1", "type": "branch", "rules": [{"if": {"flags": {"polite": true},
        "stats": {"trust": [">=", 60]}}, "to": "a"}], "default": "b"},
    {"id": "end_a", "type": "end", "title": "...", "grade": "A", "summary": "..."}
  ]
}
"""
import json
import os

DEFAULT_STATS = {
    "empathy": "Đồng cảm",
    "professionalism": "Chuyên nghiệp",
    "trust": "Tin tưởng",
}
STAT_START = 50
PLAYER_ID = "minh"
NODE_TYPES = ("line", "choice", "branch", "end")


def _fix_color(c):
    return tuple(int(x) for x in c)


def from_dict(data):
    """Chuẩn hóa dict (đọc từ JSON) -> kịch bản với 'nodes' là dict {id: node}."""
    scn = dict(data)
    scn.setdefault("player", "Minh")
    scn.setdefault("stats", dict(DEFAULT_STATS))
    scn.setdefault("stat_start", STAT_START)
    scn["characters"] = {
        cid: dict(c, color=_fix_color(c.get("color", (120, 120, 120))))
        for cid, c in (data.get("characters") or {}).items()
    }
    nodes = {}
    for n in data.get("nodes", []):
        nodes[n["id"]] = n
    scn["nodes"] = nodes
    scn["node_order"] = [n["id"] for n in data.get("nodes", [])]
    return scn


def loads(text):
    return from_dict(json.loads(text))


def load_file(path):
    with open(path, "r", encoding="utf-8") as f:
        return loads(f.read())


def dumps(scn_raw, indent=1):
    return json.dumps(scn_raw, ensure_ascii=False, indent=indent)


def raw_of(scn):
    """Đưa kịch bản đã chuẩn hóa về dạng JSON-được (để lưu lại)."""
    out = {k: v for k, v in scn.items() if k not in ("nodes", "node_order")}
    out["characters"] = {c: dict(v, color=list(v["color"])) for c, v in scn["characters"].items()}
    out["nodes"] = [scn["nodes"][i] for i in scn["node_order"]]
    return out


def base_dir():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
