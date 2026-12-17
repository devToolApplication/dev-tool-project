# Thiết kế: Trade Bot chọn thay vì gõ tay (đợt 1)

Trạng thái: chờ duyệt. Phạm vi: `web/dev-tool-web` (feature trade-bot) và `services/trade-bot-mcrs` (một endpoint đọc).
Đợt 2 (nguồn dữ liệu forex OANDA) là thiết kế riêng, xem mục "Ngoài phạm vi".

## Mục đích

Nhiều ô trong Trade Bot bắt người dùng gõ những giá trị thuộc một tập cố định (ngày, danh sách coin, khung thời gian, tag, mã coin). Gõ tay dễ sai định dạng và chỉ biết sai sau khi gửi. Đợt này đổi các ô đó sang ô chọn.

## Mục tiêu / không mục tiêu

- Mục tiêu: người dùng không còn gõ `YYYY-MM-DD`, không gõ danh sách phân tách bằng dấu phẩy, và chọn mã coin từ danh sách khi thêm coin.
- Không làm: trình soạn cấu hình setup (ô JSON), ô văn bản tự do (ý tưởng, lý do, kết luận), nguồn forex.
- Anti-goal: không tạo dữ liệu giả khi API lỗi (quy tắc No-Fallback). Danh sách không tải được thì báo lỗi và cho thử lại, không quay về ô gõ tay.

## Các phương án đã cân nhắc

- A: chỉ thay ô nhập bằng component `app-*` có sẵn, "Thêm coin" vẫn gõ.
- B (đã chọn): như A, thêm endpoint BE trả danh sách mã để "Thêm coin" chọn từ danh sách.
- C: dựng bộ chọn chung `tb-*` cho mọi màn. Quá lớn so với 4 chỗ cần sửa.

## Thiết kế

| Hộp thoại | Trước | Sau |
|---|---|---|
| Tải lại từ… (`resync.dialog`) | gõ `YYYY-MM-DD` | `app-date-picker`, chọn một ngày, không cho chọn ngày tương lai; nút nhanh 1 tháng, 3 tháng, 1 năm |
| Khám phá ý tưởng (`explore-idea-dialog`) | gõ universe và khung thời gian | `app-select-multi` khung thời gian (M15, H1, H4, D1); `app-select-multi` coin lấy từ API instruments; để trống nghĩa là tất cả |
| Sửa phí (`edit-fees.dialog`) | gõ tag `major, alt` | `app-input-multi` dạng chip, gợi ý các tag đang có trên các coin |
| Thêm coin (`add-instrument.dialog`) | gõ mã | `app-auto-complete` tìm theo mã, loại bỏ các mã đã thêm |

- Tất cả dùng component `app-*` trong `shared/ui/primitives`, không import `primeng/*` trực tiếp.
- Lỗi tải danh sách: hiện trạng thái lỗi kèm nút thử lại.
- i18n: đủ khoá `vi` và `en`. Mobile-first theo quy tắc FE.

### BE: danh sách mã có thể thêm

- Endpoint chỉ đọc: `GET /v1/admin/instruments/symbols?source=BINANCE_UM&q=<tiền tố>`, phân trang, mặc định tối đa 50 dòng.
- Nguồn dữ liệu: thông tin sàn đã lưu bởi `ExchangeInfoRefresher` (cần xác nhận khi lập plan rằng danh sách đầy đủ đã được lưu; nếu chưa thì lấy qua `MarketDataProvider.findExchangeSymbols()` và cache).
- Loại các mã đã có trong instruments. Chỉ trả mã đang giao dịch.
- Phân quyền theo bộ quy tắc Keycloak hiện có; controller có test 401, 403 và 2xx.

## Ràng buộc

- Tuân thủ `docs/standards/rules/fe-code-structure-rules.md` và `be-code-structure-rules.md`.
- Unit test FE và BE phải pass 100%. Có Playwright e2e cho luồng thêm coin và tải lại dữ liệu.

## Ngoài phạm vi (đợt 2: forex OANDA)

Thiết kế riêng, đã thống nhất hướng: thêm `OANDA` vào `MarketSource`, id `OANDA:EUR_USD`, adapter v20 đọc nến M15 (giá mid, lưu thêm bid/ask), host demo trước, lịch giờ giao dịch theo sàn, nến D1 chốt 17:00 New York, token trong Secret K8s. Đặt lệnh qua API để sau. Người dùng chưa có tài khoản OANDA nên phần code dùng dữ liệu ghi sẵn để test, chưa thử với dữ liệu thật.
