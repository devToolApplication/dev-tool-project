# Spec package: `core-client` (Node.js)

Trạng thái: đã duyệt (quyết định 2026-12-04) · Phiên bản đích: `1.0.0` · Nguồn: spec Node mục B.4.7; spec Java `core-client`

## 1. Trách nhiệm

Gọi HTTP service khác và API ngoài, lấy token client credentials từ Keycloak.

## 2. Cấu trúc

```text
src/
├── config/ClientProperties.ts
├── http/HttpClient.ts
├── http/HttpRequest.ts
├── http/HttpErrorDecoder.ts
├── http/RetryPolicy.ts
├── security/KeycloakTokenService.ts
├── security/TokenProvider.ts
├── security/TokenCache.ts
└── index.ts
```

## 3. API

```ts
export interface TokenProvider { getToken(): Promise<string>; }
export interface HttpClient { request(request: HttpRequest): Promise<HttpResult>; }
```

`HttpResult` có status, headers và body đã giới hạn kích thước. JSON trả `unknown`, adapter của service validate. Không trả raw SDK response làm hợp đồng nghiệp vụ.

## 4. Hành vi

- Mỗi client có base URL, timeout (connect 5 s, read 30 s, khớp Java), max response size, auth mode `SERVICE | FORWARD | NONE`, retry policy riêng. Thiếu cấu hình auth thì ném lỗi, không fallback sang `NONE`.
- `SERVICE`: client credentials của service (`SERVICE_CLIENT_ID`, `SERVICE_CLIENT_SECRET`), cache tới trước expiry 30 giây, chống refresh stampede. Lấy token retry 3 lần (500 ms, nhân đôi), hết lượt ném `ExternalServiceException`.
- `FORWARD`: chuyển token người dùng, chỉ trong request HTTP. `NONE`: không gắn auth.
- Gắn header `traceId`, và `userId`/`username` của người khởi xướng nếu có. Phía nhận chỉ tin header danh tính khi người gọi là service account.
- `HttpErrorDecoder`: 4xx có envelope → ném lại `AppException` cùng status và `errorCode`. 5xx, timeout, body hỏng → `ExternalServiceException` (502), giữ cause.
- Mỗi lần gọi log method, url (không query), status, durationMs. Từ `1.1.0` log thêm `query`, `input`, `output`, **mặc định bật**: che secret trước khi cắt theo `LOG_HTTP_BODY_MAX_CHARS` (4000), không đọc body nhị phân, `LOG_HTTP_BODY=false` để tắt.
- Service gọi API ngoài bằng `createApiClient` và chỉ truyền tham số; không tự viết token, retry, timeout, giải mã charset.
- Retry chỉ cho thao tác idempotent và lỗi tạm thời, có giới hạn và jitter. Không retry POST có side effect nếu không có idempotency contract.
- TLS verify mặc định. Redirect không tự theo khi có credential; nếu cho phép thì kiểm tra đích từng hop. Không gửi token đến URL tuỳ ý.
- Với URL động (ví dụ callback), core chỉ cung cấp cơ chế giới hạn đích. Allowlist, chống SSRF, DNS/IP và secret ownership thuộc service.

## 5. Kiểm thử bắt buộc

- Token lấy lại trước 30 giây hết hạn; token lỗi làm request thất bại, không gửi đi.
- `HttpErrorDecoder`: 4xx giữ status và mã; 5xx thành 502.
- `mode=NONE` không gắn auth; thiếu cấu hình auth thì ném lỗi.
- Redirect tới host lạ không mang token.
