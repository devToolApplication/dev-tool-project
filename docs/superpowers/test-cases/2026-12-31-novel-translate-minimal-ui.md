# Test case — Giao diện gọn Dịch truyện

## Điều kiện chung

- **UT:** Vitest/TestBed, không gọi mạng; mock API trả fixture hoặc lỗi có chủ đích.
- **E2E:** Playwright Chromium trên bản production build đã được serve, API thật, đăng nhập Keycloak. Dùng `E2E_KEYCLOAK_USERNAME`, `E2E_KEYCLOAK_PASSWORD`, `E2E_APP_BASE_URL` từ `.env` cục bộ; không ghi giá trị vào repo.
- Mỗi run tạo dữ liệu có tên bắt đầu `e2e-minimal-ui-<run-id>-`; teardown chỉ xoá dữ liệu mang đúng tiền tố, kể cả khi case fail. Không dùng dữ liệu người dùng khác.
- Cần fixture độc lập cho quyền `NOVEL_TRANSLATE_READ` + `NOVEL_TRANSLATE_CONFIG_WRITE`, read-only và không có quyền đọc ngữ cảnh. Case lỗi thật cần backend test có thể chủ động trả 5xx cho một endpoint mà không giả lập response trong browser.

- **An toàn dữ liệu thật (ưu tiên hơn từng case E2E):** không tạo truyện vì không có API xoá; dùng một truyện có sẵn để xem. Chỉ ghi vào thứ xoá lại được (mục văn phong, quy tắc, quan hệ, thể loại) với tiền tố `e2e-minimal-ui-<run-id>-`. Không bấm xác nhận Đăng/Gỡ, không lưu đè thông tin truyện, không chạy audio. Chỗ nào case dưới viết khác thì theo dòng này.
- **Phần cần hạ tầng chưa có:** tài khoản chỉ đọc hoặc không có quyền đọc ngữ cảnh (E2E-01, 02, 03, 08) và backend chủ động trả 5xx (E2E-07). Không có thì ghi `KHÔNG CHẠY` kèm lý do trong bằng chứng; phần đó chỉ được UT-01, 02, 03, 07 phủ. Không mock trong E2E.
- Chỗ plan và spec lệch nhau (số Đã duyệt/Chờ đăng) thì theo spec.

## UT-xx (unit/component)

### UT-01 — Danh sách tab theo quyền
- **AC / Task:** AC-01; Task 1.
- **Điều kiện đầu:** Có fixture quyền đọc và không đọc ngữ cảnh.
- **Bước:** Gọi `toDetailTabs(true)` và `toDetailTabs(false)`; kiểm tra thứ tự/giá trị.
- **Dữ liệu:** quyền đọc `true`, `false`.
- **Kết quả mong đợi:** Có quyền: đúng 5 giá trị `chapters, proposals, terms, style, publish`; không quyền: chỉ `chapters`.

### UT-02 — Ánh xạ query tab cũ, không vượt quyền
- **AC / Task:** AC-02; Task 1.
- **Điều kiện đầu:** Hàm xử lý tab nhận query và quyền đọc.
- **Bước:** Kiểm tra query từng giá trị cũ, query lạ và quyền bị thiếu.
- **Dữ liệu:** `address`, `rules`, `genres`, `audio`, `unknown`; quyền `true/false`.
- **Kết quả mong đợi:** `address|rules` → `style`; `genres|audio` → `publish`; query lạ hoặc bất kỳ query cũ nào khi không có quyền → `chapters`.

### UT-03 — Ghép thẻ Văn phong và giữ thao tác
- **AC / Task:** AC-03; Task 2.
- **Điều kiện đầu:** Khung Văn phong nhận `novelId`; API component con có fixture thành công và rỗng.
- **Bước:** Mở tab; kiểm tra ba thẻ; chuyển Xưng hô ↔ Quan hệ; mở Thêm/Sửa/Xoá; lặp lại với quyền ghi tắt.
- **Dữ liệu:** `e2e-minimal-ui-style-1`, một quy tắc, một xưng hô, một quan hệ; lượt hai trả danh sách rỗng.
- **Kết quả mong đợi:** Ba thẻ `Giọng văn chung`, `Quy tắc bắt buộc`, `Nhân vật`; mặc định hiện Xưng hô, chuyển sang Quan hệ hiện đúng bảng; thao tác cũ mở đúng dialog; dữ liệu rỗng hiện empty state; không quyền ghi thì không có nút thêm/sửa/xoá/lưu.

### UT-04 — Ghép thẻ Đăng truyện
- **AC / Task:** AC-04; Task 3.
- **Điều kiện đầu:** Các component publish, genre, status và audio được cấp fixture.
- **Bước:** Mở tab; mở/quản lý thể loại; kích hoạt Đăng và Gỡ; xác nhận dialog.
- **Dữ liệu:** thể loại `e2e-minimal-ui-genre-1`, truyện chưa đăng; API publish/unpublish thành công.
- **Kết quả mong đợi:** Có `Thông tin truyện`, `Trang đọc`, `Audio`; thể loại nằm trong form; nút `Quản lý thể loại` mở dialog có thêm/xoá; Đăng/Gỡ yêu cầu xác nhận trước khi gọi API.

### UT-05 — Danh sách loại đề xuất
- **AC / Task:** AC-05; Task 4.
- **Điều kiện đầu:** Proposal store có fixture `PENDING`.
- **Bước:** Kiểm tra options; chọn từng loại; chọn Tất cả; lặp lại với danh sách rỗng.
- **Dữ liệu:** một đề xuất mỗi loại `TERM`, `ADDRESS`, `RELATION`, `STYLE`, `FACT`, `GENRE`.
- **Kết quả mong đợi:** Đúng 5 options: Tất cả, Thuật ngữ, Xưng hô, Quan hệ, Văn phong; mỗi loại được lọc đúng; Tất cả hiện cả `FACT` và `GENRE`; danh sách rỗng hiển thị empty state.

### UT-06 — Menu tìm nguồn truyện
- **AC / Task:** AC-06; Task 1.
- **Điều kiện đầu:** Navigation config và `NovelListPage` được nạp.
- **Bước:** Tìm item `novelTranslate.sourceSearch`; bấm nút tìm nguồn trên danh sách.
- **Dữ liệu:** route cũ `/novel-translate/source-search`.
- **Kết quả mong đợi:** Item menu không tồn tại; nút danh sách vẫn điều hướng đúng route trên.

### UT-07 — Lỗi một thẻ, rỗng và chỉ đọc
- **AC / Task:** AC-07; Task 2, 3; Task 5.
- **Điều kiện đầu:** Khung Văn phong/Đăng truyện nhận fixture lỗi độc lập từng component và quyền ghi.
- **Bước:** Cho API Audio lỗi, rồi API một thẻ Văn phong lỗi; kiểm tra thẻ sibling; lặp với quyền ghi tắt và fixture rỗng.
- **Dữ liệu:** lỗi có `errorMessage` xác định; các danh sách còn lại thành công/rỗng.
- **Kết quả mong đợi:** Thẻ lỗi hiển thị error state và thông điệp; thẻ sibling vẫn hiển thị; rỗng không bị trình bày như lỗi; không quyền ghi thì không có nút thêm/sửa/xoá/lưu trong mọi thẻ.

## E2E-xx (Playwright, trang thật)

### E2E-01 — Năm tab và tab theo quyền
- **AC / Task:** AC-01; Task 1.
- **Điều kiện đầu:** Truyện fixture tồn tại; có phiên bản app build và tài khoản đọc/người không có quyền đọc ngữ cảnh.
- **Bước:** Với tài khoản đọc, mở chi tiết; sau đó đăng nhập tài khoản không có quyền đọc ngữ cảnh và mở cùng truyện.
- **Dữ liệu:** Truyện `e2e-minimal-ui-<run-id>-novel`.
- **Kết quả mong đợi:** Tài khoản đọc thấy đúng 5 tab theo thứ tự Chương, Đề xuất, Thuật ngữ, Văn phong, Đăng truyện; tài khoản còn lại chỉ thấy Chương.

### E2E-02 — URL tab cũ và chặn vượt quyền
- **AC / Task:** AC-02; Task 1.
- **Điều kiện đầu:** Truyện fixture tồn tại; tài khoản đọc và tài khoản không có quyền đọc ngữ cảnh.
- **Bước:** Mở lần lượt URL `?tab=address`, `rules`, `genres`, `audio`; lặp URL `?tab=rules` và `?tab=audio` bằng tài khoản không quyền.
- **Dữ liệu:** ID truyện fixture, bốn query cũ.
- **Kết quả mong đợi:** Hai query đầu chọn tab Văn phong, hai query sau chọn Đăng truyện; tài khoản không quyền luôn ở Chương, không render component Văn phong/Đăng truyện.

### E2E-03 — Thao tác Văn phong và chỉ đọc
- **AC / Task:** AC-03; Task 2.
- **Điều kiện đầu:** Truyện fixture có dữ liệu văn phong; có tài khoản ghi và read-only.
- **Bước:** Mở Văn phong; kiểm tra thẻ; chuyển Xưng hô/Quan hệ; thêm quy tắc, sửa/xoá một dòng; mở lại bằng read-only.
- **Dữ liệu:** Tên/giá trị đều bắt đầu `e2e-minimal-ui-`.
- **Kết quả mong đợi:** Ba thẻ hiển thị; mỗi chế độ Nhân vật hiện đúng bảng; thao tác ghi hoàn tất qua UI và được tải lại; read-only không thấy nút thêm/sửa/xoá/lưu. Teardown xoá fixture của run.

### E2E-04 — Đăng truyện, thể loại và audio
- **AC / Task:** AC-04; Task 3.
- **Điều kiện đầu:** Truyện fixture và tài khoản ghi; backend publish/audio hoạt động.
- **Bước:** Mở Đăng truyện; lưu thông tin; mở dialog quản lý thể loại, thêm rồi xoá thể loại fixture; kiểm tra Trang đọc/Audio; bấm Đăng và Gỡ rồi xác nhận.
- **Dữ liệu:** `e2e-minimal-ui-<run-id>-genre`, tên/giới thiệu truyện có tiền tố run.
- **Kết quả mong đợi:** Form, thể loại, Trang đọc và Audio đều hiển thị; dialog quản lý mở đúng; thể loại thêm/xoá có phản hồi sau tải lại; thao tác Đăng/Gỡ chỉ gửi sau xác nhận. Teardown xoá fixture của run.

### E2E-05 — Lọc đề xuất và loại khác
- **AC / Task:** AC-05; Task 4.
- **Điều kiện đầu:** Truyện có đề xuất chờ xử lý của ít nhất `TERM`, `ADDRESS`, `RELATION`, `STYLE`, `FACT`.
- **Bước:** Mở Đề xuất; so options; chọn Tất cả rồi từng loại; chọn loại không có dòng.
- **Dữ liệu:** Mỗi fixture title/reason bắt đầu `e2e-minimal-ui-`; một dòng `FACT`.
- **Kết quả mong đợi:** Chỉ có 5 options được nêu trong AC; Tất cả hiện dòng `FACT`; từng filter chỉ hiện đúng loại; loại không có dòng trả 0 hàng/empty state. Teardown xoá proposal fixture.

### E2E-06 — Tìm nguồn truyện từ danh sách
- **AC / Task:** AC-06; Task 1.
- **Điều kiện đầu:** Đăng nhập và mở menu Dịch truyện.
- **Bước:** Kiểm tra menu trái; mở danh sách truyện; bấm nút Tìm nguồn truyện.
- **Dữ liệu:** Không tạo fixture.
- **Kết quả mong đợi:** Menu trái không có `Tìm nguồn truyện`; nút ở danh sách mở `/novel-translate/source-search`.

### E2E-07 — Cô lập lỗi tải và trạng thái rỗng
- **AC / Task:** AC-07; Task 2, 3; Task 5.
- **Điều kiện đầu:** Backend test có fault injection 5xx cho riêng endpoint Audio; API còn lại hoạt động; có truyện không có dữ liệu quy tắc/nhân vật.
- **Bước:** Bật lỗi Audio; mở Đăng truyện; kiểm tra form và Trang đọc; mở Văn phong với fixture rỗng; tắt fault sau case.
- **Dữ liệu:** Truyện `e2e-minimal-ui-<run-id>-empty`; lỗi Audio 5xx được tạo ở backend, không intercept/mock trong Playwright.
- **Kết quả mong đợi:** Audio hiện error state; form Thông tin truyện và Trang đọc vẫn hiển thị; danh sách rỗng hiện empty state, không hiện lỗi. Fault được khôi phục và fixture được dọn kể cả khi test fail.

### E2E-08 — Responsive 375px và quyền ghi
- **AC / Task:** AC-07; Task 2, 3, 5.
- **Điều kiện đầu:** Build production; có truyện fixture và tài khoản read-only.
- **Bước:** Đặt viewport đúng 375×812; mở Đề xuất, Văn phong, Đăng truyện; đo tràn ngang; kiểm tra nút thao tác bằng role.
- **Dữ liệu:** Truyện `e2e-minimal-ui-<run-id>-novel`, dữ liệu dài có tiền tố run.
- **Kết quả mong đợi:** Với từng tab, `document.documentElement.scrollWidth <= window.innerWidth`; các thẻ Văn phong/Đăng truyện xếp một cột; read-only không thấy nút thêm/sửa/xoá/lưu. Teardown xoá fixture của run.

## Đối chiếu AC → UT / E2E

| AC | UT | E2E |
|---|---|---|
| AC-01 | UT-01 | E2E-01 |
| AC-02 | UT-02 | E2E-02 |
| AC-03 | UT-03 | E2E-03 |
| AC-04 | UT-04 | E2E-04 |
| AC-05 | UT-05 | E2E-05 |
| AC-06 | UT-06 | E2E-06 |
| AC-07 | UT-07 | E2E-07, E2E-08 |

## Chỉnh test đã viết

- `voice-tab.component.spec.ts`, `story-tab.component.spec.ts`: fixture thiếu khai báo component con (NG0304). Chỉ được sửa phần cấu hình TestBed (imports, declarations, providers, dữ liệu giả); không đổi hay bỏ assertion.
