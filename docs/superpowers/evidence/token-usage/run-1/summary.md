# Token usage B6 E2E evidence

- Started: 2027-01-01T18:16:14.952Z
- Updated: 2027-01-01T18:17:41.111Z
- Evidence directory: (thư mục tạm lúc chạy)
- Web URL: http://localhost:4200/ai-agent/token-usage
- SDK URL: http://127.0.0.1:8080
- MCRS URL: http://127.0.0.1:31001/ai-agent-mcrs
- Keycloak URL: https://keycloak.169.58.153.62.nip.io/realms/develop_tool_realm
- Mongo test database: e2e_token_usage_d97688b603a6f896 on local tok-mongo; no connection string recorded
- Commits: sdk=b87ec10, mcrs=e4778f2, web=9fe7980a

| Case | Status | Reason / assertion |
|---|---|---|
| E2E-01 | NOT-RUN | PASS: internal route trả 401 khi thiếu token và 403 với user token. NOT-RUN: không có flow publish, agent/provider fixture cục bộ và service credential MCRS để trigger AI thật an toàn; không tạo task tính phí hay ghi dữ liệu. |
| E2E-02 | PASS | 7 ngày khớp API và phép tính Mongo độc lập; FAILED được tính, run không usage bị loại, múi giờ VN đúng. |
| E2E-03 | PASS | Filter provider/model, filter options không bị thu hẹp, tổng model và trạng thái loading khớp report thật. |
| E2E-04 | NOT-RUN | PASS: aggregation calls=3/reruns=2, step riêng, diagram version 4 và legacy ngoài sơ đồ. NOT-RUN: không gửi retry MCRS vì thiếu agent/provider test an toàn để chứng minh idempotency mà không tạo AI task thật. |
| E2E-05 | PASS | 401/403/200 and 400 for 91-day, invalid, reversed ranges; fixture unchanged and token totals 8/2/3/13. |
| E2E-06 | PASS | Dry-run không ghi; apply ghi context chính xác; apply lại updated=0; malformed bị skip; context cũ giữ nguyên; concurrent apply chỉ update một lần. |
| E2E-07 | PASS | Auth 401/403/200, version 4 giữ published XML sau draft, unpublish 409 và key lạ 404. |
| E2E-08 | FAIL | Expected the empty-state title for 2026-12-19..2026-12-25; actual page rendered zero-valued summary/chart/model panels instead. Evidence=(thư mục tạm lúc chạy)/screenshots/token-usage-empty.png; suspected src/app/features/ai-agent/pages/token-usage/token-usage.page.html:7. |
| E2E-09 | NOT-RUN | Không có user thật có AI_SDK_ADMIN nhưng thiếu AI_AGENT_READ; không giả lập role hay token theo yêu cầu. |

- Logs: (thư mục tạm lúc chạy)/logs (service logs when started; setup.log on startup failure), (thư mục tạm lúc chạy)/requests.jsonl
- Screenshots: (thư mục tạm lúc chạy)/screenshots
- Fatal setup issue: none
