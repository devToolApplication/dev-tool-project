# Bộ rule và spec: Project bot auto

Bản đóng gói ngày 2026-12-03. Thư mục bên trong giống hệt Project trên claude.ai, nên các đường dẫn dẫn chiếu giữa tài liệu (`rules/…`, `specs/…`) dùng được nguyên trạng.

| # | Tài liệu | File |
|---|---|---|
| 1 | Rule backend Java (đã sửa) | `rules/be-code-structure-rules.md` |
| 2 | Rule backend Node.js (đã sửa) | `rules/backend-nodejs-coding-rules.md` |
| 3 | Spec điều chỉnh core lib Java | `specs/2026-12-03-core-lib-starters-design.md` |
| 4 | Spec điều chỉnh core lib Node.js (gồm phụ lục B: thiết kế từng package) | `specs/nodejs-core-lib-java-parity-refactor.md` |
| 5 | Điều chỉnh `trade-bot-mcrs` | `specs/trade-bot-mcrs-migration.md` |
| 6 | Điều chỉnh `ai-agent-sdk-service` | `specs/ai-agent-sdk-service-migration.md` |
| 7 | Rule phân quyền Keycloak | `rules/be-keycloak-authorization-rules.md` |
| 8 | Rule deploy trên K8s | `rules/deployment-k8s-rules.md` |
| 9 | Rule cấu trúc code Frontend (Angular) | `rules/fe-code-structure-rules.md` |
| 10 | Rule thiết kế flow Flowable | `rules/be-flowable-rules.md` |

## Đọc theo thứ tự nào

- Viết service Java: 1 → 7 → 8; service có flow Flowable thì đọc thêm 10. Viết service Node.js: 2 (mục 2.6 là chỗ khác Java) → 7 → 8.
- Làm Frontend (`web/dev-tool-web`): 9, kèm `web/dev-tool-web/CLAUDE.md`.
- Làm core lib: 3 cho Java, 4 cho Node.js. Hợp đồng HTTP chung (envelope, `PageResponse`, mã lỗi) chuẩn ở file 3 mục 5; đổi thì sửa cả hai core trong cùng release.
- Chuyển từng service: 5 cho tradebot, 6 cho `ai-agent-sdk-service`. Hai file này gom mọi việc riêng của service (code, dữ liệu, Keycloak, Secret, deploy, thứ tự làm).

## Ghi chú

- Các mục đã chuyển sang file 5, 6 vẫn giữ tiêu đề ở chỗ cũ kèm một dòng trỏ sang, nên số mục trong mọi dẫn chiếu không đổi.
- Tài liệu được dẫn chiếu nhưng không nằm trong gói này vẫn có trong Project: `specs/2026-12-03-server-install-restructure-design.md`, `specs/decisions/ADR-001-ai-agent-integration.md`, `specs/reviews/*`.
- **PHẢI** = bắt buộc, review chặn. **NÊN** = mặc định, lệch thì ghi lý do trong PR.

## Quyết định đã chốt (chủ dự án, 2026-12-04)

| Vấn đề | Quyết định |
|---|---|
| Trạng thái ba spec chính | Đã duyệt |
| Mã HTTP khi tạo mới | Giữ 200 như Java |
| Endpoint `/page` kiểu cũ | Bỏ, mỗi tài nguyên một endpoint list có phân trang |
| Đường dẫn API mới của `ai-agent-sdk-service` | `/v1/internal/ai/tasks/**`, role `AI_SDK_SERVICE` |
| Truy cập DB `ai-agent-mcrs` | API internal của `ai-agent-mcrs` |
| Giải mã secret | Bỏ ECB |
| Scope npm core Node.js | `@devtoolapplication` |
| Thời điểm core Java RC để lấy fixture | Trước khi chuyển service |
| Task queue bền và event đa replica | Service tự chịu trách nhiệm |
| Tên module core Java | Giữ đề xuất trong spec mục 10 |

Chưa giải quyết: 3 file tham chiếu (ADR-001, `server-install-restructure-design.md`, `specs/reviews/*`) chưa có trong bộ này.

## Spec theo từng module

Mỗi module có một spec riêng, tách từ hai spec core. Spec tổng (`specs/2026-12-03-core-lib-starters-design.md` và `specs/nodejs-core-lib-java-parity-refactor.md`) vẫn là nguồn gốc về hợp đồng chung.

| Stack | Module | File |
|---|---|---|
| Java | core-common | `specs/modules/java/core-common.md` |
| Java | core-starter (web, security, logging) | `specs/modules/java/core-starter.md` |
| Java | core-mongo | `specs/modules/java/core-mongo.md` |
| Java | core-redis | `specs/modules/java/core-redis.md` |
| Java | core-client | `specs/modules/java/core-client.md` |
| Java | core-kafka | `specs/modules/java/core-kafka.md` |
| Node.js | core-common | `specs/modules/node/core-common.md` |
| Node.js | core-logging | `specs/modules/node/core-logging.md` |
| Node.js | core-web | `specs/modules/node/core-web.md` |
| Node.js | core-security | `specs/modules/node/core-security.md` |
| Node.js | core-starter | `specs/modules/node/core-starter.md` |
| Node.js | core-mongo | `specs/modules/node/core-mongo.md` |
| Node.js | core-client | `specs/modules/node/core-client.md` |
| Node.js | core-redis (giai đoạn sau) | `specs/modules/node/core-redis.md` |
| Node.js | core-kafka (giai đoạn sau) | `specs/modules/node/core-kafka.md` |

Service: `specs/trade-bot-mcrs-migration.md` và `specs/ai-agent-sdk-service-migration.md`.

## Spec tính năng, contract API và bản cũ

Bản sao từ `docs/superpowers/specs` (giữ nguyên bản gốc ở đó để không làm hỏng liên kết cũ):

| Thư mục | Nội dung |
|---|---|
| `specs/features/` | Spec tính năng và kiến trúc của dự án (KOC, user task screen, backend hardening) |
| `api-contracts/` | Hợp đồng API v1: `v1-common-profile.yaml`, `v1-breaking-change-matrix.md` |
| `archive/` | Bản đã thay thế, chỉ để tham khảo |

- `archive/2026-09-26-backend-clean-architecture-coding-standard.md`: **đã thay thế** bởi rule mới, không dùng làm chuẩn.
- Tradebot không chép sang đây: spec theo từng service ở `docs/superpowers/specs/tradebot/` (bắt đầu từ `README.md`), ADR ở `tradebot/decisions/`. Tài liệu quant-backtest đã xoá (2026-12-04).
- Design (`docs/designs/`) và review (`docs/reviews/`) chưa đưa vào.
