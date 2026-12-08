# Prompt viết test case E2E Tradebot theo phase

Mỗi lần chỉ giao một prompt cho agent. Câu giao việc mẫu:

> Đọc và làm đúng `docs/superpowers/prompts/tradebot-e2e-testcases/T02-marketdata.md`.

| Thứ tự | Prompt | File output | Phụ thuộc |
|---|---|---|---|
| 1 | [T00-environment.md](T00-environment.md) | 00-README, 01-local-environment, 02-test-data, RUN-LOG-TEMPLATE, 99-traceability (khung) | — |
| 2 | [T01-security-keycloak.md](T01-security-keycloak.md) | 70-security | T0 |
| 3 | [T02-marketdata.md](T02-marketdata.md) | 10-marketdata | T0 |
| 4 | [T03-rule-signal.md](T03-rule-signal.md) | 20-rule-signal | T2 |
| 5 | [T04-backtest.md](T04-backtest.md) | 30-backtest | T3 |
| 6 | [T05-ai-services.md](T05-ai-services.md) | 50-ai-agent-mcrs-sdk-mcp | T1 |
| 7 | [T06-aijob-discussion-chart.md](T06-aijob-discussion-chart.md) | 40-ai-job-backend | T4, T5 |
| 8 | [T07-job-service.md](T07-job-service.md) | 60-job-service | T2 |
| 9 | [T08-web-p4.md](T08-web-p4.md) | 80-web-p4 | T6 |
| 10 | [T09-web-p5.md](T09-web-p5.md) | 90-web-p5 | T8 |
| 11 | [T10-cross-flows.md](T10-cross-flows.md) | 95-cross-service-flows, chốt 99 và 00 | T0–T9 |

Chạy song song được, mỗi agent một prompt:
- T1, T2 và T7, sau khi T0 xong;
- T5, sau khi T1 xong.

Các prompt cùng ghi thêm vào `02-test-data.md` và `99-traceability.md` (mỗi prompt một mục riêng). Nếu chạy song song thì kiểm xem có ghi đè nhau không trước khi giao prompt tiếp theo.

Quy tắc chung nằm ở [00-common.md](00-common.md). Mọi prompt đều bắt agent đọc file này.
