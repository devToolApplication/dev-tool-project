# T80 — Giao diện Trade Bot Admin, đợt 1 (Phase 4)

Mã TC: `WEB4-xxx`. Phạm vi: 6 màn hình đợt 1 trong `web/dev-tool-web` (feature `trade-bot`): Danh sách setup, Chi tiết setup, Báo cáo lần chạy (kèm Lệnh + ngăn chart lệnh), Hộp thảo luận, Nhật ký AI job.

## Quy ước chạy

- Spec nguồn: `docs/superpowers/specs/tradebot/dev-tool-web/README.md` (phần B), mockup `docs/superpowers/specs/tradebot/dev-tool-web/mockups/README.md`. Khi mockup khác spec, spec thắng.
- Hai chế độ chạy (đặt trong `web/dev-tool-web/src/enviroment/environment.ts`):
  - **Mock** (`tradeBotMock: true`, mặc định): `TradeBotMockInterceptor` trả dữ liệu mẫu. Dùng cho test tự động; không chứng minh khớp hợp đồng BE.
  - **BE thật** (`tradeBotMock: false`): FE ở `http://localhost:4200` gọi `trade-bot-mcrs` (`http://localhost:31002/trade-bot-mcrs`). Bắt buộc có CORS (BE đã đăng ký `CorsFilter`, đặt `CORS_ALLOWED_ORIGINS=http://localhost:4200`). Dev bỏ qua đăng nhập bằng tham số URL `?dangerously-skip-permissions` và `keycloak.enabled=false`; khi đó FE không gửi token, nên BE phải chạy với token giả (OIDC stub) hoặc đặt token trước.
- Dữ liệu BE thật cho nhóm này: 2 coin `BINANCE_UM:BTCUSDT`, `ETHUSDT` có nến M15 từ 2025-01-01; rule `RS_TIME`; setup `E2E_SELL`, `E2E_BUY` (H1, ATR stop 1.5, RR 2.0); experiment có run QUICK `DONE`, WALK_FORWARD `DONE` và một WALK_FORWARD `FAILED` (`NO_ELIGIBLE_WINDOW`). Cách seed: `02-test-data.md`.
- Viewport kiểm tra: desktop 1440×900 và mobile 375×812; hai theme sáng/tối. Mọi màn **không cuộn ngang**.
- Loại chạy: `local` = thao tác tay hoặc script Playwright trên FE+BE local; `repo` = test có sẵn trong repo (`npm run test` vitest, `npm run e2e` Playwright mock). Bảng dưới ghi file/tên test đang phủ.
- Ghi kết quả và bằng chứng (ảnh, request/response) vào bản sao `RUN-LOG-TEMPLATE.md`. Không ghi token hay mật khẩu.

### Tình trạng đã quan sát (2026-12-12, FE+BE thật)

Các case dưới đây đã có bản chạy thử ngày 2026-12-12; chạy lại để lấy bằng chứng chính thức. Case chưa từng chạy tay/BE thật ghi rõ `Chưa chạy`.

---

## 1. Danh sách setup — `/trade-bot/setups` (REQ-010, REQ-062)

### WEB4-001 Bảng setup hiện đủ cột và kết luận lần chạy mới nhất
- Ưu tiên: P0 · Loại: Pos/UI · Loại chạy: local, repo (`e2e/trade-bot-p4.spec.ts` "setup list → chi tiết setup")
- Điều kiện trước: BE có `E2E_SELL` (đã chạy) và `E2E_BUY` (chưa chạy).
- Bước:
  1. Mở `/trade-bot/setups`.
     → Mong đợi: 4 thẻ tổng quan (Setup đang duyệt, Lần chạy mới nhất ĐẠT, Tín hiệu thật 30 ngày, Luồng chờ AI); bảng có cột Mã setup, Bản, Trạng thái, Lần chạy mới nhất, CAGR, Thụt vốn, Coin lãi, Δ lần trước, Tín hiệu 30N, Chờ AI.
  2. Xem dòng `E2E_SELL`.
     → Mong đợi: tag "KHÔNG ĐẠT" (đỏ), mã run, danh sách check trượt dạng chữ (có nhãn dịch, **không** lộ khoá i18n kiểu `tradeBot.check.oosYears`); CAGR âm tô đỏ.
  3. Xem dòng `E2E_BUY`.
     → Mong đợi: ô "Chưa chạy", các số liệu là `—`; không lỗi console.
- Không được xảy ra: HTTP ≥ 400 trong tab Network; `TypeError` trong console; chữ `undefined`/`NaN`.

### WEB4-002 Lọc theo trạng thái, kết luận, hướng, luồng chờ AI
- Ưu tiên: P1 · Loại: Pos · Loại chạy: local
- Bước: chọn lần lượt bộ lọc Trạng thái = Nháp, Hướng = Bán, Kết luận = Đạt, Có luồng chờ AI.
  → Mong đợi: mỗi lần đổi, URL cập nhật tham số lọc, bảng tải lại đúng 1 request `GET /v1/setups/summary?...`; kết quả rỗng hiện trạng thái rỗng, không lỗi.
- Ô tìm "Tìm mã setup": gõ `E2E_B` → chỉ còn `E2E_BUY`.

### WEB4-003 Phân trang
- Ưu tiên: P2 · Loại: Bnd · Loại chạy: local
- Bước: đổi cỡ trang 10 → 5; nhấn trang kế.
  → Mong đợi: nhãn "1–2 / 2" đúng tổng; nút trang trước/sau bị vô hiệu ở biên; không cuộn ngang.

### WEB4-004 Bấm ô lần chạy mở Báo cáo lần chạy
- Ưu tiên: P0 · Loại: Pos · Loại chạy: local
- Bước: bấm mã run ở dòng `E2E_SELL`.
  → Mong đợi: chuyển tới `/trade-bot/runs/<runId>`; breadcrumb Home › Setup › `E2E_SELL` › `<runId>`.

### WEB4-005 Người chỉ có VIEWER không thấy nút AI
- Ưu tiên: P1 · Loại: Sec/UI · Loại chạy: local (BE thật, token `TRADE_BOT_VIEWER`)
- Bước: mở danh sách setup bằng token VIEWER.
  → Mong đợi: danh sách xem được; không có nút ✦ AI; nút Duyệt/Tắt ở chi tiết setup không có hoặc bị vô hiệu (REQ-060–065).

---

## 2. Chi tiết setup — `/trade-bot/setups/:code` (REQ-011, REQ-024, REQ-030)

### WEB4-010 Tổng quan: phiên bản, thật-vs-ngoài mẫu, ghi chú, lần chạy gần đây
- Ưu tiên: P0 · Loại: Pos/UI · Loại chạy: local, repo (`e2e/trade-bot-p4.spec.ts`)
- Bước: mở `/trade-bot/setups/E2E_SELL`.
  → Mong đợi: tiêu đề, tag "Nháp", dòng "Chưa có bản được duyệt · bản mới nhất v1 (Nháp)"; khối "Các phiên bản" liệt kê `v1`; khối "Thật so với ngoài mẫu" báo "Cần tối thiểu 30 tín hiệu (0/30)" khi chưa đủ tín hiệu; khối "Lần chạy gần đây" liệt kê 3 run kèm tag; 5 tab: Tổng quan, Các lần chạy (3), Cấu hình, Tín hiệu, Ghi chú.
- Không được xảy ra: HTTP 4xx/5xx khi tải `/setups/{code}`, `/setups/{code}/live-vs-backtest`.

### WEB4-011 Tab Cấu hình hiển thị spec của phiên bản
- Ưu tiên: P1 · Loại: Pos · Loại chạy: local
- Bước: tab Cấu hình, chọn `v1`.
  → Mong đợi: JSON spec (rule, entry, stopLoss, takeProfit, timeExit, guards, universe) hiển thị; **không** chứa các trường siêu dữ liệu `status`, `origin`, `approval`, `createdAt`; JSON hợp lệ (không báo lỗi cú pháp).
- Bước: sửa JSON thành sai cú pháp.
  → Mong đợi: báo lỗi kèm dòng:cột, không ném `TypeError`.

### WEB4-012 Tab Các lần chạy, Tín hiệu, Ghi chú
- Ưu tiên: P1 · Loại: Pos · Loại chạy: local
- Bước: mở lần lượt từng tab.
  → Mong đợi: Các lần chạy liệt kê 3 run (đúng chế độ, kết luận); Tín hiệu hiện danh sách (có thể rỗng); Ghi chú hiện "Chưa có ghi chú" khi chưa có — tab này chỉ đọc, không có ô nhập.

### WEB4-013 Hộp thoại Duyệt phiên bản
- Ưu tiên: P0 · Loại: Pos/Sec · Loại chạy: local (token ADMIN)
- Bước: bấm "Duyệt phiên bản…" → xem hộp thoại; xác nhận khi run chưa đạt.
  → Mong đợi: hộp thoại nêu điều kiện; khi vi phạm rào chắn, BE trả lỗi và FE liệt kê **từng điều kiện** vi phạm, setup vẫn `DRAFT`. Chỉ ADMIN thấy nút.
- Chưa chạy (cần run QUICK/WF đạt để duyệt thành công).

### WEB4-014 Tắt setup
- Ưu tiên: P1 · Loại: Pos · Loại chạy: local (token ADMIN)
- Bước: bấm "Tắt setup…", xác nhận.
  → Mong đợi: trạng thái chuyển `DISABLED`; hộp thoại có xác nhận; huỷ thì không đổi. Chưa chạy.

---

## 3. Báo cáo lần chạy — `/trade-bot/runs/:runId` (REQ-012, REQ-020–023, REQ-061–063)

### WEB4-020 Tiêu đề, kết luận và thẻ KPI đọc đúng từ RunResponse
- Ưu tiên: P0 · Loại: Pos/UI/Reg · Loại chạy: local, repo (`models/run/run.mapper.spec.ts`)
- Điều kiện: run QUICK `DONE` (`E2E_SELL`).
- Bước: mở `/trade-bot/runs/<runId>`.
  → Mong đợi: "E2E_SELL v1 · <runId>", tag KHÔNG ĐẠT; dòng "Chạy nhanh · 01/01/2025 → 01/12/2026 · 2 coin · xong lúc …"; chip check (xanh đạt / đỏ trượt) có nhãn dịch; thẻ CAGR, Thụt vốn, Coin có lãi, Số lệnh, Kỳ vọng R, Ổn định tham số có giá trị.
- Không được xảy ra: tiêu đề `v0 · undefined`; request `/runs/undefined/...`; `/setups//versions/0`.
- Hồi quy: lỗi đã gặp 2026-12-12 do FE đọc `runId`, `setupCode` phẳng thay vì `id`, `setup{code,version}`.

### WEB4-021 Run đang chạy / thất bại
- Ưu tiên: P1 · Loại: Neg · Loại chạy: local
- Bước: mở run WALK_FORWARD `FAILED` (`NO_ELIGIBLE_WINDOW`).
  → Mong đợi: banner "Lần chạy thất bại" kèm mã lỗi; không crash; nút so sánh/duyệt không dùng được.
- Bước (cần run đang chạy): mở run `RUNNING`.
  → Mong đợi: thanh tiến độ theo `progress.pct`, tự làm mới.

### WEB4-022 Tab Chỉ số, Theo coin, Phân tích lệnh thua
- Ưu tiên: P1 · Loại: Pos · Loại chạy: local
- Bước: mở lần lượt các tab.
  → Mong đợi: Chỉ số có đường vốn, theo năm, theo cửa sổ (WF), lý do thoát (SL/TP/TIME…) với % tổng 100; Theo coin có số lệnh, win%, avgR, totalR từng coin (BTC, ETH); Phân tích lệnh thua hiện các chiều và phát hiện; không HTTP lỗi.

### WEB4-023 Tab Lệnh: danh sách, phân trang, lọc
- Ưu tiên: P0 · Loại: Pos · Loại chạy: local, repo (`e2e/trade-bot-p4.spec.ts` "tab Lệnh")
- Điều kiện: run QUICK có 1154 lệnh.
- Bước: mở tab Lệnh.
  → Mong đợi: "1–50 / 1154"; cột Coin, thời gian vào/ra, giá vào/ra, lý do, thanh giữ, R; phân trang 5/10/20/50; request `GET /v1/runs/{id}/trades?page=0&size=50` 200.
- Bước: lọc "Chỉ thua"/theo coin/lý do thoát.
  → Mong đợi: URL đổi tham số; tổng đổi tương ứng.

### WEB4-024 Bấm dòng lệnh mở ngăn chart lệnh
- Ưu tiên: P0 · Loại: Pos/UI · Loại chạy: local, repo (`e2e/trade-bot-p4.spec.ts`)
- Bước: bấm một dòng lệnh.
  → Mong đợi: ngăn bên phải mở: chart nến quanh lệnh với đường giá vào, SL, TP, điểm thoát (`GET /v1/runs/{id}/trades/{instrumentId}/{n}` và `/overlays`, `GET /v1/charts/candles`); mũi tên chuyển sang lệnh kế/trước; Esc đóng; mobile mở toàn màn hình.
- Không được xảy ra: 404 `TRADE_NOT_FOUND` với lệnh có trong danh sách.

### WEB4-025 Tab Review AI khi chưa có review
- Ưu tiên: P1 · Loại: Pos · Loại chạy: local
- Bước: mở run chưa review.
  → Mong đợi: trạng thái rỗng "Chưa có review" + nút "✦ Review AI" (chỉ OPERATOR trở lên).
- Bước: bấm "✦ Review AI" (cần `ai-agent-mcrs` chạy; nếu không: ghi `BLOCKED`).
  → Mong đợi: tạo AI job `REVIEW_RUN`, chip "● AI đang review" kèm nút Dừng; khi xong hiện review có cấu trúc, chip bằng chứng bấm được → lọc tab Lệnh.

### WEB4-026 Comment vào một ý review → luồng Chờ AI
- Ưu tiên: P0 · Loại: Pos · Loại chạy: repo (`e2e/trade-bot-p4.spec.ts` "J chọn ý, C mở composer"), local khi có review
- Bước: chọn ý review (phím J), mở composer (C), gửi comment.
  → Mong đợi: `POST /v1/threads` 201; luồng xuất hiện ở cột phải với trạng thái "Chờ AI"; bộ đếm "Thảo luận (n)" tăng.

### WEB4-027 Dải header thu gọn khi cuộn quá KPI
- Ưu tiên: P2 · Loại: UI · Loại chạy: repo (`e2e/trade-bot-p4.spec.ts`)
- Bước: cuộn xuống quá thẻ KPI.
  → Mong đợi: dải header thu gọn hiện, chứa mã setup, kết luận và các số chính.

### WEB4-028 Các nút hành động trên header run
- Ưu tiên: P1 · Loại: Pos · Loại chạy: local
- Bước: bấm lần lượt "Báo cáo HTML", "So sánh với…", "Mở trên Chart", "Duyệt…".
  → Mong đợi: HTML mở tab mới (cần báo cáo đã tạo, nếu chưa thì tạo qua `POST /v1/runs/{id}/report`); So sánh mở `/trade-bot/runs/compare?a=<runId>`; Mở trên Chart mở `/trade-bot/chart` với lớp lệnh của run; Duyệt chỉ ADMIN.

---

## 4. Hộp thảo luận — `/trade-bot/discussions` (REQ-015, REQ-062)

### WEB4-030 Tải danh sách luồng với bộ lọc trạng thái mặc định
- Ưu tiên: P0 · Loại: Pos/Reg · Loại chạy: local, repo (`e2e/trade-bot-p4.spec.ts`)
- Bước: mở `/trade-bot/discussions`.
  → Mong đợi: gọi `GET /v1/threads?status=AWAITING_AI,AI_REPLIED&page=0&size=20` **trả 200** (BE nhận danh sách phân tách bằng dấu phẩy); luồng nhóm theo setup; mỗi nhóm có kết luận AI.
- Hồi quy: trước 2026-12-12 BE trả 400 vì `status` chỉ nhận một giá trị.

### WEB4-031 Lọc từng trạng thái và bộ đếm
- Ưu tiên: P1 · Loại: Pos · Loại chạy: local
- Bước: chọn "Chờ AI", "AI đã trả lời", "Đã chốt", "Tất cả".
  → Mong đợi: danh sách và số đếm khớp; không có luồng sai trạng thái.

### WEB4-032 Mở luồng, trả lời, chốt, mở lại
- Ưu tiên: P0 · Loại: Pos · Loại chạy: local (token OPERATOR)
- Bước: mở một luồng; viết tin nhắn; "Chốt"; "Mở lại".
  → Mong đợi: tin nhắn thêm vào; chốt → `RESOLVED`; mở lại → `AWAITING_AI`; token VIEWER không thấy nút. Chưa chạy.

### WEB4-033 Mobile: luồng toàn màn hình, Esc đóng
- Ưu tiên: P2 · Loại: UI · Loại chạy: repo (`e2e/trade-bot-p4.spec.ts`)
- Bước: viewport 375: mở một luồng, nhấn Esc.
  → Mong đợi: luồng chiếm toàn màn hình; Esc quay lại danh sách.

### WEB4-034 "AI trả lời các luồng chờ"
- Ưu tiên: P1 · Loại: Int · Loại chạy: local, `BLOCKED` nếu thiếu `ai-agent-mcrs`
- Bước: bấm nút AI trên hộp thảo luận khi có luồng `AWAITING_AI`.
  → Mong đợi: tạo AI job `ANSWER_THREADS`; chip tiến độ; khi xong luồng chuyển `AI_REPLIED`.

---

## 5. Nhật ký AI job — `/trade-bot/ai-jobs`, `/trade-bot/ai-jobs/:id` (REQ-063, REQ-064)

### WEB4-040 Danh sách AI job
- Ưu tiên: P1 · Loại: Pos · Loại chạy: local, repo (`e2e/trade-bot-p4.spec.ts`)
- Bước: mở `/trade-bot/ai-jobs`.
  → Mong đợi: bảng job (loại, đích, trạng thái, bắt đầu/kết thúc, số lời gọi); trạng thái rỗng khi chưa có; mở được chi tiết.

### WEB4-041 Chi tiết job: bước agent, lời gọi bị chặn tô đỏ
- Ưu tiên: P1 · Loại: Pos/Sec · Loại chạy: repo (mock), local khi có job thật
- Bước: mở chi tiết job có lời gọi `approve`.
  → Mong đợi: danh sách bước theo thời gian; lời gọi bị `AiJobGuardFilter` chặn tô đỏ kèm mã lỗi; nút Dừng chỉ khi `RUNNING` và chỉ OPERATOR trở lên.

### WEB4-042 Dừng AI job
- Ưu tiên: P1 · Loại: Pos · Loại chạy: local, `BLOCKED` nếu thiếu agent
- Bước: bấm Dừng ở job `RUNNING`.
  → Mong đợi: có xác nhận; job chuyển `CANCELLED`; không còn lời gọi mới.

---

## 6. Chung cho đợt 1

### WEB4-090 Không cuộn ngang ở mọi màn đợt 1
- Ưu tiên: P1 · Loại: UI/A11y · Loại chạy: repo (`e2e/trade-bot-p4.spec.ts` "không cuộn ngang"), local
- Bước: duyệt 6 màn ở 375 và 1440, theme sáng/tối.
  → Mong đợi: `scrollWidth <= clientWidth`; chữ đọc được ở cả hai theme (tương phản đạt 4.5:1).

### WEB4-091 Đa ngôn ngữ vi/en, không lộ khoá i18n
- Ưu tiên: P1 · Loại: UI · Loại chạy: local, repo (unit test i18n)
- Bước: đổi ngôn ngữ sang English rồi duyệt 6 màn.
  → Mong đợi: không có chuỗi dạng `tradeBot.xxx.yyy`; số/ngày theo locale.

### WEB4-092 Lỗi mạng và 401/403/5xx
- Ưu tiên: P1 · Loại: Neg/Sec · Loại chạy: local
- Bước: tắt BE rồi tải từng màn; dùng token hết hạn; dùng VIEWER cho thao tác ghi.
  → Mong đợi: thông báo lỗi dễ hiểu và nút thử lại; không trắng màn hình; 401 chuyển đăng nhập; 403 báo thiếu quyền.

### WEB4-093 Bàn phím và trình đọc màn hình
- Ưu tiên: P2 · Loại: A11y · Loại chạy: local
- Bước: dùng Tab/Shift+Tab, J/C trên báo cáo, Esc để đóng ngăn.
  → Mong đợi: thứ tự focus hợp lý, vòng focus nhìn thấy, nút icon có `aria-label`.

### WEB4-094 Test tự động trong repo pass 100%
- Ưu tiên: P0 · Loại: Reg · Loại chạy: repo
- Bước: `npm run test`; `npm run e2e` (mock).
  → Mong đợi: toàn bộ pass; build `ng build` không lỗi hay cảnh báo.

## Điều kiện kết thúc

Mọi case P0/P1 `PASS`, hoặc `BLOCKED` kèm điều kiện chặn (thiếu `ai-agent-mcrs`, thiếu token ADMIN/VIEWER, thiếu run đạt để duyệt). Không có case nào ghi `SKIPPED` thay cho `BLOCKED`.
