# Test case — job-service chuyển sang core-lib Node.js

Ngày: 2026-12-25  
Nguồn: spec `2026-12-25-job-service-core-lib-refactor-design.md`, plan `2026-12-25-job-service-core-lib-refactor.md`, cùng các chuẩn Node.js, Keycloak và Deploy.

## Quy ước chạy

- Dùng MongoDB test riêng và fixture EJSON do Mongoose hiện tại ghi; mọi secret/token/URL trong test là giả. Không đọc hoặc in giá trị Secret, `.env` thật hay manifest secret.
- JWT kiểm thử tạo bằng `jwtWithRoles`: không token; `OTHER_ROLE` (không có role job); và role thấp nhất ghi ở từng ca. Đây là test app/HTTP, không cần Keycloak thật. Case cutover/deploy là diễn tập có kiểm soát.
- Ca phân quyền: ngoài `OTHER_ROLE`, **mọi role job thấp hơn mức yêu cầu** cũng phải nhận 403 `COMMON_403` (nếu không, route gắn nhầm `CAN_READ` vẫn qua test).
- `COMMON_400` validation phải có `data.errors` chứa field; lỗi nghiệp vụ phải không có `data`, thông tin chi tiết nằm trong `errorMessage`. `COMMON_401`/`COMMON_403` là envelope chuẩn.
- “Outbound” là số request HTTP thực sự gửi tới target hoặc Keycloak token endpoint; lượt không gửi được tính `0`. Thời gian timeout đo từ lúc gọi client đến khi settle.
- P0 chặn cutover; P1 cần pass trước merge/release; P2 là hậu kiểm. Mỗi case độc lập trừ khi điều kiện đầu nêu rõ phụ thuộc.

## A1 — core-client: Authorization và response lỗi

| ID / Tên | Loại / Ưu tiên | Điều kiện đầu | Bước + dữ liệu | Kết quả mong đợi |
|---|---|---|---|---|
| TC-A1-01 — Giữ Authorization caller khi được bật | unit / P0 | `createApiClient` có fetcher ghi request | Gọi mode `NONE`, `allowCallerAuthorization=true`, header `Authorization: Bearer fake-a`, `userid: fake-user` | Outbound 1; Authorization giữ nguyên `Bearer fake-a`; `userid` bị loại. Mặc định `allowCallerAuthorization` không bật thì Authorization cũng bị loại. |
| TC-A1-02 — Trả response lỗi thay vì throw | unit / P0 | Fetcher giả lần lượt trả status 302, 404, 500, body `boom` | Gọi với `returnErrorResponses=true` cho từng status | Cả 3 Promise resolve; `result.status` lần lượt 302/404/500 và `result.body === "boom"`; không biến HTTP status thành lỗi transport. |
| TC-A1-03 — Chặn cấu hình caller Authorization sai mode | unit / P0 | Core client package đang build | Tạo client `mode: SERVICE` cùng `allowCallerAuthorization=true` | Ném `TypeError` có thông báo nhắc `allowCallerAuthorization`; không gọi fetcher (0 outbound). |
| TC-A1-04 — Giới hạn connect timeout | unit / P1 | Fetcher giả | Tạo client với `timeoutMs=300000` | Khởi tạo thành công; không clamp hoặc reject giá trị 300000 ms. |
| TC-A1-05 — Bảo toàn lỗi mạng/timeout | unit / P1 | Fetcher giả có nhánh reject `ECONNREFUSED` và nhánh treo quá deadline | Gọi một lần cho mỗi nhánh với timeout 50 ms | Mỗi lần reject `ExternalServiceException`; lỗi mạng giữ `cause.code=ECONNREFUSED`; nhánh treo reject do timeout, không resolve giả thành HTTP response. |

## A2 — core-web CORS và phát hành 1.5.0

| ID / Tên | Loại / Ưu tiên | Điều kiện đầu | Bước + dữ liệu | Kết quả mong đợi |
|---|---|---|---|---|
| TC-A2-01 — CORS preflight cho Idempotency-Key | HTTP / P0 | Core-web test app mặc định, không override `allowedHeaders` | Gửi `OPTIONS` với origin được cho phép, `access-control-request-method: POST`, `access-control-request-headers: authorization,idempotency-key` | HTTP 204; response cho phép origin và `idempotency-key` (không phân biệt hoa thường); không cần custom allowlist. |
| TC-A2-02 — Xác nhận core 1.5.0 sẵn sàng cho job-service | thủ công / P0 | Core PR đã merge và workflow publish chạy xong | Kiểm tra version của mọi package core và `npm view @devtoolapplication/core-client@1.5.0 version` | Mọi package/dependency nội bộ cùng `1.5.0`; lệnh trả đúng `1.5.0`; job-service chưa bắt đầu build với version chưa publish. |

## B1 — Khung dự án và fixture Mongoose

| ID / Tên | Loại / Ưu tiên | Điều kiện đầu | Bước + dữ liệu | Kết quả mong đợi |
|---|---|---|---|---|
| TC-B1-01 — Đọc đủ dữ liệu và index cũ | integration / P0 | Fixture EJSON tạo một lần từ MongoDB cũ; Mongo test mới | Nạp 5 nhóm `jobConfigs`, `jobRuns`, `auditLogs`, `serviceTargets`, `secrets` và `indexes`; gồm URL tối giản, SERVICE có context, quant job, job soft-delete, run SUCCESS, audit actor object, 1 target, secret giả PLAINTEXT và Keycloak mã hóa khóa `0x07 × 32` | Đọc được toàn bộ document/index; giữ `agenda_manual_run_id_unique`; fixture có các field BSON/thiếu field đúng kết quả Mongoose ghi; không chứa generator hoặc giá trị secret thật. |
| TC-B1-02 — Build chỉ dùng layout mới | integration / P1 | Checkout job-service sau B1, không sửa `legacy` | Chạy `npm run typecheck`; kiểm tra dependency và include của tsconfig/test/lint | Typecheck PASS; `legacy/` không được compile/test/lint; không còn dependency production `mongoose`, `axios`, `jose`, `cors`, `swagger-ui-express`, `dotenv`. |
| TC-B1-03 — Cổng kiểm tra và dependency cũ | integration / P0 | Sau B7, `legacy/` đã xóa | Chạy `npm run lint`, `typecheck`, `test`, `build`, `arch:check`; tìm import `mongoose`, `axios`, thư mục `shared/`, `config/` gốc | Cả 5 lệnh exit 0; không còn kết quả tìm; kết quả được ghi vào PR (pipeline không chạy test). |

## B2 — Common và integrations

| ID / Tên | Loại / Ưu tiên | Điều kiện đầu | Bước + dữ liệu | Kết quả mong đợi |
|---|---|---|---|---|
| TC-B2-01 — Config fail-fast và default | unit / P0 | Env test độc lập | Thiếu `JOB_SECRET_ENCRYPTION_KEY`; sau đó thử khóa base64 giả giải mã thành đúng 32 byte; thử `JOB_APP_MODE=bad` | Thiếu/sai khóa và mode sai làm bootstrap fail, error nêu tên biến; không start app/listen. Env hợp lệ nhận default: mode `all`, scheduler `false`, process `30 seconds`, max/default concurrency `10/5`, lock `300000`, timezone `Asia/Ho_Chi_Minh`, progress `true`, channel `trade-bot:realtime:progress`. |
| TC-B2-02 — Tương thích mã hóa secret cũ | unit / P0 | Fixture có ciphertext cũ mã hóa bằng byte `0x07` lặp 32 lần; khóa mới giả | Dùng cipher mới giải mã fixture; mã hóa plaintext `fake-secret-1` rồi giải mã lại | Plaintext fixture khớp giá trị giả; output mới đúng format `v1.<iv b64>.<cipher+tag b64>`; DB/API không nhận plaintext thay cho ciphertext. |
| TC-B2-03 — Body HTTP theo method và Content-Type | unit / P1 | Fetcher giả, target status 200 | Lần lượt gửi GET/HEAD có object body; POST body chuỗi; POST object JSON với Content-Type caller `application/x-www-form-urlencoded`; POST object rỗng `{}` | GET/HEAD và `{}` không có `init.body`; chuỗi giữ nguyên; form object được encode dạng form; Content-Type caller không bị ghi đè. Với object JSON không có Content-Type caller, body là JSON và Content-Type là JSON. |
| TC-B2-04 — Redirect không mang credential | unit / P0 | Fetcher giả trả redirect đến host thứ hai | Gọi một request có header `Authorization: Bearer fake-a`, rồi request `NONE` không header nhạy cảm, cả hai có `followRedirects=true` | Request có credential đặt `redirect=manual`, không gửi request thứ hai; request không credential được phép follow redirect. Không có credential bị gửi sang origin redirect. |
| TC-B2-05 — HTTP status và body không phải JSON | unit / P1 | Fetcher giả | Lần lượt trả 302/404/500 body `plain response`, rồi 200 body JSON hợp lệ | Mọi status resolve từ adapter; body text giữ kiểu chuỗi khi parse JSON thất bại; body JSON parse thành giá trị JSON; không response nào bị loại chỉ vì 3xx/4xx/5xx. |
| TC-B2-06 — Timeout tổng và lỗi kết nối | integration / P0 | Fake fetcher có thể delay và reject có code | Gọi delay 80 ms với `timeoutMs=50`; gọi thêm nhánh `ECONNREFUSED` | Timeout settle dưới 500 ms (biên rộng để test không chập chờn) và thành `TargetRequestError(kind=TIMEOUT)` sau khi adapter phân loại; lỗi mạng là `NETWORK`, giữ `code=ECONNREFUSED`; mỗi nhánh tối đa 1 outbound, retry do adapter bằng 0. |
| TC-B2-07 — Chặn response vượt 16 MiB | integration / P0 | Fake fetcher sinh body kích thước xác định | Gọi body đúng 16 MiB, rồi 16 MiB + 1 byte | 16 MiB được đọc; phần vượt giới hạn ném `TargetRequestError(kind=TOO_LARGE)`; body quá cỡ không xuất hiện trong kết quả, không retry (1 outbound). |
| TC-B2-08 — Keycloak token cache và scope rỗng | integration / P0 | Token endpoint giả trả `access_token=fake-token`, `expires_in=300` | Gọi hai lần cùng baseUrl/realm/clientId/secret giả, `scope=""`; đổi client secret giả rồi gọi lần nữa | Hai lượt đầu chỉ 1 outbound token request và header chỉ dùng `access_token`; form không có scope rỗng. Sau đổi secret có outbound thứ 2 (cache key đổi theo secret), token mới được dùng. |
| TC-B2-09 — Che header nhạy cảm | unit / P1 | Header giả gồm `Authorization`, `Cookie`, `X-Api-Key`, `X-Trace-Note` | Gọi `maskSensitiveHeaders` rồi `restoreMaskedHeaders(next, previous)` với secret/header mới đã che `***` | Header nhạy cảm trong output chỉ là `***`; header không nhạy cảm giữ nguyên; restore giá trị `***` lấy giá trị cũ, không ghi literal `***` thành secret. |

## B3 — Module secret

| ID / Tên | Loại / Ưu tiên | Điều kiện đầu | Bước + dữ liệu | Kết quả mong đợi |
|---|---|---|---|---|
| TC-B3-01 — Quyền đọc secret | HTTP / P0 | Seed secret giả `fake-secret-1` | Với từng `GET /v1/admin/secrets/`, `/options`, `/:code`: gọi không token, `OTHER_ROLE`, `JOB_VIEWER` | Mỗi route: 401 `COMMON_401`; 403 `COMMON_403`; role đúng trả 200. `options.data` là mảng; list có `PageResponse`; không response nào chứa ciphertext/plaintext. |
| TC-B3-02 — Quyền tạo secret | HTTP / P0 | Collection secret rỗng; body hợp lệ ở B3-05 | `POST /v1/admin/secrets/` không token, `OTHER_ROLE`, `JOB_OPERATOR` (403), `JOB_ADMIN` | 401 `COMMON_401`; 403 `COMMON_403`; role đúng 200, trả secret đã che; DB có đúng 1 document mã hóa. |
| TC-B3-03 — Quyền cập nhật secret | HTTP / P0 | Seed `fake-secret-1` | `PUT /v1/admin/secrets/fake-secret-1` không token, `OTHER_ROLE`, `JOB_OPERATOR` (403), `JOB_ADMIN`, body `{name:"secret renamed",data:{value:"***"}}` | 401 `COMMON_401`; 403 `COMMON_403`; role đúng 200; tên đổi, ciphertext trong DB không đổi, response value `***`. |
| TC-B3-04 — Quyền xóa secret | HTTP / P0 | Seed secret giả không được tham chiếu | `DELETE /v1/admin/secrets/fake-secret-1` với ba trạng thái xác thực như trên; sau 204 gọi GET cùng code | 401 `COMMON_401`; 403 `COMMON_403`; role đúng 204 và body rỗng; GET sau đó 404 `COMMON_404`, secret không còn tra cứu được. |
| TC-B3-05 — Secret CRUD, mã hóa và lỗi | integration / P0 | Mongo test có unique index `{code:1}`; cipher có khóa test | Tạo PLAINTEXT `{code:"fake-secret-1",name:"Fake",data:{value:"fake-value-1"}}`; GET; thử tạo value `***`; thử tạo code trùng; GET mã không tồn tại | Create 200; DB value bắt đầu `v1.`; mọi response value `***`, không ciphertext/plaintext. Gửi `***` lúc create trả 400 `COMMON_400`, `data.errors` có `data.value`. Trùng trả 409 `COMMON_409`; thiếu trả 404 `COMMON_404`. |
| TC-B3-06 — Biên query và độ dài secret | HTTP / P1 | Seed 101 secret giả; không chứa credential thật | Gọi list không size, `size=0`, `100`, `101`, `sort=data,asc`; tạo code dài 100 rồi 101 ký tự; name dài 200 rồi 201; description 1000 rồi 1001; Keycloak secret có `tokenField:"refresh_token"` | Default metadata size 10; `size=0`, 101 và sort không allowlist trả 400 `COMMON_400` với `data.errors`; size 100 trả 200, metadata size 100. Code 100/name 200/description 1000 nhận; vượt 1 ký tự bị 400 và nêu field. `tokenField` khác `access_token` bị 400. |

## B4 — Module service-target

| ID / Tên | Loại / Ưu tiên | Điều kiện đầu | Bước + dữ liệu | Kết quả mong đợi |
|---|---|---|---|---|
| TC-B4-01 — Quyền đọc service-target | HTTP / P0 | Seed service `fake-service-1` | Với từng `GET /v1/admin/service-targets/`, `/options`, `/:code`: không token, `OTHER_ROLE`, `JOB_VIEWER` | Mỗi route lần lượt 401 `COMMON_401`, 403 `COMMON_403`, 200; `options.data` là mảng, list là `PageResponse`, detail `data` là service trực tiếp. |
| TC-B4-02 — Quyền tạo service-target | HTTP / P0 | Secret giả tham chiếu đã seed | `POST /v1/admin/service-targets/` không token, `OTHER_ROLE`, `JOB_OPERATOR` (403), `JOB_ADMIN`, body hợp lệ `code=fake-service-1`, `baseUrl=https://fake.invalid` | 401 `COMMON_401`; 403 `COMMON_403`; role đúng 200, `data.code=fake-service-1`; DB có 1 target. |
| TC-B4-03 — Quyền cập nhật service-target | HTTP / P0 | Seed target có `defaultHeaders.X-Api-Key=fake-old` | `PUT /v1/admin/service-targets/fake-service-1` với ba trạng thái auth; body gửi `code:"fake-other"`, `defaultHeaders:{"X-Api-Key":"***"}` | 401/403 đúng envelope; role đúng 200; code lưu vẫn `fake-service-1`, header DB vẫn `fake-old`, response header là `***`. |
| TC-B4-04 — Quyền xóa service-target | HTTP / P0 | Seed target không được job dùng | `DELETE /v1/admin/service-targets/fake-service-1` không token, `OTHER_ROLE`, `JOB_OPERATOR` (403), `JOB_ADMIN` | 401 `COMMON_401`; 403 `COMMON_403`; role đúng 204, body rỗng. |
| TC-B4-05 — Quyền check service-target | HTTP / P0 | Seed target health endpoint giả trả 200 | `POST /v1/admin/service-targets/fake-service-1/actions/check` không token, `OTHER_ROLE`, `JOB_VIEWER` (403), `JOB_OPERATOR` | 401 `COMMON_401`; 403 `COMMON_403`; role đúng 2xx, outbound đúng 1 với timeout 5000 ms và redirect không follow. |
| TC-B4-06 — Lỗi tham chiếu, đang dùng và dữ liệu che | integration / P0 | Secret `fake-key-1`; service `fake-service-used` đang được 2 job dùng | Tạo target tham chiếu secret thiếu; xóa service đang dùng; update header bằng `***`; GET target | Secret thiếu trả `JOB_03` (status plan nêu 400); delete trả `JOB_02`, status 409, không có `data`, `errorMessage` nêu count `2` và hai job code. Header lưu không bị thay bởi `***`; response chỉ có mask. |
| TC-B4-07 — Validation và boundary target | HTTP / P1 | Test DB sạch | Tạo target với name rỗng/256 ký tự, description 1000/1001, code 100/101, timeout 999/1000/300000/300001, baseUrl không hợp lệ, path `../x` | Giá trị biên hợp lệ nhận 200; giá trị ngoài schema trả 400 `COMMON_400`, `data.errors` nêu field. Base URL/path không hợp lệ không phát outbound (0). |

## B5 — Module job-config và idempotency

| ID / Tên | Loại / Ưu tiên | Điều kiện đầu | Bước + dữ liệu | Kết quả mong đợi |
|---|---|---|---|---|
| TC-B5-01 — Quyền đọc job-config | HTTP / P0 | Seed job `fake-job-1` | Với mỗi `GET /v1/admin/job-configs/auth-types`, `/`, `/:code`: không token, `OTHER_ROLE`, `JOB_VIEWER` | Mỗi route: 401 `COMMON_401`, 403 `COMMON_403`, role đúng 200; auth-types là mảng, list `PageResponse`, detail trả DTO trực tiếp. |
| TC-B5-02 — Quyền tạo job-config | HTTP / P0 | Target URL giả hợp lệ | `POST /v1/admin/job-configs/` không token, `OTHER_ROLE`, `JOB_OPERATOR` (403), `JOB_ADMIN`; body hợp lệ `code=fake-job-1`, cron `*/5 * * * *`, target URL `https://fake.invalid` | 401 `COMMON_401`; 403 `COMMON_403`; role đúng 200 (không phải 201), DB có 1 job. |
| TC-B5-03 — Quyền cập nhật job-config | HTTP / P0 | Seed job giả | `PUT /v1/admin/job-configs/fake-job-1` không token, `OTHER_ROLE`, `JOB_OPERATOR` (403), `JOB_ADMIN`; body đổi name | 401 `COMMON_401`; 403 `COMMON_403`; role đúng 200; đổi đúng job, ghi audit `updated_by` bằng userId giả. |
| TC-B5-04 — Quyền bật/tắt job-config | HTTP / P0 | Seed job disabled | Gọi riêng POST `/:code/actions/enable` và `/:code/actions/disable` với không token, `OTHER_ROLE`, `JOB_VIEWER` (403), `JOB_OPERATOR` | Mỗi route: 401 `COMMON_401`, 403 `COMMON_403`, role đúng 200; field `enabled` lần lượt true/false; scheduler sync/cancel đúng 1 lần mỗi action. |
| TC-B5-05 — Quyền xóa mềm job-config | HTTP / P0 | Seed job chưa xóa | `DELETE /v1/admin/job-configs/fake-job-1` không token, `OTHER_ROLE`, `JOB_OPERATOR` (403), `JOB_ADMIN` | 401/403 đúng envelope; role đúng 200; response và DB có `deletedAt`, `deletedBy`; scheduler cancel 1 lần. |
| TC-B5-06 — Mongoose mapping, schema và pagination | integration / P0 | Fixture có job tối giản thiếu `kind`, `headers`, `body`, `retry`, `timeout`; Mongo test | Đọc fixture; tạo job code/name tại biên 1/100/101 và 1/255/256; cron `*/5 * * * *` rồi `61 * * * *`; target timeout 999/1000/300000/300001; connect timeout 99/100/300000/300001; request timeout 999/1000/300000/300001; total timeout 999/1000/900000/900001; SERVICE target kèm `url`; list không size, size 0/100/101 và sort `createdAt,desc`/`data,asc` | Job cũ map `target.kind=URL`, headers/body rỗng và default retry/timeout; cron hợp lệ nhận, cron sai trả 400 `COMMON_400` với `data.errors` có `cron`. Timeout ở min/max nhận, ngoài khoảng trả 400 với field timeout tương ứng. SERVICE ép auth `NONE`, URL bị reject. Code 100/name 255 nhận, vượt 1 ký tự trả 400. Default size 10; size 100 nhận; 0/101 và sort không allowlist trả 400 `COMMON_400`. |
| TC-B5-07 — JOB_01 và mã trùng kể cả soft-delete | integration / P0 | Có target `fake-target-1`; có job đã soft-delete `fake-job-deleted` | Tạo job với `serviceCode=fake-missing`; tạo lại code `fake-job-deleted` | Lần đầu trả `JOB_01` HTTP 400, không tạo job/outbound 0; lần hai `COMMON_409` HTTP 409, không tạo document thứ hai. |
| TC-B5-08 — JOB_04/05 và replay idempotent | HTTP / P0 | Có job/target giả; fresh key cho từng scope | Với POST create, enable, disable, run: gọi thiếu `Idempotency-Key`; sau đó cùng route/key + request hợp lệ; replay y hệt; với create thử lại cùng key nhưng body khác | Mỗi route thiếu key trả 400 `JOB_04`, không chạy side effect. Request có key thành công 200; replay trả body 200 đầu và side effect tổng cộng 1 lần cho scope. Create với body đổi trả 409 `JOB_05`, không gọi action lần nữa. |
| TC-B5-09 — Idempotency đồng thời và hết hạn | integration / P0 | Mongo thật/test instance có unique `{key:1}` và TTL `{expires_at:1}` | Hai request đồng thời cùng key/body, giữ action thứ nhất bằng barrier; thêm reservation `IN_PROGRESS` quá 10 phút rồi reserve lại; kiểm document DONE hết hạn 24 giờ | Hai request concurrent: một 200, một 409 `JOB_07`; action đúng 1 lần, một reservation duy nhất. IN_PROGRESS quá 10 phút được reserve lại dù TTL cleanup trễ; DONE có expiry 24 giờ. |
| TC-B5-10 — Idempotency khi action/complete lỗi | integration / P1 | Idempotency store spy | Cho action reject; thử lại cùng key. Ca riêng: action thành công, `complete()` reject | Action lỗi trả lỗi, reservation được release và lần thử sau có thể chạy; nếu `complete()` lỗi sau action thành công thì không gọi `release()` để tránh lặp side effect. Không giả định status/errorCode cho lỗi hạ tầng chưa được plan chốt. |
| TC-B5-11 — Che header và secret trong response job | HTTP / P0 | Job có `target.headers` `Authorization: Bearer fake-h`, `X-Api-Key: fake-k`, `X-Note: n` | GET detail và list; PUT lại nguyên body nhận được | Hai header nhạy cảm là `***`, `X-Note` giữ nguyên; sau PUT giá trị trong DB vẫn là `fake-h`, `fake-k`; audit log `before/after` cũng đã che. |

## B6 — Module job-run

| ID / Tên | Loại / Ưu tiên | Điều kiện đầu | Bước + dữ liệu | Kết quả mong đợi |
|---|---|---|---|---|
| TC-B6-01 — Quyền enqueue run thủ công | HTTP / P0 | Scheduler fake sẵn sàng; job enabled | POST `/v1/admin/job-configs/fake-job-1/actions/run` với không token, `OTHER_ROLE`, `JOB_VIEWER` (403), `JOB_OPERATOR`; header `Idempotency-Key: fake-run-key-1` | 401 `COMMON_401`; 403 `COMMON_403`; role đúng 200, `data.status=STARTED`, có `jobRunId`; scheduler enqueue đúng 1 lần với runId đó. |
| TC-B6-02 — Quyền đọc lịch sử run | HTTP / P0 | Seed run giả | GET `/v1/admin/job-configs/fake-job-1/runs` không token, `OTHER_ROLE`, `JOB_VIEWER` | 401 `COMMON_401`; 403 `COMMON_403`; role đúng 200 với `PageResponse`, mặc định size 10. |
| TC-B6-03 — Status, body và retry target | integration / P0 | Job URL giả; retry bật, maxAttempts=3, retryOnStatusCodes `[502]` | Ca A target trả 502 rồi 200; ca B trả 400; ca C trả 302/404/500 body `plain`; ca D trả body text 200 | A có 2 outbound và run SUCCESS; B chỉ 1 outbound, run FAILED; C mọi status được adapter trả, run FAILED và DB lưu status/body; D SUCCESS và DB body là chuỗi. FAILED không để status RUNNING. |
| TC-B6-04 — Header precedence và body job | integration / P0 | SERVICE target default `X-Order=service`; job `X-Order=job`, auth giả và inject context bật | Chạy POST với body `{x:1}`; chạy GET/HEAD có body `{x:1}`; giả lập service disabled | POST outbound có `X-Order=job`, auth header và `X-Job-Run-Id`, `X-Correlation-Id`, `Idempotency-Key=job-run:<runId>`; GET/HEAD không body. Service disabled tạo run SKIPPED, outbound 0, retry 0. |
| TC-B6-05 — JOB_06 và Redis không chặn run | integration / P0 | Ca 1 scheduler unavailable; ca 2 scheduler hoạt động, Redis publisher reject | POST run ở ca 1; execute job thành công ở ca 2 khi Redis lỗi | Ca 1 trả 503 `JOB_06`, không tạo/enqueue run mới. Ca 2 run vẫn SUCCESS, target outbound 1; lỗi publish không làm run thất bại. |
| TC-B6-06 — Timeout và response quá cỡ làm run kết thúc | integration / P0 | Retry bật, maxAttempts=3; fake target timeout tức thời mỗi attempt; response limit 16 MiB | Ca A adapter trả `TargetRequestError(TIMEOUT)` ở mọi lần; ca B trả body 16 MiB + 1 byte | Ca A có đúng 3 outbound, run FAILED; ca B ném TOO_LARGE, đúng 1 outbound, run FAILED (không retry), không còn RUNNING. |
| TC-B6-07 — Audit, last-run và query allowlist | integration / P1 | Mongo test + scheduler fake | Enable/disable/delete job bằng actor `fake-user-1`; chạy run SUCCESS; query history sort `startedAt,desc` và sort `unknown,asc` | Audit lưu `created_by`/`updated_by` dạng chuỗi userId; last-run status/time khớp; sort allowlist nhận, sort lạ 400 `COMMON_400` với `data.errors`; không có query Mongo thô từ client. |
| TC-B6-08 — Không chạy đôi | integration / P0 | Run `PENDING`; các run `SUCCESS`, `FAILED`, `SKIPPED`, `TIMEOUT`, `CANCELED`, `RUNNING` | Gọi `executeRun` hai lần đồng thời cho run `PENDING`; gọi một lần cho mỗi trạng thái còn lại | Run `PENDING`: đúng 1 outbound. Các run khác: 0 outbound, document không đổi. |
| TC-B6-09 — Run bị bỏ qua hoặc thiếu service | integration / P0 | Job disabled; job soft delete; job trỏ service không tồn tại | Chạy `SCHEDULED` và `MANUAL` cho job disabled; chạy job đã xóa; chạy job thiếu service | Disabled + `SCHEDULED`: `SKIPPED` lý do `JOB_CONFIG_DISABLED`, outbound 0. Disabled + `MANUAL`: vẫn gọi 1 lần. Đã xóa: `SKIPPED` `JOB_CONFIG_DELETED`. Thiếu service: run `FAILED` (`SERVICE_NOT_FOUND`), outbound 0. |
| TC-B6-10 — Cắt response lưu vào run | unit / P1 | Target trả chuỗi dài 100000 và 100001 ký tự | Chạy job mỗi ca | 100000: lưu nguyên. 100001: lưu `{truncated:true, originalLength:100001, preview}` với `preview` dài 100000. |
| TC-B6-11 — Header job-context và snapshot request | integration / P0 | `injectJobContext=true`, job tự đặt `x-job-run-id: spoof`, auth `SECRET_REF`, retry 2 lần | Target trả 502 rồi 200 | Cả hai lần gọi có cùng `X-Job-Run-Id`, `X-Correlation-Id`, `Idempotency-Key=job-run:<runId>`, không còn giá trị `spoof`; `request.headers` lưu trong run che header auth và header nhạy cảm, không có secret giả nào ở dạng rõ. |
| TC-B6-12 — Khoảng chờ retry | unit / P1 | `initialDelayMs=1000`, `maxDelayMs=3000`, `maxAttempts=4`, clock giả | Chạy với `FIXED` rồi `EXPONENTIAL` | `FIXED`: 1000, 1000, 1000 ms. `EXPONENTIAL`: 1000, 2000, 3000 ms (bị chặn trần). |
| TC-B6-13 — Sự kiện tiến độ lên Redis | integration / P0 | Redis fake ghi publish | Chạy một job thành công và một job thất bại | Channel `trade-bot:realtime:progress`; `taskType=JOB_EXECUTION`, `taskId=runId`, `originInstanceId=job-service`; thành công: step `JOB_STARTED`, `CALLING_API`, `JOB_SUCCEEDED`; thất bại kết thúc bằng `JOB_FAILED` với `errorCode=JOB_EXECUTION_FAILED`. |

## B7 — Agenda, composition root và bỏ code cũ

| ID / Tên | Loại / Ưu tiên | Điều kiện đầu | Bước + dữ liệu | Kết quả mong đợi |
|---|---|---|---|---|
| TC-B7-01 — Prepare không chạy job và index sẵn sàng | integration / P0 | Mongo test có job overdue; Agenda fake/được trỏ test DB | Gọi `prepare(handler)` và chờ ready | Tạo index unique `agenda_manual_run_id_unique`; handler chưa được gọi (0 run); readiness chưa thành UP trước `ensureIndexes()`. |
| TC-B7-02 — Không catch-up, không chạy đôi sau resync | integration / P0 | Agenda DB có lịch rơi đúng trong thời gian scheduler dừng; bật scheduler sau khi resync | Dừng scheduler qua thời điểm lịch; khởi động, resync; đợi qua một tick kế tiếp | Lịch đã rơi bị bỏ qua (0 run bù); lịch kế tiếp tạo đúng 1 run. Gọi sync cùng config lặp lại vẫn chỉ có 1 repeating job trong `agenda_jobs`. |
| TC-B7-03 — Nhận agenda document cũ và enqueue idempotent | integration / P0 | DB có document legacy `CALL_EXTERNAL_API_JOB`, `data:{configId:"fake-job-1",triggerType:"MANUAL",runId:"fake-run-1"}` chưa chạy; run `PENDING` tương ứng | Start scheduler; gọi enqueue cùng config/runId hai lần | Document cũ được xử lý đúng 1 lần; không có agenda job thứ hai cho cùng runId; target outbound 1. |
| TC-B7-04 — Drain và restart an toàn | integration / P0 | Một handler giả chạy 100 ms; ca riêng handler chưa xong sau 25 giây | Gọi `stop()` khi handler đang chạy; sau đó restart scheduler | Handler ngắn hoàn tất trước stop/unlock; không chạy song song bản thứ hai. Ca quá deadline: drain dừng ở tối đa 25 giây, log warn có runId; trạng thái bị cắt có thể còn RUNNING đúng giới hạn đã ghi, không tuyên bố tự phục hồi. |
| TC-B7-05 — Mode, probe và route đã gỡ | HTTP / P0 | Build app với Mongo ping fake; thử `JOB_APP_MODE=api` và `worker` | `api`: gọi run thủ công; `worker`: gọi `/actuator/health/liveness` ở management port và `/v1/admin/job-configs` ở API port; Mongo ping fail; gọi `/v1/quant-backtest`, `/internal/v1` | `api`: run trả 503 `JOB_06`. `worker`: management port trả `UP`, route nghiệp vụ không đăng ký (không 2xx). Ping fail: readiness `DOWN`, liveness `UP`. Route quant/internal không trả 2xx. Response API có `x-content-type-options: nosniff`. |
| TC-B7-06 — Resync khi khởi động | integration / P0 | 1 job enabled, 1 disabled, 1 đã xóa; `agenda_jobs` rỗng | Khởi động ở mode `all` hai lần | Đúng 1 repeating job (job enabled) sau cả hai lần; job disabled/đã xóa không có lịch. |

## B8 — Script chuyển đổi dữ liệu

| ID / Tên | Loại / Ưu tiên | Điều kiện đầu | Bước + dữ liệu | Kết quả mong đợi |
|---|---|---|---|---|
| TC-B8-01 — Dry-run chỉ báo cáo | migration / P0 | Bản sao dump test; snapshot collections/indexes; khóa test | Chạy script không có `--apply` | Exit 0 nếu `problems=[]`; report có counters/arrays theo interface; snapshot document và index trước/sau giống hệt, gồm secret ciphertext. |
| TC-B8-02 — Re-encrypt và chạy lại | migration / P0 | Dump có 2 secret giả mã hóa khóa `0x07 × 32`; test thêm secret mã hóa bằng `legacyKey` dạng base64 và secret legacy key dạng 32-char UTF-8 | Chạy `--apply` với khóa mới giả và legacyKey; giải mã bằng khóa mới; chạy `--apply` lần hai | Lần một re-encrypt mọi secret giải mã được; từng secret giải mã bằng khóa mới cho đúng plaintext giả. Lần hai báo 0 thay đổi, ciphertext và document không đổi. |
| TC-B8-03 — Audit fields, actor và index | migration / P0 | Fixture audit có `createdBy.userId`, actor object, thiếu actor; index cũ dùng createdAt/updatedAt | Chạy `--apply`; kiểm tra document và `getIndexes()` | `created_by`/`updated_by` là chuỗi userId; actor thiếu thành `service-account-job-service`; `deletedBy`/audit actor object chuyển sang userId string; index field thời gian cũ bị drop, index đích theo `created_at`/`updated_at` tồn tại. |
| TC-B8-04 — Vô hiệu job không tương thích và blocker nguyên tử | migration / P0 | Dump có quant job, auth `BASIC`/`API_KEY`/`KEYCLOAK_CLIENT_CREDENTIALS`, secret không giải mã được đang được job/service enabled dùng | Chạy dry-run rồi `--apply` trên fixture có blocker | Dry-run liệt kê job trong `disabledJobs`, blockers và vấn đề; khi blocker khác rỗng, `--apply` ghi 0 thay đổi trên mọi collection/index. Không xóa document `quant_*`; không tự migrate job không tương thích thành job chạy được. |
| TC-B8-05 — Secret lỗi và tokenField không hợp lệ | migration / P0 | Dump có một secret không giải mã được nhưng không được cấu hình enabled dùng; một secret dùng `tokenField=refresh_token`; một secret hợp lệ độc lập | Chạy `--apply`, kiểm cả output, exit code và DB | Secret không đọc được được liệt kê trong `problems`, giữ nguyên; secret hợp lệ khác vẫn migrate; `problems` khác rỗng làm CLI exit 1. Secret tokenField khác `access_token` được report, không âm thầm đổi field. |
| TC-B8-06 — Báo header bị strip và chuyển đổi idempotent | migration / P1 | Job/service headers có `traceId`, `userId`, `username`; dump migration đã apply thành công | Dry-run/apply, kiểm report và document; chạy lần hai | `strippedHeaders` liệt kê các header bị loại; script **chỉ báo cáo**, không xóa header đã cấu hình (core mới bỏ chúng lúc gọi); lần hai không đổi gì, `strippedHeaders` vẫn được liệt kê. `problems`, `blockers`, `disabledJobs` là danh sách mã/định danh, không chứa secret plaintext. |
| TC-B8-07 — Apply thật khi không có blocker | migration / P0 | Dump có 1 job `quant-*`, 1 job auth `BASIC`, 1 job hợp lệ, mỗi job có document `agenda_jobs`; không có blocker | Chạy `--apply` | Job `quant-*` và `BASIC` thành `enabled=false`, document agenda của chúng bị xóa, có trong `disabledJobs`; job hợp lệ và lịch của nó giữ nguyên; collection `quant_*` và `job_runs` không mất document. |

## B9 — Deploy và cấu hình

| ID / Tên | Loại / Ưu tiên | Điều kiện đầu | Bước + dữ liệu | Kết quả mong đợi |
|---|---|---|---|---|
| TC-B9-01 — Tên biến, ConfigMap và fail-fast | deploy / P0 | Đọc `config.env` không đọc file secret thật; test parser nhận giá trị giả | Assert `APP_NAME=job-service`, `CONTEXT_PATH=/job-service`, `MONGODB_DB=job-service`, `LOG_HTTP_BODY=false`, `LOG_LEVEL=info`, `OAUTH2_AUDIENCE=job-service`; parse cấu hình đầy đủ bằng `createCoreProperties`, `createMongoProperties`, `JobProperties` | Tên giá trị đúng; có `JOB_SCHEDULER_ENABLED=true`, `LOG_ELASTIC_ENABLED=true`, `LOG_ELASTIC_URL`, `OAUTH2_ISSUER_URI`, `OAUTH2_FORWARDED_IDENTITY=false`, `CORS_ALLOWED_ORIGINS=https://devtool.169.58.153.62.nip.io`, đủ 3 `OPENAPI_*`, `HTTP_BODY_LIMIT=10mb`; không có alias `PORT`, `BASE_PATH`, `API_TOKEN`. Missing Mongo/key làm app không khởi động. |
| TC-B9-02 — Secret refs, cổng và pod hardening | deploy / P0 | Manifest test với giá trị secret giả; không dump Secret | Kiểm `deployment.yaml`, `secret.keys`, `secret.example.env`, Dockerfile | `MONGODB_URI`, `REDIS_URL`, Elastic credentials, `JOB_SECRET_ENCRYPTION_KEY` đều qua `secretKeyRef`; manifest mẫu để trống giá trị khóa, `secret.keys` nêu đúng key; không mount `keycloak-secret`. Port 8080/8081; management không vào Ingress; termination grace 45s, preStop 5s, probes đúng endpoint, selector `app: ${SERVICE_NAME}`, elastic-ca mount, run non-root UID/GID 1000, memory request=limit 1Gi, `NODE_OPTIONS=--max-old-space-size=768`; Docker chạy `dist/main.js`, không chứa npm token. |
| TC-B9-03 — Build/template và Jenkins quyền tối thiểu | deploy / P1 | Có Docker/Helm trong môi trường xác minh; chart test | Build image; `helm template`; kiểm Jenkinsfile/Role/Service/Ingress | Build thành công hoặc ghi “chưa kiểm” nếu thiếu Docker; image tag theo commit, không `latest`; Jenkinsfile gọi `beServicePipeline`; Role có `get job-service-secret` và quyền ServiceMonitor. Service `80→http`; Ingress chỉ `/job-service/v1`; actuator không public. |
| TC-B9-04 — Token không hợp lệ | HTTP / P0 | App test với JWKS giả | Gọi `GET /v1/admin/job-configs` với token sai `aud`, hết hạn, sai issuer, chuỗi token tĩnh cũ; gọi thêm với token người dùng kèm header `userId: fake-other` rồi tạo job | Bốn ca đầu 401 `COMMON_401`; ca cuối `created_by` là `sub` của token, không phải `fake-other`. |
| TC-B9-05 — CORS và Swagger production | HTTP / P1 | `NODE_ENV=production`, origin cho phép là devtool | Preflight từ `https://evil.invalid`; gọi đường dẫn Swagger/OpenAPI | Không có `access-control-allow-origin` cho origin lạ; tài liệu API không truy cập được. |
| TC-B9-06 — Không lộ secret trong log | integration / P0 | Logger ghi vào bộ nhớ, `LOG_HTTP_BODY=false` | Tạo secret giả, chạy job `SECRET_REF`, ép một lỗi lấy token | Log không chứa `value`, `clientSecret`, token giả hay body request/response. |

## C1 — Web consumer

| ID / Tên | Loại / Ưu tiên | Điều kiện đầu | Bước + dữ liệu | Kết quả mong đợi |
|---|---|---|---|---|
| TC-C1-01 — Đọc response data không bọc envelope nghiệp vụ | integration / P0 | HTTP fake trả response chuẩn `{status:200,data:{code:"fake-service-1",...}}` và options `{status:200,data:[...]}` | Chạy spec API service-target và secrets; mock GET/create/update target và options của hai API | get/create/update unwrap DTO trực tiếp, map đúng row; options map từng phần tử mảng; không truy cập `.serviceTarget`/`.options`; test pass với shape mới và fail nếu bọc lại shape cũ. |

## C2 — server-install và quyền Jenkins

| ID / Tên | Loại / Ưu tiên | Điều kiện đầu | Bước + dữ liệu | Kết quả mong đợi |
|---|---|---|---|---|
| TC-C2-01 — Secret key mới không làm mất credential hiện hữu | deploy / P0 | Chỉ dùng fixture secret test; không mở manifest hay file `.env` thật | Kiểm mẫu có `JOB_SECRET_ENCRYPTION_KEY` rỗng và còn `API_TOKEN`; review hướng dẫn patch-only; render chart Jenkins | Mẫu cảnh báo không apply nguyên file lên Secret đang chạy và chỉ patch thêm key; chưa tới C5 thì không xóa `API_TOKEN`. Role Jenkins có quyền đọc đúng `job-service-secret` và ServiceMonitor; không in secret value. |

## C3 — Diễn tập runbook

| ID / Tên | Loại / Ưu tiên | Điều kiện đầu | Bước + dữ liệu | Kết quả mong đợi |
|---|---|---|---|---|
| TC-C3-01 — Diễn tập trên DB riêng và thử restore ngược | thủ công / P0 | Có dump giả/sanitized, DB riêng; image tag mới/cũ ghi nhận; scheduler mặc định tắt trong rehearsal | Restore dump sang DB riêng; chạy dry-run, `--apply`, `--apply` lần hai; chạy image mới với `JOB_SCHEDULER_ENABLED=false`; thử `mongorestore --drop` từ dump ban đầu; kiểm tên key/config nhưng không đọc giá trị | Dry-run không đổi DB; apply thành công; apply lần hai zero changes; app mới probe UP, không phát scheduled run; restore ngược khôi phục snapshot cũ. Nếu bất kỳ bước nào fail thì rehearsal FAIL và không mở cutover. |

## C4 — Cutover và rollback

| ID / Tên | Loại / Ưu tiên | Điều kiện đầu | Bước + dữ liệu | Kết quả mong đợi |
|---|---|---|---|---|
| TC-C4-01 — Cutover dữ liệu và xác minh consumer/job | thủ công / P0 | TC-C3-01 PASS; cửa sổ bảo trì; image tag cũ/new ghi nhận; token người dùng thật lấy lúc chạy (không ghi vào tài liệu); không có RUNNING run | Patch thêm khóa mới; xác nhận 0 run RUNNING; scale job-service về 0 và chờ 0 pod; mongodump; chạy migration dry-run và đọc report `problems/blockers/strippedHeaders/disabledJobs`; chỉ khi `blockers` rỗng mới `--apply` (`problems` còn lại phải được xem và chấp nhận); deploy job-service + web; rollout status; probe; mở màn service; POST run với `Idempotency-Key: cutover-1`; quan sát `tradebot-tick` đủ một lịch | Không có pod cũ đồng thời ghi DB; dump có trước migrate; rollout/probe UP, log `JOB_SCHEDULER enabled=true`; web nhận DTO/options shape mới; run tay 200/STARTED, target outbound 1; `tradebot-tick` chạy đúng 1 lần trong kỳ lịch; logs vào `logs-job-service-default`. Report có blocker hoặc `--apply` lỗi thì dừng trước deploy. |
| TC-C4-02 — Rollback đầy đủ, không chỉ rollout undo | thủ công / P0 | Mô phỏng rollout mới fail sau khi dữ liệu migrate; giữ dump và manifest/config cũ; không dùng secret thật trong report | Scale mới về 0, xác nhận hết pod; restore dump bằng `mongorestore --drop`; áp lại manifest/ConfigMap/Service/Ingress cũ; deploy image tag cũ của job-service và web; probe và kiểm dữ liệu | Pod cũ chạy trên schema cũ và probe UP; cấu hình/cổng/secret refs cũ được phục hồi tường minh; `rollout undo` đơn lẻ không được coi là rollback đầy đủ. Run phát sinh sau khi mở lại trước rollback bị mất là hậu quả đã nêu, không được báo còn nguyên. |

## C5 — Dọn dẹp sau ổn định

| ID / Tên | Loại / Ưu tiên | Điều kiện đầu | Bước + dữ liệu | Kết quả mong đợi |
|---|---|---|---|---|
| TC-C5-01 — Xóa credential và ingress quant cũ | deploy / P1 | Đã ổn định ít nhất 7 ngày; xác nhận rollback về pod cũ không còn cần `API_TOKEN` | Kiểm manifest mẫu và Secret trên cluster bằng tên key/metadata, không in value; xóa `API_TOKEN`, `quant-backtest-secret`, `quant-backtest-ingress-tls` nếu tồn tại | Không còn `API_TOKEN` ở manifest/Secret; quant secret và ingress vắng mặt; `JOB_SECRET_ENCRYPTION_KEY` cùng các secret mới vẫn tồn tại; không xóa collection `quant_*` trong Mongo. |

## Truy vết spec → test case

| Yêu cầu spec | Test case |
|---|---|
| Mục 2, 5, 6 — chuẩn API/core, contract data, 200/204, mã lỗi, CORS, target HTTP | TC-A1-01–05, TC-A2-01–02, TC-B2-03–09, TC-B3-01–06, TC-B4-01–07, TC-B5-01–10, TC-B6-01–07 |
| Mục 5 — chống chạy đôi, cắt response, header job-context, Redis, resync | TC-B6-08–13, TC-B7-06, TC-B5-11 |
| Mục 2, 5 — gate kiểm tra, token, CORS, Swagger, log | TC-B1-03, TC-B9-04–06 |
| Mục 8 — tắt job không tương thích | TC-B8-07 |
| Mục 4 — bỏ quant routes/logic, giữ collection `quant_*` | TC-B7-05, TC-B8-04, TC-C5-01 |
| Mục 5 — role, pagination, status, mask, idempotency, audit, ports/config | TC-B3-01–06, TC-B4-01–07, TC-B5-01–10, TC-B6-01–07, TC-B7-05, TC-B9-01–03 |
| Mục 7 — caller sửa contract/web/deploy | TC-A1-01–03, TC-A2-01–02, TC-C1-01, TC-C2-01 |
| Mục 8 — migration, lịch bỏ qua, cutover/rollback | TC-B7-02–04, TC-B8-01–06, TC-C3-01, TC-C4-01–02 |
| Mục 9 — legacy Mongoose documents và indexes | TC-B1-01, TC-B5-06, TC-B7-01, TC-B8-03 |
| Mục 10 — cấu hình/bootstrap, Mongo readiness, shutdown, security headers | TC-B2-01, TC-B7-01, TC-B7-04–05, TC-B9-01–03 |
| Mục 11 — test gate, permission matrix, migration rehearsal | TC-B3-01–04, TC-B4-01–05, TC-B5-01–05, TC-B6-01–02, TC-C3-01 |

## Chỗ plan/spec mơ hồ hoặc mâu thuẫn

- **Mã lỗi not-found (đã rõ, ghi để tránh nhầm):** `GET/PUT/DELETE` một secret hoặc service không tồn tại trả 404 `COMMON_404`; job/target **tham chiếu** tới secret hoặc service không tồn tại trả 400 `JOB_03`/`JOB_01`.
- **Service check:** giữ hành vi hiện tại (`serviceCheck.ts`): HTTP 200, `data={ok,status,latencyMs,error}`, không trả body của target; `error` là `SECRET_UNAVAILABLE`, gợi ý 401, "redirects are not followed", `HTTP n` hoặc mã lỗi mạng.
- **Cron/timeout/độ dài:** plan yêu cầu chuyển test legacy nhưng không liệt kê toàn bộ field limit. Các ngưỡng ở TC-B4-07/TC-B5-06 lấy từ schema code hiện tại; cần so lại với fixture/test legacy sau refactor nếu schema mới được chủ ý thay đổi.
- **Độ dài mô tả job:** schema legacy hiện không đặt giới hạn `description`; plan không chốt giới hạn mới. Không thể đặt expected max-length cho mô tả job trước khi thống nhất schema đích.
- **Idempotency:** plan nói fingerprint/body khác trả `JOB_05`, scope là `METHOD:path`, nhưng không định nghĩa canonicalization JSON, key length/character limits, TTL của lỗi `complete()` khi action đã thành công, hay status của lỗi store. TC-B5-10 không áp đặt status; cần chốt recovery cho lỗi `complete()` trước release.
- **Response quá cỡ và thời gian:** giới hạn adapter 16 MiB rõ, nhưng plan không chốt nội dung `errorMessage`, status/errorCode HTTP của run lỗi TOO_LARGE, và timeout có được retry trong mọi cấu hình hay không. Case chỉ chốt loại lỗi, số outbound theo policy và trạng thái run.
- **Agenda misfire:** spec nói lịch rơi lúc dừng bị bỏ qua; Agenda có `misfirePolicy` trong model nhưng không nói cách ánh xạ/đặt option của Agenda. TC-B7-02 kiểm theo kết quả nghiệp vụ “không chạy bù”, chưa chỉ định cấu hình thư viện.
- **Rollback đầy đủ:** spec nói restore dump + image cũ, plan/runbook nói cần phục hồi cả manifest, ConfigMap, Service, Ingress và lưu ý secret mới không tự được rollback. Quy trình xử lý giá trị khóa mới sau rollback chưa mô tả đủ; TC-C4-02 chỉ yêu cầu khôi phục refs/config cũ và không ghi/hiển thị giá trị secret.
- **Deploy/CORS:** cấu hình production chỉ cho origin devtool, đồng nghĩa web local trỏ API production bị chặn theo chủ ý. Không có test local-origin thành công; chỉ nên thêm nếu policy CORS được đổi.
