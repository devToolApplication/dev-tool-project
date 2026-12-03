# Spec module: `core-redis` (Java)

Trạng thái: đã duyệt (quyết định 2026-12-04) · Phiên bản đích: `1.0.0` · Nguồn: spec tổng mục 4.5

## 1. Trách nhiệm

Cache Redis qua Spring Cache (`@Cacheable`, `@CacheEvict`). Không cache hai tầng tự động.

## 2. Hành vi

- Dùng auto-configuration Redis của Boot. Bỏ `RedisConfig` tự tạo `RedisConnectionFactory`. Username, timeout, ssl của service có tác dụng.
- `RedisCacheManager`:
  - value lưu JSON bằng `ObjectMapper` của Spring;
  - mọi key có prefix `devtool.cache.key-prefix` (service đặt, ví dụ `trade-bot-mcrs`);
  - TTL theo tên cache `devtool.cache.ttl.<cacheName>`, mặc định `devtool.cache.default-ttl` (1 giờ);
  - Redis lỗi khi đọc/ghi: log `CACHE_ERROR cache=… key=…` kèm exception, coi như không có cache (qua `CacheErrorHandler`), không làm hỏng request.
- Chỉ số cache lấy qua Micrometer.

## 3. Bỏ hẳn

`CacheUtil`, `RedisCacheService`, `LocalCacheService`, `MultiLevelCacheService`, `CacheMetricsService`, `CacheMonitorService`, `CachePolicy`, `RedisKey`.

## 4. Quy tắc key và tên cache (chủ dự án đã chốt)

- Mỗi service tự quản lý key và tên cache, đặt trong service (ví dụ `common/cache/CacheNames`).
- Chỉ key được ít nhất hai service cùng đọc/ghi mới đưa vào core, dưới dạng hằng trong `SharedCacheNames`, comment ghi rõ service nào dùng.
- Bản `1.0.0` chưa có key dùng chung nào.

## 5. Kiểm thử bắt buộc

- Test TTL theo tên cache và prefix key.
- Test Redis ngắt: request vẫn thành công, log `CACHE_ERROR`.
