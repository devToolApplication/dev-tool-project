# Spec service `dev-tool-web`: module Trade Bot Admin

- Ngày: 2026-12-04. Gộp `user-spec.md` (phần A) và `ai-spec.md` (phần B) của bộ tradebot-docs.
- Trạng thái: **chờ duyệt**
- Repo: `web/dev-tool-web` (Angular 21). Module mới `src/app/features/trade-bot/`; gỡ `src/app/features/quant-backtest/`.
- Toàn cảnh hệ thống và lộ trình: [../README.md](../README.md). Giao diện làm ở Phase 4 và 5.
- Mockup: [mockups/README.md](mockups/README.md) (14 màn hình, bảng nối ảnh với route, REQ và phase). Khi mockup khác spec, **spec thắng**.

## Dành cho AI nhận service này

**Đọc bắt buộc:** file này; `mockups/README.md` và ảnh trong `mockups/png/`; `D:\Code\CLAUDE.md` mục 1 (Frontend); spec backend [../trade-bot-mcrs/README.md](../trade-bot-mcrs/README.md) chỉ để tra hợp đồng API.

**Phạm vi:** chỉ code trong `web/dev-tool-web`. Không sửa backend. API backend chưa có thì dùng mock theo đúng hợp đồng trong spec backend.

**Bắt buộc theo dự án:** chỉ dùng component `app-*`; i18n; mobile-first; unit test (`.spec.ts`, `npm run test` pass 100%); Playwright E2E cho mọi luồng UI; kiểm tra chuẩn UI/UX Pro Max và Taste Skill trước khi code giao diện.

---

# Phần A. Nghiệp vụ (cho người đọc)

## A. Vấn đề

Hệ thống tradebot (`trade-bot-mcrs`) có rule engine, quét tín hiệu, backtest walk-forward và AI review. Hiện mọi thao tác phải qua REST API hoặc nhờ AI trong chat thủ công. Chủ dự án làm nhiều nhất một việc là **xem báo cáo AI theo từng setup**: AI review từng phương án (vì sao thắng, vì sao thua), chủ dự án comment góc nhìn của mình, rồi AI đánh giá lại góc nhìn đó dựa trên dữ liệu. Việc này cần một giao diện đọc nhanh, kiểm chứng được bằng chứng trên chart và trao đổi ngay tại chỗ. Thay vì mở chat để nhờ AI, chủ dự án bấm nút ngay trên màn hình; agent `tradebot-analyst` của `ai-agent-mcrs` tự gọi API tradebot để làm việc.

Module `quant-backtest` cũ gọi một dịch vụ backtest khác qua job-service và sẽ bị thay thế hoàn toàn.

## A. Người dùng

- Hiện chỉ có chủ dự án dùng. Sau này có thể thêm người.
- Phân quyền qua Keycloak với các vai trò đã có sẵn:
  - `TRADE_BOT_VIEWER`: xem.
  - `TRADE_BOT_OPERATOR`: thêm comment, chốt thảo luận, bấm các nút gọi AI và dừng AI job, theo dõi vận hành.
  - `TRADE_BOT_ADMIN`: sửa cấu hình, duyệt hoặc tắt setup, quản lý coin.
- AI (agent trong `ai-agent-mcrs`) dùng service account với role `TRADE_BOT_AI`: đọc dữ liệu, tạo bản nháp, chạy backtest trong ngân sách, viết review và trả lời thảo luận. AI **không** duyệt hoặc tắt setup.

## A. Mục tiêu của người dùng

- Mở trang chính là thấy ngay tình trạng mọi setup: đạt hay không, trượt check nào, chỉ số chính, tín hiệu thật gần đây, bao nhiêu thảo luận đang chờ AI.
- Đọc review của AI cho từng lần chạy, bấm vào bằng chứng để xem đúng các lệnh hoặc nhóm lệnh AI nhắc tới.
- Xem từng lệnh trên chart với điểm vào, SL, TP, điểm thoát và các mức mà rule đã dùng (vùng kháng cự, MA…).
- Xem toàn bộ lệnh của một lần chạy trên một coin trong một chart lớn, để nhìn ra setup thường sai ở giai đoạn thị trường nào.
- Comment vào đúng chỗ (cả lần chạy, một ý trong review, một nhóm lệnh thua, một lệnh) và theo dõi câu trả lời của AI.
- Bấm một nút để AI làm việc mà không mở chat: AI review lần chạy, AI trả lời comment, AI so sánh hai lần chạy, AI soạn rule/setup nháp từ mô tả, AI mở phiên thử nghiệm từ một ý tưởng.
- Thấy AI đang làm gì (trạng thái, số lời gọi, số backtest đã dùng), dừng được khi cần, và xem lại từng bước agent đã làm.
- Chốt góc nhìn đã thống nhất thành ghi chú của setup, để AI đọc lại ở các lần thử sau.
- So sánh hai lần chạy cạnh nhau.
- Sau khi cấu hình rule hoặc setup, xem ngay trên chart những chỗ rule khớp (cả cây và từng nhánh), kể cả với bản nháp chưa lưu.
- Sửa cấu hình: coin (bật/tắt, phí), rule, setup (JSON có kiểm tra lỗi); duyệt hoặc tắt setup.
- Theo dõi tín hiệu thật, tình trạng đồng bộ dữ liệu và hàng đợi backtest.

## A. Trong phạm vi

- Feature mới `trade-bot` (route `/trade-bot/...`) gọi `trade-bot-mcrs`.
- 13 màn hình: Xem rule trên chart, Danh sách setup, Chi tiết setup, Báo cáo lần chạy, So sánh lần chạy, Hộp thảo luận, Phiên thử nghiệm, Thư viện rule, Tín hiệu, Coin và dữ liệu, Vận hành, Chart, Nhật ký AI job.
- Review AI có cấu trúc và luồng comment với trạng thái `CHỜ AI`, `AI ĐÃ TRẢ LỜI`, `ĐÃ CHỐT`.
- Các nút gọi AI (AI job): AI review / Review lại, Gửi cho AI, AI trả lời các luồng chờ, AI so sánh, AI soạn từ mô tả, Tạo phiên từ ý tưởng; chip trạng thái job, nút Dừng, màn hình "Xem agent đã làm gì".
- Chart nến dùng chung: trong ngăn bên phải (theo lệnh, tín hiệu) và màn hình Chart riêng.
- Nến đang chạy cập nhật realtime qua websocket STOMP có sẵn (`tradeBotWs`).
- Gỡ bỏ hoàn toàn module `quant-backtest`.
- Các API backend mới mà giao diện cần (review, thảo luận, ghi chú, chart, tổng hợp setup, AI job), mô tả dạng hợp đồng trong AI spec.

## A. Ngoài phạm vi

- AI tự trả lời comment ngay khi comment được tạo, không cần bấm nút. Giai đoạn này chủ dự án bấm **Gửi cho AI** hoặc **AI trả lời các luồng chờ**.
- AI tự duyệt setup.
- Trình soạn rule/setup kéo thả. Giai đoạn này sửa bằng JSON, kèm cây xem trước.
- Đặt lệnh thật, quản lý vị thế.
- Giao diện cho cổ phiếu, forex.
- Thông báo (Telegram, email).

## A. Thứ tự làm (đề xuất)

1. **Đợt 1:** Danh sách setup, Chi tiết setup, Báo cáo lần chạy (review AI, comment, lệnh, ngăn chart), Hộp thảo luận, nút AI review / Gửi cho AI / AI trả lời các luồng chờ, chip trạng thái và Nhật ký AI job, gỡ `quant-backtest`.
2. **Đợt 2:** màn hình Chart, Xem rule trên chart, So sánh lần chạy (kèm AI so sánh), Tín hiệu, Thư viện rule (kèm AI soạn từ mô tả), Phiên thử nghiệm (kèm Tạo phiên từ ý tưởng), Coin và dữ liệu, Vận hành.

## A. Tiêu chí nghiệm thu

Feature được nghiệm thu khi chủ dự án có thể:
- mở danh sách setup và thấy kết luận lần chạy mới nhất của từng setup;
- mở báo cáo một lần chạy, đọc review AI, bấm vào bằng chứng và xem các lệnh liên quan trên chart;
- bấm **AI review** trên một lần chạy chưa có review, thấy chip trạng thái chạy, rồi thấy review mới mà không mở chat;
- viết comment gắn vào một ý review, một nhóm lệnh thua hoặc một lệnh, thấy luồng chuyển sang `CHỜ AI`, bấm **Gửi cho AI**, sau khi AI trả lời thì thấy câu trả lời có phần "dữ liệu ủng hộ / không ủng hộ" kèm bằng chứng, rồi chốt luồng thành ghi chú của setup;
- xem toàn bộ lệnh của một lần chạy trên một coin trong màn hình Chart;
- sửa một rule hoặc setup nháp, bấm Xem trên chart và thấy các điểm cả cây rule khớp cùng số lần khớp của từng nhánh trên một coin trong 6 tháng;
- dừng một AI job đang chạy và mở "Xem agent đã làm gì" để thấy từng lời gọi API của agent;
- bật/tắt coin, sửa setup nháp bằng JSON có báo lỗi, duyệt hoặc tắt setup theo đúng quyền (AI không duyệt được);

và codebase không còn route, trang, service, model, test, style hay i18n key nào của `quant-backtest`.

---

# Phần B. Spec để code

Backend: [spec trade-bot-mcrs](../trade-bot-mcrs/README.md). Tham chiếu dạng "§13.5" trỏ vào các file module của backend (bảng module ở mục 7 của spec đó); mã `API-0xx` là hợp đồng nằm trong spec backend (bảng ở mục "Hợp đồng API backend" dưới đây).

Quy ước: **PHẢI** / **KHÔNG ĐƯỢC** là bắt buộc; **NÊN** là khuyến nghị. Các mục ghi **[Đề xuất]** là quyết định của người viết spec, chủ dự án có thể sửa.

## Ràng buộc chung

### REQ-000 Nền tảng
- Feature mới tại `src/app/features/trade-bot/`, lazy-load, route gốc `/trade-bot`.
- PHẢI dùng các component `app-*` trong `src/app/shared/ui`. KHÔNG ĐƯỢC import PrimeNG trực tiếp, KHÔNG ĐƯỢC dùng `::ng-deep` hoặc `:host-context`.
- State dùng Signals. State nghiệp vụ nằm trong store/facade của feature. Page chỉ điều phối; component lá chỉ render và emit sự kiện.
- Mọi chữ hiển thị qua i18n key với tiền tố `tradeBot.*`.
- Gọi API qua `environment.apiUrl.tradeBotUrl` (đọc, AI, thảo luận) và `environment.apiUrl.tradeBotAdminUrl` (cấu hình, duyệt, vận hành). Realtime qua `environment.apiUrl.tradeBotWs` (STOMP, `@stomp/stompjs`).
- Mobile-first, semantic HTML, ARIA, điều hướng bằng bàn phím. Mỗi trang có một trọng tâm chính trong màn hình đầu tiên.
- Thời gian hiển thị theo múi giờ trình duyệt; chart cho phép chuyển UTC. Dùng `luxon`.

### REQ-001 Menu
Thay nhóm menu `quantBacktest.nav.*` bằng nhóm `tradeBot.nav.title` gồm: Setup, Thảo luận, Chart, Tín hiệu, Phiên thử nghiệm, Thư viện rule, Coin và dữ liệu, Vận hành, AI job. Mục nào người dùng không có quyền xem thì ẩn (xem SEC-002).

## Màn hình

### REQ-010 Danh sách setup — `/trade-bot/setups` (trang mặc định của `/trade-bot`)

Mockup: [png/Main.png](mockups/png/Main.png) · [html/Main.dc.html](mockups/html/Main.dc.html)

- Bảng (`app-table`, phân trang phía server) mỗi dòng một `code` setup, cột:
  - Mã setup, hướng (BUY/SELL), phiên bản đang duyệt, trạng thái (`DRAFT` / `APPROVED` / `DISABLED`, `app-tag`).
  - Lần chạy mới nhất: kết luận **ĐẠT/KHÔNG ĐẠT**, danh sách check trượt dưới dạng tag ngắn (ví dụ "Thụt vốn 24% > 20%").
  - CAGR %, thụt vốn tối đa %, % coin có lãi, số lệnh ngoài mẫu.
  - Tín hiệu thật 30 ngày: số tín hiệu và tổng R.
  - Số luồng thảo luận đang `CHỜ AI`.
- Bộ lọc (`app-filter-panel`): trạng thái, kết luận, hướng, có thảo luận chờ AI, tìm theo mã.
- Đầu trang: nút **AI trả lời các luồng chờ (N)** (REQ-062), chỉ hiện khi N > 0.
- Bấm dòng thì mở Chi tiết setup. Bấm ô "lần chạy mới nhất" thì mở thẳng Báo cáo lần chạy.
- Trạng thái rỗng: nút **Tạo phiên từ ý tưởng** (REQ-065) kèm liên kết tới Phiên thử nghiệm.

### REQ-011 Chi tiết setup — `/trade-bot/setups/:code`

Mockup: [png/SetupDetail.png](mockups/png/SetupDetail.png) · [html/SetupDetail.dc.html](mockups/html/SetupDetail.dc.html)

Header: mã, trạng thái, phiên bản đang duyệt, nút **Duyệt phiên bản…** và **Tắt setup** (ADMIN, xem REQ-030 và SEC-002). Các tab (`app-tabs`, giữ tab trên query `?tab=`):
1. **Tổng quan**
   - Thẻ chỉ số của lần chạy dùng để duyệt.
   - So sánh kết quả thật với backtest (§13.2 `live-vs-backtest`): số tín hiệu, tỷ lệ thắng, R trung bình, đặt cạnh kết quả ngoài mẫu.
   - Ghi chú của chủ dự án (REQ-024) mới nhất.
2. **Các lần chạy**: bảng mọi lần chạy của mọi phiên bản thuộc `code`, sắp mới nhất trước. Cột: phiên bản, chế độ, kết luận, CAGR, thụt vốn, % coin có lãi, ổn định tham số, số thảo luận. Chọn hai dòng thì bật nút **So sánh** (REQ-014).
3. **Cấu hình**
   - Chọn phiên bản. Xem JSON bằng `app-json-viewer` và cây rule chỉ đọc (component `rule-tree-view`: node, alias, khung, tham số).
   - Nút **Tạo phiên bản nháp mới** mở trình sửa JSON (CodeMirror có sẵn trong dự án, REQ-040).
   - Nút **So sánh phiên bản** mở `app-diff-viewer` giữa hai phiên bản.
4. **Tín hiệu**: như REQ-017 nhưng lọc sẵn theo setup.
5. **Ghi chú**: danh sách ghi chú đã chốt (REQ-024), mới nhất trước, mỗi ghi chú liên kết về luồng gốc.

### REQ-012 Báo cáo lần chạy — `/trade-bot/runs/:runId` (màn hình trọng tâm)

Mockup: [png/RunReport.png](mockups/png/RunReport.png) · [html/RunReport.dc.html](mockups/html/RunReport.dc.html)

**Header cố định**
- Setup và phiên bản, `runId`, chế độ, khoảng thời gian, universe (số coin).
- Kết luận ĐẠT/KHÔNG ĐẠT nổi bật, kèm danh sách check: tên, ngưỡng, giá trị thực, đạt hay không.
- Hàng `app-summary-metric-card`: CAGR, thụt vốn tối đa, % coin có lãi, số lệnh, Calmar, ổn định tham số (cảnh báo khi < 0.6).
- Hành động: **So sánh với…**, **Mở trên Chart**, **Báo cáo HTML** (mở `/reports/{id}.html` ở tab mới, tạo báo cáo nếu chưa có), **Duyệt** (ADMIN, chỉ hiện khi run là WALK_FORWARD, DONE và ĐẠT; chỉ người bấm, AI không có quyền này, xem SEC-002).
- Hành động AI (REQ-061): **AI review** khi run chưa có review, **Review lại** khi đã có; chip trạng thái job (REQ-063) hiện cạnh nút khi đang có job của run.
- Run đang `QUEUED`/`RUNNING`: hiện tiến độ (`app-realtime-progress-bar`) theo cách polling ở PERF-003; các tab bị khoá cho tới khi `DONE`. Run `FAILED`: hiện lỗi bằng `app-error-state`.

**Bố cục hai cột trên màn hình rộng** (≥ 1280px): bên trái là các tab, bên phải là **khung Thảo luận** (REQ-020) luôn hiện. Màn hình hẹp hơn: khung thảo luận thành `app-drawer` mở bằng nút có đếm số luồng.

**Các tab**
1. **Review AI** (tab mặc định), xem REQ-021. Nếu chưa có review: trạng thái rỗng "Chưa có review" kèm nút **AI review** (REQ-061). Khi đang có job `REVIEW_RUN` của run: thay trạng thái rỗng bằng chip trạng thái và nút **Dừng** (REQ-063).
2. **Chỉ số**
   - Đường vốn và thụt vốn của tài khoản chung (`equity-chart`, chuyển từ module cũ).
   - Bảng theo năm.
   - Bảng theo cửa sổ walk-forward: khoảng huấn luyện/kiểm tra, tham số được chọn, chỉ số huấn luyện, chỉ số kiểm tra.
   - Bảng ổn định tham số: giá trị được chọn qua các cửa sổ và CV của từng tham số.
   - Phân bố lý do thoát lệnh.
3. **Theo coin**: bảng chỉ số từng coin (số lệnh, tỷ lệ thắng, tổng R, R trung bình, số cửa sổ tham gia), sắp theo tổng R. Bấm một coin thì lọc tab Lệnh theo coin đó, hoặc mở Chart với lớp phủ của run.
4. **Lệnh**: xem REQ-013.
5. **Phân tích lệnh thua** (§13.5 `loss-analysis`)
   - Chọn các chiều phân tích; mặc định: lý do thoát, xu hướng khung lớn, mức biến động, khoảng SL theo ATR, MFE trước khi thua.
   - Mỗi chiều là một bảng nhóm: số lệnh, tỷ lệ thắng, R trung bình, tổng R, % trên tổng số lệnh thua; nhóm kém được tô nhấn.
   - Danh sách "phát hiện nổi bật" của server hiện ở đầu tab.
   - Mỗi nhóm có hành động **Xem lệnh** (mở tab Lệnh với bộ lọc tương ứng) và **Comment** (tạo luồng gắn vào nhóm đó).

### REQ-013 Danh sách lệnh và ngăn chart lệnh

Mockup: [png/TradeDrawer.png](mockups/png/TradeDrawer.png) · [html/TradeDrawer.dc.html](mockups/html/TradeDrawer.dc.html)

- Bảng phân trang phía server (§13.5 `trades`). Bộ lọc: coin, lý do thoát, cửa sổ, năm, khoảng R, và **bộ lọc theo nhóm phân tích** (truyền từ bằng chứng hoặc tab Phân tích lệnh thua qua query string để chia sẻ được đường dẫn).
- Cột: thời điểm tín hiệu, coin, cửa sổ, giá vào, SL, TP, giá thoát, lý do thoát, R, MFE R, MAE R, số nến giữ lệnh.
- Bấm một dòng thì mở **ngăn chart lệnh** (`app-drawer`, rộng ≥ 60% màn hình desktop, toàn màn hình trên mobile):
  - Component `trade-chart` (REQ-050) hiển thị khoảng `[signalTime − 100 nến, exitTime + 30 nến]` theo khung kích hoạt.
  - Marker: tín hiệu, điểm vào, điểm thoát. Đường ngang SL, TP. Dải tô vùng giữa giá vào và MFE/MAE.
  - Lớp phủ lấy từ facts của lệnh: mọi fact dạng giá (ví dụ `rej.touch.zoneTop`, `trend.ma`) vẽ thành đường hoặc vùng có nhãn alias; vùng `zoneTop`/`zoneBottom` vẽ thành dải.
  - Nút chuyển khung M15/H1/H4/D1, giữ nguyên tâm thời gian.
  - Bảng facts và context của lệnh (`app-key-value-list`).
  - Nút **Trước / Sau** để duyệt lần lượt các lệnh theo bộ lọc hiện tại (phím ← →).
  - Nút **Comment lệnh này**.

### REQ-014 So sánh lần chạy — `/trade-bot/runs/compare?a=:runA&b=:runB`

Mockup: [png/Compare.png](mockups/png/Compare.png) · [html/Compare.dc.html](mockups/html/Compare.dc.html)

- Hai cột cạnh nhau: header, kết luận, các check, chỉ số chính, kèm chênh lệch (tô xanh/đỏ theo hướng tốt/xấu của từng chỉ số).
- Bảng tham số: khác biệt tham số setup và `liveParams`, dùng `app-diff-viewer` cho JSON setup.
- Đường vốn của hai run chồng lên nhau trên cùng một chart.
- Tóm tắt review AI của hai run đặt cạnh nhau, kèm liên kết về từng báo cáo.
- Nút **AI so sánh** (REQ-065): tạo job `COMPARE_RUNS`; kết quả hiện trong khối "Nhận xét so sánh của AI" dưới hai cột.

### REQ-015 Hộp thảo luận — `/trade-bot/discussions`

Mockup: [png/Discussions.png](mockups/png/Discussions.png) · [html/Discussions.dc.html](mockups/html/Discussions.dc.html)

- Danh sách mọi luồng, lọc theo trạng thái (mặc định `CHỜ AI` + `AI ĐÃ TRẢ LỜI`), setup, run, thời gian.
- Mỗi dòng: setup, run, chỗ gắn (ví dụ "Nhóm lệnh: volRegime = HIGH"), trích comment đầu, trạng thái, thời gian cập nhật.
- Bấm thì mở Báo cáo lần chạy với luồng đó được chọn trong khung Thảo luận (`?thread=`).
- Đầu trang: "Có N luồng chờ AI" kèm nút **AI trả lời các luồng chờ** (REQ-062) và chip trạng thái job (REQ-063).
- Mỗi dòng `CHỜ AI` có nút **Gửi cho AI** để AI trả lời riêng luồng đó.

### REQ-016 Phiên thử nghiệm — `/trade-bot/experiments` và `/trade-bot/experiments/:id`

Mockup: [png/Experiments.png](mockups/png/Experiments.png) · [html/Experiments.dc.html](mockups/html/Experiments.dc.html)

- Danh sách: tiêu đề, ý tưởng gốc (cắt ngắn), trạng thái, ngân sách đã dùng (thanh tiến độ), số run ĐẠT / tổng số run, thời gian tạo.
- Chi tiết:
  - ý tưởng gốc đầy đủ, ngưỡng và cấu hình walk-forward đang áp dụng;
  - bảng xếp hạng (§13.4 `leaderboard`) kèm các check trượt;
  - ghi chú của AI theo dòng thời gian (`app-timeline`);
  - danh sách setup nháp tạo trong phiên.
- Phiên thử nghiệm do AI tạo qua API. Người dùng tạo phiên bằng nút **Tạo phiên từ ý tưởng** (REQ-065): dialog nhập ý tưởng bằng lời, ngân sách (mặc định 50 lần chạy), universe và khung tuỳ chọn; tạo job `EXPLORE_IDEA`.
- Chi tiết phiên đang có job: chip trạng thái, nút **Dừng**, liên kết **Xem agent đã làm gì** (REQ-063, REQ-064).

### REQ-017 Tín hiệu — `/trade-bot/signals`

Mockup: [png/Signals.png](mockups/png/Signals.png) · [html/Signals.dc.html](mockups/html/Signals.dc.html)

- Bảng phân trang phía server. Bộ lọc: setup, coin, trạng thái (`PENDING_ENTRY`/`EXPIRED`/`INVALIDATED`/`ENTERED`), kết quả (`WAITING`/`OPEN`/`WIN`/`LOSS`/`TIME_EXIT`), khoảng thời gian.
- Cột: thời điểm, setup@phiên bản, coin, hướng, giá tham chiếu, SL, TP, RR, trạng thái, kết quả, R.
- Bấm thì mở ngăn chart dùng chung `trade-chart`, với facts và plan của tín hiệu; nếu tín hiệu còn mở thì cây nến cuối cập nhật realtime (REQ-051).
- Tín hiệu mới hiện lên đầu bảng không cần tải lại (PERF-002).

### REQ-018 Thư viện rule — `/trade-bot/rules`

Mockup: [png/Rules.png](mockups/png/Rules.png) · [html/Rules.dc.html](mockups/html/Rules.dc.html)

- Danh sách rule: mã, tên, khái niệm (tag), evaluator, phiên bản mới nhất, trạng thái, số setup đang dùng.
- Chi tiết rule: JSON từng phiên bản, mô tả, danh sách setup đang tham chiếu.
- ADMIN được **Tạo rule nháp / phiên bản mới** bằng trình sửa JSON (REQ-040) và **Kích hoạt** rule nháp.
- Nút **Xem trên chart** mở REQ-027 với bản đang sửa.
- Nút **AI soạn từ mô tả** (REQ-065) trong trình sửa rule và trình sửa setup.
- Tab phụ **Catalog**: hiển thị `GET /catalog/rule-types` (evaluator, khái niệm, tham số với khoảng hợp lệ, facts sinh ra) để tra cứu khi sửa JSON.

### REQ-019 Coin và dữ liệu — `/trade-bot/instruments`

Mockup: [png/Instruments.png](mockups/png/Instruments.png) · [html/Instruments.dc.html](mockups/html/Instruments.dc.html)

- Bảng coin: symbol, trạng thái sàn, `active` (`app-toggle-switch`), `syncState.status`, tiến độ tải lịch sử (thanh tiến độ theo `monthsDone/monthsTotal`), nến đã đóng gần nhất, độ trễ so với hiện tại, phí, trượt giá, tag.
- Hành động (ADMIN; riêng **Tải lại từ ngày…** thì OPERATOR được dùng):
  - **Thêm coin**: dialog nhập symbol; hiện lỗi `SYMBOL_NOT_FOUND`.
  - Bật/tắt `active` có xác nhận (`app-confirm-dialog`).
  - Sửa phí, trượt giá, tag (form inline hoặc dialog).
  - **Tải lại từ ngày…** (`resync`).
- Bấm một coin thì mở ngăn chi tiết: chart nến với cây nến đang chạy realtime (REQ-051), cờ `stale`, lỗi đồng bộ gần nhất, danh sách ngày có `gapsConfirmed`.

### REQ-020 Khung thảo luận (dùng trong Báo cáo lần chạy)
- Danh sách luồng của run, nhóm theo chỗ gắn. Bộ lọc nhanh theo trạng thái.
- Mỗi luồng hiển thị:
  - chỗ gắn, là liên kết bấm được: cuộn tới ý review, mở nhóm lệnh hoặc mở lệnh;
  - các tin nhắn theo thứ tự, phân biệt tin của chủ dự án và tin của AI;
  - trạng thái;
  - với tin nhắn của AI có đánh giá: hai khối **Dữ liệu ủng hộ** và **Dữ liệu không ủng hộ**, mỗi ý kèm bằng chứng bấm được (REQ-022).
- Hành động (OPERATOR):
  - **Comment mới**: chọn chỗ gắn hoặc để mặc định là cả run.
  - **Trả lời** trong luồng: luồng quay về `CHỜ AI`.
  - **Gửi cho AI** trên luồng `CHỜ AI`: tạo job `REPLY_THREADS` cho riêng luồng đó (REQ-062). Đang có job thì nút thành chip trạng thái.
  - **Chốt**: nhập kết luận ngắn, luồng chuyển `ĐÃ CHỐT` và tạo ghi chú của setup (REQ-024).
  - **Mở lại**.
- Nội dung tin nhắn hỗ trợ markdown cơ bản (in đậm, danh sách, code). Render đã làm sạch (sanitize), KHÔNG ĐƯỢC chèn HTML thô.

### REQ-021 Review AI
Hiển thị review có cấu trúc (hợp đồng ở API-002):
- **Tóm tắt** (đoạn văn).
- Các mục **Điểm mạnh**, **Điểm yếu**, **Nguyên nhân thua chính**, **Đề xuất chỉnh sửa**. Mỗi mục là danh sách ý; mỗi ý có:
  - nội dung;
  - các chip **bằng chứng** (REQ-022);
  - nút **Comment ý này** (tạo luồng gắn `REVIEW_ITEM`);
  - đếm số luồng đang gắn vào ý đó.
- Run có nhiều phiên bản review (AI review lại) thì có bộ chọn phiên bản, mặc định bản mới nhất.

### REQ-022 Bằng chứng
Mỗi bằng chứng có `type`, `label`, `count?` và `params`. Bấm thì:
| type | Hành động |
|---|---|
| `TRADES_FILTER` | Mở tab Lệnh với bộ lọc `params` |
| `LOSS_GROUP` | Mở tab Phân tích lệnh thua, cuộn và tô nhấn nhóm `{dimension, bucket}` |
| `TRADE` | Mở ngăn chart lệnh của lệnh đó |
| `WINDOW` | Mở tab Chỉ số, tô nhấn cửa sổ |
| `INSTRUMENT` | Mở tab Theo coin, tô nhấn coin |
| `CHART_RANGE` | Mở màn hình Chart với coin, khung, khoảng thời gian và lớp phủ của run |

### REQ-023 Chỗ gắn comment
`anchor.type ∈ { RUN, REVIEW_ITEM, LOSS_GROUP, TRADE, WINDOW, INSTRUMENT }` với `anchor.ref` tương ứng: `reviewItemId`, `{dimension, bucket}`, `{instrumentId, tradeNo}`, `windowIndex`, `instrumentId`.

### REQ-024 Ghi chú của setup
- Chốt một luồng thì tạo một ghi chú `{setupCode, runId, threadId, conclusion, createdBy, createdAt}`.
- Ghi chú hiện ở tab Ghi chú và tab Tổng quan của setup.
- OPERATOR được sửa hoặc xoá ghi chú của chính mình; ADMIN được sửa hoặc xoá mọi ghi chú (SEC-002).

### REQ-025 Chart — `/trade-bot/chart`

Mockup: [png/Chart.png](mockups/png/Chart.png) · [html/Chart.dc.html](mockups/html/Chart.dc.html)

**Thanh điều khiển** (đồng bộ với query string để chia sẻ được đường dẫn):
- chọn coin, khung (M15/H1/H4/D1);
- lớp phủ run (chọn run, tự gợi ý run của setup đang xem), lớp phủ setup (để vẽ tín hiệu thật) và lớp phủ rule/setup xem trước (REQ-027);
- bật/tắt từng lớp: lệnh backtest, tín hiệu thật, vùng S/R, MA, cửa sổ walk-forward, nến đang chạy;
- khung phụ: RSI, volume.

**Vùng chart chính** (`trade-chart` ở chế độ toàn màn hình)
- Lệnh vẽ bằng marker: mũi tên vào lệnh theo hướng; ✓ TP, ✕ SL, ⏱ hết thời gian.
- Bộ lọc lệnh: chỉ thắng, chỉ thua, theo cửa sổ.
- Vạch dọc ngăn các cửa sổ walk-forward, có nhãn "Huấn luyện"/"Kiểm tra".

**Tương tác**
- Rê chuột vào marker hiện tooltip tóm tắt lệnh.
- Bấm marker thì mở ngăn chart lệnh (REQ-013) ngay trên màn hình này.
- Chỉ báo hiển thị PHẢI lấy từ API của engine (API-010), KHÔNG ĐƯỢC tự tính ở frontend.
- Tải dữ liệu theo PERF-004.

### REQ-026 Vận hành — `/trade-bot/operations` (OPERATOR)

Mockup: [png/Operations.png](mockups/png/Operations.png) · [html/Operations.dc.html](mockups/html/Operations.dc.html)

- **Websocket:** số kết nối, số stream, số lần nối lại 24 giờ, độ trễ, danh sách coin `stale`.
- **Đồng bộ:** lần sync gần nhất, coin lỗi kèm lỗi, weight Binance đã dùng, số lần 429/418 trong 24 giờ.
- **Backfill:** coin đang tải lịch sử và tiến độ.
- **Hàng đợi backtest:** QUEUED/RUNNING (run, setup, tiến độ, thời gian chạy), nút **Huỷ**; danh sách FAILED gần đây.
- **AI job:** danh sách job đang chạy và 50 job gần nhất (REQ-064).
- Tự làm mới mỗi 10 giây khi trang đang hiển thị.

### REQ-027 Xem rule trên chart — `/trade-bot/rules/:code/preview` và tab "Xem trên chart" trong trình sửa

Mockup: [png/RulePreview.png](mockups/png/RulePreview.png) · [html/RulePreview.dc.html](mockups/html/RulePreview.dc.html)

Mục đích: sau khi cấu hình rule hoặc setup, thấy ngay trên biểu đồ những chỗ engine cho là khớp, mà không phải chạy backtest.
- Có mặt ở: tab **Xem trên chart** cạnh tab JSON trong trình sửa rule (REQ-018, REQ-040) và trình sửa setup (REQ-011 tab Cấu hình); chạy được trên **bản nháp chưa lưu** (gửi spec đang sửa).
- Thanh điều khiển: coin, khung hiển thị (mặc định = khung kích hoạt), khoảng thời gian (mặc định 6 tháng gần nhất), nút **Chạy xem trước**; hiện số nến đã quét và thời gian chạy.
- Chart (`trade-chart`):
  - tam giác ở mọi nến mà **cả cây rule** khớp; với setup, kèm đường SL/TP gợi ý tại điểm đó;
  - marker riêng cho từng **nhánh con theo alias** (ví dụ `rej.touch` vòng vàng, `rej.rev` ô xanh); nhánh trả về điều kiện kéo dài (như `trend`) vẽ thành nền tô các đoạn đúng;
  - facts dạng giá vẽ thành đường/dải (vùng `zoneTop`–`zoneBottom`, MA), pivot đã xác nhận vẽ thành chấm;
  - rê chuột vào một điểm khớp hiện tooltip facts tại nến đó.
- Khung **Các nhánh**: cây alias thụt lề theo cấp, mỗi nhánh có ô bật/tắt lớp phủ và **số lần khớp** trong khoảng (nhánh điều kiện kéo dài hiện % số nến đúng). Server chỉ ra nhánh lọc mạnh nhất (tỷ lệ còn lại sau nhánh đó thấp nhất) thành một dòng gợi ý.
- Hành động: **Mở trên màn hình Chart** (giữ coin, khung, khoảng, spec), **Chạy backtest nhanh** (tạo run QUICK cho setup nháp; chỉ khi đang sửa setup).
- Lỗi: spec không hợp lệ → hiện lỗi REQ-040, không chạy; khoảng vượt 5000 nến của khung kích hoạt → yêu cầu thu hẹp; dữ liệu thiếu → đánh dấu đoạn thiếu trên chart.
- Màn hình Chart (REQ-025) có thêm lớp phủ **Rule / setup (xem trước)**: chọn một rule hoặc setup (phiên bản đã lưu) để vẽ cùng các lớp hiện có.

## Sửa cấu hình

### REQ-030 Duyệt và tắt setup
- **Duyệt** mở dialog:
  - chọn run (chỉ liệt kê run WALK_FORWARD, DONE, ĐẠT, thuộc đúng phiên bản và không cũ quá 30 ngày);
  - nhập lý do (bắt buộc);
  - hiện trước `liveParams` sẽ được áp dụng.
- Lỗi rào chắn từ server (§13.3) hiện theo từng điều kiện, bằng `app-validation-summary`.
- **Tắt** yêu cầu nhập lý do và xác nhận.
- Mọi thao tác hiện thông báo kết quả bằng `app-toast`.

### REQ-040 Trình sửa JSON rule/setup
- Dùng CodeMirror (`@codemirror/lang-json`) có sẵn trong dự án.
- Điền sẵn JSON của phiên bản đang chọn.
- Kiểm tra cú pháp ngay khi gõ. Kiểm tra nghiệp vụ bằng `POST /rules/validate` hoặc `POST /setups/validate`, debounce 800 ms; lỗi trả về là envelope 400 `TRADE_BOT_RULE_VALIDATION_FAILED` với danh sách `data.errors[]` (`field`, `code`, `message`, `allowed`), xem backend §8.5; được gạch chân đúng vị trí, và đồng thời liệt kê trong `app-validation-summary`.
- Khung bên cạnh: cây rule xem trước (`rule-tree-view`) cập nhật theo JSON hợp lệ gần nhất, và catalog tham số của evaluator đang đặt con trỏ.
- **Lưu** luôn tạo phiên bản nháp mới (`POST /rules` hoặc `POST /setups`), không bao giờ ghi đè phiên bản cũ. Sau khi lưu thì chuyển tới phiên bản vừa tạo.
- Rời trang khi còn thay đổi chưa lưu phải hỏi xác nhận.

## Gọi AI bằng nút

AI không còn được gọi qua chat thủ công. Mỗi nút tạo một **AI job** trong tradebot. Tradebot giao job cho agent `tradebot-analyst` của `ai-agent-mcrs`; agent tự gọi API tradebot rồi báo kết quả về. Quyết định chi tiết ở [ADR-001](../decisions/ADR-001-ai-agent-integration.md); phía backend ở §13.8.

### REQ-060 Mô hình AI job dùng chung
- Loại job: `REVIEW_RUN`, `REPLY_THREADS`, `EXPLORE_IDEA`, `DRAFT_RULE`, `COMPARE_RUNS`.
- Trạng thái: `QUEUED` → `RUNNING` → `SUCCEEDED` / `FAILED` / `STOPPED` / `TIMED_OUT`. Nhãn hiển thị: Đang chờ, AI đang làm, Xong, Lỗi, Đã dừng, Quá giờ.
- Component `ai-job-button` (bọc `app-button`): nhận `type`, `target`, nhãn; khi bấm gọi API-013. Nếu target đã có job `QUEUED`/`RUNNING` thì nút tự thay bằng chip trạng thái (REQ-063) thay vì tạo job mới. Server trả `409 AI_JOB_ALREADY_RUNNING` thì cũng hiện chip của job đang có.
- Store `aiJobs` trong feature giữ job theo `target`, cập nhật qua STOMP (API-017); khi mất kết nối thì polling API-014 mỗi 5 giây.
- Job xong (`SUCCEEDED`): toast kèm liên kết tới kết quả (review mới, luồng đã trả lời, phiên thử nghiệm, bản nháp rule/setup). Màn hình đang mở thì tự tải lại phần dữ liệu liên quan.
- Job lỗi hoặc quá giờ: toast lỗi kèm `errorMessage` và liên kết **Xem agent đã làm gì**.
- Quyền: tạo và dừng job `REVIEW_RUN`, `REPLY_THREADS`, `COMPARE_RUNS` cần `TRADE_BOT_RUNTIME_OPERATE`; `DRAFT_RULE` (`AI soạn từ mô tả`) và `EXPLORE_IDEA` (`Tạo phiên từ ý tưởng`) cần `TRADE_BOT_CONFIG_WRITE` vì agent tạo bản nháp (SEC-002). VIEWER chỉ thấy chip trạng thái.

### REQ-061 AI review lần chạy
- Vị trí: header Báo cáo lần chạy và trạng thái rỗng của tab Review AI (REQ-012).
- **AI review** (chưa có review) và **Review lại** (đã có) đều tạo job `REVIEW_RUN` với `target = { runId }`. **Review lại** mở dialog nhập ghi chú tuỳ chọn cho AI (ví dụ "tập trung vào lệnh thua năm 2024").
- Chỉ bật khi run `DONE`.
- Xong thì tab Review AI chuyển sang phiên bản review mới nhất.

### REQ-062 AI trả lời thảo luận
- **Gửi cho AI** trên một luồng `CHỜ AI` (REQ-020, REQ-015): job `REPLY_THREADS` với `target = { threadIds: [id] }`.
- **AI trả lời các luồng chờ (N)** ở Danh sách setup (REQ-010) và Hộp thảo luận (REQ-015): job `REPLY_THREADS` với `target = { scope: "ALL_AWAITING" }`.
- Khi job chạy, các luồng thuộc job hiện chip "AI đang trả lời".

### REQ-063 Chip trạng thái và nút Dừng
- Component `ai-job-status-chip` (`app-tag`): màu theo trạng thái, thời gian đã chạy, số lời gọi API và số backtest đã dùng so với giới hạn (ví dụ "12/60 lời gọi · 3/20 backtest").
- Bấm chip mở popover: loại job, người tạo, thời điểm bắt đầu, bước gần nhất của agent, nút **Dừng** (OPERATOR, có xác nhận) và liên kết **Xem agent đã làm gì** (REQ-064).
- **Dừng** gọi API-015; chip chuyển `STOPPED` khi server xác nhận.

### REQ-064 Nhật ký AI job — `/trade-bot/ai-jobs` và `/trade-bot/ai-jobs/:id`

Mockup: [png/AiJobLog.png](mockups/png/AiJobLog.png) · [html/AiJobLog.dc.html](mockups/html/AiJobLog.dc.html)

- Danh sách: loại, target (liên kết), trạng thái, người tạo, bắt đầu, thời lượng, số lời gọi, số backtest. Lọc theo loại, trạng thái, khoảng thời gian.
- Chi tiết ("Xem agent đã làm gì"):
  - Header: loại, target, trạng thái, playbook@phiên bản, giới hạn và mức đã dùng, nút **Dừng** khi đang chạy.
  - Dòng thời gian (`app-timeline`) từng lời gọi của agent (API-016): thời điểm, method và đường dẫn, tóm tắt body, mã trả về, thời gian xử lý. Lời gọi bị từ chối (ngoài phạm vi, vượt giới hạn) tô đỏ kèm lý do.
  - Kết quả cuối theo `outputSchema` (JSON bằng `app-json-viewer`) và liên kết tới các đối tượng agent đã tạo hoặc sửa.
- Người dùng VIEWER xem được; khi job đang chạy thì dòng thời gian cập nhật realtime.

### REQ-065 Nút AI ở các màn hình khác
| Nút | Màn hình | Loại job | `target` | Kết quả |
|---|---|---|---|---|
| **AI so sánh** | So sánh lần chạy (REQ-014) | `COMPARE_RUNS` | `{ runA, runB }` | Khối "Nhận xét so sánh của AI" |
| **AI soạn từ mô tả** | Trình sửa rule (REQ-018) và setup (REQ-011) | `DRAFT_RULE` | `{ kind: RULE\|SETUP, description, baseRef? }` | Bản nháp mới, mở thẳng trình sửa với bản đó |
| **Tạo phiên từ ý tưởng** | Phiên thử nghiệm (REQ-016), trạng thái rỗng của REQ-010 | `EXPLORE_IDEA` | `{ idea, budget, universe?, timeframe? }` | Phiên thử nghiệm mới, mở chi tiết phiên |

`AI soạn từ mô tả` chỉ tạo bản nháp, không chạy backtest và không kích hoạt rule.

## Component dùng chung trong feature

### REQ-050 `trade-chart`
- Dựa trên `lightweight-charts` (đã có trong dự án). Chuyển component `candle-chart` của module cũ sang feature mới rồi mở rộng.
- Input: coin, khung, khoảng thời gian, danh sách lệnh/tín hiệu, các lớp phủ (đường giá, dải vùng, vạch dọc), các khung phụ.
- Output: sự kiện bấm marker, sự kiện đổi khoảng nhìn (để tải thêm dữ liệu).
- Hỗ trợ giao diện sáng/tối theo theme của ứng dụng (token `--app-*`).

### REQ-051 Nến đang chạy realtime
- Đăng ký STOMP topic `/topic/candles.live.{instrumentId}`. Server đẩy cập nhật theo chu kỳ ghi 5 giây của luồng websocket.
- Khi nhận được thì cập nhật cây nến cuối của chart.
- Nếu quá 15 giây không có cập nhật thì hiện cờ "dữ liệu chậm".
- Huỷ đăng ký khi đóng ngăn hoặc rời trang.

### REQ-052 Component khác
`rule-tree-view`, `verdict-badge` (ĐẠT/KHÔNG ĐẠT kèm check trượt), `evidence-chip`, `thread-panel`, `metric-delta` (giá trị kèm chênh lệch), `ai-job-button`, `ai-job-status-chip`. Chuyển `equity-chart` từ module cũ sang và mở rộng để chồng nhiều đường.

## Hợp đồng API backend

Hợp đồng chi tiết nằm trong spec backend. Frontend KHÔNG ĐƯỢC tự đổi hợp đồng; cần đổi thì sửa spec backend trước.

| Mã | Nội dung | File backend |
|---|---|---|
| API-001 | Tổng hợp setup | [setup.md](../trade-bot-mcrs/setup.md) |
| API-002 | Review AI | [discussion.md](../trade-bot-mcrs/discussion.md) |
| API-003 | Thảo luận | [discussion.md](../trade-bot-mcrs/discussion.md) |
| API-004 | Ghi chú của setup | [discussion.md](../trade-bot-mcrs/discussion.md) |
| API-010 | Dữ liệu chart | [chart.md](../trade-bot-mcrs/chart.md) |
| API-011 | Realtime (STOMP) | [chart.md](../trade-bot-mcrs/chart.md) |
| API-012 | Xem trước rule | [rule.md](../trade-bot-mcrs/rule.md) |
| API-013–017 | AI job | [aijob.md](../trade-bot-mcrs/aijob.md) |
| §13.1–13.7 | Catalog, rule, setup, experiment, run, lệnh, phân tích, báo cáo, tín hiệu | [aijob.md](../trade-bot-mcrs/aijob.md) |
| §10.2 | Quản lý coin | [marketdata.md](../trade-bot-mcrs/marketdata.md) |

Response theo envelope của core 1.0.0: `{ traceId, path, status, data }` khi thành công, `{ traceId, path, status, errorCode, errorMessage }` khi lỗi; toast hiển thị `errorMessage` từ backend. Danh sách có phân trang trả `data: { data: [...], metadata: { totalPages, totalElements, size, currentPage } }`.

## Bảo mật

### SEC-001 Danh tính
Frontend KHÔNG ĐƯỢC gửi `createdBy`, `approvedBy`, tác giả tin nhắn. Backend lấy từ token Keycloak: token người dùng (người), token service account client `trade-bot-ai` (role `TRADE_BOT_AI`, gọi qua MCP server `tradebot-mcp`) kèm `X-AI-Job-Id` (AI), hoặc client của job service (job).

### SEC-002 Phân quyền
Dùng permission và ánh xạ vai trò **đang có** trong `permission.service.ts`, không đổi `APP_ROLE_PERMISSIONS`. Mỗi permission đối chiếu một-một với role Keycloak của backend (`TRADE_BOT_VIEWER`/`OPERATOR`/`ADMIN`, bảng ở backend §14):
- VIEWER có `TRADE_BOT_READ`;
- OPERATOR có thêm `TRADE_BOT_RUNTIME_OPERATE`;
- ADMIN có thêm `TRADE_BOT_CONFIG_WRITE`.

| Thao tác | Permission | Vai trò tối thiểu |
|---|---|---|
| Xem mọi màn hình trừ Vận hành | `TRADE_BOT_READ` | VIEWER |
| Comment, trả lời, chốt/mở lại luồng, sửa/xoá ghi chú của mình | `TRADE_BOT_RUNTIME_OPERATE` **[Đề xuất]** | OPERATOR |
| Màn hình Vận hành, huỷ run, resync coin | `TRADE_BOT_RUNTIME_OPERATE` | OPERATOR |
| Tạo và dừng AI job `REVIEW_RUN`, `REPLY_THREADS`, `COMPARE_RUNS` | `TRADE_BOT_RUNTIME_OPERATE` | OPERATOR |
| Tạo và dừng AI job `DRAFT_RULE`, `EXPLORE_IDEA` | `TRADE_BOT_CONFIG_WRITE` **[Đã chốt 2026-12-04]** | ADMIN |
| Xem danh sách và nhật ký AI job | `TRADE_BOT_READ` | VIEWER |
| Tạo rule/setup nháp, kích hoạt rule | `TRADE_BOT_CONFIG_WRITE` | ADMIN |
| Duyệt/tắt setup; thêm, bật/tắt, sửa phí coin; sửa/xoá mọi ghi chú | `TRADE_BOT_CONFIG_WRITE` | ADMIN |

Frontend ẩn hoặc vô hiệu hoá hành động theo quyền. Backend PHẢI kiểm tra quyền độc lập.

Agent AI (role `TRADE_BOT_AI`) KHÔNG có quyền duyệt hay tắt setup, sửa coin, hay tạo AI job. Duyệt setup luôn do người bấm.

### SEC-003 Nội dung từ AI
Mọi nội dung do AI viết (review, tin nhắn) PHẢI được render dạng markdown đã làm sạch. KHÔNG ĐƯỢC dùng `innerHTML` với nội dung thô. Liên kết trong nội dung chỉ được trỏ tới route nội bộ `/trade-bot/...`.

## Hiệu năng

### PERF-001 Phân trang phía server
Mọi bảng (setup, run, lệnh, tín hiệu, luồng, coin) PHẢI phân trang phía server. Báo cáo lần chạy KHÔNG ĐƯỢC tải toàn bộ lệnh của run một lần.

### PERF-002 Cập nhật dần
Tín hiệu mới và nến đang chạy cập nhật qua STOMP, KHÔNG ĐƯỢC tải lại cả trang. Nếu STOMP mất kết nối thì chuyển sang polling 30 giây và hiện cờ "đang dùng dự phòng".

### PERF-003 Theo dõi run đang chạy
Run `QUEUED`/`RUNNING`: polling `GET /runs/{id}` mỗi 5 giây khi tab trình duyệt đang hiển thị, dừng khi run kết thúc hoặc rời trang.

### PERF-004 Tải chart theo đoạn
- Màn hình Chart tải tối đa 5000 nến mỗi lần. Kéo sang trái thì tải thêm đoạn trước; dữ liệu đã tải được cache theo `(instrumentId, tf)`.
- Nếu khoảng nhìn vượt 5000 nến ở khung hiện tại thì gợi ý chuyển lên khung lớn hơn, không tự tải.
- Lớp phủ lệnh chỉ tải cho khoảng đang nhìn.

### PERF-005 Mục tiêu
- Danh sách setup hiển thị dưới 1 giây với 100 setup.
- Mở ngăn chart lệnh dưới 500 ms khi dữ liệu nến đã cache.
- Báo cáo lần chạy hiện header và tab Review AI trước; các tab khác chỉ tải khi được mở.

## Yêu cầu phi chức năng

### NFR-001 Gỡ bỏ `quant-backtest`
PHẢI xoá route, page, service, model, DTO, mapper, test, story, style và i18n key của `src/app/features/quant-backtest`, cùng nhóm menu `quantBacktest.nav.*`. Hai component `candle-chart` và `equity-chart` được **chuyển** sang `features/trade-bot/components` trước khi xoá module. KHÔNG ĐƯỢC giữ route chuyển hướng hay lớp tương thích. Biến `quantServiceUrl` và các tham chiếu `jobSchedulerUrl/quant-backtest` bị gỡ khỏi feature.

### NFR-002 Kiểm thử
- Unit test (vitest) cho store/facade, mapper, ánh xạ bằng chứng sang hành động điều hướng (REQ-022), và logic trạng thái luồng.
- Story (Storybook) cho `trade-chart`, `thread-panel`, `verdict-badge`, `evidence-chip`, `rule-tree-view`.
- E2E (Playwright): đi từ danh sách setup vào báo cáo, bấm bằng chứng để mở lệnh trên chart, tạo comment rồi chốt luồng; bấm **AI review**, thấy chip chuyển trạng thái tới Xong và review mới hiện ra (STOMP giả lập); bấm **Dừng** trên job đang chạy.
- Unit test cho store `aiJobs`: một job mỗi target, xử lý `409 AI_JOB_ALREADY_RUNNING`, chuyển sang polling khi mất STOMP.
- Mock service theo đúng hợp đồng API-001 tới API-017 để làm frontend trước khi backend xong; mock AI job tự chuyển trạng thái theo thời gian để thử chip và nhật ký.

### NFR-003 Tổ chức code
```
src/app/features/trade-bot/
 ├─ trade-bot.routes.ts
 ├─ api/            setups, runs, reviews, threads, notes, rules, signals, instruments, charts, ops, ai-jobs, stomp
 ├─ models/         dto + model + mapper
 ├─ stores/         setups.store, run-report.store, threads.store, chart.store, instruments.store, ai-jobs.store
 ├─ components/     trade-chart, equity-chart, rule-tree-view, verdict-badge, evidence-chip,
 │                  thread-panel, metric-delta, json-config-editor, ai-job-button, ai-job-status-chip
 └─ pages/          setups-list, setup-detail, run-report, run-compare, discussions,
                    experiments, rules, rule-preview, signals, instruments, operations, chart,
                    ai-jobs-list, ai-job-detail
```
