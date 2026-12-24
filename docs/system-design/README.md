# Thiết kế tổng quan hệ thống

- Cập nhật: 2026-12-25
- Đây là điểm vào chung: hệ thống làm gì và các luồng được thiết kế ra sao. Quy trình cập nhật: skill `feature-flow` (`.agents/skills/feature-flow/SKILL.md`).
- Rule bắt buộc ở `docs/standards/`; kinh nghiệm và sự cố ở `docs/memory/`.
- Bản đầu dựng từ cấu trúc code và tài liệu có sẵn, chưa đối chiếu từng hành vi lúc chạy.

## Chức năng hệ thống

| Thành phần | Stack | Chức năng |
|---|---|---|
| `web/dev-tool-web` | Angular | Giao diện: `trade-bot`, `tool-mcrs`, `settings`, trang lỗi |
| `services/trade-bot-mcrs` | Java | Tradebot: `marketdata`, `rule`, `setup`, `signal`, `backtest`, `analysis`, `chart`, `discussion`, `aijob`, `mcp`, `tradingconfig`, `report`, `operations`, `secret` |
| `services/ai-agent-mcrs` | Java | Cổng giao việc cho AI agent: start/get/cancel task, theo dõi trạng thái, callback (`agenttask`) |
| `services/ai-agent-sdk-service` | Node.js | Chạy agent (Codex, Claude): `ai-task`, `agent-catalog`, `agent-runtime`, `runtime`, `mcp` |
| `services/job-service` | Node.js | Lập lịch và chạy job: `job-config`, `job-execution`, `job-run`, `outbound-auth`, `quant-backtest`, `secrets` |
| `services/file-mcrs` | Java | Upload, download, file công khai, cấu hình storage và secret storage |
| `services/novel-translate-service` | Node.js | Dịch truyện bằng AI: `novel`, `chapter`, `glossary`, `memory`, `quality`, `translation-job`, `source-piaotia`, MCP ngữ cảnh |
| `services/develop-tool-consumer` | Java | Kafka consumer, xử lý nền (chức năng cụ thể chưa xác minh: không tìm thấy controller/listener) |
| `services/mcp-platform` | YAML, Node.js | Catalog MCP cho Obot: Kubernetes, Facebook, Elasticsearch |
| `libs/develop-tool-core-lib` | Java | Core chung: common, starter, mongo, redis, client, kafka, flowable |
| `libs/develop-tool-nodejs-core-lib` | Node.js | Core chung cho service Node.js |
| `infra/server-install` | K8s | Triển khai cluster và platform |

## Liên kết giữa các service

```mermaid
flowchart LR
  WEB[dev-tool-web] --> TB[trade-bot-mcrs]
  WEB --> NT[novel-translate-service]
  JOB[job-service] --> TB
  TB --> AGW[ai-agent-mcrs] --> SDK[ai-agent-sdk-service]
  NT --> SDK
  SDK -- MCP --> TMCP[tradebot MCP] --> TB
  SDK -- MCP --> NT
  SDK -- callback --> TB
  SDK -- callback --> NT
```

Hợp đồng chi tiết của tradebot: [specs/tradebot/README.md](../superpowers/specs/tradebot/README.md) mục 2–3.

## Bảng luồng

| Luồng | Mã | Service | Cập nhật |
|---|---|---|---|
| [Ghi chú setup](flows/setup-note/design.md) | NOTE | trade-bot-mcrs, dev-tool-web | 2026-12-25 |

## Tài liệu thiết kế có từ trước

Chưa chuyển thành luồng. Khi làm tới luồng nào thì tạo thư mục trong `flows/` và dẫn link về đây.

- Tradebot (tín hiệu, backtest, AI job, chart): [docs/superpowers/specs/tradebot/](../superpowers/specs/tradebot/README.md)
- Giao việc cho AI agent: [docs/memory/flows/ai-agent-execute-call.md](../memory/flows/ai-agent-execute-call.md) (ghi chú 2026-12-08, tên service đích trong đó cần xác minh lại)
- Dịch truyện: [services/novel-translate-service/README.md](../../services/novel-translate-service/README.md)
- KOC, user task screen: [docs/standards/specs/features/](../standards/specs/features/)
