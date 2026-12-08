# Test case migrate Node.js sang core lib 1.0.0

| File | Mã | Nội dung |
|---|---|---|
| [10-core-lib-1-0-0.md](10-core-lib-1-0-0.md) | `NC` | Core lib `develop-tool-nodejs-core-lib` từ `0.1.0` lên `1.0.0` (common, logging, web, security, starter, mongo, client, contract, publish) |
| [20-ai-agent-sdk-service-migration.md](20-ai-agent-sdk-service-migration.md) | `SDK` | Migrate `services/ai-agent-sdk-service` sang core lib (vá bảo mật, đường dẫn mới, ECB, audit, hạ tầng, cắt đường cũ) |

## Thứ tự chạy

1. `SDK-001`–`SDK-017` (Nhóm A) chạy được ngay, không chờ core; đây là các bản vá P0 phát hành độc lập.
2. `NC-*` chạy theo từng package khi package đó xong (`core-common` trước, rồi `core-logging`, `core-web`/`core-security`, `core-starter`, `core-mongo`, `core-client`); `NC-080`–`NC-083` chạy cuối trước khi publish `1.0.0`.
3. `SDK-020`–`SDK-053` (Nhóm B) chạy sau khi core `1.0.0` cài được ở service.
4. `SDK-060`–`SDK-073` (Nhóm C) chạy cùng PR 6 và PR 7; `SDK-070` cần cả `ai-agent-mcrs`.
5. `SDK-080`–`SDK-093` (Nhóm D, tuân thủ Rule Node) và `NC-084`–`NC-085` chạy trong CI của từng PR; `SDK-080`/`NC-084` là cổng bắt buộc trước khi merge.

## Trạng thái (2026-12-07)

Toàn bộ `NC-*` và `SDK-020`–`SDK-073` là `BLOCKED` vì core vẫn `0.1.0`. `SDK-001`–`SDK-017` kỳ vọng FAIL ở code hiện tại (auth fail-open, static token, ECB, `cors()` wildcard, `/health` lộ cấu hình, URL Elasticsearch mặc định).
`SDK-080`–`SDK-093` (Rule Node) chạy được trên service hiện tại và kỳ vọng FAIL: chưa có script `lint`, `typecheck`, `arch:check`, `env.ts` 777 dòng, `process.env` rải rác, `cors()` wildcard, `process.exit(0)` trong shutdown.
