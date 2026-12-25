# Nghe thử giọng đọc (đã duyệt)

## Mục đích
Người cài giọng đọc cho truyện nghe thử từng giọng trên web trước khi chọn.

## Phạm vi
- Mỗi giọng của engine VieNeu (25 giọng) có một file mẫu, cùng một đoạn: một câu kể và một câu thoại.
- File nằm ở Pinata, group `tts-voice-samples`, tên file là tên giọng; upload qua file-mcrs.
- Cấu hình máy (tool-mcrs) khai đủ 25 giọng và lưu `voiceSamples`: tên giọng → fileId.
- translate trả `voiceSamples` kèm danh sách cấu hình máy.
- Web: cạnh mỗi ô chọn giọng (kể, thoại, từng nhân vật) có nút nghe/dừng; giọng chưa có mẫu thì nút mờ.
- Làm và thử ở local trước; chưa đẩy master.

## Không làm
Không thuê Vast để tạo mẫu; không nhét file mẫu vào web; không có màn hình tạo lại mẫu.

## Các cách đã cân nhắc
1. **Lưu ánh xạ trên cấu hình máy (đã chọn):** giọng thuộc về cấu hình máy nên ánh xạ đi cùng.
2. File mẫu nằm trong web: nhanh nhất nhưng không lưu trên Pinata.
3. Web tìm file theo tên: không đổi backend nhưng đổi tên file là hỏng.

## Người làm tự quyết
Đoạn văn mẫu, script tạo và đẩy mẫu (chạy lại được, có thể nạp cho hệ thống thật sau).
