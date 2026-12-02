# -*- coding: utf-8 -*-
"""Chặn điểm giả ở POST /me/runs: kịch bản phải có trên máy chủ, hạng phải đạt được, chỉ số không vượt trần.

Trần tính tự động từ chính kịch bản (game/ceiling.py), nên chỉnh điểm trong JSON thì trần tự cập nhật.
Lưu ý giới hạn: điểm vẫn do game gửi lên, nên người cố tình vẫn có thể gửi đúng chỉ số của một đường đi hợp lệ;
cách này chỉ chặn các giá trị mà kịch bản không thể tạo ra.
"""
from fastapi import HTTPException

from game.ceiling import run_problem

from .routers.scenarios import get_scenario


def check_run(db, body):
    try:
        scn = get_scenario(body.scenario_id, db)
    except HTTPException:
        raise HTTPException(status_code=404, detail="Không có kịch bản '%s' trên máy chủ" % body.scenario_id)
    problem = run_problem(scn, body.ending, {"empathy": body.empathy, "professionalism": body.professionalism,
                                             "trust": body.trust})
    if problem:
        raise HTTPException(status_code=problem[0], detail=problem[1])
