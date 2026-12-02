# Game Visual Novel Rèn Giao Tiếp Công Sở Với Nhánh Hậu Quả (Nhóm 10 - Game 8, Task 1-5)

Visual novel Pygame rèn kỹ năng giao tiếp công sở. 4 tuyến tình huống, mỗi tuyến có đủ kết cục A-D.

## Chạy
    pip install pygame-ce
    python main.py                      # chơi trên máy
    python tests/test_engine.py         # test (không cần pygame)
    python tools/check_scenarios.py     # kiểm tra mọi kịch bản (cú pháp, node chết, mọi đường đi)

Phím: Click/Space tiếp tục | 1-4 chọn | F5 lưu ô 1 | F9 tải ô 1 | Esc về menu | R chơi lại.
Tiến độ tự lưu (auto). Máy: thư mục saves/. Web: localStorage.

## Cấu trúc
    game/scenario.py   nạp kịch bản JSON
    game/validator.py  kiểm tra kịch bản + phát hiện node chết + mô phỏng mọi đường đi
    game/engine.py     engine hội thoại phân nhánh (đồ thị node-choice), lưu/tải trạng thái
    game/save_api.py   API lưu tiến độ (file / localStorage / memory)
    game/analytics.py  ghi sự kiện chơi (bắt đầu, lựa chọn, kết cục) và gửi lên server theo lô
    game/analysis.py   điểm empathy/professionalism/trust, nhận xét sau màn
    game/radar.py      hình học biểu đồ radar
    game/library.py    thư viện tình huống (có sẵn + người dùng thêm)
    game/app.py, ui.py giao diện pygame
    scenarios/*.json   4 tuyến; scenarios/user/ = tuyến người dùng thêm
    tools/author/      mã nguồn viết tuyến (builder.py, route2-4.py, demo.py) -> xuất JSON
    server/            backend FastAPI (config, routers)
    web/               trang quản trị admin.html + validator.js
    tools/build_web.py đóng gói pygbag -> dist/

## Theo từng task
1. Khung game: scene Pygame (nền, nhân vật, hộp thoại), API lưu tiến độ, pygbag. Demo: chạy một chương từ đầu đến cuối.
2. 4 tuyến JSON (nút thoại, hệ quả, điểm) + validator. Demo: mỗi tuyến đạt đủ A-D (`tools/check_scenarios.py`).
3. Engine đồ thị node-choice, nạp kịch bản, lưu/tải, phát hiện node chết (node mồ côi, ngõ cụt, vòng lặp, tham chiếu hỏng). Demo: lưu giữa chừng (F5) rồi tiếp tục (F9 / Tiếp tục).
4. 3 chỉ số theo từng lựa chọn, màn tổng kết có radar + nhận xét. Demo: `docs/demo_cach_choi_tot_A.png` và `docs/demo_cach_choi_te_D.png` (xuất bằng `tools/render_summary.py`).
5. Thư viện tình huống, trang quản trị, deploy web. Demo: thêm tình huống mới rồi chơi ngay (bên dưới).

## Thêm tình huống mới
Web: mở `admin.html` -> dán/tải JSON -> Kiểm tra -> Thêm vào thư viện -> mở game, tình huống xuất hiện ở "Chọn tình huống".
Web: admin đăng nhập `admin.html` > dán JSON > "Lưu lên server"; kịch bản lưu trong bảng `scenarios`, game tự lấy khi mở Thư viện (mất mạng vẫn chơi 4 tuyến có sẵn). Kịch bản có sẵn chỉ đọc.

Máy: `python tools/add_scenario.py file.json` (hoặc chép vào scenarios/user/). Mẫu: scenarios/examples/demo_them_moi.json.

## Backend (FastAPI)
    pip install -r server/requirements.txt
    uvicorn server.main:app --reload --port 8001     # tài liệu API: http://localhost:8001/docs
    python tests/test_server.py                      # cần thêm: pip install httpx
Endpoint: `GET /api/health`, `GET /api/scenarios[?full=true]`, `GET /api/scenarios/{id}`, admin: `GET/POST /api/admin/scenarios`, `GET/PUT/DELETE /api/admin/scenarios/{id}`, `GET /api/players/{pid}/saves`, `PUT/GET/DELETE /api/players/{pid}/saves/{slot}`, `POST/GET /api/players/{pid}/runs`, `POST /api/events`, `GET /api/admin/analytics`. CORS cấu hình qua `ALLOWED_ORIGINS` (xem `.env.example`).
Bảng xếp hạng (mục 8): `POST /api/me/runs` (cần đăng nhập) ghi một lượt chơi, `GET /api/me/runs` xem lịch sử của mình, `GET /api/leaderboard?scenario_id=&limit=` (công khai) xếp mỗi người theo lượt điểm cao nhất. Điểm do server tính = empathy + professionalism + trust + thưởng kết cục (A 60, B 40, C 20, D 0), tối đa 360. Lượt chơi ẩn danh (`/players/{pid}/runs`) không lên bảng. Trong game: menu -> Bảng xếp hạng (phím L); chơi xong khi đã đăng nhập thì điểm tự gửi (G để gửi lại nếu lỗi mạng).

Hồ sơ cá nhân (mục 11): `GET /api/me/stats` (cần đăng nhập) trả số lượt, điểm cao nhất/trung bình, hạng, kết cục A-D và điểm theo từng tình huống. Trong game: đăng nhập rồi menu -> Hồ sơ của tôi (phím P).
Database: biến `DATABASE_URL` để trống thì dùng SQLite (`game8.db`), có chuỗi Supabase (Session pooler) thì dùng PostgreSQL.
Deploy: `Dockerfile` + `render.yaml` (Render, chọn New -> Blueprint). Sau khi có URL API, ghi vào đây: `https://game8-api-rvvy.onrender.com`.

## Analytics (mục 9)
Game ghi 3 loại sự kiện và gửi lên server theo lô (sau khi vẽ màn kết thúc, khi về menu, khi thoát; timeout 3 giây; lỗi mạng thì giữ lại thử sau, không ảnh hưởng việc chơi):

| Sự kiện | Khi nào | Dữ liệu |
|---|---|---|
| `start` | bắt đầu / chơi lại một tình huống | `scenario_id` |
| `choice` | chọn một phương án | `node_id` (node lựa chọn), `choice_id` (chỉ số phương án 0, 1, 2...) |
| `ending` | chạm kết cục | `node_id` (node kết cục), `choice_id` (hạng A-D) |

Tải lại bản lưu đã kết thúc không bị đếm lại kết cục. Đã đăng nhập thì sự kiện ghi theo tài khoản (`u:<id>`), chưa đăng nhập thì theo id ẩn danh do game tự sinh (lưu ở `saves/meta/` hoặc localStorage `game8vn.meta.`). Không đổi schema bảng `play_events`, nên DB đang chạy không cần migrate.

Endpoint: `POST /api/events` (ai cũng gửi được, tối đa 50 sự kiện/lô, dữ liệu sai trả 422) và `GET /api/admin/analytics?days=30&scenario_id=...` (chỉ admin; `days=0` là toàn bộ thời gian).
Dashboard: mở `admin.html`, đăng nhập admin, mục "Thống kê người chơi" gồm số lượt chơi, tỉ lệ hoàn thành, tỉ lệ kết cục A-D, bảng theo tình huống, lựa chọn phổ biến (kèm nội dung và %) và biểu đồ theo ngày.
Test: `python tests/test_analytics.py` (không cần fastapi) và `python tests/test_analytics_server.py` (cần fastapi, httpx, sqlalchemy, PyJWT).

## Deploy web (URL truy cập online)
**URL bản chạy:** https://2433510075-tech.github.io/Game-8/  

(Quản trị: https://2433510075-tech.github.io/Game-8/admin.html)

Cách 1 - GitHub Pages (có sẵn workflow `.github/workflows/deploy.yml`):
1. Tạo repo GitHub, đẩy toàn bộ thư mục game8 lên nhánh `main`.
2. Repo -> Settings -> Pages -> Source: chọn **GitHub Actions**.
3. Tab Actions: workflow "Deploy web" tự chạy (kiểm tra kịch bản + test -> build pygbag -> deploy). Xong sẽ hiện URL.
4. Mở URL, đợi tải (lần đầu ~vài chục giây), bấm vào canvas để chơi. Dán URL vào dòng "URL bản chạy" ở trên.

Cách 2 - build tay rồi đưa dist/ lên Netlify/Cloudflare Pages/Vercel:
    pip install pygame-ce pygbag
    python tools/build_web.py           # tạo dist/ (index.html = game, admin.html = quản trị)
    python -m http.server -d dist 8000  # chạy thử
Kéo thả thư mục `dist/` vào Netlify Drop (hoặc đặt Publish directory = dist).
