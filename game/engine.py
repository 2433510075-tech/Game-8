# -*- coding: utf-8 -*-
"""Engine hội thoại phân nhánh (Task 3).

Kịch bản là đồ thị node: line (thoại) -> choice (lựa chọn) -> branch (rẽ nhánh tự động) -> end.
Engine giữ trạng thái nhân vật (chỉ số, cờ, lịch sử lựa chọn) và cho phép lưu/tải giữa chừng.
Thuần Python, không phụ thuộc pygame.
"""
import copy

SNAPSHOT_VERSION = 2

OPS = {
    ">=": lambda a, b: a >= b,
    "<=": lambda a, b: a <= b,
    ">": lambda a, b: a > b,
    "<": lambda a, b: a < b,
    "==": lambda a, b: a == b,
}


def clamp(v, lo=0, hi=100):
    return max(lo, min(hi, v))


class DeadNodeError(RuntimeError):
    """Engine gặp node không có lối đi tiếp (kịch bản chưa qua validator)."""


class StoryEngine:
    def __init__(self, scn):
        self.scn = scn
        self.nodes = scn["nodes"]
        self.start_id = scn["start"]
        self.stat_keys = list(scn["stats"])
        self.new_game()

    # ------------------------------------------------------------------ state
    def new_game(self):
        self.stats = {k: self.scn["stat_start"] for k in self.stat_keys}
        self.flags = {}
        self.history = []          # [{prompt, choice, feedback, deltas}]
        self.node_id = self.start_id
        self._enter(self.node_id)
        self._settle()

    @property
    def node(self):
        return self.nodes[self.node_id]

    @property
    def is_end(self):
        return self.node["type"] == "end"

    # ------------------------------------------------------------ conditions
    def cond_ok(self, cond):
        for name, want in cond.get("flags", {}).items():
            if bool(self.flags.get(name, False)) != bool(want):
                return False
        for name, (op, val) in cond.get("stats", {}).items():
            if not OPS[op](self.stats[name], val):
                return False
        return True

    # ----------------------------------------------------------- transitions
    def _apply(self, effects, flags):
        deltas = {}
        for k, v in (effects or {}).items():
            before = self.stats[k]
            self.stats[k] = clamp(before + v)
            deltas[k] = self.stats[k] - before
        for k, v in (flags or {}).items():
            self.flags[k] = v
        return deltas

    def _enter(self, node_id):
        """Áp effects/flags của node thoại mỗi khi bước vào."""
        n = self.nodes[node_id]
        if n["type"] == "line":
            self._apply(n.get("effects"), n.get("flags"))

    def _goto(self, node_id):
        if node_id not in self.nodes:
            raise DeadNodeError("Node '%s' không tồn tại" % node_id)
        self.node_id = node_id
        self._enter(node_id)
        self._settle()

    def _settle(self):
        """Tự đi qua các node branch cho tới khi gặp node hiển thị được."""
        guard = 0
        while self.node["type"] == "branch":
            guard += 1
            if guard > 50:
                raise DeadNodeError("Vòng lặp branch tại '%s'" % self.node_id)
            n = self.node
            target = n["default"]
            for rule in n["rules"]:
                if self.cond_ok(rule["if"]):
                    target = rule["to"]
                    break
            if target not in self.nodes:
                raise DeadNodeError("Branch '%s' trỏ tới node không tồn tại '%s'" % (n["id"], target))
            self.node_id = target
            self._enter(target)

    # --------------------------------------------------------------- actions
    def advance(self):
        """Đi tiếp từ node thoại."""
        n = self.node
        if n["type"] != "line":
            return
        if not n.get("next"):
            raise DeadNodeError("Node thoại '%s' không có 'next'" % n["id"])
        self._goto(n["next"])

    def choose(self, idx):
        """Chọn phương án idx. Trả về {'feedback', 'deltas'} để UI hiển thị."""
        n = self.node
        if n["type"] != "choice":
            raise DeadNodeError("Node '%s' không phải node lựa chọn" % n["id"])
        opt = n["options"][idx]
        deltas = self._apply(opt.get("effects"), opt.get("flags"))
        self.history.append({
            "prompt": n.get("prompt", ""), "choice": opt["text"],
            "feedback": opt.get("feedback", ""), "deltas": deltas,
        })
        self._goto(opt["next"])
        return {"feedback": opt.get("feedback", ""), "deltas": deltas, "choice": opt["text"]}

    # ----------------------------------------------------------------- saves
    def snapshot(self):
        """Trạng thái đầy đủ để lưu: vị trí, chỉ số, cờ, lịch sử lựa chọn."""
        return {
            "version": SNAPSHOT_VERSION,
            "scenario_id": self.scn["id"],
            "node_id": self.node_id,
            "stats": dict(self.stats),
            "flags": dict(self.flags),
            "history": copy.deepcopy(self.history),
        }

    def restore(self, data):
        if not isinstance(data, dict) or data.get("version") != SNAPSHOT_VERSION:
            raise ValueError("Dữ liệu lưu không hợp lệ hoặc từ phiên bản cũ")
        if data.get("scenario_id") != self.scn["id"]:
            raise ValueError("Dữ liệu lưu thuộc kịch bản khác")
        if data.get("node_id") not in self.nodes:
            raise ValueError("Dữ liệu lưu trỏ tới node không còn tồn tại")
        if self.nodes[data["node_id"]]["type"] == "branch":
            raise ValueError("Dữ liệu lưu không hợp lệ")
        self.stats = {k: clamp(int(data["stats"].get(k, self.scn["stat_start"]))) for k in self.stat_keys}
        self.flags = {str(k): bool(v) for k, v in dict(data.get("flags", {})).items()}
        self.history = copy.deepcopy(data.get("history", []))
        self.node_id = data["node_id"]
