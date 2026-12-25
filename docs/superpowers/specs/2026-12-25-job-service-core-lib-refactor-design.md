# job-service: chuyển sang core-lib Node.js và theo chuẩn team

Ngày: 2026-12-25. Trạng thái: chờ duyệt.

## 1. Ý định

job-service tự viết xác thực, log, lỗi, envelope, cấu hình và dùng Mongoose. Đích: chạy trên `develop-tool-nodejs-core-lib` và đúng `docs/standards/rules/` như các service khác, không còn hạ tầng riêng để bảo trì. (Phần "vì sao" là cách tôi hiểu.)

Người yêu cầu đã chốt:
- Refactor toàn bộ, làm **một lần**.
- **Theo chuẩn 100%.** Chỗ nào phá hợp đồng cũ thì sửa bên đang dùng.

## 2. Mục tiêu, không làm, chống mục tiêu

**Mục tiêu:** đúng cấu trúc và checklist mục 14.3 của rule Node, rule Keycloak, rule Deploy; không còn Mongoose, axios, `shared/`, `config/` gốc; `lint`, `typecheck`, `test`, `build`, `arch:check` pass.

**Không làm:** thêm tính năng; sửa hạn chế không thuộc chuẩn (run kẹt `RUNNING` khi pod chết, chạy nhiều replica).

**Chống mục tiêu:** job định kỳ ngừng chạy hoặc chạy hai lần sau deploy; secret không giải mã được; mất cấu hình job hay lịch sử chạy; không quay lại được bản cũ.

## 3. Các cách đã cân nhắc

| Cách | Được | Mất |
|---|---|---|
| 1. Theo pha, mỗi pha deploy được | Bước nhỏ, rollback dễ. Tôi đề xuất cách này | Code nối tạm, lâu hơn |
| **2. Một lần: một đợt, một lần deploy (đã chọn)** | Không code tạm, bên gọi sửa một lần | PR rất lớn; rollback tất cả hoặc không |
| 3. Bỏ Mongoose trên Express cũ trước, core sau | Thay đổi hợp đồng dồn về cuối | Phần log/lỗi chuyển rồi lại xóa |

## 4. Xóa module `quant-backtest`

Không port sang chuẩn mà **xóa**: `/v1/quant-backtest`, `/internal/v1`, client Quant, deletion reservation, dataset job, logic `quant-backtest-run-*` trong job-config, biến môi trường liên quan. Đây là quyết định đã chốt ngày 2026-12-04 (`specs/tradebot/job-service.md` mục 2), điều kiện là giao diện đã gỡ trước; `dev-tool-web` hiện không còn feature `quant-backtest`, và spec ghi service quant đã bị gỡ. Người yêu cầu đã chốt ngày 2026-12-25: bỏ `/v1/quant-backtest` và `/internal/v1` trong đợt này. Collection `quant_*` để nguyên trong DB, không drop.

## 5. Giữ lại và thay đổi

Giữ (nghiệp vụ, không phải hợp đồng trái chuẩn):
- Endpoint `/v1/admin/{job-configs,secrets,service-targets}` và role `JOB_VIEWER/OPERATOR/ADMIN` (đã đúng chuẩn).
- Tên collection; cấu hình job, service target, secret; lịch Agenda (tên job, `data`, index `agenda_manual_run_id_unique`), resync khi khởi động, `APP_MODE`.
- Gọi target: thứ tự ghép header, header job-context, retry, timeout, cắt response, che header nhạy cảm.
- Publish tiến độ lên Redis `trade-bot:realtime:progress`; Redis hỏng không làm hỏng job.
- Định dạng mã hóa secret `v1.` (AES-256-GCM).

Đổi theo chuẩn:

| Chỗ | Hiện tại | Mới |
|---|---|---|
| `data` một bản ghi | `{jobConfig}`, `{serviceTarget}`, `{authTypes}`, `{options}` | chính DTO / mảng |
| Phân trang | `pageNumber,pageSize`, size và sort riêng từng nơi | `PageResponse`, size 10, max 100, `sort=createdAt,desc` có whitelist |
| Tạo mới | 201 | 200; xóa secret/service vẫn 204 |
| Mã lỗi | chuỗi tự do | chung: `COMMON_4xx/5xx`; riêng: `JOB_NN` trong `common/error/JobServiceErrorCode.ts` |
| `data` của lỗi | zod issues, `SERVICE_IN_USE {count,jobCodes}` | lỗi validate: `data.errors`; lỗi khác không có `data`, thông tin đưa vào `errorMessage` |
| Secret thiếu/trùng | 500 | 404 / 409 |
| Secret trong response | trả ciphertext | `"***"`; update gửi `"***"` nghĩa là giữ giá trị cũ |
| Idempotency | trong RAM, cache cả lỗi | collection `job_idempotency`, unique index + TTL, chỉ lưu 2xx |
| Audit | `createdAt, updatedAt, createdBy{userId,username}` | `created_at, updated_at, created_by, updated_by` (chuỗi userId) |
| Cổng, probe | 31031, `/health` | 8080 API, 8081 `/actuator/health/*` |
| Biến môi trường | `PORT, BASE_PATH, MONGODB_DATABASE, ...` | tên chuẩn; bỏ tên cũ; `LOG_LEVEL` chữ thường |
| CORS | mọi origin | `https://devtool.169.58.153.62.nip.io` |
| Swagger | công khai | chỉ khi development |
| Thiếu Mongo | chạy tiếp, tắt tính năng | không khởi động |
| Token tĩnh, `API_TOKEN` | từ chối riêng | bỏ |
| Target GET/HEAD có body | gửi body | không gửi (`fetch` không cho) |
| Redirect | URL job follow | chỉ follow khi request không mang credential |

## 6. Core-lib phải phát hành trước

Chuẩn bắt buộc gọi HTTP qua `createApiClient`, nhưng core hiện không làm được việc của job-service. Sửa core, phát hành version mới, rồi job-service mới bắt đầu phần gọi ra:
1. Chế độ `NONE` cho phép người gọi đặt `Authorization` (hiện bị xóa).
2. Có tùy chọn trả `HttpResult` cho 3xx/4xx/5xx thay vì ném, để lưu status và body vào run.
3. CORS cho phép header `Idempotency-Key` (web chưa gửi header này, nhưng job action bắt buộc có).

Token cho `SECRET_REF` loại Keycloak dùng `KeycloakTokenService` của core; chỉ hỗ trợ `access_token`. `LOG_HTTP_BODY=false` vì body có secret.

## 7. Bên phải sửa theo

| Repo | Việc |
|---|---|
| `develop-tool-nodejs-core-lib` | mục 6 |
| `dev-tool-web` | `service-targets-api`, `secrets-api`: `data` không còn bọc `{serviceTarget}`/`{options}`; rà các màn dùng mã lỗi và phân trang (đã đọc được cả hai dạng) |
| `server-install` | thêm `JOB_SECRET_ENCRYPTION_KEY` vào `job-service-secret`; cấp Jenkins quyền đọc secret này; gỡ secret và ingress của quant-backtest |
| `dev-tool-project` | cập nhật con trỏ submodule, spec/memory liên quan |

Đã tìm trong `trade-bot-mcrs`, `ai-agent-mcrs`, `tool-mcrs`, `novel-translate-service`, `mcp-platform`: không thấy chỗ nào gọi API job-service. Các job trong DB gọi sang service khác không đổi hợp đồng.

## 8. Chuyển đổi và rollback

Làm trong một khung bảo trì ngắn:
1. Dừng job-service (scale 0).
2. `mongodump` database `job-service`.
3. Chạy script chuyển đổi (chạy lại được, có chế độ chỉ báo cáo):
   - Mã hóa lại secret bằng khóa thật. Hiện `cicd/k8s` không khai `SECRET_ENCRYPTION_KEY` và code khi thiếu **im lặng dùng khóa cố định `0x07 × 32`**; script nhận diện secret đang dùng khóa nào. (Chưa kiểm được trên cluster.)
   - Đổi field audit sang tên mới, tạo index mới theo `created_at`, xóa index cũ theo `createdAt`.
   - Job nhúng credential Keycloak (`auth.type = KEYCLOAK_CLIENT_CREDENTIALS`): chuyển thành Secret mã hóa dùng chung theo credential, đổi job sang `SECRET_REF`, giữ nguyên trạng thái bật/tắt. Không chuyển được thì tắt và báo cáo.
   - Báo cáo và tắt job `quant-*`, job còn auth kiểu cũ (`BASIC`, `API_KEY`), secret có `tokenField` khác `access_token`.
4. Deploy job-service mới cùng `dev-tool-web`.
5. Kiểm: probe UP; web mở được màn service; chạy tay một job; một job định kỳ (`tradebot-tick`) chạy đúng một lần; log vào `logs-job-service-default`.

Lịch rơi vào lúc dừng bị bỏ qua, không chạy bù.

**Rollback:** restore dump, deploy lại commit cũ của job-service và web. `rollout undo` một mình không đủ vì dữ liệu, ConfigMap và cổng đều đổi. Run phát sinh sau khi mở lại sẽ mất nếu restore.

## 9. Lưu ý khi bỏ Mongoose

- Schema đang tự áp default, `trim`, cast; mapper phải làm đúng, kể cả document cũ thiếu field. Mongoose không lưu object rỗng, nên `headers`/`body` có thể vắng.
- Index đang tự tạo. Phải khai trong code, sẵn sàng trước readiness, giữ đúng key/option của index sẵn có (unique trên `code` của job_configs, service_targets, secrets; các index truy vấn của job_runs và audit log, lấy từ `getIndexes()` của DB hiện tại).
- `__v` bỏ qua.

## 10. Quyết định kỹ thuật (tôi chọn)

- Module: `job-config` (config, audit), `job-run` (run, thực thi, lịch), `secret`, `service-target`. Gọi nhau qua port, không dùng repository của nhau.
- Agenda, Redis nằm sau port trong `integrations/`.
- Cấu hình deploy theo `novel-reader-service`: `.npmrc` GitHub Packages, `elastic-ca` + `NODE_EXTRA_CA_CERTS`, image non-root, tag theo commit.
- Readiness kiểm Mongo; `APP_MODE=worker` vẫn mở management port. Shutdown qua `onShutdown`.
- Xóa `scripts/seed_agent_jobs.mjs` (ghi `clientSecret` dạng rõ) và `migrateFromAiAgentSdk.ts` (đã dùng xong).

## 11. Test, điều kiện xong, thứ tự

- Trước khi sửa: test hành vi giữ lại (mục 5) trên **MongoDB thật**: gọi target, retry, lịch Agenda, giải mã secret, đọc document do Mongoose ghi.
- Mỗi endpoint có ca 401/403/2xx.
- Script chuyển đổi được thử trên bản sao dump và thử restore.
- Pipeline không chạy test: kết quả phải có trong PR.
- Thứ tự: core-lib phát hành → job-service và web song song → server-install → khung bảo trì.
- Cần token GitHub Packages `read:packages`, Node 24, quyền push các repo ở mục 7.

## 12. Người làm tự quyết

Chia file và tên class trong mỗi tầng; công cụ chạy Mongo cho test; cấu hình ESLint, dependency-cruiser; cách bật security header (core chưa có thì giữ `helmet`); tên nhánh theo CLAUDE.md của từng repo.
