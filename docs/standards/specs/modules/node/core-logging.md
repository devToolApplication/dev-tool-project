# Spec package: `core-logging` (Node.js)

Trạng thái: đã duyệt (quyết định 2026-12-04) · Phiên bản đích: `1.0.0` · Nguồn: spec Node mục B.4.2

## 1. Trách nhiệm

Logging, trace và request context dùng chung cho HTTP service và worker không HTTP.

## 2. Cấu trúc

```text
src/
├── config/LoggingProperties.ts
├── context/RequestContext.ts      (AsyncLocalStorage)
├── context/TraceId.ts
├── Logger.ts
├── LoggerFactory.ts
├── transport/ConsoleTransport.ts
├── transport/ElasticsearchTransport.ts
├── transport/LogRedactor.ts
└── index.ts
```

## 3. Hành vi

- `createLoggerFactory(config)` tạo factory có lifecycle; `createLogger(name)` lấy logger qua factory, không dùng global state tuỳ ý.
- `RequestContext`: `current()`, `traceId()`, `userId()`, `username()`, `requireUserId()`, `hasRole(role)`, `isServiceAccount()`. Tách context giữa các request đồng thời.
- Context chứa traceId, method, path, principal đáng tin. Không giữ Request/Response hay token. Job nền chạy qua `RequestContext.runJob(...)`.
- Console mặc định bật. Elasticsearch mặc định tắt, chỉ một biến `LOG_ELASTIC_URL`, không có URL mặc định. Gửi `_bulk` (≤ 500 dòng hoặc 2 giây), data stream `logs-<APP_NAME>-default`, retry có giới hạn, không có tuỳ chọn bỏ kiểm tra TLS (CA qua `NODE_EXTRA_CA_CERTS`). Queue có giới hạn, báo số log bị bỏ, flush khi shutdown.
- Tên logger `<module>.<ClassName>`; tên service là field riêng `service`.
- Redact authorization, cookie, token, password, client secret, API key. Không log raw prompt/body/stdout trong field tự do. Riêng input/output của API đi qua `formatHttpPayload` (mặc định bật, `LOG_HTTP_BODY=false` để tắt).
- Log message tiếng Anh, dạng `EVENT key=value`.

## 4. Ranh giới

Core không chứa event nghiệp vụ.

## 5. Kiểm thử bắt buộc

- Redact đúng các trường nhạy cảm.
- Trace id đi qua request đồng thời không lẫn nhau.
- Elasticsearch thiếu URL thì không bật.
