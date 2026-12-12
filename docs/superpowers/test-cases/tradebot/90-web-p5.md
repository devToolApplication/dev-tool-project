# T90 — Giao diện Trade Bot Admin, đợt 2 (Phase 5)

Mã TC: `WEB5-xxx`. Phạm vi: 8 màn hình đợt 2 của `web/dev-tool-web`: Chart, So sánh lần chạy, Tín hiệu, Thư viện rule, Xem rule trên chart, Phiên thử nghiệm, Coin và dữ liệu, Vận hành.

## Quy ước chạy

- Dùng chung quy ước, chế độ mock/BE thật, viewport, dữ liệu mẫu và cách ghi kết quả của [80-web-p4.md](80-web-p4.md) (phần "Quy ước chạy").
- Spec: `docs/superpowers/specs/tradebot/dev-tool-web/README.md` (phần B); mockup trong `mockups/README.md`. Spec thắng khi khác mockup.
- Nến realtime đi qua websocket STOMP `tradeBotWs` (`ws://localhost:31002/trade-bot-mcrs/ws`). Handshake cần token: ở chế độ dev không token, WebSocket trả 403 và giao diện phải rơi về "băng dự phòng", đó là hành vi đúng (WEB5-032).
- Giới hạn của BE cần biết khi viết dữ liệu test: xem trước rule tối đa 5000 nến kích hoạt (`PREVIEW_RANGE_TOO_LARGE`); phân trang tối đa 100; chart tối đa theo `CHART_MAX_BARS`.
- Case ghi `BLOCKED` khi thiếu `ai-agent-mcrs`, `tradebot-mcp` hoặc Binance (container dev không tới được `fapi.binance.com`, trả 451: các thao tác đồng bộ thật bị chặn, dùng nến seed).

---

## 1. Chart — `/trade-bot/chart` (REQ-025)

### WEB5-001 Mở chart với nến và chỉ báo
- Ưu tiên: P0 · Loại: Pos/UI · Loại chạy: local, repo (`e2e/trade-bot-p5.spec.ts` #1)
- Bước: mở `/trade-bot/chart?instrumentId=BINANCE_UM:BTCUSDT`.
  → Mong đợi: nến hiện; `GET /v1/charts/candles`, `/v1/charts/indicators` (mặc định `rsi:14,sma:50`) đều 200; chọn khung (M15…D1) tải lại đúng khung; không cảnh báo quá nhiều nến khi trong giới hạn.

### WEB5-002 Lớp lệnh của một run và lọc "Chỉ thua"
- Ưu tiên: P0 · Loại: Pos · Loại chạy: local, repo (#1)
- Bước: từ Báo cáo run bấm "Mở trên Chart"; bật "Chỉ thua".
  → Mong đợi: URL có `runId` và tham số lọc; marker lệnh đúng số lượng (`GET /v1/charts/overlays?runId&instrumentId&from&to` 200); lọc "Chỉ thua" giảm marker còn các lệnh `r < 0`; đổi URL, tải lại trang vẫn giữ trạng thái.

### WEB5-003 Lớp tín hiệu
- Ưu tiên: P1 · Loại: Pos · Loại chạy: local
- Bước: bật lớp tín hiệu cho một setup.
  → Mong đợi: `GET /v1/charts/signals` 200; marker đúng thời điểm; coin không có dữ liệu → trạng thái rỗng, không lỗi.

### WEB5-004 Cuộn/zoom nạp thêm nến lịch sử
- Ưu tiên: P2 · Loại: Bnd/Perf · Loại chạy: local
- Bước: kéo chart về trái tới đầu dữ liệu đã nạp.
  → Mong đợi: nạp thêm theo khối, có bộ nhớ đệm, không giật; hết dữ liệu thì dừng, không lặp request.

### WEB5-005 Coin chưa đồng bộ
- Ưu tiên: P1 · Loại: Neg · Loại chạy: local
- Bước: mở chart với coin không có nến.
  → Mong đợi: thông báo "chưa có dữ liệu" rõ ràng; không crash.

---

## 2. So sánh lần chạy — `/trade-bot/runs/compare?a=&b=` (REQ-014, REQ-065)

### WEB5-010 So sánh hai run đã xong
- Ưu tiên: P0 · Loại: Pos/Reg · Loại chạy: local, repo (#3)
- Điều kiện: hai run `DONE` (một QUICK, một WALK_FORWARD).
- Bước: mở `/trade-bot/runs/compare?a=<A>&b=<B>`.
  → Mong đợi: hai thẻ Lần chạy A/B (setup, mã run, kết luận, check trượt); bảng chỉ số (CAGR, Thụt vốn, Coin có lãi, Số lệnh, Kỳ vọng R, Ổn định) kèm chênh lệch B−A (xanh/đỏ theo "tốt hơn"); khối Tham số (0 khác nhau khi giống); đường vốn A so B; `GET /v1/comparisons?runA&runB` **trả 200** (không 500).
- Hồi quy: 2026-12-12 BE trả 500 (NPE) vì `liveParams = null` của run QUICK.

### WEB5-011 Một trong hai run chưa xong
- Ưu tiên: P1 · Loại: Neg · Loại chạy: local
- Bước: so sánh run `DONE` với run `FAILED`/`RUNNING`.
  → Mong đợi: BE trả 422 `RUN_NOT_DONE`; FE hiện thông báo dễ hiểu; không gọi `/setups//versions/0`.

### WEB5-012 Thiếu tham số URL hoặc run không tồn tại
- Ưu tiên: P2 · Loại: Neg · Loại chạy: local
- Bước: mở `/trade-bot/runs/compare` không có `a`/`b`; và với `b=run_khong_co`.
  → Mong đợi: hướng dẫn chọn run, hoặc 404 `RUN_NOT_FOUND` hiển thị thân thiện.

### WEB5-013 "✦ AI so sánh" → khối nhận xét
- Ưu tiên: P1 · Loại: Int · Loại chạy: repo (#3, mock), local `BLOCKED` nếu thiếu agent
- Bước: bấm "AI so sánh".
  → Mong đợi: tạo AI job `COMPARE_RUNS`; chip tiến độ; khi xong khối nhận xét (markdown) hiện.

---

## 3. Tín hiệu — `/trade-bot/signals` (REQ-017)

### WEB5-020 Danh sách tín hiệu đang mở
- Ưu tiên: P0 · Loại: Pos/Reg · Loại chạy: local, repo (#4)
- Bước: mở `/trade-bot/signals`.
  → Mong đợi: `GET /v1/signals?status=PENDING_ENTRY,ENTERED&size=50` **trả 200** (BE nhận nhiều trạng thái phân tách dấu phẩy); số "Chờ vào"/"Đã vào" đúng; danh sách rỗng hiện trạng thái rỗng.
- Hồi quy: trước 2026-12-12 BE trả 400 vì `status` chỉ nhận một giá trị.

### WEB5-021 Lọc setup/coin/trạng thái/kết quả/khoảng thời gian
- Ưu tiên: P1 · Loại: Pos · Loại chạy: local
- Bước: lọc theo `setup=E2E_SELL@1`, coin, trạng thái = EXPIRED, kết quả = LOSS, khoảng ngày.
  → Mong đợi: query tương ứng; kết quả đúng; sai định dạng (ví dụ `setup=@`) → thông báo 400 thân thiện.

### WEB5-022 Thật so với ngoài mẫu
- Ưu tiên: P1 · Loại: Pos · Loại chạy: local
- Bước: xem khối "Thật so với ngoài mẫu" của setup (cả ở Tín hiệu và Chi tiết setup).
  → Mong đợi: dòng Win%, avgR, totalR của live và ngoài mẫu từ `GET /v1/setups/{code}/live-vs-backtest`; `backtestOos = null` → cột ngoài mẫu là `—`; dưới 30 tín hiệu → ghi chú cỡ mẫu.

### WEB5-023 Tổng hợp tín hiệu thật 30 ngày
- Ưu tiên: P2 · Loại: Pos · Loại chạy: local
- Bước: gọi `GET /v1/signals/live-summary?days=30` và đối chiếu với thẻ "Tín hiệu thật 30 ngày".
  → Mong đợi: số khớp; `days` ngoài 1–365 được ép về biên.

### WEB5-024 Realtime: STOMP đẩy tín hiệu, ngắt → băng dự phòng
- Ưu tiên: P1 · Loại: Int · Loại chạy: repo (#4 STOMP giả), local có token
- Bước: STOMP giả đẩy tín hiệu; ngắt kết nối; nối lại.
  → Mong đợi: có dữ liệu mới khi đẩy; khi ngắt hiện băng "mất kết nối realtime" và làm mới định kỳ; nối lại → ẩn băng.

---

## 4. Thư viện rule — `/trade-bot/rules`, `/trade-bot/rules/:code` (REQ-018, REQ-040, REQ-065)

### WEB5-030 Danh sách rule và chi tiết
- Ưu tiên: P0 · Loại: Pos/Reg · Loại chạy: local
- Bước: mở `/trade-bot/rules`, chọn `RS_TIME`.
  → Mong đợi: danh sách rule (code, phiên bản, trạng thái); chi tiết có spec JSON, danh sách phiên bản (`GET /v1/rules/{code}/versions` → version, status, createdAt, createdBy); **không** có `TypeError` trong console khi mở trình soạn JSON.
- Hồi quy: lỗi `reading 'length'` trong `checkJsonSyntax` khi spec chưa tải.

### WEB5-031 Kiểm tra (validate), tạo, kích hoạt phiên bản
- Ưu tiên: P0 · Loại: Pos/Neg · Loại chạy: local (token ADMIN/OPERATOR)
- Bước: sửa spec hợp lệ → Kiểm tra; sửa sai (evaluator lạ) → Kiểm tra; Tạo; Kích hoạt.
  → Mong đợi: hợp lệ → không lỗi; sai → danh sách lỗi theo field; tạo → phiên bản mới `DRAFT`; kích hoạt → `ACTIVE`; JSON sai cú pháp → báo dòng:cột và **không** gửi request. Chưa chạy.

### WEB5-032 Catalog evaluator
- Ưu tiên: P1 · Loại: Pos/Reg · Loại chạy: local, repo (`models/rule/catalog.mapper` spec)
- Bước: mở bảng catalog trong trang rule.
  → Mong đợi: mỗi evaluator có tên, tham số (kiểu, giá trị mặc định), danh sách fact; không ô trống `undefined`.

### WEB5-033 "✦ AI soạn từ mô tả"
- Ưu tiên: P1 · Loại: Int · Loại chạy: repo (#5 mock), local `BLOCKED` nếu thiếu agent
- Bước: nhập mô tả, gửi.
  → Mong đợi: tạo AI job `DRAFT_RULE` (chỉ ADMIN theo `AGT-006`); xong thì mở bản nháp.

---

## 5. Xem rule trên chart — `/trade-bot/rules/:code/preview` (REQ-027, API-012)

### WEB5-040 Chạy xem trước từ rule đã lưu
- Ưu tiên: P0 · Loại: Pos/Reg · Loại chạy: local, repo (#2)
- Bước: mở `/trade-bot/rules/RS_TIME/preview`, chọn coin, khung, khoảng 1 tháng, bấm "Chạy xem trước".
  → Mong đợi: `POST /v1/rules/preview` 200 với body `{ref:{kind:'RULE',code,version}, instrumentId:'BINANCE_UM:…', from/to ISO}`; thấy số lần khớp, số nến đã quét, thời gian chạy; danh sách nhánh (alias, loại, số khớp, % đúng); marker khớp trên chart; `GET /v1/charts/candles` dùng `instrumentId` có tiền tố `BINANCE_UM:` (không 400).
- Không được xảy ra: `ref` bị gửi thành chuỗi; mốc thời gian dạng epoch.

### WEB5-041 Xem trước bản nháp chưa lưu (JSON tại chỗ)
- Ưu tiên: P0 · Loại: Pos/Neg · Loại chạy: repo (#2), local
- Bước: dán spec nháp → Chạy; sửa thành JSON hỏng → Chạy.
  → Mong đợi: nháp hợp lệ → có kết quả; hỏng → hiện "Dòng x:y — …" và không gửi request, kết quả cũ gắn nhãn "đã cũ".

### WEB5-042 Giới hạn 5000 nến
- Ưu tiên: P1 · Loại: Bnd/Neg · Loại chạy: local
- Bước: chọn khoảng 12 tháng với rule M15.
  → Mong đợi: BE trả 400 `PREVIEW_RANGE_TOO_LARGE`; FE hiện thông báo nêu giới hạn; khoảng mặc định là 1 tháng.

### WEB5-043 Xem trước setup nháp
- Ưu tiên: P1 · Loại: Pos · Loại chạy: local
- Bước: từ trình soạn setup chọn xem trước.
  → Mong đợi: `POST /v1/setups/preview` với `spec.kind = SETUP`; `kind=RULE` bị BE từ chối (field `spec.kind`). Chưa chạy.

### WEB5-044 Bật/tắt lớp phủ từng nhánh và mở sang Chart
- Ưu tiên: P2 · Loại: Pos · Loại chạy: local
- Bước: tắt/bật từng nhánh; bấm "Mở trên Chart".
  → Mong đợi: marker theo nhánh bật/tắt; chuyển sang Chart giữ coin, khung và `previewRef`.

---

## 6. Phiên thử nghiệm — `/trade-bot/experiments`, `/trade-bot/experiments/:id` (REQ-016, REQ-065)

### WEB5-050 Danh sách phiên và chi tiết
- Ưu tiên: P0 · Loại: Pos · Loại chạy: local
- Bước: mở danh sách, vào phiên `exp_…`.
  → Mong đợi: danh sách có ngân sách, số run, trạng thái; chi tiết có cấu hình walk-forward, tiêu chí, danh sách setup nháp, các run.

### WEB5-051 Bảng xếp hạng (leaderboard)
- Ưu tiên: P0 · Loại: Pos/Reg · Loại chạy: local, repo (`experiment` leaderboard mapper spec)
- Bước: mở phiên có run `DONE`.
  → Mong đợi: bảng có hạng, setup@bản, chế độ, Calmar, CAGR, Thụt vốn, kết luận, check trượt; **không** báo "Không tải được bảng xếp hạng"; `GET /v1/experiments/{id}/leaderboard?sort=calmar&limit=20` 200 đọc đúng `{variantsTried, items[]}`.
- Hồi quy: 2026-12-12 FE đọc mảng phẳng và `failedChecks` dạng chuỗi.

### WEB5-052 Tạo phiên, đặt ngân sách, ghi chú
- Ưu tiên: P1 · Loại: Pos/Neg · Loại chạy: local (token OPERATOR/ADMIN)
- Bước: tạo phiên mới (ngân sách ngoài 1–200 → lỗi); sửa ngân sách; thêm ghi chú.
  → Mong đợi: ngân sách ngoài biên bị chặn ở ô nhập; tạo thành công điều hướng sang chi tiết; ghi chú hiện ngay. Chưa chạy.

### WEB5-053 "Tạo phiên từ ý tưởng"
- Ưu tiên: P1 · Loại: Int · Loại chạy: repo (#5 mock), local `BLOCKED` nếu thiếu agent
- Bước: nhập ý tưởng, gửi.
  → Mong đợi: AI job `EXPLORE_IDEA` (chỉ ADMIN); chip tiến độ và nút Dừng; xong mở chi tiết phiên.

---

## 7. Coin và dữ liệu — `/trade-bot/instruments` (REQ-019)

### WEB5-060 Danh sách coin và trạng thái đồng bộ
- Ưu tiên: P0 · Loại: Pos · Loại chạy: local
- Bước: mở `/trade-bot/instruments`.
  → Mong đợi: bảng coin (mã, nguồn, active, trạng thái đồng bộ `READY`, tiến độ backfill, lần sync gần nhất, lỗi); thanh tiến độ theo `monthsDone/monthsTotal`.

### WEB5-061 Bật/tắt coin có xác nhận; API lỗi → công tắc trả về
- Ưu tiên: P0 · Loại: Pos/Neg · Loại chạy: repo (#6), local (token ADMIN)
- Bước: gạt công tắc active; xác nhận; lặp lại với API trả lỗi.
  → Mong đợi: có hộp xác nhận; `PATCH /v1/admin/instruments/{id}` 200 thì đổi; lỗi thì công tắc trả lại trạng thái cũ và báo lỗi.

### WEB5-062 Thêm coin
- Ưu tiên: P1 · Loại: Pos/Neg · Loại chạy: repo (#6), local `BLOCKED` khi không tới được Binance (451)
- Bước: thêm `BTCUSDT`; thêm mã sai.
  → Mong đợi: thành công → 201, `syncState.status = NEW`; mã sai → lỗi tại ô nhập, không đóng hộp thoại.

### WEB5-063 Đồng bộ lại (resync) và nhập CSV
- Ưu tiên: P1 · Loại: Pos · Loại chạy: local `BLOCKED` (cần Binance hoặc WireMock)
- Bước: "Đồng bộ lại" từ một mốc; nhập file CSV nến.
  → Mong đợi: `POST /v1/admin/instruments/{id}/resync` 202; trạng thái chuyển `RESYNC`; CSV hợp lệ thêm nến, sai định dạng báo dòng lỗi.

### WEB5-064 Nến live của coin
- Ưu tiên: P2 · Loại: Pos · Loại chạy: local
- Bước: xem giá/nến đang chạy của coin.
  → Mong đợi: `GET /v1/instruments/live?ids=…` luôn có ít nhất một id (không gọi rỗng → 400); coin chưa có nến live hiển thị `—`.

---

## 8. Vận hành — `/trade-bot/operations` (REQ-026, REQ-064)

### WEB5-070 Các khối sức khoẻ hệ thống
- Ưu tiên: P0 · Loại: Pos · Loại chạy: local, repo (#7)
- Bước: mở `/trade-bot/operations`.
  → Mong đợi: `GET /v1/admin/ops/overview` 200; các khối Websocket nến, Độ trễ p95, Coin dữ liệu chậm, Đồng bộ Binance (lần sync gần nhất, giới hạn 429/418, weight), Coin đồng bộ lỗi, Đang tải lịch sử, AI job đang chạy, Hàng đợi backtest, Lỗi gần đây; tự làm mới mỗi 10 giây.
- Đối chiếu: chỉ báo "Cần xử lý n lỗi" bằng số mục thật sự lỗi (ví dụ run `FAILED` trong "Lỗi gần đây"); không có lỗi giả.

### WEB5-071 Trạng thái Websocket khi không có token
- Ưu tiên: P2 · Loại: Int · Loại chạy: local
- Bước: chạy ở chế độ dev không token.
  → Mong đợi: "Mất kết nối" kèm nút "Nối lại"; không làm hỏng các khối khác.

### WEB5-072 Hàng đợi backtest và Huỷ run có xác nhận
- Ưu tiên: P0 · Loại: Pos · Loại chạy: repo (#7), local (token OPERATOR)
- Bước: tạo run, bấm Huỷ ở hàng đợi, xác nhận.
  → Mong đợi: hộp xác nhận; `DELETE /v1/runs/{id}` 200; run chuyển `CANCELLED`; bộ lọc Tất cả/Của AI/Của tôi đúng; hàng đợi trống hiện "Hàng đợi trống".

### WEB5-073 Bảng AI job gần đây
- Ưu tiên: P2 · Loại: Pos · Loại chạy: local
- Bước: xem bảng AI job và liên kết "Lịch sử AI job →".
  → Mong đợi: số liệu khớp `/trade-bot/ai-jobs`; liên kết đúng.

---

## 9. Chung cho đợt 2

### WEB5-090 Không cuộn ngang ở mọi màn đợt 2
- Ưu tiên: P1 · Loại: UI · Loại chạy: repo (#8), local
- Bước: duyệt 8 màn ở 375 và 1440, hai theme.
  → Mong đợi: `scrollWidth <= clientWidth`; chart co theo khung; tương phản đạt chuẩn.

### WEB5-091 CORS và gọi BE trực tiếp từ trình duyệt
- Ưu tiên: P0 · Loại: Int/Sec · Loại chạy: local
- Bước: từ `http://localhost:4200` gọi mọi màn ở chế độ BE thật, không dùng proxy; kiểm tra tab Network.
  → Mong đợi: preflight OPTIONS trả 200 kèm `Access-Control-Allow-Origin: http://localhost:4200` (không cần token); origin lạ không được cấp header; phản hồi chính cũng có header CORS.

### WEB5-092 Đa ngôn ngữ, lỗi mạng, quyền
- Ưu tiên: P1 · Loại: UI/Neg/Sec · Loại chạy: local
- Bước: làm lại các kiểm tra WEB4-091 và WEB4-092 cho 8 màn đợt 2; thao tác ghi bằng VIEWER.
  → Mong đợi: không lộ khoá i18n (ví dụ `tradeBot.check.oosYears`, `tradeBot.check.worstYearPct`); lỗi mạng có nút thử lại; VIEWER không thấy hoặc không dùng được hành động ghi.

### WEB5-093 Test tự động pass 100% và hợp đồng
- Ưu tiên: P0 · Loại: Reg · Loại chạy: repo
- Bước: `npm run test`; `npm run e2e`; script duyệt trang với BE thật (mock tắt) không phát sinh HTTP ≥ 400 hay lỗi console (trừ WebSocket 403 khi không token).
  → Mong đợi: toàn bộ pass.

## Điều kiện kết thúc

Mọi case P0/P1 `PASS`, hoặc `BLOCKED` kèm điều kiện chặn (thiếu agent, Binance 451, thiếu token theo vai trò). Các case ghi "Chưa chạy" phải được chạy trước khi nghiệm thu đợt 2.
