# Keycloak Authorization Migration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Đưa toàn bộ service và realm Keycloak về `docs/standards/rules/be-keycloak-authorization-rules.md`: client theo tên service, audience đúng, role có tiền tố, không gộp role giữa các client, cấu hình realm dạng code trong `server-install`, và test phân quyền ở mọi controller.

**Architecture:** Realm được quản lý dạng code bằng `keycloak-config-cli` trong repo `server-install`. Mỗi service có một confidential client cùng tên, bật Service Accounts. Service gọi service bằng service account và audience mapper. Mỗi service tự kiểm role qua `core-starter`/`core-security` và có test phân quyền.

**Tech Stack:** Keycloak, `keycloak-config-cli`, YAML/JSON realm config, `core-starter` (Java) và `core-security` (Node.js), JUnit 5 và Vitest, Testcontainers Keycloak nếu cần.

**Spec:** `docs/standards/rules/be-keycloak-authorization-rules.md` (nguồn chính, đặc biệt mục 2, 3, 7, 9, 10, 11, 13, 14). Dẫn chiếu thêm: `docs/standards/specs/trade-bot-mcrs-migration.md` mục 4, `docs/standards/specs/ai-agent-sdk-service-migration.md` mục 2.

## Global Constraints

- Client confidential cùng tên với service; bật Service Accounts; tắt Standard Flow và Direct Access Grants (Rule 2.2).
- Mỗi role có tiền tố tên service/domain (Rule 3.1); cấm role `admin` chung (Rule 3.2).
- Service account chỉ được gán role cần thiết; mỗi role có một dòng lý do trong file realm (Rule 7.2).
- Cấm service dùng `KEYCLOAK_ADMIN`/`KEYCLOAK_ADMIN_PASSWORD` (Rule 2.4 / mục 7).
- File realm không chứa giá trị secret; chỉ tham chiếu `${<SERVICE>_CLIENT_SECRET}`.
- Bộ chuyển role chỉ đọc `realm_access.roles`; cộng `resource_access.<audience>.roles` khi bật cờ.
- Audience bắt buộc cấu hình; thiếu thì không khởi động.
- Test phân quyền bắt buộc cho mỗi controller (Rule 11.1).

## Review Focus

1. Role của client khác bị gộp thành `ROLE_*` → 403 phải xảy ra. Test ở Task 3 của mỗi service.
2. Token không có audience của service → 401. Test ở Task 2.
3. Service account có role thừa → phải có test kiểm tra danh sách role tối thiểu. Task 4.
4. Secret thật bị commit vào `realm/` → verify script phải từ chối. Task 1.
5. Đường dẫn `/v1/internal/**` hoặc actuator bị public → startup phải từ chối. Task 3.

---

### Task 1: Kiểm kê hiện trạng và verify script

**Files:**
- Create: `scripts/keycloak/audit-clients.mjs` (trong repo `server-install`)
- Create: `scripts/keycloak/verify-realm.mjs`
- Test: `scripts/keycloak/verify-realm.test.mjs`

**Interfaces:**
- Consumes: thư mục `platform/110-keycloak/realm/` (YAML/JSON).
- Produces: `verifyRealm(dir): { ok: boolean; errors: string[] }` từ chối file chứa giá trị secret không phải `${...}`, client thiếu Service Accounts, role không có tiền tố, role `admin` chung.

- [ ] **Step 1: Viết test từ chối secret thật**

Fixture có `clientSecret: abc123` → `ok: false`, `errors` chứa tên file.

- [ ] **Step 2: Viết test role không tiền tố**

Role `admin` → `ok: false`.

- [ ] **Step 3: Chạy, xác nhận lỗi**

Run: `node --test scripts/keycloak/verify-realm.test.mjs`
Expected: FAIL.

- [ ] **Step 4: Implement `verifyRealm`**

- [ ] **Step 5: Chạy lại và chạy trên realm hiện tại để lấy danh sách lỗi**

Run: `node scripts/keycloak/verify-realm.mjs platform/110-keycloak/realm`
Expected: exit 0 sau khi các task sau sửa xong; ghi lại danh sách lỗi hiện tại làm baseline.

- [ ] **Step 6: Commit**

```bash
git add scripts/keycloak
git commit -m "ops(keycloak): add realm verification script"
```

### Task 2: Client, audience và service account theo service

**Files:**
- Create: `platform/110-keycloak/realm/clients/<service>.yaml` cho từng service: `trade-bot-mcrs`, `ai-agent-mcrs`, `ai-agent-sdk-service`, `file-mcrs`, `job-service`, `mcp-platform`, `develop-tool-consumer`
- Modify: `platform/110-keycloak/realm/clients/ai-agent-mcrs.yaml` (thêm audience mapper cho `ai-agent-sdk-service`, `trade-bot-mcrs`)
- Test: `scripts/keycloak/clients.test.mjs`

**Interfaces:**
- Consumes: `verifyRealm` của Task 1.
- Produces: client `<service>` với `publicClient: false`, `serviceAccountsEnabled: true`, `standardFlowEnabled: false`, `directAccessGrantsEnabled: false`, `clientSecret: ${<SERVICE>_CLIENT_SECRET}`; audience mapper `aud` trỏ tới client đích.

- [ ] **Step 1: Viết test mỗi service có client đúng cấu hình**

Đọc từng file client: thiếu `serviceAccountsEnabled` hoặc bật `standardFlowEnabled` → FAIL.

- [ ] **Step 2: Chạy, xác nhận lỗi**

Run: `node --test scripts/keycloak/clients.test.mjs`
Expected: FAIL với service chưa có file.

- [ ] **Step 3: Tạo file client cho từng service**

- [ ] **Step 4: Chạy lại**

Run: `node --test scripts/keycloak/clients.test.mjs`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add platform/110-keycloak/realm/clients scripts/keycloak
git commit -m "feat(keycloak): define confidential clients and audience mappers per service"
```

### Task 3: Role có tiền tố, group và lý do gán role

**Files:**
- Create: `platform/110-keycloak/realm/roles/<domain>.yaml` (ví dụ `trade-bot.yaml`, `ai-sdk.yaml`, `file.yaml`)
- Create: `platform/110-keycloak/realm/groups/<domain>.yaml`
- Modify: `platform/110-keycloak/realm/clients/*.yaml` (gán role của service account, kèm comment lý do)
- Test: `scripts/keycloak/roles.test.mjs`

**Interfaces:**
- Consumes: Task 2.
- Produces: role `TRADE_BOT_*`, `AI_SDK_*` (`AI_SDK_SERVICE` cho `ai-agent-mcrs`), `FILE_*`; mỗi role service account có comment ghi lý do.

- [ ] **Step 1: Viết test tiền tố và lý do**

Mỗi role có tên bắt đầu bằng tiền tố domain; role gán cho service account có dòng `# reason:`.

- [ ] **Step 2: Chạy, xác nhận lỗi**

Run: `node --test scripts/keycloak/roles.test.mjs`
Expected: FAIL.

- [ ] **Step 3: Tạo role và group, sửa gán role**

Role `trade_bot_admin` cũ chuyển dần theo `specs/trade-bot-mcrs-migration.md` mục 4.3.

- [ ] **Step 4: Chạy lại**

Run: `node --test scripts/keycloak/roles.test.mjs`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add platform/110-keycloak/realm scripts/keycloak
git commit -m "feat(keycloak): prefixed roles, groups and documented service account grants"
```

### Task 4: Áp dụng bằng keycloak-config-cli (idempotent)

**Files:**
- Modify: `platform/110-keycloak/post-install.sh`
- Create: `clusters/<cụm>/secrets/authentication/keycloak-clients.env` (giá trị thật, không commit)
- Create: `clusters/<cụm>/secrets/authentication/keycloak-clients.env.example` (giá trị rỗng)

**Interfaces:**
- Consumes: Task 1–3.
- Produces: `./install.sh <cụm> keycloak` áp dụng realm, chạy được nhiều lần cùng kết quả.

- [ ] **Step 1: Viết verify idempotent**

Chạy `keycloak-config-cli` hai lần; lần hai không tạo thay đổi (log `0 changes`).

- [ ] **Step 2: Chạy, xác nhận lỗi**

Expected: FAIL trước khi sửa script.

- [ ] **Step 3: Sửa `post-install.sh`, thêm file example**

- [ ] **Step 4: Chạy lại trên cụm dev**

Run: `./install.sh dev keycloak`
Expected: lần hai báo không có thay đổi.

- [ ] **Step 5: Commit**

```bash
git add platform/110-keycloak clusters/*/secrets/authentication/keycloak-clients.env.example
git commit -m "ops(keycloak): apply realm config idempotently"
```

### Task 5: Service không dùng admin Keycloak; public routes và internal

**Files (mỗi service Java và Node.js):**
- Modify: `application.yml` hoặc `.env.example` (bỏ `KEYCLOAK_ADMIN*`, khai báo `devtool.web.security.public-routes`/`PUBLIC_ROUTES`)
- Test: `src/test/java/.../security/PublicRoutesTest.java` hoặc `test/security/public-routes.test.ts`

**Interfaces:**
- Consumes: `core-starter` (Java) `devtool.web.security.*`; `core-starter` (Node.js) `registerAnonymousRoutes`.
- Produces: `/v1/internal/**` và `/actuator/**` không nằm trong public routes; startup từ chối nếu có.

- [ ] **Step 1: Viết test startup từ chối `/v1/internal/**` trong public routes**

- [ ] **Step 2: Chạy, xác nhận lỗi**

Expected: FAIL.

- [ ] **Step 3: Sửa cấu hình, bỏ `KEYCLOAK_ADMIN*`**

Service cần quản lý user dùng service account riêng với role `realm-management` cụ thể và ghi lý do trong PR (Rule 2.4).

- [ ] **Step 4: Chạy lại**

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/main application.yml .env.example test
git commit -m "fix(security): remove keycloak admin credentials and lock internal routes"
```

### Task 6: Test phân quyền ở mỗi controller

**Files (mỗi service):**
- Create: `src/test/java/.../security/<Controller>SecurityTest.java` hoặc `test/security/<controller>.test.ts`
- Modify: `src/test/java/.../support/TestSecurityConfig.java` (dùng test-jar của `core-starter`)

**Interfaces:**
- Consumes: `core-starter` test-jar (`TestSecurityConfig`, `jwtWithRoles(...)`) hoặc `core-security/testing` (`createTestJwks`, `jwtWithRoles`, `createTestSecurityConfig`).
- Produces: bảng quyền trong test (`Rule Keycloak 11.3`).

- [ ] **Step 1: Viết test 401, 403, 2xx cho mỗi endpoint**

Token không có role → 403; không có token → 401; có role → 2xx.

- [ ] **Step 2: Chạy, xác nhận lỗi**

Run: `mvn -B test -Dtest=*SecurityTest` hoặc `npm test -- security`
Expected: FAIL trước khi gán quyền đúng.

- [ ] **Step 3: Gắn quyền vào controller (`@PreAuthorize`/`requirePermission`)**

- [ ] **Step 4: Chạy lại**

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/test
git commit -m "test(security): add authorization tests for every controller"
```

---

## Self-Review

**Spec coverage:** Rule Keycloak mục 2 → Task 2; mục 3 → Task 3; mục 4 → Task 3 và Task 6; mục 7 → Task 3 (lý do) và Task 5; mục 9 → Task 5; mục 10 → Task 1, 4; mục 11 → Task 6; mục 13 → đã đưa vào core plan, Task 5 kiểm tra lại; mục 14 → Task 1 (verify) và Task 6. Khớp.

**Type consistency:** tên role `TRADE_BOT_*`, `AI_SDK_SERVICE`, client `<service>` dùng nhất quán.

**Review Focus:** mỗi dòng có task và test tương ứng.

**Proportion:** Plan tham chiếu rule, không chép nội dung.

**Lưu ý:** vị trí repo `server-install` chưa xác nhận trong workspace này; Task 1 cần xác nhận trước.
