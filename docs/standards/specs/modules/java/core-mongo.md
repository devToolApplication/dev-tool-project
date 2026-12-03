# Spec module: `core-mongo` (Java)

Trạng thái: đã duyệt (quyết định 2026-12-04) · Phiên bản đích: `1.0.0` · Nguồn: spec tổng mục 4.4, 4.9

## 1. Trách nhiệm

Auditing MongoDB dùng chung. Không chứa repository, collection hay entity nghiệp vụ.

## 2. Thành phần

- `AuditableEntity` (thay `BaseEntity`): `id` (String lưu ObjectId), `createdAt`/`updatedAt` kiểu `Instant`, `createdBy`/`updatedBy`. Tên field trong Mongo giữ nguyên `created_at`, `updated_at`, `created_by`, `updated_by`.
- Auditing bật bằng `@EnableMongoAuditing` trong auto-configuration.
- `AuditorAware` lấy user từ `RequestContext`, không đọc header thô.
- Không có người dùng (job nền, Kafka listener): ghi `service-account-<spring.application.name>`, cùng dạng với service account Keycloak. Core Node.js ghi cùng giá trị.

## 3. Bỏ hẳn

- `MongoTelemetryConfig` (code chết).
- `MongoSchemaService` (chuyển về service đang dùng nó, nếu có).

## 4. Ranh giới

- Repository, index, entity nghiệp vụ, schema migration thuộc service.
- Không làm generic CRUD repository chỉ để bọc driver.
- Với `Instant` đổi từ `LocalDateTime`: không cần migrate dữ liệu (spec tổng 6.3 của trade-bot).

## 5. Kiểm thử bắt buộc

- Test `created_*` không đổi khi update; `updated_*` luôn đổi.
- Test actor `service-account-<name>` khi không có người dùng.
- Test `AuditorAware` không đọc header thô.
