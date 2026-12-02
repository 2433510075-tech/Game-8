# -*- coding: utf-8 -*-
"""Công thức điểm và xếp hạng. Thuần Python; server và game dùng chung để hai bên luôn khớp nhau.

- Điểm một lượt = trung bình 3 chỉ số (empathy, professionalism, trust), thang 0-100, làm tròn 1 chữ số.
  Hạng A-D không cộng thêm vào điểm (hạng đã do chỉ số quyết định).
- Bảng theo tình huống: mỗi người một dòng = lượt có điểm cao nhất trong tình huống đó.
- Bảng tổng: mỗi người lấy điểm tốt nhất của TỪNG tình huống rồi cộng lại (4 tình huống thì tối đa 400).
- Bằng điểm: ít lượt chơi hơn xếp trên; vẫn bằng thì ai đạt kết quả đó trước xếp trên.
"""

MAX_SCORE = 100


def stat_sum(r):
    return int(r.empathy) + int(r.professionalism) + int(r.trust)


def to_score(total):
    """Tổng 3 chỉ số (hoặc tổng nhiều tình huống) -> điểm 0-100 cho mỗi tình huống."""
    return round(total / 3.0, 1)


def compute_score(empathy, professionalism, trust):
    return to_score(int(empathy) + int(professionalism) + int(trust))


def rank_users(runs, scenario_id=None):
    """runs: các đối tượng có id, user_id, scenario_id, empathy, professionalism, trust, đưa vào theo id tăng dần.
    Trả về list dict đã xếp hạng: user_id, total, score, runs, reached, best ({scenario_id: lượt tốt nhất})."""
    per = {}
    for r in runs:
        if scenario_id and r.scenario_id != scenario_id:
            continue
        u = per.setdefault(r.user_id, {"runs": 0, "best": {}})
        u["runs"] += 1
        cur = u["best"].get(r.scenario_id)
        if cur is None or stat_sum(r) > stat_sum(cur):      # bằng điểm thì giữ lượt cũ hơn
            u["best"][r.scenario_id] = r
    rows = []
    for uid, u in per.items():
        total = sum(stat_sum(b) for b in u["best"].values())
        rows.append({"user_id": uid, "total": total, "score": to_score(total), "runs": u["runs"],
                     "reached": max(b.id for b in u["best"].values()), "best": u["best"]})
    rows.sort(key=lambda x: (-x["total"], x["runs"], x["reached"]))
    return rows
