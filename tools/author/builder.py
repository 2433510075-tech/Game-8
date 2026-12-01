# -*- coding: utf-8 -*-
"""Trình dựng kịch bản: viết tuyến bằng Python gọn, xuất ra JSON chuẩn của game.

    r = Route("id", "Tiêu đề", "Tóm tắt", {"lan": {"name": ..., "role": ..., "color": [r, g, b]}})
    r.S("office", "09:00", {"lan": "center"})      # đặt cảnh/giờ/nhân vật (mang theo các node sau)
    r.L("lan", "Lời thoại", "smile", id="start")    # line; speaker None = lời dẫn
    r.CH("Câu hỏi", [r.O("Lựa chọn", {"trust": 5}, {"flag": True}, "Phản hồi", "id_tiếp")], id="c1")
    r.BR([({"flags": {...}, "stats": {"trust": [">=", 60]}}, "id_đích")], "id_mặc_định", id="b1")
    r.END("Tên kết cục", "A", "Tóm tắt", id="end_a")
    save(r.build("start"), "scenarios/xx.json")
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from game.scenario import DEFAULT_STATS, STAT_START  # noqa: E402


class Route:
    def __init__(self, rid, title, summary, characters, player="Minh"):
        self.meta = {"id": rid, "title": title, "summary": summary, "player": player,
                     "stats": dict(DEFAULT_STATS), "stat_start": STAT_START,
                     "characters": characters}
        self.nodes = []
        self.ctx = {"scene": "office", "time": "09:00", "chars": {}}

    # --- ngữ cảnh ---
    def S(self, scene=None, time=None, chars=None):
        if scene is not None:
            self.ctx["scene"] = scene
        if time is not None:
            self.ctx["time"] = time
        if chars is not None:
            self.ctx["chars"] = dict(chars)

    def _base(self, kind, **kw):
        n = {"id": kw.pop("id", None), "type": kind, "scene": self.ctx["scene"],
             "time": self.ctx["time"], "chars": dict(self.ctx["chars"])}
        n.update(kw)
        self.nodes.append(n)
        return n

    # --- node ---
    def L(self, speaker, text, mood="neutral", id=None, next=None, effects=None, flags=None):
        return self._base("line", id=id, speaker=speaker, text=text, mood=mood, next=next,
                          effects=effects or {}, flags=flags or {})

    def CH(self, prompt, options, id=None):
        return self._base("choice", id=id, prompt=prompt, options=options)

    @staticmethod
    def O(text, effects=None, flags=None, feedback="", next=None):
        return {"text": text, "effects": effects or {}, "flags": flags or {},
                "feedback": feedback, "next": next}

    def BR(self, rules, default, id=None):
        return self._base("branch", id=id, rules=[{"if": c, "to": t} for c, t in rules], default=default)

    def END(self, title, grade, summary, id=None):
        return self._base("end", id=id, title=title, grade=grade, summary=summary)

    # --- xuất ---
    def build(self, start="start"):
        nodes = self.nodes
        for i, n in enumerate(nodes):
            if not n["id"]:
                n["id"] = "n%d" % i
        for i, n in enumerate(nodes):
            if n["type"] == "line" and not n.get("next"):
                n["next"] = nodes[i + 1]["id"] if i + 1 < len(nodes) else None
        if self.nodes and self.nodes[-1]["type"] != "end":
            raise ValueError("Node cuối của tuyến phải là kết thúc (END)")
        data = dict(self.meta)
        data["start"] = start
        data["nodes"] = nodes
        return data


ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def save(data, path):
    if not os.path.isabs(path):
        path = os.path.join(ROOT, path)   # đường dẫn tương đối tính từ thư mục gốc dự án
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")
