# Thiết kế: Trade Bot thêm nguồn dữ liệu forex OANDA (đợt 2)

Trạng thái: chờ duyệt. Phạm vi: `services/trade-bot-mcrs` (chính), `web/dev-tool-web` (chọn nguồn khi thêm instrument), `cicd/k8s` của trade-bot-mcrs (cấu hình, secret).
Đợt 1 (chọn thay vì gõ tay) là thiết kế riêng: `2026-12-14-tradebot-chon-thay-vi-nhap-design.md`.

## Mục đích

Hiện hệ thống chỉ kéo nến coin từ Binance UM. Người dùng muốn kéo cả chart forex về để vẽ chart và backtest cùng cách với coin. Nguồn forex chọn OANDA vì sàn này hỗ trợ đặt lệnh qua API (đặt lệnh để dành cho lần sau).

## Mục tiêu / không mục tiêu

Mục tiêu:
- Thêm instrument forex (ví dụ `OANDA:EUR_USD`), đồng bộ nến M15 lịch sử và nến mới định kỳ, xem chart và chạy backtest trên H1/H4/D1 resample từ M15 như coin.
- Cuối tuần, khi thị trường đóng cửa, không bị tính là thiếu nến hay dữ liệu cũ.
- Không cần tài khoản OANDA để viết và test code; khi có token thì cấu hình K8s Secret là chạy thật.

Không làm trong đợt này:
- Live stream giá (đợt 3). Chart forex chỉ có nến đã đóng; không hiện "nến đang chạy".
- Đặt lệnh, quản lý tài khoản OANDA.
- Lưu bid/ask hay spread từng nến (xem "Quyết định của tôi").
- H4/D1 canh theo 17:00 New York (xem "Quyết định của tôi").
- Các nguồn forex khác (Yahoo, Dukascopy).

Anti-goal: không chèn nến giả (nến phẳng) vào cuối tuần để cho đủ 96 nến mỗi ngày, và không giả dữ liệu khi OANDA lỗi hay thiếu token (quy tắc No-Fallback).

## Hiện trạng liên quan

- Lưu nến theo "bucket ngày UTC" cố định 96 ô M15 (`CandleSlot.SLOTS_PER_DAY`, `DayBucket`, `CandleDayEntity`). Ô trống là `null`; có sẵn cơ chế `confirmedGaps` để đánh dấu "ô này đã xác nhận không có nến".
- `GapDetector`, `CandleGapRepairService`, `BackfillProcessor` coi ngày thiếu khi `count + confirmedGaps < 96`.
- `StaleDataPolicy.isStale` so với giờ hiện tại, không biết thị trường đóng cửa.
- `MarketSource` chỉ có `BINANCE_UM`; `CandleSyncCommandService` từ chối mọi nguồn khác; `ExchangeInfoRefresher` và `BinanceLiveCandleSupport` gắn cứng Binance.
- `MarketDataProvider` đã là port nhưng chỉ có một bean (adapter Binance), được inject thẳng vào bảy service.
- `Timeframe.floor` canh theo UTC; H1/H4/D1 được resample từ M15 theo UTC.
- `InstrumentId` cho phép `[A-Z0-9_]{1,20}`: `EUR_USD` hợp lệ, không phải sửa.

## Các phương án đã cân nhắc

- A (chọn): thêm `MarketSource.OANDA`, một adapter `integrations/oanda`, một registry chọn provider theo nguồn, và một `TradingCalendar` (port ở domain) cho biết ô M15 nào thị trường mở. Giữ nguyên cách lưu 96 ô.
- B: tách module và collection riêng cho forex. Nhân đôi toàn bộ sync, gap, query, backtest. Bị loại.
- C: giữ giả định 24/7, lấp cuối tuần bằng nến phẳng. Vi phạm No-Fallback, làm sai chỉ báo và backtest. Bị loại.

## Thiết kế (phương án A)

### 1. Nguồn và provider

- `MarketSource` thêm `OANDA`. Id dạng `OANDA:EUR_USD`.
- Port `MarketDataProvider` thêm `MarketSource source()`. Thêm `MarketDataProviders` (registry, application hoặc domain) với `get(MarketSource)`; nguồn chưa bật thì ném `ExternalServiceException`/`ValidationException` có mã lỗi rõ, không âm thầm bỏ qua.
- Bảy service đang inject `MarketDataProvider` đổi sang registry. `CandleSyncCommandService.validateCommand` bỏ kiểm tra cứng `BINANCE_UM`, thay bằng "nguồn đã bật".
- `ExchangeInfoRefresher` làm việc theo từng nguồn thay vì chỉ `BINANCE_UM`.

### 2. Adapter OANDA (`integrations/oanda/`)

- Gọi REST v20: `GET /v3/instruments/{instrument}/candles` (`granularity=M15`, `price=M`, giá mid, mỗi lần tối đa 1000 nến (giới hạn của port `CandleQuery`, thấp hơn mức 5000 của OANDA nên không cần phân trang), chỉ lấy `complete=true`) và `GET /v3/accounts/{accountId}/instruments` cho danh sách mã.
- Thời gian server: lấy từ giờ hệ thống (OANDA không có endpoint giờ riêng cần thiết); không tự bịa.
- Ánh xạ sang model có sẵn: `Candle(openTime, o, h, l, c, volume, quoteVolume)`. `volume` là số tick OANDA báo (không phải khối lượng giao dịch), `quoteVolume = 0`. `ExchangeSymbol`: `perpetual = true`, `onboardDate` = `oanda.history-start` trong cấu hình (mặc định `2022-01-01T00:00:00Z`; hệ thống lấy mốc này làm `historyStart` khi thêm instrument, nên không để quá xa), `tickSize` từ `pipLocation`/`displayPrecision`, `stepSize` từ `minimumTradeSize`.
- Cấu hình `oanda.*` trong `application.yml`: `enabled` (mặc định `false`), `rest-base-url` (demo `https://api-fxpractice.oanda.com`, thật `https://api-fxtrade.oanda.com`), `account-id`, `api-token`, retry và giới hạn tốc độ nhẹ. Token và account id lấy từ Secret K8s của service (`<service>-secret`), không đặt trong repo. `enabled=false` thì không tạo bean adapter.
- Lỗi 401/403/429/5xx của OANDA chuyển thành `ExternalServiceException` kèm mã lỗi riêng, giống cách Binance đang làm. Không retry vòng ngoài giới hạn đã cấu hình; không đổi cấu hình để lách giới hạn tốc độ.

### 3. Lịch giờ giao dịch (`TradingCalendar`)

- Port ở `domain`: `boolean isOpen(Instant slotOpenTime)` cho từng ô M15. Binance dùng bản `Always24x7` (hành vi hiện tại không đổi).
- Bản forex: mở từ Chủ nhật 17:00 đến Thứ Sáu 17:00 giờ `America/New_York` (xử lý DST bằng múi giờ, không cộng cứng giờ UTC). Ngày lễ đặc biệt không đưa vào lịch; ô nào OANDA không trả nến trong giờ mở thì đánh dấu `confirmedGaps` qua luồng sửa gap có sẵn.
- `DayBucket`/`GapDetector`/`CandleGapRepairService`/`BackfillProcessor`: số ô kỳ vọng của một ngày là số ô `isOpen` của ngày đó theo lịch của nguồn, thay cho hằng 96. Cách lưu 96 ô và `CandleDayEntity` giữ nguyên, nên dữ liệu coin cũ không cần migrate.
- `StaleDataPolicy` nhận thêm lịch: khi thị trường đang đóng thì mốc "mới nhất đáng lẽ phải có" là nến mở gần nhất trước giờ đóng, nên cuối tuần không báo dữ liệu cũ.
- `SeriesQualityChecker` bỏ qua các ô đóng cửa khi báo thiếu nến.

### 4. Đồng bộ

- Đồng bộ định kỳ (`CandleIncrementalSyncService`/`CandleReadySyncService`) và backfill chạy cho mọi nguồn đã bật, mỗi nguồn dùng provider và lịch của nó.
- Backfill lịch sử: OANDA không có kho archive như Binance, nên bỏ qua hai pha archive và chạy thẳng pha API từ `historyStart` hoặc ngày `from` người dùng chọn (resync dialog đợt 1), mỗi ngày một request tối đa 1000 nến.
- Không có luồng live cho `OANDA`: `LiveStreamRunner` chỉ đăng ký instrument Binance; instrument OANDA bị bỏ qua có log `LIVE_STREAM_SKIPPED source=OANDA`.

### 5. API và UI

- `GET /v1/admin/instruments/symbols?source=OANDA` (endpoint đợt 1) trả danh sách mã từ adapter OANDA. Nguồn đã tắt trả lỗi rõ ràng, UI hiện trạng thái lỗi (không quay về ô gõ tay).
- Dialog "Thêm coin" thêm bộ chọn nguồn (Binance UM, OANDA). Cột nguồn và nhãn trên chart hiển thị đúng nguồn. Bộ chọn chỉ liệt kê nguồn đã bật.
- Trên chart forex: không hiện huy hiệu "nến đang chạy" (không có live). Đủ khoá i18n `vi` và `en`.

### 6. Kiểm thử

- Domain: `TradingCalendar` (đóng/mở quanh DST, thứ Sáu, Chủ nhật), `GapDetector` theo lịch, `StaleDataPolicy` theo lịch.
- Adapter: WireMock với phản hồi ghi sẵn theo tài liệu OANDA v20 (nến đầy đủ, nến `complete=false`, trang 5000, 401, 429). Không gọi mạng thật.
- Service: đồng bộ OANDA không tạo gap cuối tuần; coin Binance giữ nguyên hành vi (hồi quy).
- Controller: endpoint symbols với `source=OANDA` có test 401/403/2xx.
- FE: unit test bộ chọn nguồn; Playwright e2e thêm instrument OANDA bằng lớp mock.

## Quyết định của tôi (anh kiểm tra)

1. Chỉ lưu giá mid, chưa lưu bid/ask hay spread từng nến. Lý do: thêm cột lưu trữ ảnh hưởng schema và backtest; có thể thêm sau mà không phá dữ liệu. Backtest forex dùng spread cố định cấu hình theo instrument (phí hiện có). Lệch so với phác thảo cũ trong chat ("giữ bid/ask").
2. H1/H4/D1 vẫn canh theo UTC như coin, chưa theo 17:00 New York như chart OANDA/TradingView. Hệ quả: nến D1 forex không trùng nến D1 của OANDA; chỉ ảnh hưởng nếu anh so chart với sàn. Làm đúng cần cấu hình phiên theo từng instrument và đổi `Resampler`, để đợt sau.
3. Không đưa ngày lễ vào lịch; dựa vào cơ chế gap đã xác nhận.
4. `OANDA_ENABLED=false` mặc định, nên triển khai code này không ảnh hưởng môi trường đang chạy cho đến khi có token.

## Việc anh cần làm ngoài code

Tạo tài khoản demo OANDA, lấy account id và API token, đưa vào Secret K8s của `trade-bot-mcrs` (không dán vào chat hay repo). Sau đó bật `OANDA_ENABLED=true` và chạy thử trên instrument demo.

## Rủi ro và điểm chưa chắc

- Chưa kiểm chứng với OANDA thật (chưa có tài khoản): chi tiết định dạng phản hồi lấy từ tài liệu; sẽ cần một lần chạy thật để xác nhận số nến mỗi trang, `pipLocation` và hành vi ngày lễ.
- Cơ chế `confirmedGaps` sẵn có đã tự xác nhận các ô cuối tuần sau một lần sửa gap, nên lịch giao dịch chỉ cần dùng ở bốn chỗ: gap detector, backfill, chất lượng chuỗi và dữ liệu cũ. Bucket 96 ô và `CandleDayEntity` không đổi. Kế hoạch phải có test hồi quy riêng cho coin.
- Màn "Khám phá ý tưởng" và xem trước rule đang coi mã ngắn là Binance; instrument forex có thể chưa dùng được ở đó trong đợt này.
