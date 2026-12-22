# Spec package: `core-web` (Node.js)

Trạng thái: đã duyệt (quyết định 2026-12-04) · Phiên bản đích: `1.0.0` · Nguồn: spec Node mục B.4.3, B.6, 7.4

## 1. Trách nhiệm

Express 5 và HTTP contract: trace filter, logging request, CORS, lỗi thành envelope, 404, phân trang.

## 2. Cấu trúc

```text
src/
├── config/WebProperties.ts
├── filter/RequestContextFilter.ts
├── filter/RequestLoggingFilter.ts
├── filter/CorsFilter.ts
├── error/ExceptionResolver.ts
├── error/GlobalExceptionHandler.ts
├── error/NotFoundHandler.ts
├── response/ResponseWriter.ts
├── pagination/PageRequest.ts
├── pagination/PageRequestSchema.ts
└── index.ts
```

## 3. API

| API | Trách nhiệm |
|---|---|
| `createRequestContextFilter` | Đọc hoặc sinh `traceId`, trả header, chạy request trong AsyncLocalStorage |
| `createRequestLoggingFilter` | Log một lần: thời lượng, status và (từ `1.1.0`, mặc định bật) `query`, `input`, `output` đã che secret, có giới hạn; `LOG_HTTP_BODY=false` để tắt |
| `createCorsFilter` | Allowlist từ `CORS_ALLOWED_ORIGINS`; cấm `*` khi có credentials |
| `createGlobalExceptionHandler` | Dịch `AppException`, `ZodError`, lỗi parse JSON, lỗi bất ngờ thành envelope |
| `createNotFoundHandler` | 404 `COMMON_404` |
| `sendResponse(response, apiResponse)` | Gửi envelope; HTTP status = `status` trong envelope |
| `PageRequestSchema`, `parsePageRequest` | `page` 0-based; `size` mặc định 10 (`PAGE_SIZE`), tối đa 100 (`MAX_PAGE_SIZE`); `sort=field,dir` cú pháp Spring; nhận allowlist sort từ service |

## 4. Quy tắc

- Không có middleware validate riêng: controller parse bằng Zod.
- Không tạo `asyncHandler` chỉ để bọc Promise (Express 5 đã nhận rejection).
- Middleware lỗi có đủ bốn tham số. Nếu `headersSent` thì không ghi JSON lần hai.
- Không đưa replay task nghiệp vụ hay protocol streaming cụ thể vào core.

## 5. Kiểm thử bắt buộc

- Sort field không hợp lệ → 400 `COMMON_400`.
- Body quá lớn → 413, media type sai → 415, cùng mã `COMMON_400`.
- Route không có → 404 `COMMON_404`.
