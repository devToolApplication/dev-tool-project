# Quy tắc deployment Kubernetes cho service

> Mục tiêu: **deploy lại bao nhiêu lần cũng ra cùng một kết quả, không có secret nào nằm trong repo service, lỗi thì pipeline đỏ chứ không âm thầm chạy bản hỏng.**
> **PHẢI** = bắt buộc, review sẽ chặn. **NÊN** = mặc định, được lệch nếu ghi lý do trong PR.
> Áp dụng cho mọi service deploy bằng Jenkins + Kaniko lên cụm K8s, namespace `dev-tool-application`: service Java (Spring Boot 3.5, core lib `develop-tool-core` ≥ 1.0.0) và service Node.js (Node 24, `@devtoolapplication/core-starter` ≥ 1.0.0). Chỗ khác nhau giữa hai stack ghi rõ "Java" / "Node.js"; còn lại áp dụng chung.
> Liên quan: `rules/be-code-structure-rules.md` (mục 9: cấu hình), `rules/backend-nodejs-coding-rules.md` (mục 9.5, 12.4), `rules/be-keycloak-authorization-rules.md` (mục 2, 9), `specs/2026-12-03-core-lib-starters-design.md`, `specs/2026-12-03-server-install-restructure-design.md`.

---

## Mục lục

1. [Nguyên tắc](#1-nguyên-tắc)
2. [Cấu trúc thư mục trong repo service](#2-cấu-trúc-thư-mục-trong-repo-service)
3. [Cấu hình thường: ConfigMap](#3-cấu-hình-thường-configmap)
4. [Secret](#4-secret)
5. [Deployment](#5-deployment)
6. [Service, Ingress, ServiceMonitor](#6-service-ingress-servicemonitor)
7. [Dockerfile](#7-dockerfile)
8. [Pipeline Jenkins](#8-pipeline-jenkins)
9. [Ánh xạ biến môi trường sang Spring](#9-ánh-xạ-biến-môi-trường-sang-spring)
10. [Áp dụng cho trade-bot-mcrs](#10-áp-dụng-cho-trade-bot-mcrs) (đã chuyển sang file riêng)
11. [Checklist review](#11-checklist-review)

---

## 1. Nguyên tắc

1. **Cấu hình thường và secret tách hẳn nhau.** Cấu hình thường nằm trong file commit vào repo service, được render thành ConfigMap. Secret nằm trong Secret K8s **riêng của service**, trừ thông tin kết nối hạ tầng dùng chung thì nằm trong Secret chung theo hệ thống (mục 4.2). Giá trị thật của secret **chỉ** nằm trong repo admin `server-install` (`clusters/<cụm>/secrets/`), **không bao giờ** nằm trong repo service.
2. **Mỗi service chỉ thấy thứ nó cần.** Được dùng Secret chung theo hệ thống (mục 4.2). Không mount Secret của service khác, không nạp tài khoản admin hạ tầng.
3. **Image bất biến.** Mỗi lần build có một tag duy nhất (theo commit). Không deploy bằng `latest`.
4. **Pipeline phải biết deploy thành công hay chưa.** Apply xong phải chờ rollout. Hỏng thì pipeline đỏ và rollback.
5. **Ứng dụng tự kiểm tra cấu hình lúc khởi động.** Thiếu biến bắt buộc thì service không lên. Không có giá trị mặc định trỏ tới hạ tầng thật (core lib đã làm vậy).
6. **Actuator không ra internet.** Health và metrics chạy trên cổng quản trị riêng, chỉ trong cụm thấy được.
7. **Manifest của service nằm trong repo service.** Hạ tầng dùng chung (Mongo, Redis, Keycloak, Elastic, ingress, cert-manager) và giá trị secret nằm trong `server-install`.

---

## 2. Cấu trúc thư mục trong repo service

```
<service>/
├── Dockerfile
├── Jenkinsfile                     # chỉ gọi thư viện dùng chung (mục 8)
└── cicd/
    └── k8s/
        ├── config.env              # cấu hình thường (commit), mỗi dòng KEY=VALUE
        ├── deployment.yaml         # Deployment + Service + ServiceMonitor + Ingress (+ PDB)
        ├── secret.keys             # TÊN key bắt buộc của <service>-secret (chỉ khi service có Secret riêng)
        └── secret.example.env      # mẫu, giá trị rỗng (đi cùng secret.keys); giá trị thật ở server-install (4.4)
```

Quy tắc:
- Tên file cố định như trên để mọi service giống nhau.
- **Cấm** có script deploy, pod template hay khung ConfigMap riêng trong repo service (`cicd/scripts/`, `cicd/podTemplates/`, `configmap.yaml`): tất cả nằm trong thư viện pipeline (mục 8).
- **Cấm** commit `.env`, `secret.env`, `*.secret.yaml` chứa giá trị thật. `.gitignore` PHẢI có `cicd/k8s/*.env` kèm ngoại lệ `!cicd/k8s/config.env` và `!cicd/k8s/secret.example.env`.
- Hiện chỉ có một môi trường, thư viện chỉ đọc `config.env`. Thêm môi trường thì bổ sung hỗ trợ `config.<env>.env` vào thư viện trước, kèm namespace riêng cho mỗi môi trường.

---

## 3. Cấu hình thường: ConfigMap

### 3.1. Cái gì là cấu hình thường

Giá trị **lộ ra không gây hại**: URL công khai, tên DB, cờ bật/tắt, timeout, mức log, CORS, issuer Keycloak, audience, tên client id.

Giá trị **không** được để trong `config.env`:
- mật khẩu, token, API key, client secret;
- connection string có user và mật khẩu (`mongodb://user:pass@…`, `redis://:pass@…`);
- bất cứ thứ gì có chữ `SECRET`, `PASSWORD`, `TOKEN`, `KEY` (trừ tên key, ví dụ `OAUTH2_AUDIENCE`).

### 3.2. Quy tắc cho `config.env`

- Tên biến viết HOA `SNAKE_CASE`, khớp đúng placeholder trong `application.yml` (mục 9).
- Không có biến thừa. Biến nào ứng dụng không đọc thì xoá.
- Không lặp lại giá trị mặc định đã có trong `application.yml` hoặc core lib, trừ khi muốn ghi rõ cho môi trường.
- Mỗi nhóm có một dòng comment tiêu đề. Biến nào khó hiểu thì comment ý nghĩa và đơn vị.
- **Không** đọc từ `.env.example` như phương án dự phòng. Pipeline chỉ đọc `config.env`. Thiếu file thì pipeline đỏ.
- Không còn đoán key nào là secret bằng tên (hàm `is_secret_key` hiện tại). Secret và cấu hình thường nằm ở hai file khác nhau ngay từ đầu. Pipeline **từ chối** chạy nếu thấy tên key giống secret (mục 3.4).

### 3.3. ConfigMap do pipeline sinh

Repo service **không** có khung ConfigMap. Pipeline tạo `<service>-config` thẳng từ `config.env` và gắn label `app.kubernetes.io/name`, `app.kubernetes.io/part-of=dev-tool`, `app.kubernetes.io/managed-by=jenkins`.

### 3.4. Render ConfigMap và chặn secret

`render-configmap.sh` nằm trong thư viện pipeline (mục 8), làm ba việc:

1. Thiếu `cicd/k8s/config.env` thì dừng (`CONFIG_FILE_MISSING`).
2. Xét **tên** từng key, không in giá trị. Tên khớp `(SECRET|PASSWORD|TOKEN|_KEY)(_|$)` thì dừng (`CONFIG_CONTAINS_SECRET_KEY`). Ngoại lệ vì không phải secret: `*_TOKEN_URI`, `*_TOKEN_URL` (địa chỉ công khai) và `NOVEL_TRANSLATE_CALLBACK_SECRET_CODE` (mã tham chiếu tới secret lưu nơi khác). Thêm ngoại lệ mới thì sửa trong thư viện, không đổi tên key để lách.
3. Tạo ConfigMap bằng `kubectl create configmap --from-env-file` để escape đúng, không ghép YAML bằng tay.

Checksum của `config.env` được đưa vào `${CONFIG_CHECKSUM}` khi render `deployment.yaml`, để cấu hình đổi thì pod tự rollout (mục 5.4).

### 3.5. Ví dụ `config.env` (tradebot, sau khi lên core `1.0.0`)

```dotenv
# --- Ứng dụng ---
APP_NAME=trade-bot-mcrs
CONTEXT_PATH=/trade-bot-mcrs
TIME_ZONE=UTC
LOG_LEVEL=INFO
LOG_CORE_LEVEL=INFO

# --- Bảo mật (rules/be-keycloak-authorization-rules.md, mục 9) ---
OAUTH2_ISSUER_URI=https://keycloak.169.58.153.62.nip.io/realms/develop_tool_realm
OAUTH2_AUDIENCE=trade-bot-mcrs
PUBLIC_ROUTES=/v1/public/**
CORS_ALLOWED_ORIGINS=https://devtool.169.58.153.62.nip.io

# --- MongoDB (URI có mật khẩu nằm trong Secret) ---
MONGODB_DB=trade-bot-mcrs

# --- Phân trang ---
PAGE_SIZE=10
MAX_PAGE_SIZE=100

# --- OpenAPI ---
OPENAPI_TITLE=Trade bot microservice
OPENAPI_DESCRIPTION=Trade bot microservice
OPENAPI_VERSION=1.0.0
SWAGGER_ENABLED=true

# --- Binance ---
BINANCE_USDM_BASE_URL=https://fapi.binance.com

# --- Log lên Elasticsearch (core-starter, mặc định tắt) ---
LOG_ELASTIC_ENABLED=true
LOG_ELASTIC_URL=https://elasticsearch-es-http.system-infra.svc:9200
```

Thời điểm trong log luôn là UTC (`@timestamp`); Kibana tự đổi sang múi giờ người xem. Không có biến `LOG_ELASTIC_TIME_ZONE`.

### 3.6. Tên biến môi trường chuẩn của core (Java và Node.js)

Core Java và core Node.js đọc **cùng tên biến**. Nhờ vậy `config.env`, Secret và file trong `server-install` dùng một mẫu cho mọi service. Biến riêng của service có tiền tố theo service (`BINANCE_*`, `AI_SDK_*`…).

| Nhóm | Biến | Mặc định | Nơi đặt | Java (property) |
|---|---|---|---|---|
| Ứng dụng | `APP_NAME` | — (bắt buộc) | ConfigMap | `spring.application.name` |
| | `CONTEXT_PATH` | — (bắt buộc) | ConfigMap | `server.servlet.context-path` |
| | `SERVER_PORT` | `8080` | Không đặt (giữ mặc định) | `server.port` |
| | `MANAGEMENT_PORT` | `8081` | Không đặt | `management.server.port` |
| | `TIME_ZONE` | `UTC` | ConfigMap | `spring.jackson.time-zone` |
| | `HTTP_BODY_LIMIT` | `1mb` | ConfigMap khi cần | (chỉ Node.js; Java dùng giới hạn của Jetty/Spring) |
| Bảo mật | `OAUTH2_ISSUER_URI` | — (bắt buộc) | ConfigMap | `spring.security.oauth2.resourceserver.jwt.issuer-uri` |
| | `OAUTH2_AUDIENCE` | — (bắt buộc) | ConfigMap | `…jwt.audiences` |
| | `PUBLIC_ROUTES` | `/v1/public/**` | ConfigMap | `devtool.web.security.public-routes` |
| | `CORS_ALLOWED_ORIGINS` | — (bắt buộc) | ConfigMap | `devtool.web.security.cors-allowed-origins` |
| | `SECURITY_CLIENT_ROLES_ENABLED` | `false` | ConfigMap khi cần | `devtool.web.security.client-roles-enabled` |
| Phân trang | `PAGE_SIZE`, `MAX_PAGE_SIZE` | `10`, `100` | ConfigMap | `spring.data.web.pageable.default-page-size`, `max-page-size` |
| OpenAPI | `SWAGGER_ENABLED` | `false` | ConfigMap | `springdoc.*.enabled` |
| | `OPENAPI_TITLE`, `OPENAPI_DESCRIPTION`, `OPENAPI_VERSION` | — | ConfigMap | `devtool.openapi.*` |
| Log | `LOG_LEVEL`, `LOG_CORE_LEVEL` | `INFO` | ConfigMap | `logging.level.*` |
| | `LOG_HIGH_DURATION_MS` | `3000` | ConfigMap khi cần | `devtool.logging.high-duration-ms` |
| | `LOG_ELASTIC_ENABLED` | `false` | ConfigMap | (log4j2) |
| | `LOG_ELASTIC_URL` | — | ConfigMap | (log4j2) |
| | `LOG_ELASTIC_USERNAME`, `LOG_ELASTIC_PASSWORD` | — | **Secret** | (log4j2) |
| Mongo | `MONGODB_URI` | — | **Secret** | `spring.data.mongodb.uri` |
| | `MONGODB_DB` | — | ConfigMap | `spring.data.mongodb.database` |
| Gọi service khác | `SERVICE_CLIENT_ID` | — | ConfigMap | `service-client.client-id` |
| | `SERVICE_CLIENT_SECRET` | — | **Secret** | `service-client.client-secret` |
| | `SERVICE_CLIENT_TOKEN_URI` | — | ConfigMap | `devtool.client.token-uri` |

Quy tắc:
- Biến có giá trị mặc định thì **không** ghi vào `config.env` nếu giữ mặc định (mục 3.2).
- Không thêm alias (`PORT`, `BASE_PATH`, `LOG_ELASTIC_BASE_URL`…). Alias cũ chỉ được đọc trong đợt migration, có log cảnh báo, và bị xoá ở PR dọn dẹp.

---

## 4. Secret

### 4.1. Secret riêng của service

- Tên: `<service>-secret` (ví dụ `trade-bot-mcrs-secret`), cùng namespace.
- Chỉ chứa key **chỉ service đó dùng** (ví dụ khoá mã hoá, API key bên thứ ba). Thông tin kết nối hạ tầng dùng chung không chép vào đây mà lấy từ Secret chung (mục 4.2).
- **User DB:** được dùng chung `MONGODB_URI` trong `mongodb-secret`; tên DB vẫn tách theo service (`MONGODB_DB` trong `config.env`). Service cần cách ly quyền thì tạo user riêng và để URI trong Secret riêng.
- Service gọi service khác bằng `core-client` dùng client id và client secret của **chính** client Keycloak của nó (`rules/be-keycloak-authorization-rules.md`, mục 2.2); secret lấy từ `keycloak-secret` (mục 4.2).
- Secret đang dùng tên cũ (`ai-agent-sdk-secret`…) được đổi sang `<service>-secret` (`ai-agent-sdk-service-secret`) trong đợt service đó chuyển sang core `1.0.0`, không đổi lẻ.

### 4.2. Secret dùng chung theo hệ thống

Cấu hình kết nối mà nhiều service cùng dùng thì lưu **một chỗ**, mỗi hệ thống một Secret:

| Secret | Nội dung | Cách nạp |
|---|---|---|
| `mongodb-secret`, `redis-secret`, `kafka-secret`, `elastic-log-secret` | Thông tin kết nối của đúng hệ thống đó | `env[].valueFrom.secretKeyRef` (nên dùng) hoặc `envFrom.secretRef` |
| `keycloak-secret` | Client secret của mọi service, kèm tài khoản admin Keycloak | **Chỉ** `env[].valueFrom.secretKeyRef`, đúng key của service (ví dụ `TOOL_MCRS_CLIENT_SECRET`) |

- Không tạo Secret gom nhiều hệ thống (`common-secret`).
- Secret chung chỉ chứa thông tin của hệ thống ghi trong tên, không chứa khoá riêng của service.
- Key lấy từ Secret chung không ghi vào `secret.keys`.
- Đổi giá trị trong Secret chung thì `rollout restart` mọi service đang dùng nó.

### 4.3. Cấm

- `envFrom` cả `keycloak-secret`, hoặc lấy key admin (`KEYCLOAK_ADMIN*`) hay client secret của service khác.
- Mount `zeebe-secret` (chứa mật khẩu admin) hoặc Secret riêng của service khác (`ai-agent-mcrs-secret`…).
- Đặt giá trị secret thật ở bất kỳ đâu ngoài `server-install/clusters/<cụm>/secrets/`: repo service, Jenkinsfile, biến môi trường của job Jenkins, wiki, chat.
- In secret ra log pipeline (`cat`, `echo`, `kubectl get secret -o yaml`). Script dùng `set +x` quanh đoạn đụng tới secret.
- Truyền secret qua build arg của Docker/Kaniko. Image không bao giờ chứa secret.

### 4.4. Nơi lưu và cách áp dụng: repo admin `server-install`

`server-install` là repo riêng của admin, được phép lưu giá trị thật (`specs/2026-12-03-server-install-restructure-design.md`). Secret của service nằm ở:

```
server-install/clusters/<cụm>/secrets/<namespace>/<service>-secret.env
```

```dotenv
# server-install/clusters/devtool-vps/secrets/dev-tool-application/trade-bot-mcrs-secret.env
# Dùng bởi: trade-bot-mcrs. Key bắt buộc khớp cicd/k8s/secret.keys trong repo service.
MONGODB_URI=mongodb://trade_bot:<mật khẩu>@mongodb.db.svc:27017/trade-bot-mcrs?authSource=trade-bot-mcrs
LOG_ELASTIC_USERNAME=<user>
LOG_ELASTIC_PASSWORD=<mật khẩu>
```

Quy trình tạo hoặc đổi secret:
1. Admin sửa file `.env` ở trên trong `server-install`, tạo PR.
2. Chạy `./install.sh <cụm> --secrets-only`: script tạo hoặc cập nhật Secret bằng `kubectl create secret --from-env-file | kubectl apply`.
3. Secret **mới** thì chạy pipeline của service. Secret **đổi giá trị** thì `kubectl rollout restart deploy/<service>`, vì pod chỉ đọc Secret lúc khởi động.

Quy tắc:
- Pipeline của service **không** tạo hay sửa Secret, chỉ **kiểm tra** Secret có đủ key (mục 4.6).
- Thêm key mới thì sửa cả hai nơi trong cùng đợt: `secret.keys` + `secret.example.env` ở repo service, và file `.env` ở `server-install`.
- Secret lộ ra ngoài nhóm admin (in ra log, gửi nhầm, người rời nhóm) thì **xoay vòng**: đổi giá trị ở nguồn (mật khẩu Mongo, client secret Keycloak…), sửa file `.env`, áp lại.

### 4.5. `secret.keys` và `secret.example.env`

```text
# cicd/k8s/secret.keys — tên key bắt buộc trong trade-bot-mcrs-secret
MONGODB_URI
LOG_ELASTIC_USERNAME
LOG_ELASTIC_PASSWORD
```

```dotenv
# cicd/k8s/secret.example.env — mẫu, giá trị để trống. KHÔNG điền giá trị thật vào file này.
# mongodb://<user>:<password>@mongodb.<ns>.svc:27017/trade-bot-mcrs?authSource=trade-bot-mcrs
MONGODB_URI=
LOG_ELASTIC_USERNAME=
LOG_ELASTIC_PASSWORD=
```

Khi service cần gọi service khác (`core-client`), thêm `SERVICE_CLIENT_ID` (hoặc để ở `config.env` vì không phải secret) và `SERVICE_CLIENT_SECRET` vào cả hai file.

### 4.6. Kiểm tra Secret trước khi deploy

Stage `Check secret` của thư viện (mục 8) chạy khi repo có `cicd/k8s/secret.keys`:

- Thiếu `<service>-secret` thì dừng (`SECRET_MISSING`); thiếu key nào thì in tên key đó (`SECRET_KEY_MISSING`) rồi dừng. Chỉ đọc **tên** key, không bao giờ đọc hay in giá trị.
- `secret.keys` chỉ liệt kê key nằm trong Secret của **chính** service. Key lấy từ Secret khác bằng `secretKeyRef` thì không ghi vào đây.
- ServiceAccount của Jenkins phải có quyền `get` trên đúng Secret đó (khai trong `server-install`). Thiếu quyền thì pipeline báo `SECRET_FORBIDDEN`.

---

## 5. Deployment

### 5.1. Cổng

| Cổng | Số | Dùng cho | Ra ngoài cụm? |
|---|---|---|---|
| `http` | **8080** (cố định cho mọi service) | API | Có, qua Ingress |
| `management` | **8081** | Actuator: health, prometheus | **Không** |

- Không dùng số NodePort (31002…) làm cổng container. Mỗi service tách biệt nhờ tên Service và path Ingress, không nhờ số cổng.
- Cấu hình Spring tương ứng (mục 9): `server.port=8080`, `management.server.port=8081`.

### 5.2. Probe

Bật nhóm probe của Spring Boot (`management.endpoint.health.probes.enabled=true`). Ba probe trỏ tới endpoint khác nhau:

| Probe | Đường dẫn | Ý nghĩa |
|---|---|---|
| `startupProbe` | `/actuator/health/liveness` | Chờ JVM khởi động xong. Trong lúc chờ, liveness chưa được kiểm tra nên pod không bị giết oan |
| `readinessProbe` | `/actuator/health/readiness` | Có nhận traffic chưa. Mongo chết thì pod tạm rời khỏi Service |
| `livenessProbe` | `/actuator/health/liveness` | JVM còn sống không. **Không** phụ thuộc Mongo/Redis, để DB chết không làm K8s khởi động lại hàng loạt pod |

### 5.3. Tài nguyên và JVM

- `requests.memory` = `limits.memory` (Java không trả RAM lại cho hệ điều hành, đặt bằng nhau để pod không bị đuổi khi node thiếu RAM).
- `requests.cpu` theo mức dùng thật. `limits.cpu` NÊN bỏ trống hoặc để rộng, tránh JVM bị bóp CPU khi khởi động.
- Java: JVM đọc giới hạn container: `JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=75 -XX:+ExitOnOutOfMemoryError"`. Không đặt `-Xmx` cứng.
- Node.js: đặt `NODE_OPTIONS="--max-old-space-size=<khoảng 75% limits.memory, tính bằng MiB>"` cạnh `limits.memory` trong Deployment, sửa hai số cùng lúc. Process con (CLI agent) được tính chung vào limit của container, nên service chạy CLI phải để dư bộ nhớ cho chúng.

### 5.4. Rollout

- `strategy: RollingUpdate`, `maxSurge: 1`, `maxUnavailable: 0`: luôn có pod cũ phục vụ cho tới khi pod mới sẵn sàng.
- `revisionHistoryLimit: 5` để rollback được.
- Pod template có annotation `checksum/config: ${CONFIG_CHECKSUM}`. Cấu hình đổi thì pod tự rollout. **Không** dùng `kubectl rollout restart` mỗi lần deploy.
- Tắt êm: `server.shutdown=graceful`, `spring.lifecycle.timeout-per-shutdown-phase=30s`, `terminationGracePeriodSeconds: 45`, kèm `preStop` ngủ 5 giây để ingress kịp gỡ pod.
- `replicas ≥ 2` thì PHẢI có `PodDisruptionBudget` (`minAvailable: 1`).

### 5.5. Bảo mật pod

- Chạy bằng user không phải root (UID 1000), `allowPrivilegeEscalation: false`, bỏ mọi capability, `seccompProfile: RuntimeDefault`.
- `readOnlyRootFilesystem: true`, kèm `emptyDir` cho `/tmp` (Jetty và JVM cần ghi tạm).
- `automountServiceAccountToken: false`, vì service không gọi K8s API.

### 5.6. Mẫu `deployment.yaml`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: ${SERVICE_NAME}
  namespace: ${NAMESPACE}
  labels:
    app.kubernetes.io/name: ${SERVICE_NAME}
    app.kubernetes.io/part-of: dev-tool
spec:
  replicas: ${REPLICAS}
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate: { maxSurge: 1, maxUnavailable: 0 }
  selector:
    matchLabels:
      app.kubernetes.io/name: ${SERVICE_NAME}
  template:
    metadata:
      labels:
        app.kubernetes.io/name: ${SERVICE_NAME}
        app.kubernetes.io/part-of: dev-tool
        app.kubernetes.io/version: "${IMAGE_TAG}"
      annotations:
        checksum/config: "${CONFIG_CHECKSUM}"
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 45
      securityContext:
        runAsNonRoot: true
        runAsUser: 1000
        runAsGroup: 1000
        fsGroup: 1000
        seccompProfile: { type: RuntimeDefault }
      containers:
        - name: app
          image: ${DOCKER_REGISTRY}/${IMAGE_NAME}:${IMAGE_TAG}
          imagePullPolicy: IfNotPresent
          ports:
            - { name: http, containerPort: 8080 }
            - { name: management, containerPort: 8081 }
          env:
            - name: JAVA_TOOL_OPTIONS
              value: "-XX:MaxRAMPercentage=75 -XX:+ExitOnOutOfMemoryError"
          envFrom:
            - configMapRef: { name: ${SERVICE_NAME}-config }
            - secretRef:    { name: ${SERVICE_NAME}-secret }
          resources:
            requests: { cpu: "300m", memory: "768Mi" }
            limits:   { memory: "768Mi" }
          startupProbe:
            httpGet: { path: /actuator/health/liveness, port: management }
            periodSeconds: 5
            failureThreshold: 36          # tối đa 3 phút để khởi động
          readinessProbe:
            httpGet: { path: /actuator/health/readiness, port: management }
            periodSeconds: 10
            timeoutSeconds: 3
            failureThreshold: 3
          livenessProbe:
            httpGet: { path: /actuator/health/liveness, port: management }
            periodSeconds: 20
            timeoutSeconds: 3
            failureThreshold: 3
          lifecycle:
            preStop:
              exec: { command: ["sh", "-c", "sleep 5"] }
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities: { drop: ["ALL"] }
          volumeMounts:
            - { name: tmp, mountPath: /tmp }
      volumes:
        - name: tmp
          emptyDir: {}
```

---

## 6. Service, Ingress, ServiceMonitor

### 6.1. Service

```yaml
apiVersion: v1
kind: Service
metadata:
  name: ${SERVICE_NAME}
  namespace: ${NAMESPACE}
  labels:
    app.kubernetes.io/name: ${SERVICE_NAME}
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: ${SERVICE_NAME}
  ports:
    - { name: http, port: 80, targetPort: http }
    - { name: management, port: 8081, targetPort: management }
```

- Luôn dùng `ClusterIP`. Không dùng `NodePort` hay `LoadBalancer` cho service ứng dụng.
- Service khác trong cụm gọi qua `http://<service>.<namespace>.svc/<context-path>`, không đi vòng ra ingress.

### 6.2. Ingress

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: ${SERVICE_NAME}
  namespace: ${NAMESPACE}
  annotations:
    cert-manager.io/cluster-issuer: letsencrypt
    nginx.ingress.kubernetes.io/proxy-body-size: "16m"
    nginx.ingress.kubernetes.io/proxy-read-timeout: "60"
    # Chặn đường dẫn không được ra ngoài (rules/be-keycloak-authorization-rules.md, mục 6)
    nginx.ingress.kubernetes.io/server-snippet: |
      location ~ ^/${SERVICE_NAME}/(actuator|v1/internal)/ { return 404; }
spec:
  ingressClassName: nginx
  tls:
    - hosts: [ "${INGRESS_HOST}" ]
      secretName: ${SERVICE_NAME}-tls
  rules:
    - host: ${INGRESS_HOST}
      http:
        paths:
          - path: /${SERVICE_NAME}
            pathType: Prefix
            backend:
              service: { name: ${SERVICE_NAME}, port: { name: http } }
```

- `INGRESS_HOST` lấy từ biến của pipeline, không viết cứng IP trong manifest.
- Dùng `ingressClassName`, bỏ annotation cũ `kubernetes.io/ingress.class`.
- `proxy-body-size` để đúng mức service cần. Service có upload file mới tăng.
- ingress-nginx bản mới tắt `server-snippet` mặc định (`allow-snippet-annotations: false`). Khi đó bỏ annotation này: actuator vẫn an toàn vì chạy cổng `8081` không có trong Ingress, còn `/v1/internal/**` vẫn được bảo vệ bằng role `<TIỀN_TỐ>_SERVICE`.

### 6.3. ServiceMonitor

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: ${SERVICE_NAME}
  namespace: ${NAMESPACE}
  labels:
    release: kube-prometheus
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: ${SERVICE_NAME}
  endpoints:
    - port: management
      path: /actuator/prometheus
      interval: 15s
      scrapeTimeout: 10s
```

Khi chạy cổng quản trị riêng, actuator **không** có context path phía trước (`/actuator/...`, không phải `/trade-bot-mcrs/actuator/...`).

### 6.4. NetworkPolicy (NÊN)

Namespace NÊN có chính sách mặc định chặn ingress. Mỗi service mở cổng `http` cho ingress-nginx và các service gọi nó, mở cổng `management` cho namespace monitoring và kubelet. Policy chung của namespace đặt ở `server-install`. Policy riêng của service đặt trong `deployment.yaml`.

---

## 7. Dockerfile

Dockerfile nằm ở repo service, theo một trong hai mẫu. Mọi lệnh `RUN` đặt **trước** `COPY` để cache dùng lại được. Service cần thêm file (`scripts/`, `agent-home/`…) thì thêm dòng `COPY`.

Java:

```dockerfile
# Pipeline đã build jar và tách thành các lớp (target/layers): phụ thuộc đổi hiếm,
# mã ứng dụng đổi mỗi lần, nên Kaniko chỉ đẩy lại lớp nhỏ.
FROM eclipse-temurin:21.0.5_11-jre-alpine
RUN addgroup -S -g 1000 app && adduser -S -u 1000 -G app app
WORKDIR /app
COPY --chown=app:app target/layers/dependencies/ ./
COPY --chown=app:app target/layers/spring-boot-loader/ ./
COPY --chown=app:app target/layers/snapshot-dependencies/ ./
COPY --chown=app:app target/layers/application/ ./
USER 1000:1000
EXPOSE 8080 8081
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

### 7.1. Node.js

```dockerfile
# dist/ và node_modules (đã prune dev) được tạo ở stage Build của pipeline (mục 8).
# Token GitHub Packages chỉ có ở bước npm ci, không vào image.
FROM node:24.11.1-alpine

WORKDIR /app
COPY --chown=node:node package.json package-lock.json ./
COPY --chown=node:node node_modules ./node_modules
COPY --chown=node:node dist ./dist

USER 1000:1000
EXPOSE 8080 8081
ENTRYPOINT ["node", "dist/main.js"]
```

- Image `node` có sẵn user `node` UID 1000, khớp `securityContext` ở 5.6.
- Không chạy bằng `npm start` (npm không chuyển SIGTERM đúng cách); gọi `node` trực tiếp.
- Không `COPY .npmrc` có token. Không truyền `NODE_AUTH_TOKEN` qua build arg Kaniko (mục 4.3).
- Service cần ghi file (workspace của agent CLI) mount `emptyDir` hoặc PVC riêng, giữ `readOnlyRootFilesystem: true`.

### 7.2. Quy tắc chung

- Ghim version base image đến patch (`21.0.5_11-jre-alpine`, `24.11.1-alpine`). Không dùng tag trôi như `21-jre-alpine` mà không có kế hoạch cập nhật.
- Không cài thêm công cụ (curl, bash) vào image chạy. Probe dùng `httpGet`, không cần curl.
- `ENTRYPOINT` dạng mảng (exec form) để Java nhận được SIGTERM và tắt êm.
- Tuỳ chọn JVM (`JAVA_TOOL_OPTIONS`) và Node (`NODE_OPTIONS`) đặt trong Deployment, không đặt cứng trong Dockerfile.
- Không `COPY` file `.env`, cấu hình hay secret vào image.

---

## 8. Pipeline Jenkins

Mọi service backend dùng **một** pipeline: Jenkins Shared Library `devtool` (repo `jenkins-build`, service dùng nhánh `v1`). `Jenkinsfile` của service là toàn bộ:

```groovy
@Library('devtool') _
beServicePipeline(service: 'trade-bot-mcrs')
```

| Tham số | Mặc định |
|---|---|
| `service` | bắt buộc |
| `namespace` | `dev-tool-application` |
| `ingressHost` | host API chung khai trong thư viện |
| `replicas` | `1` |
| `image` | image của team cộng tên service |
| `rolloutTimeout` | `300s` |

Stack tự nhận: có `pom.xml` là Java, có `package.json` là Node.js; có cả hai hoặc không có file nào thì dừng.

Cần thay đổi cách build thì sửa thư viện, không viết thêm stage trong repo service. Muốn thử: tạo nhánh trong `jenkins-build`, trỏ một service vào bằng `@Library('devtool@<nhánh>')`, chạy ổn mới gộp vào `v1`.

### 8.1. Các stage

| # | Stage | Việc làm | Đỏ khi |
|---|---|---|---|
| 1 | `Checkout` | Clone nông một commit, dọn file của lần trước | Không lấy được mã |
| 2 | `Build` | Java: `./mvnw clean package -Dmaven.test.skip=true`, chép thành `target/app.jar` rồi tách lớp. Node.js: `npm ci` (token GitHub Packages từ credential Jenkins), `npm run build`, `npm prune --omit=dev` | Build lỗi; Java không ra đúng một jar |
| 3 | `Image` | Kaniko, tag `<sha7>-<số build>` | Build hoặc push image lỗi |
| 4 | `Check secret` | Mục 4.6 | Thiếu Secret hoặc thiếu key |
| 5 | `Deploy` | Render ConfigMap (3.4) và `deployment.yaml`, `kubectl apply --server-side --force-conflicts`, chờ `rollout status` | Dry-run trên server bị từ chối (`APPLY_REJECTED`, cụm chưa đổi); apply hỏng hoặc pod không sẵn sàng trong `rolloutTimeout`, khi đó pipeline rollback |

**Pipeline không chạy test, lint hay `arch:check`** (quyết định của chủ dự án ngày 2026-12-23). Người sửa code PHẢI chạy trên máy trước khi đẩy và ghi kết quả vào PR: Java `mvn test`; Node.js `npm run lint && npm run typecheck && npm test && npm run arch:check`.

Rollback trả lại ConfigMap đang chạy trước đó, chạy `rollout undo` rồi chờ bản cũ sẵn sàng (`ROLLBACK_SUCCEEDED` / `ROLLBACK_FAILED`). Service, Ingress, ServiceMonitor và Secret **không** được khôi phục. Sửa nguyên nhân rồi chạy lại.

Mỗi stage có thời hạn (10, 20, 35, 5, 30 phút) vì chỉ có một executor. `rolloutTimeout` phải dài hơn hạn của `startupProbe`.

### 8.2. Tag image

- Tag là `<7 ký tự đầu của commit>-<số build>`, thư viện tự đặt.
- Không push hay deploy tag `latest`.
- Tag ghi trong label `app.kubernetes.io/version` để nhìn pod là biết đang chạy commit nào.

### 8.3. Biến thay trong `deployment.yaml`

Pipeline chỉ thay đúng các biến: `SERVICE_NAME`, `NAMESPACE`, `DOCKER_REGISTRY`, `IMAGE_NAME`, `IMAGE_TAG`, `INGRESS_HOST`, `REPLICAS`, `CONFIG_CHECKSUM`. Biến shell khác (ví dụ `$JAVA_HOME` trong initContainer) được giữ nguyên. Còn sót `${TÊN_BIẾN}` dạng viết hoa thì pipeline dừng (`UNRESOLVED_TEMPLATE_VARIABLE`).

### 8.4. Quy tắc khác

- Script trong thư viện bắt đầu bằng `set -euo pipefail` và có test trong repo `jenkins-build`.
- Không bao giờ in Secret. Log dạng `EVENT key=value` giống ứng dụng, không emoji.
- Kubeconfig của Jenkins dùng ServiceAccount chỉ có quyền trong namespace `dev-tool-application` (Role + RoleBinding), không phải `cluster-admin`. Service mới PHẢI được khai trong Role này (`server-install`) trước lần deploy đầu.

---

## 9. Ánh xạ biến môi trường sang Spring

`application.yml` của service là nơi **duy nhất** nối biến môi trường với property:

```yaml
server:
  port: ${SERVER_PORT:8080}
  shutdown: graceful
  servlet:
    context-path: ${CONTEXT_PATH}

management:
  server:
    port: ${MANAGEMENT_PORT:8081}
  endpoints.web.exposure.include: health,info,prometheus
  endpoint.health.probes.enabled: true
  endpoint.health.show-details: never

spring:
  application.name: ${APP_NAME}
  lifecycle.timeout-per-shutdown-phase: 30s
  jackson.time-zone: ${TIME_ZONE:UTC}
  data:
    mongodb:
      uri: ${MONGODB_URI}                    # bắt buộc, từ Secret
      database: ${MONGODB_DB}
    web.pageable:
      default-page-size: ${PAGE_SIZE:10}
      max-page-size: ${MAX_PAGE_SIZE:100}
  security.oauth2.resourceserver.jwt:
    issuer-uri: ${OAUTH2_ISSUER_URI}
    audiences: ${OAUTH2_AUDIENCE}

springdoc:
  swagger-ui.enabled: ${SWAGGER_ENABLED:false}
  api-docs.enabled: ${SWAGGER_ENABLED:false}

devtool:
  web.security:
    public-routes: ${PUBLIC_ROUTES:/v1/public/**}
    cors-allowed-origins: ${CORS_ALLOWED_ORIGINS}
  openapi:
    title: ${OPENAPI_TITLE}
    description: ${OPENAPI_DESCRIPTION}
    version: ${OPENAPI_VERSION}

logging.level:
  vn.devtool.core: ${LOG_CORE_LEVEL:INFO}
  com.lamld: ${LOG_LEVEL:INFO}

trade-bot:
  binance.usdm.base-url: ${BINANCE_USDM_BASE_URL}
```

Quy tắc:
- Biến **bắt buộc** viết `${VAR}`, không có giá trị mặc định. Thiếu thì service dừng ngay lúc khởi động và báo rõ thiếu biến nào.
- Giá trị mặc định chỉ dùng cho tham số an toàn (kích thước trang, mức log). Không bao giờ dùng cho URL, user hay mật khẩu.
- `management.endpoint.health.show-details: never`. Chi tiết health chỉ xem trong cụm khi cần debug.
- Không đặt `spring.data.web.pageable.sort-parameter`, không bật `one-indexed-parameters` (`page` đánh số từ 0, `rules/be-code-structure-rules.md` mục 9).
- Node.js không có file tương đương: composition root đọc đúng các biến ở 3.6 qua schema Zod của core (`rules/backend-nodejs-coding-rules.md`, mục 9.5).

---

## 10. Áp dụng cho trade-bot-mcrs

Đã chuyển sang `specs/trade-bot-mcrs-migration.md` (mục 5). Cách nạp CA của Elasticsearch dùng chung cho mọi service: mục 10.3 cũ nay ở `specs/trade-bot-mcrs-migration.md` mục 5.3.

---

## 11. Checklist review

**Cấu hình và secret**
- [ ] `config.env` không có giá trị bí mật; không có biến thừa; tên biến đúng bảng 3.6 (Java: khớp `application.yml`)
- [ ] Biến bắt buộc trong `application.yml` không có giá trị mặc định
- [ ] Khoá riêng của service nằm trong `<service>-secret`; `secret.keys` liệt kê đủ key
- [ ] Không mount Secret của service khác; `keycloak-secret` chỉ lấy đúng key client secret của mình
- [ ] Repo service không chứa giá trị secret (chỉ `secret.keys` và file mẫu rỗng); giá trị thật nằm ở `server-install/clusters/<cụm>/secrets/`
- [ ] `MONGODB_DB` tách theo service

**Manifest**
- [ ] Cổng `8080` cho API, `8081` cho actuator; actuator không có trong Ingress
- [ ] Có đủ startup, readiness, liveness đúng endpoint
- [ ] `requests.memory = limits.memory`; dùng `MaxRAMPercentage`
- [ ] RollingUpdate `maxUnavailable: 0`; có annotation `checksum/config`; có PDB nếu `replicas ≥ 2`
- [ ] Pod chạy non-root, `readOnlyRootFilesystem`, bỏ capability, không mount service account token
- [ ] Service kiểu `ClusterIP`; Ingress dùng `ingressClassName`, host lấy từ biến

**Image và pipeline**
- [ ] Base image ghim version; user không phải root; `ENTRYPOINT` dạng mảng (Node.js gọi `node` trực tiếp, image không chứa token npm)
- [ ] Tag image theo commit, không `latest`
- [ ] `Jenkinsfile` chỉ gọi `beServicePipeline`; không có script deploy riêng trong repo service
- [ ] Đã chạy test trên máy và ghi kết quả vào PR (pipeline không chạy test, mục 8.1)
