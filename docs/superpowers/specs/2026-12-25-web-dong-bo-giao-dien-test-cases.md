# Test case màn hình — đồng bộ giao diện dev-tool-web

## Quy ước

- Đây là kịch bản kiểm thử giao diện thủ công, đồng thời là nguồn chuyển thành Playwright; không yêu cầu gọi hệ thống ngoài bài kiểm.
- Route dưới đây viết tương đối với `/`; route menu đầy đủ lần lượt `/file/...`, `/job-scheduler/...`, `/tool-mcrs/...`, `/trade-bot/...`, `/novel-translate/...`, `/settings`.
- Nhãn trong ngoặc kép dùng đúng giá trị vi trong `src/app/core/i18n/features/*.i18n.json`; nhãn dự kiến thêm theo plan nhưng chưa có trong code được ghi `(mới)`. Khi chạy bản en, đối chiếu giá trị en tương ứng, không dịch thủ công.
- Điều kiện quyền ghi theo route guard hiện tại. “Không quyền” nghĩa là truy cập URL trực tiếp bằng tài khoản thiếu permission đó và xác nhận bị chặn; không giả định tên role nếu code chỉ định permission.
- Dữ liệu thử cần được chuẩn bị bằng fixture/test environment, không ghi token hoặc thông tin bí mật vào báo cáo.

## Kho file

### File — `/file/files` (`FILE_READ`)

| ID | Mục tiêu | Điều kiện/dữ liệu | Bước | Kết quả mong đợi | Ưu tiên | Viewport |
|---|---|---|---|---|---|---|
| FILE-01 | Chuẩn đầu trang và giữ thao tác file | Có file với link công khai; quyền `FILE_READ` | Mở màn, kiểm tra đầu trang và từng thao tác hiện có; tải/copy link | Hiện “File”, mô tả “File đã tải lên và link công khai”; không breadcrumb; các thao tác tải/copy còn nguyên; nút dòng là icon có tên truy cập được, cột cuối, canh phải | P1 | 1440px |
| FILE-02 | Giữ bộ lọc khi phân trang | Có nhiều file thuộc hai kho | Chọn chip loại file, lọc theo tên và kho, sang trang 2 | Bộ lọc và chip vẫn giữ khi chuyển trang; kết quả đúng. Màn này hiện không ghi bộ lọc lên URL, tải lại trang thì về mặc định | P1 | 1440px |
| FILE-03 | Xác nhận xóa và không kích hoạt mở dòng | Có file | Bấm nút xóa của một dòng, hủy; mở lại rồi xác nhận; bấm nút khác | Hiện xác nhận xóa; hủy không đổi dữ liệu; xác nhận chỉ xóa đúng file; thao tác dòng không mở nhầm chi tiết/dòng | P1 | 1440px |
| FILE-04 | Ngày giờ và lỗi API | File có `createdAt`; lần lượt API trả lỗi | Đối chiếu thời gian với giờ máy; gây lỗi tải danh sách và lỗi thao tác tải/xóa | Ngày hiển thị `dd/MM/yyyy HH:mm` theo giờ máy; thông báo lỗi hiện rõ, không giả dữ liệu; thao tác thất bại không báo thành công | P1 | 1440px |
| FILE-05 | Rỗng, tải và quyền | Lần lượt API chậm, trả danh sách rỗng; tài khoản không có `FILE_READ` | Mở màn ở từng tình huống; truy cập trực tiếp khi thiếu quyền | Có trạng thái loading; rỗng hiện “Chưa có file nào”; không quyền bị guard chặn, không lộ dữ liệu | P1 | 1440px |

### Kho lưu trữ — `/file/storages` (`FILE_READ`)

| ID | Mục tiêu | Điều kiện/dữ liệu | Bước | Kết quả mong đợi | Ưu tiên | Viewport |
|---|---|---|---|---|---|---|
| FILE-06 | Đầu trang, tạo/sửa kho và giữ dữ liệu | Có kho gắn file | Kiểm tra đầu trang; thêm kho, sửa kho, mở lại kho có file | Hiện “Kho lưu trữ”, mô tả “Nơi file được lưu”; có “Thêm kho”; form và thông tin kho/file vẫn đầy đủ, không mất thao tác cũ | P1 | 1440px |
| FILE-07 | Xóa kho có xác nhận | Có kho | Bấm xóa, hủy rồi thử lại xác nhận | Hủy giữ nguyên; xác nhận xóa đúng kho; file đã tải vẫn mở được bằng link như thông báo xác nhận | P1 | 1440px |
| FILE-08 | Loading/rỗng/lỗi | API chậm, rỗng, lỗi; kho có ngày giờ | Mở màn ở từng dữ liệu | Loading rõ; rỗng hiện “Chưa có kho nào”; lỗi hiện “Không tải được danh sách kho” | P1 | 1440px |
| FILE-09 | Quyền và hiển thị mobile | Tài khoản không có `FILE_READ`; có kho đủ dữ liệu | Truy cập URL trực tiếp; sau đó kiểm tra trên mobile và thao tác dòng | Không quyền bị chặn; ở mobile không tràn ngang, thao tác dòng vẫn dùng được và không kích hoạt mở dòng ngoài ý muốn | P1 | 375px |

### Secret — `/file/secrets` (`FILE_WRITE`)

| ID | Mục tiêu | Điều kiện/dữ liệu | Bước | Kết quả mong đợi | Ưu tiên | Viewport |
|---|---|---|---|---|---|---|
| FILE-10 | Quản lý secret không làm lộ giá trị | Có secret gắn với kho | Mở màn, thêm/sửa secret; kiểm tra bảng và thao tác dòng | Hiện “Secret”, mô tả “Khoá bí mật của kho, giá trị không xem lại được”; giá trị bí mật không bị hiển thị; thao tác thêm/sửa/xóa còn nguyên | P1 | 1440px |
| FILE-11 | Xác nhận xóa và chống bấm lặp | Có secret; thao tác xóa chậm | Bấm xóa, hủy; sau đó xác nhận và bấm nhanh hai lần | Có xác nhận; hủy không đổi; khi request đang chạy nút bị khóa/đánh dấu đang chạy, chỉ gửi một lần; lỗi không xóa khỏi UI giả | P1 | 1440px |
| FILE-12 | Loading/rỗng/lỗi/quyền | API chậm/rỗng/lỗi; tài khoản không có `FILE_WRITE` | Mở màn theo từng điều kiện | Loading; rỗng “Chưa có secret nào”; lỗi “Không tải được danh sách secret”; thiếu quyền bị chặn | P1 | 1440px |

## Job Scheduler

### Cấu hình job — `/job-scheduler/jobs` (`JOB_SCHEDULER_READ`)

| ID | Mục tiêu | Điều kiện/dữ liệu | Bước | Kết quả mong đợi | Ưu tiên | Viewport |
|---|---|---|---|---|---|---|
| JOB-01 | Dải số, chip lọc và nút chính | Job bật/tắt, nhiều kết quả cuối; quyền đọc | Mở màn, đối chiếu số liệu với danh sách; chọn chip “Tất cả” (mới), “Đang bật” (mới), “Đang tắt” (mới) | Tiêu đề “Cấu hình job”, mô tả đúng i18n; ba KPI là `app-stat-strip`; chip lọc theo bật/tắt, truy vấn keyword và `lastStatus` nằm sau “Lọc”; giữ nút “Thêm job” | P1 | 1440px |
| JOB-02 | Nút dòng và chống thực thi lặp | Job có thể chạy/bật/tắt/xem lịch sử/sửa/xóa | Bấm từng nút; khi “Chạy ngay” đang gửi request bấm tiếp lần nữa | Nút icon có nhãn/tooltip, cột cuối canh phải; mỗi nút chỉ chạy đúng hành động của dòng; đang chạy không gửi request trùng; xóa có xác nhận | P1 | 1440px |
| JOB-03 | Query lọc, trang và ngày lịch sử | Có job ở nhiều trạng thái, có lần chạy | Lọc theo chip và “Lọc”, mở lịch sử, tải lại URL có query | Query và trang được giữ; thời điểm job `dd/MM/yyyy HH:mm`; lịch sử có giây; thao tác trước đây vẫn còn | P1 | 1440px |
| JOB-04 | Loading/rỗng/lỗi/quyền | API chậm/rỗng/lỗi; thiếu `JOB_SCHEDULER_READ` | Mở màn theo từng trường hợp | Loading; rỗng “Chưa có job nào”; lỗi “Không tải được danh sách job.”; thiếu quyền bị chặn; không hiện dữ liệu giả | P1 | 1440px |

### Danh mục service — `/job-scheduler/services` (`JOB_SCHEDULER_READ`)

| ID | Mục tiêu | Điều kiện/dữ liệu | Bước | Kết quả mong đợi | Ưu tiên | Viewport |
|---|---|---|---|---|---|---|
| JOB-05 | KPI, lọc và CRUD service | Service bật/tắt, có lỗi kết nối | Mở màn; kiểm tra KPI; lọc trạng thái; thêm và sửa service | “Danh mục service” và mô tả đúng; ba KPI nằm trên một dải; trạng thái là chip, keyword nằm sau “Lọc”; form giữ đủ trường và luồng thao tác | P1 | 1440px |
| JOB-06 | Kiểm tra kết nối, xóa và bấm lặp | Một service lỗi/đang kiểm tra | Bấm “Kiểm tra”; bấm lặp khi đang xử lý; xóa và hủy/xác nhận | Nút “Kiểm tra” thể hiện loading, không gửi trùng; xóa hỏi xác nhận; kết quả lỗi/thành công phản ánh API thực tế | P1 | 1440px |
| JOB-07 | Loading/rỗng/lỗi/quyền và responsive | API chậm/rỗng/lỗi; thiếu `JOB_SCHEDULER_READ` | Mở màn ở từng trạng thái và kích thước | Rỗng “Chưa có service nào”; lỗi “Không tải được danh mục service.”; quyền bị chặn; không tràn ngang | P1 | 375px, 1440px |

## Tool MCRS

### Máy thuê — `/tool-mcrs/machines` (`TOOL_READ`; nút thao tác cần `TOOL_MACHINE_WRITE`)

| ID | Mục tiêu | Điều kiện/dữ liệu | Bước | Kết quả mong đợi | Ưu tiên | Viewport |
|---|---|---|---|---|---|---|
| MCRS-01 | Tổng tiền, thông tin máy và thao tác | Máy `RUNNING` và `STOPPED`; quyền đọc/ghi | Mở màn; đối chiếu tổng tiền; thử dừng/hủy máy | “Máy thuê” và mô tả đúng; tổng tiền ở `app-stat-strip`, giữ `data-testid="tm-machine-total"`; STOPPED không có nút dừng; thông tin máy không mất | P1 | 1440px |
| MCRS-02 | Busy, quyền ghi và thao tác lặp | Máy đang busy; tài khoản chỉ có `TOOL_READ` | Bấm thao tác khi busy; mở màn với tài khoản chỉ đọc | Busy thì mọi nút dòng disabled; thiếu `TOOL_MACHINE_WRITE` thì không có nút dòng; không gửi lệnh lặp | P1 | 1440px |
| MCRS-03 | Ngày null, lỗi, rỗng và quyền đọc | `lastSuccessAt=null`; API lỗi/rỗng; thiếu `TOOL_READ` | Mở các tình huống | Null hiện nhãn not-reported đã có trong i18n; rỗng “Không thuê máy nào”; lỗi được báo rõ; thiếu quyền bị chặn | P1 | 1440px |

### Cấu hình máy đọc — `/tool-mcrs/tts-profiles` (`TOOL_READ`)

| ID | Mục tiêu | Điều kiện/dữ liệu | Bước | Kết quả mong đợi | Ưu tiên | Viewport |
|---|---|---|---|---|---|---|
| MCRS-04 | Bảo toàn cấu hình và nút dòng | Có nhiều cấu hình/giọng đọc | Mở, sửa, xóa một cấu hình (hủy rồi xác nhận) | “Cấu hình máy đọc”, mô tả đúng; đủ thông tin máy/giọng; nút sửa/xóa icon có accessible name; xóa xác nhận | P1 | 1440px |
| MCRS-05 | Test ID ổn định và trạng thái lỗi/rỗng | Có cấu hình `llmType`; API chậm/rỗng/lỗi | Kiểm tra nút sửa/xóa và ba trạng thái | `tm-tts-edit-<llmType>` và `tm-tts-delete-<llmType>` giữ nguyên; loading, empty và error phân biệt; không giả dữ liệu khi API lỗi | P1 | 375px, 1440px |

### Tài khoản — `/tool-mcrs/credentials` (`TOOL_VAULT_READ`)

| ID | Mục tiêu | Điều kiện/dữ liệu | Bước | Kết quả mong đợi | Ưu tiên | Viewport |
|---|---|---|---|---|---|---|
| MCRS-06 | Giữ thông tin nhạy cảm và thao tác tài khoản | Có tài khoản với mật khẩu/mã 2FA | Mở danh sách, xem chi tiết, thử copy/tác vụ hiện có | Tiêu đề “Tài khoản”, mô tả đúng; thông tin vault chỉ lộ theo hành vi hiện có; không mất thao tác hay dữ liệu | P1 | 1440px |
| MCRS-07 | Ngày giờ, lỗi, rỗng và quyền | Có thời gian tạo/cập nhật; API chậm/rỗng/lỗi; thiếu `TOOL_VAULT_READ` | Mở theo từng trường hợp | Ngày giờ theo `dd/MM/yyyy HH:mm`; trạng thái loading/rỗng/lỗi rõ; thiếu quyền bị chặn | P1 | 1440px |

### Kết nối và token — `/tool-mcrs/connection` (`TOOL_READ`)

| ID | Mục tiêu | Điều kiện/dữ liệu | Bước | Kết quả mong đợi | Ưu tiên | Viewport |
|---|---|---|---|---|---|---|
| MCRS-08 | Giữ thông tin client, token và lỗi | Client hoạt động/lỗi; token hết hạn và còn hạn; dữ liệu lỗi gần đây | Mở màn, kiểm tra từng khu vực và thao tác token có sẵn | “Kết nối và token” cùng mô tả đúng; các client, access token, cấu hình chỉ đọc và tối đa 50 lỗi/24 giờ vẫn đầy đủ; client secret không hiển thị | P1 | 1440px |
| MCRS-09 | Lỗi API, rỗng và quyền | Lần lượt API lỗi/chậm/rỗng; thiếu `TOOL_READ` | Mở màn và thử thao tác token khi request pending | Lỗi được hiển thị, không giả dữ liệu; loading/rỗng dễ phân biệt; không gửi thao tác token hai lần; thiếu quyền bị chặn | P1 | 1440px |

## Trade Bot

### Coin và dữ liệu — `/trade-bot/instruments` (`TRADE_BOT_READ`; thay đổi coin cần quyền tương ứng trong code)

| ID | Mục tiêu | Điều kiện/dữ liệu | Bước | Kết quả mong đợi | Ưu tiên | Viewport |
|---|---|---|---|---|---|---|
| TB-01 | Giữ bố cục hai cột và bộ lọc đồng bộ | Coin có trạng thái sync khác nhau; nhiều trang | Mở màn; chọn chip trạng thái; lọc keyword | Tiêu đề “Coin và dữ liệu”; giữ bố cục hai cột; chip gọi tải với `syncState`, đặt page về 0; tìm kiếm nằm sau “Lọc” | P1 | 1440px |
| TB-02 | Nút mở coin và công tắc bật | Có nhiều coin; công tắc bật/tắt đang dùng | Bấm icon mở một coin; thao tác công tắc | Icon mở đúng chi tiết, aria label “Mở <symbol>”; công tắc còn nguyên; bấm nút không mở nhầm dòng | P1 | 1440px |
| TB-03 | Loading/rỗng/lỗi/quyền và responsive | API chậm/rỗng/lỗi; thiếu `TRADE_BOT_READ` | Mở từng trường hợp | Trạng thái ba nhánh rõ; không có dữ liệu giả; permission guard chặn; bố cục hai cột chuyển phù hợp ở 375px | P1 | 375px, 1440px |

### Tín hiệu — `/trade-bot/signals` (`TRADE_BOT_READ`)

| ID | Mục tiêu | Điều kiện/dữ liệu | Bước | Kết quả mong đợi | Ưu tiên | Viewport |
|---|---|---|---|---|---|---|
| TB-04 | Dải số, chip mua/bán và bảo toàn thông tin | Có tín hiệu mua/bán, đang mở/chờ vào lệnh | Mở màn, đối chiếu dải số với danh sách; chọn chip | “Tín hiệu”; KPI “Đang mở” / “Chờ vào lệnh” đúng số và nằm trong dải; chip mua/bán hoạt động; các thông tin tín hiệu trước đó còn | P1 | 1440px |
| TB-05 | Query status được giữ khi mở lại link | URL có status/query hiện được hỗ trợ | Chọn status, sao chép URL, reload | Query param vẫn chứa status đã chọn; tải lại giữ đúng kết quả và trạng thái lọc | P1 | 1440px |
| TB-06 | Lỗi/rỗng/loading/quyền | API chậm/rỗng/lỗi; thiếu `TRADE_BOT_READ` | Mở màn ở từng điều kiện | Loading/rỗng/lỗi phân biệt; lỗi không bị nuốt; thiếu quyền bị chặn | P1 | 375px, 1440px |

### Thư viện rule — `/trade-bot/rules` và `/trade-bot/rules/:code` (`TRADE_BOT_READ`)

| ID | Mục tiêu | Điều kiện/dữ liệu | Bước | Kết quả mong đợi | Ưu tiên | Viewport |
|---|---|---|---|---|---|---|
| TB-07 | Chip trạng thái, tìm kiếm và master-detail | Rule nhiều trạng thái và mã `:code` | Lọc chip, nhập keyword sau “Lọc”, mở một rule | “Thư viện rule”; chip `RULE_STATUS`, keyword trong vùng lọc; chuyển rule giữ hành vi master-detail; không breadcrumb ở màn menu | P1 | 1440px |
| TB-08 | Bảo toàn thao tác rule và trạng thái API | Rule có thể sửa/xóa/preview; API chậm/rỗng/lỗi | Thử các thao tác đang có; kiểm tra lỗi và xác nhận xóa | Mọi thao tác hiện hữu còn nguyên; xóa có xác nhận; trạng thái loading/rỗng/lỗi đúng; lỗi không hiển thị thành công giả | P1 | 1440px |

### Phiên thử nghiệm — `/trade-bot/experiments` (`TRADE_BOT_READ`)

| ID | Mục tiêu | Điều kiện/dữ liệu | Bước | Kết quả mong đợi | Ưu tiên | Viewport |
|---|---|---|---|---|---|---|
| TB-09 | Bảo toàn phiên và ngày tạo | Nhiều phiên, ngày tạo cố định | Mở danh sách, đối chiếu nội dung và ngày | “Phiên thử nghiệm”; dữ liệu/đường dẫn mở chi tiết không mất; ngày tạo hiển thị `dd/MM/yyyy HH:mm` | P1 | 1440px |
| TB-10 | Rỗng/lỗi/loading/quyền | API chậm/rỗng/lỗi; thiếu `TRADE_BOT_READ` | Mở từng trường hợp | Hiển thị đúng ba trạng thái; không fake data; thiếu quyền bị chặn | P1 | 375px, 1440px |

### AI job — `/trade-bot/ai-jobs` (`TRADE_BOT_READ`)

| ID | Mục tiêu | Điều kiện/dữ liệu | Bước | Kết quả mong đợi | Ưu tiên | Viewport |
|---|---|---|---|---|---|---|
| TB-11 | Chip trạng thái và bảo toàn hành động AI job | Job RUNNING/SUCCEEDED/FAILED; có usage và report | Chọn chip “Tất cả”, “Đang chạy”, “Xong”, “Lỗi”; mở report | Chip lọc đúng; Usage và “Open report”/nhãn hiện có không mất; dữ liệu không bị cắt ở mobile | P1 | 1440px |
| TB-12 | Lỗi, rỗng, quyền và thao tác đang chạy | API chậm/rỗng/lỗi; job đang chạy; thiếu `TRADE_BOT_READ` | Mở màn, bấm thao tác hai lần khi pending, truy cập khi thiếu quyền | Không gửi lặp; loading/rỗng/lỗi rõ; quyền bị chặn | P1 | 375px, 1440px |

### Chi tiết Setup — `/trade-bot/setups/:code` (`TRADE_BOT_READ`)

| ID | Mục tiêu | Điều kiện/dữ liệu | Bước | Kết quả mong đợi | Ưu tiên | Viewport |
|---|---|---|---|---|---|---|
| TB-13 | Dải bốn chỉ số và breadcrumb cha | Setup có đủ bốn chỉ số | Mở chi tiết và kiểm tra điều hướng | Bốn chỉ số cùng một `app-stat-strip`; breadcrumb về màn cha bấm được, không có “Home” | P1 | 1440px |
| TB-14 | Ngày ghi chú và giữ nội dung | Setup có ghi chú nhiều thời điểm | Mở tab ghi chú, đối chiếu nội dung/thời gian | Ghi chú dùng `dd/MM/yyyy HH:mm`; nội dung, trao đổi và thao tác cũ còn đầy đủ | P1 | 1440px |
| TB-15 | Lỗi/rỗng/quyền, theme và mobile | Setup thiếu dữ liệu; API lỗi/chậm; thiếu `TRADE_BOT_READ` | Mở ở 375px và 1440px, sáng/tối, theo từng trạng thái | Nội dung đọc được, không cuộn ngang; loading/rỗng/lỗi rõ; thiếu quyền bị chặn | P1 | 375px, 1440px |

### Các màn chi tiết được Task 9 chạm tới

| ID | Mục tiêu | Điều kiện/dữ liệu | Bước | Kết quả mong đợi | Ưu tiên | Viewport |
|---|---|---|---|---|---|---|
| TB-16 | Breadcrumb về cha ở chi tiết experiment | `/trade-bot/experiments/:id`; quyền `TRADE_BOT_READ` | Mở chi tiết, bấm breadcrumb cha | Breadcrumb cha hiển thị và điều hướng đúng; không “Home”; chi tiết/hoạt động đang có không mất | P1 | 1440px |
| TB-17 | Breadcrumb ở tạo Setup | `/trade-bot/setups/new`; quyền `TRADE_BOT_CONFIG_WRITE` | Mở tạo mới, kiểm tra breadcrumb và bước/form | Có đường dẫn cha không có “Home”; các bước/form còn nguyên; rời khi chưa lưu vẫn theo guard hiện tại | P1 | 1440px |
| TB-18 | Breadcrumb báo cáo run | `/trade-bot/runs/:runId`; quyền `TRADE_BOT_READ` | Mở báo cáo, bấm đường dẫn về cha | Breadcrumb hoạt động; dữ liệu báo cáo không mất; giữ ngoại lệ hiển thị thời gian riêng của báo cáo nếu có | P1 | 1440px |
| TB-19 | Breadcrumb so sánh run | `/trade-bot/runs/compare?a=...&b=...`; quyền `TRADE_BOT_READ` | Mở link có query hai run, bấm về cha | Hai run/query được giữ; breadcrumb về màn cha đúng; không có “Home” | P1 | 1440px |
| TB-20 | Breadcrumb chi tiết AI job | `/trade-bot/ai-jobs/:id`; quyền `TRADE_BOT_READ` | Mở chi tiết, thử các thao tác sẵn có và bấm về cha | Breadcrumb đúng; nhật ký AI chỉ hiện giờ theo ngoại lệ thiết kế; thao tác còn nguyên; lỗi API hiển thị | P1 | 1440px |

## Dịch truyện

### Danh sách tiểu thuyết — `/novel-translate/novels` (`NOVEL_TRANSLATE_READ`)

| ID | Mục tiêu | Điều kiện/dữ liệu | Bước | Kết quả mong đợi | Ưu tiên | Viewport |
|---|---|---|---|---|---|---|
| NOV-01 | Giữ lưới thẻ và chip “Cần duyệt” | Có truyện cần duyệt và truyện khác | Mở màn, chọn chip “Cần duyệt”, đối chiếu số đếm | “Danh sách tiểu thuyết”, mô tả đúng; giữ lưới thẻ; chip lọc đúng và số đếm khớp | P1 | 1440px |
| NOV-02 | Không mất thao tác/dữ liệu truyện | Có truyện nhiều trạng thái và thao tác hiện hữu | Thực hiện mở/sửa/duyệt theo quyền | Các thao tác và thông tin hiện có được giữ; ngày giờ theo chuẩn khi có trường ngày giờ thuộc phạm vi chuyển | P1 | 1440px |
| NOV-03 | Loading/rỗng/lỗi/quyền và responsive | API chậm/rỗng/lỗi; thiếu quyền route | Mở theo từng trường hợp | Ba trạng thái phân biệt; lỗi không bị nuốt; thiếu quyền bị chặn; lưới không vỡ ở 375px | P1 | 375px, 1440px |

### Tìm nguồn truyện — `/novel-translate/source-search` (`NOVEL_TRANSLATE_READ`)

| ID | Mục tiêu | Điều kiện/dữ liệu | Bước | Kết quả mong đợi | Ưu tiên | Viewport |
|---|---|---|---|---|---|---|
| NOV-04 | Bộ lọc thể loại/trạng thái và tìm nguồn | Có kết quả nhiều thể loại/trạng thái | Chọn thể loại; mở “Lọc” và đổi status/sắp xếp | “Tìm nguồn truyện”, mô tả đúng; chip thể loại dùng quick filters; status/sắp xếp trong “Lọc” ở mọi bề rộng | P1 | 1440px |
| NOV-05 | Khóa chip và ô lọc trong lúc tìm | Tìm kiếm đang chạy (`searching()`) | Bắt đầu tìm, thử đổi thể loại và nhập điều kiện lọc | Chip và ô lọc không đổi được trong lúc tìm; hàng chip thể hiện disabled/mờ đúng; hành vi tìm hiện có giữ nguyên | P1 | 375px, 1440px |
| NOV-06 | Lỗi/rỗng/quyền | API chậm/rỗng/lỗi; thiếu quyền route | Mở từng tình huống | Loading/rỗng/lỗi rõ; lỗi “Không tìm được truyện.”; thiếu quyền bị chặn; không fake kết quả | P1 | 1440px |

## Cài đặt

### Cài đặt — `/settings`

| ID | Mục tiêu | Điều kiện/dữ liệu | Bước | Kết quả mong đợi | Ưu tiên | Viewport |
|---|---|---|---|---|---|---|
| SET-01 | Bỏ breadcrumb mà giữ cài đặt ngôn ngữ/theme | Đăng nhập bình thường | Mở màn; đổi vi/en, sáng/tối; tải lại | “Cài đặt”, mô tả đúng; không breadcrumb; lựa chọn được áp dụng và còn sau reload theo hành vi hiện có | P1 | 1440px |
| SET-02 | Không vỡ responsive, bàn phím, lỗi/lưu | 375px và 1440px | Dùng Tab/Shift+Tab/Enter/Space để đổi thiết lập; gây lỗi lưu nếu có API | Focus nhìn thấy, thứ tự hợp lý, thao tác bàn phím hoạt động; nội dung không tràn; lỗi được thông báo, không giả lưu | P1 | 375px, 1440px |

## Kiểm thử chung cho mọi màn

| ID | Mục tiêu | Điều kiện/dữ liệu | Bước | Kết quả mong đợi | Ưu tiên | Viewport |
|---|---|---|---|---|---|---|
| ALL-01 | Nhất quán đầu trang | Chọn từng route trong phạm vi | So tiêu đề, mô tả, nút chính, breadcrumb | Tiêu đề và mô tả đúng i18n; màn menu không có breadcrumb; màn chi tiết giữ đường về cha, không “Home”; nút chính ở vị trí chuẩn, không mất thao tác cũ | P1 | 375px, 1440px |
| ALL-02 | Dải số | Các màn có số tổng, có cả màn không có KPI | So số hiển thị với dữ liệu nguồn | KPI dùng một `app-stat-strip`, khớp dữ liệu; màn không có tổng không tự sinh KPI | P1 | 375px, 1440px |
| ALL-03 | Bộ lọc và query | Màn có chip, ô tìm kiếm và filter panel | Chọn chip, thay điều kiện sau “Lọc”, tải lại link query | Loại/trạng thái là chip; trường khác sau “Lọc”; màn chỉ có một ô tìm kiếm thì ô hiện trực tiếp; query được giữ khi mở lại link | P1 | 375px, 1440px |
| ALL-04 | Nút trên dòng | Dòng có một hoặc nhiều action; action xóa | Dùng chuột hover và bàn phím; kích hoạt action; thử click vùng còn lại của dòng | Icon có accessible name/ariaLabel và tooltip; cột cuối, canh phải; click action không mở dòng; xóa có xác nhận | P1 | 375px, 1440px |
| ALL-05 | Ngăn bấm hai lần khi xử lý | Một action async đang pending | Bấm hai lần nhanh vào chạy/lưu/xóa/kiểm tra/thao tác dòng | Nút disabled hoặc loading; chỉ một request; không hiện trạng thái thành công trước phản hồi | P1 | 375px, 1440px |
| ALL-06 | Ngày giờ chuẩn | Dữ liệu timestamp qua ngày/tháng và DST, giờ máy khác UTC | So sánh bảng/chi tiết với giờ máy; kiểm tra lịch sử job | `dd/MM/yyyy HH:mm` theo giờ máy qua shared formatter; lịch sử job có giây; ngoại lệ thảo luận/review là thời gian tương đối, nhật ký AI chỉ giờ, trục chart giữ cách riêng | P1 | 375px, 1440px |
| ALL-07 | Loading, rỗng và lỗi API | Mỗi màn lần lượt tải chậm, trả rỗng, trả lỗi | Mở màn ở mỗi response; retry nếu giao diện hỗ trợ | Ba trạng thái phân biệt; có nội dung i18n tương ứng; không fake data, không nuốt lỗi, retry không nhân đôi dữ liệu | P1 | 375px, 1440px |
| ALL-08 | Phân quyền đọc và ghi | Tài khoản đủ quyền, chỉ đọc, thiếu quyền route | Truy cập qua menu và URL trực tiếp; thử action ghi | Guard ngăn truy cập khi thiếu permission; action ghi ẩn/disabled theo permission thật trong code; không rò dữ liệu hay chỉ dựa vào ẩn nút để thay guard | P1 | 375px, 1440px |
| ALL-09 | Viewport hẹp/rộng và chủ đề | Mỗi menu; viewport 375px/1440px; theme sáng/tối | Chụp/kiểm tra cùng dữ liệu, cuộn trang và dùng action | Không cuộn ngang ngoài chủ ý; drawer/modal/nút dòng dùng được; tương phản và trạng thái hover/focus đọc được ở hai theme; thông tin không mất | P1 | 375px, 1440px |
| ALL-10 | Ngôn ngữ vi/en | Mỗi màn; hai locale đã đăng ký | Chuyển vi rồi en, reload và mở lại route/query | Toàn bộ nhãn/tiêu đề/chip/thông báo lấy từ i18n vi/en; không lẫn ngôn ngữ hay lộ key; query không mất | P1 | 375px, 1440px |
| ALL-11 | Điều hướng bàn phím và khả năng tiếp cận | Màn có filter, bảng, dialog, drawer | Chỉ dùng Tab/Shift+Tab/Enter/Space/Escape; mở dialog rồi đóng | Focus nhìn thấy và không bị mất; thứ tự hợp lý; nhãn icon đọc được; dialog/drawer nhận và trả focus; Escape/hành vi đóng đúng | P1 | 375px, 1440px |
| ALL-12 | Ngày giờ bất thường và dữ liệu rỗng | Timestamp null/invalid và số liệu 0 | Mở màn có trường tương ứng | Không hiển thị `Invalid Date`/giá trị sai; dùng nhãn not-reported có trong i18n; số 0 không bị coi là thiếu | P2 | 375px, 1440px |

## Truy vết điểm chuẩn thiết kế

| Điểm | Chuẩn thiết kế | Test case |
|---|---|---|
| 1 | Đầu trang; bỏ breadcrumb menu; breadcrumb cha ở chi tiết | ALL-01, TB-13, TB-16–TB-20, SET-01 |
| 2 | Số tổng dùng `app-stat-strip` | ALL-02, JOB-01, JOB-05, MCRS-01, TB-04, TB-13 |
| 3 | Chip cho trạng thái/loại, trường khác sau “Lọc” | ALL-03, JOB-01, JOB-05, TB-01, TB-04, TB-07, NOV-01, NOV-04–NOV-05 |
| 4 | Nút dòng icon có aria label/tooltip, cuối/canh phải; xác nhận xóa; không mở dòng | ALL-04–ALL-05, FILE-03, FILE-11, JOB-02, JOB-06, MCRS-01–MCRS-05, TB-02, TB-08 |
| 5 | Chuẩn ngày giờ và ngoại lệ | ALL-06, ALL-12, FILE-04, JOB-03, MCRS-03, MCRS-07, TB-09, TB-14, TB-20 |
| 6 | Loading/rỗng/lỗi | ALL-07, FILE-05/08/12, JOB-04/07, MCRS-03/05/07/09, TB-03/06/08/10/12/15, NOV-03/06 |

## Chỗ thiết kế/plan lệch với code hoặc chưa rõ

- Spec nêu bộ ba màn File, Kho lưu trữ, Secret nhưng route hiện tại đặt `Secret` sau permission `FILE_WRITE`; `File` và `Kho lưu trữ` yêu cầu `FILE_READ`. Cần xác nhận đây là chủ ý, không suy ra quyền ghi CRUD từ permission route. Nguồn: `/home/user/dev-tool-web/src/app/features/file/file.routes.ts`.
- Spec và Task 9 gọi “chi tiết setup” nhưng Task 9 còn liệt kê experiment-detail, setup-create, run-report, run-compare và ai-job-detail cho breadcrumb. Test bao gồm cả sáu màn; cần chốt liệu phạm vi chỉ là breadcrumb hay còn quy tắc khác. Nguồn: `docs/superpowers/specs/2026-12-25-web-dong-bo-giao-dien-design.md`, `docs/superpowers/plans/2026-12-25-web-dong-bo-giao-dien.md`.
- Quyền route trade-bot không đồng nhất: tạo setup cần `TRADE_BOT_CONFIG_WRITE`; các route chi tiết trong Task 9 dùng `TRADE_BOT_READ`. UI ghi/chạy có thể cần quyền khác. Kịch bản chỉ dùng permission được khai báo, không tự đặt role. Nguồn: `/home/user/dev-tool-web/src/app/features/trade-bot/trade-bot.routes.ts`.
- Plan nêu test MCRS kiểm tra máy STOPPED không có nút dừng, busy disable toàn bộ nút dòng và thiếu `TOOL_MACHINE_WRITE` ẩn action, nhưng route chỉ khai báo `TOOL_READ`. Cần xác nhận quyền action lấy từ `PermissionService` nào và tên permission thật; chưa thể khẳng định chỉ `TOOL_READ` là đủ cho nút ghi. Nguồn: `docs/superpowers/plans/2026-12-25-web-dong-bo-giao-dien.md`, `/home/user/dev-tool-web/src/app/features/tool-mcrs/tool-mcrs.routes.ts`.
- Task 8 ghi danh sách màn Trade Bot có “AI job” nhưng route phân biệt danh sách `/trade-bot/ai-jobs` và chi tiết `/trade-bot/ai-jobs/:id`; Task 9 gọi rõ màn chi tiết. Bộ test tách hai route để tránh bỏ sót. Nguồn: `docs/superpowers/plans/2026-12-25-web-dong-bo-giao-dien.md`, `/home/user/dev-tool-web/src/app/features/trade-bot/trade-bot.routes.ts`.
- Design nói nút chính góc phải và bộ lọc trạng thái thành chip, nhưng không chỉ định cụ thể màn nào có nút chính hoặc bộ trạng thái nào; plan mới chỉ chi tiết một số màn. Các test yêu cầu bảo toàn thao tác, không tự đặt nhãn mới. Nguồn: `docs/superpowers/specs/2026-12-25-web-dong-bo-giao-dien-design.md`, `docs/superpowers/plans/2026-12-25-web-dong-bo-giao-dien.md`.
- Route novel khai báo `NOVEL_TRANSLATE_READ` rõ ràng; riêng `/settings` không khai báo route guard/permission. Vì vậy không có permission cụ thể để dựng ca “thiếu quyền” cho Cài đặt ở cấp route; cần xác nhận policy cấp ứng dụng nếu muốn kiểm thử quyền màn này. Nguồn: `/home/user/dev-tool-web/src/app/features/novel-translate/novel-translate.routes.ts`, `/home/user/dev-tool-web/src/app/features/settings/settings.routes.ts`.
- Nhãn mới dự kiến trong plan (subtitle của Novel) chưa được ghi như nhãn hiện hữu; khi triển khai cần bổ sung đủ cặp vi/en và đăng ký i18n. Nguồn: `docs/superpowers/plans/2026-12-25-web-dong-bo-giao-dien.md`, `/home/user/dev-tool-web/src/app/core/i18n/features/novel-translate.i18n.json`.
- Màn File không ghi bộ lọc và trang lên URL (`file/pages/files/files.page.ts` không dùng query param). Ca mở lại link chỉ áp dụng cho các màn đang có query param.
