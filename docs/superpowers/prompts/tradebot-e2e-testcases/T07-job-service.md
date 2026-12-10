# T7 — job-service gọi tradebot (file `60-job-service.md`, tiền tố JOB)

Đọc và tuân thủ `docs/superpowers/prompts/tradebot-e2e-testcases/00-common.md`. Điều kiện: T0, T1 và T2 đã xong.

**Đọc:**
- `docs/superpowers/specs/tradebot/job-service.md`
- `docs/superpowers/specs/tradebot/trade-bot-mcrs/marketdata.md` §10.12
- `docs/superpowers/plans/2026-12-04-tradebot-job-service.md`
- code module `secrets` và `outbound-auth` của `services/job-service`

**Phạm vi:**
- Job định kỳ gọi `/v1/internal/pipeline/tick` hoặc `/candles/sync`:
  - lịch chạy;
  - SECRET_REF loại `KEYCLOAK_CLIENT_CREDENTIALS`;
  - `injectJobContext`.
- Retry:
  - `maxAttempts 3`, EXPONENTIAL, `initialDelayMs 5000`;
  - chỉ retry khi `retryOnStatusCodes [503]`;
  - giữ nguyên `Idempotency-Key` giữa các lần.
- Lỗi:
  - token sai → 401 không retry;
  - 400 không retry;
  - tradebot tắt → retry rồi FAILED, có log.
- Hồi quy: job service không còn tham chiếu nào tới `quant-backtest` (Task 2 của plan).

**Output:**
- `docs/superpowers/test-cases/tradebot/60-job-service.md`;
- điền cột TC trong `99-traceability.md`.
