# Spec package: `core-starter` (Node.js)

Trạng thái: đã duyệt (quyết định 2026-12-04) · Phiên bản đích: `1.0.0` · Nguồn: spec Node mục B.4.5, B.5

## 1. Trách nhiệm

Lắp ghép HTTP service: validate cấu hình, khởi tạo logging và context, lắp middleware, quản lý vòng đời, cổng management.

## 2. Cấu trúc

```text
src/
├── config/CoreProperties.ts
├── config/CorePropertiesSchema.ts
├── bootstrap/Application.ts
├── bootstrap/CreateApplication.ts
├── lifecycle/ShutdownRegistry.ts
├── lifecycle/Readiness.ts
├── management/ManagementServer.ts
└── index.ts
```

## 3. API

```ts
export interface Application {
  readonly router: Router;                       // route đã qua AuthenticationFilter
  registerAnonymousRoutes(router: Router): void;  // chỉ đường dẫn khớp PUBLIC_ROUTES
  onShutdown(close: () => void | Promise<void>): void;
  registerReadinessCheck(name: string, check: () => Promise<boolean>): void;
  registerUpgradeHandler(path: string, handler: UpgradeHandler): void; // từ 1.2.0
  start(): Promise<void>;
  stop(): Promise<void>;
}

export function createApplication(config: CoreProperties): Application;
```

## 4. Hành vi

- `registerUpgradeHandler` (từ 1.2.0): so khớp chính xác `CONTEXT_PATH + path` (bỏ query); upgrade không khớp bị đóng. Upgrade không đi qua Express nên handler tự xác thực. `stop()` đóng handler trước khi đóng server HTTP.
- `router` mount dưới `CONTEXT_PATH`, đã qua xác thực.
- Mọi pattern `PUBLIC_ROUTES` phải bắt đầu bằng literal `/v1/public/`, không có segment `.`/`..`, dấu gạch chéo ngược, `%` hoặc `;`; `start()` từ chối khởi động nếu cấu hình vi phạm hoặc có route anonymous không khớp cấu hình.
- `createApplication` không listen, không mở kết nối ngoài. `start()` finalize middleware, chạy readiness bắt buộc, listen cổng http (`SERVER_PORT`, mặc định 8080) và management (`MANAGEMENT_PORT`, mặc định 8081).
- `ManagementServer` (cổng 8081, không qua Ingress): `/actuator/health/liveness`, `/actuator/health/readiness` (chỉ trả `{"status":"UP"|"DOWN"}`), `/actuator/prometheus`.
- OpenAPI `/v3/api-docs`, `/swagger-ui` chỉ khi `SWAGGER_ENABLED=true`.
- Không đăng ký route sau `start()`. `stop()` idempotent, đóng resource ngược thứ tự đăng ký, deadline 30 giây.
- Không tự kết nối MongoDB/Redis, không scan module, không chạy job nghiệp vụ.

## 5. Kiểm thử bắt buộc

- Khởi động thất bại khi config thiếu hoặc route anonymous không hợp lệ.
- `stop()` gọi hai lần không lỗi.
- Probe trả đúng định dạng.
