# Thiết kế: Danh mục service cho job-service

- Ngày: 2026-12-14
- Trạng thái: **chờ duyệt** (người dùng đã duyệt phần danh mục; 2026-12-14 yêu cầu thêm: làm lại role theo rule Keycloak, đã đưa vào mục 7)
- Repo chạm tới: `services/job-service` (backend), `web/dev-tool-web` (giao diện), `infra/server-install` (role, group, client Keycloak và secret của job-service).
- Bối cảnh: đây là bước 1 trong chuỗi tối ưu job-service (xem mục 9). Bước 2 (chuyển sang core lib Node 1.0.0, gỡ `quant-backtest`, gọn luồng chạy) và bước 3 (màn job, lịch sử chạy trên web) làm sau, mỗi bước một thiết kế riêng.

## 1. Ý định

Mỗi job hiện phải tự khai báo URL đầy đủ, header, auth, timeout (khoảng 20 trường). Cùng một service (ví dụ `trade-bot-mcrs`) bị lặp địa chỉ và secret ở từng job. Người cấu hình dễ gõ sai URL nội bộ, chọn sai secret, và đổi địa chỉ service phải sửa từng job.

Mục tiêu: **đăng ký service đích một lần trong DB, job chỉ chọn service rồi điền phần riêng** (path, method, body, lịch). Thêm hoặc đổi service làm trên giao diện, không cần deploy.

## 2. Mục tiêu, không mục tiêu, điều không được xảy ra

**Mục tiêu**
- Danh mục service lưu trong MongoDB, có CRUD qua API admin và màn quản lý trên web.
- Job có kiểu đích mới `SERVICE`; khi chạy ghép base URL của service với path của job và lấy auth từ service.
- Kiểm tra kết nối một service ngay từ giao diện.
- Chặn xóa service đang có job dùng.
- Làm lại phân quyền của job-service theo `docs/standards/rules/be-keycloak-authorization-rules.md`: role `JOB_*`, một class `Permissions`, fail-closed, có client và group Keycloak dạng code (mục 7).

**Không mục tiêu (bước này)**
- Chuyển job-service sang core lib, gỡ `quant-backtest`, viết lại luồng chạy: bước 2. (Phân quyền Keycloak **không** nằm trong bước 2 nữa, làm ngay ở bước này.)
- Màn tạo/sửa job và lịch sử chạy trên web: bước 3. Bước này backend đã hỗ trợ kiểu `SERVICE`, nhưng web chỉ có màn danh mục service.
- Tự đọc danh sách endpoint từ OpenAPI: bước 4. Bước này chỉ chừa trường `openApiPath` tùy chọn, chưa dùng.
- Cấu hình riêng theo môi trường, nhiều auth cho một service, loại auth mới ngoài `NONE` và `SECRET_REF`.

**Điều không được xảy ra**
- Job cũ dùng URL đầy đủ ngừng chạy hoặc buộc phải migrate dữ liệu.
- Giá trị secret xuất hiện trong response API, log hoặc bản ghi lần chạy.
- Path của job biến thành đường vòng để gọi tới host khác ngoài base URL của service.

## 3. Các cách đã cân nhắc

| Cách | Nội dung | Đánh đổi |
|---|---|---|
| **A. Danh mục trong DB, sửa trên web** (**đã chọn**) | Collection `service_targets`, API admin, màn web | Đúng yêu cầu không cần deploy; thêm một collection và bộ API |
| B. Danh mục từ ConfigMap/env, web chỉ xem | Đọc cấu hình lúc khởi động | Rẻ nhất, nhưng đổi service vẫn phải deploy; loại |
| C. Như A kèm đọc endpoint từ OpenAPI | Form gợi ý path, method, body | Tiện nhất, nhưng cần mọi service mở `/v3/api-docs` cho job-service và thêm quyền; để bước 4 |

Người dùng chọn A (2026-12-14).

## 4. Mô hình dữ liệu (job-service)

Collection mới `service_targets` (tên lấy từ biến `SERVICE_TARGET_COLLECTION`, mặc định `service_targets`, đặt cạnh các tên collection hiện có trong `src/config/env.ts`).

| Trường | Kiểu | Quy tắc |
|---|---|---|
| `code` | string | Duy nhất, 1–100 ký tự, `^[a-zA-Z0-9_-]+$`, không đổi sau khi tạo |
| `name` | string | 1–255 |
| `description` | string | Mặc định rỗng |
| `baseUrl` | string | URL `http` hoặc `https`; không có query, fragment, userinfo; bỏ dấu `/` cuối khi lưu. Có thể có path (ví dụ `http://trade-bot-mcrs.dev.svc.cluster.local:8080/trade-bot-mcrs`) |
| `auth` | `{type:"NONE"}` hoặc `{type:"SECRET_REF", secretCode}` | Cùng dạng với `auth` của job hiện nay. `secretCode` phải tồn tại trong module secrets lúc lưu |
| `defaultHeaders` | map string→string | Mặc định `{}` |
| `defaultTimeoutMs` | int | 1000–300000, mặc định 30000 |
| `healthPath` | string | Bắt đầu bằng `/`, mặc định `/actuator/health`; dùng cho "kiểm tra kết nối" |
| `openApiPath` | string, tùy chọn | Chỉ lưu, bước này chưa dùng |
| `enabled` | boolean | Mặc định `true` |
| `createdBy`, `updatedBy`, `createdAt`, `updatedAt` | | Theo kiểu `Actor` hiện có |

Xóa là **xóa hẳn** (không soft delete) và bị từ chối nếu còn job chưa xóa tham chiếu `serviceCode`.

### Thay đổi ở job (`JobTarget`)

Thêm trường `kind: "URL" | "SERVICE"`, bản ghi cũ không có trường này được hiểu là `URL`.

- `URL`: giữ nguyên như hiện nay (`url` đầy đủ, `auth` của job).
- `SERVICE`: `serviceCode`, `path`, `method`, `headers`, `body`, `timeoutMs` (tùy chọn), `injectJobContext`. Không có `url`. Trường `auth` của job bị bỏ qua và lưu là `{type:"NONE"}`.
- `path`: bắt buộc bắt đầu bằng một dấu `/`; từ chối nếu bắt đầu bằng `//`, chứa `://`, `\`, ký tự điều khiển, hoặc đoạn `..`. Query string được phép.

## 5. Hành vi khi chạy job kiểu `SERVICE`

Phân giải **tại thời điểm chạy** (không chép base URL vào job), nên đổi base URL có hiệu lực ngay từ lần chạy sau.

1. Tìm service theo `serviceCode`.
   - Không thấy: lần chạy `FAILED`, mã lỗi `SERVICE_NOT_FOUND`.
   - `enabled=false`: lần chạy `SKIPPED`, lý do `SERVICE_DISABLED` (không retry).
2. URL = `baseUrl` + `path`.
3. Header gộp theo thứ tự ưu tiên tăng dần: `defaultHeaders` của service, `headers` của job, header auth lấy từ service, rồi header ngữ cảnh job (`X-Job-Run-Id`, `X-Correlation-Id`, `Idempotency-Key`) nếu `injectJobContext`. Dùng lại `AuthHeaderResolverService` hiện có.
4. Timeout: `target.timeoutMs` của job nếu có, nếu không thì `defaultTimeoutMs` của service; vẫn qua `resolveRequestTimeoutMs`.
5. Không theo redirect với kiểu `SERVICE` (`maxRedirects: 0`), để request không bị chuyển sang host khác.
6. Bản ghi lần chạy lưu URL đã ghép và tên header (không lưu giá trị secret), như `requestSnapshot` hiện nay.

Retry, concurrency, misfire giữ nguyên. Việc viết lại luồng chạy thuộc bước 2.

## 6. API (job-service)

Đường dẫn gốc `/v1/admin/service-targets`, cùng kiểu xác thực và định dạng lỗi (Problem Details) với các route admin hiện có, đăng ký trong cùng cơ chế `ApiRouteGroup` để có swagger.

| Method + path | Quyền | Mô tả |
|---|---|---|
| `GET /` | viewer | Danh sách phân trang: `page` (từ 0), `size`, `keyword`, `enabled` |
| `GET /options` | viewer | Danh sách rút gọn `{code, name, enabled}` cho ô chọn service |
| `GET /:code` | viewer | Chi tiết |
| `POST /` | admin | Tạo; 201; 409 nếu trùng `code`; 400 nếu `secretCode` không tồn tại |
| `PUT /:code` | admin | Sửa (không đổi `code`) |
| `DELETE /:code` | admin | 409 nếu còn job dùng, kèm số job và vài mã job đầu tiên |
| `POST /:code/actions/check` | operator | Gọi `GET baseUrl + healthPath` với auth của service, timeout 5 giây. Trả `{ ok, status, latencyMs, error? }`, **không trả body** của service đích |

Cột "Quyền" là mức tối thiểu: viewer = `CAN_READ`, operator = `CAN_OPERATE`, admin = `CAN_WRITE_CONFIG`, ánh xạ sang role ở mục 7. Response không bao giờ chứa giá trị secret, chỉ có `secretCode`.

Job API (`/v1/admin/job-configs`): `upsertJobConfigSchema` nhận `target` theo `kind`; tạo hoặc sửa job kiểu `SERVICE` bị từ chối (400) nếu `serviceCode` không tồn tại. Service đang `enabled=false` vẫn được gán cho job (lúc chạy sẽ `SKIPPED`), giao diện chỉ cảnh báo.

## 7. Phân quyền và bảo mật

Theo `docs/standards/rules/be-keycloak-authorization-rules.md`. Hiện trạng cần sửa: role đang là `scheduler_job_viewer|operator|admin` (không có tiền tố, chữ thường), nằm rải trong `jobConfig.routes.ts` và `secret.routes.ts`; `requireAnyRole` cho qua khi `authContext` là `none`/`static`; thiếu cấu hình Keycloak thì service vẫn chạy không auth; role đọc cả từ `resource_access` ngoài `realm_access`.

### 7.1. Role, group, client (repo `server-install`, `platform/110-keycloak/realm/`)

- `roles/job.yaml`, tiền tố `JOB`: `JOB_VIEWER`; `JOB_OPERATOR` (composite, gồm `JOB_VIEWER`); `JOB_ADMIN` (composite, gồm `JOB_OPERATOR`). Mỗi role có mô tả. Chưa tạo `JOB_SERVICE` vì job-service chưa có API `/v1/internal/**`.
- `groups/job.yaml`: `job-viewers`, `job-operators`, `job-admins`, mang role tương ứng. Gán người vào group làm trên giao diện Keycloak, không gán role trực tiếp cho từng người.
- `clients/job-service.yaml`: client confidential tên `job-service`, bật Service Accounts, tắt Standard Flow và Direct Access Grants, secret là `${JOB_SERVICE_CLIENT_SECRET}`. Service account được gán `TRADE_BOT_SERVICE` (lý do: job `tradebot-tick` gọi `/v1/internal/**` của tradebot); mỗi role gán thêm sau này ghi một dòng lý do trong file.
- Thêm audience mapper `job-service` vào client `dev-tool-web` để token người dùng gửi tới job-service có `aud = job-service`.
- Giá trị client secret chỉ nằm ở `keycloak-clients.env` của cụm và `job-service-secret` (đã có trong `k8s-deployment/manifests/secrets`), không commit vào repo.

### 7.2. Quyền trong code (job-service)

- Một file duy nhất `src/common/security/permissions.ts` được phép nhắc tên role: `CAN_READ` = `anyRole("JOB_VIEWER")`, `CAN_OPERATE` = `anyRole("JOB_OPERATOR")`, `CAN_WRITE_CONFIG` = `anyRole("JOB_ADMIN")`. Cấp bậc do composite trong Keycloak đảm nhiệm, nên mỗi quyền chỉ liệt kê role thấp nhất.
- Dạng `Permission = (principal) => boolean`, cùng chữ ký với `core-security`, để bước 2 thay bằng `anyRole`/`secureRoutes` của core mà không sửa route.
- Mọi route (`job-configs`, `secrets`, `service-targets` mới) khai báo quyền bằng ba hằng này. Mức bảo vệ của từng endpoint hiện có **giữ nguyên**, chỉ đổi tên role. Xóa các mảng `scheduler_job_*` và chuỗi role trong route.

### 7.3. Fail-closed

- Thiếu cấu hình Keycloak (`KEYCLOAK_ISSUER_URI`...) thì service **không khởi động**; bỏ nhánh `authContext = none` và nhánh `none`/`static` trong kiểm tra role.
- Role chỉ lấy từ `realm_access.roles`. Không lấy từ `resource_access` (client role không dùng cho phân quyền nghiệp vụ).
- Audience bắt buộc là `job-service`; token thiếu hoặc sai audience bị 401.
- Thiếu token 401, thiếu role 403.
- Môi trường dev và test dùng JWKS và token giả của test; không có cờ tắt xác thực.

### 7.4. Chuyển role cũ sang role chuẩn (không để role song song; **quyết định của người dùng 2026-12-14**)

1. Áp cấu hình Keycloak mới (`./install.sh <cụm> keycloak`): role, group, client.
2. Đưa người đang có `scheduler_job_viewer|operator|admin` vào group `job-viewers|operators|admins`. **Làm xong bước này mới được deploy**, nếu không họ nhận 403.
3. Deploy job-service dùng `Permissions` mới. Không khai báo role cũ làm role con của role mới và không giữ tên role cũ trong code.
4. Xóa role cũ `scheduler_job_*` khỏi Keycloak và khỏi người dùng. Web đã bỏ hẳn `JOB_SCHEDULER_VIEWER|OPERATOR|ADMIN`, chỉ còn `JOB_VIEWER|OPERATOR|ADMIN`.

### 7.5. Bảo mật danh mục service

- Chỉ `CAN_WRITE_CONFIG` được tạo/sửa/xóa service; `CAN_OPERATE` được kiểm tra kết nối; `CAN_READ` được xem.
- `baseUrl`: từ chối host là địa chỉ metadata đám mây (`169.254.0.0/16`), `localhost`/loopback (`127.0.0.0/8`, `::1`) và đích có userinfo. Địa chỉ riêng và DNS nội bộ K8s **được phép** vì đó là mục đích của danh mục. Danh sách chặn đặt thành hằng số có test.
- "Kiểm tra kết nối" không trả body, không theo redirect, chỉ gọi `healthPath` đã lưu (người gọi không truyền được URL). Nếu service đích trả 403 thì giao diện gợi ý kiểm tra role của client trong secret ở phía service đích.
- Job gọi service khác theo mode `SERVICE` (Rule 7.1): bằng token client_credentials của secret `KEYCLOAK_CLIENT_CREDENTIALS`, không dùng token người dùng.
- Ghi audit log `job_config_audit_logs` cho tạo/sửa/xóa service với `jobCode` thay bằng `serviceCode` (**quyết định của tôi**: thêm các giá trị `SERVICE_CREATE|UPDATE|DELETE` vào `JOB_CONFIG_AUDIT_ACTIONS`).

## 8. Giao diện (dev-tool-web)

Feature mới `src/app/features/job-scheduler/` theo `docs/standards/rules/fe-code-structure-rules.md` và cấu trúc của `trade-bot`: `api/`, `models/`, `pages/`, `components/`, `job-scheduler.routes.ts`, đăng ký trong `app-feature.module.ts`, mục menu "Job scheduler → Danh mục service".

- Trang **Danh mục service** (`/job-scheduler/services`): bảng `app-table` với cột tên/code, base URL, auth (tên secret), trạng thái, kết quả kiểm tra gần nhất (chỉ giữ trong phiên); bộ lọc từ khóa và trạng thái; nút Thêm, Sửa, Xóa, Kiểm tra kết nối.
- Form tạo/sửa trong `app-drawer`: code (khóa khi sửa), tên, mô tả, base URL, auth (chọn `NONE` hoặc chọn secret từ `/v1/admin/secrets` options), header mặc định, timeout mặc định, health path, bật/tắt. Có xác nhận khi xóa; hiển thị lỗi 409 "còn N job dùng".
- Chỉ dùng shared `app-*`, token `--app-*`, i18n đầy đủ (vi, en như các feature khác), responsive mobile-first. Gọi API qua `environment.jobSchedulerAdminUrl`.
- Ẩn nút ghi với người không có quyền admin, theo cách các feature hiện có đang làm.
- Phải chạy skill UI/UX Pro Max và Taste trước khi code giao diện (theo `dev-tool-web/AGENTS.md`).
- Mockup đã duyệt (2026-12-14): https://claude.ai/artifact/KA22MzEbdMa6TzErEvFq83 (6 màn: Job, Chi tiết job, Chi tiết lần chạy, Form job, Danh mục service, Secret). Bám phong cách mockup tradebot (`specs/tradebot/dev-tool-web/mockups`).
- **Phạm vi bước này chỉ gồm màn Danh mục service.** Bốn màn còn lại (Job, Chi tiết job, Chi tiết lần chạy, Form job) và màn Secret đã được duyệt hình, thuộc bước 3, làm kế hoạch riêng sau khi bước này xong. Ghi lại để bước 3 không phải thiết kế lại:
  - Form job chọn service từ `GET /service-targets/options`, xem trước URL ghép, có chế độ "URL tùy chọn" cho job cũ.
  - Backend cần thêm cho bước 3 (chưa có hôm nay): endpoint **chạy thử** job không lưu lịch sử, số liệu **tỷ lệ thành công 7 ngày** cho chi tiết job.
  - Không làm lịch sử chạy toàn cục (API hiện chỉ có `/:code/runs`); nếu cần thì là API mới.

## 9. Thứ tự các bước

1. **Danh mục service** (tài liệu này).
2. Chuyển job-service sang core lib Node 1.0.0 (khi đó thay `Permissions` cục bộ bằng `anyRole`/`secureRoutes` của `core-security`), gỡ `quant-backtest`, gọn luồng chạy và retry.
3. Màn job và lịch sử chạy trên web (dùng danh mục).
4. Tùy chọn: đọc OpenAPI của service để gợi ý endpoint.

## 10. Kiểm thử

- Phân quyền (Rule Keycloak 11): mỗi endpoint của `job-configs`, `secrets`, `service-targets` có đủ ba ca: không token 401, thiếu role 403, role thấp nhất (`JOB_VIEWER`/`JOB_OPERATOR`/`JOB_ADMIN`) 2xx. Thêm ca: token chỉ có `scheduler_job_admin` (role cũ, chưa là con của role mới) bị 403; role chỉ nằm ở `resource_access` bị 403; audience sai bị 401; thiếu cấu hình Keycloak thì khởi động thất bại. Test kiến trúc: ngoài `permissions.ts`, không file nào chứa `JOB_VIEWER|JOB_OPERATOR|JOB_ADMIN` hay `scheduler_job`.
- Cấu hình Keycloak: file trong `server-install` parse được, role composite đúng, client `job-service` đúng thuộc tính; nếu thêm `verify-job-service.mjs` thì theo mẫu `verify-ai-agent-sdk.mjs`.
- Backend (`node:test`, theo `docs/standards/rules/backend-nodejs-coding-rules.md`): validate `baseUrl` (chặn metadata/loopback/userinfo, cắt `/` cuối), validate `path` (các dạng bị cấm), phân giải URL/header/timeout theo thứ tự ưu tiên, `SERVICE_NOT_FOUND` và `SERVICE_DISABLED`, không theo redirect, chặn xóa khi còn job, route 401/403/2xx cho từng endpoint, kiểm tra kết nối không lộ body, secret không xuất hiện trong response/log, job `URL` cũ chạy y như trước.
- Web (`.spec.ts`): API service, form (validate, khóa code khi sửa), bảng, route, i18n đủ key; `npm run test` pass.
- Chạy `npm run typecheck`, `npm test` ở job-service; lint/test/build ở web.

## 11. Giao cho người làm quyết định

- Cách đặt tên file, layer và repository theo cấu trúc module hiện có của job-service.
- Việc `dev-tool-web.yaml` chưa có trong `server-install` thì tạo kèm audience mapper; tên group, mô tả role chi tiết.
- Cách ghi nhận "kết quả kiểm tra gần nhất" trên bảng (chỉ giữ ở client).
- Nội dung text i18n và bố cục form chi tiết.
