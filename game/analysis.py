# -*- coding: utf-8 -*-
"""Phân tích sau màn (Task 4): mức độ từng chỉ số, nhận xét, lựa chọn đáng học nhất.

Ba chỉ số chuẩn: empathy (đồng cảm), professionalism (chuyên nghiệp), trust (tin tưởng).
Kịch bản có thể ghi đè lời nhận xét bằng khóa "analysis": {"comments": {chỉ_số: {high, mid, low}}}.
"""

HIGH, MID = 70, 45   # >= HIGH: cao, >= MID: trung bình, còn lại: thấp

DEFAULT_COMMENTS = {
    "empathy": {
        "high": "Bạn lắng nghe và để ý đến cảm xúc của người đối diện, nên lời nói của bạn giúp họ thấy được tôn trọng.",
        "mid": "Bạn có quan tâm đến người khác nhưng đôi lúc ưu tiên việc của mình hơn cảm xúc của họ. Hãy thử gọi tên cảm xúc của đối phương trước khi đưa giải pháp.",
        "low": "Bạn dễ bỏ qua cảm xúc của người đối diện nên lời nói có thể gây tổn thương hoặc tạo khoảng cách. Hãy thừa nhận cảm xúc của họ trước khi nói ý mình.",
    },
    "professionalism": {
        "high": "Bạn giao tiếp rõ ràng, đúng việc và đúng chỗ: hỏi lại yêu cầu, báo vấn đề sớm, giữ chừng mực nơi công sở.",
        "mid": "Tác phong khá ổn nhưng còn vài chỗ thiếu chủ động hoặc chưa rõ ràng. Hãy luôn nêu sự việc, đề xuất và mốc thời gian.",
        "low": "Một số lựa chọn thiếu chuyên nghiệp: né tránh, đổ lỗi hoặc che giấu vấn đề. Hãy báo thẳng, đúng người, kèm hướng xử lý.",
    },
    "trust": {
        "high": "Người khác tin bạn: bạn trung thực, giữ lời và nhất quán giữa lời nói với việc làm.",
        "mid": "Độ tin cậy ở mức trung bình. Giữ những lời hứa nhỏ và nói rõ khi gặp khó sẽ giúp tăng thêm.",
        "low": "Niềm tin đã bị tổn hại. Trung thực về vấn đề và làm đúng điều đã hứa là cách phục hồi nhanh nhất.",
    },
}

LEVEL_NAME = {"high": "Cao", "mid": "Trung bình", "low": "Thấp"}


def level(v):
    return "high" if v >= HIGH else "mid" if v >= MID else "low"


def _comment(key, lv, custom):
    src = (custom or {}).get(key) or DEFAULT_COMMENTS.get(key)
    if src:
        return src[lv]
    return {"high": "Chỉ số này ở mức cao, bạn đã xử lý tốt.",
            "mid": "Chỉ số này ở mức trung bình, còn chỗ để cải thiện.",
            "low": "Chỉ số này còn thấp, hãy xem lại các lựa chọn bị trừ điểm."}[lv]


def _short(text, n=80):
    text = " ".join(text.split())
    return text if len(text) <= n else text[:n - 1].rstrip() + "…"


def analyze(stats, labels, history, custom_comments=None):
    """Trả về dict: levels, overall, strongest, weakest, best, worst, comments, paragraphs.

    stats: {khóa: điểm}; labels: {khóa: nhãn}; history: danh sách lượt chọn của engine.
    """
    keys = list(labels)
    levels = {k: level(stats[k]) for k in keys}
    overall = round(sum(stats[k] for k in keys) / len(keys))
    strongest = max(keys, key=lambda k: stats[k])
    weakest = min(keys, key=lambda k: stats[k])
    scored = [(sum(h["deltas"].values()), h) for h in history if h.get("deltas") is not None]
    best = max(scored, key=lambda x: x[0])[1] if scored and max(scored, key=lambda x: x[0])[0] > 0 else None
    worst = min(scored, key=lambda x: x[0])[1] if scored and min(scored, key=lambda x: x[0])[0] < 0 else None
    paras = []
    head = "Điểm trung bình %d/100." % overall
    if stats[strongest] != stats[weakest]:
        head += " Mạnh nhất: %s (%d). Cần cải thiện: %s (%d)." % (
            labels[strongest], stats[strongest], labels[weakest], stats[weakest])
    paras.append(head)
    for k in keys:
        paras.append("%s - %s: %s" % (labels[k], LEVEL_NAME[levels[k]], _comment(k, levels[k], custom_comments)))
    if worst:
        loss = ", ".join("%s %+d" % (labels[k], d) for k, d in worst["deltas"].items() if d)
        paras.append("Lựa chọn tốn điểm nhất: %s (%s). %s" % (_short(worst["choice"]), loss, worst["feedback"]))
    if best and (not worst or best is not worst):
        gain = ", ".join("%s %+d" % (labels[k], d) for k, d in best["deltas"].items() if d)
        paras.append("Lựa chọn đáng giữ lại: %s (%s)." % (_short(best["choice"]), gain))
    comments = {k: _comment(k, levels[k], custom_comments) for k in keys}
    return {"levels": levels, "overall": overall, "strongest": strongest, "weakest": weakest,
            "best": best, "worst": worst, "comments": comments, "paragraphs": paras}
