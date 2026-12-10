# Spec package: `core-security` (Node.js)

Trạng thái: đã duyệt (quyết định 2026-12-04) · Phiên bản đích: `1.0.0` · Nguồn: spec Node mục B.4.4, B.8; Rule Keycloak

## 1. Trách nhiệm

JWT, xác thực Keycloak, phân quyền route. Không chứa quyền nghiệp vụ của service.

## 2. Cấu trúc

```text
src/
├── config/SecurityProperties.ts
├── model/AuthContext.ts
├── jwt/JwtValidator.ts
├── jwt/KeycloakClaimsMapper.ts
├── filter/AuthenticationFilter.ts
├── filter/PublicRouteMatcher.ts
├── permission/PermissionGuard.ts
├── testing/TestTokens.ts          (subpath "./testing", chỉ dùng trong test)
└── index.ts
```

## 3. Hành vi

- `JwtValidator.verify(token)`: kiểm tra chữ ký qua JWKS, issuer, **audience bắt buộc**, expiry, thuật toán `RS256`. Không chỉ decode. JWKS có timeout và cache giới hạn.
- Thiếu `OAUTH2_ISSUER_URI` hoặc `OAUTH2_AUDIENCE` → không khởi động.
- `KeycloakClaimsMapper`: role chỉ từ `realm_access.roles`; cộng `resource_access.<OAUTH2_AUDIENCE>.roles` khi bật `SECURITY_CLIENT_ROLES_ENABLED`. userId và username theo thứ tự claim của Java.
- `createAuthenticationFilter(config, { onAuthenticated })`: bỏ qua xác thực chỉ khi request khớp `PUBLIC_ROUTES`. Header `userId`/`username` chỉ được nhận khi principal là service account.
- Mọi pattern `PUBLIC_ROUTES` phải bắt đầu bằng literal `/v1/public/`, không có segment `.`/`..`, dấu gạch chéo ngược, `%` hoặc `;`; cấu hình khác bị từ chối khi khởi động. Không dùng matcher với một đường dẫn mẫu để suy ra pattern có an toàn hay không.
- `anyRole(...)`, `secureRoutes({ defaultPermission, routes })`, `requirePermission(permission)`. Thiếu auth → 401, thiếu quyền → 403. Ownership/tenant do service kiểm tra; bản ghi không được xem trả 404.
- Production fail-closed. Dev bypass chỉ với cờ riêng, bị từ chối khi `NODE_ENV=production`.
- **Không có static API token** trong 1.0.0. Service gọi service dùng client credentials Keycloak.
- `Permissions.ts` nằm ở `common/security` của service, là nơi duy nhất gọi `anyRole`.

## 4. Kiểm thử bắt buộc

- Test 401/403/2xx cho mỗi nhóm route, dùng `createTestJwks()`, `jwtWithRoles(...)`, `createTestSecurityConfig()` (Rule Keycloak 11).
- Token thiếu audience bị từ chối.
- Role từ client khác không được gộp khi chưa bật cờ.
- Validator từ chối `/v1/internal/pipeline/tick`, `/v1/*/tick`, `/actuator/**`, `/**` và pattern không bắt đầu bằng `/v1/public/`; chấp nhận `/v1/public/**`.
