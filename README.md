# Game Visual Novel Rèn Giao Tiếp Công Sở Với Nhánh Hậu Quả (Nhóm 10 - Game 8)

Visual novel Pygame về giao tiếp công sở: mỗi lựa chọn ảnh hưởng 3 chỉ số (đồng cảm, chuyên nghiệp, tin tưởng) và dẫn tới kết cục A-D. Chạy trên web (pygbag) và trên máy tính; có đăng nhập, phân quyền, bảng xếp hạng, thống kê và trang quản trị.

## Truy cập online
| | URL |
|---|---|
| Game | https://2433510075-tech.github.io/Game-8/ |
| Trang quản trị (chỉ admin) | https://2433510075-tech.github.io/Game-8/admin.html |
| API | https://game8-api-rvvy.onrender.com/api (tài liệu: https://game8-api-rvvy.onrender.com/docs) |

Server API chạy gói miễn phí của Render nên sẽ ngủ khi lâu không dùng: lần đầu mở có thể chờ khoảng 50 giây (game có dòng "Đang tải"). Nên mở web một lần để đánh thức server trước khi demo.

### Tài khoản demo
| Vai trò | Tên đăng nhập | Mật khẩu |
|---|---|---|
| Admin | `<điền>` | `<điền>` |
| Người chơi | `<điền>` | `<điền>` |

Tài khoản mới đăng ký đều là `player`. Tạo admin: đăng ký tài khoản trong game, rồi chạy SQL trên database (Supabase > SQL Editor):

    update users set role = 'admin' where username = 'ten_dang_nhap';

## Đối chiếu với đề bài
| Yêu cầu | Đã làm |
|---|---|
| Web hoàn chỉnh, deploy online | Game: GitHub Pages (pygbag, workflow tự deploy). API: Render + Supabase PostgreSQL |
| Đăng nhập, phân quyền cơ bản | Đăng ký/đăng nhập JWT, mật khẩu băm scrypt; 2 role `player`, `admin`; endpoint admin trả 401/403 nếu không đủ quyền |
| Quản lý user | `admin.html`: danh sách, tìm kiếm, đổi role, khóa/mở khóa, xóa (admin không tự khóa/xóa/hạ quyền chính mình) |
| UI/UX | Menu, thư viện, đăng nhập/đăng ký, chơi, phản hồi, tổng kết (radar + nhận xét), bảng xếp hạng, hồ sơ; có thông báo lỗi tiếng Việt và trạng thái tải |
| Branching dialog, 3 chỉ số, phân tích sau màn | 4 tuyến, mỗi tuyến đủ kết cục A-D; engine đồ thị node-choice; màn tổng kết |
| Thư viện tình huống, công cụ thêm kịch bản | Admin thêm/sửa/xóa kịch bản trên server, game tự lấy khi mở Thư viện; validator kiểm tra node chết và mô phỏng mọi đường đi |
| Leaderboard, analytics | Bảng xếp hạng theo điểm; dashboard tỉ lệ kết cục A-D, lựa chọn phổ biến, lượt chơi theo ngày |
| Lưu trữ DB | Tiến độ lưu theo tài khoản (đổi máy vẫn chơi tiếp), lượt chơi, sự kiện, kịch bản |

## Cách chơi
Click/Space tiếp tục | 1-4 chọn | F5 lưu ô 1 | F9 tải ô 1 | Esc về menu | R chơi lại. Ở menu: N chọn tình huống, C tiếp tục, L bảng xếp hạng, P hồ sơ (khi đã đăng nhập). Chơi khách vẫn được nhưng điểm không lên bảng xếp hạng.

Tiến độ tự lưu: máy tính ở thư mục `saves/`, web ở `localStorage`; đăng nhập thì lưu thêm lên server.

## Kiến trúc
    game/        Pygame: app.py, ui.py (giao diện), engine.py (hội thoại phân nhánh), scenario.py, validator.py,
                 library.py (thư viện tình huống), cloud.py (gọi API), analytics.py (ghi sự kiện), scoring.py (công thức điểm)
    server/      FastAPI: main.py, auth.py (JWT), models.py (SQLAlchemy), routers/
    web/         admin.html (quản trị) + validator.js
    scenarios/   4 tuyến JSON có sẵn (chỉ đọc); scenarios/examples/ là mẫu
    tools/       build_web.py (pygbag -> dist/), check_scenarios.py, add_scenario.py, render_summary.py, author/ (mã nguồn viết tuyến)
    tests/       test_*.py (xem phần Test)

Luồng: game (pygbag, GitHub Pages) gọi REST API (FastAPI trên Render) qua XMLHttpRequest, API ghi PostgreSQL (Supabase). CORS giới hạn theo `ALLOWED_ORIGINS`.

Bảng: `users`, `saves`, `runs` (điểm), `play_events` (analytics), `scenarios`.

## Chạy trên máy
Dùng Python 3.12 (3.13 trở lên có thể không cài được pygame-ce).

    python3.12 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt            # pygame-ce, pygbag
    pip install -r server/requirements.txt httpx
    python main.py                             # chơi trên máy (dùng API online)

Chạy backend riêng:

    cp .env.example .env                       # điền JWT_SECRET (chuỗi dài, ngẫu nhiên)
    uvicorn server.main:app --reload --port 8001   # tài liệu API: http://localhost:8001/docs

`DATABASE_URL` để trống thì dùng SQLite `game8.db`; dán chuỗi Supabase (Session pooler, `postgresql://...`) thì dùng PostgreSQL. Biến môi trường: xem `.env.example`.

## API chính
| Nhóm | Endpoint | Quyền |
|---|---|---|
| Sức khỏe | `GET /api/health` | công khai |
| Tài khoản | `POST /api/auth/register`, `POST /api/auth/login` | công khai |
| Kịch bản | `GET /api/scenarios[?full=true]`, `GET /api/scenarios/{id}` | công khai |
| Kịch bản (admin) | `GET/POST /api/admin/scenarios`, `GET/PUT/DELETE /api/admin/scenarios/{id}` | admin |
| Tiến độ | `GET/PUT/DELETE /api/me/saves[/{slot}]` | đăng nhập |
| Điểm | `POST/GET /api/me/runs`, `GET /api/me/stats` | đăng nhập |
| Xếp hạng | `GET /api/leaderboard?scenario_id=&limit=` | công khai |
| Sự kiện | `POST /api/events` | công khai (tối đa 50 sự kiện/lô) |
| Thống kê | `GET /api/admin/analytics?days=30&scenario_id=` | admin |
| Quản lý user | `GET/PATCH/DELETE /api/admin/users[/{id}]` | admin |
| Ẩn danh (cũ) | `/api/players/{pid}/saves`, `/api/players/{pid}/runs` | công khai, không lên bảng xếp hạng |

Điểm do server tính (`game/scoring.py`). Cách tính xem mục "Điểm và bảng xếp hạng" bên dưới.

## Điểm và bảng xếp hạng
- Điểm một lượt = trung bình 3 chỉ số, thang 0-100, làm tròn 1 chữ số thập phân. Hạng A-D không cộng thêm vào điểm vì đã do chỉ số quyết định.
- Bảng theo tình huống: mỗi người một dòng, lấy lượt có điểm cao nhất của tình huống đó.
- Bảng tổng: mỗi người lấy điểm tốt nhất của từng tình huống rồi cộng lại. Hiện có 4 tình huống nên tối đa 400; thêm tình huống thì mức tối đa tăng thêm 100 mỗi tình huống.
- Bằng điểm: ai chơi ít lượt hơn xếp trên; vẫn bằng thì ai đạt kết quả đó trước xếp trên. Người bị khóa tài khoản không nằm trên bảng.
- Điểm không lưu trong database mà tính lại từ ba chỉ số mỗi lần đọc, nên đổi công thức không cần di chuyển dữ liệu cũ.
- `GET /api/me/stats` có thêm `total_score` (tổng điểm tốt nhất từng tình huống, cùng thang với bảng tổng).

## Chấm điểm và hạng
- Mỗi chỉ số (đồng cảm, chuyên nghiệp, tin tưởng) bắt đầu ở 50 và luôn nằm trong 0-100.
- Mỗi màn chọn có đáp án chính xác (cộng đủ), bình thường (cộng nửa) và sai (trừ đủ). Chọn chính xác hết thì được 100, sai hết thì về 0. Mức cộng mỗi màn: kịch bản 1 là 10 (5 màn); kịch bản 2, 3, 4 là 16, 16, 18 (3 màn).
- Hạng tính theo chỉ số thấp nhất trong ba chỉ số: A từ 85 đến 100, B từ 70 đến 84, C từ 40 đến 69, D từ 0 đến 39.
- Server chặn điểm giả ở `POST /api/me/runs`: kịch bản phải có trên máy chủ (404), hạng phải có trong kịch bản đó và mỗi chỉ số không được vượt mức cao nhất mà kịch bản đạt được ở hạng đó (422). Mức trần tự tính từ file JSON kịch bản (`game/ceiling.py`), nên sửa điểm trong kịch bản thì trần tự cập nhật.
- Giới hạn đã biết: điểm do game gửi lên, nên người cố tình vẫn có thể gửi đúng bộ chỉ số của một đường chơi hợp lệ mà chưa thật sự chơi. Cách này chỉ chặn các giá trị mà kịch bản không thể tạo ra.
- Giới hạn đã biết: `/api/events` và `/api/players/*` (ẩn danh) không giới hạn số lần gọi, nên spam có thể làm sai số liệu analytics. Chưa xử lý vì phạm vi đồ án; hướng sửa là giới hạn tốc độ theo IP.

## Thêm tình huống mới
- Web: đăng nhập `admin.html` > dán hoặc tải JSON > Kiểm tra > "Lưu lên server". Kịch bản có sẵn là chỉ đọc; bấm "Nhân bản" rồi đổi `id` để làm bản của mình. Mẫu: `scenarios/examples/demo_them_moi.json`.
- Máy: `python tools/add_scenario.py file.json` (hoặc chép vào `scenarios/user/`).

Quy tắc kịch bản: `id` chữ thường không dấu/số/gạch dưới (2-60 ký tự); mỗi lời thoại tối đa 200 ký tự; tối đa 4 phương án; mọi đường đi phải tới một node `end` (hạng A-D).

## Analytics
Game ghi 3 loại sự kiện và gửi lên server theo lô (sau khi vẽ màn kết thúc, khi về menu, khi thoát; timeout 3 giây; lỗi mạng thì giữ lại thử sau, không ảnh hưởng việc chơi):

| Sự kiện | Khi nào | Dữ liệu |
|---|---|---|
| `start` | bắt đầu / chơi lại một tình huống | `scenario_id` |
| `choice` | chọn một phương án | `node_id` (node lựa chọn), `choice_id` (chỉ số phương án 0, 1, 2...) |
| `ending` | chạm kết cục | `node_id` (node kết cục), `choice_id` (hạng A-D) |

Đã đăng nhập thì ghi theo tài khoản, chưa thì theo id ẩn danh do game tự sinh. Dashboard nằm ở `admin.html` > "Thống kê người chơi".

## Test
Chạy toàn bộ (cần `pip install pygame-ce fastapi httpx sqlalchemy PyJWT`; test nào thiếu thư viện sẽ tự bỏ qua):

    python tools/check_scenarios.py
    for f in tests/test_*.py; do echo "== $f"; python "$f" || break; done

Workflow `.github/workflows/deploy.yml` chạy đúng các lệnh này trước khi build và deploy web.

## Deploy
- **Game (GitHub Pages):** Settings > Pages > Source: GitHub Actions. Mỗi lần push `main`, workflow kiểm tra kịch bản, chạy test, build pygbag rồi deploy.
- **API (Render):** `Dockerfile` + `render.yaml` (New > Blueprint). Biến môi trường cần đặt: `DATABASE_URL` (chuỗi Supabase Session pooler), `JWT_SECRET` (Render tự sinh), `ALLOWED_ORIGINS`.
- **Build tay:** `python tools/build_web.py` tạo `dist/`; chạy thử bằng `python -m http.server -d dist 8000`.

## Hạn chế đã biết
- `POST /api/events` công khai và chưa giới hạn tần suất, nên người ngoài có thể gửi số liệu giả vào thống kê.
- Tải lại bản lưu giữa chừng rồi chọn lại có thể làm một lựa chọn bị đếm hai lần.
- Render miễn phí ngủ khi lâu không dùng, lần gọi đầu chậm.
