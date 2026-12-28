# Thiết kế: dịch song song nhiều chương của một truyện

## Mục đích
Giao một lô chương thì dịch xong nhanh, mà tên, thuật ngữ và xưng hô vẫn đồng đều.

## Hiện trạng
Hàng đợi mỗi truyện chỉ chạy một chương một lúc, theo thứ tự, và chương sau chờ chương trước ghi nhớ xong. Một chương: khoảng 9 phút đến khi đọc được, thêm 9 phút ghi nhớ.

## Cách đã cân nhắc
- A. Dịch song song, ghi nhớ tuần tự: ít sửa, nhưng các chương chạy cùng lúc không thấy tên mới của nhau.
- **B. Quét tên cả lô trước, rồi dịch song song (đã chọn):** tên đồng đều hơn; thêm một bước quét.
- C. Giữ tuần tự: chất lượng tốt nhất, chậm nhất.

## Luồng của một lô
```
[Quét tên cả lô] ──> Chương 1: [dịch + chấm] ─┐
 (đọc bản gốc)  ──> Chương 2: [dịch + chấm] ─┼──> ghi nhớ lần lượt 1 → 2 → 3 …
                ──> Chương 3: [dịch + chấm] ─┘    (chạy nền, không chặn dịch)
```

**Quét tên**
- Đọc bản gốc các chương trong lô theo thứ tự, chia phần theo giới hạn độ dài.
- Ghi tên người, địa danh, thuật ngữ kèm cách dịch, và quan hệ, cách xưng hô mới; mỗi mục đánh dấu chương đầu tiên xuất hiện.
- Mục đã có trong truyện giữ nguyên, quét không ghi đè. Mục mới được dùng ngay, người dùng sửa được như mọi mục khác (quyết định của người thiết kế).
- Là một flow riêng, nên chỉnh được bằng sơ đồ và cũng biết chờ model, thử lại.
- Quét hỏng hẳn thì cả lô vào "cần xem", không dịch chay.

**Dịch và chấm**
- Mỗi truyện chạy cùng lúc tối đa 3 chương (thiết lập được).
- Chương trong cùng lô không còn chờ chương trước ghi nhớ. Ngữ cảnh đọc theo số chương như hiện nay, nên chương trước không thấy thông tin của chương sau.
- Vẫn chịu trần chung: hàng đợi tối đa 5 việc, và số việc mỗi tài khoản chạy cùng lúc.

**Ghi nhớ**
- Vẫn chạy đúng thứ tự chương, ở nền. Chương đọc được ngay khi chấm đạt.
- Chương chấm không đạt không chặn ghi nhớ các chương sau.

## Màn hình
- Lô hiện "Đang quét tên (phần 1/2)" trước khi các chương bắt đầu.
- Ô thiết lập "Số chương dịch cùng lúc" (1–5); đặt 1 thì chạy tuần tự như cũ.

## Không làm
- Bấm dịch một chương lẻ: giữ như hiện nay, không quét.
- Không tự dịch lại chương cũ khi phát hiện tên lệch.
- Không đổi nội dung các bước dịch, chấm, ghi nhớ.

## Rủi ro
Tên và xưng hô dựa trên bản gốc, chưa qua bản dịch, nên đôi chỗ cần người sửa. Chuyển biến trong truyện (đổi cách xưng hô giữa lô) phụ thuộc việc quét có bắt được không.

## Kiểm thử chấp nhận
1. Lô 10 chương: quét xong trước khi chương đầu bắt đầu; không lúc nào quá 3 chương của truyện đó đang dịch.
2. Một tên xuất hiện ở chương 2 và 5 (dịch cùng lúc) được dịch giống nhau.
3. Tên người dùng đã sửa không bị quét ghi đè.
4. Ghi nhớ chạy theo thứ tự 1, 2, 3 dù chương 3 dịch xong trước.
5. Đặt số chương cùng lúc bằng 1: hành vi như hiện nay.

## Thứ tự làm
Sau thiết kế chờ và thử lại (`2026-12-28-translation-retry-wait-design.md`).
