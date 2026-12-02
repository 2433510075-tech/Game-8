# -*- coding: utf-8 -*-
"""Trần chỉ số của một kịch bản (chống gian lận điểm ở /me/runs).

stat_ceiling(scn) đi qua MỌI đường đi của kịch bản (giống engine: kẹp 0-100 sau mỗi bước, branch theo
điều kiện) và trả về, cho từng kết cục, giá trị LỚN NHẤT mà mỗi chỉ số có thể đạt khi tới kết cục đó:

    {"A": {"empathy": 85, "professionalism": 90, "trust": 100}, "B": {...}, ...}

Hạng không có trong kết quả = kịch bản không có đường nào tới hạng đó. Trần tính tự động từ chính JSON nên
sửa điểm trong kịch bản thì trần tự cập nhật. Thuần Python, dùng chung được cho game và server.
Mỗi chỉ số được lấy max RIÊNG (trần chặt theo từng chỉ số, không phải theo từng đường), nên có thể hơi cao
hơn thực tế nhưng không bao giờ chặn nhầm người chơi hợp lệ.
"""
from .validator import _cond_ok

MAX_STATES = 200000


def stat_ceiling(scn):
    nodes = scn["nodes"]
    keys = list(scn["stats"])
    memo, on_stack = {}, set()
    count = [0]

    def apply(st, effects):
        if not effects:
            return st
        sd = dict(zip(keys, st))
        for k, v in effects.items():
            sd[k] = max(0, min(100, sd[k] + v))
        return tuple(sd[k] for k in keys)

    def enter(nid, st, fl):
        n = nodes[nid]
        if n["type"] == "line":
            st = apply(st, n.get("effects"))
            if n.get("flags"):
                fl = dict(fl)
                fl.update(n["flags"])
        return st, fl

    def settle(nid, st, fl):
        guard = 0
        while nodes[nid]["type"] == "branch":
            guard += 1
            if guard > 50:
                return None, st, fl
            n = nodes[nid]
            target = n["default"]
            sd = dict(zip(keys, st))
            for r in n["rules"]:
                if _cond_ok(r["if"], sd, fl):
                    target = r["to"]
                    break
            nid = target
            st, fl = enter(nid, st, fl)
        return nid, st, fl

    def merge(into, other):
        for g, vec in other.items():
            cur = into.get(g)
            into[g] = vec if cur is None else tuple(max(a, b) for a, b in zip(cur, vec))

    def walk(nid, st, fl):
        nid, st, fl = settle(nid, st, fl)
        if nid is None:
            return {}
        key = (nid, st, frozenset(k for k, v in fl.items() if v))
        if key in memo:
            return memo[key]
        if key in on_stack:
            return {}
        count[0] += 1
        if count[0] > MAX_STATES:
            raise OverflowError("Kịch bản quá lớn để tính trần chỉ số")
        on_stack.add(key)
        n = nodes[nid]
        res = {}
        if n["type"] == "end":
            res = {n["grade"]: st}
        elif n["type"] == "line":
            st2, fl2 = enter(n["next"], st, fl)
            res = dict(walk(n["next"], st2, fl2))
        else:
            for o in n["options"]:
                st2 = apply(st, o.get("effects"))
                fl2 = dict(fl)
                fl2.update(o.get("flags") or {})
                st3, fl3 = enter(o["next"], st2, fl2)
                merge(res, walk(o["next"], st3, fl3))
        on_stack.discard(key)
        memo[key] = res
        return res

    start = scn["start"]
    st0, fl0 = enter(start, tuple(scn["stat_start"] for _ in keys), {})
    out = walk(start, st0, fl0)
    return {g: dict(zip(keys, vec)) for g, vec in out.items()}


def exceeds(ceiling, ending, stats):
    """Trả về danh sách chỉ số vượt trần của kết cục `ending` (rỗng = hợp lệ).
    Hạng không tồn tại trong kịch bản: coi mọi chỉ số đều vượt (tầng gọi nên đã chặn trước bằng 422)."""
    cap = ceiling.get(ending)
    if cap is None:
        return sorted(stats)
    return [k for k, v in stats.items() if v > cap.get(k, 100)]


def run_problem(scn, ending, stats):
    """Kiểm tra một lượt chơi gửi lên. Trả về None nếu hợp lệ, hoặc (mã_http, thông_báo)."""
    ceiling = stat_ceiling(scn)
    if ending not in ceiling:
        return 422, "Kịch bản '%s' không có kết cục hạng %s" % (scn["id"], ending)
    over = exceeds(ceiling, ending, stats)
    if over:
        return 422, "Chỉ số %s vượt mức tối đa đạt được ở kết cục %s của kịch bản '%s'" % (
            ", ".join(over), ending, scn["id"])
    return None
