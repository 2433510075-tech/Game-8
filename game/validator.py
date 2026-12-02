# -*- coding: utf-8 -*-
"""Kiểm tra kịch bản (Task 2 + Task 3): cú pháp, tham chiếu, node chết, mô phỏng mọi đường đi.

validate(scn) nhận kịch bản đã qua scenario.from_dict / load_file, trả về Report:
  .errors   - lỗi chặn (kịch bản không được dùng)
  .warnings - cảnh báo (vẫn chạy được)
  .info     - {'grades': {A: số đường}, 'paths': tổng số đường đi, 'nodes': ...}
"""
import re

from . import scenario

SCENES = ("lobby", "office", "pantry", "meeting", "title")
MOODS = ("neutral", "smile", "angry", "worried")
POSITIONS = ("left", "center", "right")
GRADES = ("A", "B", "C", "D")
OPS = (">=", "<=", ">", "<", "==")
MAX_TEXT = 200          # dài hơn dễ tràn khung hiển thị
MAX_OPTIONS = 4        # phím 1-4
MAX_STATES = 200000    # trần số trạng thái khi mô phỏng
NODE_ID_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,64}$")   # khớp ID_PATTERN của server/routers/events.py


class Report:
    def __init__(self):
        self.errors, self.warnings, self.info = [], [], {}

    @property
    def ok(self):
        return not self.errors

    def err(self, msg):
        self.errors.append(msg)

    def warn(self, msg):
        self.warnings.append(msg)

    def format(self):
        lines = ["LỖI: " + e for e in self.errors] + ["CẢNH BÁO: " + w for w in self.warnings]
        g = self.info.get("grades")
        if g:
            lines.append("Kết cục đạt được: " + ", ".join("%s=%d đường" % kv for kv in sorted(g.items())))
        return "\n".join(lines) if lines else "OK"


def _cond_ok(cond, stats, flags):
    for name, want in cond.get("flags", {}).items():
        if bool(flags.get(name, False)) != bool(want):
            return False
    for name, (op, val) in cond.get("stats", {}).items():
        a = stats[name]
        if not ((op == ">=" and a >= val) or (op == "<=" and a <= val) or (op == ">" and a > val)
                or (op == "<" and a < val) or (op == "==" and a == val)):
            return False
    return True


def _check_cond(rep, where, cond, stat_keys):
    if not isinstance(cond, dict):
        rep.err("%s: điều kiện phải là object" % where)
        return False
    ok = True
    for k in cond:
        if k not in ("flags", "stats"):
            rep.err("%s: điều kiện chỉ nhận 'flags' và 'stats', thấy '%s'" % (where, k))
            ok = False
    for name, v in cond.get("flags", {}).items():
        if not isinstance(v, bool):
            rep.err("%s: flag '%s' phải là true/false" % (where, name))
            ok = False
    for name, v in cond.get("stats", {}).items():
        if name not in stat_keys:
            rep.err("%s: chỉ số '%s' không tồn tại" % (where, name))
            ok = False
        elif not (isinstance(v, (list, tuple)) and len(v) == 2 and v[0] in OPS
                  and isinstance(v[1], (int, float)) and not isinstance(v[1], bool)):
            rep.err("%s: điều kiện chỉ số '%s' phải là [toán tử, số], toán tử trong %s" % (where, name, OPS))
            ok = False
    return ok


def _check_effects(rep, where, effects, stat_keys):
    if not isinstance(effects, dict):
        rep.err("%s: effects phải là object" % where)
        return
    for k, v in effects.items():
        if k not in stat_keys:
            rep.err("%s: effects có chỉ số lạ '%s'" % (where, k))
        elif not isinstance(v, int) or isinstance(v, bool):
            rep.err("%s: effects['%s'] phải là số nguyên" % (where, k))
        elif abs(v) > 30:
            rep.warn("%s: effects['%s']=%d quá lớn (>30)" % (where, k, v))


def _check_flags(rep, where, flags):
    if not isinstance(flags, dict):
        rep.err("%s: flags phải là object" % where)
        return
    for k, v in flags.items():
        if not isinstance(v, bool):
            rep.err("%s: flag '%s' phải là true/false" % (where, k))


def _next_ids(n):
    t = n["type"]
    if t == "line":
        return [n.get("next")] if n.get("next") else []
    if t == "choice":
        return [o.get("next") for o in n.get("options", []) if isinstance(o, dict)]
    if t == "branch":
        return [r.get("to") for r in n.get("rules", []) if isinstance(r, dict)] + [n.get("default")]
    return []


def validate(scn):
    rep = Report()
    nodes = scn.get("nodes") or {}
    stats = scn.get("stats") or {}
    chars = scn.get("characters") or {}

    # --- cấp kịch bản ---
    for key in ("id", "title", "start"):
        if not scn.get(key):
            rep.err("Thiếu trường '%s'" % key)
    if not isinstance(stats, dict) or not stats:
        rep.err("'stats' phải là object có ít nhất một chỉ số")
        stats = {}
    if not isinstance(scn.get("stat_start"), int):
        rep.err("'stat_start' phải là số nguyên")
    for cid, c in chars.items():
        if not c.get("name"):
            rep.err("Nhân vật '%s' thiếu 'name'" % cid)
        col = c.get("color")
        if not (isinstance(col, (tuple, list)) and len(col) == 3 and all(0 <= x <= 255 for x in col)):
            rep.err("Nhân vật '%s': color phải là [R, G, B] trong 0..255" % cid)
    if not nodes:
        rep.err("Kịch bản không có node nào")
        return rep
    if scn.get("start") not in nodes:
        rep.err("Node bắt đầu '%s' không tồn tại" % scn.get("start"))
    if len(scn.get("node_order", [])) != len(nodes):
        rep.err("Có id node bị trùng")
    for nid in nodes:
        if not isinstance(nid, str) or not NODE_ID_RE.match(nid):
            rep.err("id node '%s' không hợp lệ: chỉ dùng chữ không dấu, số và _ . : - (tối đa 64 ký tự, không dấu cách)" % nid)

    stat_keys = set(stats)

    # --- từng node ---
    for nid, n in nodes.items():
        t = n.get("type")
        if t not in scenario.NODE_TYPES:
            rep.err("node '%s': type '%s' không hợp lệ (line/choice/branch/end)" % (nid, t))
            continue
        if t != "branch":
            sc = n.get("scene")
            if sc is not None and sc not in SCENES:
                rep.warn("node '%s': cảnh '%s' lạ (dùng %s), sẽ vẽ nền mặc định" % (nid, sc, "/".join(SCENES)))
            for cid, pos in (n.get("chars") or {}).items():
                if cid not in chars:
                    rep.err("node '%s': nhân vật '%s' chưa khai báo" % (nid, cid))
                if pos not in POSITIONS:
                    rep.err("node '%s': vị trí '%s' không hợp lệ (left/center/right)" % (nid, pos))
        if t == "line":
            text = n.get("text")
            if not isinstance(text, str) or not text.strip():
                rep.err("node '%s': thiếu 'text'" % nid)
            elif len(text) > 3 * MAX_TEXT:
                rep.warn("node '%s': thoại %d ký tự, quá dài cho hộp thoại" % (nid, len(text)))
            sp = n.get("speaker")
            if sp not in (None, scenario.PLAYER_ID) and sp not in chars:
                rep.err("node '%s': người nói '%s' chưa khai báo" % (nid, sp))
            if n.get("mood", "neutral") not in MOODS:
                rep.warn("node '%s': mood '%s' lạ (dùng %s)" % (nid, n.get("mood"), "/".join(MOODS)))
            if not n.get("next"):
                rep.err("node '%s': node thoại không có 'next' (node chết)" % nid)
            _check_effects(rep, "node '%s'" % nid, n.get("effects", {}), stat_keys)
            _check_flags(rep, "node '%s'" % nid, n.get("flags", {}))
        elif t == "choice":
            opts = n.get("options")
            if not n.get("prompt"):
                rep.warn("node '%s': thiếu 'prompt'" % nid)
            if not isinstance(opts, list) or len(opts) < 2:
                rep.err("node '%s': lựa chọn cần ít nhất 2 phương án" % nid)
                opts = []
            elif len(opts) > MAX_OPTIONS:
                rep.err("node '%s': tối đa %d phương án" % (nid, MAX_OPTIONS))
            for i, o in enumerate(opts, 1):
                where = "node '%s', lựa chọn %d" % (nid, i)
                if not isinstance(o, dict):
                    rep.err("%s: phải là object" % where)
                    continue
                txt = o.get("text")
                if not isinstance(txt, str) or not txt.strip():
                    rep.err("%s: thiếu 'text'" % where)
                elif len(txt) > MAX_TEXT:
                    rep.warn("%s: text dài %d ký tự (> %d) có thể tràn khung hiển thị" % (where, len(txt), MAX_TEXT))
                if not o.get("feedback"):
                    rep.warn("%s: thiếu 'feedback' (màn tổng kết sẽ trống)" % where)
                if not o.get("next"):
                    rep.err("%s: thiếu 'next'" % where)
                _check_effects(rep, where, o.get("effects", {}), stat_keys)
                _check_flags(rep, where, o.get("flags", {}))
        elif t == "branch":
            rules = n.get("rules")
            if not isinstance(rules, list):
                rep.err("node '%s': 'rules' phải là danh sách" % nid)
                rules = []
            for i, r in enumerate(rules, 1):
                if not isinstance(r, dict) or "if" not in r or "to" not in r:
                    rep.err("node '%s', rule %d: cần có 'if' và 'to'" % (nid, i))
                else:
                    _check_cond(rep, "node '%s', rule %d" % (nid, i), r["if"], stat_keys)
            if not n.get("default"):
                rep.err("node '%s': branch thiếu 'default'" % nid)
        elif t == "end":
            if n.get("grade") not in GRADES:
                rep.err("node '%s': grade phải là một trong %s" % (nid, "/".join(GRADES)))
            if not n.get("title"):
                rep.err("node '%s': kết thúc thiếu 'title'" % nid)
            if not n.get("summary"):
                rep.warn("node '%s': kết thúc thiếu 'summary'" % nid)

    # --- tham chiếu ---
    for nid, n in nodes.items():
        if n.get("type") not in scenario.NODE_TYPES:
            continue
        for tgt in _next_ids(n):
            if tgt and tgt not in nodes:
                rep.err("node '%s': trỏ tới '%s' không tồn tại" % (nid, tgt))
    if rep.errors:
        return rep     # đồ thị hỏng thì không phân tích tiếp

    # --- node chết: không tới được từ start / không dẫn tới kết thúc nào ---
    start = scn["start"]
    seen, stack = set(), [start]
    while stack:
        i = stack.pop()
        if i in seen:
            continue
        seen.add(i)
        stack += [t for t in _next_ids(nodes[i]) if t]
    for nid in scn["node_order"]:
        if nid not in seen:
            rep.err("node '%s' không thể tới được từ node bắt đầu (node chết)" % nid)
    rev = {}
    for nid, n in nodes.items():
        for t in _next_ids(n):
            if t:
                rev.setdefault(t, set()).add(nid)
    alive = {nid for nid, n in nodes.items() if n["type"] == "end"}
    stack = list(alive)
    while stack:
        i = stack.pop()
        for p in rev.get(i, ()):
            if p not in alive:
                alive.add(p)
                stack.append(p)
    for nid in scn["node_order"]:
        if nid in seen and nid not in alive:
            rep.err("node '%s' không dẫn được tới kết thúc nào (ngõ cụt / vòng lặp)" % nid)
    if rep.errors:
        return rep

    # --- mô phỏng mọi đường đi ---
    _simulate(scn, rep)
    rep.info["nodes"] = len(nodes)
    return rep


def _simulate(scn, rep):
    nodes = scn["nodes"]
    keys = list(scn["stats"])
    start_stats = tuple(scn["stat_start"] for _ in keys)
    memo = {}
    on_stack = set()
    rule_hits = set()
    state_count = [0]
    cycle_found = [False]

    def settle(nid, st, fl):
        """Đi qua các node branch (giống engine), áp hiệu ứng node đích."""
        guard = 0
        while nodes[nid]["type"] == "branch":
            guard += 1
            if guard > 50:
                return None, st, fl
            n = nodes[nid]
            target = n["default"]
            sd = dict(zip(keys, st))
            for i, r in enumerate(n["rules"]):
                if _cond_ok(r["if"], sd, fl):
                    rule_hits.add((nid, i))
                    target = r["to"]
                    break
            nid = target
            st, fl = enter(nid, st, fl)
        return nid, st, fl

    def enter(nid, st, fl):
        n = nodes[nid]
        if n["type"] == "line":
            sd = dict(zip(keys, st))
            for k, v in (n.get("effects") or {}).items():
                sd[k] = max(0, min(100, sd[k] + v))
            fl = dict(fl)
            fl.update(n.get("flags") or {})
            return tuple(sd[k] for k in keys), fl
        return st, fl

    def walk(nid, st, fl):
        """Trả về Counter {grade: số đường đi}."""
        nid, st, fl = settle(nid, st, fl)
        if nid is None:
            cycle_found[0] = True
            return {}
        key = (nid, st, frozenset(k for k, v in fl.items() if v))
        if key in memo:
            return memo[key]
        if key in on_stack:
            cycle_found[0] = True
            return {}
        state_count[0] += 1
        if state_count[0] > MAX_STATES:
            raise OverflowError
        on_stack.add(key)
        n = nodes[nid]
        res = {}
        if n["type"] == "end":
            res = {n["grade"]: 1}
        elif n["type"] == "line":
            st2, fl2 = enter(n["next"], st, fl)
            res = walk(n["next"], st2, fl2)
        else:
            for o in n["options"]:
                sd = dict(zip(keys, st))
                for k, v in (o.get("effects") or {}).items():
                    sd[k] = max(0, min(100, sd[k] + v))
                fl2 = dict(fl)
                fl2.update(o.get("flags") or {})
                st2 = tuple(sd[k] for k in keys)
                st3, fl3 = enter(o["next"], st2, fl2)
                for g, c in walk(o["next"], st3, fl3).items():
                    res[g] = res.get(g, 0) + c
        on_stack.discard(key)
        memo[key] = res
        return res

    start = scn["start"]
    st0, fl0 = enter(start, start_stats, {})
    try:
        grades = walk(start, st0, fl0)
    except (OverflowError, RecursionError):
        rep.warn("Kịch bản quá lớn để mô phỏng hết các đường đi")
        return
    if cycle_found[0]:
        rep.err("Có vòng lặp: người chơi có thể quay lại node đã đi qua mà không thoát được")
    rep.info["grades"] = grades
    rep.info["paths"] = sum(grades.values())
    if len(grades) < 2:
        rep.err("Mỗi tuyến cần ít nhất 2 kết cục khác nhau, hiện đạt được %d" % len(grades))
    for g in GRADES:
        if g not in grades:
            rep.warn("Không có đường chơi nào đạt kết cục hạng %s" % g)
    for nid, n in nodes.items():
        if n["type"] == "branch":
            for i in range(len(n["rules"])):
                if (nid, i) not in rule_hits:
                    rep.warn("node '%s': rule %d không bao giờ được kích hoạt" % (nid, i + 1))
