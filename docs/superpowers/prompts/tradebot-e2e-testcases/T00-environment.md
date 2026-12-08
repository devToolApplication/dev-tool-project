# T0 — Môi trường local, dữ liệu chuẩn, khung bộ test

Đọc và tuân thủ `docs/superpowers/prompts/tradebot-e2e-testcases/00-common.md`. Prompt này chỉ dựng nền cho bộ test, chưa viết case nghiệp vụ.

**Đọc:**
- `docs/superpowers/specs/tradebot/README.md`
- `docs/superpowers/specs/tradebot/server-install.md`
- `docs/superpowers/specs/tradebot/trade-bot-mcrs/README.md` và `security.md`
- `docs/superpowers/plans/2026-12-04-tradebot-server-install-realm.md`
- `docs/superpowers/plans/2026-12-04-trade-bot-mcrs-migration.md`
- `infra/server-install/README.md` và `infra/server-install/clusters/devtool-vps/secrets/dev-tool-application/README.md` (chỉ đọc README, KHÔNG đọc hay chép giá trị trong các file secret)
- cấu hình chạy của từng service: trade-bot-mcrs, ai-agent-mcrs, ai-agent-sdk-service, mcp-platform/tradebotmcp, job-service, web/dev-tool-web

**Tạo trong `docs/superpowers/test-cases/tradebot/`:**
1. `00-README.md`:
   - mục lục các file nhóm (10, 20, 30, 40, 50, 60, 70, 80, 90, 95, 99), thứ tự chạy, tiền tố mã TC của từng file:
     MD, RS, BT, AI, AGT, JOB, SEC, WEB4, WEB5, FLOW;
   - định nghĩa PASS/FAIL/BLOCKED/SKIPPED (SKIPPED không bao giờ là pass);
   - định nghĩa ưu tiên P0/P1/P2 và các loại test.
2. `01-local-environment.md`: các bước PowerShell để dựng toàn bộ stack trên Windows.
   - Thành phần: MongoDB, Keycloak (dùng Keycloak dev trên cluster hay chạy local: chọn theo cấu hình hiện có và ghi lý do), trade-bot-mcrs, ai-agent-mcrs, ai-agent-sdk-service, tradebot-mcp, job-service, dev-tool-web.
   - Mỗi service ghi: port, lệnh chạy, tên biến môi trường cần có, nguồn lấy giá trị (`kubectl get secret … -o jsonpath`, Keycloak), health check, cách tắt.
   - Cách lấy token cho từng vai: VIEWER, OPERATOR, ADMIN, AI (trade-bot-ai), SERVICE (ai-agent-mcrs), JOB (job-service). Kèm lệnh decode payload để xem `azp`, `aud`, role.
   - Danh sách những gì có thể giả, và cách giả:
     - Binance qua WireMock: stub nào, đặt ở đâu;
     - agent AI giả cho trade-bot-mcrs;
     - STOMP giả và mock của web (`environment.tradeBotMock`).
   - Danh sách case nào BẮT BUỘC chạy thật: Binance thật, agent `tradebot-analyst` thật qua tradebot-mcp.
   - Cách xoá dữ liệu giữa các lần chạy, gồm cả lệnh Mongo để xoá từng collection của tradebot.
3. `02-test-data.md`: bộ dữ liệu nền.
   - Coin `BINANCE_UM:BTCUSDT`, `ETHUSDT`, `SOLUSDT`, kèm khoảng nến cần có.
   - Các user test.
   - Một mục trống cho mỗi nhóm (10…95) để các prompt sau điền vào.
   - Lệnh seed và xoá dữ liệu nền.
4. `RUN-LOG-TEMPLATE.md`:
   - thông tin chung: ngày, commit của từng repo, môi trường, ai chạy;
   - bảng `TC | Kết quả | Bằng chứng (lệnh + response rút gọn / ảnh / log) | Bug / ghi chú`;
   - mục tổng kết theo ưu tiên.
5. `99-traceability.md`: chỉ dựng khung, gồm danh sách mọi mục spec, REQ, API, SEC, PERF, NFR, kèm cột TC để trống. Các prompt sau sẽ điền cột TC.

**Xong khi:** người mới đọc `01-local-environment.md` dựng được stack và lấy được token của cả 6 vai mà không phải hỏi thêm.
