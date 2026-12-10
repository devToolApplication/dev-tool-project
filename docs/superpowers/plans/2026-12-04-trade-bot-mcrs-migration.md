# trade-bot-mcrs Migration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Chuyển `services/trade-bot-mcrs` (Spring Boot 3.5.0, core `0.0.41`) sang core Java `1.0.0`: hợp đồng lỗi và phân trang, phân quyền Keycloak, config có kiểu, và deploy theo rule.

**Architecture:** Bỏ `BaseService`, `BaseResponse`, `BasePageResponse`, `BusinessException`, `Ensure` và các `…Storage` đang bọc repository. Service gọi thẳng repository; query phức tạp đặt trong `…RepositoryImpl` dùng `MongoTemplate`. Quyền đọc qua `Permissions` (đã có sẵn).

**Tech Stack:** Java 21, Spring Boot 3.5.0, `develop-tool-core-lib` → `develop-tool-core-parent:1.0.0`, Spring Data MongoDB, Lombok, `archunit-junit5` 1.3.0, JUnit 5, Testcontainers.

**Spec:** `docs/standards/specs/trade-bot-mcrs-migration.md`; phụ thuộc `docs/standards/specs/modules/java/*.md`, `docs/standards/rules/be-code-structure-rules.md`, `docs/standards/rules/be-keycloak-authorization-rules.md`, `docs/standards/rules/deployment-k8s-rules.md`.

## Hiện trạng (đã kiểm tra code)

- `pom.xml`: `groupId` `com.lamld`, `artifactId` `trade-bot-mcrs`, `0.0.1-SNAPSHOT`; parent `spring-boot-starter-parent` `3.5.0`; dependency `com.devToolApplication:develop-tool-core-lib:0.0.41`; có thêm `jackson-datatype-jsr310`, `archunit-junit5` 1.3.0, `caffeine`, `spring-boot-starter-websocket`, `lombok`, `spring-boot-devtools`.
- Java: **64 file** trong `src/main/java`, **15 file** test.
- Package gốc: `com.lamld.tradebotmcrs` (`common/`, `modules/`). **Có một thư mục sai tên** `src/main/java/com/lamld/trade-bot-mcrs/modules/` (tên có dấu `-`, không hợp lệ làm package). Phải kiểm tra và gộp/xoá trước khi làm.
- Module hiện có:
  - `modules/secret/`: `api/TradeBotSecretController.java`, `api/TradeBotSecretUserController.java`, `application/TradeBotSecretCommandService.java`, `application/TradeBotSecretQueryService.java`, `infrastructure/persistence/TradeBotSecretEntity.java`, `TradeBotSecretRepository.java`, `TradeBotSecretStorage.java`.
  - `modules/tradingconfig/`: `api/ConfigController.java`, `api/request/ConfigCreateRequest.java`, `ConfigUpdateRequest.java`, `api/response/ConfigResponse.java`, `application/ConfigCommandService.java`, `ConfigQueryService.java`, `infrastructure/persistence/ConfigEntity.java`, `ConfigRepository.java`, `ConfigStorage.java`.
  - `modules/marketdata/`: `domain/`, `infrastructure/persistence/` (giữ lại, xem Quyết định đã chốt).
- `common/`: `config/ClockConfig.java`, `config/ExecutorConfig.java`, `util/Ensure.java` (bản riêng, trùng với core), `error/` (đã có), `security/Permissions.java` (đã có).
- Import từ core hiện tại: `vn.devTool.core.base.BaseService`, `base.BaseResponse`, `base.BasePageResponse`, `base.BaseEntity`, `base.type.Status`, `base.type.BusinessErrorCode`, `exceptions.BusinessException`, `constants.UserRole`, `utils.JsonUtils`.
- `UserRole` dùng ở `TradeBotSecretController.java` và `ConfigController.java`.

## Quyết định đã chốt (2026-12-04)

- `modules/marketdata/`: **giữ lại và sửa tiếp** (quyết định 2026-12-04, thay cho quyết định "bỏ hẳn" trước đó). Spec của module là `docs/superpowers/specs/tradebot/trade-bot-mcrs/marketdata.md`, plan là `2026-12-04-tradebot-p0-marketdata.md`. Migration chỉ đổi import sang core 1.0.0 cho các file marketdata đang dùng `common.error.*` và `common.util.Ensure` (P0 Task 1 làm phần này nếu migration chạy trước).
- Giữ `archunit-junit5` (P0 Task 1 thêm rule kiến trúc), `spring-boot-starter-websocket` (P0 Task 10 và STOMP ở P3 Task 9) và `caffeine` (`SeriesCache` ở P0 Task 9). Không xoá khỏi pom.
- Chuyển thẳng core sang `develop-tool-core-parent:1.0.0`.

## Global Constraints

- Hợp đồng: không tìm thấy bản ghi → 404 `COMMON_404`; trùng category/key → 409 `COMMON_409`.
- Chỉ một endpoint list có phân trang mỗi tài nguyên: `GET /v1/admin/configs`, `GET /v1/admin/trade-bot-secrets`. Bỏ `/page` và endpoint không phân trang.
- `page` đánh số từ 0. Không đặt `spring.data.web.pageable.sort-parameter`.
- Không `extends BaseService`; không lớp `…Storage`.
- Mapping viết tay; trạng thái `enum`; DTO `record`; UTF-8 No BOM.
- Không commit secret thật. Secret thật ở `server-install`.
- `mvn -B verify` pass 100%.

## Review Focus

1. Frontend còn gọi `/page` hoặc dựa vào `COMMON_001` → lỗi E2E. Task 3, Task 9.
2. Config có kiểu: giá trị cũ không parse được → migrate dừng, không ghi đè. Task 6.
3. Role cũ `trade_bot_admin` vẫn hoạt động trong giai đoạn chuyển. Task 5.
4. `sort=` không hợp lệ → 400 `COMMON_400`, không bỏ qua âm thầm. Task 3.
5. Secret bị commit nhầm → pipeline đỏ. Task 8.

---

### Task 1: Chuẩn hoá thư mục và dependency

**Files:**
- Inspect/Modify: `src/main/java/com/lamld/trade-bot-mcrs/modules/` (thư mục sai tên; chuyển file vào `com/lamld/tradebotmcrs/modules/` nếu có file, sau đó xoá thư mục rỗng)
- Modify: `pom.xml` (parent `develop-tool-core-parent:1.0.0`; dependency `core-starter`, `core-mongo`; bỏ `develop-tool-core-lib:0.0.41`; bỏ version ghim `jackson-datatype-jsr310`; giữ `<repositories>` GitHub Packages)
- Modify: `src/main/java/com/lamld/tradebotmcrs/TradeBotMcrsApplication.java` (bỏ `@ComponentScan({"com.lamld", "vn.devTool.core"})`)

**Interfaces:**
- Consumes: `develop-tool-core-parent:1.0.0`.
- Produces: service build và khởi động với core `1.0.0`.

- [ ] **Step 1: Test thư mục sai tên không còn**

Run: `find src/main/java -type d -name "trade-bot-mcrs"` → không có kết quả.
Expected: FAIL trước khi xoá.

- [ ] **Step 2: Gộp và xoá thư mục sai tên, sửa pom và `@ComponentScan`**

- [ ] **Step 3: Chạy test context**

Run: `mvn -B -Dtest=TradeBotMcrsApplicationTest test`
Expected: PASS (context load với Testcontainers Mongo).

- [ ] **Step 4: Commit**

```bash
git add pom.xml src/main/java
git commit -m "build(trade-bot): move to core 1.0.0 parent and fix package layout"
```

### Task 2: Cấu hình YAML theo spec

**Files:**
- Modify: `src/main/resources/application.yml` (khai báo `spring.security.oauth2.resourceserver.jwt.issuer-uri`, `devtool.web.security.*`, `devtool.openapi.*`; bỏ `spring.security.public-routes`, `cors-allow-url`, `springdoc.*`, `spring.data.web.pageable.sort-parameter: id,asc`; bỏ `spring.data.redis.*`)
- Modify: `.env.example`, `cicd/k8s/.env.example`

**Interfaces:**
- Consumes: `core-starter` properties (Task 1).
- Produces: cấu hình không còn key đã bỏ.

- [ ] **Step 1: Test không còn key cũ**

Test đọc `application.yml` và báo lỗi nếu còn `sort-parameter`, `spring.data.redis`, `springdoc.`.
Expected: FAIL trước khi sửa.

- [ ] **Step 2: Sửa YAML và `.env.example`**

- [ ] **Step 3: Chạy lại**

Expected: PASS.

- [ ] **Step 4: Commit** — `git commit -m "chore(trade-bot): align yaml and env with core 1.0.0 keys"`

### Task 3: Hợp đồng lỗi và phân trang ở controller

**Files:**
- Modify: `src/main/java/com/lamld/tradebotmcrs/modules/tradingconfig/api/ConfigController.java`
- Modify: `src/main/java/com/lamld/tradebotmcrs/modules/secret/api/TradeBotSecretController.java`
- Modify: `src/main/java/com/lamld/tradebotmcrs/modules/secret/api/TradeBotSecretUserController.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/common/error/TradeBotErrorCode.java` (nếu chưa có; implement `ErrorCode` của core)
- Test: `src/test/java/com/lamld/tradebotmcrs/modules/tradingconfig/api/ConfigControllerTest.java`, `.../secret/api/TradeBotSecretControllerTest.java`

**Interfaces:**
- Consumes: `core-common` (`NotFoundException`, `ConflictException`, `ApiResponse`, `PageResponse`), `core-starter` `GlobalExceptionHandler`.
- Produces: `GET /v1/admin/configs?category=&key=&page=&size=&sort=` → `ApiResponse<PageResponse<ConfigResponse>>`; `GET /v1/admin/trade-bot-secrets` tương tự.

- [ ] **Step 1: Test 404 và 409** — `GET /v1/admin/configs/{unknown}` → 404 `COMMON_404`; trùng `category+key` → 409 `COMMON_409`.
- [ ] **Step 2: Test sort không hợp lệ** — `?sort=unknown,asc` → 400 `COMMON_400`.
- [ ] **Step 3: Test endpoint cũ đã bỏ** — `GET /v1/admin/configs/page` → 404.
- [ ] **Step 4: Chạy, xác nhận lỗi** — `mvn -B -Dtest=ConfigControllerTest,TradeBotSecretControllerTest test` → FAIL.
- [ ] **Step 5: Implement** — thay `BusinessException` bằng `NotFoundException`/`ConflictException`; bỏ `/page` và endpoint không phân trang.
- [ ] **Step 6: Chạy lại** — PASS.
- [ ] **Step 7: Commit** — `git commit -m "feat(trade-bot): align error contract and paging with core 1.0.0"`

### Task 4: Bỏ `BaseService` và các `…Storage`

**Files:**
- Delete: `modules/tradingconfig/infrastructure/persistence/ConfigStorage.java`, `modules/secret/infrastructure/persistence/TradeBotSecretStorage.java`
- Modify: `modules/tradingconfig/application/ConfigQueryService.java`, `ConfigCommandService.java`, `modules/secret/application/TradeBotSecretQueryService.java`, `TradeBotSecretCommandService.java` (gọi thẳng repository; bỏ `extends BaseService`)
- Modify: `modules/tradingconfig/infrastructure/persistence/ConfigEntity.java`, `modules/secret/infrastructure/persistence/TradeBotSecretEntity.java` (extends `AuditableEntity`, `BaseEntity` bỏ)
- Create: `modules/tradingconfig/infrastructure/persistence/ConfigRepositoryCustom.java`, `ConfigRepositoryImpl.java`; `modules/secret/infrastructure/persistence/TradeBotSecretRepositoryCustom.java`, `TradeBotSecretRepositoryImpl.java`
- Test: `src/test/java/.../tradingconfig/infrastructure/persistence/ConfigRepositoryImplTest.java`

**Interfaces:**
- Consumes: `core-mongo` `AuditableEntity`.
- Produces: `ConfigRepositoryCustom.findPage(String category, String key, Pageable pageable): Page<ConfigEntity>`; tương tự cho secret.

- [ ] **Step 1: Test query lọc và phân trang** — Testcontainers Mongo: lọc `category`, `key`; trang 0-based đúng.
- [ ] **Step 2: Chạy, xác nhận lỗi** — FAIL.
- [ ] **Step 3: Implement và xoá `…Storage`**. Chuẩn hoá `category`/`key` bằng `TextUtils.normalizeCode` ở request/command.
- [ ] **Step 4: Chạy lại** — PASS.
- [ ] **Step 5: Commit** — `git commit -m "refactor(trade-bot): remove storage layer and BaseService"`

### Task 5: Phân quyền `TRADE_BOT_*`

**Files:**
- Modify: `src/main/java/com/lamld/tradebotmcrs/common/security/Permissions.java` (đã có)
- Modify: `modules/tradingconfig/api/ConfigController.java`, `modules/secret/api/TradeBotSecretController.java` (thay `UserRole.HAS_TRADE_BOT_ADMIN` bằng `Permissions.CAN_*`)
- Modify (repo `server-install`): realm role `TRADE_BOT_*`, service account `trade-bot-mcrs`
- Test: `src/test/java/.../common/security/PermissionsTest.java`

**Interfaces:**
- Consumes: `core-starter` `RequestContext.hasRole`.
- Produces: `Permissions.CAN_WRITE_CONFIG`, `Permissions.CAN_READ_CONFIG`, `Permissions.CAN_MANAGE_SECRET` (tên theo mục 4.1 spec).

- [ ] **Step 1: Test 403 khi thiếu role mới** — token không có `TRADE_BOT_ADMIN` → `PUT /v1/admin/configs/{id}` → 403.
- [ ] **Step 2: Test 2xx khi có role** — token có role → 2xx.
- [ ] **Step 3: Chạy, xác nhận lỗi** — FAIL.
- [ ] **Step 4: Implement** — giai đoạn chuyển: chấp nhận cả `trade_bot_admin` cũ đến ngày gỡ đã định trong spec mục 4.3.
- [ ] **Step 5: Chạy lại** — PASS.
- [ ] **Step 6: Commit** — `git commit -m "feat(trade-bot): TRADE_BOT_* roles via Permissions"`

### Task 6: Config có kiểu

**Files:**
- Create: `src/main/java/com/lamld/tradebotmcrs/modules/tradingconfig/domain/ConfigKey.java` (enum; mỗi key có `category`, `key`, kiểu giá trị)
- Modify: `modules/tradingconfig/infrastructure/persistence/ConfigEntity.java` (`value` lưu dạng cấu trúc; không lưu `valueType`)
- Modify: `modules/tradingconfig/api/ConfigController.java` (thêm `GET /v1/admin/config-keys`)
- Create: `scripts/migrate-config-value` (chạy một lần; dừng khi gặp bản ghi không parse được)
- Test: `src/test/java/.../tradingconfig/ConfigValueMigrationTest.java`

**Interfaces:**
- Consumes: `core-common` `JsonCodec`.
- Produces: `ConfigKey { String category(); String key(); Class<?> valueType(); }`; `GET /v1/admin/config-keys` → `ApiResponse<List<ConfigKeyResponse>>`.

- [ ] **Step 1: Test migrate dừng khi bản ghi lỗi** — không ghi đè; báo id.
- [ ] **Step 2: Test `valueType` lấy từ `ConfigKey`** — khi đọc.
- [ ] **Step 3: Chạy, xác nhận lỗi** — FAIL.
- [ ] **Step 4: Implement**.
- [ ] **Step 5: Chạy lại** — PASS.
- [ ] **Step 6: Commit** — `git commit -m "feat(trade-bot): typed config values with ConfigKey and migration"`

### Task 7: `AuditableEntity` và `Instant`

**Files:**
- Modify: `modules/tradingconfig/infrastructure/persistence/ConfigEntity.java`, `modules/secret/infrastructure/persistence/TradeBotSecretEntity.java` (`LocalDateTime` → `Instant`; field Mongo giữ `created_at`, `updated_at`)
- Modify: các chỗ dùng `ModelMapper` hoặc `MapperUtil` (xoá, mapping viết tay)
- Test: `src/test/java/.../common/AuditableEntityMigrationTest.java`

**Interfaces:**
- Consumes: `core-mongo` `AuditableEntity`.
- Produces: `createdAt`, `updatedAt` kiểu `Instant`.

- [ ] **Step 1: Test đọc bản ghi cũ** — `created_at` dạng cũ đọc được.
- [ ] **Step 2: Chạy, xác nhận lỗi** — FAIL.
- [ ] **Step 3: Implement** — không migrate dữ liệu (spec mục 6.3).
- [ ] **Step 4: Chạy lại** — PASS.
- [ ] **Step 5: Commit** — `git commit -m "refactor(trade-bot): AuditableEntity with Instant timestamps"`

### Task 8: Secret và deploy

**Files:**
- Create: `cicd/k8s/secret.keys`, `cicd/k8s/secret.example.env` (rỗng)
- Modify: `.gitignore` (chặn `cicd/k8s/*.env`, ngoại lệ `config.env`, `secret.example.env`)
- Modify: `Jenkinsfile`, `cicd/` theo `deployment-k8s-rules.md` (xem plan K8s)
- Modify (repo `server-install`): `clusters/<cụm>/secrets/dev-tool-application/trade-bot-mcrs-secret.env`

**Interfaces:**
- Consumes: Rule Deploy mục 4, 8.
- Produces: Secret `trade-bot-mcrs-secret`.

- [ ] **Step 1: Test check-secret** — `secret.example.env` có giá trị → exit khác 0.
- [ ] **Step 2: Chạy, xác nhận lỗi** — FAIL.
- [ ] **Step 3: Implement** — `apply --server-side` rồi `rollout status`; hỏng thì `rollout undo`.
- [ ] **Step 4: Chạy lại** — exit 0.
- [ ] **Step 5: Commit** — `git commit -m "ops(trade-bot): separate secret manifest and rollout checks"`

### Task 9: E2E frontend

**Files:**
- Modify (submodule `web/dev-tool-web`): các service gọi `/page` hoặc endpoint không phân trang
- Create: `web/dev-tool-web/e2e/trade-bot-config.spec.ts`

**Interfaces:**
- Consumes: endpoint mới của Task 3.
- Produces: E2E Playwright chạy trên Chromium với Keycloak thật, đăng nhập bằng biến `E2E_KEYCLOAK_USERNAME`/`E2E_KEYCLOAK_PASSWORD`.

- [ ] **Step 1: Viết E2E** — mở màn hình config, kiểm phân trang và 404 hiển thị đúng.
- [ ] **Step 2: Chạy, xác nhận lỗi** — `npm run e2e -- trade-bot-config` → FAIL trước khi FE đổi endpoint.
- [ ] **Step 3: Sửa FE gọi endpoint mới.**
- [ ] **Step 4: Chạy lại** — PASS.
- [ ] **Step 5: Commit trong submodule** — `git commit -m "feat(fe): call trade-bot paged endpoints"`

---

## Self-Review

**Spec coverage:** Spec mục 2 → Task 3; mục 3.1 → Task 1, 2; 3.2 → Task 4; 3.3 → Task 7; 3.4 → Task 6; 4 → Task 5; 5 → Task 8; 6 → thứ tự task.

**Type consistency:** `TradeBotErrorCode`, `Permissions`, `ConfigKey`, `ConfigRepositoryCustom` cùng tên.

**Review Focus:** mỗi dòng có task và test.

**Proportion:** Plan ghi file, không chép code.
