# NC — Test case core lib Node.js 1.0.0 (`develop-tool-nodejs-core-lib`)

## Quy ước chạy

- Đối tượng: `libs/develop-tool-nodejs-core-lib`, từ `0.1.0` (package phẳng) lên `1.0.0` (npm workspaces `packages/core-*`).
- Tài liệu chuẩn:
  - **Parity** = `docs/standards/specs/nodejs-core-lib-java-parity-refactor.md`.
  - **Module** = `docs/standards/specs/modules/node/core-<tên>.md`.
  - **Plan** = `docs/superpowers/plans/2026-12-04-core-node-1-0-0.md`.
  - **Rule Keycloak** = `docs/standards/rules/be-keycloak-authorization-rules.md`.
  - **Rule Node** = `docs/standards/rules/backend-nodejs-coding-rules.md`.
- Lệnh chạy chung: `npm test` (`node --test --import tsx "src/**/*.test.ts"`, hoặc từng `packages/core-*` sau khi tách workspace) và `npm run build` (`tsc`).
- Phần lớn case là test tự động (JUnit-tương đương: `node:test`). Cột `Loại chạy`:
  - `unit`: một package, không mạng, không Mongo.
  - `http`: dựng app Express bằng `createApplication` + `supertest`/`fetch` trên cổng ngẫu nhiên.
  - `mongo`: cần MongoDB thật (Testcontainers hoặc `mongodb-memory-server` chỉ dùng trong test của core, không phải fallback runtime).
  - `repo`: kiểm tra cấu trúc repo, `package.json`, tarball, import graph.
  - `contract`: so với fixture sinh từ **core Java 1.0.0 thật** ở `contracts/java-parity/` (Parity 9.4). Fixture viết tay từ Node.js không tính là bằng chứng.
- **Chuẩn test theo Rule Node 14.1** (áp dụng cho mọi case):
  - Dùng `node:test` và `node:assert/strict`; tên test mô tả hành vi, không chỉ tên method.
  - Inject clock và ID generator, không `sleep` tuỳ ý để chờ event; test độc lập, không phụ thuộc thứ tự; không mock private method; không phụ thuộc API hay credential thật.
  - Mỗi bug sửa có regression test; không sửa test để hợp thức hoá bug.
  - Tên file test dùng PascalCase cùng tên class/type (`RequestContextFilter.test.ts`) theo Rule Node 4.1; đặt cạnh file production hoặc trong `test/` của từng package.
  - Domain/util: không DB, không mạng. Application: fake/mock port, kiểm success/not-found/conflict/error/cancel. Adapter HTTP: local mock server, kiểm timeout, retry, response sai, dịch lỗi.
- Token test: dùng `createTestJwks()`, `jwtWithRoles(...)`, `createTestSecurityConfig()` từ `core-security/testing` (Module core-security §4). Không dùng token Keycloak thật.
- Envelope thành công: `{traceId, path, status, data}`. Envelope lỗi: `{traceId, path, status, errorCode, errorMessage}`. Field null/undefined bị bỏ. `path` gồm context path.
- **Trạng thái hiện tại (2026-12-07):** core vẫn là `0.1.0`, `src/` phẳng, lỗi theo Problem Details (RFC 7807), chưa có `packages/`, chưa có `contracts/java-parity/`. Mọi case ghi `BLOCKED` tới khi Plan core Node 1.0.0 xong phần package tương ứng. Thay đổi chưa commit `src/errors/problemDetails.ts` đi ngược envelope đã chốt; case NC-001, NC-002 sẽ bắt lỗi này.
- Các điểm spec còn mở (Parity 14) được đánh dấu `(chờ chốt)`; kết quả mong đợi ghi theo đề xuất, đổi khi chủ dự án chốt khác.

### Bảng test data dùng chung

| Tên | Giá trị |
|---|---|
| `APP_NAME` | `nc-test-service` |
| `CONTEXT_PATH` | `/nc-test-service` |
| `OAUTH2_ISSUER_URI` / `OAUTH2_AUDIENCE` | `https://kc.test/realms/nc` / `nc-test-service` |
| `PUBLIC_ROUTES` mặc định | `/v1/public/**` |
| Instant có lẻ giây | `2026-12-03T10:00:00.120Z` |
| Instant không lẻ giây | `2026-12-03T10:00:00Z` |
| Service account | `preferred_username = service-account-ai-agent-mcrs` |

---

## 1. `core-common`

### NC-001 `ApiResponse.ok` và envelope thành công
- Ưu tiên: P0 · Loại: Pos · Loại chạy: contract
- Spec: Module core-common §3; Parity 9.1, B.6.1 · Plan: Task `core-common`
- Điều kiện trước: fixture `success-200` sinh từ core Java.
- Bước:
  1. Tạo `ApiResponse.ok({id: "run-1", status: "QUEUED"})`, gửi qua `sendResponse` trên route `GET /v1/x` với `CONTEXT_PATH=/nc-test-service`.
     → Mong đợi: HTTP 200; body bằng fixture: `traceId` khác rỗng, `path = "/nc-test-service/v1/x"`, `status = 200`, `data = {...}`.
  2. Kiểm tra tập key của body.
     → Mong đợi: đúng `traceId, path, status, data`; không có `success`, `message`, `timestamp`, `errorCode`, `errorMessage`.
  3. `ApiResponse.ok` không nhận tham số status.
     → Mong đợi: kiểu TypeScript không cho truyền status (test kiểu bằng `// @ts-expect-error`).
- Không được xảy ra: body theo Problem Details (`type`, `title`, `detail`, `instance`); `status` là chuỗi.
- Tự động hoá: `core-common/response/ApiResponse.test.ts`, `core-web/response/ResponseWriter.test.ts`.

### NC-002 Envelope lỗi bỏ field null
- Ưu tiên: P0 · Loại: Pos · Loại chạy: contract
- Spec: Parity 9.1, 9.4 (`400/401/403/404/409/502/500`) · Plan: Task `core-common`, `core-web`
- Bước:
  1. Ném lần lượt `ValidationException`, `UnauthorizedException`, `ForbiddenException`, `NotFoundException`, `ConflictException`, `ExternalServiceException` (mỗi lỗi với `CommonErrorCode` tương ứng) từ route test.
     → Mong đợi: HTTP 400/401/403/404/409/502; `errorCode` = `COMMON_400/401/403/404/409/502`; `status` bằng HTTP status; không có `data` (trừ 400 có `errors`, xem NC-003).
  2. Ném `new Error("boom: secret=abc")`.
     → Mong đợi: HTTP 500; `errorCode = "COMMON_500"`; `errorMessage` là message chung, không chứa `boom` hay `secret`.
  3. So từng body với fixture Java tương ứng.
     → Mong đợi: bằng nhau theo từng field trừ `traceId`.
- Không được xảy ra: field `null` xuất hiện trong JSON; stack hoặc `cause` trong body.
- Tự động hoá: `core-web/error/GlobalExceptionHandler.contract.test.ts`.

### NC-003 `ValidationException` kèm `errors[]`
- Ưu tiên: P0 · Loại: Pos/Neg · Loại chạy: http
- Spec: Module core-common §3 (`ValidationException`) · Plan: Task `core-common`
- Bước:
  1. Ném `ValidationException(CommonErrorCode.COMMON_400, "invalid", [{field: "size", code: "PARAM_OUT_OF_RANGE", message: "too big", allowed: [1, 100]}])`.
     → Mong đợi: 400; `data.errors = [{field, code, message, allowed}]`.
  2. Ném `ValidationException` với `errors = []` hoặc không truyền.
     → Mong đợi: 400; body không có `data`.
- Không được xảy ra: `data.errors = []` trong body.
- Tự động hoá: `core-common/error/ValidationException.test.ts`, kèm test handler.

### NC-004 Mã lỗi riêng của service với status ngoài bảng (424)
- Ưu tiên: P0 · Loại: Pos · Loại chạy: http/contract
- Spec: Parity 8.1; B.6.2; Parity 9.4 hàng "Mã riêng... 424" · Plan: Task `core-common`
- Bước:
  1. Khai báo `AGENT_CONFIG_BLOCKED = {code: "AI_TASK_02", message: "...", status: 424}` và ném `new AppException(AGENT_CONFIG_BLOCKED, "Agent config blocked")`.
     → Mong đợi: HTTP 424; `errorCode = "AI_TASK_02"`; `status = 424`. Không cần thêm exception vào core.
  2. Ném `ConflictException(MA_RIENG_STATUS_409)` và `NotFoundException(MA_RIENG_STATUS_404)`.
     → Mong đợi: status lấy từ `ErrorCode.status`, không bị ép về 409/404 mặc định nếu mã khai báo khác.
- Không được xảy ra: mã riêng bị đổi thành `COMMON_*`; core chứa mã của service.
- Tự động hoá: `core-web/error/ExceptionResolver.test.ts`.

### NC-005 `PageResponse` đúng hình dạng và tính toán
- Ưu tiên: P0 · Loại: Pos/Bnd · Loại chạy: contract
- Spec: Parity 9.2, B.6.3; Module core-common §3 · Plan: Task `core-common`
- Bước:
  1. `PageResponse.from(items, {page: 0, size: 10}, 25)`.
     → Mong đợi: `{data: [...], metadata: {totalPages: 3, totalElements: 25, size: 10, currentPage: 0}}` lồng trong `data` của envelope.
  2. Trang rỗng (`totalElements = 0`); trang cuối (`page = 2`, 5 phần tử); trang đầu.
     → Mong đợi: khớp 3 fixture "Page rỗng, page đầu, page cuối"; `totalPages = 0` khi rỗng; `currentPage` 0-based.
  3. `totalElements = 20, size = 10`.
     → Mong đợi: `totalPages = 2` (không làm tròn thừa).
- Không được xảy ra: field `items`, `page`, `limit`, `total` (hình dạng cũ của sdk); `currentPage` 1-based.
- Tự động hoá: `core-common/response/PageResponse.test.ts`.

### NC-006 `TimeUtils.formatInstant` giống Jackson `ISO_INSTANT`
- Ưu tiên: P1 · Loại: Bnd · Loại chạy: contract
- Spec: Parity 9.1; Module core-common §3 · Plan: Task `core-common`
- Bước:
  1. Format `2026-12-03T10:00:00.120Z` và `2026-12-03T10:00:00Z`.
     → Mong đợi: `"2026-12-03T10:00:00.120Z"` và `"2026-12-03T10:00:00Z"` (bỏ phần lẻ khi bằng 0).
  2. Format một Date có offset múi giờ máy khác (`TZ=Asia/Ho_Chi_Minh`).
     → Mong đợi: luôn UTC `Z`.
  3. Format `new Date(NaN)`.
     → Mong đợi: ném lỗi rõ ràng, không trả `"Invalid Date"`.
- Tự động hoá: `core-common/util/TimeUtils.test.ts`.

### NC-007 `JsonCodec` đường lỗi
- Ưu tiên: P1 · Loại: Neg · Loại chạy: unit
- Spec: Module core-common §3, §4, §5 · Plan: Task `core-common`
- Bước:
  1. `fromJson("{bad", schema)`.
     → Mong đợi: ném `ValidationException`; không trả `undefined`.
  2. `fromJson('{"a":1}', schemaYeuCauB)` sai schema.
     → Mong đợi: ném `ValidationException`.
  3. `tryParse("{bad")` và `tryParse('{"a":1}')`.
     → Mong đợi: `{ok:false,error}` và `{ok:true,value:{a:1}}`.
  4. `convert(value, schema)` với value sai kiểu.
     → Mong đợi: ném `ValidationException`.
- Không được xảy ra: ép `as T` mà không validate.
- Tự động hoá: `core-common/util/JsonCodec.test.ts`.

### NC-008 `core-common` thuần, không phụ thuộc framework
- Ưu tiên: P1 · Loại: Reg · Loại chạy: repo
- Spec: Module core-common §1; Parity B.3.1 · Plan: Task kiến trúc
- Bước:
  1. Quét import của `packages/core-common/src/**`.
     → Mong đợi: không import `express`, `zod`, `mongodb`, `jose`, `node:async_hooks` (đọc context ngầm).
  2. Kiểm tra `package.json` của `core-common`.
     → Mong đợi: `dependencies` rỗng.
- Tự động hoá: `ArchitectureRules.test.ts` (quét import) hoặc `dependency-cruiser` trong CI.

---

## 2. `core-logging`

### NC-010 RequestContext tách biệt giữa request đồng thời
- Ưu tiên: P0 · Loại: Pos · Loại chạy: http
- Spec: Module core-logging §3, §5; Parity 5, B.4.2 · Plan: Task `core-logging`
- Bước:
  1. Gửi đồng thời 50 request tới route có `await` nhiều cấp, mỗi request mang `traceId` và `userId` riêng (token riêng).
     → Mong đợi: trong controller, `RequestContext.traceId()` và `userId()` luôn bằng giá trị của chính request đó; header `traceId` trong response khớp.
  2. Sau khi một request lỗi trước controller (ví dụ 401), gửi request kế tiếp.
     → Mong đợi: context request sau không mang dữ liệu request trước.
  3. Ngắt kết nối client giữa chừng một request stream.
     → Mong đợi: context được giải phóng, không rò sang request khác.
- Không được xảy ra: lẫn actor/trace; context giữ `Request`, `Response` hoặc token.
- Tự động hoá: `core-logging/context/RequestContext.concurrency.test.ts`.

### NC-011 Job nền không kế thừa actor, dùng `runJob`
- Ưu tiên: P1 · Loại: Pos/Neg · Loại chạy: unit
- Spec: Module core-logging §3; Parity 5.2 · Plan: Task `core-logging`
- Bước:
  1. Trong request của user U, gọi `setTimeout` chạy hàm đọc `RequestContext.userId()` (không qua `runJob`).
     → Mong đợi: ghi nhận hành vi đã chốt: không được dùng actor U cho job; test khẳng định job bọc `RequestContext.runJob(...)` có `isServiceAccount() = true`, `username = service-account-nc-test-service`.
  2. `RequestContext.requireUserId()` ngoài context.
     → Mong đợi: ném lỗi rõ ràng.
- Tự động hoá: `core-logging/context/RunJob.test.ts`.

### NC-012 Redact dữ liệu nhạy cảm
- Ưu tiên: P0 · Loại: Sec · Loại chạy: unit
- Spec: Module core-logging §3, §5 · Plan: Task `core-logging`
- Bước:
  1. Log object có `authorization`, `cookie`, `token`, `password`, `clientSecret`, `apiKey` (đủ biến thể hoa/thường, lồng nhiều cấp, trong mảng).
     → Mong đợi: giá trị bị thay bằng mask; key còn nguyên.
  2. Log chuỗi chứa `Bearer eyJ...`.
     → Mong đợi: không in token.
  3. Log message dạng `EVENT key=value` với key `password`.
     → Mong đợi: value bị mask.
- Không được xảy ra: raw prompt, body, stdout xuất hiện ở log mặc định.
- Tự động hoá: `core-logging/transport/LogRedactor.test.ts`.

### NC-013 Elasticsearch tắt khi thiếu URL; không có URL mặc định
- Ưu tiên: P0 · Loại: Neg · Loại chạy: unit
- Spec: Module core-logging §3, §5; Parity 6 · Plan: Task `core-logging`
- Bước:
  1. Tạo `LoggerFactory` với `LOG_ELASTIC_ENABLED=true` nhưng không có `LOG_ELASTIC_URL`.
     → Mong đợi: transport Elasticsearch không bật; không có kết nối ra ngoài; có cảnh báo cấu hình hoặc từ chối khởi động theo đúng spec của `LoggingProperties` (test ghi lại hành vi đã chọn).
  2. Không đặt biến nào.
     → Mong đợi: chỉ Console bật.
  3. Tìm chuỗi `elasticsearch.103.77.243.66.nip.io` hay bất kỳ IP/host mặc định trong `packages/core-logging/src`.
     → Mong đợi: không có.
  4. Kiểm tra không có biến `LOG_ELASTIC_BASE_URL`, `LOG_ELASTIC_SSL_SKIP_VERIFY`, `LOG_ELASTIC_TIME_ZONE`.
     → Mong đợi: không được đọc.
- Tự động hoá: `core-logging/config/LoggingProperties.test.ts`.

### NC-014 Elasticsearch `_bulk`, batch, retry, queue giới hạn
- Ưu tiên: P1 · Loại: Pos/Bnd · Loại chạy: unit (server giả)
- Spec: Module core-logging §3; Parity 6 · Plan: Task `core-logging`
- Bước:
  1. Server ES giả nhận `_bulk`. Ghi 500 dòng log liên tiếp.
     → Mong đợi: một request `_bulk` tối đa 500 dòng; index/data stream `logs-nc-test-service-default` (không có hậu tố ngày).
  2. Ghi 10 dòng rồi chờ.
     → Mong đợi: gửi sau tối đa 2 giây.
  3. Server giả trả 503 liên tục.
     → Mong đợi: retry có giới hạn, không chặn request HTTP; queue đầy thì bỏ log và đếm số log bị bỏ.
  4. Gọi `LoggerFactory.close()` khi còn log trong queue.
     → Mong đợi: flush trước khi đóng, không treo.
- Không được xảy ra: tùy chọn bỏ qua kiểm tra TLS; log transport làm treo HTTP.
- Tự động hoá: `core-logging/transport/ElasticsearchTransport.test.ts`.

---

## 3. `core-web`

### NC-020 `traceId`: có sẵn, thiếu, không hợp lệ
- Ưu tiên: P0 · Loại: Pos/Neg · Loại chạy: contract
- Spec: Parity 9.4 hàng "Trace có sẵn / thiếu / không hợp lệ"; Module core-web §3 · Plan: Task `core-web`
- Bước:
  1. Request có header `traceId: trace-001`.
     → Mong đợi: response header `traceId: trace-001`, body `traceId` cùng giá trị.
  2. Request không có header.
     → Mong đợi: sinh `traceId` mới, có trong header và body.
  3. `traceId` quá dài (> 128 ký tự) hoặc có ký tự điều khiển/xuống dòng.
     → Mong đợi: bị bỏ và sinh giá trị mới (ghi hành vi giống Java theo fixture).
- Không được xảy ra: log injection qua `traceId`.
- Tự động hoá: `core-web/filter/RequestContextFilter.test.ts`.

### NC-021 Access log đúng một dòng
- Ưu tiên: P1 · Loại: Pos · Loại chạy: http
- Spec: Parity 6; Module core-web §3 · Plan: Task `core-web`
- Bước:
  1. Gọi một request thành công, một request 404, một request lỗi 500, một request client abort giữa chừng.
     → Mong đợi: mỗi request đúng một dòng: `HTTP_REQUEST_COMPLETED`, `HTTP_REQUEST_COMPLETED` (status 404), `HTTP_REQUEST_FAILED`, `HTTP_REQUEST_ABORTED`.
  2. Kiểm tra nội dung dòng log.
     → Mong đợi: có `traceId, method, path, status, durationMs, userId?`; không có query string, body, header nhạy cảm.
  3. Request chậm hơn `LOG_HIGH_DURATION_MS` (đặt 50 ms).
     → Mong đợi: mức `warn`.
  4. Transport log ném lỗi hoặc treo.
     → Mong đợi: response vẫn trả bình thường.
- Tự động hoá: `core-web/filter/RequestLoggingFilter.test.ts`.

### NC-022 `GlobalExceptionHandler` xử lý mọi loại lỗi
- Ưu tiên: P0 · Loại: Neg · Loại chạy: http
- Spec: Parity 8.1, 8.2; Module core-web §3, §5 · Plan: Task `core-web`
- Bước:
  1. Route ném `ZodError`, body JSON hỏng, thiếu tham số bắt buộc.
     → Mong đợi: 400 `COMMON_400`.
  2. Route `async` ném rejection (không có `try/catch`).
     → Mong đợi: vẫn qua handler, trả envelope (Express 5), không cần `asyncHandler`.
  3. Handler đã gửi header rồi mới lỗi (`headersSent`).
     → Mong đợi: gọi `next(error)`, không ghi JSON lần hai, không crash.
  4. Handler có đủ bốn tham số; đăng ký sau `NotFoundHandler`.
     → Mong đợi: kiểm tra bằng `handler.length === 4`.
  5. Lỗi bất ngờ.
     → Mong đợi: stacktrace ghi log **đúng một lần**; response chỉ có message an toàn.
- Không được xảy ra: trả 200 cho lỗi; `error.message` của lỗi không biết lọt vào body; hai error middleware.
- Tự động hoá: `core-web/error/GlobalExceptionHandler.test.ts`.

### NC-023 Route không tồn tại và thứ tự 401/404
- Ưu tiên: P0 · Loại: Neg · Loại chạy: http
- Spec: Parity 4; Module core-web §5 · Plan: Task `core-web`, `core-starter`
- Bước:
  1. `GET /nc-test-service/v1/khong-co` không token.
     → Mong đợi: 401 `COMMON_401` (xác thực trước).
  2. Cùng đường dẫn, token hợp lệ.
     → Mong đợi: 404 `COMMON_404`, envelope chuẩn.
  3. `GET /v1/public/khong-co` (route public không tồn tại).
     → Mong đợi: 404 `COMMON_404`.
- Tự động hoá: `core-starter/integration/NotFound.test.ts`.

### NC-024 Body quá lớn (413) và media type sai (415)
- Ưu tiên: P1 · Loại: Neg · Loại chạy: contract
- Spec: Module core-web §5; Parity 8.1, 14 · Plan: Task `core-web`
- Bước:
  1. `POST` body lớn hơn giới hạn cấu hình.
     → Mong đợi: HTTP 413; `errorCode = "COMMON_400"`; `status = 413`.
  2. `POST` với `Content-Type: text/plain` vào route JSON.
     → Mong đợi: HTTP 415; `errorCode = "COMMON_400"`.
  3. Trace/log vẫn có cho request ở bước 1 (trace chạy trước body parser).
     → Mong đợi: có `traceId` và access log.
- Ghi chú: mã riêng cho 413/415/429/503/504 `(chờ chốt)`; đổi test khi Java thêm mã.
- Không được xảy ra: tự đặt mã `COMMON_*` mới ở Node.
- Tự động hoá: `core-web/error/BodyLimits.test.ts`.

### NC-025 Phân trang: mặc định, tối đa, sort allowlist
- Ưu tiên: P0 · Loại: Bnd/Neg · Loại chạy: http
- Spec: Module core-web §3, §5; Parity 9.2 · Plan: Task `core-web`
- Bước:
  1. `GET /v1/items` không tham số.
     → Mong đợi: `page = 0`, `size = 10`, sort mặc định `createdAt,desc` cộng tie-breaker `_id`.
  2. `size=100`; `size=101`; `size=0`; `size=-1`; `page=-1`; `page=abc`.
     → Mong đợi: 100 hợp lệ; còn lại 400 `COMMON_400` với `errors[].field` trỏ đúng tham số.
  3. `sort=createdAt,asc`; `sort=name,desc` (có trong allowlist); `sort=password,asc` (ngoài allowlist); `sort=createdAt,sideways`.
     → Mong đợi: hai đầu hợp lệ; hai cuối 400 `COMMON_400`.
  4. `PAGE_SIZE=20`, `MAX_PAGE_SIZE=50` qua cấu hình.
     → Mong đợi: áp dụng đúng.
- Không được xảy ra: truyền raw `sort`/filter tới Mongo; page 1-based.
- Tự động hoá: `core-web/pagination/PageRequestSchema.test.ts`.

### NC-026 CORS
- Ưu tiên: P1 · Loại: Sec · Loại chạy: http
- Spec: Module core-web §3; Parity 11.1 · Plan: Task `core-web`
- Bước:
  1. `CORS_ALLOWED_ORIGINS=https://app.test`. Request từ `Origin: https://app.test`, `https://evil.test`.
     → Mong đợi: chỉ origin đầu có `Access-Control-Allow-Origin`.
  2. Cấu hình `CORS_ALLOWED_ORIGINS=*` kèm credentials.
     → Mong đợi: bị từ chối khi khởi động.
  3. Preflight `OPTIONS` hợp lệ.
     → Mong đợi: kết thúc sớm, 204, không đi qua xác thực.
- Không được xảy ra: `cors()` wildcard mặc định.
- Tự động hoá: `core-web/filter/CorsFilter.test.ts`.

---

## 4. `core-security`

### NC-030 `JwtValidator` từ chối token không hợp lệ
- Ưu tiên: P0 · Loại: Sec/Neg · Loại chạy: unit
- Spec: Module core-security §3, §4; Parity 7.1 · Plan: Task `core-security`
- Bước: với `createTestJwks()`, thử từng token và kiểm tra 401 (qua filter) hoặc lỗi từ `verify`:
  1. Không có token; `Authorization: Basic ...`; `Bearer` rỗng.
  2. Chữ ký sai khoá; token đã hết hạn; `nbf` ở tương lai.
  3. Sai `iss`.
  4. Thuật toán `HS256`, `none`, hoặc `RS512` thay vì `RS256`.
  5. Token hợp lệ.
     → Mong đợi: bước 1–4 đều 401 `COMMON_401`; bước 5 qua.
- Không được xảy ra: chỉ decode mà không verify; chấp nhận `alg=none`.
- Tự động hoá: `core-security/jwt/JwtValidator.test.ts`.

### NC-031 Audience bắt buộc
- Ưu tiên: P0 · Loại: Sec · Loại chạy: unit
- Spec: Module core-security §3, §4; Parity 7.1 · Plan: Task `core-security`
- Bước:
  1. Token đúng chữ ký, `aud = "service-khac"`.
     → Mong đợi: 401.
  2. Token không có claim `aud`.
     → Mong đợi: 401.
  3. Token có `aud` là mảng chứa `nc-test-service`.
     → Mong đợi: qua.
- Không được xảy ra: bỏ qua kiểm tra audience khi cấu hình trống.
- Tự động hoá: `core-security/jwt/JwtValidator.audience.test.ts`.

### NC-032 Thiếu cấu hình bảo mật → không khởi động
- Ưu tiên: P0 · Loại: Neg · Loại chạy: unit
- Spec: Module core-security §3; Module core-starter §5 · Plan: Task `core-security`, `core-starter`
- Bước:
  1. `createApplication` không có `OAUTH2_ISSUER_URI`.
     → Mong đợi: ném lỗi cấu hình; message không chứa secret.
  2. Không có `OAUTH2_AUDIENCE`.
     → Mong đợi: ném lỗi cấu hình.
  3. Thiếu cả hai, `NODE_ENV=production`.
     → Mong đợi: không có đường nào tắt xác thực.
- Không được xảy ra: nhánh "không cấu hình Keycloak thì cho qua" (fail-open của `0.1.0`).
- Tự động hoá: `core-starter/config/CorePropertiesSchema.test.ts`.

### NC-033 Role chỉ từ `realm_access`; client roles theo cờ
- Ưu tiên: P0 · Loại: Sec · Loại chạy: unit
- Spec: Module core-security §3, §4 · Plan: Task `core-security`
- Bước:
  1. Token có `realm_access.roles = ["NC_VIEWER"]`, `resource_access.nc-test-service.roles = ["NC_ADMIN"]`, `resource_access.client-khac.roles = ["NC_SUPER"]`.
     → Mong đợi (cờ `SECURITY_CLIENT_ROLES_ENABLED` tắt): roles = `["NC_VIEWER"]`.
  2. Bật cờ.
     → Mong đợi: roles = `NC_VIEWER`, `NC_ADMIN`; `NC_SUPER` của client khác không gộp.
  3. Token có `roles` ở top-level hoặc `scope` chứa tên role.
     → Mong đợi: bị bỏ qua.
- Tự động hoá: `core-security/jwt/KeycloakClaimsMapper.test.ts`.

### NC-034 Danh tính: thứ tự claim và header chỉ cho service account
- Ưu tiên: P0 · Loại: Sec · Loại chạy: http
- Spec: Parity 5.2; Module core-security §3 · Plan: Task `core-security`, `core-logging`
- Bước:
  1. Token có đủ `userId`, `user_id`, `sub`, `preferred_username`, `email`.
     → Mong đợi: `userId` lấy theo thứ tự `userId, user_id, sub, preferred_username, email, username` (claim đầu có giá trị); `username` theo `preferred_username, username, email, name`.
  2. Bỏ từng claim theo thứ tự.
     → Mong đợi: rơi xuống claim kế tiếp đúng thứ tự (khớp với `created_by` do service Java ghi).
  3. User thường gửi header `userId: attacker`, `username: attacker`.
     → Mong đợi: header bị bỏ qua; actor là danh tính trong token.
  4. Service account (`service-account-ai-agent-mcrs`) gửi header `userId: u-123`, `username: nguoi.dung`.
     → Mong đợi: header được nhận; `isServiceAccount() = true`.
  5. Request mang JWT chưa verify (chữ ký sai) kèm header `userId`.
     → Mong đợi: 401; không có actor nào được ghi vào context.
- Không được xảy ra: decode JWT chưa verify để lấy `userId`; fallback header `userId` cho request ẩn danh (hai lỗi của `requestContextMiddleware` cũ).
- Tự động hoá: `core-security/filter/AuthenticationFilter.identity.test.ts`.

### NC-035 `PUBLIC_ROUTES` bị kiểm tra nghiêm ngặt khi khởi động
- Ưu tiên: P0 · Loại: Sec/Neg · Loại chạy: unit
- Spec: Module core-security §3, §4; Module core-starter §4; Parity 4 · Plan: Task `core-security`, `core-starter`
- Bước: khởi tạo ứng dụng với từng giá trị `PUBLIC_ROUTES`:
  1. `/v1/public/**`, `/v1/public/health`.
     → Mong đợi: chấp nhận.
  2. `/v1/internal/pipeline/tick`, `/v1/internal/**`, `/v1/*/tick`, `/actuator/**`, `/**`, `/health`.
     → Mong đợi: từ chối khởi động.
  3. `/v1/public/../internal/x`, `/v1/public/./x`, `/v1/public\x`, `/v1/public/%2e%2e/x`, `/v1/public/a;b`.
     → Mong đợi: từ chối khởi động (segment `.`/`..`, gạch ngược, `%`, `;`).
  4. `registerAnonymousRoutes` đăng ký route `/v1/other/x` không khớp `PUBLIC_ROUTES`.
     → Mong đợi: `start()` từ chối.
  5. Request tới `/v1/public/x` có token hỏng.
     → Mong đợi: vẫn qua xác thực vì khớp public (đường anonymous), không 401.
- Không được xảy ra: suy ra pattern an toàn bằng cách thử matcher với đường dẫn mẫu.
- Tự động hoá: `core-security/filter/PublicRouteMatcher.test.ts`, `core-starter/bootstrap/PublicRoutes.test.ts`.

### NC-036 `secureRoutes`: 401/403/2xx cho mọi nhóm route
- Ưu tiên: P0 · Loại: Sec · Loại chạy: http
- Spec: Parity 7.3, 13.1 (Permission); Module core-security §4; Rule Keycloak 11 · Plan: Task `core-security`
- Điều kiện trước: router test có 3 route với quyền `CAN_READ` (`NC_VIEWER`), `CAN_WRITE_CONFIG` (`NC_ADMIN`), `CAN_CALL_INTERNAL` (`NC_SERVICE`), khai báo trong một `Permissions.ts` duy nhất (hằng quyền tiền tố `CAN_`, Rule Node 12.1); một route không khai báo quyền.
- Bước:
  1. Mỗi route không token.
     → Mong đợi: 401.
  2. Token thiếu role.
     → Mong đợi: 403 `COMMON_403`.
  3. Token đủ role.
     → Mong đợi: 2xx.
  4. Route đăng ký bằng `router.get` thô hoặc `Router()` trần, không qua `secureRoutes`; hoặc gọi `anyRole` ngoài `Permissions.ts`.
     → Mong đợi: test kiến trúc phát hiện (NC-084) hoặc route bị từ chối mặc định.
  5. Bản ghi của user khác (ownership).
     → Mong đợi: service trả 404, không 403 (core không kiểm ownership).
- Tự động hoá: `core-security/permission/SecureRoutes.test.ts`.

### NC-037 Không có static API token; dev bypass bị chặn ở production
- Ưu tiên: P0 · Loại: Sec/Neg · Loại chạy: unit
- Spec: Module core-security §3 · Plan: Task `core-security`
- Bước:
  1. Cấu hình `API_TOKEN`, `API_TOKEN_AUTH_ENABLED=true` và gửi `Authorization: Bearer <token tĩnh>`.
     → Mong đợi: 401; core không đọc biến này.
  2. Bật cờ dev bypass với `NODE_ENV=development`.
     → Mong đợi: bypass hoạt động chỉ khi có cờ riêng và ghi cảnh báo.
  3. Cùng cờ với `NODE_ENV=production`.
     → Mong đợi: từ chối khởi động.
  4. Tìm kiểu `AuthContext` có `type: "static"` hoặc `"none"`.
     → Mong đợi: không có.
- Tự động hoá: `core-security/config/SecurityProperties.test.ts`.

### NC-038 JWKS timeout và cache giới hạn
- Ưu tiên: P2 · Loại: Bnd · Loại chạy: unit (JWKS giả)
- Spec: Module core-security §3 · Plan: Task `core-security`
- Bước:
  1. JWKS giả phản hồi chậm hơn timeout.
     → Mong đợi: verify thất bại 401 sau timeout, không treo request.
  2. Gọi verify 1000 lần với cùng `kid`.
     → Mong đợi: JWKS chỉ được tải theo chính sách cache, không mỗi request.
  3. Token có `kid` lạ.
     → Mong đợi: refetch có giới hạn tần suất, không bị lợi dụng để DoS JWKS.
- Tự động hoá: `core-security/jwt/JwtValidator.jwks.test.ts`.

---

## 5. `core-starter`

### NC-050 `createApplication` không có side effect; `start()` mới listen
- Ưu tiên: P0 · Loại: Pos · Loại chạy: http
- Spec: Module core-starter §3, §4; Parity 10, B.5 · Plan: Task `core-starter`
- Bước:
  1. Gọi `createApplication(config)` mà chưa `start()`.
     → Mong đợi: không có cổng nào mở; không kết nối Mongo/Redis/HTTP ngoài.
  2. `import` package core mà không gọi gì.
     → Mong đợi: không có side effect (không đọc env, không timer, không listener).
  3. `start()`.
     → Mong đợi: finalize middleware, chạy readiness, listen `SERVER_PORT` (mặc định 8080) và `MANAGEMENT_PORT` (mặc định 8081).
  4. `router.get(...)` sau `start()`.
     → Mong đợi: ném lỗi (không đăng ký route sau start).
- Tự động hoá: `core-starter/bootstrap/CreateApplication.test.ts`.

### NC-051 Cổng management và định dạng probe
- Ưu tiên: P0 · Loại: Pos/Sec · Loại chạy: http
- Spec: Module core-starter §4, §5; Parity 10.2 · Plan: Task `core-starter`
- Bước:
  1. `GET :8081/actuator/health/liveness` và `/actuator/health/readiness`.
     → Mong đợi: 200 `{"status":"UP"}` đúng hai key; không bọc envelope; không có thông tin cấu hình, đường dẫn, model, auth.
  2. `GET :8081/actuator/prometheus`.
     → Mong đợi: text Prometheus.
  3. `GET :8080/actuator/health/readiness` và `GET :8080/health`.
     → Mong đợi: 404 (không lộ qua cổng ứng dụng).
  4. Một readiness check bắt buộc trả `false`.
     → Mong đợi: readiness 503 `{"status":"DOWN"}`, liveness vẫn `UP`.
- Không được xảy ra: `/health` public lộ `codexHome`, `homeRoot`, model, cấu hình auth (lỗi của `health.routes.ts` cũ).
- Tự động hoá: `core-starter/management/ManagementServer.test.ts`.

### NC-052 Shutdown: readiness DOWN, `stop()` idempotent, đóng ngược thứ tự
- Ưu tiên: P0 · Loại: Pos · Loại chạy: http
- Spec: Module core-starter §4, §5; Parity 13.1 (Management) · Plan: Task `core-starter`
- Bước:
  1. Đăng ký `onShutdown` A, B, C theo thứ tự đó. Gọi `stop()`.
     → Mong đợi: gọi C, B, A (ngược thứ tự đăng ký).
  2. Trong lúc `stop()` đang chạy, gọi readiness.
     → Mong đợi: `DOWN`.
  3. Gọi `stop()` lần hai (kể cả đồng thời).
     → Mong đợi: không lỗi, không đóng resource hai lần.
  4. Một `onShutdown` ném lỗi.
     → Mong đợi: các resource còn lại vẫn được đóng; lỗi được ghi log.
  5. Một `onShutdown` treo quá 30 giây (clock giả).
     → Mong đợi: `stop()` kết thúc ở deadline 30 giây.
  6. Request đang xử lý khi `stop()`.
     → Mong đợi: hoàn tất trước khi đóng, hoặc bị cắt ở deadline; không `process.exit(0)` giữa chừng.
- Tự động hoá: `core-starter/lifecycle/ShutdownRegistry.test.ts`.

### NC-053 Cấu hình sai → `start()` thất bại, không lộ secret
- Ưu tiên: P0 · Loại: Neg · Loại chạy: unit
- Spec: Module core-starter §5; Parity 11.1 · Plan: Task `core-starter`
- Bước:
  1. Thiếu `APP_NAME`; `SERVER_PORT=abc`; `SERVER_PORT=70000`; `MANAGEMENT_PORT` trùng `SERVER_PORT`; `PAGE_SIZE=0`; `MAX_PAGE_SIZE < PAGE_SIZE`; boolean sai kiểu (`SWAGGER_ENABLED=maybe`).
     → Mong đợi: từng trường hợp ném lỗi nêu đúng tên biến sai.
  2. `MONGODB_URI` có mật khẩu và cấu hình sai.
     → Mong đợi: message lỗi và log không chứa mật khẩu.
- Tự động hoá: `core-starter/config/CorePropertiesSchema.test.ts`.

### NC-054 OpenAPI/Swagger chỉ khi bật cờ
- Ưu tiên: P1 · Loại: Sec · Loại chạy: http
- Spec: Module core-starter §4; Parity 11.1 · Plan: Task `core-starter`
- Bước:
  1. `SWAGGER_ENABLED=false` (mặc định).
     → Mong đợi: `/v3/api-docs`, `/swagger-ui` trả 404.
  2. `SWAGGER_ENABLED=true`.
     → Mong đợi: có, không bọc envelope.
- Tự động hoá: `core-starter/openapi/OpenApi.test.ts`.

---

## 6. `core-mongo`

### NC-060 Audit: `created_*` không đổi khi update
- Ưu tiên: P0 · Loại: Pos · Loại chạy: mongo
- Spec: Module core-mongo §4, §5; Parity 11.2 · Plan: Task `core-mongo`
- Bước:
  1. `AuditFields.forCreate({userId: "u1"}, t0)` rồi insert.
     → Mong đợi: document có `created_at = t0`, `updated_at = t0` (BSON Date), `created_by = "u1"`, `updated_by = "u1"`.
  2. `AuditFields.forUpdate({userId: "u2"}, t1)` rồi `$set`.
     → Mong đợi: `updated_at = t1`, `updated_by = "u2"`; `created_at`, `created_by` giữ nguyên.
  3. Đọc về, mapping sang model camelCase (`createdAt`).
     → Mong đợi: kiểu `Date`; JSON ra API là ISO UTC (NC-006).
  4. Document có `_id` nghiệp vụ dạng chuỗi.
     → Mong đợi: dùng audit fields độc lập, không ép `ObjectId`.
- Không được xảy ra: tên field `createdAt` trong Mongo cho đường dẫn mới; ghi đè `created_*`.
- Tự động hoá: `core-mongo/audit/AuditFields.test.ts`.

### NC-061 Actor job nền
- Ưu tiên: P1 · Loại: Pos · Loại chạy: unit
- Spec: Module core-mongo §4, §5; Parity 11.2 · Plan: Task `core-mongo`
- Bước:
  1. Job chạy trong `RequestContext.runJob` với `APP_NAME=nc-test-service`; gọi `forCreate` lấy actor từ context.
     → Mong đợi: `created_by = "service-account-nc-test-service"`.
  2. Ngoài request và ngoài job.
     → Mong đợi: ném lỗi rõ ràng, không dùng giá trị mặc định âm thầm.
- Tự động hoá: `core-mongo/audit/AuditActor.test.ts`.

### NC-062 Kết nối: lỗi không để lại resource mở; không fallback
- Ưu tiên: P0 · Loại: Neg · Loại chạy: mongo
- Spec: Module core-mongo §4, §5 · Plan: Task `core-mongo`
- Bước:
  1. `connectMongo` với URI trỏ cổng không có Mongo.
     → Mong đợi: ném lỗi sau timeout cấu hình; không còn socket/pool mở (kiểm tra bằng số handle).
  2. Thiếu `MONGODB_URI`.
     → Mong đợi: ném lỗi cấu hình, không fallback sang `mongodb://localhost` hay in-memory.
  3. URI sai định dạng; tên DB rỗng; timeout âm; pool size 0.
     → Mong đợi: validate từ chối.
  4. `connection.close()` gọi hai lần.
     → Mong đợi: không lỗi.
  5. Log khi kết nối lỗi.
     → Mong đợi: không chứa credential trong URI.
- Tự động hoá: `core-mongo/connection/MongoConnectionFactory.test.ts`.

---

## 7. `core-client`

### NC-070 Token client credentials: cache, làm mới trước hạn 30 giây, chống stampede
- Ưu tiên: P0 · Loại: Pos/Bnd · Loại chạy: unit (Keycloak giả, clock giả)
- Spec: Module core-client §4, §5; Parity 11.3 · Plan: Task `core-client`
- Bước:
  1. Gọi `getToken()` hai lần liên tiếp, token hết hạn sau 300 giây.
     → Mong đợi: chỉ một lần gọi endpoint token.
  2. Tiến clock tới `exp − 31 s` rồi `exp − 29 s`.
     → Mong đợi: lần đầu dùng cache; lần sau làm mới.
  3. 50 lời gọi `getToken()` đồng thời khi cache hết hạn.
     → Mong đợi: đúng một lần gọi endpoint token.
  4. Endpoint token trả 500.
     → Mong đợi: retry 3 lần (500 ms, 1 s, nhân đôi, có jitter), hết lượt ném `ExternalServiceException`; **request đích không được gửi**.
- Không được xảy ra: gửi request không token khi lấy token lỗi; log `SERVICE_CLIENT_SECRET`.
- Tự động hoá: `core-client/security/KeycloakTokenService.test.ts`.

### NC-071 Chế độ xác thực `SERVICE | FORWARD | NONE`
- Ưu tiên: P0 · Loại: Sec · Loại chạy: unit
- Spec: Module core-client §3, §4; Rule Keycloak 7.1 · Plan: Task `core-client`
- Bước:
  1. `mode=NONE`.
     → Mong đợi: không có header `Authorization`.
  2. `mode=SERVICE` thiếu `SERVICE_CLIENT_ID`/`SECRET`/`TOKEN_URI`.
     → Mong đợi: ném lỗi khi tạo client, không fallback sang `NONE`.
  3. `mode=FORWARD` trong request HTTP.
     → Mong đợi: chuyển token của người gọi.
  4. `mode=FORWARD` trong job nền (ngoài request).
     → Mong đợi: ném lỗi.
  5. Header đi kèm.
     → Mong đợi: `traceId`; `userId`, `username` của người khởi xướng nếu có.
- Tự động hoá: `core-client/http/HttpClient.auth.test.ts`.

### NC-072 `HttpErrorDecoder`
- Ưu tiên: P0 · Loại: Neg · Loại chạy: unit
- Spec: Module core-client §4, §5; Parity 11.3 · Plan: Task `core-client`
- Bước:
  1. Remote trả 404 envelope `COMMON_404`.
     → Mong đợi: ném lại `AppException` cùng status 404 và `errorCode`.
  2. Remote trả 424 với `AI_TASK_02`.
     → Mong đợi: giữ 424 và mã.
  3. Remote trả 500; timeout; body HTML; body rỗng với 4xx.
     → Mong đợi: `ExternalServiceException` (502 `COMMON_502`), giữ `cause`.
  4. Body vượt `max response size`.
     → Mong đợi: bị cắt/ném lỗi, không đọc hết vào bộ nhớ.
- Tự động hoá: `core-client/http/HttpErrorDecoder.test.ts`.

### NC-073 Retry, timeout, redirect
- Ưu tiên: P0 · Loại: Sec/Bnd · Loại chạy: unit
- Spec: Module core-client §4, §5 · Plan: Task `core-client`
- Bước:
  1. Timeout mặc định: connect 5 s, read 30 s.
     → Mong đợi: vượt thì `ExternalServiceException`.
  2. Remote 503 với `GET`.
     → Mong đợi: retry có giới hạn và jitter.
  3. Remote 503 với `POST` không có idempotency contract.
     → Mong đợi: không retry.
  4. Remote redirect 302 sang host lạ, request có token.
     → Mong đợi: không theo redirect mang token; nếu cho phép theo thì kiểm tra đích từng hop.
  5. TLS cert sai.
     → Mong đợi: từ chối; không có tùy chọn tắt verify.
- Tự động hoá: `core-client/http/RetryPolicy.test.ts`, `core-client/http/HttpClient.redirect.test.ts`.

### NC-074 `core-client` không log body, không gửi token tới URL tuỳ ý
- Ưu tiên: P1 · Loại: Sec · Loại chạy: unit
- Spec: Module core-client §4 · Plan: Task `core-client`
- Bước:
  1. Gọi `POST` với body chứa `password`.
     → Mong đợi: log chỉ có method, url (không query), status, durationMs.
  2. Gọi URL có query `?token=abc`.
     → Mong đợi: query không có trong log.
  3. `mode=SERVICE` tới URL ngoài `baseUrl` của client.
     → Mong đợi: không gắn token; hoặc từ chối.
- Ghi chú: allowlist, SSRF, DNS/IP và secret ownership cho URL động (callback) thuộc service (SDK-009), không thuộc core.
- Tự động hoá: `core-client/http/HttpClient.logging.test.ts`.

---

## 8. Contract, build, publish

### NC-080 Fixture parity Java ↔ Node
- Ưu tiên: P0 · Loại: Reg · Loại chạy: contract
- Spec: Parity 9.4, B.6.4 · Plan: Task contract fixtures
- Điều kiện trước: `contracts/java-parity/` sinh từ core Java 1.0.0 thật (không phải bản viết tay).
- Bước:
  1. Chạy toàn bộ fixture: success 200; 400/401/403/404/409/502/500; mã riêng 424; page rỗng/đầu/cuối; body hỏng/quá lớn/media type sai; trace có/thiếu/không hợp lệ; thời gian có/không lẻ giây; audit create/update; 204/stream/file.
     → Mong đợi: tất cả pass; mọi lệch là release blocker.
  2. Thêm fixture mới chỉ có bên Node.
     → Mong đợi: CI từ chối nếu thiếu bản Java tương ứng.
- Tự động hoá: `contracts/java-parity/*.contract.test.ts`.

### NC-081 Tarball cài được ở consumer sạch
- Ưu tiên: P0 · Loại: Reg · Loại chạy: repo
- Spec: Parity 13.1 (Publish), B.8; Plan: Task publish
- Bước:
  1. `npm pack` từng package; tạo thư mục trống, `npm install` các tarball.
     → Mong đợi: cài thành công; `import` từ `@devtoolapplication/core-*` chạy được với `NodeNext`.
  2. Kiểm tra tên package.
     → Mong đợi: scope và tên **chữ thường** (`@devtoolapplication/...`, không phải `@devToolApplication/...` như `0.1.0`).
  3. Kiểm tra `exports`, `types`, file `dist`.
     → Mong đợi: đủ `.js` và `.d.ts`; không chứa `src/*.test.ts`, `.env`, token.
  4. Fixed-version: tất cả package cùng `1.0.0`; phụ thuộc nội bộ ghim đúng phiên bản.
     → Mong đợi: bằng nhau.
- Tự động hoá: `scripts/verify-publish.mjs` trong CI.

### NC-082 Đồ thị phụ thuộc và public API
- Ưu tiên: P1 · Loại: Reg · Loại chạy: repo
- Spec: Parity B.3.1, B.3.2, 13.2 · Plan: Task kiến trúc
- Bước:
  1. Dựng đồ thị import giữa các package.
     → Mong đợi: không vòng; hướng đúng `common ← logging ← web/security ← starter`; `mongo`, `client` không import `web`.
  2. Import từ `packages/*/src/**` bởi package khác (deep import).
     → Mong đợi: bị cấm; chỉ qua `index.ts`.
  3. Singleton mutable ở cấp module.
     → Mong đợi: không có; `LoggerFactory` có lifecycle.
  4. `core-redis`, `core-kafka`.
     → Mong đợi: không có trong bản `1.0.0` (giai đoạn sau).
- Tự động hoá: `ArchitectureRules.test.ts`.

### NC-083 Không có hạ tầng mặc định cứng trong core
- Ưu tiên: P1 · Loại: Sec · Loại chạy: repo
- Spec: Parity 13.2 ("không URL hạ tầng mặc định") · Plan: Task kiểm tra
- Bước:
  1. Quét `packages/*/src` tìm IP, `nip.io`, `localhost:` làm mặc định cho issuer, Mongo, Elasticsearch, Keycloak.
     → Mong đợi: không có (ngoại trừ test).
  2. Quét tên biến môi trường đã bỏ: `API_TOKEN`, `KEYCLOAK_ADMIN`, `KEYCLOAK_ADMIN_PASSWORD`, `LOG_ELASTIC_BASE_URL`, `LOG_ELASTIC_SSL_SKIP_VERIFY`.
     → Mong đợi: không được đọc.
- Tự động hoá: `scripts/scan-defaults.mjs`.

### NC-084 Cổng CI của core lib: lint, typecheck, test, build, arch:check
- Ưu tiên: P0 · Loại: Reg · Loại chạy: repo
- Spec: Rule Node 14.2, 14.3 (Core lib); Parity 13.2 · Plan: Task kiến trúc
- Bước:
  1. `npm ci` ở thư mục gốc workspace.
     → Mong đợi: theo lockfile, không đổi `package-lock.json`; Node 24 ở build, test, container và publish.
  2. `npm run lint`, `npm run typecheck`, `npm test`, `npm run build`, `npm run arch:check`.
     → Mong đợi: năm script tồn tại và pass (hiện `package.json` chỉ có `build` và `test`).
  3. ESLint: `no-explicit-any`, `no-floating-promises`, `no-misused-promises`, `no-non-null-assertion` (hoặc ngoại lệ có lý do), `consistent-type-imports`, `max-lines`, `max-lines-per-function`, `max-params`, `max-depth`.
     → Mong đợi: file vi phạm thử làm CI đỏ.
  4. `@ts-ignore`, `eslint-disable` không lý do.
     → Mong đợi: CI từ chối; `@ts-expect-error` chỉ cho test kiểu hoặc có giải thích.
  5. dependency-cruiser: cấm vòng phụ thuộc, `domain` import tầng ngoài (nếu có), deep import giữa package, type-only/dynamic import, alias và relative import.
     → Mong đợi: mỗi quy tắc có test cấu hình bằng file vi phạm giả.
  6. Kích thước: file/class ≤ 400 dòng, function ≤ 40, tham số ≤ 4, dependency ≤ 7, lồng ≤ 3.
     → Mong đợi: CI đỏ khi vượt (loại generated, fixture, lockfile).
  7. Quét `JSON.parse` trong mã nghiệp vụ của package; `response.json(` trong controller mẫu; `Router()` trần; `anyRole` ngoài nơi cho phép.
     → Mong đợi: có quy tắc tương ứng cho ví dụ/`testing` utilities của core (allowlist riêng theo trách nhiệm package).
- Tự động hoá: `ArchitectureRules.test.ts`, `.dependency-cruiser.cjs`, workflow CI.

### NC-085 Quy trình phát hành core lib
- Ưu tiên: P0 · Loại: Reg · Loại chạy: repo/ops
- Spec: Rule Node 14.2 (Core release); Parity B.8.3–B.8.6 · Plan: Task publish
- Bước:
  1. Build theo thứ tự phụ thuộc: `core-common` → `core-logging` → `core-web`/`core-security`/`core-mongo` → `core-client` → `core-starter`.
     → Mong đợi: build một package khi phụ thuộc chưa build thì pipeline báo lỗi rõ.
  2. Test từng package, rồi smoke test tarball và public exports.
     → Mong đợi: pass trước khi publish.
  3. Publish package nền trước, package phụ thuộc sau.
     → Mong đợi: đúng thứ tự.
  4. Version đồng bộ giữa các package; publish lại version đã tồn tại.
     → Mong đợi: bị từ chối.
  5. Consumer cài từ registry thật (GitHub Packages) trước khi rollout (`ai-agent-sdk-service` CI cài được `@devtoolapplication/core-*` `1.0.0`).
     → Mong đợi: cài và build thành công; quyền đọc từ CI service được xác nhận.
  6. Log của pipeline.
     → Mong đợi: token registry không xuất hiện.
  7. Core 1.x chỉ được đánh dấu sẵn sàng sau khi publish thực tế và consumer cài thành công; không đánh dấu khi chỉ build local.
     → Mong đợi: checklist release có bước này.
- Tự động hoá: workflow release, `scripts/verify-publish.mjs`.

---

## Ma trận truy vết

| Nguồn | Case |
|---|---|
| Module core-common §3–§5 | NC-001–NC-008 |
| Module core-logging §3–§5 | NC-010–NC-014 |
| Module core-web §3–§5 | NC-020–NC-026 |
| Module core-security §3–§4 | NC-030–NC-038 |
| Module core-starter §3–§5 | NC-050–NC-054 |
| Module core-mongo §4–§5 | NC-060–NC-062 |
| Module core-client §4–§5 | NC-070–NC-074 |
| Parity 9.4 (fixtures), 13.1, 13.2 | NC-080–NC-083 và các case contract |
| Rule Node 12.1 (Permissions `CAN_*`, `secureRoutes`, `Router()` bị cấm) | NC-036, NC-084 |
| Rule Node 14.1 (loại test), 14.2 (CI, release), 14.3 (checklist) | quy ước chạy, NC-082, NC-084, NC-085 |
| Phần còn thiếu (chờ triển khai) | `core-redis`, `core-kafka`: không có case vì không thuộc `1.0.0` |
