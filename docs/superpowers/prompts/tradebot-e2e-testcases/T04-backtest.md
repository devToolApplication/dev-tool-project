# T4 — Backtest, phân tích, duyệt, P2 (file `30-backtest.md`, tiền tố BT)

Đọc và tuân thủ `docs/superpowers/prompts/tradebot-e2e-testcases/00-common.md`. Điều kiện: T2 và T3 đã xong.

**Đọc:**
- `docs/superpowers/specs/tradebot/trade-bot-mcrs/backtest.md`, `setup.md` (phần duyệt/tắt, API-001)
- `docs/superpowers/specs/tradebot/trade-bot-mcrs/aijob.md` §13.3–13.7
- `docs/superpowers/plans/2026-12-04-tradebot-p2-backtest.md`
- Task 13 của `docs/superpowers/plans/2026-12-04-tradebot-p3-ai.md` (runs list, versions, `result` của run)

**Phạm vi:**
- Experiment:
  - tạo, notes, budget;
  - vượt ngân sách → `BUDGET_EXCEEDED` (429);
  - `PATCH budget` chỉ ADMIN.
- Run:
  - `POST /experiments/{id}/runs` → 202, hàng đợi QUEUED → RUNNING → DONE/FAILED;
  - huỷ `DELETE /runs/{id}` khi QUEUED và khi RUNNING;
  - `GET /runs/{id}` gồm progress và `result` (checks, windows, yearly, stability, exitReasons, instruments);
  - `GET /runs?…` lọc theo setup/mode/status/pass.
- Engine:
  - QUICK và WALK_FORWARD;
  - `WalkForwardPlanner` (số cửa sổ, ranh giới);
  - random search có seed;
  - chạy lại cùng seed → kết quả trùng từng số;
  - tài khoản chung (vốn, kích thước lệnh);
  - phí và trượt giá áp đúng;
  - holdout tắt mặc định.
- Chỉ số và verdict:
  - từng check (ngưỡng mặc định từ `/catalog/criteria-defaults`);
  - ví dụ ĐẠT và KHÔNG ĐẠT với số tính tay;
  - ổn định tham số (CV).
- Trades `/runs/{id}/trades`: bộ lọc, `size` 500 thì được, 501 → 400 có `data.errors[0].field == "size"`.
- Phân tích:
  - `loss-analysis` với từng chiều;
  - leaderboard có sort và verdict;
  - `compare` hai run;
  - sensitivity, baseline ngẫu nhiên.
- Báo cáo: `POST /runs/{id}/report`, `/reports/{id}.json`, `.html` (mở được, có số đúng).
- Duyệt và tắt:
  - approve thành công với run WALK_FORWARD, DONE, ĐẠT, đúng phiên bản, ≤ 30 ngày;
  - mỗi điều kiện rào chắn sai → lỗi riêng;
  - `force`;
  - disable cần lý do;
  - `live-vs-backtest`.
- Tổng hợp setup API-001 `/setups/summary`: lọc, `awaitingAi`, mỗi `code` một dòng.
- Đồng nhất: tín hiệu quét thật khớp lệnh backtest trên cùng dữ liệu (parity).

**Output:**
- `docs/superpowers/test-cases/tradebot/30-backtest.md`;
- experiment và run mẫu trong mục "30" của `02-test-data.md`;
- điền cột TC trong `99-traceability.md`.
