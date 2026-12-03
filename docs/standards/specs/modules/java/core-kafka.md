# Spec module: `core-kafka` (Java)

Trạng thái: đã duyệt (quyết định 2026-12-04) · Phiên bản đích: `1.0.0` · Nguồn: spec tổng mục 4.7

## 1. Trách nhiệm

Phát sự kiện Kafka. Không chứa topic, payload hay consumer nghiệp vụ.

## 2. Thành phần

- `EventPublisher.publish(topic, key, payload)`: serialize JSON bằng `ObjectMapper` của Spring, gắn header trace, trả `CompletableFuture`.
- Gửi lỗi: log `KAFKA_PUBLISH_FAILED topic=… key=…` kèm exception. Không log payload ở INFO.
- Cấu hình Kafka (kể cả SASL) do service khai báo qua `spring.kafka.*`. Lib không đặt giá trị mặc định nào.
- `Topic` chuyển về từng service.

## 3. Ngoài phạm vi 1.0.0

Retry, DLQ, idempotency và exactly-once không hứa mặc định. Service phải có hợp đồng riêng khi triển khai (spec tổng mục 14 và trade-bot spec mục 6).

## 4. Kiểm thử bắt buộc

- Publish thành công gắn header trace.
- Lỗi gửi được log đúng định dạng, không lộ payload.
