# Quy tắc phân quyền Keycloak cho service

> Mục tiêu: **mọi API đều biết rõ ai được gọi, kiểm tra ở backend, không tin bất cứ thứ gì client tự khai.**
> **PHẢI** = bắt buộc, review sẽ chặn. **NÊN** = mặc định, được lệch nếu ghi lý do trong PR.
> Áp dụng cho mọi service Java dùng core lib `develop-tool-core` ≥ 1.0.0 (`core-starter`, `core-client`) và mọi service Node.js dùng `@devtoolapplication/core-starter` ≥ 1.0.0. Ví dụ code viết bằng Java; cách làm bằng Node.js (`Permissions.ts`, `secureRoutes`, `core-security/testing`) ở `rules/backend-nodejs-coding-rules.md` mục 12.1.
> Liên quan: `rules/be-code-structure-rules.md` (mục 2.5, 9), `specs/2026-12-03-core-lib-starters-design.md` (4.3, 4.6, 5.4), `specs/decisions/ADR-001-ai-agent-integration.md`, `rules/deployment-k8s-rules.md`.

---

## Mục lục

1. [Nguyên tắc](#1-nguyên-tắc)
2. [Mô hình Keycloak](#2-mô-hình-keycloak)
3. [Đặt tên role](#3-đặt-tên-role)
4. [Từ role đến quyền trong code](#4-từ-role-đến-quyền-trong-code)
5. [Kiểm tra quyền ở đâu](#5-kiểm-tra-quyền-ở-đâu)
6. [Quy ước đường dẫn và mức bảo vệ](#6-quy-ước-đường-dẫn-và-mức-bảo-vệ)
7. [Service gọi service](#7-service-gọi-service)
8. [Quyền theo dữ liệu (ai sở hữu bản ghi)](#8-quyền-theo-dữ-liệu-ai-sở-hữu-bản-ghi)
9. [Token và cấu hình resource server](#9-token-và-cấu-hình-resource-server)
10. [Cấu hình Keycloak dạng code](#10-cấu-hình-keycloak-dạng-code)
11. [Test phân quyền](#11-test-phân-quyền)
12. [Áp dụng cho trade-bot-mcrs](#12-áp-dụng-cho-trade-bot-mcrs) (đã chuyển sang file riêng)
13. [Việc core lib phải hỗ trợ](#13-việc-core-lib-phải-hỗ-trợ)
14. [Checklist review](#14-checklist-review)

---

## 1. Nguyên tắc

1. **Chặn mặc định.** Request nào không khớp public route đều phải có token hợp lệ (`core-starter` đã cấu hình `anyRequest().authenticated()`). Endpoint nào không có `@PreAuthorize` thì coi là **lỗi**, không phải "ai đăng nhập cũng được".
2. **Backend tự kiểm tra.** Frontend ẩn nút chỉ để hiển thị cho gọn. Backend PHẢI kiểm tra quyền độc lập cho mọi endpoint.
3. **Quyền tối thiểu.** Mỗi người dùng, service account và agent AI chỉ có đúng các role cần cho việc của mình. Không dùng chung role "admin" cho mọi thứ.
4. **Danh tính chỉ lấy từ token đã xác minh.** `userId`, `username`, tác giả, `createdBy` lấy qua `RequestContext` (do core điền từ JWT). Không nhận từ body, query hay header client gửi (xem 7.4 cho ngoại lệ service account).
5. **Một nơi định nghĩa quyền.** Mỗi service có đúng một class `common/security/Permissions` chứa mọi biểu thức `@PreAuthorize`. Không viết chuỗi `hasRole(...)` rải rác.
6. **Cấu hình Keycloak là code.** Role, client, composite, group được khai báo trong repo `server-install` (`platform/110-keycloak/realm/`) và thay đổi qua PR (mục 10). Không tạo tay trên giao diện admin rồi quên ghi lại.

---

## 2. Mô hình Keycloak

### 2.1. Realm

- Một realm cho toàn hệ thống: `develop_tool_realm`.
- Không tạo realm riêng cho từng service.

### 2.2. Client

| Loại client | Đặt tên | Kiểu | Dùng cho |
|---|---|---|---|
| Frontend | `develop_tool_web` | **Public**, Standard Flow + **PKCE (S256)**, không có client secret | Người dùng đăng nhập trên trình duyệt |
| Mỗi backend service | đúng tên service: `trade-bot-mcrs`, `ai-agent-mcrs`, `file-mcrs`… | **Confidential**, bật **Service Accounts**, tắt Standard Flow và Direct Access Grants | (1) Là `audience` mà token phải hướng tới; (2) service account để service này gọi service khác |
| Công cụ ngoài (nếu có) | `<tên-công-cụ>-client` | Confidential, chỉ Service Accounts | Script, job bên ngoài cụm |

Quy tắc:
- **Một service, một client.** Không dùng chung một client (và client secret) cho nhiều service.
- Client secret do admin đặt (không để Keycloak tự sinh). Giá trị nằm ở `server-install/clusters/<cụm>/secrets/authentication/keycloak-clients.env` để áp vào Keycloak, và ở Secret của đúng service đó (`rules/deployment-k8s-rules.md`, mục 4).
- **Cấm** service dùng tài khoản admin Keycloak (`KEYCLOAK_ADMIN` / `KEYCLOAK_ADMIN_PASSWORD`). Service cần quản lý user thì tạo service account riêng, chỉ gán đúng role `realm-management` cần dùng (ví dụ `view-users`), và ghi lý do trong PR.
- Bật **Direct Access Grants** (đăng nhập bằng mật khẩu qua API) là **cấm**, trừ client test ở môi trường dev.

### 2.3. Audience

Token gửi tới service X PHẢI có `aud` chứa client id của X. Cách làm:
- Trong client `develop_tool_web`, thêm **Audience mapper** (`Included Client Audience`) cho từng service mà frontend gọi.
- Service account của service A muốn gọi service B: thêm Audience mapper `B` vào client `A`.
- Service X cấu hình `spring.security.oauth2.resourceserver.jwt.audiences=<client-id của X>` (mục 9). Token thiếu audience đúng sẽ bị trả 401.

Lý do: không có kiểm tra audience thì token cấp cho service này dùng được ở mọi service khác trong realm.

### 2.4. Realm role, client role, group

| Khái niệm | Dùng để | Quy tắc |
|---|---|---|
| **Realm role** | Quyền nghiệp vụ dùng trong `@PreAuthorize` | Đây là nơi **duy nhất** khai báo role phân quyền. Tên có tiền tố service (mục 3) |
| **Composite role** | Bậc quyền: ADMIN bao gồm OPERATOR, OPERATOR bao gồm VIEWER | Dùng để code chỉ cần kiểm tra mức tối thiểu |
| **Group** | Gán quyền cho người | Người dùng được đưa vào group (`trade-bot-admins`…), group mang role. **Không** gán role trực tiếp cho từng người |
| **Client role** | Không dùng cho phân quyền nghiệp vụ | Chỉ dùng cho role kỹ thuật của Keycloak (`realm-management`…). Lý do ở mục 13 |

---

## 3. Đặt tên role

### 3.1. Mẫu tên

```
<TIỀN_TỐ_SERVICE>_<MỨC>
```

- Viết HOA, `SNAKE_CASE`.
- Tiền tố service ngắn, cố định, **mỗi service một tiền tố riêng**: `TRADE_BOT` (`trade-bot-mcrs`), `AI_AGENT` (`ai-agent-mcrs`), `AI_SDK` (`ai-agent-sdk-service`), `FILE`, `JOB`… Hai service không dùng chung tiền tố, kể cả khi cùng nghiệp vụ, vì role `<TIỀN_TỐ>_SERVICE` của service này không được mở API của service kia.
- Mức lấy từ bảng dưới. Không tự đặt mức mới khi bảng đã đủ.

| Mức | Ý nghĩa | Bao gồm (composite) |
|---|---|---|
| `VIEWER` | Chỉ đọc | — |
| `OPERATOR` | Thao tác vận hành, không đổi cấu hình | `VIEWER` |
| `ADMIN` | Đổi cấu hình, duyệt, xoá | `OPERATOR` |
| `AI` | Agent AI gọi qua service account (ADR-001) | Không bao gồm role khác, quyền được liệt kê riêng |
| `SERVICE` | Service khác gọi API nội bộ `/v1/internal/**` | Không bao gồm role khác |

Spring nhận role `TRADE_BOT_ADMIN` thành authority `ROLE_TRADE_BOT_ADMIN`. Trong `@PreAuthorize` viết `hasRole('TRADE_BOT_ADMIN')`.

### 3.2. Cấm

- Role không có tiền tố (`admin`, `user`): trùng tên giữa các service, ai có `admin` ở đâu cũng thành admin mọi nơi.
- Role mang tên người hoặc tên màn hình (`LAM_ROLE`, `CONFIG_SCREEN`).
- Đổi tên role đã dùng mà không chuyển dần (cách chuyển: `specs/trade-bot-mcrs-migration.md` mục 4.3).

---

## 4. Từ role đến quyền trong code

### 4.1. Hai lớp: role và quyền

- **Role** là thứ Keycloak cấp (mục 3).
- **Quyền** là việc được làm trong service, đặt tên theo hành động: `CAN_READ`, `CAN_OPERATE_RUNTIME`, `CAN_WRITE_CONFIG`…
- Controller chỉ dùng **quyền**. Bảng "quyền nào gồm role nào" nằm trong **một** class `Permissions`.

Nhờ vậy khi thêm role mới (ví dụ `TRADE_BOT_AI` được đọc), chỉ sửa một dòng trong `Permissions`, không phải sửa từng controller.

### 4.2. Class `Permissions`

```java
// common/security/Permissions.java
/**
 * Biểu thức @PreAuthorize của trade-bot-mcrs. Chỉ class này được viết hasRole/hasAnyRole.
 * Role là realm role Keycloak; ADMIN ⊃ OPERATOR ⊃ VIEWER là composite trong Keycloak,
 * nên mỗi quyền chỉ cần liệt kê role thấp nhất được phép.
 */
public final class Permissions {

    private Permissions() {
    }

    // Role (realm role Keycloak, không có tiền tố ROLE_)
    public static final String VIEWER = "TRADE_BOT_VIEWER";
    public static final String OPERATOR = "TRADE_BOT_OPERATOR";
    public static final String ADMIN = "TRADE_BOT_ADMIN";
    public static final String AI = "TRADE_BOT_AI";

    // Quyền dùng trong @PreAuthorize
    public static final String CAN_READ = "hasAnyRole('" + VIEWER + "','" + AI + "')";
    public static final String CAN_OPERATE_RUNTIME = "hasRole('" + OPERATOR + "')";
    public static final String CAN_WRITE_DRAFT = "hasAnyRole('" + ADMIN + "','" + AI + "')";
    public static final String CAN_WRITE_CONFIG = "hasRole('" + ADMIN + "')";
}
```

Quy tắc:
- Hằng role khớp **đúng** tên realm role, không thêm `ROLE_`.
- Hằng quyền bắt đầu bằng `CAN_` và là động từ.
- `@PreAuthorize("hasRole('...')")` viết thẳng trong controller là **cấm**.
- Quyền phức tạp hơn role (chủ bản ghi, trạng thái job AI…) không nhét vào SpEL dài. Dùng `@PreAuthorize("@aiJobGuard.canAccess(...)")` gọi một bean, hoặc kiểm tra trong service (mục 8).

### 4.3. Liên hệ với permission ở frontend

Frontend có permission riêng (`TRADE_BOT_READ`, `TRADE_BOT_RUNTIME_OPERATE`, `TRADE_BOT_CONFIG_WRITE`). Tên quyền ở backend PHẢI đối chiếu được một-một với permission frontend, và bảng đối chiếu nằm trong spec của service (với tradebot là `specs/trade-bot-mcrs-migration.md` mục 4.1). Khi thêm quyền mới thì sửa cả hai phía trong cùng đợt.

---

## 5. Kiểm tra quyền ở đâu

### 5.1. Controller

- **Mọi** `@RestController` PHẢI có `@PreAuthorize` ở **mức class** với quyền thấp nhất của controller đó (thường là `CAN_READ`).
- Method nào cần quyền cao hơn thì thêm `@PreAuthorize` ở method. Annotation ở method **thay thế** annotation ở class, nên phải ghi đủ quyền.
- Mỗi controller chỉ phục vụ một nhóm người dùng. Không trộn endpoint admin và endpoint cho người dùng thường trong cùng controller.

```java
@RestController
@RequestMapping("/v1/admin/configs")
@RequiredArgsConstructor
@PreAuthorize(Permissions.CAN_WRITE_CONFIG)        // cả controller chỉ dành cho ADMIN
public class ConfigController { … }

@RestController
@RequestMapping("/v1/setups")
@RequiredArgsConstructor
@PreAuthorize(Permissions.CAN_READ)                 // mặc định: đọc
public class SetupController {

    @GetMapping
    public ApiResponse<PageResponse<SetupSummaryResponse>> searchSetups(…) { … }

    @PostMapping("/{code}/approve")
    @PreAuthorize(Permissions.CAN_WRITE_CONFIG)     // thao tác cao hơn: ghi đủ quyền ở method
    public ApiResponse<SetupResponse> approveSetup(…) { … }
}
```

### 5.2. Service

- Kiểm tra theo **vai trò** đặt ở controller.
- Kiểm tra theo **dữ liệu** (bản ghi của ai, đang ở trạng thái nào, có thuộc phạm vi job AI không) đặt ở `application` service (mục 8).
- `domain` không biết gì về quyền.

### 5.3. Cấm

- Kiểm tra quyền bằng `if (user.getRoles().contains(...))` trong controller hoặc service khi `@PreAuthorize` làm được.
- `@Secured`, `@RolesAllowed`: chỉ dùng `@PreAuthorize` cho thống nhất.
- Dùng `SecurityContextHolder` trực tiếp trong `modules/`. Lấy danh tính qua `RequestContext`.
- `permitAll()` trong code service. Public route chỉ khai báo bằng cấu hình (mục 6).

### 5.4. Ép bằng test kiến trúc

```java
@AnalyzeClasses(packages = "com.lamld.tradebotmcrs")
class SecurityArchitectureTest {

    @ArchTest
    static final ArchRule controllers_have_class_level_pre_authorize = classes()
            .that().areAnnotatedWith(RestController.class)
            .and().resideOutsideOfPackage("..api.anonymous..")
            .should().beAnnotatedWith(PreAuthorize.class);

    @ArchTest
    static final ArchRule no_security_context_in_modules = noClasses()
            .that().resideInAPackage("..modules..")
            .should().dependOnClassesThat().haveFullyQualifiedName(
                    "org.springframework.security.core.context.SecurityContextHolder");
}
```

---

## 6. Quy ước đường dẫn và mức bảo vệ

| Tiền tố đường dẫn | Ai gọi | Bảo vệ |
|---|---|---|
| `/v1/public/**` | Bất kỳ ai, không token | Khai báo trong `PUBLIC_ROUTES`. Controller đặt ở package `api.anonymous` (không dùng tên `public` vì là từ khoá Java). Chỉ dữ liệu thật sự công khai, PHẢI có giới hạn tần suất ở ingress |
| `/v1/admin/**` | Người quản trị qua frontend | `CAN_WRITE_CONFIG` hoặc quyền admin tương đương |
| `/v1/**` (còn lại) | Người dùng qua frontend, agent AI | Theo bảng quyền của service |
| `/v1/internal/**` | **Chỉ service khác** | Role `<TIỀN_TỐ>_SERVICE`. **Không** nằm trong public routes |
| `/actuator/**` | Prometheus, kubelet | **Không** đi qua cổng ứng dụng. Chạy trên cổng quản trị riêng, không mở ra ingress (`rules/deployment-k8s-rules.md`, mục 5.1, 6.2) |
| `/swagger-ui/**`, `/v3/api-docs/**` | Lập trình viên | Chỉ public ở môi trường dev. Môi trường khác tắt hoặc yêu cầu token |

Cấm:
- Khai báo public route ngoài `/v1/public/**`. Mọi pattern trong `PUBLIC_ROUTES` phải bắt đầu bằng literal `/v1/public/`; core từ chối khởi động với pattern ngoài tiền tố này, kể cả `/v1/internal/**`, `/v1/*/tick`, `/actuator/**` và `/**`.
- Dùng segment `.`/`..`, dấu gạch chéo ngược, `%` hoặc `;` trong pattern public route.
- Endpoint không có version (`/configs`), hoặc đặt endpoint admin ngoài `/v1/admin/**`.

---

## 7. Service gọi service

### 7.1. Ba chế độ (`core-client`)

Cấu hình theo tên Feign client trong `service-client.clients.<tên>`:

| Mode | Khi nào dùng | Token gửi đi | Quyền phía nhận dựa trên |
|---|---|---|---|
| `SERVICE` | Service tự làm việc của nó (job nền, callback, xử lý Kafka) | Token client_credentials của **service account của chính service gọi** | Role của service account đó |
| `FORWARD` | Service đang xử lý request của người dùng và cần gọi tiếp **thay mặt người đó** | Token của người dùng, chuyển nguyên | Role của người dùng |
| `NONE` | API ngoài không cần token của mình | Không gửi | — |

Chọn mode:
- Việc người dùng **được phép tự làm** ở service kia: dùng `FORWARD`. Service kia sẽ kiểm tra đúng quyền của người đó.
- Việc **hệ thống** làm, người dùng không có quyền trực tiếp: dùng `SERVICE`, và phía nhận phải mở endpoint ở `/v1/internal/**` cho role `<TIỀN_TỐ>_SERVICE`.
- `FORWARD` chỉ chạy trong thread của request HTTP. Job nền, `@Async`, Kafka listener không có token để chuyển tiếp, nên phải dùng `SERVICE`.

### 7.2. Service account

- Mỗi service có **một** service account, tức client confidential cùng tên (mục 2.2).
- Service account chỉ được gán đúng các role nó cần ở **service đích**. Ví dụ service account `trade-bot-mcrs` muốn gọi `POST /v1/admin/sdk/tasks/runs` của `ai-agent-mcrs` thì được gán role của `ai-agent-mcrs` cho đúng việc đó, không gán `AI_AGENT_ADMIN` cho tiện.
- Mỗi role gán cho service account phải có một dòng trong bảng "service account nào được gán role gì, vì sao" ở file cấu hình Keycloak của `server-install` (mục 10).

### 7.3. Agent AI (theo ADR-001)

- Agent của `ai-agent-mcrs` gọi tradebot bằng service account của `ai-agent-mcrs`, mang role `TRADE_BOT_AI`.
- `TRADE_BOT_AI` chỉ mở các API dành cho AI, **không** có quyền duyệt setup hay sửa cấu hình (`CAN_WRITE_CONFIG`).
- Mọi lời gọi của agent PHẢI kèm header `X-AI-Job-Id`. Tradebot kiểm tra bằng `AiJobGuardFilter`/bean guard: job đang chạy, endpoint và target nằm trong phạm vi loại job, chưa vượt giới hạn. Thiếu header, hoặc job không hợp lệ, thì trả 403.
- Header `X-AI-Job-Id` chỉ có nghĩa khi principal có role `TRADE_BOT_AI`. Với người dùng thường thì header này bị bỏ qua.

### 7.4. Lan truyền danh tính người dùng

- Với mode `FORWARD`, phía nhận đọc danh tính từ chính token người dùng, không cần thêm header.
- Với mode `SERVICE`, phía gọi gửi kèm header `userId`/`username` của người khởi xướng nếu có. Phía nhận **chỉ tin** các header này khi principal là service account Keycloak (`preferred_username` bắt đầu bằng `service-account-`). `core-starter` đã làm sẵn việc này. Service không tự đọc header.
- Request của người dùng mang header `userId` thì header bị bỏ qua.

### 7.5. Cấm

- Dùng token của người dùng để chạy job nền sau khi request đã kết thúc (token có thể đã hết hạn, và không thể kiểm toán).
- Gọi service khác bằng mật khẩu người dùng, hoặc bằng tài khoản admin Keycloak.
- Mở endpoint nội bộ ở đường dẫn công khai rồi "giấu" bằng việc không đưa lên tài liệu.

---

## 8. Quyền theo dữ liệu (ai sở hữu bản ghi)

Role trả lời câu hỏi "người này được dùng tính năng này không". Câu hỏi "người này được động vào **bản ghi này** không" trả lời ở `application` service.

```java
public NoteResponse updateNote(String setupCode, String noteId, UpdateNoteCommand command) {
    NoteEntity note = Ensure.found(noteRepository.findByIdAndSetupCode(noteId, setupCode), "Note", noteId);
    boolean isOwner = note.getCreatedBy().equals(requestContext.userId());
    boolean isAdmin = requestContext.hasRole(Permissions.ADMIN);
    if (!isOwner && !isAdmin) {
        throw new ForbiddenException(TradeBotErrorCode.NOTE_NOT_OWNED, noteId);
    }
    …
}
```

Quy tắc:
- Lọc dữ liệu theo người dùng **trong query** (ví dụ `findByIdAndOwnerId`), không đọc hết rồi lọc ở Java.
- Bản ghi không thuộc quyền xem thì trả **404**, không trả 403, để không lộ việc bản ghi tồn tại. Chỉ trả 403 khi người dùng được thấy bản ghi nhưng không được làm thao tác đó.
- `createdBy`/`updatedBy` do auditing của core điền, không nhận từ request.
- Dữ liệu nhạy cảm (secret, API key sàn) không bao giờ trả giá trị gốc qua API đọc. Chỉ trả bản che (`****abcd`) hoặc cờ "đã đặt".

---

## 9. Token và cấu hình resource server

### 9.1. Cấu hình bắt buộc của mỗi service

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: ${OAUTH2_ISSUER_URI}            # https://<keycloak>/realms/develop_tool_realm
          audiences: ${OAUTH2_AUDIENCE}                # = client id của service, vd trade-bot-mcrs

devtool:
  web:
    security:
      public-routes: ${PUBLIC_ROUTES:/v1/public/**}
      cors-allowed-origins: ${CORS_ALLOWED_ORIGINS}   # danh sách cụ thể, không dùng *
```

- `issuer-uri` và `audiences` **không có giá trị mặc định**. Thiếu thì service không khởi động.
- `cors-allowed-origins` liệt kê đúng domain frontend của từng môi trường. Cấm `*` khi `allowCredentials=true`. `localhost` chỉ có ở môi trường dev.
- Client role của **chính** service chỉ được tính khi bật `devtool.web.security.client-roles-enabled: ${SECURITY_CLIENT_ROLES_ENABLED:false}` (mục 13, dòng 1). Mặc định tắt.
- Service Node.js dùng **cùng tên biến môi trường** và cùng hành vi qua `core-security` (`rules/backend-nodejs-coding-rules.md`, mục 12.1).

### 9.2. Thời hạn token (cấu hình realm)

| Thông số | Giá trị |
|---|---|
| Access token lifespan | 5 phút |
| SSO session idle | 30 phút |
| SSO session max | 10 giờ |
| Refresh token | Bật "Revoke refresh token", "Refresh token max reuse" = 0 |
| Thuật toán ký | RS256 |

### 9.3. Cấm

- Tự giải mã JWT bằng tay để lấy quyền. Chỉ dùng `Authentication` do Spring Security dựng sau khi đã xác minh chữ ký.
- Log token, header `Authorization`, client secret ở mọi mức log. Core đã che header này. Code service không được log lại.
- Truyền token qua query string (`?access_token=`). Riêng STOMP/WebSocket thì gửi token trong header `CONNECT` và kiểm tra trong `ChannelInterceptor`.

---

## 10. Cấu hình Keycloak dạng code

### 10.1. Nơi đặt

Theo cấu trúc mới của `server-install` (`specs/2026-12-03-server-install-restructure-design.md`, mục 5):

```
server-install/
├── platform/110-keycloak/realm/              # cấu hình dạng code, không chứa giá trị secret
│   ├── develop_tool_realm.yaml               # thiết lập realm (token lifespan…)
│   ├── roles/trade-bot.yaml                  # realm roles + composite
│   ├── groups/trade-bot.yaml                 # group → role
│   └── clients/
│       ├── dev-tool-web.yaml
│       └── trade-bot-mcrs.yaml               # client + audience mapper + service account roles;
│                                             # secret: ${TRADE_BOT_MCRS_CLIENT_SECRET}
└── clusters/<cụm>/secrets/authentication/
    └── keycloak-clients.env                  # giá trị thật của client secret
```

Áp dụng bằng `server-install/platform/110-keycloak/post-install.sh <keycloak-clients.env>`: script chạy `keycloak-config-cli` trong cụm.

### 10.2. Quy tắc

- Thêm hoặc đổi role, client, mapper thì sửa file ở đây và tạo PR. Người duyệt PR là chủ dự án.
- File trong `realm/` **không chứa giá trị client secret**, chỉ tham chiếu biến `${<SERVICE>_CLIENT_SECRET}`. Giá trị thật nằm ở `keycloak-clients.env`, và được ghi giống hệt vào Secret của service (`SERVICE_CLIENT_SECRET`). Nhờ vậy dựng lại cụm thì Keycloak và service luôn khớp.
- Áp dụng chạy được nhiều lần mà kết quả không đổi (idempotent), bằng `keycloak-config-cli`.
- Mỗi role của service account có comment ghi lý do (mục 7.2).
- Gán **người** vào group thì làm trên giao diện Keycloak (dữ liệu vận hành, không phải code), nhưng group và role của group phải có trong file.

### 10.3. Ví dụ `roles/trade-bot.yaml` (viết dạng JSON, cũng là YAML hợp lệ)

```json
{
  "roles": {
    "realm": [
      { "name": "TRADE_BOT_VIEWER",   "description": "Xem mọi màn hình tradebot trừ Vận hành" },
      { "name": "TRADE_BOT_OPERATOR", "description": "Comment, chốt luồng, vận hành runtime",
        "composite": true, "composites": { "realm": ["TRADE_BOT_VIEWER"] } },
      { "name": "TRADE_BOT_ADMIN",    "description": "Sửa cấu hình, duyệt/tắt setup, quản lý coin",
        "composite": true, "composites": { "realm": ["TRADE_BOT_OPERATOR"] } },
      { "name": "TRADE_BOT_AI",       "description": "MCP server tradebot-mcp gọi thay agent, client trade-bot-ai (ADR-001)" },
      { "name": "TRADE_BOT_SERVICE",  "description": "Service khác gọi /v1/internal/** của tradebot" }
    ]
  },
  "groups": [
    { "name": "trade-bot-viewers",   "realmRoles": ["TRADE_BOT_VIEWER"] },
    { "name": "trade-bot-operators", "realmRoles": ["TRADE_BOT_OPERATOR"] },
    { "name": "trade-bot-admins",    "realmRoles": ["TRADE_BOT_ADMIN"] }
  ]
}
```

---

## 11. Test phân quyền

### 11.1. Bắt buộc cho mỗi controller

Với mỗi endpoint, test ít nhất ba trường hợp:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Không có token | 401, envelope `errorCode = COMMON_401` |
| Có token nhưng thiếu role | 403, envelope `errorCode = COMMON_403` |
| Có đúng role thấp nhất được phép | 2xx |

Thêm trường hợp riêng khi có:
- role `AI` gọi endpoint không thuộc phạm vi job thì 403;
- service account gửi header `userId` thì danh tính được nhận; người dùng thường gửi header đó thì bị bỏ qua;
- người không phải chủ bản ghi sửa bản ghi thì 403 hoặc 404 theo mục 8.

### 11.2. Cách viết

Dùng `@WebMvcTest` và `jwt()` của `spring-security-test`. Không cần Keycloak thật:

```java
@WebMvcTest(ConfigController.class)
@Import(TestSecurityConfig.class)   // core-starter cung cấp, dựng SecurityFilterChain giống thật
class ConfigControllerSecurityTest {

    @Autowired MockMvc mockMvc;
    @MockitoBean ConfigQueryService queryService;

    @Test
    void anonymousGets401() throws Exception {
        mockMvc.perform(get("/v1/admin/configs")).andExpect(status().isUnauthorized());
    }

    @Test
    void viewerGets403() throws Exception {
        mockMvc.perform(get("/v1/admin/configs").with(jwtWithRoles("TRADE_BOT_VIEWER")))
                .andExpect(status().isForbidden());
    }

    @Test
    void adminGets200() throws Exception {
        mockMvc.perform(get("/v1/admin/configs").with(jwtWithRoles("TRADE_BOT_ADMIN")))
                .andExpect(status().isOk());
    }
}
```

Service Node.js dùng `jwtWithRoles(...)` của `@devtoolapplication/core-security/testing`, cùng ba trường hợp ở 11.1.

`jwtWithRoles(...)` dựng JWT có `realm_access.roles`, do core cung cấp trong test-jar. Lưu ý: composite role do Keycloak bung ra lúc cấp token. Trong test phải tự liệt kê đủ role mà token thật sẽ có (ví dụ ADMIN thì kèm cả OPERATOR và VIEWER) khi muốn test quyền thấp hơn.

### 11.3. Bảng quyền là tài liệu sống

Mỗi service có bảng "endpoint → quyền" trong spec của nó (với tradebot là `specs/trade-bot-mcrs-migration.md` mục 4.2). Thêm endpoint thì cập nhật bảng trong cùng PR.

---

## 12. Áp dụng cho trade-bot-mcrs

Đã chuyển sang `specs/trade-bot-mcrs-migration.md` (mục 4). Mục này giữ số để các dẫn chiếu không đổi.

---

## 13. Việc core lib phải hỗ trợ

Các điểm dưới đây cần có trong `core-starter` (Java) và `core-security`/`core-starter` (Node.js). Đã đưa vào `specs/2026-12-03-core-lib-starters-design.md` mục 4.3 và `specs/nodejs-core-lib-java-parity-refactor.md` mục 5, 7, 10.

| # | Việc | Lý do |
|---|---|---|
| 1 | Bộ chuyển role chỉ đọc `realm_access.roles` (cộng `resource_access.<client id của chính service>.roles` nếu bật cờ). **Không** gộp role của mọi client trong `resource_access` | Bản hiện tại gộp role của **mọi** client thành `ROLE_*`, nên một client role tên `admin` ở bất kỳ client nào cũng thành `ROLE_admin` ở mọi service |
| 2 | Bắt buộc cấu hình `spring.security.oauth2.resourceserver.jwt.audiences`: thiếu thì không khởi động | Chặn token cấp cho service khác (mục 2.3) |
| 3 | `RequestContext.hasRole(String)` và `RequestContext.isServiceAccount()` | Dùng cho quyền theo dữ liệu (mục 8) mà không đụng `SecurityContextHolder` |
| 4 | Entry point 401 và handler 403 trả envelope chuẩn (`COMMON_401` / `COMMON_403`) | Đã có trong thiết kế, ghi lại để test (mục 11) |
| 5 | Test-jar: `TestSecurityConfig`, `jwtWithRoles(...)` | Viết test phân quyền giống nhau ở mọi service |
| 6 | Bỏ `/v1/internal/**` khỏi public routes mặc định; actuator chạy trên cổng quản trị riêng | Đường dẫn nội bộ và actuator hiện đang public |

---

## 14. Checklist review

**Keycloak**
- [ ] Role mới có tiền tố service, viết HOA, nằm trong `server-install/platform/110-keycloak/realm`, có mô tả
- [ ] Bậc quyền dùng composite; gán cho người qua group
- [ ] Service account chỉ có role cần thiết, mỗi role có lý do
- [ ] Không client nào bật Direct Access Grants (trừ client test ở dev); frontend dùng PKCE

**Code**
- [ ] Mọi `@RestController` (trừ `api.anonymous`) có `@PreAuthorize` ở mức class
- [ ] Chỉ dùng hằng trong `Permissions`, không viết `hasRole` trong controller
- [ ] Method cần quyền cao hơn có `@PreAuthorize` riêng, ghi đủ quyền
- [ ] Danh tính lấy từ `RequestContext`; không nhận `userId`/`createdBy` từ request
- [ ] Quyền theo dữ liệu kiểm tra ở service; lọc trong query; không lộ bản ghi không được xem
- [ ] Không trả giá trị secret qua API đọc

**Service gọi service**
- [ ] Chọn đúng mode `SERVICE` / `FORWARD` / `NONE`; job nền không dùng `FORWARD`
- [ ] Endpoint cho service khác nằm ở `/v1/internal/**` với role `<TIỀN_TỐ>_SERVICE`
- [ ] Gọi từ agent AI có `X-AI-Job-Id` và bị guard kiểm tra

**Cấu hình**
- [ ] Có `OAUTH2_ISSUER_URI`, `OAUTH2_AUDIENCE`; CORS liệt kê domain cụ thể
- [ ] Mọi pattern `PUBLIC_ROUTES` bắt đầu bằng `/v1/public/`; không dùng segment `.`/`..`, dấu gạch chéo ngược, `%` hoặc `;`

**Test**
- [ ] Mỗi endpoint có test 401 / 403 / 2xx
- [ ] Bảng endpoint → quyền trong spec được cập nhật
