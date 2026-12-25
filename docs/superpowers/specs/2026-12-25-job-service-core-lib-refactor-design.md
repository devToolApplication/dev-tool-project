# job-service: chuyển sang core-lib Node.js và refactor theo chuẩn

Ngày: 2026-12-25. Trạng thái: chờ duyệt.

## 1. Ý định

job-service đang tự viết xác thực, log, lỗi, envelope, cấu hình và dùng Mongoose. Đích: chạy trên `develop-tool-nodejs-core-lib` như các service khác (`novel-reader-service` là mẫu) và đúng `docs/standards/rules/backend-nodejs-coding-rules.md`, để không phải tự bảo trì hạ tầng riêng. (Phần "vì sao" là cách tôi hiểu, chưa phải lời người yêu cầu.)

Người yêu cầu đã chốt: refactor toàn bộ theo chuẩn (core-lib, cấu trúc `api/application/domain/infrastructure`, bỏ Mongoose), làm **một lần**.

## 2. Mục tiêu, không làm, chống mục tiêu

**Mục tiêu**
- HTTP, bảo mật, log, lỗi, envelope, cấu hình, Mongo, management port dùng core; bỏ code hạ tầng tự viết tương ứng.
- Cấu trúc đúng mục 2 của rule; không còn `shared/`, `config/` gốc, Mongoose, axios.
- `lint`, `typecheck`, `test`, `build`, `arch:check` pass; checklist mục 14.3 được đối chiếu, ngoại lệ ghi ở mục 8 của tài liệu này.

**Không làm**
- Không đổi đường dẫn API (kể cả `/internal/v1`, dù chuẩn là `/v1/internal`), không đổi role `JOB_*`, không thay kiểm `azp` bằng role `JOB_SERVICE`.
- Không đổi tên collection, tên field, không migrate sang `created_at`.
- Không thêm tính năng; không sửa các hạn chế có sẵn (run kẹt `RUNNING` khi pod chết, idempotency của job-config nằm trong RAM, 1 replica).
- Không sửa web.

**Chống mục tiêu** (xảy ra là thất bại dù code đẹp): job định kỳ ngừng chạy hoặc chạy hai lần sau deploy; secret cũ không giải mã được; job cũ đọc ra khác giá trị trước đây; không rollback được.

## 3. Các cách đã cân nhắc

| Cách | Được | Mất |
|---|---|---|
| 1. Theo pha, mỗi pha deploy được (nền core → từng module → dọn) | Mỗi bước nhỏ, rollback dễ | Có code nối tạm; lâu hơn. Tôi đề xuất cách này |
| **2. Một lần: một nhánh, một lần deploy (đã chọn)** | Không có code tạm | PR rất lớn, khó review; rollback tất cả hoặc không |
| 3. Refactor và bỏ Mongoose trên Express hiện tại trước, core sau | Thay đổi lỗi/envelope dồn về cuối | Core đến muộn; phần log/lỗi bị chuyển rồi lại xóa |

Bù cho rủi ro của cách 2: viết test hành vi hiện tại trước khi sửa, chạy bước chuẩn bị riêng (mục 6) và giữ đường rollback (mục 7).

## 4. Hiện trạng cần giữ

Đường dẫn (sau context path `/job-service`):

| Nhóm | Endpoint | Ai gọi được |
|---|---|---|
| `/v1/admin/job-configs` | auth-types, list, CRUD, `:code/actions/enable\|disable\|run`, `:code/runs` | `CAN_READ` / `CAN_OPERATE` / `CAN_WRITE_CONFIG` như `permissions.ts` |
| `/v1/admin/secrets` | options, list, CRUD | như trên |
| `/v1/admin/service-targets` | list, options, CRUD, `:code/actions/check` | như trên |
| `/v1/quant-backtest` | dataset-jobs (tạo, xem), strategies (list, config, validate) | token `aud=job-service`, `azp=develop_tool_web` |
| `/internal/v1` | quant-datasets references, deletion reservation + release | `azp=quant-backtest-service` |

Hành vi phải giữ:
- Status code (kể cả 201, 204), hình dạng `data` của từng endpoint, size mặc định từng danh sách.
- `Idempotency-Key` cho create/enable/disable/run và dataset-jobs. Bản ghi idempotency cũ trong `quant_dataset_job_idempotency` lưu nguyên envelope ở `responseBody`; bản mới phải replay được từ đó.
- Lịch Agenda: collection `agenda_jobs`, tên job, `data` (`configId`, `triggerType`, `runId`), unique index run thủ công, resync khi khởi động, `APP_MODE=api|worker|all`.
- Gọi target: thứ tự ghép header, header job-context, retry, timeout, cắt response, che header nhạy cảm, không follow redirect với SERVICE target. URL job hiện follow redirect: giữ nguyên.
- Publish tiến độ lên Redis `trade-bot:realtime:progress`; Redis hỏng không làm hỏng job.
- Run ID xác định cho `quant-backtest-run-*`, quyền sở hữu theo `sub`.
- Transaction của deletion reservation, kể cả nhánh chạy không transaction khi Mongo không phải replica set.
- Định dạng mã hóa secret `v1.<iv>.<cipher+tag>` (AES-256-GCM).

Bẫy khi bỏ Mongoose:
- **Default và cast** đang do schema làm (`timezone`, `timeout`, `retry`, `maxRunningInstances`, `trim`, ...). Mapper `toDomain`/`from` phải làm đúng như vậy cho cả dữ liệu cũ thiếu field.
- Mongoose mặc định **không lưu object rỗng** (trừ `service_targets`); response hiện vì thế có thể thiếu `headers`/`body`.
- `createdAt`/`updatedAt` tự ghi: repository phải ghi tay. Dữ liệu cũ có `__v`: bỏ qua.
- **Index** đang được tự tạo. Phải tạo trong code trước khi ready, đúng key và option để không xung đột index sẵn có:

| Collection | Index |
|---|---|
| job_configs | `code` unique; `enabled`; `deletedAt`; `{enabled,deletedAt}`; `name`; `{updatedAt:-1}`; `{auth.type,deletedAt}` |
| job_runs | `jobConfigId`; `runId`; `code`; `status`; `traceId`; `{code,createdAt:-1}`; `{jobConfigId,createdAt:-1}`; `{status,createdAt:-1}`; `{triggerType,startedAt:-1}` |
| job_config_audit_logs | `jobCode`; `action`; `{jobCode,createdAt:-1}`; `{action,createdAt:-1}` |
| service_targets | `code` unique; `enabled` |
| secrets | `code` unique |
| quant_dataset_deletion_reservations | `reservationId` unique; `datasetVersion`; `tombstoneExpiresAt` TTL 0; `activeKey` unique sparse |
| quant_dataset_access_locks | `datasetVersion` unique |
| quant_dataset_job_runs | `jobRunId` unique; `ownerSubject`; `status`; `{ownerSubject,jobRunId}`; `{input.baseDatasetVersion,status}` |
| quant_dataset_job_idempotency | `expiresAt` TTL 0; `{ownerSubject,route,idempotencyKey}` unique |

## 5. Thay đổi hành vi có chủ đích

Client nhìn thấy được. Web chỉ đọc `errorCode`/`errorMessage` và đọc được cả hai dạng phân trang.

1. Lỗi trả envelope chuẩn thay cho `application/problem+json`; mất `type,title,detail,instance,correlationId,fieldErrors`.
2. Mã lỗi **nghiệp vụ** giữ nguyên chuỗi (`SERVICE_NOT_FOUND`, `DATASET_DELETION_IN_PROGRESS`, ... khai trong `common/error/JobServiceErrorCode.ts`), không đổi sang `JOB_NN`. Mã **chung** (`BAD_REQUEST`, `UNAUTHORIZED`, `AUTHENTICATION_REQUIRED`, `NOT_FOUND`, `CONFLICT`, `LEGACY_STATIC_TOKEN_REJECTED`) thành `COMMON_4xx`. Header token tĩnh không còn được xét riêng.
3. Lỗi `SERVICE_IN_USE` không còn `data {count, jobCodes}` (core không gắn data cho Conflict); danh sách job đưa vào `errorMessage`. Lỗi downstream Quant tương tự.
4. Lỗi 500 không còn lộ message nội bộ.
5. Metadata phân trang thành `{totalPages,totalElements,size,currentPage}`.
6. Envelope thành công bỏ `errorCode: null`, `errorMessage: null`.
7. `/health` bị bỏ; probe ở cổng 8081 `/actuator/health/*`. `/openapi.json`, `/docs`, `/swagger-ui` không còn ở production.
8. CORS từ mở cho mọi origin sang danh sách: `https://devtool.169.58.153.62.nip.io`.
9. Thiếu Mongo thì **không khởi động** (hiện chạy tiếp, tắt tính năng ngầm).
10. API secret không trả `data` mã hóa nữa (hiện `maskSecretData` không che gì). Giá trị che là `"***"`; gửi lại `"***"` khi update nghĩa là giữ giá trị cũ, cho cả hai loại secret.
11. Bỏ tập tham chiếu dataset trong RAM của `DeletionReservationService`: nó không bao giờ xóa mã config, làm dataset bị coi là đang dùng tới khi restart. Kiểm tra bằng DB giữ nguyên.

## 6. Bước chuẩn bị, trước lần deploy lớn

**Khóa mã hóa secret.** `cicd/k8s` của job-service không khai `SECRET_ENCRYPTION_KEY`; thiếu biến này code hiện **im lặng dùng khóa cố định `0x07 × 32`** (`modules/secrets/crypto.ts`). Chưa kiểm được trên cluster (khóa có thể nằm trong `keycloak-secret`).

- Bản mới bắt buộc có khóa, thiếu thì không khởi động.
- Script `scripts/checkSecrets` đọc mọi secret và báo: giải mã được bằng khóa cấu hình, chỉ giải mã được bằng khóa cố định, hay hỏng; và `tokenField` khác `access_token`.
- Nếu đang dùng khóa cố định: đặt khóa thật vào **bản đang chạy** (thêm vào Deployment hiện tại), mã hóa lại, xác nhận job chạy, rồi mới làm lần deploy lớn. Nhờ vậy bản cũ vẫn đọc được khi rollback.

## 7. Triển khai và rollback

- Cổng API giữ **31031** (`SERVER_PORT=31031`), thêm `MANAGEMENT_PORT=8081`; Service, Ingress và người gọi không đổi.
- `config.env` thêm tên biến của core: `APP_NAME, CONTEXT_PATH, SERVER_PORT, MANAGEMENT_PORT, OAUTH2_ISSUER_URI, OAUTH2_AUDIENCE=job-service, OAUTH2_FORWARDED_IDENTITY=false, CORS_ALLOWED_ORIGINS, MONGODB_DB=job-service, HTTP_BODY_LIMIT=10mb, OPENAPI_*, LOG_ELASTIC_URL`. Biến riêng của service (`JOB_*`, `SCHEDULER_ENABLED`, `APP_MODE`, ...) giữ tên.
- **Giữ các tên cũ trong `config.env` một bản phát hành** (`PORT, BASE_PATH, MONGODB_DATABASE, LOG_ELASTIC_BASE_URL`, ...): `rollout undo` không hoàn lại ConfigMap.
- Elasticsearch: core không bỏ kiểm TLS; mount `elastic-ca` và `NODE_EXTRA_CA_CERTS` như novel-reader.
- Kiểm `keycloak-secret` (đang `envFrom`) không đè `OAUTH2_*` bằng giá trị khác.
- Dockerfile: `node dist/main.js`, user non-root, tag theo commit. `.npmrc` trỏ GitHub Packages; `npm ci` lấy token từ pipeline như novel-reader.
- Deploy có `rollout status`, hỏng thì `rollout undo`. Dữ liệu và index không đổi định dạng nên bản cũ chạy lại được.
- Sau deploy kiểm: probe UP; web đăng nhập xem được danh sách job; chạy tay một job; một job định kỳ chạy đúng một lần; một job dùng `SECRET_REF` thành công; log vào `logs-job-service-default`.

## 8. Quyết định kỹ thuật

Các mục này là lựa chọn của tôi.

- Core cùng một version cho mọi gói; ưu tiên 1.4.0. Cần `core-starter`, `core-security`, `core-web`, `core-common`, `core-logging`, `core-mongo`, `core-client`.
- **Gọi HTTP tới target của job, service check và Quant không dùng `createApiClient`** (ngoại lệ mục 9.7): client của core xóa header `Authorization` do người gọi đặt và ném lỗi khi 4xx/5xx, mất body cần lưu vào run. Dùng `fetch` native trong `integrations/`, có timeout và giới hạn kích thước response (16 MiB). Không sửa core-lib trong việc này.
- Lấy token Keycloak dùng `KeycloakTokenService` của core; `baseUrl`+`realm` ghép thành token URI; chỉ hỗ trợ `access_token` (script mục 6 xác nhận dữ liệu).
- Thư viện Agenda, Redis nằm sau port trong `integrations/`.
- Module: `job-config` (config, audit), `job-run` (run, thực thi, lịch), `secret`, `service-target`, `quant-backtest`. Module gọi nhau qua port, không dùng repository của nhau.
- Người thực hiện thao tác và chủ sở hữu quant phải ra đúng `sub` như hiện nay. Core lấy `userId` theo thứ tự `userId, user_id, sub`: kiểm một token thật của `develop_tool_web`; nếu có claim `userId` khác `sub` thì phải xử lý trước khi deploy.
- `QUANT_URL` không còn default `127.0.0.1:8000`; chưa cấu hình thì route quant trả `QUANT_DOWNSTREAM_UNAVAILABLE` (503), service vẫn chạy. Hiện `config.env` không có biến này.
- Readiness kiểm Mongo; Redis không nằm trong readiness. `APP_MODE=worker` vẫn mở management port.
- Shutdown qua `onShutdown`: dừng Agenda, đóng Redis, đóng Mongo; không `process.exit(0)` giữa chừng.
- Repository bỏ fallback in-memory; test dùng repository giả.
- `scripts/migrateFromAiAgentSdk.ts` và `seed_agent_jobs.mjs`: giữ nếu chạy được sau khi đổi tên biến, không refactor.

## 9. Test và điều kiện xong

- **Trước khi sửa code:** test HTTP cho mọi endpoint ở mục 4 (status, `data`, quyền) và test repository trên **MongoDB thật** (default, field thiếu, index, unique). 20 file test hiện có là điểm xuất phát, phần lớn dùng giả lập.
- Mỗi endpoint có ca 401/403/2xx bằng `core-security/testing`.
- Test dữ liệu tương thích: đọc document do Mongoose ghi; replay idempotency cũ; giải mã secret cũ; job Agenda cũ vẫn chạy.
- Pipeline `beServicePipeline` không chạy test: kết quả `lint/typecheck/test/build/arch:check` phải có trong PR.
- Cần token GitHub Packages `read:packages` và Node 24 để cài và chạy test.

## 10. Người làm tự quyết

Cách chia file và tên class trong mỗi tầng; công cụ chạy Mongo cho test; cách bật security header (nếu core chưa có thì giữ `helmet`); cấu hình ESLint và dependency-cruiser; thứ tự viết trong nhánh. Nhánh và quyền push ở repo job-service: hỏi khi bắt đầu (CLAUDE.md quy định `feature/yyyymmdd_<tên>`).
