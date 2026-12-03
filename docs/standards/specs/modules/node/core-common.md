# Spec package: `core-common` (Node.js)

Trạng thái: đã duyệt (quyết định 2026-12-04) · Phiên bản đích: `1.0.0` · Nguồn: spec Node `nodejs-core-lib-java-parity-refactor.md` mục B.4.1, B.6

## 1. Trách nhiệm

Nền tảng thuần TypeScript, không import Express, Zod, MongoDB, jose hay đọc context ngầm.

## 2. Cấu trúc

```text
src/
├── error/        ErrorCode, CommonErrorCode, AppException, các exception chuẩn
├── response/     ApiResponse, PageResponse
├── security/     Principal
├── type/         Status
├── util/         Ensure, TextUtils, TimeUtils, JsonCodec
└── index.ts
```

## 3. API

| API | Trách nhiệm |
|---|---|
| `ErrorCode` | `code`, `message`, `status` (số) |
| `CommonErrorCode` | `COMMON_400/401/403/404/409/502/500`, cùng chuỗi với Java. `COMMON_001` giữ, `@deprecated` |
| `AppException` | Có errorCode, message công khai và cause riêng; HTTP status lấy từ `ErrorCode.status` |
| `ValidationException` | Như bản Java: tham số tuỳ chọn `errors: FieldError[]` với `FieldError = {field, code, message, allowed?}`. Error handler của `core-web` đặt danh sách không rỗng vào `data.errors` của envelope 400; danh sách rỗng thì không có `data`. Khớp fixture parity Java (spec tổng mục 5.2) |
| Exception chuẩn | Validation, not found, conflict, unauthorized, forbidden, external service; mỗi loại nhận `ErrorCode` riêng |
| `ApiResponse<T>` | Envelope thuần, `ok(data)` giống Java |
| `PageResponse<T>` | `{ data, metadata: { totalPages, totalElements, size, currentPage } }` |
| `Principal` | userId, username, roles, clientId, `isServiceAccount` |
| `Status` | `ACTIVE`, `INACTIVE`, `DELETE` |
| `Ensure.found`, `Ensure.isTrue` | Guard nghiệp vụ |
| `TextUtils` | `normalizeCode`, `normalizeCodeOrNull`, `isBlank`, `truncate` |
| `TimeUtils.formatInstant` | Date → ISO-8601 UTC, giống Jackson `ISO_INSTANT` |
| `JsonCodec` | `toJson`, `fromJson(json, schema)` (sai → `ValidationException`), `tryParse(json)` (trả discriminated union `{ok, value} \| {ok, error}`), `convert(value, schema)` |

`Schema<T> = { parse(input: unknown): T }` khai báo trong core-common, nên schema Zod của service dùng được mà core-common không import Zod.

## 4. Quy tắc

- Mã lỗi riêng của service nằm ở service, giữ nguyên chuỗi mã.
- Không có `InternalException`, `TooManyRequestsException`, `ServiceUnavailableException`, `GatewayTimeoutException` trong 1.0.0 (cây exception Java chưa có).
- Không tự parse JSON rồi ép `as T` để giả vờ validate.

## 5. Kiểm thử bắt buộc

- Fixture envelope và `PageResponse` dùng chung với core Java (spec tổng 9.2).
- Test `JsonCodec` đường lỗi: ném đúng exception, không trả undefined.
