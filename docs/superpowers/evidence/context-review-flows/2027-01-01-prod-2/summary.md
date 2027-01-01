# Kiểm sau deploy (2027-01-01)

- novel-translate-service `5b3dc2f` (build 45, image `5b3dc2f-45`); ai-agent-mcrs `f72e9cb` (build 212, image `f72e9cb-212`). Pod Ready 1/1, 0 restart.
- Trước merge: novel-translate-service 764/764 test pass, ai-agent-mcrs `mvn clean test` pass, E2E local pass.
- Log khởi động ai-agent-mcrs: không có `seed publish failed` (hai luồng đã publish từ trước nên đây không phải phép kiểm "DB trống"; phép đó làm ở local).
- Tạo đợt CHECK 2 chương (9034951, 9034952) rồi huỷ: POST 201, cancel 200 (`cancelled: 3`), cả hai check `CANCELLED`, 0 thay đổi. PASS.
- KHÔNG CHẠY: soát trọn vẹn bằng model thật (lượt trước đứng vì hàng đợi đầy do MODEL_UNAVAILABLE).
