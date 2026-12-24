# Quản lý máy Vast.ai trong tool-mcrs: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. Đánh dấu `- [ ]` theo tiến độ.

**Goal:** Trên web, thấy mọi máy Vast.ai đang thuê (GPU, giá mỗi giờ, trạng thái, nhãn), và tắt hoặc huỷ được.

**Architecture:** `tool-mcrs` thêm module `machine` gọi Vast qua port `MachineProvider` (cài đặt ở `integrations/vast/`).
Không lưu MongoDB: Vast là nguồn sự thật. `dev-tool-web` thêm trang "Máy thuê" trong feature `tool-mcrs`.

**Tech Stack:** Node 24, TypeScript ESM, Express 5, Zod 4, core lib 1.2.0, Angular 21.

**Spec:** `docs/superpowers/specs/2026-12-24-chapter-audio-design.md`, mục 6 (`tool-mcrs`), bước 2 của mục 10.
Spec còn "chờ duyệt"; plan này không gồm thuê máy, bật máy, audio, TTS worker hay sdk.

## Global Constraints

- Theo `docs/standards/rules/backend-nodejs-coding-rules.md`, `fe-code-structure-rules.md`, `be-keycloak-authorization-rules.md`.
- Nhánh `feature/20261224_vast_machines` ở `tool-mcrs` và `dev-tool-web`. Không merge, không deploy khi chưa được bảo.
- `VAST_AI_API_KEY` không xuất hiện trong log, lỗi, response, fixture hay commit.
- Response chỉ gồm các trường liệt kê ở Task 1. Vast trả cả `extra_env`, thông tin SSH: không chuyển tiếp.
- Xem: `TOOL_VIEWER`, `TOOL_ADMIN`. Tắt, huỷ: chỉ `TOOL_ADMIN`, có audit log.
- Test không gọi Vast thật. Không bao giờ stop/destroy máy thật khi chưa hỏi.

## API Vast dùng tới

Lấy từ mã nguồn CLI chính thức `vastai` 1.15.1 (PyPI). Base `https://console.vast.ai`, header `Authorization: Bearer <key>`.

| Việc | Gọi |
|---|---|
| Danh sách | `GET /api/v1/instances/?select_filters={}&order_by=[{"col":"id","dir":"asc"}]&limit=25&after_token=…` (giá trị query là JSON) → `{instances, next_token}` |
| Tắt | `PUT /api/v0/instances/{id}/` body `{"state":"stopped"}` |
| Huỷ | `DELETE /api/v0/instances/{id}/` body `{}` |

CLI thử lại khi gặp 429, 502, 503, 504.

## Review Focus

1. Thiếu `VAST_AI_API_KEY`: service vẫn chạy (kho mật khẩu, thông báo không bị ảnh hưởng), API máy trả `TOOL_13`.
2. Vast trả 200 với `success: false` khi tắt/huỷ: phải báo lỗi, không báo đã xong.
3. Tài khoản hơn 25 máy: đi hết `next_token`, không hiện thiếu (máy không thấy vẫn bị tính tiền).
4. Máy mới tạo, thiếu `gpu_name`, `actual_status` hay `label`: vẫn hiện trong danh sách.
5. Huỷ từ web khi máy đã mất: báo "không còn máy" và tải lại danh sách.

---

### Task 1: Cổng và adapter Vast

**Package:** `modules/machine/domain/{model,port}`, `integrations/vast`, `common/config`, `common/error`

**Files:**
- Create: `modules/machine/domain/model/Machine.ts`, `modules/machine/domain/port/MachineProvider.ts`
- Create: `integrations/vast/VastMachineProvider.ts`, `integrations/vast/VastMachineProvider.test.ts`
- Create: `common/config/VastProperties.ts`; Modify: `common/error/ToolErrorCode.ts`

**Interfaces (Produces):**
- `type MachineStatus = 'RUNNING' | 'STARTING' | 'STOPPED' | 'UNKNOWN'`
- `type Machine = { id: number; label: string | null; gpuName: string | null; gpuCount: number; pricePerHour: number; status: MachineStatus; rawStatus: string | null; startedAt: Date | null }`
- `interface MachineProvider { list(): Promise<Machine[]>; stop(id: number): Promise<void>; destroy(id: number): Promise<void> }`
- `loadVastProperties(env): { apiKey: string | null; baseUrl: string; timeoutMs: number }` (biến `VAST_AI_API_KEY`, `VAST_BASE_URL` mặc định `https://console.vast.ai`, `VAST_TIMEOUT_MS` mặc định 15000)
- `new VastMachineProvider(properties)`
- Mã lỗi: `TOOL_13` chưa cấu hình (503), `TOOL_14` Vast lỗi (502), `TOOL_15` không còn máy (404)

Quy tắc trạng thái: `actual_status === 'running'` → RUNNING; nếu không mà `intended_status === 'running'` → STARTING;
`exited`, `stopped` ở `actual_status` hoặc `intended_status` → STOPPED; còn lại UNKNOWN.

- [ ] Viết test với HTTP server giả:
  - `list` đi hết hai trang `next_token`; gửi Bearer key
  - `list` map đủ bốn trạng thái; máy thiếu `gpu_name`/`label`/`actual_status` vẫn có trong kết quả
  - kết quả không chứa `extra_env`, `ssh_host`
  - `stop`, `destroy` gọi đúng method, path, body; `success:false` → `TOOL_14`; 404 → `TOOL_15`
  - GET gặp 429 thử lại một lần; `stop`/`destroy` không tự thử lại
  - không có key → `TOOL_13`, không gọi mạng
  - lỗi và `cause` không chứa key
- [ ] Chạy `npm test`: FAIL vì chưa có module
- [ ] Viết code (`fetch` + Zod kiểm response, tối đa 20 trang, `AbortSignal.timeout`)
- [ ] `npm test`, `npm run typecheck`: PASS. Commit `feat(machine): vast.ai provider`

### Task 2: Service và API

**Package:** `modules/machine/{application,api}`, `common/security`

**Files:**
- Create: `modules/machine/application/{MachineQueryService,MachineCommandService}.ts`
- Create: `modules/machine/api/{MachineRoutes,MachineController}.ts`, `api/response/MachineResponse.ts`, `api/MachineRoutes.test.ts`
- Modify: `common/security/Permissions.ts`, `app.ts`, `main.ts`, `testing/testApp.ts`

**Interfaces:**
- Consumes: `MachineProvider` (Task 1); `AppDependencies.machines: MachineProvider`
- `GET /v1/admin/machines` → `Machine[]` (`startedAt` dạng ISO) — `Permissions.machinesRead`, 30 lượt/phút
- `POST /v1/admin/machines/:id/stop`, `DELETE /v1/admin/machines/:id` — `Permissions.machinesControl`, 10 lượt/phút
- Audit: `machine.stop`, `machine.destroy`, target là id máy, ghi **sau khi** Vast nhận lệnh; lỗi ghi `machine.stop.failed`/`machine.destroy.failed`

- [ ] Test: mỗi endpoint 401 không token, 403 không role; VIEWER xem 200 nhưng stop/destroy 403; ADMIN 200 và có audit;
  provider lỗi giữ đúng mã; `:id` không phải số nguyên dương → 400 và không gọi provider
- [ ] `npm test`: FAIL → viết code → PASS; `npm run typecheck`, `npm run build`
- [ ] Commit `feat(machine): list, stop, destroy rented machines`

### Task 3: Cấu hình triển khai

**Files:** Modify `cicd/k8s/config.env` (`VAST_TIMEOUT_MS`), `cicd/k8s/secret.example.env`, `.env.example`, `README.md`,
`common/config/deployConfig.test.ts`

`VAST_AI_API_KEY` **không** thêm vào `secret.keys`: thiếu key thì pipeline vẫn deploy được và chỉ phần máy bị tắt.

- [ ] Test `deployConfig`: khởi tạo được khi không có key; `secret.example.env` nêu `VAST_AI_API_KEY` với giá trị rỗng
- [ ] README: thêm key vào `tool-mcrs-secret`; nên dùng key giới hạn quyền (xem và điều khiển instance)
- [ ] Commit `chore(deploy): vast.ai settings`

### Task 4: Web: model, API, store

**Package:** `features/tool-mcrs/{models,api,stores}`

**Files:** `models/machine.{dto,model,mapper}.ts`, `api/machines-api.service.ts`, `stores/machines.store.ts` và spec

**Interfaces (Produces):**
- `MachinesApiService.list()`, `.stop(id)`, `.destroy(id)`; URL `${environment.apiUrl.toolMcrsAdminUrl}/machines`
- `MachinesStore`: signals `machines`, `loading`, `error`, `busyId`, `hourlyTotal` (tổng giá máy RUNNING và STARTING); `load()`, `stop(id)`, `destroy(id)`

- [ ] Test: tải lỗi hiện thông báo BE; stop/destroy xong thì tải lại; `TOOL_15` vẫn tải lại; đang chạy lệnh thì không gửi lệnh thứ hai
- [ ] FAIL → code → PASS. Commit `feat(tool): machines data layer`

### Task 5: Web: trang "Máy thuê"

**Package:** `features/tool-mcrs/pages/machines`, `core/auth`, i18n

**Files:** `pages/machines/machines.page.{ts,html,css,spec.ts}`; Modify `tool-mcrs.routes.ts`, `tool-mcrs.module.ts`,
menu điều hướng, `core/auth/permission.service.ts` (thêm `TOOL_MACHINE_WRITE` cho `TOOL_ADMIN`), file i18n của feature

Đọc kỹ UI/UX Pro Max và Taste Skill trước khi dựng. Dùng `app-page-shell`, `app-table` (`TableConfig<Machine>`), `app-chip`,
hộp xác nhận. Route `/tool/machines`, quyền `TOOL_READ`.

- Cột: máy (nhãn và id), GPU, giá mỗi giờ, trạng thái, thao tác. Đầu trang: tổng giá mỗi giờ.
- **Tắt** (xác nhận: "vẫn tính phí ổ đĩa") và **Huỷ** (xác nhận: "mất dữ liệu trên máy, hết tính phí, không hoàn tác").
- Đủ ba trạng thái tải, rỗng, lỗi; không tràn ngang ở 375px.

- [ ] Spec: VIEWER không thấy nút; huỷ phải qua xác nhận; máy STOPPED không có nút Tắt
- [ ] FAIL → code → PASS; `npm run test`, `npm run build`, e2e mock ở 375 và 1440, gửi ảnh chụp để duyệt
- [ ] Commit `feat(tool): rented machines page`

### Task 6: Kiểm với Vast thật (chỉ đọc)

- [ ] Chạy adapter `list()` một lần bằng key trong môi trường; so tên trường với response thật, chỉ in tên trường và số máy
- [ ] Nếu lệch: sửa test trước, rồi sửa adapter
- [ ] Stop/destroy máy thật: **hỏi trước**, chỉ làm trên máy được chỉ định

## Đối chiếu checklist review (mục 14 rule Node.js)

- [ ] Chỉ `integrations/vast` gọi Vast; module gọi qua port; `domain` không import Express/HTTP
- [ ] Router tạo bằng `secureRoutes`; `anyRole` chỉ ở `Permissions.ts`; mỗi endpoint đủ ba case 401/403/2xx
- [ ] Timeout, retry, response sai, dịch lỗi của adapter có test
- [ ] Config thiếu/sai có test; không log bí mật
- [ ] Repo chưa có `lint`, `arch:check`: ghi rõ là chưa chạy, không coi là đã qua

## Người dùng cần làm trước khi deploy

- Thêm `VAST_AI_API_KEY` vào `tool-mcrs-secret` (hiện secret trên cụm chưa có key này).
