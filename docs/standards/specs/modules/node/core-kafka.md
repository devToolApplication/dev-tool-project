# Spec package: `core-kafka` (Node.js) — giai đoạn sau

Trạng thái: đã duyệt (quyết định 2026-12-04) · Phiên bản đích: chưa phát hành trong `1.0.0` (chỉ làm khi có service cần) · Nguồn: spec Node mục B.4.8, B.3

## 1. Trách nhiệm

Producer và consumer Kafka dùng chung, khớp với `core-kafka` Java.

## 2. API dự kiến

- `EventPublisher`, producer/consumer lifecycle, config và delivery error.

## 3. Không làm

- Không chứa topic riêng, payload nghiệp vụ.
- Không tự chạy consumer khi import.

## 4. Quy tắc

- Topic và schema nghiệp vụ thuộc service.
- Retry, DLQ, idempotency phải có hợp đồng rõ khi triển khai. Không hứa exactly-once mặc định.

## 5. Kiểm thử bắt buộc (khi triển khai)

- Publish gắn header trace.
- Lỗi gửi được log, không lộ payload.
