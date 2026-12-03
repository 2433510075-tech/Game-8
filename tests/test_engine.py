# -*- coding: utf-8 -*-
"""Chạy: python tests/test_engine.py  (không cần pygame)"""
import copy
import glob
import itertools
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from game import analysis, radar, scenario, validator  # noqa: E402
from game.engine import StoryEngine  # noqa: E402
from game.library import Library  # noqa: E402
from game.save_api import FileBackend, MemoryBackend, SaveAPI  # noqa: E402

FILES = sorted(glob.glob(os.path.join(ROOT, "scenarios", "0*.json")))


def load(name):
    return scenario.load_file(os.path.join(ROOT, "scenarios", name))


def play(scn, picks):
    e = StoryEngine(scn)
    it = iter(picks)
    for _ in range(1000):
        if e.is_end:
            return e
        if e.node["type"] == "choice":
            e.choose(next(it))
        else:
            e.advance()
    raise AssertionError("Không kết thúc")


def all_plays(scn):
    """Chơi thử mọi tổ hợp lựa chọn bằng engine thật (đối chiếu với trình mô phỏng của validator)."""
    counts = {}

    def rec(e_snap, depth=0):
        e = StoryEngine(scn)
        e.restore(e_snap)
        while not e.is_end and e.node["type"] != "choice":
            e.advance()
        if e.is_end:
            counts[e.node["grade"]] = counts.get(e.node["grade"], 0) + 1
            return
        for i in range(len(e.node["options"])):
            e2 = StoryEngine(scn)
            e2.restore(e.snapshot())
            e2.choose(i)
            if e2.is_end:
                counts[e2.node["grade"]] = counts.get(e2.node["grade"], 0) + 1
            else:
                rec(e2.snapshot(), depth + 1)

    rec(StoryEngine(scn).snapshot())
    return counts


def test_all_scenarios_valid():
    assert len(FILES) >= 4
    for f in FILES:
        rep = validator.validate(scenario.load_file(f))
        assert rep.ok, "%s: %s" % (f, rep.format())
        grades = rep.info["grades"]
        assert len(grades) >= 2, "%s: cần >= 2 kết cục" % f
        assert set(grades) == {"A", "B", "C", "D"}, "%s: thiếu hạng %s" % (f, set("ABCD") - set(grades))
    print("OK %d tuyến hợp lệ, mỗi tuyến đủ kết cục A-D" % len(FILES))


def test_validator_matches_engine():
    for f in FILES:
        scn = scenario.load_file(f)
        want = validator.validate(scn).info["grades"]
        got = all_plays(scn)
        assert want == got, "%s: validator %s != engine %s" % (f, want, got)
    print("OK mô phỏng của validator khớp engine thật trên cả %d tuyến" % len(FILES))


def test_validator_catches_errors():
    raw = json.load(open(FILES[2], encoding="utf-8"))

    def run(mutate):
        d = copy.deepcopy(raw)
        mutate(d)
        return validator.validate(scenario.from_dict(d))

    def by_id(d, nid):
        return next(n for n in d["nodes"] if n["id"] == nid)

    # trỏ tới node không tồn tại
    rep = run(lambda d: by_id(d, "c1")["options"][0].__setitem__("next", "khong_co"))
    assert not rep.ok and any("không tồn tại" in e for e in rep.errors)
    # node chết: thoại không có next
    rep = run(lambda d: by_id(d, "sys").__setitem__("next", None))
    assert not rep.ok and any("node chết" in e or "không có 'next'" in e for e in rep.errors)
    # node mồ côi (không tới được)
    def orphan(d):
        d["nodes"].insert(1, {"id": "mo_coi", "type": "line", "scene": "office", "time": "09:00",
                              "chars": {}, "speaker": None, "text": "x", "mood": "neutral", "next": "end_a",
                              "effects": {}, "flags": {}})
    rep = run(orphan)
    assert not rep.ok and any("mo_coi" in e and "không thể tới được" in e for e in rep.errors)
    # vòng lặp không lối thoát
    def loop(d):
        by_id(d, "sys")["next"] = "start"
        for o in by_id(d, "c1")["options"]:
            o["next"] = "start"
    rep = run(loop)
    assert not rep.ok
    # chỉ số lạ, grade sai, một kết cục duy nhất
    rep = run(lambda d: by_id(d, "c1")["options"][0]["effects"].__setitem__("charisma", 5))
    assert not rep.ok and any("charisma" in e for e in rep.errors)
    rep = run(lambda d: by_id(d, "end_a").__setitem__("grade", "Z"))
    assert not rep.ok
    print("OK validator bắt được: tham chiếu hỏng, node chết, node mồ côi, vòng lặp, chỉ số lạ, grade sai")


def test_branching_consequences():
    scn = load("03_khach_hang_noi_gian.json")
    best = play(scn, (1, 0, 1))
    worst = play(scn, (2, 2, 2))
    assert best.node["grade"] == "A" and worst.node["grade"] == "D"
    assert best.stats != worst.stats
    assert all(0 <= v <= 100 for v in best.stats.values()) and all(0 <= v <= 100 for v in worst.stats.values())
    assert best.flags["honest_plan"] and worst.flags["hid"]
    print("OK hai cách chơi cho hai kết quả khác nhau (A và D)")


def test_save_load_midway():
    scn = load("01_ngay_dau_di_lam.json")
    for backend in (MemoryBackend(), FileBackend(tempfile.mkdtemp())):
        api = SaveAPI(backend)
        e = StoryEngine(scn)
        made = 0
        while made < 2:
            if e.node["type"] == "choice":
                e.choose(0)
                made += 1
            else:
                e.advance()
        api.save("auto", e.snapshot())          # lưu giữa chừng
        e2 = StoryEngine(scn)
        e2.restore(api.load("auto"))            # tải lại
        assert (e2.node_id, e2.stats, e2.flags) == (e.node_id, e.stats, e.flags)
        assert len(e2.history) == len(e.history) == 2
        for eng in (e, e2):                     # tiếp tục chơi giống hệt
            while not eng.is_end:
                if eng.node["type"] == "choice":
                    eng.choose(0)
                else:
                    eng.advance()
        assert e.node["grade"] == e2.node["grade"] and e.stats == e2.stats and e.flags == e2.flags
        assert [h["choice"] for h in e.history] == [h["choice"] for h in e2.history]
    # bản lưu của kịch bản khác / hỏng / phiên bản cũ đều bị từ chối, không sập
    other = StoryEngine(load("02_cong_lao_bi_nhan_ho.json"))
    snap = other.snapshot()
    for bad in (snap, {"version": 1, "node_id": "start"}, {"version": 2, "scenario_id": scn["id"], "node_id": "zzz"}, None):
        try:
            StoryEngine(scn).restore(bad)
        except ValueError:
            pass
        else:
            raise AssertionError("Phải từ chối bản lưu sai")
    b = MemoryBackend()
    b.write("auto", "{không phải json")
    assert SaveAPI(b).load("auto") is None
    print("OK lưu giữa chừng và tiếp tục (memory + file); bản lưu sai bị từ chối")


def test_analysis_and_radar():
    scn = load("03_khach_hang_noi_gian.json")
    a = analysis.analyze(play(scn, (1, 0, 1)).stats, scn["stats"], play(scn, (1, 0, 1)).history)
    b = analysis.analyze(play(scn, (2, 2, 2)).stats, scn["stats"], play(scn, (2, 2, 2)).history)
    assert a["overall"] > b["overall"] and a["paragraphs"] != b["paragraphs"]
    assert b["worst"] is not None and a["best"] is not None
    big = radar.area(radar.polygon([100, 100, 100], 0, 0, 100))
    assert abs(radar.area(radar.polygon([50, 50, 50], 0, 0, 100)) - big / 4) < 1e-6
    assert radar.area(radar.polygon([0, 0, 0], 0, 0, 100)) == 0
    print("OK điểm 3 chỉ số, nhận xét và hình học radar")


def test_library():
    tmp = MemoryBackend()
    lib = Library(user_backend=tmp)
    ids = {x["id"] for x in lib.list()}
    assert {"ngay_dau_di_lam", "cong_lao_bi_nhan_ho", "khach_hang_noi_gian", "viec_giao_cuoi_tuan"} <= ids
    text = open(os.path.join(ROOT, "scenarios", "examples", "demo_them_moi.json"), encoding="utf-8").read()
    rep, scn = lib.add(text)
    assert rep.ok and scn and scn["id"] == "xin_nghi_phep"
    assert "xin_nghi_phep" in {x["id"] for x in lib.list()}
    assert play(lib.get("xin_nghi_phep"), (0, 0)).node["grade"] == "A"       # chơi ngay
    rep2, _ = lib.add(text)
    assert not rep2.ok                                                         # trùng id
    bad = json.loads(text)
    bad["id"] = "hong"
    bad["nodes"][0]["next"] = "khong_co"
    rep3, s3 = lib.add(json.dumps(bad))
    assert not rep3.ok and s3 is None and "hong" not in {x["id"] for x in lib.list()}
    rep4, _ = lib.add("{không phải json")
    assert not rep4.ok
    assert lib.remove("xin_nghi_phep") and not lib.remove("khach_hang_noi_gian")
    print("OK thư viện: thêm hợp lệ -> chơi ngay; trùng id/JSON hỏng/kịch bản lỗi bị từ chối; xóa")


if __name__ == "__main__":
    test_all_scenarios_valid()
    test_validator_matches_engine()
    test_validator_catches_errors()
    test_branching_consequences()
    test_save_load_midway()
    test_analysis_and_radar()
    test_library()
    print("TẤT CẢ TEST ĐẠT")
