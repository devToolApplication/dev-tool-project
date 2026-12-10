# Thiết kế lại giao diện dev-tool-web, module Trade Bot

- Ngày: 2026-12-09. Trạng thái: **đã duyệt mockup, chờ duyệt plan**.
- Bổ sung cho spec chức năng [tradebot/dev-tool-web/README.md](tradebot/dev-tool-web/README.md) (REQ, SEC, PERF, NFR giữ nguyên). Tài liệu này chỉ ghi **giao diện và quyết định mới**; chỗ nào khác spec về bố cục thì theo tài liệu này, về hành vi, quyền, hợp đồng API thì theo spec.
- Mockup: canvas https://claude.ai/artifact/4W49eqbyGVvrPgDePrDwBJ (trang "Menu + 2 theme", "Đợt 1", "Đợt 2"). Bản xuất PNG/HTML: `tradebot/dev-tool-web/mockups/v2/`.

## 1. Vì sao làm lại

Commit `86cba5c` của `web/dev-tool-web` đã gỡ mọi feature, `app-table`, PrimeNG, `lightweight-charts`, `@stomp/stompjs`, `luxon` và token cũ. App chỉ còn khung (`app-shell`, `core`) và khoảng 60 component `app-*` thuần Angular. Trade Bot là module đầu tiên dựng lại trên nền này, nên cần chốt luôn giao diện chung (theme, menu, bảng) cho các module sau.

**Mục tiêu:** chủ dự án đọc báo cáo AI theo setup, kiểm chứng trên chart, trao đổi với AI ngay tại chỗ, nhanh hơn mở chat.
**Không làm:** trình kéo thả rule, đặt lệnh thật, thông báo ngoài app (giữ như spec).
**Phản mục tiêu:** giao diện "AI tím" tràn lan; bảng cuộn ngang ở 375px; số liệu không thẳng cột; trạng thái chỉ phân biệt bằng màu.

## 2. Các hướng đã cân nhắc

| Hướng | Được | Mất | Chọn |
|---|---|---|---|
| A. Sáng, tối giản (Swiss), chủ đạo indigo | Đọc lâu không mỏi, hợp bảng số | Kém "chất trading" | ✓ theme Sáng |
| B. Tối kiểu terminal, chủ đạo xanh lá | Hợp chart nến, nhìn lâu ban đêm | Dễ chói nếu lạm xanh | ✓ theme Tối |
| C. Khung tối, nội dung sáng | — | Hai hệ màu trong một màn, khó giữ tương phản | ✗ |

Chủ dự án chọn **giữ cả A và B song song**, chuyển bằng công tắc Sáng/Tối trên header.

Menu: đã so 3 kiểu (thanh module + menu nhóm; chọn module trên đầu + menu icon; menu ngang). Chủ dự án chọn **Menu 1: thanh module + menu nhóm gập được + tìm Ctrl K**, vì số chức năng sẽ tăng và kéo cuộn menu phẳng rất phiền.

## 3. Hệ màu và chữ

Token giữ tên `--app-*` hiện có, đổi giá trị; thêm token mới cho trạng thái. Giá trị lấy đúng bảng PALETTE của mockup:

| Vai trò | Sáng | Tối |
|---|---|---|
| nền / bề mặt / bề mặt 2 | `#F8FAFC` / `#FFFFFF` / `#F8FAFC` | `#020617` / `#0B1220` / `#0F172A` |
| viền / viền đậm | `#E2E8F0` / `#CBD5E1` | `#1E293B` / `#334155` |
| chữ / chữ phụ | `#0F172A` / `#475569` | `#E2E8F0` / `#94A3B8` |
| ô nhập | `#F1F5F9` | `#111827` |
| primary / chữ trên primary / link | `#4338CA` / `#FFFFFF` / `#4338CA` | `#22C55E` / `#022C22` / `#4ADE80` |
| đang chọn: nền / chữ / viền | `#EEF2FF` / `#3730A3` / `#C7D2FE` | `#052E16` / `#4ADE80` / `#166534` |
| đạt: nền / chữ / đậm | `#DCFCE7` / `#166534` / `#15803D` | `#052E16` / `#86EFAC` / `#4ADE80` |
| trượt: nền / chữ / đậm / viền | `#FEE2E2` / `#991B1B` / `#B91C1C` / `#FECACA` | `#450A0A` / `#FCA5A5` / `#F87171` / `#7F1D1D` |
| cảnh báo: nền / chữ / viền | `#FEF3C7` / `#92400E` / `#FDE68A` | `#422006` / `#FCD34D` / `#713F12` |
| AI: nền / viền / chữ | `#F5F3FF` / `#C4B5FD` / `#5B21B6` | `#1E1B4B` / `#4C1D95` / `#C4B5FD` |
| trung tính: nền / chữ | `#F1F5F9` / `#334155` | `#1E293B` / `#CBD5E1` |
| nến tăng / giảm | `#16A34A` / `#DC2626` | `#22C55E` / `#EF4444` |
| chart: nền / lưới / vùng / MA | `#FFFFFF` / `#EEF2F6` / `#F59E0B` / `#2563EB` | `#0B1220` / `#172033` / `#F59E0B` / `#60A5FA` |
| bóng / lớp phủ | `0 12px 32px rgba(15,23,42,.14)` / `rgba(15,23,42,.35)` | `0 12px 32px rgba(0,0,0,.5)` / `rgba(0,0,0,.55)` |

- Tím chỉ dùng cho hành động và nhãn AI (rule FE 11.2).
- Chữ: Inter cho giao diện, JetBrains Mono cho số, mã, giá (`tabular-nums`). Tự host qua `@fontsource-variable/inter` và `@fontsource/jetbrains-mono` (không gọi Google Fonts lúc chạy).
- Mọi cặp chữ/nền ở bảng trên đạt WCAG AA ở cả hai theme.
- Icon: SVG nét (stroke 1.8), không emoji. Ký hiệu ✓ ✕ ✦ ↗ trong mockup là chữ có nghĩa, luôn đi kèm nhãn chữ.

## 4. Khung app (Menu 1)

**Desktop (≥ 1280px):**
- Header 52px: logo; ô tìm "Ctrl K"; công tắc Sáng/Tối (`role="group"`, hai nút `aria-pressed`); avatar.
- Thanh module 64px: mỗi module một icon có nhãn chữ nhỏ (giờ chỉ có Trade Bot; module sau thêm vào cấu hình).
- Menu nhóm 224px của module đang chọn:
  - GHIM: Setup, Thảo luận (badge số luồng chờ AI).
  - PHÂN TÍCH: Chart, Tín hiệu, So sánh lần chạy.
  - NGHIÊN CỨU: Phiên thử nghiệm, Thư viện rule.
  - HỆ THỐNG: Coin và dữ liệu, Vận hành, AI job (badge số job đang chạy).
  - Mỗi nhóm gập/mở được; trạng thái gập lưu `localStorage`. Nhóm chứa mục đang mở luôn mở.
  - Mục thiếu quyền thì ẩn (SEC-002).
- Vùng nội dung tự cuộn; header và menu đứng yên.

**768–1279px:** menu nhóm thu thành thanh icon 64px có tooltip; bấm icon nhóm mở flyout.
**< 768px:** header 56px (nút menu, tiêu đề màn, tìm, công tắc theme); menu mở thành drawer toàn chiều cao, gồm cả module và nhóm.

**Ctrl K (bảng lệnh):** tìm theo tên màn và mã setup/run; phím ↑ ↓ Enter Esc; mở bằng Ctrl K hoặc ⌘K hoặc bấm ô tìm.

## 5. Quyết định giao diện theo màn

Bố cục từng màn theo mockup. Các điểm mới so với spec:

**Đợt 1**
- *Danh sách setup:*
  - Dòng bảng không phải link bao ngoài. Mã setup là link vào Chi tiết setup; ô lần chạy mới nhất là link riêng vào Báo cáo lần chạy. Bấm vùng trống của dòng thì mở Chi tiết setup (bằng chuột hoặc Enter khi dòng có focus).
  - Thêm cột **Δ lần trước**: chênh CAGR và thụt vốn so với lần chạy trước của cùng setup. Lần chạy đầu tiên ghi "lần đầu".
  - Đầu trang có 4 thẻ: setup đang duyệt, lần chạy mới nhất ĐẠT, tín hiệu thật 30 ngày (kèm R), luồng chờ AI.
- *Chi tiết setup, tab Tổng quan:*
  - Thêm dòng thời gian phiên bản v1 → vN: trạng thái, thay đổi chính, ngày, CAGR của run tốt nhất. Phiên bản đang duyệt được tô.
  - Thêm khối **Tham số đang chạy thật** (`liveParams` của phiên bản đang duyệt).
- *Báo cáo lần chạy:*
  - Khi cuộn quá khối KPI, header thu thành một dải 56px dính trên cùng: tên, kết luận, 4 chỉ số, Review lại, So sánh.
  - Review có nhãn **Mới / Đã sửa / Giữ nguyên** so với bản trước; ý đã sửa hiện câu cũ gạch ngang. Khi bản mới sinh ra sau comment của người dùng thì có băng "AI đã cập nhật review sau comment của bạn", kèm số ý mới, đã sửa, giữ nguyên và link tới comment gây ra thay đổi.
  - Ô viết comment nằm sẵn đầu khung Thảo luận. Chỗ gắn điền theo ý đang chọn, có nút "Đổi". Hai nút: Lưu nháp (lưu cục bộ theo run) và Gửi.
  - Chọn qua lại hai chiều: chọn một ý review thì luồng gắn với ý đó được tô và cuộn tới, và ngược lại. Phím J/K chuyển ý, C mở comment cho ý đang chọn, Esc bỏ chọn. Có dòng gợi ý phím.
- *Ngăn chi tiết lệnh:*
  - Thêm thẻ "Lệnh này thuộc nhóm trong review" (các nhóm phân tích lệnh thua có chứa lệnh). Bấm thẻ thì lọc tab Lệnh theo nhóm đó.
  - Thêm danh sách luồng thảo luận gắn với lệnh.
- *Hộp thảo luận:*
  - Gom theo setup; mỗi nhóm có dòng tóm tắt số luồng.
  - Luồng AI đã trả lời hiện kết luận một dòng: ỦNG HỘ / MỘT PHẦN / KHÔNG ỦNG HỘ kèm câu tóm tắt. Có nút "Chốt thành ghi chú" ngay trên dòng.
- *Mobile:* danh sách setup dạng thẻ; báo cáo lần chạy một cột; hộp thảo luận dạng thẻ; luồng thảo luận mở toàn màn hình, ô trả lời ghim dưới cùng (chữ 16px để iOS không phóng to).
- *Trạng thái:* run đang chạy (tiến độ, tab khoá), chưa có review (nút AI review), danh sách rỗng (Tạo phiên từ ý tưởng), lỗi (`errorMessage` của backend, nút thử lại), VIEWER (nút hành động ẩn, chip AI chỉ xem).

**Đợt 2**
- *Chart:* thanh điều khiển (coin, khung, run, setup tín hiệu thật, rule/setup xem trước, khung phụ RSI/Volume); bộ lọc lệnh có số đếm (Tất cả / Chỉ thắng / Chỉ thua) và chọn cửa sổ; khung "Lớp hiển thị" bên phải; tooltip lệnh; vạch cửa sổ Huấn luyện/Kiểm tra; dòng "nến đang chạy cập nhật".
- *Xem rule trên chart:* chart điểm khớp, khung "Các nhánh" (cây alias, số lần khớp, bật/tắt lớp phủ, gợi ý nhánh lọc mạnh nhất).
- *So sánh lần chạy:* hai cột A/B có chênh lệch; khác biệt tham số; đường vốn chồng; khối "✦ Nhận xét so sánh của AI".
- *Tín hiệu:*
  - Băng "mất kết nối trực tiếp · đang dùng dự phòng" khi STOMP rớt.
  - Khối "Thật so với backtest · 30 ngày" theo setup.
  - Khối "Đang mở · Chờ vào lệnh" dạng thẻ có SL/TP.
  - Bảng Lịch sử; cột "Kế hoạch (vào · SL · TP)" gộp một ô.
- *Thư viện rule:* danh sách bên trái, trình sửa JSON bên phải (lỗi gạch chân, cây xem trước, catalog), AI soạn từ mô tả.
- *Phiên thử nghiệm:* ngân sách (thanh), bảng xếp hạng, ghi chú của AI theo thời gian, setup nháp.
- *Coin và dữ liệu:* 4 thẻ (đang bật, đang tải lịch sử, chậm, lỗi), bảng có công tắc Bật, thanh tải lịch sử, hành động Tải lại từ….
- *Vận hành:*
  - Băng tổng "Cần xử lý N việc".
  - 4 khối: Websocket (biểu đồ độ trễ 24 giờ), Đồng bộ (biểu đồ weight 24 giờ, đánh dấu lần bị 429), Backfill, Hàng đợi backtest (lọc Tất cả / Của AI / Của tôi).
  - Khối AI job đang chạy có thanh ngân sách và nút Dừng.
  - Tự làm mới 10 giây, có giờ cập nhật.

## 6. API cần bổ sung (frontend không tự đổi hợp đồng; thêm vào spec backend trước)

| Màn | Cần | Dạng |
|---|---|---|
| Danh sách setup | chênh với lần chạy trước | `latestRun.deltaVsPrevious: {cagrPct, maxDrawdownPct} \| null` trong API-001 |
| Danh sách setup | 4 thẻ đầu trang | `metadata.counts: {approved, total, latestPass, live30Signals, live30R, awaitingAiThreads}` trong API-001 |
| Chi tiết setup | dòng thời gian phiên bản | `GET /setups/{code}/versions` mỗi phần tử `{version, status, changeSummary, createdAt, bestRun: {runId, cagrPct} \| null}` |
| Chi tiết setup | tham số đang chạy | `liveParams: Record<string, number \| string>` trong phiên bản `APPROVED` |
| Báo cáo lần chạy | nhãn thay đổi review | `ReviewItem.change: NEW \| EDITED \| UNCHANGED`, `ReviewItem.previousText?`; `Review.triggeredByThreadIds: string[]` (API-002) |
| Ngăn lệnh | nhóm chứa lệnh, luồng gắn lệnh | `GET /runs/{id}/trades/{instrumentId}/{tradeNo}` trả thêm `groups: {dimension, bucket, label, count}[]`; `GET /threads?runId=&anchorType=TRADE&anchorRef=` |
| Hộp thảo luận | kết luận AI | `Thread.aiConclusion: {assessment: SUPPORTED \| PARTIAL \| NOT_SUPPORTED, summary} \| null` (API-003) |
| Tín hiệu | khối 30 ngày | `GET /signals/live-summary?days=30` → `{setupCode, liveWinPct, oosWinPct, liveAvgR, oosAvgR, signals, totalR}[]` |
| Xem rule trên chart | khung Các nhánh | `branches[]` có `alias, kind, tf, evaluator, description, depth, matches, truePct?`; `strongestFilter` (API-012) |
| Phiên thử nghiệm | ghi chú AI, tóm tắt run | `GET /experiments/{id}` trả `notes: {at, text}[]`, `runsSummary: {pass, running, total}` |
| Coin và dữ liệu | 4 thẻ đầu trang, ô nến gần nhất | `GET /instruments/stats` → `{active, total, backfilling, stale, syncErrors24h}`; item có `lastClosedAt`, `lagMs` |
| Vận hành | băng tổng, biểu đồ 24 giờ | `GET /admin/ops/overview` có `issues: {severity, area, message}[]`, `wsLatencySeries`, `weightSeries`, `rateLimitEvents`, `sectionErrors` (lỗi từng khối) |

API chưa có: mock trả đúng dạng trên; component ẩn phần thiếu dữ liệu, không vỡ.

## 7. Để lại cho người làm

- Thời lượng chuyển động, đường cong (theo token `--app-motion-*`, tôn trọng `prefers-reduced-motion`).
- Cách chia nhỏ component trong một vùng, miễn đúng rule FE mục 3 và 7.
- Câu chữ i18n tiếng Anh.
