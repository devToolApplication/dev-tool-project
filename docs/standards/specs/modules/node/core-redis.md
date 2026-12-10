# Spec package: `core-redis` (Node.js) — giai đoạn sau

Trạng thái: đã duyệt (quyết định 2026-12-04) · Phiên bản đích: chưa phát hành trong `1.0.0` (chỉ làm khi có service cần) · Nguồn: spec Node mục B.4.8, B.3

## 1. Trách nhiệm

Cache Redis và kết nối Redis dùng chung, khớp với `core-redis` Java.

## 2. API dự kiến

- `Cache`, `RedisCache`, `RedisProperties`, TTL theo namespace, connect/close.

## 3. Không làm

- Không cache hai tầng tự động.
- Không đưa Redis key riêng của service vào core.

## 4. Quy tắc key

Giống Java (spec `core-redis` Java mục 4): mỗi service quản lý key của mình. Chỉ key được ≥ 2 service dùng chung mới thuộc core, dưới dạng `SharedCacheNames`. Bản 1.0.0 chưa có key dùng chung nào.

## 5. Kiểm thử bắt buộc (khi triển khai)

- TTL theo namespace.
- Redis ngắt: request vẫn thành công, có log lỗi cache.
