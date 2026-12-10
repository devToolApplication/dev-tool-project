# ADR-002: Xác thực giữa các service dùng `develop-tool-core-lib`, không tạo service cấp key riêng

- Ngày: 2026-12-03
- Trạng thái: **Đã thay thế** (2026-12-04) bởi `core-client` của core Java 1.0.0 (`docs/standards/specs/modules/java/core-client.md`). Quyết định 1 (không tạo service cấp key riêng) vẫn giữ. Các việc sửa corelib `0.0.45` dưới đây không làm: `core-client` đã có credentials riêng từng Feign client (`mode: SERVICE | FORWARD | NONE`) và ném lỗi khi lấy token thất bại. Tradebot đi thẳng lên 1.0.0.
- Lịch sử: chủ dự án duyệt 2026-12-03 với hướng sửa corelib lên `0.0.45`.

## Bối cảnh

Mỗi service phải cấu hình key Keycloak, khá mất công. Có ý tưởng tạo một service riêng để các service khác gọi lấy cấu hình và key.

Corelib `develop-tool-core-lib` (bản `0.0.44`) đã có:
- `TokenService.getKeycloakToken(clientId, clientSecret)`: client credentials, retry 5 lần, cache token đến 30 giây trước khi hết hạn. Có thêm `getCamundaCloudToken(..., audience)`.
- `FeignClientConfig`: interceptor dùng chung, gắn `Bearer` từ `service-client.client-id/secret` (`SERVICE_CLIENT_ID`/`SERVICE_CLIENT_SECRET`). Chuyển tiếp `traceId`, `userId`, `username` từ `requestFilter`.
- `ServiceCallClient`: tương tự cho RestTemplate.
- `application.yaml` khai `issuer-uri`, `token-uri` của realm `develop_tool_realm`.

## Quyết định

1. **Không tạo service cấp key riêng.** Lý do:
   - Muốn gọi nó vẫn phải có một key ban đầu.
   - Nó chết thì mọi service không khởi động được.
   - Lộ nó là lộ toàn bộ secret.
2. **Service chỉ nhận request thì không cần secret**, chỉ cần `issuer-uri`.
3. **Tạo client Keycloak bằng code** (`keycloak-config-cli` hoặc Terraform), không bấm tay.
4. **Nếu sau này cần quản lý secret tập trung**, dùng Vault, Kubernetes Secret hoặc Spring Cloud Config có mã hoá. Không tự viết.
5. **Mở rộng corelib để mỗi Feign client dùng credentials riêng** (tương thích ngược, bump `0.0.45`):

```yaml
service-client:
  client-id: ${SERVICE_CLIENT_ID:}          # mặc định, giữ như cũ
  client-secret: ${SERVICE_CLIENT_SECRET:}
  clients:
    ai-agent-mcrs:                          # = @FeignClient(name = "ai-agent-mcrs")
      client-id: ${AI_AGENT_CLIENT_ID:}
      client-secret: ${AI_AGENT_CLIENT_SECRET:}
    camunda:
      provider: CAMUNDA
      audience: zeebe.camunda.io
    file-mcrs:
      mode: FORWARD                         # chuyển tiếp token của user
    some-public-api:
      mode: NONE
```

Interceptor chọn credentials theo `template.feignTarget().name()`; client không có cấu hình riêng thì dùng mặc định. Có ba mode:
- `SERVICE`: client credentials (mặc định).
- `FORWARD`: chuyển tiếp header `Authorization` của request đang xử lý.
- `NONE`: không gắn token.

## Việc kèm theo trong corelib

- Thêm `ExchangeFilterFunction` cho WebClient, dùng cùng cách chọn credentials, vì luồng streaming phải dùng WebClient.
- Interceptor đang nuốt lỗi lấy token (chỉ ghi log rồi gửi request không token). Thêm cờ cấu hình để ném lỗi ra; mặc định giữ hành vi cũ.
- Kiểm tra `RequestFilter` đã lưu header `Authorization` chưa (cần cho mode `FORWARD`).
- `public-routes` đang chứa `/v1/internal/**`, tức endpoint internal không cần token, trong khi `userId`/`username` truyền qua header thường. Nên bắt internal route phải có token service.
- `application.yaml` trong lib có thể bị `application.yaml` của service đè (trùng tên). Kiểm tra các giá trị mặc định có thực sự được nạp không.
