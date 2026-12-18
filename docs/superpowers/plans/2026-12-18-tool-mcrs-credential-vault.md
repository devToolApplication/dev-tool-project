# Kế hoạch triển khai: tool-mcrs — Kho tài khoản (Credential Vault) + nền tảng token-clients

> **Cho agent thực thi:** dùng `superpowers:subagent-driven-development` hoặc `superpowers:executing-plans`. Mỗi bước dạng checkbox `- [ ]`.

**Mục tiêu:** Thêm vào `tool-mcrs` chức năng lưu trữ tài khoản (trang web, tài khoản, mật khẩu, 2FA/TOTP, ghi chú), mã hóa trong MongoDB, chỉ để tra cứu qua web; kèm màn hình "Tài khoản" ở `dev-tool-web`. Trước đó phải dựng nền tảng (xác thực, phân quyền, envelope, rate limit, audit) và API `token-clients` theo spec đã duyệt.

**Kiến trúc:** Node 22/TypeScript, Express 5, zod 4, MongoDB driver, `jose`. Chia `modules/<nghiệp vụ>/{api,application,domain,infrastructure}`; thư viện core chưa phát hành nên dùng bản tạm cục bộ đặt trong `common/` với hình dạng giống core để thay sau.

**Spec:**
- `docs/superpowers/specs/2026-12-16-tool-mcrs-token-clients-api-design.md`
- `docs/superpowers/specs/2026-12-18-tool-mcrs-credential-vault-design.md`
- `docs/superpowers/specs/2026-12-16-tool-mcrs-web-connection-design.md`

**Quy tắc bắt buộc:** `docs/standards/rules/backend-nodejs-coding-rules.md`, `be-keycloak-authorization-rules.md`, `deployment-k8s-rules.md`, `fe-code-structure-rules.md`, `web/dev-tool-web/AGENTS.md`.

## Ràng buộc chung

- Repo code BE: `devToolApplication/tool-mcrs` (submodule `services/tool-mcrs`); FE: `dev-tool-web`. **Hỏi người dùng trước khi tạo nhánh**; không commit thẳng `main`/`master` nếu chưa được nói rõ. Kế hoạch này chỉ nằm trên nhánh làm việc của `dev-tool-project`.
- Giữ `vitest` + `supertest` (repo hiện dùng), không đổi sang `node:test`.
- File ≤ 400 dòng, hàm ≤ 40 dòng, ≤ 4 tham số, ≤ 7 dependency; không đặt tên `Helper`/`Manager`; domain không import express/mongodb; không trả document Mongo thô ra HTTP.
- Cột audit Mongo: `created_at/updated_at/created_by/updated_by` (BSON Date, snake_case); người dùng lấy từ JWT, không từ body.
- Phân trang: `PAGE_SIZE` mặc định 10, `MAX_PAGE_SIZE` giới hạn; trả `{data:[…], metadata:{pageNumber,pageSize,totalElements,totalPages,currentPage,size}}`.
- Mã lỗi `ToolErrorCode`: `TOOL_01` token lỗi 502, `TOOL_02` client bị từ chối 502, `TOOL_03` client không tồn tại 404, `TOOL_04` credential không tồn tại 404, `TOOL_05` xung đột/version 409, `TOOL_06` Mongo không sẵn sàng 503, `TOOL_07` giải mã lỗi 500.
- Không bao giờ ghi bí mật (mật khẩu, TOTP, token, khóa) vào log, lỗi, ConfigMap, repo. Lỗi cấu hình chỉ nêu **tên** biến.
- Mọi endpoint: test 401 / 403 / 2xx. Mọi response nhạy cảm: `Cache-Control: no-store`.
- Mỗi commit kết thúc bằng hai dòng `Co-Authored-By` và `Claude-Session` theo chỉ dẫn phiên.

## Việc quản trị người dùng phải làm (agent không làm được)

1. Keycloak: client `tool-mcrs` (confidential + service account), role `TOOL_VIEWER`, `TOOL_ADMIN`, audience mapper `tool-mcrs` cho client `develop_tool_web`.
2. MongoDB: tạo DB `tool_mcrs` + user riêng.
3. Sinh khóa 32 byte (`openssl rand -base64 32`), **lưu bản sao ngoại tuyến** (mất khóa = mất toàn bộ mật khẩu); thêm `VAULT_KEYS`, `MONGODB_URI` vào `tool-mcrs-secret`.
4. Xoay Rancher token đã lộ trong chat.

---

## Giai đoạn A — Nền tảng (package `tool-mcrs/src/common/**`)

### Task A1: Cấu hình bảo mật & phân trang
**Package:** `common/config`
- Tạo `SecurityProperties.ts` (`OAUTH2_ISSUER_URI`, `OAUTH2_AUDIENCE`, `PUBLIC_ROUTES`, `CORS_ALLOWED_ORIGINS`), `PageProperties.ts` (`PAGE_SIZE`, `MAX_PAGE_SIZE`). zod fail-fast; production thiếu issuer/audience → dừng khởi động; lỗi chỉ nêu tên biến.
- [ ] Viết test: thiếu biến → lỗi nêu tên, không chứa giá trị; production thiếu audience → lỗi; mặc định `PAGE_SIZE=10`.
- [ ] Chạy test thấy FAIL → cài đặt → PASS → commit.

### Task A2: Envelope, lỗi, request context
**Package:** `common/error`, `common/web` (mới)
- `sendResponse(res, data)` bọc `{traceId,path,status,data}`; `sendPage(...)` bọc `{data,metadata}`; `errorHandler` trả `{traceId,path,status,errorCode,errorMessage}`; cây exception chuẩn (`NotFound`, `Validation`, `Conflict`, `Unauthorized`, `Forbidden`, `ExternalService`) + `ToolErrorCode` (TOOL_03…07). `traceId` lấy từ header hoặc sinh mới.
- [ ] Test envelope, ánh xạ exception → status, lỗi lạ → 500 không lộ stack.
- [ ] Commit.

### Task A3: Xác thực JWT (adapter `jose`) + phân quyền
**Package:** `common/security`
- `Authenticator` (interface hình dạng core), `JwtVerifier` (jose, JWKS từ issuer, kiểm tra `iss`, `aud`, `exp`), `Permissions.ts` (`anyRole(...roles)`), `secureRoutes(router, rules)`; vai trò đọc từ `resource_access.tool-mcrs.roles`.
- [ ] Test: token thiếu/sai chữ ký/sai audience → 401; thiếu role → 403; đủ role → qua; JWKS lỗi → 401 (không 500).
- [ ] Commit.

### Task A4: Rate limit, audit log, ring buffer lỗi
**Package:** `common/security`, `common/util`
- Rate limit theo principal (token endpoints 10/phút, reveal 20/phút, còn lại 60/phút) trả 429 với `ErrorCode` riêng; `AuditLogger` ghi JSON có cấu trúc (sự kiện, principal, id đối tượng; **không** nội dung bí mật, không username); `ErrorRingBuffer` ≤ 50 mục.
- [ ] Test: vượt ngưỡng → 429; audit không chứa chuỗi bí mật; buffer đẩy mục cũ.
- [ ] Commit.

### Task A5: Kết nối `app.ts`/`main.ts`
**Package:** `src/app.ts`, `src/main.ts`
- `createApp` mount middleware: trace → CORS → body limit 16 KB → xác thực → router; `createManagementApp` giữ liveness/readiness; SIGTERM graceful.
- [ ] Test `supertest` cho `/actuator/health/*` và route công khai; commit.

## Giai đoạn B — Module `token-client` (spec token-clients)

### Task B1: Mở rộng `TokenProvider`
**Package:** `common/port`, `integrations/keycloak`
- `getTokenInfo()` trả `{token, expiresAt}`; `refresh()` bỏ cache rồi lấy mới (vẫn single-flight). Cập nhật `KeycloakTokenService` + test (cache, single-flight, refresh, 400/401 → TOOL_02).
- [ ] Commit.

### Task B2: Module `modules/token-client/{api,application,domain,infrastructure}`
- `domain`: `TokenClient` (allowlist `tool-mcrs`, `trade-bot-ai`), `TokenClientId`.
- `application`: `TokenClientQueryService` (list, config, errors theo `hours`), `TokenClientCommandService` (refresh); ghi audit `TOKEN_VIEWED|TOKEN_REFRESHED`; clientId ngoài allowlist → `TOOL_03` 404.
- `api`: `TokenClientController`, `TokenClientRoutes`, `response/*Response.from`; 5 endpoint theo spec; `GET/POST …/token` yêu cầu `TOOL_ADMIN`, còn lại `TOOL_VIEWER|TOOL_ADMIN`; `Cache-Control: no-store`.
- [ ] Test 401/403/2xx từng endpoint; token không xuất hiện trong log/audit; commit.

## Giai đoạn C — Kho tài khoản BE (package `tool-mcrs/src/modules/credential/**`)

### Task C1: Cấu hình vault & Mongo
**Package:** `common/config`, `integrations/mongo`
- `VaultProperties.ts`: `VAULT_KEYS` (JSON keyId → base64 32 byte, kiểm tra đúng 32 byte), `VAULT_ACTIVE_KEY_ID` phải nằm trong `VAULT_KEYS`; `MongoProperties.ts`: `MONGODB_URI`, `MONGODB_DB`.
- `MongoConnection` tạo **một** `MongoClient` lúc khởi động; tạo index unique `(siteKey, usernameKey)` trước khi báo ready; thiếu/khóa sai/Mongo không tới → fail startup; readiness gồm ping Mongo.
- [ ] Test config (thiếu khóa, khóa sai độ dài, active id không tồn tại); test tích hợp Mongo (mongodb-memory-server hoặc container) cho index + readiness.
- [ ] Commit.

### Task C2: Mã hóa trường (domain port + adapter)
**Package:** `modules/credential/domain/port`, `integrations/crypto`
- Port `FieldCipher { encrypt(plain, aad): EncryptedField; decrypt(field, aad): string }`; adapter AES-256-GCM, IV 12 byte ngẫu nhiên mỗi lần, AAD = `<_id>:<tên trường>`, `keyId` trong bản ghi để xoay khóa.
- [ ] Test: round-trip; sai AAD (đổi `_id`/trường) → lỗi `TOOL_07`; sửa 1 byte ciphertext/tag → lỗi; hai lần mã hóa cùng plain cho ciphertext khác nhau; khóa cũ vẫn giải mã được sau khi đổi active.
- [ ] Commit.

### Task C3: TOTP
**Package:** `modules/credential/domain`, `modules/credential/application`
- `TotpSecret` (parse base32 hoặc URI `otpauth://`, mặc định SHA1/6 chữ số/30 s; lưu JSON `{secret,digits,period,algorithm}`); `TotpGenerator.generate(secret, nowMs)` → `{code, secondsRemaining, period}` theo RFC 6238.
- [ ] Test với vector RFC 6238 (SHA1/256/512), URI có tham số, base32 sai → `ValidationException`.
- [ ] Commit.

### Task C4: Domain & persistence
**Package:** `modules/credential/domain/model`, `infrastructure/persistence`
- `Credential` (title?, site, siteKey, username, usernameKey, các `EncryptedField`, version); chuẩn hóa `siteKey` = host viết thường bỏ `www.`, `usernameKey` = lowercase trim.
- `CredentialEntity` (cột snake_case + audit), `CredentialRepository` (interface) + `CredentialRepositoryImpl` (`Filter<T>` có kiểu; update theo `_id`+`version`, kiểm `matchedCount`; lỗi duplicate key → `ConflictException` TOOL_05; Mongo down → TOOL_06).
- [ ] Test domain (chuẩn hóa) và test tích hợp repository (unique, version, tìm theo `q` trên title/site/username, phân trang).
- [ ] Commit.

### Task C5: Service ứng dụng
**Package:** `modules/credential/application`
- `CredentialCommandService`: `create`, `update` (secret rỗng = giữ nguyên; `totp`/`note` null = xóa), `delete`.
- `CredentialQueryService`: `list` (không trả trường bí mật; có `hasTotp`), `get`, `revealPassword`, `revealNote`, `generateTotp`; mỗi lần reveal ghi audit (`PASSWORD_VIEWED`, `NOTE_VIEWED`, `TOTP_VIEWED`).
- [ ] Test unit với repository/cipher giả: tạo trùng → TOOL_05; sửa sai version → TOOL_05; không tồn tại → TOOL_04; audit không chứa bí mật.
- [ ] Commit.

### Task C6: API
**Package:** `modules/credential/api`
- `CredentialController`, `CredentialRoutes` dưới `/v1/admin/credentials`, request zod (`CreateCredentialRequest`, `UpdateCredentialRequest`, `ListCredentialQuery`), response `CredentialSummaryResponse`, `CredentialDetailResponse`, `SecretValueResponse`, `TotpCodeResponse` (`from`). Toàn bộ `TOOL_ADMIN`; reveal giới hạn 20/phút; `Cache-Control: no-store`.
- [ ] Test `supertest` mọi endpoint: 401/403/2xx, validation 400, trùng 409, 404; kiểm tra phản hồi **list/detail không có** password/totp/note; log không chứa bí mật.
- [ ] Commit.

### Task C7: Triển khai
**Package:** `cicd/k8s`, `cicd/scripts`
- `config.env`: thêm `OAUTH2_ISSUER_URI`, `OAUTH2_AUDIENCE=tool-mcrs`, `CORS_ALLOWED_ORIGINS`, `MONGODB_DB=tool_mcrs`, `VAULT_ACTIVE_KEY_ID`, `PAGE_SIZE`, `MAX_PAGE_SIZE`.
- `secret.keys`: thêm `MONGODB_URI`, `VAULT_KEYS`. Cập nhật `render-configmap.sh` nếu cần (không để khóa lọt vào ConfigMap).
- Cập nhật README: hướng dẫn tạo khóa, sao lưu, xoay khóa.
- [ ] Chạy `render-configmap.sh` cục bộ để chắc chắn không bị chặn nhầm; `docker build` chạy typecheck+test; commit.

## Giai đoạn D — Frontend (package `dev-tool-web/src/app/features/tool-mcrs/**`)

> Đọc lại `fe-code-structure-rules.md` + `web/dev-tool-web/AGENTS.md` trước khi bắt đầu. Dùng `app-*` shared UI, signals, `@if/@for`, `var(--app-*)`, i18n vi/en, không `::ng-deep`.

### Task D1: API, model, mapper
- `api/credentials-api.service.ts` (base `environment.apiUrl.toolMcrsAdminUrl`), `models/credential.model.ts`, `credential.mapper.ts` (response → view model, không lưu bí mật vào store lâu dài).
- [ ] Spec test với `setupHttp/envelope` + mapper spec; commit.

### Task D2: Store
- `stores/credential.store.ts` (signals): danh sách + phân trang + bộ lọc `q`; hành động reveal mật khẩu/ghi chú/TOTP trả giá trị cho component, **tự ẩn sau 30 s**, không ghi localStorage/sessionStorage; TOTP đếm ngược `secondsRemaining` rồi tự gọi lại.
- [ ] Spec: reveal tự ẩn (fake timers), lỗi API không bị nuốt, không lưu storage; commit.

### Task D3: Trang & thành phần
- Route `tool-mcrs/credentials` (permission `TOOL_VAULT_READ` ánh xạ từ `TOOL_ADMIN` trong `permission.service.ts`), menu "Tài khoản", `pages/credentials`, `components/credential-form` (drawer thêm/sửa, form `grid-cols-1 sm:grid-cols-2`), dialog xác nhận xóa, `app-table` + `app-filter-panel`, nút copy; i18n `tool-mcrs` thêm khóa vi/en.
- [ ] Unit test component (hiển thị, lọc, form validation, ẩn/hiện); eslint sạch; `ng build`.
- [ ] Commit.

### Task D4: E2E
- `e2e/tool-mcrs-credentials.spec.ts`: mock API (`?dangerously-skip-permissions` như spec connection), kiểm tại 1440 và 375: danh sách, tạo, xem mật khẩu rồi tự ẩn, TOTP, xóa.
- [ ] Chạy `npm test` 100% pass + Playwright chromium; chụp ảnh kiểm tra; commit.

## Giai đoạn E — Hoàn tất
- [ ] `mvn`-tương đương: `npm run typecheck && npm test && npm run build` ở `tool-mcrs` pass 100%.
- [ ] Cập nhật con trỏ submodule `services/tool-mcrs` trong `dev-tool-project` (khi người dùng cho phép merge).
- [ ] Ghi bẫy/quyết định vào basic-memory (`services/tool-mcrs/`), không ghi bí mật.

## Đối chiếu checklist review (Rule Node mục 14.3 / mục 12)

| Hạng mục | Task |
|---|---|
| Cấu trúc module `api/application/domain/infrastructure`, domain sạch | B2, C3–C6 |
| Config zod fail-fast, chỉ nêu tên biến | A1, C1 |
| Lỗi chuẩn + `ToolErrorCode`, không tự viết handler riêng ngoài `common` | A2, C4–C6 |
| Phân quyền Keycloak, test 401/403/2xx mỗi endpoint | A3, B2, C6 |
| Mongo: một client, `Filter<T>`, unique index, version + `matchedCount`, audit snake_case, index sẵn trước readiness | C1, C4 |
| Không lộ bí mật qua log/lỗi/response; AES-GCM + AAD | A4, C2, C5, C6 |
| Phân trang `PAGE_SIZE/MAX_PAGE_SIZE`, envelope chuẩn | A1, A2, C6 |
| Deploy K8s: ConfigMap/Secret tách, `secret.keys`, không commit giá trị | C7 |
| FE: shared UI, signals, token, i18n 2 ngôn ngữ, mobile-first, unit + E2E | D1–D4 |
| Giới hạn file/hàm/tham số/dependency | mọi task (kiểm khi review) |

## Tự rà soát
- Spec vault §3–§11 → C1–C7, D1–D4; spec token-clients → A1–A5, B1–B2; không có mục spec bị bỏ sót.
- Điểm lệch có chủ ý so với spec: danh sách dùng `PAGE_SIZE` mặc định 10 (rule) thay vì 20; vitest thay vì `node:test`; core libs dùng bản tạm cục bộ.
