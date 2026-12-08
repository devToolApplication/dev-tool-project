# Tradebot: tổng quan hệ thống và lộ trình

- Ngày: 2026-12-04 (r6)
- Nhánh: `feature/20261202_tradebot_service` (repo cha và từng submodule)
- Thay cho: `2026-12-02-tradebot-design.md`, `tradebot-docs/` (roadmap, OPEN-ITEMS, frontend spec), `plans/2026-12-02-tradebot-roadmap.md`.

Tradebot tìm và kiểm chứng setup giao dịch trên dữ liệu nến Binance USDT-M. Người cấu hình rule và setup, hệ thống quét tín hiệu và backtest walk-forward, agent AI review và thử nghiệm khi người bấm nút. Duyệt setup chỉ do người.

## 1. Mỗi service một spec

Mỗi dòng giao được cho một AI riêng. AI đó đọc file spec của mình (mục 0 trong file liệt kê tài liệu bắt buộc) và mục 2–3 của file này để biết hợp đồng với service khác.

| Service | Repo | Spec | Phase | Plan |
|---|---|---|---|---|
| `trade-bot-mcrs` | `services/trade-bot-mcrs` | [trade-bot-mcrs/README.md](trade-bot-mcrs/README.md) + các file module cùng thư mục | 0–6 | [migration](../../plans/2026-12-04-trade-bot-mcrs-migration.md), [P0](../../plans/2026-12-04-tradebot-p0-marketdata.md), [P1](../../plans/2026-12-04-tradebot-p1-rule-signal.md), [P2](../../plans/2026-12-04-tradebot-p2-backtest.md), [P3](../../plans/2026-12-04-tradebot-p3-ai.md) |
| `dev-tool-web` | `web/dev-tool-web` | [dev-tool-web/README.md](dev-tool-web/README.md) + [mockups](dev-tool-web/mockups/README.md) | 4–5 | [P4](../../plans/2026-12-04-tradebot-web-p4.md), [P5](../../plans/2026-12-04-tradebot-web-p5.md) |
| `ai-agent-mcrs` | `services/ai-agent-mcrs` | [ai-agent-mcrs.md](ai-agent-mcrs.md) | 3 | [plan](../../plans/2026-12-04-tradebot-ai-agent-mcrs.md) |
| `ai-agent-sdk-service` | `services/ai-agent-sdk-service` | [ai-agent-sdk-service.md](ai-agent-sdk-service.md) | 3 | [plan](../../plans/2026-12-04-tradebot-ai-agent-sdk-service.md) |
| `tradebot-mcp` (MCP server mới) | `services/mcp-platform/tradebotmcp` | [tradebot-mcp.md](tradebot-mcp.md) | 3 | [plan](../../plans/2026-12-04-tradebot-mcp.md) |
| `job-service` | `services/job-service` | [job-service.md](job-service.md) | 0, 4 | [plan](../../plans/2026-12-04-tradebot-job-service.md) |
| `server-install` | `infra/server-install` | [server-install.md](server-install.md) | trước khi deploy Phase 0; client AI trước Phase 3 | [plan](../../plans/2026-12-04-tradebot-server-install-realm.md) |
| core Java 1.0.0 | `libs/core-java` | `docs/standards/specs/modules/java/core-common.md` (lỗi validate trong `data`), `core-client.md` | trước Phase 0 | [plan](../../plans/2026-12-04-core-java-1-0-0.md) |

Quyết định dùng chung: [ADR-001](decisions/ADR-001-ai-agent-integration.md) (tích hợp AI), [ADR-002](decisions/ADR-002-service-auth-corelib.md) (đã thay bằng `core-client` 1.0.0).

Chuẩn dùng chung cho mọi service: `docs/standards/README.md`. Response theo envelope của core 1.0.0: thành công `{traceId, path, status, data}`, lỗi `{traceId, path, status, errorCode, errorMessage}` (lỗi validate có thêm `data.errors[]`).

## 2. Luồng giữa các service

```
dev-tool-web ──(token người dùng)──► trade-bot-mcrs /v1/**
job-service ──POST /v1/internal/pipeline/tick──► trade-bot-mcrs ──► Binance UM (REST, kho file, websocket)
trade-bot-mcrs ──POST /v1/internal/sdk/tasks/runs──► ai-agent-mcrs ──► ai-agent-sdk-service (chạy agent)
agent tradebot-analyst ──MCP tool (jobId)──► tradebot-mcp ──/v1/** + X-AI-Job-Id (client trade-bot-ai)──► trade-bot-mcrs
ai-agent-sdk-service ──POST /v1/internal/ai-jobs/{id}/callback (client ai-agent-mcrs)──► trade-bot-mcrs
trade-bot-mcrs ──STOMP (trạng thái AI job, nến live)──► dev-tool-web
```

## 3. Hợp đồng giữa các service

| Bên gọi | Bên nhận | Endpoint | Token / role | Định nghĩa ở |
|---|---|---|---|---|
| `dev-tool-web` | tradebot | `/trade-bot-mcrs/v1/**` | người dùng; `TRADE_BOT_VIEWER`/`OPERATOR`/`ADMIN` | các module của tradebot; bảng API ở [dev-tool-web/README.md](dev-tool-web/README.md) |
| `job-service` | tradebot | `POST /trade-bot-mcrs/v1/internal/pipeline/tick` | client job-service; `TRADE_BOT_SERVICE` | [trade-bot-mcrs/signal.md](trade-bot-mcrs/signal.md) §11.0, [job-service.md](job-service.md) |
| tradebot | `ai-agent-mcrs` | `POST /v1/internal/sdk/tasks/runs`, `GET …/{taskId}`, `POST …/{taskId}/cancel` | client `trade-bot-mcrs`; `AI_AGENT_SERVICE` | [ai-agent-mcrs.md](ai-agent-mcrs.md) §2.1 |
| `ai-agent-mcrs` | `ai-agent-sdk-service` | `POST /v1/internal/ai/tasks/runs/{taskId}/cancel` | client `ai-agent-mcrs`; `AI_SDK_SERVICE` | [ai-agent-sdk-service.md](ai-agent-sdk-service.md) §1.1 |
| agent `tradebot-analyst` (trong `ai-agent-sdk-service`) | `tradebot-mcp` | MCP Streamable HTTP `/mcp`, tool `tradebot_*` có tham số `jobId` | header `Authorization: Bearer ${TRADEBOT_MCP_TOKEN}` | [tradebot-mcp.md](tradebot-mcp.md), [ai-agent-sdk-service.md](ai-agent-sdk-service.md) §1.3 |
| `tradebot-mcp` | tradebot | API cho AI dưới `/trade-bot-mcrs/v1/**`, header `X-AI-Job-Id` bắt buộc | client `trade-bot-ai`; `TRADE_BOT_AI` | [trade-bot-mcrs/aijob.md](trade-bot-mcrs/aijob.md) §13.8, [security.md](trade-bot-mcrs/security.md) §14 |
| `ai-agent-sdk-service` | tradebot | `POST /trade-bot-mcrs/v1/internal/ai-jobs/{id}/callback` | credentials client `ai-agent-mcrs` trong `callbackAuthSecretCode`; `TRADE_BOT_SERVICE` | [trade-bot-mcrs/aijob.md](trade-bot-mcrs/aijob.md) |

Mọi service, kể cả tradebot, đặt API nội bộ ở `/v1/internal/**` theo rule Keycloak mục 5 (chốt 2026-12-04).

Quyền giao diện ↔ role (một-một): `TRADE_BOT_READ` ↔ `TRADE_BOT_VIEWER`, `TRADE_BOT_RUNTIME_OPERATE` ↔ `TRADE_BOT_OPERATOR`, `TRADE_BOT_CONFIG_WRITE` ↔ `TRADE_BOT_ADMIN`.

## 4. Lộ trình

| Phase | Nội dung chính | Cần xong trước | Kết quả dùng được |
|---|---|---|---|
| 0 | Nền tảng, đồng bộ nến Binance | core 1.0.0, Keycloak | Có dữ liệu M15 đầy đủ, cập nhật liên tục |
| 1 | Rule engine, setup, quét tín hiệu | 0 | Setup trong DB sinh tín hiệu đúng |
| 2 | Backtest QUICK và walk-forward | 1 | Biết setup nào ổn định |
| 3 | API cho AI, tích hợp `ai-agent-mcrs` | 2 | Agent tự review, thử nghiệm, trả lời thảo luận |
| 4 | Giao diện đợt 1 và các nút gọi AI | 3 | Đọc báo cáo, bình luận, bấm nút để AI làm |
| 5 | Giao diện đợt 2: chart, soạn rule, khám phá | 4 | Kiểm chứng phương pháp trên chart, tạo phiên từ ý tưởng |
| 6 | Mở rộng | 5 | Chọn dần theo nhu cầu |

Khung giao diện Phase 4 (gỡ `quant-backtest`, route, màn hình setup) làm song song được với Phase 3; các nút gọi AI chờ Phase 3.

Code P1 hiện có (instrument, sync nến REST) viết trên core-lib `0.0.41`, có handler lỗi riêng và Redis trong test E2E. Việc đầu tiên của Phase 0 là chuyển sang core 1.0.0 theo `docs/standards/specs/trade-bot-mcrs-migration.md` (plan `plans/2026-12-04-trade-bot-mcrs-migration.md`).

### Phase 0: Nền dữ liệu

Dữ liệu nến M15 đầy đủ, đúng, cập nhật liên tục cho các coin USDT-M perpetual đang bật.

- **tradebot** ([marketdata.md](trade-bot-mcrs/marketdata.md)): `instruments`, `candles_m15` (mỗi document một ngày, ghi theo vị trí, đọc–sửa–ghi có `version`), `candles_live`; API admin coin, tự lấy thông tin từ `exchangeInfo`; tải lịch sử từ `data.binance.vision` (kiểm SHA-256) rồi REST cho phần cuối; websocket (nến đang chạy vào `candles_live` mỗi 5 giây, nến đóng ghi ngay); giới hạn weight 1200/phút, xử lý 429/418; dựng H1/H4/D1 từ M15; endpoint `tick` (sync trước, quét sau; Phase 0 chỉ có sync).
- **job-service**: job `tradebot-tick` mỗi 15 phút.
- **server-install**: role, group, client `trade-bot-mcrs` và client job-service; Secret K8s.

Cổng hoàn thành:
- [ ] 100 coin tải đủ lịch sử từ ngày niêm yết, gồm ít nhất 3 coin đã bị gỡ khỏi sàn.
- [ ] Chạy liên tục 7 ngày: không nến chưa đóng nào lọt vào `candles_m15`, không chỗ trống chưa giải thích, không bị 418.
- [ ] Chạy sync và backfill hai lần cho ra DB giống hệt nhau.
- [ ] Nến đóng có trong DB dưới 5 giây sau mốc 15 phút khi websocket chạy bình thường.

### Phase 1: Rule engine và quét tín hiệu

- **tradebot** ([rule.md](trade-bot-mcrs/rule.md), [setup.md](trade-bot-mcrs/setup.md), [signal.md](trade-bot-mcrs/signal.md)): `rules`, `setups`, `signals`; phiên bản bất biến, tham chiếu `code@version` kèm `paramOverrides`; rule engine đa khung (`GROUP`/`NOT`/`SEQUENCE`, facts theo alias, chống nhìn trước); bộ rule gốc `PIVOT_LEVEL_TOUCH`, `CANDLE_ENGULFING`, `CANDLE_PIN_BAR`, `RSI_THRESHOLD`, `PRICE_MA`, `MA_MA`, `MA_SLOPE`; rule lọc `VOL_REGIME`, `HTF_TREND`, `SESSION_TIME` (chưa thiết kế, xem mục 5); exit planner; quét trong `tick`, vòng đời `PENDING_ENTRY` → `EXPIRED`/`INVALIDATED`, theo dõi kết quả giả lập; xem trước rule `POST /v1/rules/preview`; ước lượng số tín hiệu; catalog API; lỗi validate trả envelope 400 với `data.errors[]`.

Cổng hoàn thành:
- [ ] Test chống nhìn trước pass cho mọi evaluator và một cây setup mẫu.
- [ ] H1/H4/D1 khớp dữ liệu chuẩn; nến khung lớn thiếu dữ liệu bị đánh dấu `incomplete`.
- [ ] Gọi quét hai lần không sinh tín hiệu trùng; dữ liệu cũ trả `STALE_DATA`.
- [ ] Quét 20 setup × 100 coin dưới 5 giây.
- [ ] Xem trước một setup 6 tháng H1 trên một coin dưới 2 giây.

### Phase 2: Backtest và kiểm chứng

- **tradebot** ([backtest.md](trade-bot-mcrs/backtest.md)): simulator dùng chung với quét (vào ở giá mở nến kế tiếp, nến chạm cả SL lẫn TP tính SL, phí và trượt giá theo coin); tài khoản theo coin và tài khoản chung (tối đa 10 lệnh mở, rủi ro 1%); QUICK và WALK_FORWARD 24/6/6 lăn, dò ngẫu nhiên tối đa 200 bộ, chọn theo Calmar; ngưỡng ổn định ngoài mẫu; hàng đợi `backtest_runs` (lease, huỷ, timeout); bản đồ độ nhạy, mốc ngẫu nhiên, đoạn giữ lại cuối, đếm số phương án (chưa thiết kế, xem mục 5); phân tích lệnh thua; báo cáo JSON và HTML.

Cổng hoàn thành:
- [ ] Chạy lại cùng run (cùng seed, cùng dữ liệu) ra kết quả giống hệt.
- [ ] Phát lại dữ liệu qua luồng quét cho ra đúng tín hiệu như backtest QUICK.
- [ ] Walk-forward H1, 5 năm, 100 coin, 200 bộ tham số xong dưới 10 phút trên máy 8 nhân.
- [ ] Báo cáo có đủ bản đồ độ nhạy, mốc ngẫu nhiên và số phương án đã thử.

### Phase 3: API cho AI và tích hợp agent

- **tradebot** ([aijob.md](trade-bot-mcrs/aijob.md), [discussion.md](trade-bot-mcrs/discussion.md), [security.md](trade-bot-mcrs/security.md)): phiên thử nghiệm, ngân sách, bảng xếp hạng, so sánh; review có cấu trúc, từ chối bằng chứng không tồn tại; thảo luận, ghi chú setup, `threads/awaiting-ai`; giả thuyết trước mỗi lần chạy; `POST /v1/ai-jobs` với `REVIEW_RUN`, `REPLY_THREADS`, `COMPARE_RUNS` (OPERATOR) và `DRAFT_RULE`, `EXPLORE_IDEA` (ADMIN); ràng buộc theo `X-AI-Job-Id`, giới hạn cứng mỗi job, nhật ký theo job, playbook có phiên bản; trạng thái qua STOMP; callback; nút Dừng.
- **ai-agent-mcrs**: API nội bộ chạy/xem/huỷ task, agent `tradebot-analyst`, secret callback.
- **ai-agent-sdk-service**: API huỷ task; cấu hình MCP `tradebot` và tool bắt buộc cho agent.
- **tradebot-mcp**: MCP server bọc API cho AI của tradebot, giữ secret `trade-bot-ai`.
- **server-install**: client `trade-bot-ai`, role `TRADE_BOT_SERVICE` và `AI_SDK_SERVICE` cho `ai-agent-mcrs`, `AI_AGENT_SERVICE` cho `trade-bot-mcrs`; `tradebot-mcp-secret`, `TRADEBOT_MCP_TOKEN`.

Cổng hoàn thành:
- [ ] Job `REVIEW_RUN` chạy trọn vòng: review được lưu, mọi bằng chứng hợp lệ, callback đóng job.
- [ ] Job `EXPLORE_IDEA` tự tạo setup nháp, xem trước, backtest và dừng đúng khi hết ngân sách.
- [ ] Token `trade-bot-ai` bị từ chối khi thiếu hoặc sai `X-AI-Job-Id`, khi job đã kết thúc, khi gọi ngoài phạm vi loại job, khi gọi duyệt setup, khi gọi `/v1/internal/**`.
- [ ] Nút Dừng huỷ được task bên agent và các backtest đang chờ của job.

### Phase 4: Giao diện đợt 1 và các nút gọi AI

- **dev-tool-web**: gỡ `quant-backtest`; module `trade-bot` (route, menu, quyền); tổng quan; danh sách và chi tiết setup; báo cáo lần chạy kèm review của AI; thảo luận; nút `AI review`, `Gửi cho AI`, `AI trả lời các luồng chờ`; chip trạng thái job, nút Dừng, trang nhật ký agent; nút duyệt setup cần `TRADE_BOT_CONFIG_WRITE` và hộp xác nhận. Artboard: Main, SetupDetail, RunReport, TradeDrawer, Discussions, AiJobLog.
- **job-service**: gỡ module `quant-backtest`.

Cổng hoàn thành:
- [ ] Từ một lần chạy xong: bấm `AI review`, thấy trạng thái, đọc review, bình luận, bấm `Gửi cho AI`, thấy câu trả lời, không mở cửa sổ chat nào.
- [ ] Người dùng chỉ có `TRADE_BOT_READ` không thấy hoặc không bấm được nút gọi AI và nút duyệt.
- [ ] Không còn import hoặc route nào của `quant-backtest` ở web và job-service; build, lint, test sạch.

### Phase 5: Giao diện đợt 2

- **tradebot** ([chart.md](trade-bot-mcrs/chart.md)): API chart và nến live qua STOMP.
- **dev-tool-web**: chart nến với lệnh, tín hiệu, SL/TP và lớp xem trước rule; so sánh kèm `AI so sánh`; tín hiệu; trình soạn rule và setup kèm `AI soạn từ mô tả`; phiên thử nghiệm, heatmap độ nhạy, `Tạo phiên từ ý tưởng`; vận hành (instruments, đồng bộ nến, hàng đợi backtest, AI job). Artboard: Chart, RulePreview, Compare, Signals, Rules, Experiments, Operations, Instruments.

Cổng hoàn thành:
- [ ] Viết rule mới, xem trên chart, chỉnh tham số tới khi đánh dấu đúng chỗ, chạy QUICK backtest từ cùng màn hình.
- [ ] Gõ ý tưởng bằng lời, bấm `Tạo phiên từ ý tưởng`, nhận phiên có bảng xếp hạng và review mà không viết JSON.
- [ ] Chart 3 năm nến M15 của một coin cuộn mượt (đạt PERF trong spec giao diện).

### Phase 6: Mở rộng (chọn dần)

Lưới biến thể; chế độ SHADOW; Monte Carlo trên chuỗi lệnh; cây thử nghiệm; mẫu setup; thêm evaluator và mẫu nến; kết quả theo regime; replay từng nến; thông báo. Cổng hoàn thành đặt riêng khi bắt đầu.

### Để sau

Đặt lệnh thật (`/v1/internal/orders/process-pending`); thị trường ngoài Binance USDT-M.

## 5. Việc còn mở (toàn hệ thống)

Phải chốt hoặc thiết kế trước khi code phase tương ứng:

1. Các mục **[Đề xuất]** trong spec từng service chưa được chủ dự án xác nhận, gồm bảng giới hạn mặc định của AI job (aijob §13.8).
2. Rule lọc `VOL_REGIME`, `HTF_TREND`, `SESSION_TIME`; ước lượng số tín hiệu (Phase 1).
3. Bản đồ độ nhạy, mốc ngẫu nhiên, đoạn giữ lại cuối, đếm số phương án (Phase 2).
4. Schema review, thread, note; nội dung playbook, `allowedEndpoints`, `outputSchema` từng loại job (Phase 3).
5. Xác thực từ agent vào `tradebot-mcp` bằng token tĩnh cộng NetworkPolicy (**[Đề xuất]**, lệch rule service gọi service bằng Keycloak; [tradebot-mcp.md](tradebot-mcp.md) mục 3).
6. Plan chi tiết cho từng phase: chỉ có plan P1 (`plans/2026-12-02-tradebot-p1-*`, viết trên core-lib cũ) và plan migration. Plan các phase sau viết khi phase trước xong.

## Lịch sử

- r5 (2026-12-03): gộp bộ tradebot-docs (AI job, roadmap, giao diện, ADR).
- r6 (2026-12-04): tách một spec cho mỗi service; file này thay cho index cũ, roadmap và OPEN-ITEMS của bộ tradebot-docs và roadmap P1–P6 của plan.
