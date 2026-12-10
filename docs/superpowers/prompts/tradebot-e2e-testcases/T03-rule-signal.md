# T3 — Rule, setup, signal, P1 (file `20-rule-signal.md`, tiền tố RS)

Đọc và tuân thủ `docs/superpowers/prompts/tradebot-e2e-testcases/00-common.md`. Điều kiện: T0 và T2 đã xong (dùng dữ liệu nến của nhóm 10).

**Đọc:**
- `docs/superpowers/specs/tradebot/trade-bot-mcrs/rule.md`, `setup.md`, `signal.md`
- `docs/superpowers/specs/tradebot/trade-bot-mcrs/aijob.md` §13.1–13.2 (catalog, rule/setup)
- `docs/superpowers/plans/2026-12-04-tradebot-p1-rule-signal.md`

**Phạm vi:**
- Catalog: `/catalog/rule-types`, `/catalog/concepts`, `/catalog/exit-types`.
- Rule:
  - tạo nháp (phiên bản tăng tự động);
  - `POST /rules/validate` với từng loại lỗi (`TRADE_BOT_RULE_VALIDATION_FAILED`, `data.errors[]` có `field`/`code`/`allowed`, đường dẫn ParamPath);
  - activate (đã ACTIVE thì trả nguyên; không tồn tại → `RULE_NOT_FOUND`);
  - không ghi đè phiên bản cũ.
- Evaluator và filter:
  - mỗi evaluator (7 loại) và mỗi filter (VOL_REGIME, HTF_TREND, SESSION_TIME) có ít nhất một case khớp và một case không khớp trên dữ liệu nến cố định;
  - kết quả so với tính tay ở nến cụ thể;
  - composite và alias;
  - kiểm truncation: không nhìn trước tương lai.
- Preview API-012 `POST /v1/rules/preview`:
  - trên spec chưa lưu;
  - số lần khớp theo nhánh, `strongestFilter`;
  - khoảng vượt 5000 nến của khung kích hoạt → lỗi;
  - dữ liệu thiếu → `gaps`.
- Setup:
  - tạo, validate;
  - `ExitPlanResolver`;
  - `POST /v1/setups/estimate-signals`.
- Scan `POST /v1/internal/signals/scan`:
  - tạo signal;
  - `scan_cursors` không quét lại;
  - `ALREADY_SIGNALED` khi đã có `PENDING_ENTRY`;
  - `SCAN_TIMEOUT`;
  - quy tắc dữ liệu cũ (dùng đúng công thức và ví dụ trong spec).
- Tracker:
  - các trạng thái `PENDING_ENTRY`/`EXPIRED`/`INVALIDATED`/`ENTERED`;
  - kết quả `WAITING`/`OPEN`/`WIN`/`LOSS`/`TIME_EXIT`;
  - gap khi đang giữ lệnh khớp ở giá mở cửa.
- `GET /v1/signals` (lọc theo `outcome`, phân trang), `/signals/{id}`.
- Pipeline tick đầy đủ: sync → scan → track.

**Output:**
- `docs/superpowers/test-cases/tradebot/20-rule-signal.md`;
- rule và setup mẫu (JSON đầy đủ, dán thẳng vào được) trong mục "20" của `02-test-data.md`;
- điền cột TC trong `99-traceability.md`.
