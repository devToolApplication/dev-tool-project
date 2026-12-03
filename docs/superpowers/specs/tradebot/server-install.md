# Spec `server-install`: cấu hình realm Keycloak dạng code và Secret cho tradebot

- Ngày: 2026-12-04
- Trạng thái: **chờ duyệt**. Việc đưa cấu hình realm vào `server-install` đã chốt ngày 2026-12-04.
- Repo: `infra/server-install`.
- Toàn cảnh: [README.md](README.md). Quyền phía tradebot: [trade-bot-mcrs/security.md](trade-bot-mcrs/security.md) §14.
- Phase: phần realm và Secret của tradebot làm trước khi deploy Phase 0. Client AI và `tradebot-mcp` làm trước Phase 3.

## 0. Dành cho AI nhận việc này

**Đọc bắt buộc:** file này; `docs/standards/rules/be-keycloak-authorization-rules.md` (mục 2, 3, 6, 7, 10); `docs/standards/rules/deployment-k8s-rules.md` (mục 4); `docs/standards/specs/trade-bot-mcrs-migration.md` mục 4.3, 5, 6; `README.md`, `CLAUDE.md`, `install.sh`, `tests/install-test.sh` của repo.

**Phạm vi:** chỉ `infra/server-install`. Không commit giá trị bí mật thật (file `*-secret.env` đã bị Git bỏ qua).

## 1. Hiện trạng

- Keycloak cài bằng Helm chart Bitnami trong `k8s-deployment/charts/7.keycloak` (namespace `authentication`). Role, client, group hiện tạo tay trên giao diện admin, không có trong repo.
- `install.sh <cụm> [--all|--secrets-only|--validate-only]` chỉ áp Secret của namespace ứng dụng. Chưa có bước nào cho realm.
- Rule Keycloak mục 6 và 10 yêu cầu cấu hình realm là code, đặt ở `platform/110-keycloak/realm/`, áp bằng `keycloak-config-cli`. Spec tái cấu trúc toàn bộ `server-install` (mà rule nhắc tới) chưa có. Spec này chỉ thêm phần realm, không dời các chart hiện có.

## 2. Cấu trúc thêm vào

```
server-install/
├── platform/110-keycloak/realm/
│   ├── README.md                     # cách thêm role/client, cách áp, bootstrap
│   ├── roles/trade-bot.yaml          # realm role + composite (mục 3)
│   ├── roles/ai-agent.yaml           # AI_AGENT_SERVICE, AI_SDK_SERVICE nếu chưa có
│   ├── groups/trade-bot.yaml         # group → role (mục 4)
│   ├── clients/trade-bot-mcrs.yaml   # client + audience mapper + role service account
│   ├── clients/trade-bot-ai.yaml
│   ├── clients/dev-tool-web.yaml     # chỉ thêm audience mapper trade-bot-mcrs
│   ├── clients/ai-agent-mcrs.yaml    # chỉ thêm role service account
│   ├── clients/job-service.yaml      # chỉ thêm role service account
│   └── job/keycloak-config-cli.yaml  # Job K8s chạy keycloak-config-cli
└── clusters/<cụm>/secrets/authentication/
    ├── keycloak-clients-secret.env       # giá trị client secret: TRADE_BOT_MCRS_CLIENT_SECRET, TRADE_BOT_AI_CLIENT_SECRET…
    └── realm-config-cli-secret.env       # KEYCLOAK_CONFIG_CLI_CLIENT_ID, KEYCLOAK_CONFIG_CLI_CLIENT_SECRET
```

Tên file secret phải kết thúc bằng `-secret.env` để qua kiểm tra của `install.sh` (rule nêu `keycloak-clients.env`; đổi tên vì lý do này).

## 3. Realm role

| Role | Composite | Mô tả |
|---|---|---|
| `TRADE_BOT_VIEWER` | — | Xem mọi màn hình tradebot trừ Vận hành |
| `TRADE_BOT_OPERATOR` | `TRADE_BOT_VIEWER` | Comment, chốt luồng, vận hành runtime, AI job loại review |
| `TRADE_BOT_ADMIN` | `TRADE_BOT_OPERATOR`; trong thời gian chuyển thêm role cũ `trade_bot_admin` làm con (migration 4.3) | Sửa cấu hình, duyệt/tắt setup, quản lý coin |
| `TRADE_BOT_AI` | — | Tool MCP của agent `tradebot-analyst` (ADR-001) |
| `TRADE_BOT_SERVICE` | — | Service khác gọi `/v1/internal/**` của tradebot |
| `AI_AGENT_SERVICE` | — (nếu chưa có) | Service khác gọi `/v1/internal/**` của `ai-agent-mcrs` |
| `AI_SDK_SERVICE` | — (nếu chưa có) | `ai-agent-mcrs` gọi `/v1/internal/**` của `ai-agent-sdk-service` |

## 4. Group

`trade-bot-viewers` → `TRADE_BOT_VIEWER`; `trade-bot-operators` → `TRADE_BOT_OPERATOR`; `trade-bot-admins` → `TRADE_BOT_ADMIN`. Gán người vào group làm trên giao diện (dữ liệu vận hành, rule 10.2). Người đang có `trade_bot_admin` đưa vào `trade-bot-admins`.

## 5. Client

Confidential, Service Accounts bật, Standard Flow tắt với client của service. Mỗi client service có audience mapper để token mang `aud` của service nhận (rule mục 3). Mỗi role gán cho service account có comment ghi lý do.

| Client | Role service account | Dùng để | Secret |
|---|---|---|---|
| `trade-bot-mcrs` | `AI_AGENT_SERVICE` | Tradebot gọi API nội bộ của `ai-agent-mcrs` | `${TRADE_BOT_MCRS_CLIENT_SECRET}`, cùng giá trị với `SERVICE_CLIENT_SECRET` trong `trade-bot-mcrs-secret` |
| `trade-bot-ai` | `TRADE_BOT_AI` | `tradebot-mcp` gọi tradebot thay cho agent | `${TRADE_BOT_AI_CLIENT_SECRET}`, cùng giá trị với `TRADEBOT_AI_CLIENT_SECRET` trong `tradebot-mcp-secret` |
| `ai-agent-mcrs` (đã có) | thêm `TRADE_BOT_SERVICE`, `AI_SDK_SERVICE` | Callback AI job về tradebot; huỷ task bên `ai-agent-sdk-service` | giữ nguyên |
| client của `job-service` (đã có) | thêm `TRADE_BOT_SERVICE` | Job `tradebot-tick` | giữ nguyên |
| `dev-tool-web` (đã có) | — | Thêm audience mapper `trade-bot-mcrs` để token người dùng gọi được tradebot | — |

Không gộp role giữa các client. Token `trade-bot-ai` không được có `TRADE_BOT_SERVICE`.

**Client đã có:** chỉ khai báo phần thêm vào. Kiểm tra hành vi của `keycloak-config-cli` với role service account (`users: service-account-<client>`): nếu nó ghi đè cả danh sách role thì file phải liệt kê đủ role hiện có của client đó, không chỉ role mới.

## 6. Áp cấu hình

- `install.sh` thêm chế độ `--keycloak-realm`: tạo/cập nhật Secret ở namespace `authentication` từ `clusters/<cụm>/secrets/authentication/*-secret.env`, tạo ConfigMap từ `platform/110-keycloak/realm/**.yaml`, chạy Job `keycloak-config-cli` rồi chờ Job xong (`kubectl wait --for=condition=complete`), in log khi lỗi và trả mã lỗi khác 0.
- `--all` chạy thêm bước này sau bước Secret ứng dụng. `--validate-only` kiểm tra thêm: YAML đọc được, mọi biến `${…}` trong `realm/` có trong `keycloak-clients-secret.env`, không file nào trong `realm/` chứa giá trị secret.
- Job dùng image `adorsys/keycloak-config-cli` đúng phiên bản Keycloak của chart (ghim tag). Cấu hình:
  - `KEYCLOAK_URL` trỏ service Keycloak trong cụm; `KEYCLOAK_GRANT_TYPE=client_credentials`, `KEYCLOAK_LOGIN_REALM=develop_tool_realm`, client lấy từ `realm-config-cli-secret`.
  - `IMPORT_VAR_SUBSTITUTION_ENABLED=true`, biến lấy từ `keycloak-clients-secret`.
  - `IMPORT_MANAGED_*=no-delete` cho role, group, client, user: realm đang có nhiều cấu hình tạo tay, không được xoá thứ không có trong file.
- Chạy hai lần liên tiếp không đổi gì (idempotent).

**Bootstrap một lần (làm tay, ghi trong `realm/README.md`):** tạo client `realm-config-cli` trong `develop_tool_realm`, Service Accounts bật, gán role `realm-management` `manage-realm`, `manage-clients`, `manage-users` (cần cho group và service account), `view-realm`. Không dùng tài khoản admin Keycloak (rule mục 2; `install.sh` cũng chặn khoá `KEYCLOAK_ADMIN*`).

## 7. Secret của service

- `clusters/<cụm>/secrets/dev-tool-application/trade-bot-mcrs-secret.env`: user Mongo riêng và client secret của `trade-bot-mcrs` (danh sách key ở `trade-bot-mcrs-migration.md` mục 5.2). Bỏ mount `keycloak-secret`, `zeebe-secret`, `redis-secret` khỏi tradebot. Sao chép CA Elastic theo mục 5.3.
- `tradebot-mcp-secret.env` (namespace của `tradebot-mcp`): `KEYCLOAK_TOKEN_URL`, `TRADEBOT_AI_CLIENT_ID`, `TRADEBOT_AI_CLIENT_SECRET`, `TRADEBOT_MCP_TOKEN`. Nếu namespace này khác `dev-tool-application`, `install.sh` cần đọc thêm thư mục secret của namespace đó.
- `ai-agent-sdk-secret`: thêm `TRADEBOT_MCP_TOKEN` (cùng giá trị với bên `tradebot-mcp`).
- Gỡ `quant-backtest-secret` và `quant-backtest-ingress-tls` khi gỡ quant-backtest (Phase 4).

## 8. Kiểm thử

- `tests/install-test.sh`: thêm ca cho `--keycloak-realm` và phần kiểm tra mới của `--validate-only` (thiếu biến, file realm chứa giá trị secret, tên file secret sai).
- Trên cụm: chạy `./install.sh <cụm> --keycloak-realm` hai lần, lần hai không đổi gì.
- Lấy token từng client ở mục 5, kiểm tra claim `realm_access.roles` và `aud` đúng bảng; token `trade-bot-ai` không có `TRADE_BOT_SERVICE`.
- Role và group cũ tạo tay vẫn còn sau khi áp.
