# Tradebot E2E — Traceability

Cột `TC` để trống là phần chờ prompt của nhóm tương ứng. Dòng marketdata bên dưới đã được T02 điền; giữ nguyên các mã đó khi hợp nhất prompt sau.

## Marketdata đã có test case

| Mục spec / REQ / API / SEC / NFR | TC |
|---|---|
| Marketdata §7.1 `instruments` schema, status, costs, tags | MD-001, MD-002, MD-003, MD-006, MD-007, MD-008, MD-009, MD-023 |
| Marketdata §7.2 daily bucket, 96 slots, `n`, `rev`, `version` | MD-017, MD-018, MD-024, MD-025, MD-027, MD-039, MD-043, MD-048 |
| Marketdata §7.2b `candles_live` | MD-026, MD-030, MD-033, MD-035 |
| API `POST /v1/admin/instruments` | MD-001, MD-002, MD-003, MD-004, MD-005, MD-010, MD-045 |
| API `PATCH /v1/admin/instruments/{id}` | MD-006, MD-007, MD-010, MD-029, MD-042 |
| API `POST /v1/admin/instruments/{id}/resync` | MD-012, MD-016, MD-042, MD-047 |
| API `POST /v1/admin/candles/import-csv` | MD-013, MD-046, MD-050 |
| API `GET /v1/instruments` | MD-008, MD-011 |
| API `GET /v1/instruments/{id}` | MD-009 |
| API `GET /v1/instruments/{id}/live` | MD-026, MD-030, MD-035 |
| API `GET /v1/instruments/live?ids=` | MD-030, MD-035 |
| API `POST /v1/internal/candles/sync` | MD-017, MD-018, MD-019, MD-020, MD-021, MD-022, MD-023, MD-024, MD-025, MD-036, MD-037, MD-038, MD-039, MD-043, MD-048, MD-053 |
| API `POST /v1/internal/pipeline/tick` | MD-014, MD-032 |
| Marketdata §10.2 create/listed/archive-only/not-found/patch/resync/import | MD-001..MD-013, MD-042, MD-046, MD-047, MD-050 |
| Marketdata §10.3 result statuses and 503 policy | MD-017, MD-019, MD-020, MD-021, MD-022, MD-025, MD-036..MD-038, MD-043, MD-048 |
| Marketdata §10.4 `MarketDataProvider` | MD-017, MD-019, MD-020, MD-021, MD-023, MD-034 |
| Marketdata §10.5 `ExchangeInfoRefresher` | MD-023 |
| Marketdata §10.6 archive monthly/daily/API tail/checksum/5 failures/pagination/parser/header/microseconds/invalid-row reload | MD-002, MD-014, MD-015, MD-016, MD-034, MD-040, MD-044, MD-049, MD-051, MD-052 |
| Marketdata §10.7 closed candle/server time/gap repair/max pages | MD-017, MD-018, MD-019, MD-024, MD-053 |
| Marketdata §10.8 archive protection/resync overwrite | MD-012, MD-018, MD-027, MD-039 |
| Marketdata §10.9 weight/weight-header/429/418/retry/timeout | MD-019, MD-020, MD-021, MD-034, MD-054 |
| Marketdata §10.10 `SeriesQualityChecker` | MD-031, MD-044 |
| Marketdata §10.11 H1/H4/D1 resample | MD-031 |
| Marketdata §10.12 tick schedule and sync-before-scan | MD-032 |
| Marketdata §10.14 WebSocket/live/lease/reconnect/health | MD-026, MD-027, MD-028, MD-029, MD-030, MD-033, MD-034, MD-035, MD-039, MD-041, MD-043, MD-055 |
| Security §14 `TRADE_BOT_VIEWER` / `OPERATOR` / `ADMIN` / `AI` / `SERVICE` | MD-010, MD-011, MD-012, MD-032, MD-035, MD-036, MD-042, MD-047 |
| Core envelope success/error and validation `data.errors[]` | MD-003, MD-004, MD-005, MD-008, MD-009, MD-010, MD-012, MD-025, MD-042, MD-046, MD-047, MD-050 |
| HTTP 400 / 401 / 403 / 404 / 409 / 502 / 503 | MD-003, MD-004, MD-005, MD-008, MD-009, MD-010, MD-011, MD-012, MD-020, MD-021, MD-022, MD-025, MD-032, MD-036, MD-042, MD-045, MD-046, MD-047, MD-048, MD-049, MD-050 |
| HTTP success status: create 201, PATCH 200, resync 202, CSV import 200, sync 200 | MD-001, MD-002, MD-006, MD-007, MD-012, MD-013, MD-017, MD-029, MD-034, MD-046 |
| Resync `from` required/date/future, state conflict, async enqueue and `historyStart` clamp | MD-047 |
| Plan Review Focus 1: concurrent WS/REST writes | MD-043 |
| Plan Review Focus 2: lease expiry and pod restart | MD-015, MD-029 |
| Plan Review Focus 3: onboardDate mid-month | MD-044 |
| Plan Review Focus 4: Binance server time | MD-017 |
| Plan Review Focus 5: missing exchangeInfo symbol | MD-023 |
| Plan Task 12 E2E flow | MD-001, MD-014, MD-017, MD-018, MD-021, MD-026, MD-033 |
| Plan Task 13 real Binance/dev operation | MD-034 |

## Khung các mục spec còn lại

Danh sách dưới đây lấy từ các tiêu đề trong spec Tradebot; prompt của từng nhóm sẽ bổ sung mã TC sau khi viết case.

| Mục spec / REQ / API / SEC / PERF / NFR | TC |
|---|---|
| `specs/tradebot/ai-agent-mcrs.md` §Spec service `ai-agent-mcrs`: phần cho tradebot | |
| `specs/tradebot/ai-agent-mcrs.md` §0. Dành cho AI nhận service này | |
| `specs/tradebot/ai-agent-mcrs.md` §1. Vai trò trong luồng | |
| `specs/tradebot/ai-agent-mcrs.md` §2. Việc cần làm | |
| `specs/tradebot/ai-agent-mcrs.md` §2.1 API nội bộ cho service gọi **[Đã chốt 2026-12-04]** | |
| `specs/tradebot/ai-agent-mcrs.md` §2.2 Khai báo agent `tradebot-analyst` | |
| `specs/tradebot/ai-agent-mcrs.md` §2.3 Secret cho callback | |
| `specs/tradebot/ai-agent-mcrs.md` §3. Kiểm thử | |
| `specs/tradebot/ai-agent-sdk-service.md` §Spec service `ai-agent-sdk-service`: phần cho tradebot | |
| `specs/tradebot/ai-agent-sdk-service.md` §0. Dành cho AI nhận service này | |
| `specs/tradebot/ai-agent-sdk-service.md` §1. Việc cần làm | |
| `specs/tradebot/ai-agent-sdk-service.md` §1.1 Huỷ task đang chạy **[Đã chốt 2026-12-04]** | |
| `specs/tradebot/ai-agent-sdk-service.md` §1.2 Callback (đã có, giữ nguyên) | |
| `specs/tradebot/ai-agent-sdk-service.md` §1.3 Cấu hình MCP của agent `tradebot-analyst` **[Đã chốt 2026-12-04: agent gọi tradebot qua MCP]** | |
| `specs/tradebot/ai-agent-sdk-service.md` §2. Kiểm thử | |
| `specs/tradebot/decisions/ADR-001-ai-agent-integration.md` §ADR-001: AI chạy qua nút trên giao diện, agent của `ai-agent-mcrs` tự gọi API tradebot | |
| `specs/tradebot/decisions/ADR-001-ai-agent-integration.md` §Bối cảnh | |
| `specs/tradebot/decisions/ADR-001-ai-agent-integration.md` §Quyết định | |
| `specs/tradebot/decisions/ADR-001-ai-agent-integration.md` §Loại job và nút tương ứng | |
| `specs/tradebot/decisions/ADR-001-ai-agent-integration.md` §Luồng | |
| `specs/tradebot/decisions/ADR-001-ai-agent-integration.md` §Hệ quả | |
| `specs/tradebot/decisions/ADR-001-ai-agent-integration.md` §Sửa đổi 2026-12-04 | |
| `specs/tradebot/decisions/ADR-002-service-auth-corelib.md` §ADR-002: Xác thực giữa các service dùng `develop-tool-core-lib`, không tạo service cấp key riêng | |
| `specs/tradebot/decisions/ADR-002-service-auth-corelib.md` §Bối cảnh | |
| `specs/tradebot/decisions/ADR-002-service-auth-corelib.md` §Quyết định | |
| `specs/tradebot/decisions/ADR-002-service-auth-corelib.md` §Việc kèm theo trong corelib | |
| `specs/tradebot/dev-tool-web/mockups/README.md` §Mockup giao diện Trade Bot Admin | |
| `specs/tradebot/dev-tool-web/mockups/README.md` §Bảng màn hình | |
| `specs/tradebot/dev-tool-web/mockups/README.md` §Luồng điều hướng chính | |
| `specs/tradebot/dev-tool-web/mockups/README.md` §Thành phần lặp lại | |
| `specs/tradebot/dev-tool-web/mockups/README.md` §Lưu ý | |
| `specs/tradebot/dev-tool-web/README.md` §Spec service `dev-tool-web`: module Trade Bot Admin | |
| `specs/tradebot/dev-tool-web/README.md` §Dành cho AI nhận service này | |
| `specs/tradebot/dev-tool-web/README.md` §Phần A. Nghiệp vụ (cho người đọc) | |
| `specs/tradebot/dev-tool-web/README.md` §A. Vấn đề | |
| `specs/tradebot/dev-tool-web/README.md` §A. Người dùng | |
| `specs/tradebot/dev-tool-web/README.md` §A. Mục tiêu của người dùng | |
| `specs/tradebot/dev-tool-web/README.md` §A. Trong phạm vi | |
| `specs/tradebot/dev-tool-web/README.md` §A. Ngoài phạm vi | |
| `specs/tradebot/dev-tool-web/README.md` §A. Thứ tự làm (đề xuất) | |
| `specs/tradebot/dev-tool-web/README.md` §A. Tiêu chí nghiệm thu | |
| `specs/tradebot/dev-tool-web/README.md` §Phần B. Spec để code | |
| `specs/tradebot/dev-tool-web/README.md` §Ràng buộc chung | |
| `specs/tradebot/dev-tool-web/README.md` §REQ-000 Nền tảng | |
| `specs/tradebot/dev-tool-web/README.md` §REQ-001 Menu | |
| `specs/tradebot/dev-tool-web/README.md` §Màn hình | |
| `specs/tradebot/dev-tool-web/README.md` §REQ-010 Danh sách setup — `/trade-bot/setups` (trang mặc định của `/trade-bot`) | |
| `specs/tradebot/dev-tool-web/README.md` §REQ-011 Chi tiết setup — `/trade-bot/setups/:code` | |
| `specs/tradebot/dev-tool-web/README.md` §REQ-012 Báo cáo lần chạy — `/trade-bot/runs/:runId` (màn hình trọng tâm) | |
| `specs/tradebot/dev-tool-web/README.md` §REQ-013 Danh sách lệnh và ngăn chart lệnh | |
| `specs/tradebot/dev-tool-web/README.md` §REQ-014 So sánh lần chạy — `/trade-bot/runs/compare?a=:runA&b=:runB` | |
| `specs/tradebot/dev-tool-web/README.md` §REQ-015 Hộp thảo luận — `/trade-bot/discussions` | |
| `specs/tradebot/dev-tool-web/README.md` §REQ-016 Phiên thử nghiệm — `/trade-bot/experiments` và `/trade-bot/experiments/:id` | |
| `specs/tradebot/dev-tool-web/README.md` §REQ-017 Tín hiệu — `/trade-bot/signals` | |
| `specs/tradebot/dev-tool-web/README.md` §REQ-018 Thư viện rule — `/trade-bot/rules` | |
| `specs/tradebot/dev-tool-web/README.md` §REQ-019 Coin và dữ liệu — `/trade-bot/instruments` | |
| `specs/tradebot/dev-tool-web/README.md` §REQ-020 Khung thảo luận (dùng trong Báo cáo lần chạy) | |
| `specs/tradebot/dev-tool-web/README.md` §REQ-021 Review AI | |
| `specs/tradebot/dev-tool-web/README.md` §REQ-022 Bằng chứng | |
| `specs/tradebot/dev-tool-web/README.md` §REQ-023 Chỗ gắn comment | |
| `specs/tradebot/dev-tool-web/README.md` §REQ-024 Ghi chú của setup | |
| `specs/tradebot/dev-tool-web/README.md` §REQ-025 Chart — `/trade-bot/chart` | |
| `specs/tradebot/dev-tool-web/README.md` §REQ-026 Vận hành — `/trade-bot/operations` (OPERATOR) | |
| `specs/tradebot/dev-tool-web/README.md` §REQ-027 Xem rule trên chart — `/trade-bot/rules/:code/preview` và tab "Xem trên chart" trong trình sửa | |
| `specs/tradebot/dev-tool-web/README.md` §Sửa cấu hình | |
| `specs/tradebot/dev-tool-web/README.md` §REQ-030 Duyệt và tắt setup | |
| `specs/tradebot/dev-tool-web/README.md` §REQ-040 Trình sửa JSON rule/setup | |
| `specs/tradebot/dev-tool-web/README.md` §Gọi AI bằng nút | |
| `specs/tradebot/dev-tool-web/README.md` §REQ-060 Mô hình AI job dùng chung | |
| `specs/tradebot/dev-tool-web/README.md` §REQ-061 AI review lần chạy | |
| `specs/tradebot/dev-tool-web/README.md` §REQ-062 AI trả lời thảo luận | |
| `specs/tradebot/dev-tool-web/README.md` §REQ-063 Chip trạng thái và nút Dừng | |
| `specs/tradebot/dev-tool-web/README.md` §REQ-064 Nhật ký AI job — `/trade-bot/ai-jobs` và `/trade-bot/ai-jobs/:id` | |
| `specs/tradebot/dev-tool-web/README.md` §REQ-065 Nút AI ở các màn hình khác | |
| `specs/tradebot/dev-tool-web/README.md` §Component dùng chung trong feature | |
| `specs/tradebot/dev-tool-web/README.md` §REQ-050 `trade-chart` | |
| `specs/tradebot/dev-tool-web/README.md` §REQ-051 Nến đang chạy realtime | |
| `specs/tradebot/dev-tool-web/README.md` §REQ-052 Component khác | |
| `specs/tradebot/dev-tool-web/README.md` §Hợp đồng API backend | |
| `specs/tradebot/dev-tool-web/README.md` §Bảo mật | |
| `specs/tradebot/dev-tool-web/README.md` §SEC-001 Danh tính | |
| `specs/tradebot/dev-tool-web/README.md` §SEC-002 Phân quyền | |
| `specs/tradebot/dev-tool-web/README.md` §SEC-003 Nội dung từ AI | |
| `specs/tradebot/dev-tool-web/README.md` §Hiệu năng | |
| `specs/tradebot/dev-tool-web/README.md` §PERF-001 Phân trang phía server | |
| `specs/tradebot/dev-tool-web/README.md` §PERF-002 Cập nhật dần | |
| `specs/tradebot/dev-tool-web/README.md` §PERF-003 Theo dõi run đang chạy | |
| `specs/tradebot/dev-tool-web/README.md` §PERF-004 Tải chart theo đoạn | |
| `specs/tradebot/dev-tool-web/README.md` §PERF-005 Mục tiêu | |
| `specs/tradebot/dev-tool-web/README.md` §Yêu cầu phi chức năng | |
| `specs/tradebot/dev-tool-web/README.md` §NFR-001 Gỡ bỏ `quant-backtest` | |
| `specs/tradebot/dev-tool-web/README.md` §NFR-002 Kiểm thử | |
| `specs/tradebot/dev-tool-web/README.md` §NFR-003 Tổ chức code | |
| `specs/tradebot/job-service.md` §Spec service `job-service`: phần cho tradebot | |
| `specs/tradebot/job-service.md` §0. Dành cho AI nhận service này | |
| `specs/tradebot/job-service.md` §1. Job `tradebot-tick` (cấu hình, không cần code mới) | |
| `specs/tradebot/job-service.md` §2. Gỡ module `quant-backtest` **[Đã chốt 2026-12-04]** | |
| `specs/tradebot/job-service.md` §3. Kiểm thử | |
| `specs/tradebot/README.md` §Tradebot: tổng quan hệ thống và lộ trình | |
| `specs/tradebot/README.md` §1. Mỗi service một spec | |
| `specs/tradebot/README.md` §2. Luồng giữa các service | |
| `specs/tradebot/README.md` §3. Hợp đồng giữa các service | |
| `specs/tradebot/README.md` §4. Lộ trình | |
| `specs/tradebot/README.md` §Phase 0: Nền dữ liệu | |
| `specs/tradebot/README.md` §Phase 1: Rule engine và quét tín hiệu | |
| `specs/tradebot/README.md` §Phase 2: Backtest và kiểm chứng | |
| `specs/tradebot/README.md` §Phase 3: API cho AI và tích hợp agent | |
| `specs/tradebot/README.md` §Phase 4: Giao diện đợt 1 và các nút gọi AI | |
| `specs/tradebot/README.md` §Phase 5: Giao diện đợt 2 | |
| `specs/tradebot/README.md` §Phase 6: Mở rộng (chọn dần) | |
| `specs/tradebot/README.md` §Để sau | |
| `specs/tradebot/README.md` §5. Việc còn mở (toàn hệ thống) | |
| `specs/tradebot/README.md` §Lịch sử | |
| `specs/tradebot/server-install.md` §Spec `server-install`: cấu hình realm Keycloak dạng code và Secret cho tradebot | |
| `specs/tradebot/server-install.md` §0. Dành cho AI nhận việc này | |
| `specs/tradebot/server-install.md` §1. Hiện trạng | |
| `specs/tradebot/server-install.md` §2. Cấu trúc thêm vào | |
| `specs/tradebot/server-install.md` §3. Realm role | |
| `specs/tradebot/server-install.md` §4. Group | |
| `specs/tradebot/server-install.md` §5. Client | |
| `specs/tradebot/server-install.md` §6. Áp cấu hình | |
| `specs/tradebot/server-install.md` §7. Secret của service | |
| `specs/tradebot/server-install.md` §8. Kiểm thử | |
| `specs/tradebot/trade-bot-mcrs/aijob.md` §Tradebot – Tích hợp AI: API cho AI và AI job (aijob) | AGT-001–AGT-061, AGT-140 |
| `specs/tradebot/trade-bot-mcrs/aijob.md` §7.11 `ai_jobs` | AGT-003, AGT-004, AGT-005, AGT-010, AGT-020 |
| `specs/tradebot/trade-bot-mcrs/aijob.md` §7.12 `ai_job_logs` | AGT-021, AGT-022, AGT-030 (AGT-Q1) |
| `specs/tradebot/trade-bot-mcrs/aijob.md` §7.13 `ai_playbooks` | AGT-001, AGT-002, AGT-032 |
| `specs/tradebot/trade-bot-mcrs/aijob.md` §13. API cho AI (role `TRADE_BOT_AI`) | RS-016, RS-020, RS-090, RS-110, RS-191, RS-221, RS-222 (phần rule/setup/signal) |
| `specs/tradebot/trade-bot-mcrs/aijob.md` §13.1 Catalog (để AI biết hệ thống có những gì) | RS-001, RS-002, RS-003 (`criteria-defaults`, `/instruments`: chưa phủ, RS-Q14); BT-001 (`criteria-defaults`) |
| `specs/tradebot/trade-bot-mcrs/aijob.md` §13.2 Rule và setup | RS-010–RS-017, RS-020, RS-030–RS-045, RS-110–RS-114, RS-221 (`live-vs-backtest`: chưa phủ, RS-Q14) |
| `specs/tradebot/trade-bot-mcrs/aijob.md` §13.3 Duyệt và tắt setup **[Đã chốt ADR-001: chỉ người duyệt, AI không có quyền]** | AGT-021, AGT-032, AGT-140; BT-110–BT-122, BT-125 |
| `specs/tradebot/trade-bot-mcrs/aijob.md` §13.4 Experiment và backtest | AGT-037 (giới hạn backtest, `hypothesis`); BT-002–BT-016, BT-020–BT-029, BT-090, BT-091, BT-150, BT-151 |
| `specs/tradebot/trade-bot-mcrs/aijob.md` §13.5 Lịch sử lệnh và phân tích lệnh thua | AGT-077 (đối chiếu số liệu bằng chứng); BT-070–BT-072, BT-080–BT-083 |
| `specs/tradebot/trade-bot-mcrs/aijob.md` §13.6 Báo cáo | BT-100–BT-103 |
| `specs/tradebot/trade-bot-mcrs/aijob.md` §13.7 Tín hiệu | RS-190, RS-191, RS-192, RS-193, RS-222 |
| `specs/tradebot/trade-bot-mcrs/aijob.md` §13.8 AI job: gọi AI bằng nút trên giao diện **[Đã chốt ADR-001]** | AGT-003–AGT-010, AGT-030–AGT-042, AGT-050–AGT-061, AGT-087, AGT-140, AGT-150 |
| `specs/tradebot/trade-bot-mcrs/aijob.md` §Hợp đồng API của AI job (giao diện gọi) | AGT-003–AGT-008, AGT-020, AGT-021, AGT-056, AGT-113, AGT-130 |
| `specs/tradebot/trade-bot-mcrs/aijob.md` §API-013 Tạo AI job | AGT-003–AGT-009 |
| `specs/tradebot/trade-bot-mcrs/aijob.md` §API-014 Xem AI job | AGT-020, AGT-040 |
| `specs/tradebot/trade-bot-mcrs/aijob.md` §API-015 Dừng AI job | AGT-041, AGT-056, AGT-057, AGT-058 |
| `specs/tradebot/trade-bot-mcrs/aijob.md` §API-016 Nhật ký AI job | AGT-021, AGT-022, AGT-042 |
| `specs/tradebot/trade-bot-mcrs/aijob.md` §API-017 Realtime AI job | AGT-061, AGT-113 |
| `specs/tradebot/trade-bot-mcrs/backtest.md` §Tradebot – Backtest và thử nghiệm (backtest) | BT-001–BT-180 (toàn bộ nhóm 30) |
| `specs/tradebot/trade-bot-mcrs/backtest.md` §7.6 `experiments` | BT-002–BT-006, BT-063 |
| `specs/tradebot/trade-bot-mcrs/backtest.md` §7.7 `backtest_runs` (đồng thời là hàng đợi job) **[Đề xuất]** | BT-010, BT-016, BT-020–BT-029, BT-050, BT-052 |
| `specs/tradebot/trade-bot-mcrs/backtest.md` §7.8 `backtest_trades`: mỗi document chứa các lệnh của một (run, mã) **[Đề xuất]** | BT-041, BT-044, BT-047, BT-052, BT-070, BT-071 |
| `specs/tradebot/trade-bot-mcrs/backtest.md` §12. Backtest | BT-040–BT-065 |
| `specs/tradebot/trade-bot-mcrs/backtest.md` §12.1 Giả lập lệnh (dùng chung cho quét và backtest) | BT-041, BT-043, BT-046, BT-047, BT-140, BT-141 |
| `specs/tradebot/trade-bot-mcrs/backtest.md` §12.2 Vốn và hai cách tính **[Đã chốt: xét cả hai]** | BT-042, BT-044, BT-045 |
| `specs/tradebot/trade-bot-mcrs/backtest.md` §12.3 Chỉ số | BT-040, BT-042, BT-045, BT-051 |
| `specs/tradebot/trade-bot-mcrs/backtest.md` §12.4 Chế độ chạy | BT-040, BT-050, BT-054–BT-058, BT-064, BT-112 |
| `specs/tradebot/trade-bot-mcrs/backtest.md` §12.5 Ngưỡng "ổn định" mặc định **[Đã chốt: mức vừa phải]** | BT-051, BT-053, BT-054, BT-055, BT-065 |
| `specs/tradebot/trade-bot-mcrs/backtest.md` §12.6 Hàng đợi và tài nguyên | BT-013–BT-015, BT-020–BT-029, BT-056, BT-059, BT-180 |
| `specs/tradebot/trade-bot-mcrs/chart.md` §Tradebot – Dữ liệu chart và realtime (chart) | AGT-100–AGT-106, AGT-110–AGT-112 |
| `specs/tradebot/trade-bot-mcrs/chart.md` §Hợp đồng API | |
| `specs/tradebot/trade-bot-mcrs/chart.md` §API-010 Dữ liệu chart | AGT-100–AGT-106 |
| `specs/tradebot/trade-bot-mcrs/chart.md` §API-011 Realtime | AGT-110, AGT-111, AGT-112 |
| `specs/tradebot/trade-bot-mcrs/discussion.md` §Tradebot – Review AI, thảo luận và ghi chú (discussion) | AGT-070–AGT-093 |
| `specs/tradebot/trade-bot-mcrs/discussion.md` §Hợp đồng API | |
| `specs/tradebot/trade-bot-mcrs/discussion.md` §API-002 Review AI | AGT-070–AGT-077 |
| `specs/tradebot/trade-bot-mcrs/discussion.md` §API-003 Thảo luận | AGT-080–AGT-089 |
| `specs/tradebot/trade-bot-mcrs/discussion.md` §API-004 Ghi chú của setup | AGT-085, AGT-090–AGT-093 |
| `specs/tradebot/trade-bot-mcrs/README.md` §Spec service `trade-bot-mcrs` | |
| `specs/tradebot/trade-bot-mcrs/README.md` §0. Dành cho AI nhận service này | |
| `specs/tradebot/trade-bot-mcrs/README.md` §1. Mục đích | |
| `specs/tradebot/trade-bot-mcrs/README.md` §2. Mục tiêu, không làm và thất bại | |
| `specs/tradebot/trade-bot-mcrs/README.md` §Mục tiêu | |
| `specs/tradebot/trade-bot-mcrs/README.md` §Không làm trong giai đoạn này | |
| `specs/tradebot/trade-bot-mcrs/README.md` §Thất bại dù hệ thống vẫn "chạy được" | |
| `specs/tradebot/trade-bot-mcrs/README.md` §3. Ràng buộc | |
| `specs/tradebot/trade-bot-mcrs/README.md` §4. Các hướng đã cân nhắc | |
| `specs/tradebot/trade-bot-mcrs/README.md` §5. Tổng quan kiến trúc | |
| `specs/tradebot/trade-bot-mcrs/README.md` §6. Khái niệm | |
| `specs/tradebot/trade-bot-mcrs/README.md` §7. Module | |
| `specs/tradebot/trade-bot-mcrs/README.md` §7.14 Collection đã có, giữ nguyên | |
| `specs/tradebot/trade-bot-mcrs/README.md` §15. Kiểm thử | BT-045, BT-047, BT-059, BT-140, BT-141, BT-150 (phần backtest) |
| `specs/tradebot/trade-bot-mcrs/README.md` §16. Vận hành | |
| `specs/tradebot/trade-bot-mcrs/README.md` §17. Cấu trúc code | |
| `specs/tradebot/trade-bot-mcrs/README.md` §18. Để người code tự quyết | |
| `specs/tradebot/trade-bot-mcrs/README.md` §19. Tóm tắt quyết định | BT-047 (mục 2, BT-Q14) |
| `specs/tradebot/trade-bot-mcrs/README.md` §20. Việc ở service khác | |
| `specs/tradebot/trade-bot-mcrs/README.md` §21. Việc còn mở | BT-060–BT-063 (mục 3: độ nhạy, mốc ngẫu nhiên, holdout, đếm phương án) |
| `specs/tradebot/trade-bot-mcrs/README.md` §Lịch sử | |
| `specs/tradebot/trade-bot-mcrs/rule.md` §Tradebot – Rule engine (rule) | RS-001–RS-098 |
| `specs/tradebot/trade-bot-mcrs/rule.md` §7.3 `rules` | RS-010, RS-011, RS-012, RS-015, RS-016, RS-017, RS-018, RS-035, RS-084, RS-143, RS-144 |
| `specs/tradebot/trade-bot-mcrs/rule.md` §8. Rule engine | RS-050–RS-084 |
| `specs/tradebot/trade-bot-mcrs/rule.md` §8.1 Hợp đồng | RS-066, RS-067, RS-068, RS-069, RS-093, RS-137 |
| `specs/tradebot/trade-bot-mcrs/rule.md` §8.2 Facts | RS-050, RS-056, RS-080, RS-081, RS-082, RS-083 |
| `specs/tradebot/trade-bot-mcrs/rule.md` §8.3 Rule ghép | RS-037, RS-080, RS-081, RS-082, RS-083 |
| `specs/tradebot/trade-bot-mcrs/rule.md` §8.4 Bộ rule gốc tối thiểu **[Đã chốt: bộ tối thiểu]** | RS-001, RS-021, RS-031–RS-034, RS-050–RS-065 |
| `specs/tradebot/trade-bot-mcrs/rule.md` §8.5 Compile và kiểm tra | RS-020, RS-030–RS-043, RS-045, RS-094 |
| `specs/tradebot/trade-bot-mcrs/rule.md` §8.6 Đường dẫn tham số (dùng cho search space) | RS-030, RS-039, RS-044, RS-113 |
| `specs/tradebot/trade-bot-mcrs/rule.md` §API xem trước rule | RS-090–RS-098 |
| `specs/tradebot/trade-bot-mcrs/rule.md` §API-012 Xem trước rule | RS-050–RS-098 (trọng tâm RS-080, RS-090–RS-098) |
| `specs/tradebot/trade-bot-mcrs/security.md` §Tradebot – Xác thực và quyền (security) | |
| `specs/tradebot/trade-bot-mcrs/security.md` §7.9 `audit_log` | BT-006, BT-110, BT-119, BT-122 (audit duyệt/tắt/ngân sách) |
| `specs/tradebot/trade-bot-mcrs/security.md` §7.10 ~~`api_keys`~~ (bỏ ở r2) | |
| `specs/tradebot/trade-bot-mcrs/security.md` §14. Xác thực và quyền **[Đã chốt: Keycloak, theo be-keycloak-authorization-rules.md]** | BT-118, BT-150, BT-151 (endpoint P2) |
| `specs/tradebot/trade-bot-mcrs/setup.md` §Tradebot – Setup: vào và thoát lệnh (setup) | RS-110–RS-119 |
| `specs/tradebot/trade-bot-mcrs/setup.md` §7.4 `setups` | RS-110, RS-111, RS-114, RS-143 |
| `specs/tradebot/trade-bot-mcrs/setup.md` §9. Setup: vào lệnh và thoát lệnh | RS-003, RS-091, RS-098, RS-113, RS-115, RS-116, RS-117, RS-140, RS-165, RS-166 |
| `specs/tradebot/trade-bot-mcrs/setup.md` §API cho giao diện: tổng hợp setup | BT-130, BT-131 |
| `specs/tradebot/trade-bot-mcrs/setup.md` §API-001 Tổng hợp setup | BT-130, BT-131 |
| `specs/tradebot/trade-bot-mcrs/signal.md` §Tradebot – Quét tín hiệu (signal) | RS-130–RS-207 |
| `specs/tradebot/trade-bot-mcrs/signal.md` §7.5 `signals` | RS-130, RS-134, RS-142, RS-143, RS-160–RS-170, RS-190, RS-193 |
| `specs/tradebot/trade-bot-mcrs/signal.md` §11. Quét tín hiệu | RS-130–RS-173 |
| `specs/tradebot/trade-bot-mcrs/signal.md` §11.0 API cho job: `POST /trade-bot-mcrs/v1/internal/pipeline/tick` (role `TRADE_BOT_SERVICE`) **[Đã chốt r2]** | RS-172, RS-173, RS-200–RS-207, RS-224 |
| `specs/tradebot/trade-bot-mcrs/signal.md` §11.1 API scan: `POST /trade-bot-mcrs/v1/internal/signals/scan` (role `TRADE_BOT_SERVICE` hoặc `TRADE_BOT_ADMIN`) | RS-130–RS-145, RS-160–RS-170, RS-223 |
| `specs/tradebot/trade-bot-mcrs/signal.md` §Hiệu năng | RS-146 |
| `specs/tradebot/tradebot-mcp.md` §Spec MCP server `tradebot-mcp` | |
| `specs/tradebot/tradebot-mcp.md` §0. Dành cho AI nhận service này | |
| `specs/tradebot/tradebot-mcp.md` §1. Vai trò | |
| `specs/tradebot/tradebot-mcp.md` §2. Gọi ra tradebot | |
| `specs/tradebot/tradebot-mcp.md` §3. Nhận vào từ agent | |
| `specs/tradebot/tradebot-mcp.md` §4. Danh sách tool | |
| `specs/tradebot/tradebot-mcp.md` §5. Đăng ký và triển khai | |
| `specs/tradebot/tradebot-mcp.md` §6. Kiểm thử | |

## Mục yêu cầu và hợp đồng

Các mã sau hiện có trong spec. Mã TC để trống cho prompt tương ứng điền; API marketdata đã được đối chiếu ở phần trên theo endpoint.

| Mục spec / REQ / API / SEC / PERF / NFR | TC |
|---|---|
| `API-001` — \| API-001 \| Tổng hợp setup \| [setup.md](../trade-bot-mcrs/setup.md) \| | BT-130, BT-131 |
| `API-002` — Hiển thị review có cấu trúc (hợp đồng ở API-002): | AGT-070–AGT-077 (backend) |
| `API-003` — \| API-003 \| Thảo luận \| [discussion.md](../trade-bot-mcrs/discussion.md) \| | AGT-080–AGT-089 |
| `API-004` — \| API-004 \| Ghi chú của setup \| [discussion.md](../trade-bot-mcrs/discussion.md) \| | AGT-090–AGT-093 |
| `API-010` — - Chỉ báo hiển thị PHẢI lấy từ API của engine (API-010), KHÔNG ĐƯỢC tự tính ở frontend. | AGT-100–AGT-106 (backend) |
| `API-011` — \| API-011 \| Realtime (STOMP) \| [chart.md](../trade-bot-mcrs/chart.md) \| | AGT-110–AGT-112 |
| `API-012` — \| API-012 \| Xem trước rule \| [rule.md](../trade-bot-mcrs/rule.md) \| | RS-050–RS-098 |
| `API-013` — - Giao diện: REQ-060 đến REQ-065, API-013 đến API-017, SEC-002 trong spec giao diện; mockup có các nút AI và màn hình `AiJobLog`. | AGT-003–AGT-009 (backend) |
| `API-014` — - Store `aiJobs` trong feature giữ job theo `target`, cập nhật qua STOMP (API-017); khi mất kết nối thì polling API-014 mỗi 5 giây. | AGT-020 (backend) |
| `API-015` — - **Dừng** gọi API-015; chip chuyển `STOPPED` khi server xác nhận. | AGT-056 (backend) |
| `API-016` — - Dòng thời gian (`app-timeline`) từng lời gọi của agent (API-016): thời điểm, method và đường dẫn, tóm tắt body, mã trả về, thời gian xử lý. ... | AGT-021, AGT-022, AGT-042 (backend) |
| `API-017` — - Giao diện: REQ-060 đến REQ-065, API-013 đến API-017, SEC-002 trong spec giao diện; mockup có các nút AI và màn hình `AiJobLog`. | AGT-061, AGT-113 (backend) |
| `NFR-001` — NFR-001 Gỡ bỏ `quant-backtest` | |
| `NFR-002` — NFR-002 Kiểm thử | |
| `NFR-003` — NFR-003 Tổ chức code | |
| `PERF-001` — PERF-001 Phân trang phía server | |
| `PERF-002` — - Tín hiệu mới hiện lên đầu bảng không cần tải lại (PERF-002). | |
| `PERF-003` — - Run đang `QUEUED`/`RUNNING`: hiện tiến độ (`app-realtime-progress-bar`) theo cách polling ở PERF-003; các tab bị khoá cho tới khi `DONE`. Ru... | |
| `PERF-004` — - Tải dữ liệu theo PERF-004. | |
| `PERF-005` — PERF-005 Mục tiêu | |
| `REQ-000` — REQ-000 Nền tảng | |
| `REQ-001` — REQ-001 Menu | |
| `REQ-010` — REQ-010 Danh sách setup — `/trade-bot/setups` (trang mặc định của `/trade-bot`) | |
| `REQ-011` — REQ-011 Chi tiết setup — `/trade-bot/setups/:code` | |
| `REQ-012` — REQ-012 Báo cáo lần chạy — `/trade-bot/runs/:runId` (màn hình trọng tâm) | |
| `REQ-013` — 4. **Lệnh**: xem REQ-013. | |
| `REQ-014` — 2. **Các lần chạy**: bảng mọi lần chạy của mọi phiên bản thuộc `code`, sắp mới nhất trước. Cột: phiên bản, chế độ, kết luận, CAGR, thụt vốn, %... | |
| `REQ-015` — REQ-015 Hộp thảo luận — `/trade-bot/discussions` | |
| `REQ-016` — REQ-016 Phiên thử nghiệm — `/trade-bot/experiments` và `/trade-bot/experiments/:id` | |
| `REQ-017` — 4. **Tín hiệu**: như REQ-017 nhưng lọc sẵn theo setup. | |
| `REQ-018` — REQ-018 Thư viện rule — `/trade-bot/rules` | |
| `REQ-019` — REQ-019 Coin và dữ liệu — `/trade-bot/instruments` | |
| `REQ-020` — **Bố cục hai cột trên màn hình rộng** (≥ 1280px): bên trái là các tab, bên phải là **khung Thảo luận** (REQ-020) luôn hiện. Màn hình hẹp hơn: ... | |
| `REQ-021` — 1. **Review AI** (tab mặc định), xem REQ-021. Nếu chưa có review: trạng thái rỗng "Chưa có review" kèm nút **AI review** (REQ-061). Khi đang c... | |
| `REQ-022` — - với tin nhắn của AI có đánh giá: hai khối **Dữ liệu ủng hộ** và **Dữ liệu không ủng hộ**, mỗi ý kèm bằng chứng bấm được (REQ-022). | |
| `REQ-023` — REQ-023 Chỗ gắn comment | |
| `REQ-024` — - Ghi chú của chủ dự án (REQ-024) mới nhất. | |
| `REQ-025` — REQ-025 Chart — `/trade-bot/chart` | |
| `REQ-026` — REQ-026 Vận hành — `/trade-bot/operations` (OPERATOR) | |
| `REQ-027` — - Nút **Xem trên chart** mở REQ-027 với bản đang sửa. | |
| `REQ-030` — Header: mã, trạng thái, phiên bản đang duyệt, nút **Duyệt phiên bản…** và **Tắt setup** (ADMIN, xem REQ-030 và SEC-002). Các tab (`app-tabs`, ... | |
| `REQ-040` — - Nút **Tạo phiên bản nháp mới** mở trình sửa JSON (CodeMirror có sẵn trong dự án, REQ-040). | |
| `REQ-050` — - Component `trade-chart` (REQ-050) hiển thị khoảng `[signalTime − 100 nến, exitTime + 30 nến]` theo khung kích hoạt. | |
| `REQ-051` — - Bấm thì mở ngăn chart dùng chung `trade-chart`, với facts và plan của tín hiệu; nếu tín hiệu còn mở thì cây nến cuối cập nhật realtime (REQ-... | |
| `REQ-052` — REQ-052 Component khác | |
| `REQ-060` — - Giao diện: REQ-060 đến REQ-065, API-013 đến API-017, SEC-002 trong spec giao diện; mockup có các nút AI và màn hình `AiJobLog`. | |
| `REQ-061` — - Hành động AI (REQ-061): **AI review** khi run chưa có review, **Review lại** khi đã có; chip trạng thái job (REQ-063) hiện cạnh nút khi đang... | |
| `REQ-062` — - Đầu trang: nút **AI trả lời các luồng chờ (N)** (REQ-062), chỉ hiện khi N > 0. | |
| `REQ-063` — - Hành động AI (REQ-061): **AI review** khi run chưa có review, **Review lại** khi đã có; chip trạng thái job (REQ-063) hiện cạnh nút khi đang... | |
| `REQ-064` — - Chi tiết phiên đang có job: chip trạng thái, nút **Dừng**, liên kết **Xem agent đã làm gì** (REQ-063, REQ-064). | |
| `REQ-065` — - Giao diện: REQ-060 đến REQ-065, API-013 đến API-017, SEC-002 trong spec giao diện; mockup có các nút AI và màn hình `AiJobLog`. | |
| `SEC-001` — SEC-001 Danh tính | |
| `SEC-002` — - Giao diện: REQ-060 đến REQ-065, API-013 đến API-017, SEC-002 trong spec giao diện; mockup có các nút AI và màn hình `AiJobLog`. | |
| `SEC-003` — SEC-003 Nội dung từ AI | |

## Giao diện web (đợt 1 và 2)

| REQ | TC |
|---|---|
| REQ-010, REQ-062 Danh sách setup | WEB4-001..WEB4-005 |
| REQ-011, REQ-024, REQ-030 Chi tiết setup | WEB4-010..WEB4-014 |
| REQ-012, REQ-013, REQ-020..023, REQ-061..063 Báo cáo lần chạy, Lệnh | WEB4-020..WEB4-028 |
| REQ-015 Hộp thảo luận | WEB4-030..WEB4-034 |
| REQ-063, REQ-064 AI job | WEB4-040..WEB4-042 |
| REQ-025 Chart | WEB5-001..WEB5-005 |
| REQ-014, REQ-065 So sánh lần chạy | WEB5-010..WEB5-013 |
| REQ-017 Tín hiệu | WEB5-020..WEB5-024 |
| REQ-018, REQ-040 Thư viện rule | WEB5-030..WEB5-033 |
| REQ-027, API-012 Xem rule trên chart | WEB5-040..WEB5-044 |
| REQ-016 Phiên thử nghiệm | WEB5-050..WEB5-053 |
| REQ-019 Coin và dữ liệu | WEB5-060..WEB5-064 |
| REQ-026, REQ-064 Vận hành | WEB5-070..WEB5-073 |
| Chung: không cuộn ngang, i18n, quyền, CORS, test tự động | WEB4-090..WEB4-094, WEB5-090..WEB5-093 |
