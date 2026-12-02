# -*- coding: utf-8 -*-
"""Test trần chỉ số. Chạy: python tests/test_ceiling.py"""
import glob
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from game import scenario  # noqa: E402
from game.ceiling import exceeds, stat_ceiling  # noqa: E402
from game.engine import StoryEngine  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def tiny(effects_a, effects_b, start=50):
    return scenario.from_dict({
        "id": "t", "title": "T", "start": "c", "stat_start": start,
        "stats": {"empathy": "E", "professionalism": "P", "trust": "T"},
        "nodes": [
            {"id": "c", "type": "choice", "prompt": "?", "options": [
                {"text": "a", "effects": effects_a, "feedback": "f", "next": "ea"},
                {"text": "b", "effects": effects_b, "feedback": "f", "next": "eb"}]},
            {"id": "ea", "type": "end", "grade": "A", "title": "A", "summary": "s"},
            {"id": "eb", "type": "end", "grade": "D", "title": "D", "summary": "s"}]})


def engine_max(scn):
    """Duyệt đầy đủ bằng engine thật (DFS có nhớ trạng thái) để đối chiếu với stat_ceiling."""
    best, seen = {}, set()
    eng0 = StoryEngine(scn)
    stack = [eng0.snapshot()]
    while stack:
        snap = stack.pop()
        key = (snap["node_id"], tuple(sorted(snap["stats"].items())),
               frozenset(k for k, v in snap["flags"].items() if v))
        if key in seen:
            continue
        seen.add(key)
        eng = StoryEngine(scn)
        eng.restore(snap)
        if eng.is_end:
            cur = best.setdefault(eng.node["grade"], dict(eng.stats))
            for k, v in eng.stats.items():
                cur[k] = max(cur[k], v)
        elif eng.node["type"] == "line":
            eng.advance()
            stack.append(eng.snapshot())
        else:
            for i in range(len(eng.node["options"])):
                e2 = StoryEngine(scn)
                e2.restore(snap)
                e2.choose(i)
                stack.append(e2.snapshot())
    return best


def main():
    # 1) kịch bản nhỏ: trần đúng, kẹp ở 100, hạng không có thì vắng mặt
    c = stat_ceiling(tiny({"empathy": 20}, {"trust": 70}))
    assert c["A"] == {"empathy": 70, "professionalism": 50, "trust": 50}, c
    assert c["D"] == {"empathy": 50, "professionalism": 50, "trust": 100}, c
    assert "B" not in c and "C" not in c
    print("OK trần: kịch bản nhỏ, kẹp 100, hạng vắng mặt")

    # 2) exceeds
    assert exceeds(c, "A", {"empathy": 70, "professionalism": 50, "trust": 50}) == []
    assert exceeds(c, "A", {"empathy": 71, "professionalism": 50, "trust": 50}) == ["empathy"]
    assert exceeds(c, "A", {"empathy": 100, "professionalism": 100, "trust": 100}) == ["empathy", "professionalism", "trust"]
    assert exceeds(c, "B", {"empathy": 0, "professionalism": 0, "trust": 0}) != []
    print("OK trần: exceeds")

    # 3) trần tự cập nhật khi sửa điểm trong kịch bản (không ghi cứng)
    assert stat_ceiling(tiny({"empathy": 40}, {}))["A"]["empathy"] == 90
    assert stat_ceiling(tiny({"empathy": 90}, {}))["A"]["empathy"] == 100
    print("OK trần: tự cập nhật theo kịch bản")

    # 4) kịch bản thật: khớp với duyệt đầy đủ bằng engine thật; mọi đường chơi đều nằm dưới trần
    files = sorted(glob.glob(os.path.join(ROOT, "scenarios", "*.json")))
    assert files
    for p in files:
        scn = scenario.load_file(p)
        want = engine_max(scn)
        got = stat_ceiling(scn)
        assert got == want, (os.path.basename(p), got, want)
        print("OK trần: %s  %s" % (os.path.basename(p), {g: tuple(v.values()) for g, v in sorted(got.items())}))
    print("OK tất cả test_ceiling")


if __name__ == "__main__":
    main()
