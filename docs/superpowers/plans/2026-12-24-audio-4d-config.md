# Audio: cấu hình hệ thống (phần D)

Không ghi giá trị secret vào file này.

## 1. Keycloak
**Đã áp lên cụm ngày 2026-12-24** (role và audience cho sdk, job-service; kèm role `FILE_SERVICE` trước đó chưa từng được áp).
Khai trong `server-install`, nhánh `feature/20261224_chapter_audio` (`platform/110-keycloak/realm/`).

## 2. Secret K8s
Ngày 2026-12-24: `KEYCLOAK_CLIENT_SECRET` **đã thêm** (chép từ Keycloak bằng Job tạm trong cụm, đã xoá). `VAST_AI_API_KEY` **chưa có**.
File `server-install/k8s-deployment/manifests/secrets/ai-agent-sdk-secret.yaml` chưa có khoá này; khi dựng lại cụm phải thêm.

| Secret | Khoá cần thêm | Giá trị |
|---|---|---|
| `ai-agent-sdk-service-secret` | `KEYCLOAK_CLIENT_SECRET` | trùng `AI_AGENT_SDK_SERVICE_CLIENT_SECRET` trong `keycloak-clients.env` |
| `tool-mcrs-secret` | `VAST_AI_API_KEY` | key Vast giới hạn quyền |

Thêm khoá rồi mới deploy bản sdk mới: thiếu `KEYCLOAK_CLIENT_SECRET` thì sdk không khởi động.

## 3. job-service
Nhập qua màn hình/API của job-service, theo thứ tự. Job để **tắt** cho tới khi sdk bản mới đã deploy.

Secret (`clientSecret` là `JOB_SERVICE_CLIENT_SECRET`, chỉ nhập trên màn hình):

```json
{
  "code": "job-service-keycloak",
  "name": "job-service service account",
  "type": "KEYCLOAK_CLIENT_CREDENTIALS",
  "data": {
    "baseUrl": "https://keycloak.169.58.153.62.nip.io",
    "realm": "develop_tool_realm",
    "clientId": "job-service",
    "clientSecret": "<JOB_SERVICE_CLIENT_SECRET>"
  }
}
```

Service target (nút kiểm tra sức khoẻ có thể báo lỗi vì `/actuator` của sdk ở cổng 8081; chưa kiểm):

```json
{
  "code": "ai-agent-sdk-service",
  "name": "AI Agent SDK",
  "baseUrl": "http://ai-agent-sdk-service:8080/ai-agent-sdk-service",
  "auth": {
    "type": "SECRET_REF",
    "secretCode": "job-service-keycloak"
  }
}
```

Job:

```json
{
  "code": "audio-dispatch",
  "name": "Quét hàng chờ chuyển audio",
  "cron": "*/5 * * * *",
  "enabled": false,
  "target": {
    "kind": "SERVICE",
    "serviceCode": "ai-agent-sdk-service",
    "path": "/v1/internal/audio/dispatch",
    "method": "POST"
  },
  "concurrencyPolicy": "SKIP_IF_RUNNING"
}
```
