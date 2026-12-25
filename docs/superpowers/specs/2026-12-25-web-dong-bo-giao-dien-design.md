# Đồng bộ giao diện các menu của dev-tool-web theo màn Setup

## Mục đích

Mỗi menu đang hiển thị một kiểu: đầu trang, khối số liệu, bộ lọc, nút trong bảng, ngày giờ. Cần một chuẩn duy nhất, lấy màn **Trade Bot > Setup** làm mẫu, để các màn nhìn như một app và màn mới tự đúng chuẩn.

- **Làm:** đưa chuẩn vào khung dùng chung, chuyển các màn sang, ghi vào rule FE, thêm test chặn lệch.
- **Không làm:** thiết kế lại bảng màu hay điều hướng; đổi nghiệp vụ, API; viết lại màn không phải danh sách (Chart, Kết nối và token, báo cáo run, trình đọc truyện).
- **Coi là hỏng nếu:** chuyển màn làm mất một thao tác hay một thông tin đang có, hoặc vỡ màn ở 375px hay chủ đề tối.

## Chuẩn

```
Tiêu đề + mô tả ngắn                          [Nút chính]
[ Số 1 | Số 2 | Số 3 ]          chỉ khi màn có số tổng
(Tất cả) (Đang chạy) …                           [Lọc]
Bảng; cuối bảng phân trang
```

1. **Đầu trang:** tiêu đề và một dòng mô tả; nút chính ở góc phải. Màn mở từ menu không có breadcrumb (thanh trên cùng đã có). Màn chi tiết giữ đường dẫn về màn cha, không có "Home".
2. **Số liệu tổng:** `app-stat-strip`. Không dùng thẻ rời, không viết thành câu.
3. **Bộ lọc:** lọc theo trạng thái hoặc loại là chip (`app-quick-filters`), các trường còn lại nằm sau nút "Lọc". Màn chỉ có một ô tìm kiếm thì hiện luôn ô đó.
4. **Nút trên dòng:** nút icon có `ariaLabel` và chú thích khi rê chuột, cột cuối, canh phải. Xoá luôn hỏi xác nhận. Bấm nút không mở dòng.
5. **Ngày giờ:** `dd/MM/yyyy HH:mm` theo giờ máy, qua `shared/utils/date-time.ts`. Lịch sử chạy job được thêm giây. Ngoại lệ: thời gian tương đối ("5 phút trước") ở thảo luận và review, nhật ký gọi AI chỉ hiện giờ, trục biểu đồ.
6. **Ba trạng thái:** đang tải, rỗng, lỗi theo rule FE mục 11.4.

Điểm 1 (bỏ breadcrumb), 4 và 5 là phần màn Setup không quyết được; đã đề xuất với người dùng cùng lúc hỏi cách làm.

## Các cách đã cân nhắc

1. **Sửa khung chung rồi chuyển từng màn (người dùng chọn).** Tốn công đầu, màn mới tự đúng.
2. **Chỉ sửa từng màn.** Nhanh hơn, nhưng không có cột nút dùng chung nên dễ lệch lại.
3. **Sinh màn từ cấu hình.** Đồng bộ tuyệt đối, phải viết lại nhiều, khó làm ô đặc thù.

## Thay đổi ở khung chung

- `app-table` / `TableConfig`: thêm khai báo nút dòng (icon, key nhãn, mức nguy hiểm, điều kiện ẩn, khoá, đang chạy, `data-testid`) và một output báo nút nào, dòng nào. `app-list-page` chuyển tiếp output. Không khai báo thì bảng như cũ. Chế độ thẻ trên mobile vẫn hiện nút. Có spec và story.
- `date-time.ts`: thêm hàm có giây. Feature không dùng pipe `date`, `formatDate` của Angular, `toLocale…` cho ngày giờ; các hàm `formatDate` riêng trong feature bỏ.
- Test chặn lệch (vitest quét mã trong `features/`, theo kiểu `theme/tokens.spec.ts`): cấm các cách định dạng ngày ở trên, cấm `[breadcrumb]` ở màn menu, cấm tự vẽ cột nút (`appTableCell="actions"`). Màn chưa chuyển nằm trong danh sách miễn, giảm dần về rỗng.
- Rule FE (`docs/standards/rules/fe-code-structure-rules.md`, mục 10 và 11): ghi sáu điểm trên, thêm dòng vào checklist mục 16.

## Màn cần chuyển

| Đợt | Màn | Việc chính |
|---|---|---|
| 1 | Khung chung, rule, test | như trên |
| 2 | Kho file: File, Kho lưu trữ, Secret | breadcrumb, cột nút, ngày |
| 3 | Job Scheduler: Cấu hình job, Danh mục service | breadcrumb, 3 thẻ số thành dải, chip lọc, nút chữ thành icon, ngày |
| 4 | Tool MCRS: Máy thuê, Cấu hình máy đọc, Tài khoản, Kết nối và token | breadcrumb, tổng tiền thành dải số, cột nút, ngày |
| 5 | Trade Bot: Coin, Tín hiệu, Thư viện rule, Phiên thử nghiệm, AI job, chi tiết setup | dấu "…" thành icon, số liệu thành dải, chip lọc, breadcrumb, ngày |
| 6 | Dịch truyện: Danh sách, Tìm nguồn; Cài đặt | đầu trang có mô tả, chip lọc cùng kiểu, breadcrumb |

Màn không phải danh sách giữ bố cục riêng, chỉ theo điểm 1, 2, 5. Coin giữ khung hai cột, danh sách tiểu thuyết giữ lưới thẻ.

## Kiểm

Mỗi đợt: `npm run test`, lint, build; E2E trong `e2e/` cho màn đã chuyển ở 375px và 1440px; chụp trước và sau ở cả hai chủ đề để người dùng xem. Giữ nguyên các `data-testid` đang có.

## Để người thi công tự quyết

Tên kiểu và thuộc tính của nút dòng, icon cho từng thao tác, key i18n, nhãn chip từng màn (lấy từ giá trị lọc đang có).
