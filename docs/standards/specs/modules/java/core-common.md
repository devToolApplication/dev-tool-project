# Spec module: `core-common` (Java)

Trạng thái: đã duyệt (quyết định 2026-12-04) · Phiên bản đích: `1.0.0` · Nguồn: `specs/2026-12-03-core-lib-starters-design.md` mục 4.2, 5

## 1. Trách nhiệm

Nền tảng thuần, dùng được ở mọi tầng. Chỉ chứa envelope, phân trang, mã lỗi, exception chuẩn và tiện ích không gắn HTTP hay Spring Web.

## 2. Phụ thuộc

- `jackson-annotations`, `jackson-databind` (cho `JsonCodec`)
- `spring-data-commons` (để có `Page`)
- Không phụ thuộc Spring Web, Security, Mongo, Redis, Kafka.

## 3. Thành phần và hợp đồng

| Thành phần | Nội dung |
|---|---|
| `ApiResponse<T>` | Envelope chuẩn (xem mục 5 của spec tổng). `ok(data)`, `error(...)` |
| `PageResponse<T>` | `{data, metadata{totalPages, totalElements, size, currentPage}}`, `from(Page<T>)` |
| `ErrorCode` | Interface: `code()`, `message()`, `status()` (int) |
| `CommonErrorCode` | Enum mã `COMMON_*`, giữ nguyên chuỗi mã. `COMMON_001` giữ, đánh `@Deprecated` |
| `AppException` | Abstract, mang `ErrorCode`, message, cause. HTTP status lấy từ `errorCode.status()` |
| `NotFoundException`, `ValidationException`, `ConflictException`, `ExternalServiceException`, `UnauthorizedException`, `ForbiddenException` | Mỗi loại có constructor nhận `ErrorCode` riêng của service. `NotFoundException` có overload `(ErrorCode, String resource, Object id)`. `ValidationException` có thêm constructor `(ErrorCode, String message, List<FieldError> errors)` và `errors()` (danh sách bất biến, mặc định rỗng) |
| `FieldError` | `record FieldError(String field, String code, String message, Object allowed)`; `allowed` có thể `null`. Handler của `core-starter` đặt danh sách vào `data.errors` của envelope 400 (spec tổng mục 5.2) |
| `Status` | Enum `ACTIVE, INACTIVE, DELETE`, giữ giá trị đã lưu trong Mongo |
| `Ensure` | `found(Optional, resource, id)`, `isTrue(condition, message)` |
| `TextUtils` | `normalizeCode`, `normalizeCodeOrNull`, `isBlank`, `truncate` |
| `JsonCodec` | Bọc `ObjectMapper` của Spring (bean do `core-starter` tạo). `toJson`, `fromJson(String, Class)`, `fromJson(String, TypeReference)`, `convert(Object, Class)`, `tryParse(String) → Optional<JsonNode>`. Lỗi luôn ném: dữ liệu vào sai → `ValidationException`, lỗi nội bộ → `IllegalStateException`. Không trả `null` |

## 4. Quy tắc

- Mã lỗi riêng của service (`UPLOAD_*`, `AI_MODEL_*`, `TRADE_STRATEGY_*`, …) **không** nằm ở đây; chuyển về enum `ErrorCode` của service sở hữu, giữ nguyên chuỗi mã.
- HTTP status của exception đi theo `ErrorCode.status()` (xem spec tổng 5.2).
- Mọi thay đổi envelope, `PageResponse`, mã `COMMON_*` phải đổi cùng lúc với `core-common` Node.js (spec tổng mục 11).

## 5. Không làm

- Không thêm `InternalException`, `TooManyRequestsException`, `ServiceUnavailableException` trong 1.0.0 (cây exception chưa có).
- Không chứa tiện ích trùng tên với Spring/Apache (`StringUtils`, `CommonUtil`, `DateUtil`, `ListUtil`).

## 6. Kiểm thử bắt buộc

- Unit test cho `ApiResponse`, `PageResponse.from`, `JsonCodec` (đường lỗi ném đúng exception), `Ensure`, `TextUtils`.
- Fixture JSON envelope và mã lỗi dùng chung với core Node.js (spec tổng 9.2).
