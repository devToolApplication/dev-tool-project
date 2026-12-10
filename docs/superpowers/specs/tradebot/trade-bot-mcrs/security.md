# Tradebot – Xác thực và quyền (security)

- Ngày: 2026-12-03 (phần của spec service [README.md](README.md))
- Trạng thái: **chờ duyệt**
- Phạm vi: Audit log; xác thực Keycloak; bảng role và quyền.
- Phụ thuộc: Áp cho mọi module; `Permissions` nằm ở `common/security`.
- Quy ước: **[Đã chốt]** chủ dự án đã quyết; **[Đề xuất]** người thiết kế tự quyết.
- Số mục giữ nguyên để tham chiếu `§` không đổi.

---

### 7.9 `audit_log`
Ghi lại mọi lần duyệt, tắt setup, thay đổi instrument, nạp CSV candle và ghi đè ngân sách: `{ at, actor, action, target, reason, payload }`.

### 7.10 ~~`api_keys`~~ (bỏ ở r2)
Không lưu API key. Danh tính lấy từ JWT Keycloak: `actor` = claim `azp` (client) hoặc `preferred_username`/`sub` (người dùng). Xem mục 14.

## 14. Xác thực và quyền **[Đã chốt: Keycloak, theo be-keycloak-authorization-rules.md]**

Dùng Keycloak JWT qua `core-security` của core 1.0.0, kiểm tra quyền bằng `@PreAuthorize` với hằng trong `common/security/Permissions`. Không có API key. Cách chuyển từ role cũ `trade_bot_admin` ở `docs/standards/specs/trade-bot-mcrs-migration.md` mục 4.3.

Quy ước role ([be-keycloak-authorization-rules.md](../../../../standards/rules/be-keycloak-authorization-rules.md) mục 3–4): tiền tố `TRADE_BOT_`; `VIEWER` ⊂ `OPERATOR` ⊂ `ADMIN` là composite trong Keycloak; `AI` và `SERVICE` không gộp với role khác. Mỗi role người dùng đối chiếu một-một với permission của frontend.

| Role | Permission FE | Ai giữ | Được phép |
|---|---|---|---|
| `TRADE_BOT_VIEWER` | `TRADE_BOT_READ` | group `trade-bot-viewers` | Đọc mọi thứ, xem nhật ký AI job, xem trước rule |
| `TRADE_BOT_OPERATOR` (gồm VIEWER) | `TRADE_BOT_RUNTIME_OPERATE` | group `trade-bot-operators` | Comment, chốt luồng, sửa/xoá ghi chú của mình, tạo và dừng AI job `REVIEW_RUN`/`REPLY_THREADS`/`COMPARE_RUNS`, huỷ run, resync coin, xem `GET /v1/admin/ops/overview` |
| `TRADE_BOT_ADMIN` (gồm OPERATOR) | `TRADE_BOT_CONFIG_WRITE` | group `trade-bot-admins` | Tạo rule/setup nháp, kích hoạt rule, AI job `DRAFT_RULE`/`EXPLORE_IDEA`, duyệt/tắt setup (kể cả `force`), thêm/bật/tắt/sửa coin, nạp CSV, ghi đè ngân sách, sửa/xoá mọi ghi chú |
| `TRADE_BOT_AI` | — | client `trade-bot-ai` (service account, secret do MCP server `tradebot-mcp` giữ) | Catalog; đọc mọi thứ; tạo rule và setup nháp; kích hoạt rule; experiment, run, báo cáo; review, thảo luận, ghi chú. Luôn kèm `X-AI-Job-Id` và trong phạm vi `allowedEndpoints` của playbook (§13.8). **Không** duyệt, tắt setup, sửa instrument hay tạo AI job |
| `TRADE_BOT_SERVICE` | — | client của job-service; client `ai-agent-mcrs` | `/v1/internal/pipeline/tick`, `/v1/internal/candles/sync`, `/v1/internal/signals/scan` (job-service); `/v1/internal/ai-jobs/{id}/callback` (callback do `ai-agent-sdk-service` gửi bằng credentials của client `ai-agent-mcrs`) |

- Hai client tách biệt cho AI **[Đã chốt 2026-12-04]**: `trade-bot-ai` chỉ dùng cho tool MCP của agent (role AI, gọi qua `tradebot-mcp`); `ai-agent-mcrs` chỉ dùng để gọi callback (role SERVICE; credentials nằm trong secret `callbackAuthSecretCode`). Token của agent không bao giờ gọi được API nội bộ.
- Tradebot gọi `ai-agent-mcrs` bằng client `trade-bot-mcrs` qua `core-client` (mode `SERVICE`). Phần này thay cho đề xuất sửa corelib `0.0.45` ở ADR-002.
- API nội bộ ở `/v1/internal/**` theo rule Keycloak mục 5 **[Đã chốt 2026-12-04, thay quyết định giữ `/internal/v1` ngày 2026-12-03]**. Không nằm trong `public-routes`.
- Job-service lấy token bằng secret loại `KEYCLOAK_CLIENT_CREDENTIALS` trong module `secrets` của nó (xem spec job-service).
- Mọi request ghi `actor` (claim `azp` cho client, `preferred_username` cho người dùng) vào log và `audit_log`.
- Role, group, client tạo bằng code trong `server-install` (xem spec server-install).
- Mỗi controller có test 401/403/2xx (rule Keycloak mục 11).
