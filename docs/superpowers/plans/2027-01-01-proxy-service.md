# proxy-service Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Web proxy chạy trên trình duyệt: duyệt web bị chặn, tải file, chuyển tiếp API; không lưu gì; chặn người lạ bằng link bí mật.

**Architecture:** Một service Node.js. Forward và tải file đi qua `node:http` với một lớp kiểm tra đích duy nhất. Duyệt web dùng Scramjet trong trình duyệt, server chỉ là Wisp relay. Giao diện là vài trang tĩnh do chính service phục vụ.

**Tech Stack:** Node.js 24, TypeScript 5 (strict, ESM/NodeNext), `express@5`, `zod@4`, `ipaddr.js@2.5.0`, `@mercuryworkshop/scramjet@2.1.0`, `@mercuryworkshop/scramjet-controller@0.1.0`, `@mercuryworkshop/libcurl-transport@2.0.6`, `@mercuryworkshop/wisp-js@0.5.5`; test bằng `node:test` + `tsx`, E2E bằng Playwright. Ghim đúng phiên bản `@mercuryworkshop/*` (không `^`).

**Spec:** `docs/superpowers/specs/2027-01-01-proxy-service-design.md`

## Global Constraints

- Quy chuẩn: `docs/standards/rules/backend-nodejs-coding-rules.md`, `deployment-k8s-rules.md`. Chỗ lệch: mục 9 của spec.
- `modules/{gate,browse,download,forward}`; thư viện bên thứ ba (trừ Express/Zod ở `api` và config) chỉ nằm trong `integrations/`. File PascalCase, ≤ 400 dòng, method ≤ 40 dòng, ≤ 4 tham số.
- Không database, không ghi file. Log chỉ gồm tên sự kiện + `error.name` + `error.code`; **không** log URL, host, header, body, secret (message lỗi DNS chứa hostname nên cũng không log).
- `PROXY_LINK_SECRET`: ≥ 32 ký tự `[A-Za-z0-9_-]`. Cookie `proxy_gate`, `HttpOnly; Secure; SameSite=Lax; Path=/`, sống 2592000 giây.
- Không có link hoặc cookie hợp lệ → `404`, thân rỗng.
- Body gửi lên tối đa 52428800 byte. Redirect khi tải file tối đa 5. Đồng thời tối đa 64 request download + forward (quá → `429`). Wisp `stream_limit_total` 256. Upstream im lặng quá 300 giây thì cắt.
- Cổng `8080` (app), `8081` (probe, không ra Ingress).
- Mọi trang giao diện gửi `Referrer-Policy: no-referrer`; chữ giao diện có `vi` và `en`.
- Không dùng NetworkPolicy làm lớp chặn: cụm chạy Flannel, không thi hành NetworkPolicy. `EgressPolicy` là lớp chặn duy nhất.

## Review Focus

1. Tên miền phân giải ra cả IP công khai lẫn IP nội bộ → chặn cả request (Task 3).
2. URL forward có ký tự mã hoá và query lặp (`a%2Fb?x=1&x=2`) → máy đích nhận nguyên văn (Task 4).
3. Client ngắt giữa chừng khi đang tải → request upstream bị huỷ, trả lại slot đồng thời (Task 5).
4. Upstream lỗi: trước khi có header → `502`; sau khi đã gửi header → đóng socket, không để file cụt trông như tải xong (Task 5).
5. Tên file upstream có dấu tiếng Việt, dấu nháy, CRLF → header hợp lệ, không crash (Task 5).

## File Structure

```text
services/proxy-service/
├── src/
│   ├── main.ts                      # composition root
│   ├── app.ts                       # lắp Express, không listen
│   ├── common/
│   │   ├── config/Config.ts
│   │   ├── error/EgressBlockedError.ts
│   │   ├── security/EgressPolicy.ts
│   │   ├── port/{EgressGuard,UpstreamClient}.ts
│   │   └── util/ConcurrencyLimiter.ts
│   ├── integrations/
│   │   ├── dns/NodeEgressGuard.ts
│   │   ├── upstream/NodeUpstreamClient.ts
│   │   ├── wisp/WispServer.ts
│   │   └── assets/ProxyAssets.ts
│   └── modules/
│       ├── gate/{domain/policy/LinkGate.ts, api/GateMiddleware.ts}
│       ├── forward/{api/ForwardController.ts, application/ForwardCommandService.ts, domain/model/ForwardTarget.ts, domain/policy/HeaderPolicy.ts}
│       ├── download/{api/DownloadController.ts, application/DownloadQueryService.ts, domain/policy/ContentDisposition.ts}
│       └── browse/api/{BrowseRoutes.ts, WispUpgradeHandler.ts}
├── public/{home.html, browse.html, browse.js, home.js, i18n.js, sw.js, style.css}
├── test/e2e/browse.e2e.test.ts
└── cicd/k8s/{config.env, deployment.yaml, secret.keys, secret.example.env}
```

---

### Task 1: Kiểm tra điều kiện (không viết code)

**Package:** không có.

Cần người dùng: một, hai địa chỉ đang bị chặn, và đồng ý tạo pod tạm.

- [ ] **Step 1:** Trên **từng node** (`vmi3498556`, `dinhlamle-738444`, `dinhlamle-185579`), chạy pod tạm `curlimages/curl` ghim bằng `nodeName`, gọi `curl -sS -o /dev/null -w '%{http_code}' --max-time 20 <địa chỉ>`, và `curl -s https://api.ipify.org` để lấy IP ra ngoài của node. Xoá pod sau khi chạy.
- [ ] **Step 2:** Kiểm tra chứng chỉ: Ingress hiện có trong `dev-tool-application` dùng issuer nào, và `openssl s_client` tới một host đang chạy trả `Verify return code: 0`.
- [ ] **Step 3:** Ghi kết quả vào spec mục 3: node được chọn (`PROXY_NODE`), IP ra ngoài của từng node, issuer.

Đạt: ít nhất một node vào được địa chỉ bị chặn **và** chứng chỉ được tin. Không đạt thì **dừng** và báo người dùng.

### Task 2: Khung service và link bí mật

**Package:** `common/config`, `modules/gate`, `app.ts`, `main.ts`.

**Files:** tạo repo `devToolApplication/proxy-service` (người dùng tạo qua form), thêm submodule `services/proxy-service`, xoá dòng `proxy-service/` trong `.gitignore` của repo gốc. Trong service: `package.json` (scripts `test`, `typecheck`, `lint`, `build`, `arch:check`, `test:e2e`), `tsconfig.json`, `eslint.config.js`, `.dependency-cruiser.js`, `Config.ts`, `LinkGate.ts`, `GateMiddleware.ts`, `app.ts`, `main.ts`, test cạnh source.

**Interfaces (Produces):**
- `loadConfig(env: NodeJS.ProcessEnv): Config` với `Config = { port: number; managementPort: number; linkSecret: string; publicOrigin: string; allowedInternalTargets: ReadonlySet<string>; blockedCidrs: readonly string[]; maxConcurrent: number; maxBodyBytes: number }`. Biến: `SERVER_PORT`, `MANAGEMENT_PORT`, `PROXY_LINK_SECRET`, `PROXY_PUBLIC_ORIGIN` (bắt buộc), `PROXY_ALLOWED_INTERNAL_TARGETS`, `PROXY_BLOCKED_CIDRS` (phân cách dấu phẩy, mặc định rỗng).
- `new LinkGate(secret: string, now: () => number)`; `matchesSecret(segment: string): boolean`; `issueCookie(): string` (`<expiry>.<base64url HMAC-SHA256(secret, "gate:" + expiry)>`); `verifyCookie(value: string | undefined): boolean`.
- `createGateMiddleware(gate: LinkGate): RequestHandler`; `hasGateCookie(gate: LinkGate, cookieHeader: string | undefined): boolean`.
- `createApp(deps: AppDeps): Express` — `AppDeps = { config: Config; gate: LinkGate; upstream: UpstreamClient; limiter: ConcurrencyLimiter }` (hai mục sau thêm ở Task 4).

- [ ] **Step 1: Test** `LinkGate.test.ts`, `GateMiddleware.test.ts`, `Config.test.ts`:

```ts
assert.throws(() => loadConfig({ PROXY_LINK_SECRET: 'short', PROXY_PUBLIC_ORIGIN: 'https://p.test' }), /PROXY_LINK_SECRET/);
// GET /            không cookie            → 404, body ''
// GET /<secret>/   và GET /<secret>        → 302 Location '/', set-cookie khớp /proxy_gate=.*HttpOnly.*Secure.*SameSite=Lax/, cache-control 'no-store'
// GET /<secret-sai>/                       → 404, không set-cookie
// GET / với cookie vừa nhận                → 200
// cookie sửa 1 ký tự chữ ký, hoặc quá hạn  → 404
// response không có header x-powered-by
```

- [ ] **Step 2:** `npm test` → FAIL (module chưa có).
- [ ] **Step 3:** Viết code. So sánh bí mật bằng `timingSafeEqual` trên SHA-256 của hai chuỗi. `main.ts` mở thêm server `8081` trả `{"status":"UP"}` ở `/actuator/health/liveness` và `/readiness`; SIGTERM đóng cả hai, hạn 30 giây.
- [ ] **Step 4:** `npm test && npm run typecheck && npm run lint && npm run arch:check` → PASS.
- [ ] **Step 5:** Commit `feat: add secret-link gate`.

### Task 3: Chặn đích nội bộ

**Package:** `common/security`, `common/port`, `common/error`, `integrations/dns`.

**Interfaces (Produces):**
- `new EgressPolicy({ allowedInternalTargets, blockedCidrs })`; `isAllowed(target: { hostname: string; ip: string; port: number }): boolean`.
- `interface EgressGuard { resolve(hostname: string, port: number): Promise<string> }` — trả IP để nối, ném `EgressBlockedError`.
- `new NodeEgressGuard(policy: EgressPolicy, lookupAll: (hostname: string) => Promise<string[]>)`.

- [ ] **Step 1: Test** `EgressPolicy.test.ts`, `NodeEgressGuard.test.ts`:

```ts
for (const ip of ['127.0.0.1','10.1.2.3','172.16.0.1','192.168.1.1','169.254.169.254','100.115.33.120',
                  '0.0.0.0','224.0.0.1','::1','fc00::1','fe80::1','::ffff:10.0.0.1','64:ff9b::a00:1'])
  assert.equal(policy.isAllowed({ hostname: 'x.test', ip, port: 443 }), false, ip);
assert.equal(policy.isAllowed({ hostname: 'x.test', ip: '93.184.215.14', port: 443 }), true);
// blockedCidrs ['169.58.153.62/32'] → IP đó bị chặn
// allowlist {'10.0.0.5:8080'}: ('10.0.0.5', port 8080) được, port 8081 bị chặn
// lookupAll trả ['93.184.215.14','10.0.0.1'] → resolve() reject EgressBlockedError
// resolve('[::1]', 80) và resolve('127.0.0.1', 80) reject, không gọi lookupAll
```

- [ ] **Step 2:** `npm test` → FAIL.
- [ ] **Step 3:** Viết code. Quy tắc: trong allowlist `hostname:port` thì cho; ngược lại IP phải có `ipaddr.js` `range() === 'unicast'` (đổi IPv4-mapped về IPv4 trước) và không thuộc `blockedCidrs`.
- [ ] **Step 4:** `npm test` → PASS.
- [ ] **Step 5:** Commit `feat: block internal destinations`.

### Task 4: Chuyển tiếp API

**Package:** `modules/forward`, `common/port`, `common/util`, `integrations/upstream`.

**Interfaces:**
- Consumes: `EgressGuard`, `createApp`, `Config`.
- Produces:
  - `type UpstreamRequest = { url: URL; rawPath: string; method: string; headers: IncomingHttpHeaders; body?: Readable; signal: AbortSignal }`; `type UpstreamResponse = { status: number; headers: IncomingHttpHeaders; body: Readable }`; `interface UpstreamClient { send(request: UpstreamRequest): Promise<UpstreamResponse> }`.
  - `new NodeUpstreamClient(guard: EgressGuard)`.
  - `new ConcurrencyLimiter(max: number)`; `acquire(): (() => void) | undefined` (hàm trả về gọi nhiều lần chỉ trả một slot).
  - `parseForwardTarget(rest: string): { url: URL; rawPath: string }` với `rest` là phần sau `/fwd/`.
  - `toUpstreamHeaders(headers: IncomingHttpHeaders, publicOrigin: string): IncomingHttpHeaders`; `toClientHeaders(headers: IncomingHttpHeaders, location: { base: URL; prefix: string }): OutgoingHttpHeaders`.

- [ ] **Step 1: Test** (upstream giả chạy ở `127.0.0.1:<port>`, đưa vào allowlist):

```ts
// ForwardTarget
assert.equal(parseForwardTarget('https/api.example.com/v1/a%2Fb?x=1&x=2').rawPath, '/v1/a%2Fb?x=1&x=2');
for (const bad of ['ftp/h/x', 'https//x', 'https/user@h/x', 'https/h\\evil/x']) assert.throws(() => parseForwardTarget(bad));
// HTTP qua app, KHÔNG gửi cookie proxy
// POST /<secret>/fwd/http/127.0.0.1:P/echo?x=1&x=2  → upstream nhận đúng method, path, query, body, Authorization
// upstream không nhận: host cũ, cookie proxy_gate, referer trỏ về publicOrigin, x-forwarded-*, x-real-ip; vẫn nhận cookie khác
// response: giữ status và body; không có set-cookie; có content-security-policy 'sandbox' và x-content-type-options 'nosniff'
// upstream 302 Location '/next' → Location '/<secret>/fwd/http/127.0.0.1:P/next'
// upstream SSE gửi 2 event cách nhau → client nhận event đầu trước khi upstream kết thúc
// /<secret-sai>/fwd/... → 404;  /fwd/... chỉ có cookie → 404
// đích 127.0.0.1 ngoài allowlist → 403;  host không phân giải được → 502;  content-length 52428801 → 413
// quá maxConcurrent → 429
```

- [ ] **Step 2:** `npm test` → FAIL.
- [ ] **Step 3:** Viết code.
  - Route bằng `app.use`, cắt `rest` từ `req.originalUrl` thô (không dùng route param, tránh bị decode). Không gắn body parser; stream và đếm byte.
  - `NodeUpstreamClient`: gọi `guard.resolve` trước, rồi `http(s).request` với `agent: false`, `path: rawPath`, và option `lookup` luôn trả IP đó (xử lý cả `all: true`), giữ hostname cho `Host` và SNI; bỏ `[]` quanh IPv6.
  - Bỏ header hop-by-hop và header nêu trong `Connection`, cả hai chiều.
- [ ] **Step 4:** `npm test && npm run typecheck && npm run arch:check` → PASS.
- [ ] **Step 5:** Commit `feat: forward API requests`.

### Task 5: Tải file và trang chủ

**Package:** `modules/download`, `modules/browse/api` (route trang tĩnh).

**Interfaces:**
- Consumes: `UpstreamClient`, `ConcurrencyLimiter`.
- Produces: `DownloadQueryService.execute(query: { url: URL; range?: string; ifRange?: string; signal: AbortSignal }): Promise<UpstreamResponse & { finalUrl: URL }>`; `contentDisposition(upstreamHeader: string | undefined, url: URL): string`.

- [ ] **Step 1: Test:**

```ts
// GET /download?url=http://127.0.0.1:P/f.bin (có cookie) → 200, body giống hệt, content-type 'application/octet-stream',
//   content-disposition 'attachment; filename*=UTF-8\'\'f.bin', x-content-type-options 'nosniff'
// Range 'bytes=10-' → upstream nhận Range và accept-encoding 'identity'; client nhận 206 + content-range
// upstream 302 → server tự theo, trả file; 6 lần redirect → 502; redirect tới 127.0.0.1 ngoài allowlist → 403
// url thiếu, không phải http/https → 400;  không cookie → 404
// sec-fetch-site 'cross-site' hoặc 'same-site' → 403;  'same-origin', 'none', vắng → được
// upstream 404 → client 404, không có attachment
// contentDisposition('attachment; filename="báo cáo \"1\"\r\nX: y.pdf"', url) không chứa CR/LF/nháy kép, mở đầu "attachment; filename*=UTF-8''"
// client huỷ giữa chừng → upstream thấy kết nối đóng và limiter còn đủ slot
// upstream đứt sau khi gửi nửa file → client nhận lỗi kết nối, không phải 200 kết thúc bình thường
// GET / (có cookie) → 200 HTML, có form action '/download' và ô "Mở web", referrer-policy 'no-referrer', không chứa secret
```

- [ ] **Step 2:** `npm test` → FAIL.
- [ ] **Step 3:** Viết code. Dùng `stream.pipeline` (tự huỷ hai đầu). Chỉ chép `content-length`, `content-range`, `accept-ranges`, `etag`, `last-modified`. Trang chủ theo sơ đồ spec mục 5.2, mobile-first, kèm dòng cảnh báo không đăng nhập tài khoản quan trọng; ô "Mở web" chuyển tới `/browse#<url đã encodeURIComponent>`.
- [ ] **Step 4:** `npm test && npm run typecheck && npm run arch:check` → PASS.
- [ ] **Step 5:** Commit `feat: download files through the proxy`.

### Task 6: Duyệt web (Scramjet + Wisp)

**Package:** `integrations/wisp`, `integrations/assets`, `modules/browse/api`, `public/`.

**Interfaces:**
- Consumes: `EgressGuard`, `LinkGate`, `hasGateCookie`, `createApp`.
- Produces:
  - `configureWisp(guard: EgressGuard, options?: { allowLoopbackForTests?: boolean }): void`; `routeWisp(request: IncomingMessage, socket: Duplex, head: Buffer): void`.
  - `createUpgradeHandler(deps: { gate: LinkGate; publicOrigin: string; route: typeof routeWisp }): (request: IncomingMessage, socket: Duplex, head: Buffer) => void`.
  - `proxyAssetDirectories(): { scramjet: string; controller: string; libcurl: string }`.

- [ ] **Step 1: Test:**

```ts
// upgrade chỉ chuyển cho route khi url === '/wisp/', cookie hợp lệ và Origin === publicOrigin;
// thiếu một trong ba → socket nhận 'HTTP/1.1 404 Not Found' và bị huỷ; url '/wisp/127.0.0.1:80' cũng vậy
// configureWisp: server.options.allow_direct_ip false, allow_udp_streams false, allow_private_ips false,
//   allow_loopback_ips false, stream_limit_total 256, logging level NONE
// server.options.dns_method('internal.test') reject khi guard ném EgressBlockedError
// GET /scramjet/scramjet.js, /scramjet/scramjet.wasm, /controller/controller.sw.js, /libcurl/index.js, /sw.js → 200 khi có cookie, 404 khi không
```

E2E `test/e2e/browse.e2e.test.ts` (Chromium có sẵn, app ở `http://localhost`, guard giả phân giải `e2e.test` → `127.0.0.1`, `allowLoopbackForTests`):

```ts
// mở /<secret>/ → nhập 'http://e2e.test:P/' → iframe hiện chữ 'trang thu proxy'
// bấm liên kết trong iframe → trang thứ hai hiện trong iframe, upstream nhận request
// context mới không có cookie → /browse trả 404
```

- [ ] **Step 2:** `npm test` và `npm run test:e2e -- --trace off` → FAIL.
- [ ] **Step 3:** Viết code.
  - Wisp: đặt `server.options` và `logging.set_level(logging.NONE)` (mặc định wisp-js log mọi hostname). `dns_method = (hostname) => guard.resolve(hostname, 0)`; IP gõ thẳng bị chặn bởi `allow_direct_ip = false`, nên duyệt web không tới được đích nội bộ dù có allowlist.
  - Thư mục asset: `scramjetPath` từ `@mercuryworkshop/scramjet/path`, `controllerPath` từ `@mercuryworkshop/scramjet-controller/path`, libcurl = thư mục của `import.meta.resolve('@mercuryworkshop/libcurl-transport')`.
  - `sw.js`: `importScripts('/controller/controller.sw.js')`; `install` gọi `skipWaiting()`, `activate` gọi `clients.claim()`; `fetch`: `if ($scramjetController.shouldRoute(e)) e.respondWith($scramjetController.route(e))`.
  - `browse.html` nạp theo thứ tự `/scramjet/scramjet.js`, `/controller/controller.api.js`, `/libcurl/index.js`, `browse.js`.
  - `browse.js`, đúng thứ tự: đăng ký `/sw.js` → chờ `navigator.serviceWorker.controller` → `transport = new LibcurlTransport.LibcurlClient({ wisp: (https ? 'wss' : 'ws') + '://' + location.host + '/wisp/' })` → `await transport.init()` (controller không tự gọi) → `controller = new $scramjetController.Controller({ serviceworker: registration.active, transport })` → `await controller.wait()` → `controller.createFrame(iframe).go(url)`. Có thanh địa chỉ, nút lùi/tiến/tải lại, và hiện lỗi ra màn hình nếu bước nào hỏng.
- [ ] **Step 4:** `npm test && npm run test:e2e -- --trace off` → PASS. Nếu `controller@0.1.0` và `libcurl-transport@2.0.6` không khớp nhau, dừng và báo; thay thế cần thử trước là `@mercuryworkshop/epoxy-transport@3.0.2`.
- [ ] **Step 5:** Commit `feat: browse blocked sites`.

### Task 7: Đóng gói, deploy, nghiệm thu

**Package:** `cicd/k8s`, `Dockerfile`, `Jenkinsfile`; `infra/server-install` (giá trị secret).

- [ ] **Step 1:** `Dockerfile` hai stage `node:24-alpine`, chạy UID 1000. `npm run build && docker build` (hoặc Kaniko trên Jenkins) thành công.
- [ ] **Step 2:** `config.env`: `APP_NAME=proxy-service`, `PROXY_PUBLIC_ORIGIN=https://proxy.169.58.153.62.nip.io`, `PROXY_BLOCKED_CIDRS=<IP ra ngoài của các node từ Task 1, /32>`. `secret.keys`: `PROXY_LINK_SECRET`; `secret.example.env` để trống. `.gitignore` theo rule deploy mục 2.
- [ ] **Step 3:** `deployment.yaml` theo mẫu rule deploy 5.6, khác: 1 replica, `nodeName` hoặc `nodeSelector` = `PROXY_NODE`, `NODE_OPTIONS=--max-old-space-size=384`, memory `512Mi`, không ServiceMonitor. Ingress host riêng, path `/`, TLS theo issuer ở Task 1, annotation: `enable-access-log: "false"`, `proxy-body-size: "50m"`, `proxy-buffering: "off"`, `proxy-request-buffering: "off"`, `proxy-read-timeout: "3600"`, `proxy-send-timeout: "3600"` (tiền tố `nginx.ingress.kubernetes.io/`). `Jenkinsfile` theo rule deploy mục 8.
- [ ] **Step 4:** Người dùng hoặc admin tạo `proxy-service-secret` qua `server-install` (`openssl rand -base64 48 | tr '+/' '-_'`). Không in giá trị ra log.
- [ ] **Step 5:** Deploy, `kubectl rollout status` → thành công; hỏng thì `rollout undo`. **Hỏi người dùng trước khi deploy.**
- [ ] **Step 6:** Nghiệm thu từ desktop theo spec mục 1: mở trang bị chặn; tải file 1 GB rồi ngắt mạng và tải tiếp; `curl https://proxy.../<secret>/fwd/https/api.ipify.org` trả IP của node. Xem `kubectl logs` của service và ingress: không có URL đích.
- [ ] **Step 7:** Commit ở service; cập nhật con trỏ submodule ở repo gốc.

Giới hạn đã biết: error log của ingress-nginx vẫn có thể ghi URL (kèm bí mật) khi service lỗi; tắt access log không tắt error log. Thấy dòng như vậy thì đổi `PROXY_LINK_SECRET`.

---

## Đối chiếu checklist review (rule Node.js 14.3)

| Nhóm | Đáp ứng | Lệch, lý do |
|---|---|---|
| Core lib và dependency | Lockfile, ghim phiên bản, không side effect khi import | Không dùng core-starter (1.x chưa publish, không có đăng nhập, không envelope cho proxy) |
| Cấu trúc, đặt tên, kích thước | `arch:check`, lint, File Structure ở trên | — |
| Type và lỗi | strict, Zod ở config, không nuốt lỗi | Trả lỗi status thuần, không envelope (client là trình duyệt và API đích) |
| Express, Mongo, config | Config fail-fast, cổng 8080/8081 | Không Mongo; không OpenAPI; không `secureRoutes` |
| Async và streaming | `pipeline`, giới hạn đồng thời, huỷ khi client ngắt | — |
| Bảo mật và vận hành | Chặn SSRF, fail-closed khi thiếu secret, graceful shutdown | Không Keycloak, test 404/2xx thay 401/403/2xx; không metrics |
| Test và CI | Unit + HTTP + E2E; lint/typecheck/test/build/arch:check | — |
