# Spec service `job-service`: phần cho tradebot

- Ngày: 2026-12-04
- Trạng thái: **chờ duyệt**
- Repo: `services/job-service` (Node.js, TypeScript).
- Toàn cảnh: [README.md](README.md). Phía nhận: [trade-bot-mcrs/signal.md](trade-bot-mcrs/signal.md) §11.0, [trade-bot-mcrs/marketdata.md](trade-bot-mcrs/marketdata.md) §10.12.
- Phase: 0 (job `tradebot-tick`), 4 (gỡ `quant-backtest`).

## 0. Dành cho AI nhận service này

**Đọc bắt buộc:** file này; `docs/standards/rules/backend-nodejs-coding-rules.md`; `CLAUDE.md` của repo.

**Phạm vi:** chỉ `services/job-service` và dữ liệu cấu hình của nó.

## 1. Job `tradebot-tick` (cấu hình, không cần code mới)

| Job | Lịch | Gọi |
|---|---|---|
| `tradebot-tick` | Cron `*/15 * * * *`, timezone `UTC` | `POST http://trade-bot-mcrs.<ns>.svc.cluster.local:8080/trade-bot-mcrs/v1/internal/pipeline/tick` |

- Body: `{ "source": "BINANCE_UM" }`. Không gửi `setups` thì tradebot quét mọi setup đang `APPROVED`.
- `auth: { type: "SECRET_REF", secretCode: "<secret KEYCLOAK_CLIENT_CREDENTIALS của client job-service>" }`. Client này có role `TRADE_BOT_SERVICE` bên tradebot.
- `target.timeoutMs: 90000`, `injectJobContext: true` (gửi `X-Job-Run-Id`, `X-Correlation-Id`).
- `retry: { maxAttempts: 3, backoff: EXPONENTIAL, initialDelayMs: 5000, retryOnStatusCodes: [503] }`. Giữ nguyên `Idempotency-Key` giữa các lần retry của cùng một run.
- Job có thể trễ tới ~30 giây sau mốc (`JOB_SCHEDULER_PROCESS_EVERY`); tradebot chấp nhận được.

**Kiểm tra trước khi tạo job:** module `secrets` và `outbound-auth` đã hỗ trợ `SECRET_REF` loại `KEYCLOAK_CLIENT_CREDENTIALS`, `injectJobContext` và `retryOnStatusCodes`. Thiếu phần nào thì bổ sung code cho phần đó, kèm test.

## 2. Gỡ module `quant-backtest` **[Đã chốt 2026-12-04]**

`services/quant-backtest` đã bị gỡ; tradebot thay toàn bộ. Xoá:
- `src/modules/quant-backtest/` (routes, repository, schemas, client, middleware, test) và bản build trong `dist/`.
- Chỗ đăng ký route, biến môi trường, quyền và dữ liệu cấu hình liên quan tới quant-backtest.

Làm sau khi tradebot `tick` chạy ổn và giao diện đã gỡ `quant-backtest` (Phase 4), để không còn ai gọi.

## 3. Kiểm thử

- Job `tradebot-tick` chạy trên môi trường dev: tradebot nhận đủ header, 503 thì retry, 200 thì không retry.
- Sau khi gỡ module: build, lint, test sạch; không còn import hay route `quant-backtest`.
