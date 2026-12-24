# Test case E2E: chuyển chương đã dịch thành audio

Đối chiếu: `../specs/2026-12-24-chapter-audio-design.md`, `2026-12-24-audio-0-overview.md`.

## Cách chạy

**Môi trường**
- **G (giả lập):** đủ 6 thành phần chạy trên một máy (web, translate, sdk, tool-mcrs, job-service, file-mcrs), MongoDB tạm.
  Vast là server giả; "máy thuê" là `tts-worker` chạy tại chỗ. Không tốn tiền.
- **T (thật):** máy Vast thật, tiền tố nhãn `tmdev-`. **Tốn tiền, hỏi trước mỗi đợt.**

**Dữ liệu chung:** truyện A có 20 chương đã dịch (ch1–ch20), 1 chương chưa dịch (ch21); truyện B có 2 chương.
Cấu hình máy `vieneu-v3` và `vieneu-v3-b`, `batchSize = 8`.

**Mức:** P1 = chặn phát hành; P2 = nên qua trước phát hành.

## A. Luồng chính

| ID | Mức | Môi trường | Tình huống | Bước | Kết quả mong đợi |
|---|---|---|---|---|---|
| A1 | P1 | G, T | Một chương, chưa có máy | Chọn ch1, bấm "Chuyển audio", chờ job quét | Bản ghi `WAITING` → `RUNNING` → `DONE`; thuê đúng 1 máy; nghe được trên web; máy bị huỷ; danh sách Vast trống |
| A2 | P1 | G | Nhiều chương | Chọn ch1–ch20, bấm một lần | 1 lần thuê; 3 lô (8, 8, 4); 3 lần gọi lấy nội dung; 20 MP3; 1 lần huỷ |
| A3 | P1 | G | Chưa tới giờ quét | Bấm, không gọi quét | Bản ghi giữ `WAITING`; không thuê máy; web hiện đang chờ |
| A4 | P1 | G | Job 5 phút thật | Bật job ở job-service, bấm, chờ ≤ 5 phút | Job gọi `dispatch` thành công; luồng chạy như A1 |
| A5 | P1 | G | Thêm chương khi đang chạy | Đang đọc lô đầu thì bấm thêm ch9–ch10 | Được xử lý trên cùng máy, không thuê thêm |
| A6 | P1 | G | Hai `llmType` | Truyện A dùng `vieneu-v3`, truyện B dùng `vieneu-v3-b`, bấm cả hai | 2 máy, mỗi loại đúng 1; chạy song song; cả hai bị huỷ |
| A7 | P2 | G | Không có gì để làm | Gọi quét khi hàng trống | Không gọi Vast |

## B. Giọng đọc

| ID | Mức | Môi trường | Tình huống | Kết quả mong đợi |
|---|---|---|---|---|
| B1 | P1 | G | Kiểu một giọng | Mọi đoạn gửi sang máy cùng một giọng, đúng thứ tự |
| B2 | P1 | G | Kiểu kể / thoại: `Hắn nói: “Đi thôi.” Rồi đi.` | Ba phần: kể, thoại, kể; đúng giọng từng phần |
| B3 | P2 | G | Ngoặc kép mở không đóng | Đọc bằng giọng kể, không mất chữ |
| B4 | P1 | G | Kiểu nhân vật, hai người đối thoại | Mỗi người đúng giọng đã đặt; câu không xác định dùng giọng thoại |
| B5 | P2 | G | Chạy lại B4, bản dịch không đổi | Không gọi LLM gán vai lần nữa |
| B6 | P2 | G | LLM gán vai trả rác | Vẫn ra audio, mọi câu thoại dùng giọng thoại |
| B7 | P1 | T | Nghe thử ba kiểu | Người duyệt nghe: đủ câu, đúng giọng, không vỡ tiếng |

## C. Nội dung và trạng thái

| ID | Mức | Môi trường | Tình huống | Kết quả mong đợi |
|---|---|---|---|---|
| C1 | P1 | G | Chọn cả ch21 (chưa dịch) | ch21 bị báo ngay; chương khác vẫn chuyển |
| C2 | P1 | G | Xoá một chương khi còn `WAITING` | Chỉ chương đó `FAILED`; lô vẫn chạy |
| C3 | P1 | G | Sửa bản dịch khi còn `WAITING` | Audio đọc bản mới |
| C4 | P1 | G | Sửa bản dịch sau khi đã `DONE` | Hiện "audio cũ"; chuyển lại thì hết |
| C5 | P1 | G | Bấm hai lần cùng chương | Một bản ghi, đọc một lần |
| C6 | P2 | G | Chưa cài giọng cho truyện | Báo phải cài trước; không tạo bản ghi |
| C7 | P2 | G | Chọn hơn 200 chương | Bị từ chối, không tạo bản ghi nào |

## D. Lỗi và tiền (quan trọng nhất)

| ID | Mức | Môi trường | Tình huống | Kết quả mong đợi |
|---|---|---|---|---|
| D1 | P1 | G | Không offer nào trong giá trần | Không thuê; bản ghi giữ `WAITING`; lượt sau thử lại |
| D2 | P2 | G | Chờ quá 24 giờ (đồng hồ giả) | `FAILED`, web hiện lý do, bấm lại được |
| D3 | P1 | G | Offer bị người khác lấy | Thử offer kế, tối đa 3 |
| D4 | P1 | G | Cài đặt hỏng, worker không lên | Sau 15 phút máy bị huỷ, lượt `FAILED` |
| D5 | P1 | G | Giết worker giữa lô | Thuê lại đúng một lần; chương đã xong không đọc lại |
| D6 | P1 | G | Một chương làm engine lỗi | Chương đó thử 2 lần rồi `FAILED`; 7 chương còn lại `DONE` |
| D7 | P1 | G | Tắt sdk giữa lô, không bật lại | `tool-mcrs` tự huỷ máy sau khi rảnh |
| D8 | P1 | G | Bật lại sdk sau D7 | Lượt quét sau làm nốt; mỗi chương callback một lần |
| D9 | P1 | G | Tắt `tool-mcrs` khi máy đang rảnh, bật lại | Máy bị huỷ trong lượt kiểm đầu tiên |
| D10 | P1 | G | Lệnh huỷ Vast trả lỗi | Lượt ở `DESTROYING`, thử lại mỗi phút, có thông báo; không thuê máy thứ hai cùng loại |
| D11 | P1 | G | Máy sống quá thời gian tối đa | Bị huỷ kể cả đang bận |
| D12 | P1 | G | Có máy người dùng tự thuê (nhãn khác) | Không bị đụng |
| D13 | P1 | G | Máy nhãn `tmdev-<uuid>` không có bản ghi | Bị huỷ; máy nhãn `tm-` không bị đụng |
| D14 | P1 | G | Gọi quét hai lần liền, hoặc hai pod | Một lượt chạy, một máy mỗi loại |
| D15 | P1 | G | Upload `file-mcrs` lỗi | Không báo `DONE`; thử lại |
| D16 | P1 | G | translate tắt lúc callback | Lượt quét sau gửi lại; web nhận `DONE` |
| D17 | P1 | T | Sau mỗi đợt test thật | Danh sách instance trên Vast trống; ghi số tiền đã trừ |

## E. Bảo mật

| ID | Mức | Môi trường | Tình huống | Kết quả mong đợi |
|---|---|---|---|---|
| E1 | P1 | G | Gọi từng API nội bộ không token / sai role | 401 / 403 |
| E2 | P1 | T | Gọi worker qua IP công khai không khoá, khoá sai | 401; chỉ `/health` mở |
| E3 | P1 | G | Worker trình chứng chỉ khác | sdk từ chối, không gửi nội dung |
| E4 | P1 | G | Soát log của cả 6 thành phần sau A2 và D5 | Không có khoá Vast, khoá lượt thuê, private key, nội dung truyện |
| E5 | P1 | G | Gọi API của web lấy cấu hình máy và lượt thuê | Không trả khoá, private key |
| E6 | P2 | G | Người không có `FILE_VIEWER` bấm nghe | Báo không có quyền, không tải được |

## F. Đo khi chạy thật (ghi số, không đặt ngưỡng trước)

| ID | Đo |
|---|---|
| F1 | Thời gian từ lúc thuê đến `READY` |
| F2 | Thời gian đọc 8 chương trên GPU so với CPU |
| F3 | `batchSize` và `gpuBatch` lớn nhất chưa tràn VRAM |
| F4 | Chi phí cho 20 chương |

## Điểm thiết kế còn hở, lộ ra khi viết test

1. **Nút huỷ trên web:** đã chốt thêm. Test: huỷ chương đang chờ → `CANCELLED`, không thuê máy cho nó, audio cũ vẫn nghe được;
   huỷ chương đang đọc → báo không huỷ được, chương vẫn xong; huỷ lúc đang gán giọng → không tạo bản ghi ở sdk.
2. **Mẻ quá dài:** quá 4 giờ máy bị huỷ, sdk chỉ thuê lại một lần trong một lượt quét.
3. **Bấm nhầm số lượng lớn:** chưa có ước tính thời gian hay tiền trước khi chuyển.
