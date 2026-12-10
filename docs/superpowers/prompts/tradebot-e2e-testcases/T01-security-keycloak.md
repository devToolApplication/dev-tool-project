# T1 — Bảo mật và Keycloak (file `70-security.md`, tiền tố SEC)

Đọc và tuân thủ `docs/superpowers/prompts/tradebot-e2e-testcases/00-common.md`. Điều kiện: T0 đã xong.

**Đọc:**
- `docs/superpowers/specs/tradebot/trade-bot-mcrs/security.md`
- `docs/superpowers/specs/tradebot/server-install.md`
- `docs/superpowers/specs/tradebot/decisions/ADR-001-ai-agent-integration.md`, `ADR-002-service-auth-corelib.md`
- `docs/standards/rules/be-keycloak-authorization-rules.md`
- `docs/superpowers/plans/2026-12-04-tradebot-server-install-realm.md`
- Task 1 (Permissions, ArchUnit) của `docs/superpowers/plans/2026-12-04-tradebot-p0-marketdata.md`
- Task 7 (AiJobGuardFilter) của `docs/superpowers/plans/2026-12-04-tradebot-p3-ai.md`
- `dev-tool-web/README.md` mục SEC-001, SEC-002, SEC-003

**Phạm vi:**
- Realm và client:
  - đủ client, role, group, audience mapper theo plan realm;
  - với mỗi client, token client_credentials có đúng `azp`, `aud`, role;
  - `--validate-only` báo `REALM_VARIABLE_MISSING` hoặc `REALM_SECRET_LITERAL`;
  - chạy apply hai lần cho kết quả không đổi.
- Token hỏng: thiếu token, hết hạn, sai chữ ký, sai issuer, sai audience, sai `azp` ở callback → 401 hoặc 403 theo spec.
- Ma trận role × endpoint của trade-bot-mcrs:
  - liệt kê đủ mọi endpoint trong các spec module;
  - với mỗi endpoint, kiểm vai được phép trả 2xx và vai bị cấm trả 403;
  - được phép viết dưới dạng bảng, nhưng mỗi dòng phải có lệnh chạy.
- Ranh giới AI:
  - `TRADE_BOT_AI` không duyệt hoặc tắt setup, không sửa coin, không tạo AI job;
  - thiếu hoặc sai `X-AI-Job-Id`;
  - job đã kết thúc;
  - endpoint ngoài `allowedEndpoints` → `AI_JOB_FORBIDDEN_ENDPOINT`;
  - vượt giới hạn → 429;
  - endpoint `/internal/**` bị chặn.
- Service gọi service: trade-bot-mcrs → ai-agent-mcrs (`AI_AGENT_SERVICE`), ai-agent-mcrs → sdk-service (`AI_SDK_SERVICE`), job-service → trade-bot-mcrs, tradebot-mcp → trade-bot-mcrs (token của trade-bot-ai, inbound token so sánh an toàn thời gian).
- Web:
  - SEC-001: request không có `createdBy`/`approvedBy`;
  - SEC-002: ẩn hoặc hiện theo 3 vai;
  - SEC-003: markdown độc hại (HTML, `javascript:`, link ngoài) không thực thi.
- Không lộ secret: response lỗi và log không chứa token hay client secret.

**Output:**
- `docs/superpowers/test-cases/tradebot/70-security.md`;
- điền cột TC trong `99-traceability.md` cho các mục trên.
