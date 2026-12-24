# file-mcrs Node.js Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Thay `file-mcrs` Java bằng bản Node.js gọn, dùng tiếp dữ liệu MongoDB hiện có.

**Architecture:** Express 5 trên `@devtoolapplication/core-starter`, hai module `storage` (kho, secret) và `file` (upload, tải, quản lý). Pinata, giải mã secret và lấy token nằm ở `integrations/`, gọi qua port. `file` lấy thông tin kho qua `StorageQueryService`.

**Tech Stack:** Node 24, TypeScript strict ESM, core `1.2.0` (bản `tool-mcrs` đang chạy), Zod 4, MongoDB driver 7, busboy, vitest + supertest, mongodb-memory-server.

**Spec:** `docs/superpowers/specs/2026-12-24-file-mcrs-nodejs-design.md`

**Đọc trước:** `docs/standards/rules/backend-nodejs-coding-rules.md`, `be-keycloak-authorization-rules.md`, `deployment-k8s-rules.md`. Repo mẫu: `tool-mcrs` (bố cục `main.ts`, `app.ts`, `src/testing/testApp.ts`, `*Routes.ts`, `Dockerfile`, `Jenkinsfile`, `cicd/k8s/`).

**Nhánh:** `feature/20261224_file_mcrs_nodejs` ở `file-mcrs`, `server-install` và `dev-tool-web`.

## Global Constraints

- Context path `/file-mcrs`, cùng database, collection `upload_file`, `upload_storage`, `storage_secret`; giữ nguyên tên trường.
- Upload stream qua file tạm trong `/tmp`, không nạp cả file vào bộ nhớ. `MAX_UPLOAD_BYTES` mặc định `52428800`.
- Người chưa đăng nhập không upload được. `PUBLIC_ROUTES=/v1/public/files/**`, ở đó chỉ có GET.
- API không bao giờ trả `secretValue`, mật khẩu hay client secret của kho; log không chứa secret.
- `process.env.LOG_HTTP_BODY = 'false'` đặt cứng trong `app.ts` (như `tool-mcrs`).
- Role theo quy chuẩn `<TIỀN_TỐ>_<MỨC>`: `FILE_VIEWER`, `FILE_ADMIN` (composite gồm `FILE_VIEWER`), `FILE_SERVICE`. Bỏ `FILE_STORAGE_*`.
- Envelope, lỗi, phân trang (`page` từ 0, size mặc định 10) theo core Node.
- `resources.requests.memory: 128Mi`.
- Thiếu `MONGODB_URI`, `MONGODB_DB`, `SECRET_ENCRYPTION_KEY`, `OAUTH2_*` thì không khởi động; `MONGODB_DB` không có giá trị mặc định.
- Giới hạn file 400 dòng, hàm 40 dòng; không `any`.

## Review Focus

1. Client ngắt giữa chừng khi upload: không còn file tạm, không có bản ghi (Task 6).
2. File HTML/SVG xem qua đường công khai: trả `attachment` + `nosniff`, không chạy script trên domain của mình (Task 7).
3. Tên file tiếng Việt: giữ đúng khi lưu và trong `Content-Disposition` (Task 6, 7).
4. Tua audio (`Range: bytes=…`): trả 206 đúng đoạn (Task 7).
5. Sửa kho mà không gửi lại mật khẩu/client secret: giá trị cũ còn nguyên (Task 4).

## Thay đổi khi triển khai

- Core lib thêm `withMultipart` (`core-web`, bản 1.4.0); Task 6 dùng nó thay vì tự viết `readMultipartUpload`, và
  `file-mcrs` phụ thuộc core 1.4.0.
- Task 5 đẩy file lên Pinata bằng `node:http` thay vì `fetch` + `openAsBlob` (đo được 5 file 50 MB: 356 MB so với
  107 MB RAM).

## Cấu trúc

```
src/
  main.ts, app.ts
  common/{config/FileProperties.ts, error/FileErrorCode.ts, security/Permissions.ts}
  integrations/{crypto/AesSecretCipher.ts, pinata/PinataStorageProvider.ts, auth/HttpTokenFetcher.ts}
  modules/storage/{api, application, domain/{model,type}, infrastructure/persistence}
  modules/file/{api, api/anonymous, application, domain/model, infrastructure/persistence}
  testing/
scripts/verifySecrets.ts
```

Mã lỗi (`FileErrorCode`): `FILE_01` không thấy file 404, `FILE_02` không thấy kho 404, `FILE_03` không thấy secret 404, `FILE_04` trùng `(category, code)` 409, `FILE_05` upload tới kho lỗi 502, `FILE_06` đọc từ kho lỗi 502, `FILE_07` file quá lớn 413, `FILE_08` kho cấu hình sai 400, `FILE_09` không giải mã được 500, `FILE_10` request upload sai 400.

---

### Task 1: Khung service

**Package:** `src/`, `common/`

**Files:** Create `package.json`, `package-lock.json`, `tsconfig.json`, `tsconfig.build.json`, `vitest.config.ts`, `vitest.integration.config.ts`, `eslint.config.js`, `.dependency-cruiser.js`, `.npmrc.example`, `.env.example`, `src/{main,app}.ts`, `src/common/config/FileProperties.ts`, `src/common/error/FileErrorCode.ts`, `src/common/security/Permissions.ts`, `src/testing/testApp.ts`. Test `src/common/config/FileProperties.test.ts`, `src/app.test.ts`. Code Java để nguyên tới Task 9.

**Interfaces — Produces:**
- `loadFileProperties(env): { secretKey: string; maxUploadBytes: number; providerTimeoutMs: number }` (`SECRET_ENCRYPTION_KEY`, `MAX_UPLOAD_BYTES`, `PROVIDER_TIMEOUT_MS` mặc định 30000).
- `Roles = { VIEWER: 'FILE_VIEWER', ADMIN: 'FILE_ADMIN', SERVICE: 'FILE_SERVICE' }`; `Permissions = { fileWrite: anyRole(ADMIN, SERVICE), fileRead: anyRole(ADMIN, SERVICE), view: anyRole(VIEWER, ADMIN), manage: anyRole(ADMIN) }`.
- `createApp(deps: AppDependencies): { application: Application }`; mỗi task sau thêm dependency của mình.
- `buildTestApp(options?)`, `TOKENS = { admin, service, viewer, noRole, foreignAudience }`.
- Scripts: `test`, `test:integration`, `typecheck`, `lint`, `arch:check`, `build`, `start`, `dev`.

- [ ] **Step 1:** Viết test:
  - `loadFileProperties` ném lỗi nêu tên `SECRET_ENCRYPTION_KEY` khi thiếu; lỗi không chứa giá trị; `MAX_UPLOAD_BYTES` mặc định `52428800`; `'abc'` bị từ chối.
  - App: readiness `UP` khi ping đúng, `DOWN` khi ping ném lỗi; `GET /file-mcrs/v1/admin/nothing` không token trả 401.
- [ ] **Step 2:** `npm test` → FAIL (chưa có module).
- [ ] **Step 3:** Viết code theo `tool-mcrs`. `.dependency-cruiser.js` cấm: vòng phụ thuộc; `domain` import `api|application|infrastructure|integrations`; `common` import `modules`; module này import `infrastructure` của module kia.
- [ ] **Step 4:** `npm test && npm run typecheck && npm run lint && npm run arch:check` → PASS.
- [ ] **Step 5:** `git commit -m "feat: node service skeleton on core 1.2.0"`

### Task 2: Mã hoá secret

**Package:** `integrations/crypto`, `modules/storage/domain/model`

**Files:** Create `modules/storage/domain/model/SecretCipher.ts`, `integrations/crypto/AesSecretCipher.ts`; test `AesSecretCipher.test.ts`.

**Interfaces — Produces:** `interface SecretCipher { encrypt(plain: string): string; decrypt(stored: string): string }`; `new AesSecretCipher(secretKey)`.

- [ ] **Step 1:** Test (dựng bản mã legacy bằng `node:crypto` trong test):
  - `encrypt` cho `v1.<iv>.<data+tag>` và giải lại đúng.
  - Giải được 3 dạng cũ: base64(iv‖ct‖tag) khoá SHA-256; GCM khoá 16 byte đệm 0; AES-128-ECB khoá 16 byte đệm 0.
  - `decrypt('plain-text')` ném `FILE_09`; bản mã bị sửa 1 byte ném `FILE_09`; thông điệp lỗi không chứa đầu vào.
- [ ] **Step 2:** `npx vitest run src/integrations/crypto` → FAIL.
- [ ] **Step 3:** Chuyển thuật toán từ `ai-agent-sdk-service/src/modules/ai-task/callbackSecretCrypto.ts`, **bỏ nhánh trả nguyên văn** khi đầu vào không phải base64.
- [ ] **Step 4:** Chạy lại → PASS.
- [ ] **Step 5:** `git commit -m "feat: secret cipher reading legacy formats"`

### Task 3: Secret của kho

**Package:** `modules/storage/{api,application,domain,infrastructure}`

**Files:** Create `domain/model/StorageSecret.ts`, `domain/type/RecordStatus.ts`, `infrastructure/persistence/{StorageSecretEntity,StorageSecretRepository,StorageSecretRepositoryImpl}.ts`, `application/{StorageSecretCommandService,StorageSecretQueryService}.ts`, `api/{StorageSecretController,StorageSecretRoutes}.ts`, `api/request/StorageSecretRequest.ts`, `api/response/StorageSecretResponse.ts`; test `api/StorageSecretRoutes.test.ts`, `infrastructure/persistence/StorageSecretRepositoryImpl.integration.test.ts`.

**Interfaces:**
- Consumes: `SecretCipher`, `Permissions.manage` (cả GET: secret chỉ admin).
- Produces: `StorageSecretQueryService.getPlainValue(id: string): Promise<string>`; `RecordStatus = 'ACTIVE'|'INACTIVE'|'DELETE'`.

Trường Mongo: `name, category, code, secret_value, key_version, rotation_version, description, status, created_at, updated_at`; `_id` là ObjectId (giữ `_class` sẵn có, không đọc).

API `/v1/admin/storage-secrets`: `GET` (phân trang, lọc `category`, `code`), `POST`, `GET/PUT/DELETE /:id`. Response: `{id,name,category,code,description,status,hasSecret,rotationVersion}`.

- [ ] **Step 1:** Test route: mỗi endpoint 401 không token, 403 với `viewer`/`service`/`noRole`, 2xx với `admin`; tạo xong DB chỉ có bản `v1.`; không response nào chứa giá trị hay bản mã; `PUT` không gửi `secretValue` giữ bản cũ và `rotationVersion`, có gửi thì tăng 1; trùng `(category, code)` → 409 `FILE_04`; id `abc` → 404 `FILE_03`.
- [ ] **Step 2:** Test repository: đọc đúng một document chèn theo dạng Java (`_id` ObjectId, `secret_value`); chuỗi lọc `a.*(` không làm lỗi regex.
- [ ] **Step 3:** `npm test && npm run test:integration` → FAIL, rồi cài đặt.
- [ ] **Step 4:** Chạy lại → PASS.
- [ ] **Step 5:** `git commit -m "feat: storage secrets API"`

### Task 4: Kho lưu trữ

**Package:** `modules/storage`, `integrations/auth`

**Files:** Create `domain/model/{UploadStorage,TokenFetcher,ProviderTarget}.ts`, `domain/type/{StorageType,MetadataType}.ts`, `infrastructure/persistence/{UploadStorageEntity,UploadStorageRepository,UploadStorageRepositoryImpl}.ts`, `application/{UploadStorageCommandService,UploadStorageQueryService,StorageQueryService,MetadataResolver}.ts`, `api/{UploadStorageController,UploadStorageRoutes}.ts`, `api/request/UploadStorageRequest.ts`, `api/response/UploadStorageResponse.ts`, `integrations/auth/HttpTokenFetcher.ts`; test `api/UploadStorageRoutes.test.ts`, `application/MetadataResolver.test.ts`, `integrations/auth/HttpTokenFetcher.test.ts`.

**Interfaces:**
- Consumes: `StorageSecretQueryService.getPlainValue`.
- Produces:
  - `type ProviderTarget = { apiDomain: string; apiPath: string; values: Record<string,string> }`
  - `StorageQueryService.getUploadTarget(input: { storageId?: string; storageType?: StorageType }): Promise<{ storageId: string; storageType: StorageType; target: ProviderTarget }>`
  - `interface TokenFetcher { fetchToken(tokenUrl: string, form: Record<string,string>): Promise<string> }`

Trường Mongo: `name, description, storage_type, status, default_active, api_domain, api_path, metadata[{key,type,value,config}], created_at, updated_at`. API `/v1/admin/upload-storages`: CRUD + phân trang; GET dùng `Permissions.view`, ghi dùng `Permissions.manage`.

`MetadataResolver`: `CONFIG`/`RAW_TEXT` → `value`; `SECRET` → giá trị của secret có id `value`; `BASIC_AUTH` → `Basic base64(username:password)`; `KEYCLOAK_AUTH` → `Bearer <token>`, grant `password` hoặc `client_credentials` (mặc định). Mật khẩu/client secret ưu tiên `passwordSecretId`/`clientSecretId`, không có thì `password`/`clientSecret`.

- [ ] **Step 1:** Test `MetadataResolver`: đủ 5 kiểu; thiếu username, tokenUrl hoặc secret reference → `FILE_08`.
- [ ] **Step 2:** Test `HttpTokenFetcher` với server giả: gửi form-urlencoded, lấy `access_token`; thiếu token hoặc non-2xx → `FILE_08`, lỗi không chứa client secret.
- [ ] **Step 3:** Test route: 401/403/2xx như Task 3; GET trả 200 với `viewer`; response không có `config.password`, `config.clientSecret`; `PUT` thiếu hai trường đó ở một metadata cùng `key` thì DB giữ giá trị cũ; `getUploadTarget` không id lấy kho `default_active` + `ACTIVE`, kho `INACTIVE` → `FILE_02`.
- [ ] **Step 4:** Chạy → FAIL, cài đặt, chạy lại → PASS.
- [ ] **Step 5:** `git commit -m "feat: upload storages API and metadata resolution"`

### Task 5: Pinata

**Package:** `integrations/pinata`, `modules/file/domain/model`

**Files:** Create `modules/file/domain/model/FileStorageProvider.ts`, `integrations/pinata/PinataStorageProvider.ts`; test `PinataStorageProvider.test.ts` (server HTTP giả).

**Interfaces — Produces:**
```ts
export interface FileStorageProvider {
  upload(input: { filePath: string; fileName: string; contentType: string;
    metadata: Record<string, string>; target: ProviderTarget }): Promise<{ fileUrl: string; mimeType: string; providerMeta: Record<string, string> }>;
  read(fileUrl: string, range?: string): Promise<{ status: 200 | 206; body: Readable; contentLength?: number; contentRange?: string }>;
}
```

- [ ] **Step 1:** Test: upload POST tới `apiDomain + apiPath` với header `pinata_api_key`, `pinata_secret_api_key` (từ `values.API_KEY`, `values.SECRET_API_KEY`), part `file` và `pinataMetadata` = `{name,keyvalues}`; `fileUrl = values.WEB_VIEW_URL + '/' + IpfsHash`; `providerMeta = {storageType:'PINATA', ipfsHash, pinataId?}`. Thiếu một trong ba value → `FILE_08`. Non-2xx, thiếu `IpfsHash`, quá timeout → `FILE_05`, không lộ key. `read` chuyển tiếp `Range`, trả 206; lỗi → `FILE_06`.
- [ ] **Step 2:** Chạy → FAIL.
- [ ] **Step 3:** Dùng `fetch` + `FormData` với `fs.openAsBlob(filePath)`, `AbortSignal.timeout`. Đây là ngoại lệ của quy tắc "gọi API qua `createApiClient`" vì core client chỉ trả body dạng chuỗi; ghi lý do trong PR.
- [ ] **Step 4:** Chạy → PASS.
- [ ] **Step 5:** `git commit -m "feat: pinata provider"`

### Task 6: Upload

**Package:** `modules/file/{api,application,domain,infrastructure}`

**Files:** Create `domain/model/FileRecord.ts`, `infrastructure/persistence/{FileEntity,FileRepository,FileRepositoryImpl}.ts`, `application/FileCommandService.ts`, `api/{FileController,FileRoutes,readMultipartUpload}.ts`, `api/response/UploadFileResponse.ts`; test `api/FileRoutes.upload.test.ts`, `application/FileCommandService.test.ts`.

**Interfaces:**
- Consumes: `StorageQueryService.getUploadTarget`, `FileStorageProvider`.
- Produces: `FileRepository { insert, findById, search(criteria, page), deleteById }`; `FileRecord = { id, storageId, fileName, fileUrl, mimeType, metaData, createdAt, updatedAt }`.

Trường Mongo: `storage_id, file_name, file_url, mime_type, meta_data, created_at, updated_at`.

`POST /v1/upload` (`Permissions.fileWrite`): multipart part `file`; `storageType`, `storageId`, `metadata` (JSON `{fileName?, metadata?}`) nhận từ form field hoặc query. Response `{id,fileName,storageId,fileUrl}`. Tên mặc định `anonymous-<epochMillis>-<tên gốc>`, CR/LF đổi thành `_`. `meta_data` = metadata người gửi + `_provider`.

- [ ] **Step 1:** Test route: 401; 403 `viewer`; 200 `admin` và `service`, bản ghi đúng; file > `maxUploadBytes` → 413 `FILE_07`; không có file, file rỗng, hoặc `metadata` sai JSON → 400 `FILE_10`; tên `chương một.mp3` lưu đúng; provider lỗi → 502 và không có bản ghi; thư mục tạm rỗng sau mọi trường hợp.
- [ ] **Step 2:** Test client huỷ giữa chừng: không bản ghi, thư mục tạm rỗng.
- [ ] **Step 3:** Chạy → FAIL. Cài `readMultipartUpload(req, { maxBytes, tmpDir })` bằng busboy (`defParamCharset: 'utf8'`, `limits.files = 1`), ghi ra file tạm, xoá trong `finally`.
- [ ] **Step 4:** Chạy → PASS.
- [ ] **Step 5:** `git commit -m "feat: streaming upload"`

### Task 7: Tải và xem

**Package:** `modules/file/{api,api/anonymous,application}`

**Files:** Create `application/FileQueryService.ts`, `api/sendFile.ts`, `api/anonymous/PublicFileRoutes.ts`; modify `api/FileRoutes.ts`, `app.ts` (`application.registerAnonymousRoutes`); test `api/FileRoutes.download.test.ts`.

**Interfaces:**
- Consumes: `FileRepository.findById`, `FileStorageProvider.read`.
- Produces: `FileQueryService.get(id): Promise<FileRecord>`; `sendFile(res, file, content, disposition: 'attachment'|'inline')`.

Đường dẫn: `GET /v1/download/:fileId` (`fileRead`), `GET /v1/public/files/{view,download}/:fileId` (công khai).

- [ ] **Step 1:** Test: download 401/403/200; public không token 200; `POST /file-mcrs/v1/public/files/upload` không token không tạo được gì (404); id không có hoặc không phải ObjectId → 404 `FILE_01`; `view` trả `inline` chỉ với `image/png|jpeg|gif|webp`, `audio/*`, `video/*`, `application/pdf`, `text/plain`; `text/html`, `image/svg+xml` → `attachment`; luôn có `X-Content-Type-Options: nosniff`; tên tiếng Việt ở `filename*=UTF-8''…`; `Range: bytes=0-3` → 206 + `Content-Range`.
- [ ] **Step 2:** Chạy → FAIL, cài đặt (`pipeline(content.body, res)`), chạy → PASS.
- [ ] **Step 3:** `git commit -m "feat: download and public view"`

### Task 8: Quản lý file và kiểm secret cũ

**Package:** `modules/file/api`, `scripts/`

**Files:** Create `api/{AdminFileController,AdminFileRoutes}.ts`, `api/response/AdminFileResponse.ts`, `scripts/verifySecrets.ts`; test `api/AdminFileRoutes.test.ts`, `scripts/verifySecrets.test.ts`.

**Interfaces:**
- Consumes: `FileRepository`, `SecretCipher`, `StorageSecretRepository`.
- Produces: `findUnreadableSecrets(repository, cipher): Promise<string[]>` (id không giải được); lệnh `npm run verify:secrets` in số lượng và id, thoát mã 1 nếu có lỗi.

`/v1/admin/upload-files`: `GET` (phân trang, lọc `fileName`, `storageId`, `mimeType`), `GET /:id`, `DELETE /:id` (chỉ xoá bản ghi, không gỡ khỏi Pinata, như hiện tại). GET dùng `Permissions.view`, DELETE dùng `Permissions.manage`.

- [ ] **Step 1:** Test route 401/403/2xx (GET: `viewer` 200; DELETE: `viewer` 403), lọc và phân trang, xoá rồi tải → 404.
- [ ] **Step 2:** Test script: 1 secret tốt + 1 hỏng → trả đúng id hỏng; output không chứa giá trị.
- [ ] **Step 3:** Chạy → FAIL, cài đặt, chạy → PASS.
- [ ] **Step 4:** `git commit -m "feat: admin file API and legacy secret check"`

### Task 9: Đóng gói, deploy, bỏ Java

**Package:** gốc repo, `cicd/k8s`

**Files:** Create `Dockerfile`, `Jenkinsfile` (`beServicePipeline(service: 'file-mcrs')`), `cicd/k8s/{config.env,secret.keys,secret.example.env,deployment.yaml}`, `README.md`, `src/common/config/deployConfig.test.ts`; modify `AGENTS.md`; delete `src/main/java`, `src/main/resources`, `src/test/java`, `pom.xml`, `mvnw*`, `.mvn`, `cicd/k8s/k8s-configmap.yaml`, `cicd/k8s/.env.example`, `SERVICE_GUIDE.md`, `temp_git_status.txt`.

`secret.keys`: `MONGODB_URI`, `SECRET_ENCRYPTION_KEY`. Ingress `proxy-body-size: "55m"`, `proxy-read-timeout: "120"`. `deployment.yaml` như `tool-mcrs` (request 128Mi, limit 256Mi, `/tmp` là `emptyDir`).

- [ ] **Step 1:** `deployConfig.test.ts` (theo `tool-mcrs`): mọi biến bắt buộc nằm trong `config.env` hoặc `secret.keys`; `PUBLIC_ROUTES=/v1/public/files/**`; không giá trị bí mật nào trong `cicd/`.
- [ ] **Step 2:** Tạo file, xoá Java. `npm ci && npm test && npm run test:integration && npm run typecheck && npm run lint && npm run arch:check && npm run build` → PASS.
- [ ] **Step 3:** README ghi mục "Chuyển từ bản Java", làm theo đúng thứ tự:
  1. Lấy từ cluster tên database đang dùng (điền `MONGODB_DB`), khoá mã hoá secret (điền `SECRET_ENCRYPTION_KEY`) và ingress host (phải là `api.169.58.153.62.nip.io`, địa chỉ web đang khai).
  2. Sao lưu ba collection.
  3. Chạy `npm run verify:secrets` trên bản sao dữ liệu. Có lỗi thì dừng, nhập lại secret đó.
  4. Trên Keycloak: tạo role mới (Task 10), chuyển người dùng từ group `file-storage-*` sang `file-*`, deploy web (Task 11).
  5. Xoá Deployment và Service cũ (selector `app:` đổi thành `app.kubernetes.io/name`, `apply` đè sẽ lỗi), rồi deploy.
  6. Đo RAM sau một ngày, rồi xoá role và group `file-storage-*` còn lại trên Keycloak.
- [ ] **Step 4:** `git commit -m "feat!: replace java service with node"`

### Task 10: Keycloak (`server-install`)

**Package:** `platform/110-keycloak/realm`

**Files:** Create `roles/file.yaml` (`FILE_VIEWER`; `FILE_ADMIN` composite `FILE_VIEWER`; `FILE_SERVICE`; group `file-viewers`, `file-admins`), `clients/file-mcrs.yaml` (chép `tool-mcrs.yaml`, secret `${FILE_MCRS_CLIENT_SECRET}`); delete `roles/file-storage.yaml`; modify `clients/dev-tool-web.yaml` (mapper `file-mcrs-audience`; đổi `FILE_STORAGE_VIEWER|ADMIN` thành `FILE_VIEWER|ADMIN`), `clients/README.md`.

- [ ] **Step 1:** Sửa file như trên.
- [ ] **Step 2:** `bash platform/110-keycloak/realm/merge.sh && node platform/110-keycloak/realm/verify-all.mjs` → không lỗi; realm sinh ra có client `file-mcrs`, ba role mới, không còn `FILE_STORAGE_`.
- [ ] **Step 3:** `git commit -m "feat(keycloak)!: file-mcrs client and FILE_* roles"`

### Task 11: Role trên web (`dev-tool-web`)

**Package:** `src/app/core/auth`

**Files:** Modify `permission.service.ts`; test `permission.service.spec.ts`.

Đọc trước `docs/standards/rules/fe-code-structure-rules.md`. Chỉ đổi tên role `FILE_STORAGE_VIEWER|ADMIN` thành `FILE_VIEWER|ADMIN`; tên quyền của web (`FILE_STORAGE_READ`, `FILE_STORAGE_CONFIG_WRITE`, `FILE_STORAGE_SECRET_WRITE`) giữ nguyên.

- [ ] **Step 1:** Test: user có `FILE_VIEWER` có `FILE_STORAGE_READ`, không có `FILE_STORAGE_CONFIG_WRITE`; `FILE_ADMIN` có cả ba quyền; `FILE_STORAGE_ADMIN` không còn cấp quyền nào.
- [ ] **Step 2:** `npm run test` → FAIL, sửa, chạy lại → PASS.
- [ ] **Step 3:** `git commit -m "feat(auth)!: use FILE_* roles"`

---

## Đối chiếu checklist (mục 14.3 của rule Node.js)

| Nhóm | Task đáp ứng |
|---|---|
| Core lib, không viết lại hạ tầng | 1 |
| Chia theo nghiệp vụ, hướng phụ thuộc, `arch:check` | 1, 3–8 |
| Đặt tên, kích thước, type | mọi task (`lint`, `typecheck`) |
| Express, Mongo, config, một endpoint list mỗi resource | 3, 4, 8, 9 |
| Không buffer vô hạn | 5, 6, 7 |
| Auth fail-closed, 401/403/2xx, public route từ `PUBLIC_ROUTES` | 1, 3, 4, 6, 7, 8 |
| Test và CI | mọi task, 9 |

Ngoại lệ ghi trong PR: `fetch` trực tiếp ở `integrations/pinata`, `integrations/auth`; vitest thay `node:test` (theo `tool-mcrs`); không sinh OpenAPI (như `tool-mcrs`).

Việc ở ngoài plan: admin tạo `file-mcrs-secret` và đặt `FILE_MCRS_CLIENT_SECRET`; gán group `file-admins` / `file-viewers` cho người dùng.
