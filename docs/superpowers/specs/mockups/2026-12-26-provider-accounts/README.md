# Mockup: tài khoản provider

Chờ duyệt (2026-12-26). Đi cùng tài liệu `../../2026-12-26-provider-account-pool-design.md`.

Ảnh vẽ bằng HTML riêng theo màu và bố cục của portal, dữ liệu giả. Dùng để biết bố cục, nội dung và trạng thái; khi code thì dùng component dùng chung và chuỗi i18n, không chép CSS.

| Màn | Máy tính | Điện thoại | Component dùng chung |
|---|---|---|---|
| Danh sách | [may-tinh-1](may-tinh-1-danh-sach.png) | [dien-thoai-1](dien-thoai-1-danh-sach.png) | `app-page-shell`, `app-action-toolbar`, `app-summary-metric-card`, `app-quick-filters`, `app-table`, `app-badge`, `app-progress-meter` |
| Đăng nhập: chọn, rồi chờ xác nhận | [may-tinh-2](may-tinh-2-dang-nhap.png) | [dien-thoai-2](dien-thoai-2-dang-nhap.png) | `app-dialog`, `app-input-number`, `app-copyable-text` |
| Thêm bằng key / token (đang hiện lỗi thiếu token) | [may-tinh-3](may-tinh-3-them-token.png) | [dien-thoai-3](dien-thoai-3-them-token.png) | `app-dialog`, `app-input-number` |
| Sửa một tài khoản | [may-tinh-4](may-tinh-4-sua.png) | [dien-thoai-4](dien-thoai-4-sua.png) | `app-drawer`, `app-toggle-switch`, `app-input-number` |
| Đăng nhập agy: lấy link, rồi dán mã (**giai đoạn 3**) | [may-tinh-5](may-tinh-5-dang-nhap-agy.png) | [dien-thoai-5](dien-thoai-5-dang-nhap-agy.png) | `app-dialog`, `app-input-number` |

## Đọc ảnh

- Màn 2 và 5 trên máy tính xếp hai bước cạnh nhau cho dễ so; thực tế là một hộp thoại đổi nội dung. Ảnh điện thoại chỉ có bước sau.
- Màn 1 đến 4 vẽ theo giai đoạn 1, khi agy chưa bật.
- Tên tài khoản, phần trăm, giờ reset và mã `ABCD-12345` là dữ liệu giả.
- Tài khoản API key không đọc được hạn mức nên hiện `—`.
- Trước khi xoá tài khoản có hộp hỏi lại (không vẽ).

## Còn để ngỏ

- Mục menu "AI Agent" là mục mới. Cách khác: đặt dưới Tool MCRS, nhóm kho bí mật.
