# Spec module: `core-client` (Java)

Trạng thái: đã duyệt (quyết định 2026-12-04) · Phiên bản đích: `1.0.0` · Nguồn: spec tổng mục 4.6, 5.4

## 1. Trách nhiệm

Gọi service khác (Feign) và lấy token client credentials từ Keycloak.

## 2. Token service

- `TokenService`: lấy token client_credentials từ `devtool.client.token-uri`, cache theo `clientId`, hết hạn trước `expires_in` 30 giây.
- Retry có giới hạn bằng `RetryTemplate`: 3 lần, backoff 500 ms nhân đôi. Không dùng `@EnableRetry`.
- Hết lượt retry: ném `ExternalServiceException`.
- Bỏ toàn bộ Camunda (`getCamundaCloudToken`, `client-oauth2.bpm-engine.token-uri`).

## 3. Feign

- Interceptor trace: gắn `traceId`, `userId`, `username`.
- Interceptor xác thực theo từng client, properties dạng `record`, prefix `service-client`:
  ```yaml
  service-client:
    client-id: ${SERVICE_CLIENT_ID:}
    client-secret: ${SERVICE_CLIENT_SECRET:}
    clients:
      <feign-name>:
        mode: SERVICE | FORWARD | NONE
        client-id: ...
        client-secret: ...
  ```
- Lấy token lỗi thì **ném** `ExternalServiceException`, không gửi request khi thiếu token.

## 4. ErrorDecoder

- Remote trả 4xx có envelope: ném lại `AppException` cùng status và `errorCode`.
- Remote trả 5xx, timeout, body không đọc được: ném `ExternalServiceException` (502), giữ nguyên nhân gốc.
- Bỏ `FeignClientException`.

## 5. HTTP client cho API ngoài

`RestClient.Builder` với connect/read timeout từ `devtool.client.http.*` (mặc định 5 s / 30 s). Bỏ `RestTemplateConfig`, `RestTemplateUtil`, `ServiceCallClient`.

## 6. Logging

Mỗi lần gọi qua Feign hoặc `RestClient` log một dòng `HTTP_CLIENT_COMPLETED` với `method`, `url` (không query), `status`, `durationMs`. Từ `1.3.0` log thêm `query`, `input`, `output`, **mặc định bật**: che secret trước khi cắt theo `devtool.logging.http-body-max-chars` (4000), không đọc body nhị phân hay stream, `LOG_HTTP_BODY=false` để tắt.

## 7. Kiểm thử bắt buộc

- Token hết hạn được lấy lại trước 30 giây; token lỗi làm request thất bại, không gửi đi.
- `ErrorDecoder`: 4xx giữ status và mã; 5xx thành 502.
- Interceptor không gắn token khi `mode=NONE`.
