# Quy tắc code Frontend — Angular

> Mục tiêu duy nhất: **người khác mở file ra là hiểu ngay, sửa một màn không sợ vỡ màn khác.**
> **PHẢI** = bắt buộc, review sẽ chặn. **NÊN** = mặc định, được lệch nếu ghi lý do trong PR.
> Áp dụng cho `web/dev-tool-web`: Angular 21, NgModule (`standalone: false`), Signals, control flow `@if/@for/@switch`, vitest, Storybook, Playwright.
> Shared UI `app-*` nằm trong `src/app/shared/ui`, design token trong `src/theme/tokens.css` và `dark.css`.
> Bản backend của rule này: `rules/be-code-structure-rules.md`. Hai rule dùng chung tinh thần (chia theo nghiệp vụ, mỗi file một việc, lỗi phải lộ ra, bọc thư viện ngoài), chỗ khác là đặc thù của trình duyệt.

---

## Mục lục

1. [5 nguyên tắc cốt lõi](#1-5-nguyên-tắc-cốt-lõi)
2. [Cấu trúc thư mục](#2-cấu-trúc-thư-mục) (gồm 2.5 Dùng `core` và `shared`)
3. [Mỗi loại file làm gì](#3-mỗi-loại-file-làm-gì)
4. [Đặt tên](#4-đặt-tên)
5. [Đặt tên method, input, output](#5-đặt-tên-method-input-output)
6. [Util dùng chung](#6-util-dùng-chung)
7. [Khi nào tách component, method — khi nào không](#7-khi-nào-tách-component-method--khi-nào-không)
8. [Viết code dễ đọc](#8-viết-code-dễ-đọc)
9. [Quy tắc riêng của Angular](#9-quy-tắc-riêng-của-angular)
10. [Shared UI `app-*`](#10-shared-ui-app-)
11. [Style, token, responsive, a11y, i18n](#11-style-token-responsive-a11y-i18n)
12. [Thư viện bên thứ ba](#12-thư-viện-bên-thứ-ba)
13. [Test](#13-test)
14. [Ví dụ một feature hoàn chỉnh](#14-ví-dụ-một-feature-hoàn-chỉnh)
15. [Hiện trạng code và cách sửa dần](#15-hiện-trạng-code-và-cách-sửa-dần)
16. [Checklist review](#16-checklist-review)

---

## 1. 5 nguyên tắc cốt lõi

1. **Chia theo nghiệp vụ trước, theo loại file sau.** Mọi thứ của "tradebot" nằm trong `features/tradebot/`: API, model, store, component, page. Không có thư mục `services/` hay `models/` dùng chung cho mọi nghiệp vụ.
2. **Mỗi component một việc.** Page điều phối. Component khung ghép. Component lá hiển thị. Store giữ state. API service gọi HTTP. Mapper đổi dữ liệu.
3. **Màn hình là phép ghép.** Một vùng có tiêu đề riêng trên mockup là một component. Page chỉ xếp các vùng; không page nào tự vẽ chi tiết.
4. **Lỗi phải lộ ra.** Không `catch` rồi trả mảng rỗng, không hiện dữ liệu giả khi API lỗi, không nuốt `errorMessage` của BE.
5. **Logic tách khỏi Angular.** Tính toán, định dạng, gom nhóm, map DTO là hàm thuần trong file `.ts` riêng, test được không cần `TestBed`.

---

## 2. Cấu trúc thư mục

### 2.1. Toàn app

```
src/
├── enviroment/                    # environment.ts, environment.prod.ts (tên thư mục giữ nguyên như hiện tại)
├── theme/                         # tokens.css, dark.css, layout.css — nguồn duy nhất của màu, khoảng cách, bo góc
└── app/
    ├── app.module.ts
    ├── app-routing/               # route gốc
    ├── app-shell/                 # khung app: menu, header, vùng nội dung
    │
    ├── core/                      # Dùng toàn app, có state hoặc DI, KHÔNG có giao diện nghiệp vụ
    │   ├── auth/                  #   Keycloak, guard
    │   ├── http/                  #   interceptor, BaseResponse, helper HTTP (mục 6)
    │   ├── i18n/                  #   I18nService, file *.i18n.json theo feature
    │   ├── notifications/         #   ToastService
    │   ├── loading/               #   LoadingService
    │   ├── theme/                 #   chuyển sáng/tối
    │   ├── config/
    │   └── integrations/          #   adapter thư viện ngoài KHÔNG có giao diện: STOMP, ... (mục 12)
    │
    ├── shared/                    # Chỉ hiển thị, không biết nghiệp vụ
    │   ├── shared.module.ts       #   declare + export mọi app-*, pipe dùng chung
    │   ├── ui/                    #   app-* theo nhóm: primitives, layout, data-display, feedback, forms, overlay, patterns
    │   ├── pipes/                 #   translateContent, ...
    │   ├── utils/                 #   hàm thuần dùng ở ≥ 2 feature (mục 6)
    │   ├── testing/               #   provider, stub dùng chung cho spec
    │   └── storybook/             #   tài liệu Storybook
    │
    └── features/
        ├── app-feature.module.ts  # gom route + module của các feature
        ├── quant-backtest/
        ├── user-task/
        └── tradebot/
```

**Bảng thư mục gốc:**

| Thư mục | Chứa | Không được chứa |
|---|---|---|
| `core` | Service singleton toàn app, interceptor, guard, adapter thư viện không giao diện | Component nghiệp vụ, model của một feature |
| `shared/ui` | Component `app-*` hiển thị chung | Gọi API, inject store, chữ hay quy tắc nghiệp vụ |
| `shared/utils` | Hàm thuần dùng ở ≥ 2 feature | Hàm chỉ một feature dùng, hàm có DI |
| `features/<x>` | Mọi thứ của một nghiệp vụ | Thứ feature khác cần import |

### 2.2. Một feature

```
features/tradebot/
├── tradebot.module.ts                  # declarations của mọi component trong feature, import SharedModule
├── tradebot.routes.ts                  # route của feature
├── tradebot.constants.ts               # route path, giá trị mặc định, option tĩnh
│
├── api/                                # HTTP — mỏng nhất có thể
│   ├── run-api.service.ts              #   một file ứng với một controller BE
│   └── run-api.service.spec.ts
│
├── models/
│   ├── run.dto.ts                      #   kiểu đúng như JSON BE trả/nhận (…Dto, …Request)
│   ├── run.model.ts                    #   kiểu FE dùng sau khi map (tên nghiệp vụ, không hậu tố)
│   ├── run.mapper.ts                   #   DTO ↔ model, hàm thuần
│   ├── run.mapper.spec.ts
│   └── run-status.ts                   #   union type + bảng nhãn/màu của trạng thái
│
├── stores/                             # State bằng Signals
│   ├── run-report.store.ts
│   └── run-report.store.spec.ts
│
├── pipes/                              # Pipe thuần riêng của feature
│   └── relative-time.pipe.ts
│
├── components/                         # Dùng ở ≥ 2 màn trong feature
│   ├── run/                            #   nhóm theo khái niệm nghiệp vụ
│   │   ├── run-status-badge/
│   │   │   ├── run-status-badge.component.ts
│   │   │   ├── run-status-badge.component.html
│   │   │   ├── run-status-badge.component.css
│   │   │   ├── run-status-badge.component.spec.ts
│   │   │   └── run-status-badge.stories.ts      # khi có ≥ 3 trạng thái hiển thị
│   │   └── run-metric-strip/
│   └── chart/
│
├── pages/
│   └── run-report/
│       ├── run-report.page.ts          #   page: đọc route, gọi store, xếp vùng
│       ├── run-report.page.html
│       ├── run-report.page.css
│       ├── run-report.page.spec.ts
│       ├── run-report.vm.ts            #   hàm thuần tạo view-model cho màn
│       ├── run-report.vm.spec.ts
│       ├── panels/                     #   component khung chỉ màn này dùng
│       │   └── run-report-header/
│       ├── tabs/                       #   mỗi tab một component
│       └── cells/                      #   ô bảng riêng màn này
│
└── testing/                            # fixture và builder dữ liệu test của feature
    └── run.fixtures.ts
```

**Bảng thư mục trong feature — chỉ dùng đúng các tên này, chữ thường:**

| Thư mục | Chứa | Không được chứa |
|---|---|---|
| `api` | `…ApiService`: gọi `HttpClient`, bóc `BaseResponse`, trả DTO hoặc model | `ToastService`, `catchError` trả giá trị giả, state |
| `models` | `…Dto`, `…Request`, model, union type, mapper thuần | `@Injectable`, `HttpClient` |
| `stores` | `…Store`: signal state, `computed`, method action | Template, `HttpParams`, định dạng hiển thị |
| `pipes` | Pipe `pure: true` | Gọi API, inject store |
| `components/<nhóm>` | Component lá và khung dùng ở ≥ 2 màn | Đọc route, điều hướng |
| `pages/<màn>` | Page + `panels/`, `tabs/`, `cells/`, `*.vm.ts` riêng của màn | Thứ màn khác cũng dùng |
| `testing` | Fixture, builder, stub | Code chạy ở production |

### 2.3. Hướng phụ thuộc (PHẢI)

```
pages ──► stores ──► api ──► core/http
  │          │         │
  ▼          ▼         ▼
components   └──► models ◄──┘
  │
  ▼
shared/ui (app-*)
```

- `models` không import gì khác trong feature, không import Angular (trừ `type` thuần).
- `api` không import `stores`, `components`, `pages`.
- Component lá không import `stores`, `api`, `Router`, `ActivatedRoute`.
- `shared/**` không import `@features/**` hay `@core/auth/**`.
- Feature A không import file nội bộ của feature B. Cần dùng chung → đưa lên `shared` (hiển thị) hoặc `core` (service). Không chắc → copy và để mỗi feature tự giữ cho tới khi có chỗ dùng thứ ba.
- Chỉ `core/integrations` và component bọc trong `shared/ui` được import thư viện ngoài không phải Angular (mục 12).

### 2.4. Khi nào tạo thư mục con

| Tình huống | Làm gì |
|---|---|
| `components/` có hơn **8 component** cùng cấp | PHẢI chia nhóm theo khái niệm nghiệp vụ (`run`, `rule`, `chart`) |
| Một màn có **3 component con trở lên** chỉ màn đó dùng | Đặt trong `pages/<màn>/panels`, `tabs`, `cells` |
| Component chỉ một màn dùng | Để trong `pages/<màn>/`, không đưa vào `components/` |
| Component được màn thứ hai dùng | Chuyển sang `components/<nhóm>/` trong cùng PR |
| Feature có phần độc lập lớn (≥ 3 màn riêng) | Tách feature con, lặp lại đúng cấu trúc 2.2 (ví dụ `quant-backtest/candles/`) |
| `models/` có hơn **10 file** | Chia theo khái niệm: `models/run/`, `models/rule/` |

### 2.5. Dùng `core` và `shared` (PHẢI)

**Đã có — dùng, không viết lại:**

| Cần | Dùng | Ở đâu |
|---|---|---|
| Kiểu envelope BE | `BaseResponse<T>`, `BasePageResponse<T>`, `normalizeBasePageResponse` | `core/http/base-response.model.ts` |
| Gắn token, xử lý 401 | `auth.interceptor` | `core/http` |
| Dịch chữ | `I18nService.t()`, pipe `translateContent` | `core/i18n`, `shared/pipes` |
| Thông báo | `ToastService.success/error/info` (tự dịch key, tự chống trùng) | `core/notifications` |
| Loading toàn app | `LoadingService` | `core/loading` |
| Màu từ token cho canvas/chart | `resolveThemeColor`, `resolveCssColor` | `shared/utils/theme-colors.ts` |
| Mọi phần tử giao diện | `app-*` | `shared/ui` (mục 10) |
| Provider cho spec | `shared-test.providers.ts` | `shared/testing` |

**Ranh giới giữa `core`/`shared` và feature:**

| Đặt trong `core` / `shared` | Đặt trong feature |
|---|---|
| Thứ **≥ 2 feature** dùng giống hệt và không chứa nghiệp vụ | Mọi thứ thuộc nghiệp vụ |
| Helper HTTP chung (đổi object thành `HttpParams`, lấy `errorMessage`) | URL, DTO, mapper của feature |
| `app-*` hiển thị chung | `tb-*` có chữ, màu, quy tắc nghiệp vụ |
| File i18n chung (`common.i18n.json`) | File i18n của feature (`features/<x>.i18n.json`) |

**Cấm:**
- Import `primeng/*` trong feature. PrimeNG chỉ được dùng bên trong `shared/ui`.
- Viết `<table>`, `<dialog>`, `<button>` thô khi đã có `app-table`, `app-dialog`, `app-button`.
- Tự viết toast, loading overlay, envelope response, interceptor riêng trong feature.
- Đưa chữ, route, hay quy tắc của một feature vào `shared`.

### 2.6. Đăng ký một feature mới

1. Tạo `features/<x>/<x>.module.ts`: `declarations` liệt kê mọi component, pipe của feature; `imports` có `CommonModule`, `RouterModule.forChild(<x>Routes)`, `SharedModule`.
2. Tạo `<x>.routes.ts` export `const <x>Routes: Routes`.
3. Thêm module và route vào `features/app-feature.module.ts`.
4. Tạo `core/i18n/features/<x>.i18n.json` có đủ `vi` và `en`, thêm vào `TRANSLATIONS` trong `I18nService`.
5. Thêm mục menu (nếu có) trong `app-shell`.
6. Viết `<x>.routes.spec.ts` kiểm route và `<x>.i18n.spec.ts` kiểm hai ngôn ngữ có cùng bộ key (theo mẫu `quant-backtest`).

---

## 3. Mỗi loại file làm gì

| Loại | Việc của nó | Không được làm |
|---|---|---|
| **Page** (`*.page.ts`) | Đọc route param, gọi action của store, xếp các component khung, điều hướng, đặt tiêu đề trang | Vẽ chi tiết, tính toán, gọi `HttpClient` |
| **Khung** (`*-panel`, `*-card`, `*-section`) | Đọc store, ghép component lá, chuyển output thành action | Tự vẽ bảng, chip, thẻ số liệu bằng HTML thô |
| **Lá** (leaf) | Nhận dữ liệu qua `input()`, hiển thị bằng `app-*`, phát `output()` | Inject store, API service, `Router`, `ActivatedRoute`, `HttpClient` |
| **Ô bảng** (`*-cell`) | Vẽ một ô, gắn vào `app-table` qua `customTemplateKey` | Gọi API, giữ state ngoài ô |
| **Dialog / Drawer** (`*-dialog`, `*-drawer`) | Bọc `app-dialog`/`app-drawer`, nhận dữ liệu qua input, phát kết quả qua output | Mở dialog khác lồng bên trong, tự gọi API (để khung làm) |
| **Store** (`*.store.ts`) | Giữ state bằng signal, `computed` dẫn xuất, action gọi API rồi cập nhật state | Định dạng hiển thị, biết đến component |
| **API service** (`*-api.service.ts`) | Dựng URL và params, gọi `HttpClient`, bóc `BaseResponse`, map DTO → model | Toast, `catchError` nuốt lỗi, giữ state |
| **Mapper** (`*.mapper.ts`) | Hàm thuần DTO ↔ model, form ↔ request | DI, gọi API |
| **View-model** (`*.vm.ts`) | Hàm thuần model → dữ liệu sẵn để hiển thị | DI, chữ đã dịch (trả key i18n) |
| **Pipe** | Định dạng một giá trị trong template | Gọi API, `pure: false` khi không bắt buộc |
| **Constants** (`*.constants.ts`) | Route path, giá trị khởi tạo form, option tĩnh | Logic |

### Giới hạn kích thước

| Đối tượng | NÊN | PHẢI tách khi |
|---|---|---|
| Template component lá | ≤ 60 dòng | > 80 |
| Class component lá | ≤ 80 dòng | > 120 |
| Template page / khung | ≤ 100 dòng | > 150 |
| Class page / khung | ≤ 150 dòng | > 200 |
| Store | ≤ 200 dòng | > 300, hoặc giữ state của 2 màn không liên quan |
| API service | ≤ 8 endpoint | > 12, hoặc gộp 2 controller BE |
| Method | ≤ 20 dòng | > 35 |
| Input của một component | ≤ 5 | > 8 → gom thành một input VM |
| Dependency `inject()` trong một class | ≤ 4 | > 6 |
| Mức lồng `@if`/`@for` trong template | ≤ 2 | > 3 |

### Không tạo lớp chỉ chuyển tiếp

```ts
// ❌ Component chỉ bọc lại app-button, không thêm gì
@Component({ selector: 'tb-save-button', template: `<app-button label="save" (buttonClick)="save.emit()" />` })
export class SaveButtonComponent { readonly save = output<void>(); }

// ❌ Store method chỉ gọi lại API, không cập nhật state
loadRun(id: string): Observable<RunDto> {
  return this.runApi.getRun(id);
}
```

Một component / method chỉ được tồn tại nếu nó **thêm** ít nhất một thứ: bố cục, đổi dữ liệu, trạng thái, kiểm tra, quy tắc hiển thị nghiệp vụ, hoặc gom nhiều phần tử thành một ý nghĩa nghiệp vụ.

---

## 4. Đặt tên

### 4.1. Hậu tố file và class

| Loại | File | Class | Ví dụ |
|---|---|---|---|
| Page | `<màn>.page.ts` | `…Page` | `run-report.page.ts` → `RunReportPage` |
| Component | `<tên>.component.ts` | `…Component` | `run-status-badge.component.ts` → `RunStatusBadgeComponent` |
| Store | `<tên>.store.ts` | `…Store` | `RunReportStore` |
| API service | `<tài nguyên>-api.service.ts` | `…ApiService` | `RunApiService` |
| Service khác (core) | `<tên>.service.ts` | `…Service` | `ToastService` |
| DTO BE trả về | `<tài nguyên>.dto.ts` | `…Dto` | `RunDto`, `RunPageDto` |
| Body gửi BE | cùng file DTO | `…Request` | `CreateRunRequest` |
| Model FE | `<tài nguyên>.model.ts` | Tên nghiệp vụ, không hậu tố | `Run`, `Trade` |
| View-model | `<màn>.vm.ts` | `…Vm` | `RunHeaderVm` |
| Mapper | `<tài nguyên>.mapper.ts` | Hàm `to…` | `toRun`, `toCreateRunRequest` |
| Pipe | `<tên>.pipe.ts` | `…Pipe` | `RelativeTimePipe` |
| Guard / resolver | `<tên>.guard.ts` | hàm `…Guard` | `runExistsGuard` |
| Hằng | `<feature>.constants.ts` | `UPPER_SNAKE` | `RUN_ROUTES` |
| Spec | `<file gốc>.spec.ts` | | `run.mapper.spec.ts` |
| Story | `<tên>.stories.ts` | | `run-status-badge.stories.ts` |
| E2E | `e2e/<feature>-<luồng>.spec.ts` | | `e2e/tradebot-run-report.spec.ts` |

Tên file: chữ thường, nối bằng `-`. Tên class: PascalCase, khớp tên file.

### 4.2. Selector

| Loại | Tiền tố | Ví dụ |
|---|---|---|
| Shared UI | `app-` | `app-table`, `app-chip` |
| Component feature | tiền tố riêng của feature | `tb-` (tradebot), `qb-` (quant-backtest) |
| Directive | camelCase cùng tiền tố, dạng thuộc tính | `[tbAutoFocus]` |
| Pipe | camelCase cùng tiền tố | `tbRelativeTime` |

- **PHẢI** mỗi feature mới chọn một tiền tố 2–3 chữ và ghi vào đầu `<x>.module.ts`. Không dùng `app-` cho component feature.
- Selector page vẫn khai báo (để test), dùng cùng tiền tố: `tb-run-report-page`.

### 4.3. Biến, signal, observable

| Loại | Quy tắc | Ví dụ |
|---|---|---|
| Signal | Danh từ, không hậu tố | `run`, `trades`, `isLoading` |
| Signal boolean | `is`/`has`/`can` | `isLoading`, `hasMore`, `canRerun` |
| `computed` | Danh từ mô tả kết quả | `visibleTrades`, `headerVm` |
| Observable | Hậu tố `$` | `run$`, `searchTerm$` |
| Input / output | Xem mục 5.3 | |
| Hằng module | `UPPER_SNAKE` | `DEFAULT_PAGE_SIZE` |
| Biến private của class | `private readonly`, không gạch dưới đầu | `private readonly runApi = inject(RunApiService)` |

Cấm tên chung chung: `data`, `item`, `obj`, `info`, `temp`, `res`, `list` (trừ biến vòng lặp ngắn trong `@for`).

### 4.4. Union type thay cho chuỗi tự do

```ts
// ❌
status: string;
if (run.status === 'RUNING') { ... }   // gõ sai không ai bắt

// ✅ models/run-status.ts
export const RUN_STATUSES = ['QUEUED', 'RUNNING', 'SUCCEEDED', 'FAILED', 'CANCELLED'] as const;
export type RunStatus = (typeof RUN_STATUSES)[number];

export const RUN_STATUS_BADGE: Record<RunStatus, { label: string; variant: BadgeVariant }> = {
  QUEUED: { label: 'tradebot.run.status.queued', variant: 'muted' },
  RUNNING: { label: 'tradebot.run.status.running', variant: 'info' },
  SUCCEEDED: { label: 'tradebot.run.status.succeeded', variant: 'success' },
  FAILED: { label: 'tradebot.run.status.failed', variant: 'danger' },
  CANCELLED: { label: 'tradebot.run.status.cancelled', variant: 'muted' },
};
```

- **PHẢI** trạng thái, loại, chế độ là union literal (hoặc mảng `as const` + type). Không dùng `enum` TypeScript (khó dùng trong template, sinh code thừa).
- **PHẢI** bảng nhãn/màu theo trạng thái dùng `Record<Union, …>` để thiếu một giá trị là lỗi biên dịch.

### 4.5. Key i18n

- Dạng `<feature>.<khu vực>.<ý nghĩa>`, camelCase từng đoạn: `tradebot.runReport.header.rerun`.
- Chữ dùng chung toàn app (`save`, `cancel`, `yes`, `no`) nằm trong `common.i18n.json`, không lặp lại trong feature.
- Không ghép câu bằng cộng chuỗi; câu có tham số dùng một key có chỗ thay thế.

### 4.6. Class CSS

- BEM trong phạm vi component: `run-header`, `run-header__title`, `run-header--compact`.
- Không đặt class trùng tên class của `app-*` hay PrimeNG (`p-*`).
- Không dùng id để style.

### 4.7. Route

- Chữ thường, nối `-`, danh từ số nhiều cho danh sách: `tradebot/runs`, `tradebot/runs/:runId`, `tradebot/runs/:runId/trades`.
- Path đặt trong `<x>.constants.ts`, component điều hướng qua hằng, không gõ chuỗi:

```ts
export const TRADEBOT_ROUTES = {
  runs: '/tradebot/runs',
  run: (runId: string) => ['/tradebot/runs', runId],
} as const;
```

---

## 5. Đặt tên method, input, output

### 5.1. Bảng động từ

| Động từ | Dùng khi | Ví dụ |
|---|---|---|
| `load…` | Action của store: gọi API rồi ghi vào state | `loadRun(runId)` |
| `reload…` / `refresh…` | Gọi lại với tham số đang có | `reloadTrades()` |
| `get…` | API service: GET một tài nguyên | `getRun(runId)` |
| `search…` / `list…` | API service: GET danh sách có lọc/phân trang | `searchRuns(criteria)` |
| `create…` / `update…` / `delete…` | API service và action ghi | `createRun(request)` |
| `start…` / `cancel…` / `retry…` | Lệnh nghiệp vụ không phải CRUD | `startAiJob()` |
| `select…` | Đổi lựa chọn trong store | `selectTrade(tradeNo)` |
| `open…` / `close…` | Mở/đóng dialog, drawer | `openTradeDrawer(tradeNo)` |
| `on…` | Handler trong page/khung, gắn với output hoặc sự kiện template | `onRerun()`, `onRowClick(row)` |
| `to…` | Hàm đổi dữ liệu (mapper, vm) | `toRun(dto)`, `toRunHeaderVm(run)` |
| `is…` / `has…` / `can…` | Hàm trả boolean | `isTerminal(status)`, `canRerun(run)` |
| `format…` | Hàm thuần trả chuỗi hiển thị | `formatPnl(value)` |
| `build…` | Dựng cấu hình phức tạp | `buildTradeTableConfig()` |

### 5.2. Chuyển đổi dữ liệu

| Chiều | Tên | Đặt ở |
|---|---|---|
| DTO → model | `toRun(dto: RunDto): Run` | `models/run.mapper.ts` |
| Model → request | `toCreateRunRequest(form: RunForm): CreateRunRequest` | `models/run.mapper.ts` |
| Model → view-model | `toRunHeaderVm(run: Run): RunHeaderVm` | `pages/<màn>/<màn>.vm.ts` |
| Trang DTO → trang model | `toPage(dto, toRun)` | `core/http` (helper chung) |

```ts
// models/run.mapper.ts
export function toRun(dto: RunDto): Run {
  return {
    id: dto.id,
    status: dto.status,
    startedAt: dto.startedAt ? new Date(dto.startedAt) : null,
    pnl: dto.metrics?.pnl ?? null,
  };
}
```

- **PHẢI** mapper viết tay từng trường. Không `{ ...dto }` rồi trả về như model, không `Object.assign`.
- **PHẢI** giá trị thiếu giữ là `null`, không tự thay bằng `0` hay `''` (người xem sẽ tưởng là số thật).
- **NÊN** chỉ map khi model khác DTO thật sự (đổi tên, đổi kiểu ngày, gộp trường). DTO đã dùng được nguyên thì dùng thẳng, không tạo model trùng.

### 5.3. Input và output

| Loại | Quy tắc | Ví dụ |
|---|---|---|
| Input dữ liệu | Danh từ | `run`, `trades`, `vm` |
| Input boolean | Tính từ, không `is` | `disabled`, `compact`, `loading` |
| Input bắt buộc | `input.required<T>()` | `readonly run = input.required<Run>()` |
| Output | Động từ hoặc danh từ sự kiện, **không** tiền tố `on` | `rerun`, `rowSelect`, `closed` |
| Two-way | `model<T>()`, tên danh từ | `readonly selectedTab = model<RunTab>('summary')` |

Handler ở cha mới có `on`: `(rerun)="onRerun()"`.

### 5.4. Tên bị cấm

| Cấm | Thay bằng |
|---|---|
| `handleClick`, `handleData` | `onRerun`, `onRowClick` — nói rõ sự kiện gì |
| `process…`, `doSomething…`, `execute…` | Động từ nghiệp vụ trong bảng 5.1 |
| `getData()`, `fetchAll()` | `getRun()`, `searchRuns()` |
| `…Helper`, `…Utils`, `…Manager` cho class trong feature | Hàm thuần đặt tên theo việc, trong file `*.mapper.ts`, `*.vm.ts` |
| `CommonComponent`, `BaseComponent` | Component nói rõ nó vẽ gì |

---

## 6. Util dùng chung

### 6.1. Đặt ở đâu

| Hàm | Đặt ở |
|---|---|
| Chỉ một màn dùng | `pages/<màn>/<màn>.vm.ts` |
| Nhiều màn trong một feature dùng | `features/<x>/models/<khái niệm>.ts` hoặc `features/<x>/utils/<việc>.ts` |
| ≥ 2 feature dùng, liên quan HTTP | `core/http/` |
| ≥ 2 feature dùng, thuần hiển thị (số, ngày, màu) | `shared/utils/` |

Không tạo file `utils.ts` hay `helpers.ts` chung chung. Mỗi file đặt tên theo việc: `date-time.ts`, `http-params.ts`, `error-message.ts`.

### 6.2. Yêu cầu

- **PHẢI** là hàm thuần export từng hàm, không class tĩnh, không `@Injectable`.
- **PHẢI** có `.spec.ts` cạnh file, phủ trường hợp `null`, rỗng, biên.
- **PHẢI** không đọc `window`, `document`, `localStorage` (trừ `theme-colors.ts` đọc token, đã cô lập).
- **NÊN** nhận kiểu hẹp, trả kiểu hẹp: `formatPercent(value: number | null): string`.

### 6.3. Bộ util chuẩn

Đã có:

| Hàm | File |
|---|---|
| `normalizeBasePageResponse`, `createBasePageResponse` | `core/http/base-response.model.ts` |
| `resolveThemeColor`, `resolveCssColor` | `shared/utils/theme-colors.ts` |

Chưa có, **tạo ở lần đầu cần** (không viết lại trong feature):

| Hàm | File | Việc |
|---|---|---|
| `toHttpParams(criteria)` | `core/http/http-params.ts` | Đổi object thành `HttpParams`, bỏ qua `null`/`undefined`/`''`, mảng thành nhiều giá trị |
| `unwrapData(response)` | `core/http/base-response.model.ts` | Bóc `BaseResponse<T>`, ném lỗi khi có `errorCode` hoặc thiếu `data` |
| `extractErrorMessage(error)` | `core/http/error-message.ts` | Lấy `errorMessage` từ `HttpErrorResponse` của BE, trả `null` nếu không có |
| `formatDateTime`, `formatRelativeTime` | `shared/utils/date-time.ts` | Bọc `luxon`, theo múi giờ trình duyệt |
| `formatNumber`, `formatPercent`, `formatSigned` | `shared/utils/number-format.ts` | Định dạng số tài chính, giữ `null` thành `—` |

```ts
// ❌ Lặp ở mọi API service (hiện có trong quant-backtest-api.service.ts)
if (params?.page != null) httpParams = httpParams.set('page', params.page.toString());
if (params?.size != null) httpParams = httpParams.set('size', params.size.toString());
if (params?.keyword) httpParams = httpParams.set('keyword', params.keyword);
// ... 6 if nữa

// ✅
return this.http.get<BaseResponse<RunPageDto>>(url, { params: toHttpParams(criteria) }).pipe(map(unwrapData));
```

---

## 7. Khi nào tách component, method — khi nào không

### 7.1. PHẢI tách component

- Vượt giới hạn ở mục 3.
- Vùng có tiêu đề riêng trên mockup (card, panel, tab, drawer) → mỗi vùng một component.
- Template có hai khối `@if`/`@switch` lớn hiển thị hai thứ khác nhau → mỗi nhánh một component.
- Một khối HTML lặp ở ≥ 2 chỗ.
- Ô bảng có hơn một phần tử (badge + chữ, hai dòng, thanh tiến độ, nút) → `*-cell`.
- Một phần có state riêng (mở/đóng, tab đang chọn, ô đang sửa) trong khi phần còn lại không cần.
- Một phần cập nhật realtime (STOMP, polling) còn phần khác tĩnh → tách để OnPush chỉ vẽ lại phần đổi.

### 7.2. KHÔNG tách

- Chỉ để bọc một `app-*` mà không thêm gì (mục 3).
- Tách ra component nhận lại đúng toàn bộ input của cha và chuyền tiếp hết.
- Tách một khối 5–10 dòng chỉ dùng một chỗ, không có tiêu đề hay state riêng.

### 7.3. Tách method

- **PHẢI tách** khi method > 35 dòng, lồng > 3 mức, hoặc làm hai việc nối bằng "và" (tải dữ liệu **và** dựng cấu hình bảng).
- **KHÔNG tách** method chỉ gọi lại một method khác, hoặc khi tên method mới không nói thêm gì.

### 7.4. Phép thử

1. Đặt được tên component bằng một danh từ nghiệp vụ không có "và" không? (`RunMetricStrip` được; `RunHeaderAndMetrics` không.)
2. Viết được story/spec cho nó chỉ bằng input, không cần store không? Không được → nó là khung, không phải lá.
3. Xoá nó đi, cha có phải sửa nhiều hơn một dòng không? Không → tách là thừa.

---

## 8. Viết code dễ đọc

### 8.1. Comment

- Chỉ comment **vì sao**, không comment **làm gì**.
- Bắt buộc comment khi lệch rule (kèm lý do), khi có workaround cho lỗi thư viện (kèm link issue), khi có quy tắc nghiệp vụ không hiển nhiên.
- Không để code bị comment lại; xoá đi, git đã giữ.
- Không TODO không chủ; TODO phải có tên người hoặc mã ticket.

### 8.2. Template

- **PHẢI** dùng `@if`, `@for`, `@switch`. Không `*ngIf`, `*ngFor` trong code mới.
- **PHẢI** `@for` có `track` theo khoá ổn định (`track trade.tradeNo`), không `track $index` khi danh sách đổi thứ tự hoặc thêm/xoá.
- **PHẢI** không gọi method tính toán trong template (`{{ calcPnl(trade) }}`); dùng `computed` hoặc pipe thuần. Được gọi signal (`run()`) và method không tính toán chỉ đọc giá trị.
- **PHẢI** biểu thức trong template ≤ một toán tử logic. Phức tạp hơn → `computed` có tên.
- **NÊN** dùng `@if (run(); as run)` để tránh gọi signal nhiều lần và để TypeScript thu hẹp kiểu.
- **NÊN** `@for` có nhánh `@empty` khi danh sách có thể rỗng.

```html
<!-- ❌ -->
@if (store.run() && store.run()!.status !== 'FAILED' && store.run()!.trades.length > 0 && !store.isLoading()) { ... }

<!-- ✅ -->
@if (showTrades()) { ... }
```

### 8.3. Thoát sớm thay vì lồng

```ts
// ❌
onRerun(): void {
  if (this.run()) {
    if (this.canRerun()) {
      this.store.rerun(this.run()!.id);
    }
  }
}

// ✅
onRerun(): void {
  const run = this.run();
  if (!run || !this.canRerun()) {
    return;
  }
  this.store.rerun(run.id);
}
```

### 8.4. `null`, `undefined`, giá trị mặc định

- Model FE dùng `null` cho "không có giá trị", không trộn `null` và `undefined` trong cùng kiểu.
- **PHẢI** không dùng `!` (non-null assertion) để im lỗi biên dịch. Thu hẹp bằng `if` hoặc `@if (...; as x)`.
- **PHẢI** không đặt mặc định che lỗi: `dto.pnl ?? 0` là sai khi `0` có nghĩa nghiệp vụ. Hiển thị "—" ở tầng view.
- `?.` và `??` được dùng khi trường thật sự tuỳ chọn theo hợp đồng API, không dùng để "cho chắc".

### 8.5. Kiểu dữ liệu

- **PHẢI** bật và giữ `strict`, `strictTemplates` (đã bật trong `tsconfig.json`).
- **PHẢI** không dùng `any`. Dữ liệu chưa rõ dùng `unknown` rồi thu hẹp.
- **PHẢI** không dùng `Record<string, unknown>` hay `Record<string, any>` cho dữ liệu có hình dạng biết trước (bộ lọc, form, DTO) — khai báo interface.
- **PHẢI** DTO create/update/response khai báo rõ từng kiểu; không tạo payload bằng `Omit<…>`/`Partial<…>` của kiểu khác.
- **NÊN** trường model là `readonly`; mảng trong state là `readonly T[]`.
- **NÊN** dùng `import type` cho import chỉ lấy kiểu.

### 8.6. Tham số

- Hàm ≤ 3 tham số. Nhiều hơn → gom thành object có interface: `searchRuns(criteria: RunSearchCriteria)`.
- Không dùng tham số boolean làm cờ đổi hành vi (`load(id, true)`). Tách hai method có tên rõ.

### 8.7. Lỗi và thông báo

| Tầng | Làm gì với lỗi |
|---|---|
| API service | Không `catchError`. Để lỗi HTTP đi lên nguyên vẹn. `unwrapData` ném lỗi khi envelope có `errorCode` |
| Store | Bắt lỗi trong action, ghi vào signal `error` của state, đặt `isLoading` về `false` |
| Page / khung | Hiển thị `error` bằng `app-error-state` (lỗi tải) hoặc `ToastService.error` (lỗi khi bấm hành động) |
| Interceptor | Chỉ xử lý 401 (đã có). Không toast chung cho mọi lỗi |

- **PHẢI** nội dung lỗi hiển thị là `errorMessage` của BE (qua `extractErrorMessage`); chỉ khi BE không trả mới dùng key i18n chung.
- **PHẢI** không hiện dữ liệu giả, dữ liệu cũ đánh lừa, hay mảng rỗng khi API lỗi.
- **PHẢI** lỗi nghiệp vụ có mã riêng xử lý theo `errorCode`, không theo chuỗi `errorMessage`. Ví dụ `409 AI_JOB_ALREADY_RUNNING` → hiện job đang chạy, không toast lỗi.
- **PHẢI** nút gửi bị khoá trong lúc chờ bằng trạng thái của store (`isSaving()`), không tự thêm cờ `submitting` trong từng component.

### 8.8. RxJS và bất đồng bộ

- **PHẢI** mỗi `subscribe` trong component/store có `takeUntilDestroyed(this.destroyRef)` hoặc được thay bằng `toSignal`.
- **PHẢI** không `subscribe` lồng trong `subscribe`; dùng `switchMap`/`concatMap`/`exhaustMap`.
- Tìm kiếm theo gõ phím: `debounceTime` + `distinctUntilChanged` + `switchMap` (huỷ request cũ).
- Nút bấm có thể bấm nhanh hai lần: `exhaustMap` hoặc khoá nút bằng state.
- Polling: dừng khi trạng thái kết thúc, khi tab trình duyệt ẩn, khi component huỷ. Realtime (STOMP) có, thì polling tắt.
- **NÊN** API service trả `Observable`; store chuyển sang signal. Component lá không biết đến `Observable`.

### 8.9. Thứ tự trong class

```ts
@Component({ ... })
export class RunReportHeaderComponent {
  // 1. inject()
  private readonly store = inject(RunReportStore);
  private readonly destroyRef = inject(DestroyRef);

  // 2. input, model
  readonly runId = input.required<string>();

  // 3. output
  readonly rerun = output<void>();

  // 4. signal state cục bộ
  readonly isMenuOpen = signal(false);

  // 5. computed
  readonly vm = computed(() => toRunHeaderVm(this.store.run()));

  // 6. constructor (chỉ effect hoặc đăng ký, không logic dài)
  // 7. lifecycle hook (ngOnInit, ...)
  // 8. handler public gọi từ template (on…)
  // 9. method private
}
```

---

## 9. Quy tắc riêng của Angular

### 9.1. Component

- **PHẢI** component mới: `standalone: false` (dự án dùng NgModule), `changeDetection: ChangeDetectionStrategy.OnPush`, khai báo trong `<x>.module.ts` của feature.
- **PHẢI** code mới dùng `input()`, `input.required()`, `output()`, `model()`, `viewChild()`. Không `@Input`, `@Output`, `@ViewChild` trong file mới.
- **PHẢI** dùng `inject()` thay cho constructor injection trong file mới.
- **PHẢI** đặt binding vào host qua `host: { ... }` trong decorator, không dùng `@HostBinding`/`@HostListener` trong file mới.
- **PHẢI** template và style ở file riêng (`templateUrl`, `styleUrl`) khi template > 5 dòng.
- **PHẢI** không truy cập `document`/`window` trực tiếp trong component; dùng `viewChild()` + `ElementRef`, hoặc bọc trong service của `core`.
- **NÊN** input cần đổi kiểu dùng `transform` (`booleanAttribute`, `numberAttribute`).

### 9.2. Signals và store

```ts
@Injectable()
export class RunReportStore {
  private readonly runApi = inject(RunApiService);
  private readonly destroyRef = inject(DestroyRef);

  private readonly state = signal<RunReportState>(INITIAL_RUN_REPORT_STATE);

  readonly run = computed(() => this.state().run);
  readonly isLoading = computed(() => this.state().isLoading);
  readonly error = computed(() => this.state().error);
  readonly isTerminal = computed(() => isTerminalStatus(this.state().run?.status));

  loadRun(runId: string): void {
    this.patch({ isLoading: true, error: null });
    this.runApi
      .getRun(runId)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (run) => this.patch({ run, isLoading: false }),
        error: (error: unknown) => this.patch({ isLoading: false, error: extractErrorMessage(error) }),
      });
  }

  private patch(partial: Partial<RunReportState>): void {
    this.state.update((current) => ({ ...current, ...partial }));
  }
}
```

- **PHẢI** state ghi được là `private`; bên ngoài chỉ đọc qua `computed` hoặc `.asReadonly()`. Component không gọi `.set()` lên signal của store.
- **PHẢI** store của một màn cung cấp ở page: `providers: [RunReportStore]`, để state chết theo màn. Chỉ cache dùng xuyên màn mới `providedIn: 'root'`.
- **PHẢI** `computed` là hàm thuần: không gọi API, không `.set()` signal khác.
- **PHẢI** `effect` chỉ dùng để đẩy state ra ngoài Angular (localStorage, chart, URL). Không dùng `effect` để set signal khác; dùng `computed` hoặc `linkedSignal`.
- **NÊN** state của store là một interface có giá trị khởi tạo hằng (`INITIAL_RUN_REPORT_STATE`), test dễ đặt trạng thái.

### 9.3. Route

- Chỉ page đọc `ActivatedRoute`. Đọc param bằng `toSignal(route.paramMap.pipe(map(...)))` hoặc input binding của router; truyền xuống con qua input.
- Bộ lọc, tab, trang hiện tại mà người dùng muốn chia sẻ link → để trên query param, page đồng bộ với store.
- Điều hướng chỉ ở page (và guard). Con phát output, page gọi `router.navigate(TRADEBOT_ROUTES.run(id))`.

### 9.4. Module và lazy load

- **PHẢI** mỗi feature một NgModule, import `SharedModule`, không import module của feature khác.
- **NÊN** feature mới nạp lười (`loadChildren`) thay vì import thẳng vào `app-feature.module.ts`.
- `SharedModule` chỉ khai báo và export `app-*`, pipe chung; không provider có state.

### 9.5. Form

- **PHẢI** form dữ liệu dùng `app-form-input` + `FormConfig` + `Rules.*` (`shared/ui/patterns/form-input/utils/validation-rules.ts`). Không tự viết validator đã có trong `Rules`.
- **PHẢI** giá trị khởi tạo lấy từ hằng trong `<x>.constants.ts`; create và edit dùng chung một component, phân biệt bằng route.
- **PHẢI** form gửi model đã map bằng `to…Request`, không dựng payload bằng tay trong component.
- Form nhỏ một hai ô (ô tìm kiếm, ô số trong toolbar) được dùng `app-input-*` riêng lẻ, không cần `FormConfig`.

---

## 10. Shared UI `app-*`

### 10.1. Danh mục

| Nhóm | Thư mục | Ví dụ |
|---|---|---|
| Primitives | `shared/ui/primitives` | `app-button`, `app-select`, `app-tabs`, `app-tag`, `app-dialog`, `app-toggle-switch`, `app-input-*` |
| Layout | `shared/ui/layout` | `app-page-shell`, `app-page-header`, `app-card`, `app-section-panel`, `app-filter-panel`, `app-action-toolbar`, `app-responsive-grid` |
| Hiển thị dữ liệu | `shared/ui/data-display` | `app-badge`, `app-key-value-list`, `app-summary-metric-card`, `app-timeline`, `app-copyable-text`, `app-json-viewer`, `app-diff-viewer` |
| Phản hồi | `shared/ui/feedback` | `app-alert`, `app-empty-state`, `app-error-state`, `app-loading-skeleton`, `app-skeleton-table` |
| Overlay | `shared/ui/overlay` | `app-drawer`, `app-confirm-dialog` |
| Mẫu ghép | `shared/ui/patterns` | `app-table`, `app-form-input`, `flow-builder` |

Trước khi tạo component mới, tìm trong `shared/ui` và đọc story của nó.

### 10.2. Khi nào đưa vào shared

Theo thứ tự ưu tiên khi mockup cần thứ chưa có:

1. Thêm input / variant / slot cho `app-*` có sẵn.
2. Tạo `app-*` mới nếu đó là mẫu hiển thị chung (≥ 2 feature dùng hoặc chắc chắn sẽ dùng) và không có chữ hay quy tắc nghiệp vụ.
3. Tạo component `tb-*` trong feature.

Không chắc → để trong feature. Chuyển lên shared khi feature thứ hai cần.

### 10.3. Cách mở rộng shared

- **PHẢI** input / variant / slot mới có giá trị mặc định giữ nguyên hành vi cũ. Không đổi tên, không xoá input đang dùng.
- **PHẢI** không thêm kiểu cột mang nghĩa nghiệp vụ vào `app-table`; ô đặc thù đi qua `type: 'custom'` + `customTemplateKey`.
- **PHẢI** mỗi thay đổi có spec cho nhánh mới và story cho variant mới; chạy `npm run test` toàn app (shared dùng ở mọi feature).
- **PHẢI** không dùng `::ng-deep`, `:host-context`, hay CSS ở cha nhắm vào class bên trong con. Cần đổi giao diện con → thêm input / variant / CSS custom property cho con.
- **PHẢI** slot dùng `ng-content select="[tên-slot]"`, tên slot dạng thuộc tính kebab-case: `[page-meta]`, `[drawer-actions]`.
- Shared cũ đang viết bằng `@Input()`: khi sửa giữ đúng kiểu đó trong file; shared mới viết bằng `input()`/`output()`.

### 10.4. Bảng (`app-table`)

- **PHẢI** khai báo cột bằng `TableConfig<TRow>` có kiểu dòng; đặt `rowKey`.
- **PHẢI** config bảng dựng trong hàm `build…TableConfig()` ở `*.vm.ts` hoặc hằng, không viết 80 dòng config trong class component.
- **PHẢI** ô có hơn một phần tử là component `*-cell` gắn qua `customTemplateKey`.
- **PHẢI** bảng có `filters`: không gọi `loadPage()` trong `ngOnInit` (filter tự phát lần đầu); bind cả `(search)` và `(resetFilter)`.
- **NÊN** cột phụ ẩn trên mobile; bảng dài dùng chế độ thẻ trên mobile khi `app-table` hỗ trợ.
- **PHẢI** màn danh sách (tiêu đề + bộ lọc + bảng) dùng `app-list-page` trong `shared/ui/patterns/list-page`, không tự ghép `app-page-shell` + `app-filter-panel` + `app-table`. Màn chỉ truyền dữ liệu, ô tuỳ biến (`ng-template appTableCell`) và các vùng `[page-actions]`, `[page-summary]`, `[list-empty]`. Cần thêm hành vi chung → thêm input / vùng cho `app-list-page`, không dựng khung riêng.
- **PHẢI** nút thao tác trên dòng khai báo bằng `TableConfig.rowActions` và xử lý ở output `rowAction`; không tự vẽ cột `actions`.
- **PHẢI** màn không dùng được `app-list-page` mà vẫn cần chip và bộ lọc thì dùng `app-list-toolbar`.

### 10.5. Bộ lọc (`app-filter-panel`)

- Mặc định: ngoài màn chỉ một ô tìm kiếm theo `primaryField`, lọc nâng cao trong drawer.
- Mockup hiện nhiều bộ lọc ngay trên màn (chip, toggle, checkbox) → dùng chế độ hiển thị inline của `app-filter-panel`, không tự dựng thanh lọc riêng.
- Tên trường lọc khớp đúng tham số BE nhận.

---

## 11. Style, token, responsive, a11y, i18n

### 11.1. Token

- **PHẢI** màu, khoảng cách, bo góc, bóng, cỡ chữ dùng `var(--app-*)`. Không mã màu thô, không `#000000`, không `px` tuỳ tiện cho khoảng cách.
- **PHẢI** thiếu token → thêm token vào `tokens.css` và `dark.css` (cả hai chủ đề), không hardcode.
- Canvas và chart lấy màu bằng `resolveThemeColor('--app-…')` và vẽ lại khi đổi chủ đề.
- Số liệu (giá, PnL, phần trăm, thời gian) dùng `font-variant-numeric: tabular-nums`.

### 11.2. Màu AI

- Mặc định không dùng tông tím kiểu "AI".
- Ngoại lệ duy nhất: hành động và nhãn AI dùng variant `ai` của `app-button`/`app-badge`/`app-alert` (token `--app-control-ai-*`). Không dùng tím ở chỗ khác.

### 11.3. Responsive

- **PHẢI** viết mobile-first: style gốc cho màn hẹp, mở rộng bằng `@media (min-width: …)`. Không thêm `max-width` media query mới.
- Mốc: 375px (mobile), 768px (tablet), 1280px (desktop, bắt đầu bố cục hai cột), 1440px (desktop rộng, mốc của mockup).
- Form một cột trên mobile, hai cột từ 640px; footer dialog xếp dọc ngược (`column-reverse`) trên mobile.
- Drawer full-width trên mobile.
- **PHẢI** không có cuộn ngang toàn trang ở 375px.

### 11.4. Bố cục màn hình

- **PHẢI** một trọng tâm chính trong khung nhìn đầu tiên; phần còn lại hạ xuống phụ hoặc nâng cao.
- **PHẢI** mỗi vùng tải dữ liệu có đủ ba trạng thái: đang tải (`app-loading-skeleton`/`app-skeleton-*`), rỗng (`app-empty-state`), lỗi (`app-error-state` có `errorMessage`).
- Skeleton giữ đúng kích thước vùng thật để trang không nhảy.

**Chuẩn màn danh sách** (mẫu: Trade Bot > Setup):

1. **PHẢI** đầu trang có tiêu đề, một dòng mô tả, nút chính ở góc phải. Màn mở từ menu không có breadcrumb; màn chi tiết giữ đường về màn cha, không có "Home".
2. **PHẢI** số liệu tổng dùng `app-stat-strip`, không thẻ rời, không viết thành câu.
3. **PHẢI** lọc theo trạng thái hoặc loại là chip, trường còn lại sau nút "Lọc"; màn chỉ có một ô tìm kiếm thì hiện luôn.
4. **PHẢI** nút trên dòng là icon có `ariaLabel` và chú thích, cột cuối; xoá luôn hỏi xác nhận; bấm nút không mở dòng.
5. **PHẢI** ngày giờ `dd/MM/yyyy HH:mm` qua `shared/utils/date-time.ts` (lịch sử chạy job thêm giây). Ngoại lệ: thời gian tương đối, nhật ký gọi AI, trục biểu đồ.
6. **PHẢI** đủ ba trạng thái tải, rỗng, lỗi.

### 11.5. A11y

- **PHẢI** nút chỉ có icon có `ariaLabel` (key i18n).
- **PHẢI** phần tử bấm được là `app-button` hoặc phần tử có `role` + `tabindex` + xử lý `Enter`/`Space`.
- **PHẢI** tab, danh sách chọn, menu dùng được bằng phím mũi tên; dialog giữ focus bên trong và trả focus khi đóng.
- **PHẢI** màu không phải cách duy nhất truyền ý nghĩa (lãi/lỗ có dấu `+`/`−` hoặc icon).
- Độ tương phản chữ đạt WCAG AA trên cả hai chủ đề.

### 11.6. i18n

- **PHẢI** mọi chữ hiển thị (kể cả `aria-label`, `title`, placeholder, toast, nhãn cột) qua key i18n.
- **PHẢI** file i18n có đủ `vi` và `en`, cùng bộ key; có spec kiểm.
- Component lá nhận key, dịch bằng pipe `translateContent` trong template. `*.vm.ts` trả key, không trả chữ đã dịch.

---

## 12. Thư viện bên thứ ba

### 12.1. Khi nào PHẢI bọc

| Thư viện | Bọc thành | Ở đâu |
|---|---|---|
| Có giao diện: `lightweight-charts`, `echarts`, CodeMirror, `@joint/core`, `bpmn-js` | Component `app-*` (hoặc component feature nếu chỉ một feature dùng) | `shared/ui/patterns/<tên>/` |
| Không giao diện: `@stomp/stompjs`, `keycloak-js` | Service có interface riêng | `core/integrations/<tên>/`, `core/auth` |
| Tiện ích: `luxon` | Hàm thuần | `shared/utils/date-time.ts` |
| PrimeNG, Angular CDK | Đã bọc trong `shared/ui` | Chỉ `shared/ui` import |

Feature, page, store **không** import thẳng các thư viện trên.

### 12.2. Cấu trúc một component bọc thư viện

```
shared/ui/patterns/price-chart/
├── price-chart.component.ts          # app-price-chart: input dữ liệu đã chuẩn hoá, output sự kiện
├── price-chart.component.html
├── price-chart.component.css
├── price-chart.models.ts             # kiểu của dự án: PriceBar, ChartMarker, ChartOverlay — không lộ kiểu thư viện
├── lightweight-chart.adapter.ts      # CHỈ file này import 'lightweight-charts'
├── lightweight-chart.adapter.spec.ts
├── price-chart.component.spec.ts
└── price-chart.stories.ts
```

### 12.3. Thiết kế

- Input/output dùng kiểu của dự án (`PriceBar`, `ChartMarker`), không dùng kiểu của thư viện (`CandlestickData`, `SeriesMarker`).
- Adapter là class thường (không `@Injectable`) do component tạo trong `afterNextRender` và huỷ trong `DestroyRef.onDestroy`.
- Adapter làm: tạo đối tượng thư viện, đổi kiểu, áp màu từ token, gắn/tháo listener, dịch sự kiện thư viện thành sự kiện của dự án.
- Adapter không làm: gọi API, giữ state nghiệp vụ, biết đến store.

```ts
// price-chart.component.ts
export class PriceChartComponent {
  readonly bars = input.required<readonly PriceBar[]>();
  readonly markers = input<readonly ChartMarker[]>([]);
  readonly barClick = output<PriceBar>();

  private readonly host = viewChild.required<ElementRef<HTMLElement>>('host');
  private adapter: LightweightChartAdapter | null = null;

  constructor() {
    afterNextRender(() => {
      this.adapter = new LightweightChartAdapter(this.host().nativeElement, {
        onBarClick: (bar) => this.barClick.emit(bar),
      });
    });
    effect(() => this.adapter?.setBars(this.bars()));
    effect(() => this.adapter?.setMarkers(this.markers()));
    inject(DestroyRef).onDestroy(() => this.adapter?.destroy());
  }
}
```

### 12.4. Realtime (STOMP)

```ts
// core/integrations/stomp/realtime-client.ts — interface của dự án
export interface RealtimeClient {
  readonly status: Signal<'connected' | 'connecting' | 'disconnected'>;
  watch<T>(topic: string): Observable<T>;
}
```

- `StompRealtimeClient` cài đặt interface trên, là chỗ duy nhất import `@stomp/stompjs`.
- Feature inject qua `InjectionToken<RealtimeClient>`; test thay bằng client giả.
- Một kết nối dùng chung toàn app; mỗi `watch` tự huỷ đăng ký khi unsubscribe.
- Feature tự quyết polling dự phòng dựa trên `status()`.

### 12.5. Test

- Adapter có spec với thư viện được mock ở ranh giới (kiểm đổi kiểu, kiểm huỷ listener).
- Component bọc có story cho các trạng thái: có dữ liệu, rỗng, đang tải, chủ đề tối.
- Component dùng component bọc thì test bằng input, không đụng thư viện.

### 12.6. Không làm

- Import thư viện ngoài trong page, store, component feature.
- Để kiểu của thư viện lọt ra input/output hay model.
- Đổi DOM do thư viện quản lý từ ngoài adapter.
- Thêm thư viện mới mà chưa ghi lý do trong PR và chưa kiểm kích thước bundle.

---

## 13. Test

### 13.1. Cần test gì

| Loại file | Test bằng | Phải kiểm |
|---|---|---|
| Mapper, `*.vm.ts`, util | Hàm thuần, không `TestBed` | Mọi nhánh, `null`, rỗng, biên |
| API service | `HttpTestingController` | URL, method, params, body; bóc envelope; lỗi đi lên nguyên vẹn |
| Store | `TestBed` + API giả | Trạng thái trước/sau mỗi action, lỗi, bấm hai lần |
| Component lá | `TestBed`, đặt input, bắt output | Hiển thị theo input, phát output đúng, trạng thái rỗng |
| Khung / page | `TestBed` + store giả | Ghép đúng con, gọi đúng action, ba trạng thái tải/rỗng/lỗi |
| Pipe | Hàm `transform` | Mọi nhánh |
| File i18n | Spec so key | `vi` và `en` cùng bộ key |
| Route | Spec route | Path, redirect, guard |

- **PHẢI** mỗi file ở bảng trên có `.spec.ts` cạnh nó. `npm run test` 100% pass.
- **PHẢI** test không gọi mạng thật, không phụ thuộc giờ hệ thống (giả lập thời gian).
- **NÊN** test component lá không mock store (nó không có store).
- **NÊN** dữ liệu test lấy từ `features/<x>/testing/*.fixtures.ts`, không chép JSON dài vào từng spec.

### 13.2. Story

- **PHẢI** component (shared hoặc feature) có từ 3 trạng thái hiển thị trở lên có `*.stories.ts`, mỗi trạng thái một story.
- **PHẢI** mọi variant mới của `app-*` có story.
- Story dùng dữ liệu fixture, không gọi API.

### 13.3. E2E (Playwright)

- **PHẢI** mỗi luồng UI có E2E trong `e2e/`, chạy Chromium thật với Keycloak. Tài khoản test lấy từ biến trong `.env.example`, giá trị thật ở `.env` cục bộ.
- **PHẢI** kiểm ở 375px và 1440px.
- **PHẢI** chọn phần tử bằng role + tên (`getByRole('button', { name: … })`) hoặc `data-testid`; không chọn bằng class CSS.
- `data-testid` đặt dạng `<feature>-<vùng>-<phần tử>`: `tb-run-header-rerun`.
- **PHẢI** tắt dev server sau khi chạy test xong.

### 13.4. Lint và kiểm kiểu

- **PHẢI** `npm run lint` và `npm run typecheck` sạch trước khi xong việc.
- **PHẢI** không làm yếu rule lint; không `eslint-disable` cả file hay hàng loạt. Tắt từng dòng phải kèm lý do.
- **PHẢI** FE không gọi `ai-agent-excute-service` trực tiếp; mọi lời gọi AI qua `ai-agent-mcrs`.

---

## 14. Ví dụ một feature hoàn chỉnh

Màn "Báo cáo lần chạy" của tradebot: header (tiêu đề, trạng thái, meta, nút chạy lại), dải 4 thẻ số liệu, bảng lệnh có ô PnL hai dòng.

### 14.1. Cây thư mục

```
features/tradebot/
├── tradebot.module.ts
├── tradebot.routes.ts
├── tradebot.constants.ts
├── api/run-api.service.ts
├── models/
│   ├── run.dto.ts
│   ├── run.model.ts
│   ├── run-status.ts
│   └── run.mapper.ts
├── components/run/
│   ├── run-status-badge/          # lá
│   └── run-metric-strip/          # lá
├── pages/run-report/
│   ├── run-report.page.*          # page
│   ├── run-report.store.ts        # store chỉ màn này dùng (đặt cạnh page)
│   ├── run-report.vm.ts
│   ├── panels/run-report-header/  # khung
│   ├── panels/run-trade-table/    # khung
│   └── cells/trade-pnl-cell/      # ô bảng
└── testing/run.fixtures.ts
```

Store chỉ một màn dùng được đặt cạnh page; store dùng ở nhiều màn đặt trong `stores/`.

### 14.2. DTO, model, mapper

```ts
// models/run.dto.ts
export interface RunDto {
  id: string;
  name: string;
  status: RunStatus;
  startedAt: string | null;
  finishedAt: string | null;
  metrics: RunMetricsDto | null;
}

export interface RunMetricsDto {
  netPnl: number;
  winRate: number;
  maxDrawdown: number;
  tradeCount: number;
}

// models/run.model.ts
export interface Run {
  readonly id: string;
  readonly name: string;
  readonly status: RunStatus;
  readonly startedAt: Date | null;
  readonly finishedAt: Date | null;
  readonly metrics: RunMetrics | null;
}

// models/run.mapper.ts
export function toRun(dto: RunDto): Run {
  return {
    id: dto.id,
    name: dto.name,
    status: dto.status,
    startedAt: toDateOrNull(dto.startedAt),
    finishedAt: toDateOrNull(dto.finishedAt),
    metrics: dto.metrics,
  };
}
```

### 14.3. API service

```ts
@Injectable({ providedIn: 'root' })
export class RunApiService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = `${environment.apiUrl.tradeBotUrl}/runs`;

  getRun(runId: string): Observable<Run> {
    return this.http
      .get<BaseResponse<RunDto>>(`${this.baseUrl}/${runId}`)
      .pipe(map(unwrapData), map(toRun));
  }

  rerun(runId: string): Observable<Run> {
    return this.http
      .post<BaseResponse<RunDto>>(`${this.baseUrl}/${runId}/rerun`, {})
      .pipe(map(unwrapData), map(toRun));
  }
}
```

### 14.4. View-model

```ts
// pages/run-report/run-report.vm.ts
export interface RunHeaderVm {
  readonly title: string;
  readonly status: RunStatus;
  readonly durationLabel: string | null;
  readonly canRerun: boolean;
}

export function toRunHeaderVm(run: Run): RunHeaderVm {
  return {
    title: run.name,
    status: run.status,
    durationLabel: formatDuration(run.startedAt, run.finishedAt),
    canRerun: isTerminalStatus(run.status),
  };
}

export function toRunMetricItems(metrics: RunMetrics | null): readonly MetricItem[] {
  if (!metrics) {
    return [];
  }
  return [
    { label: 'tradebot.run.metric.netPnl', value: formatSigned(metrics.netPnl), tone: toneOf(metrics.netPnl) },
    { label: 'tradebot.run.metric.winRate', value: formatPercent(metrics.winRate), tone: 'neutral' },
    { label: 'tradebot.run.metric.maxDrawdown', value: formatPercent(metrics.maxDrawdown), tone: 'danger' },
    { label: 'tradebot.run.metric.tradeCount', value: formatNumber(metrics.tradeCount), tone: 'neutral' },
  ];
}
```

### 14.5. Page

```ts
@Component({
  selector: 'tb-run-report-page',
  standalone: false,
  templateUrl: './run-report.page.html',
  styleUrl: './run-report.page.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [RunReportStore],
})
export class RunReportPage {
  private readonly route = inject(ActivatedRoute);
  protected readonly store = inject(RunReportStore);

  protected readonly runId = toSignal(this.route.paramMap.pipe(map((params) => params.get('runId') ?? '')), {
    initialValue: '',
  });

  constructor() {
    effect(() => {
      const runId = this.runId();
      if (runId) {
        untracked(() => this.store.loadRun(runId));
      }
    });
  }

  onRerun(): void {
    this.store.rerun();
  }
}
```

```html
<!-- run-report.page.html -->
<app-page-shell>
  @if (store.error(); as error) {
    <app-error-state [message]="error" (retry)="store.loadRun(runId())" />
  } @else if (store.run(); as run) {
    <tb-run-report-header [run]="run" [busy]="store.isRerunning()" (rerun)="onRerun()" />
    <tb-run-trade-table [runId]="run.id" />
  } @else {
    <app-loading-skeleton />
  }
</app-page-shell>
```

### 14.6. Khung và lá

```ts
// panels/run-report-header/run-report-header.component.ts — khung
export class RunReportHeaderComponent {
  readonly run = input.required<Run>();
  readonly busy = input(false);
  readonly rerun = output<void>();

  protected readonly vm = computed(() => toRunHeaderVm(this.run()));
  protected readonly metrics = computed(() => toRunMetricItems(this.run().metrics));
}
```

```html
<!-- run-report-header.component.html -->
<app-page-header [title]="vm().title">
  <tb-run-status-badge page-meta [status]="vm().status" />
  @if (vm().durationLabel; as duration) {
    <span page-meta class="run-header__duration">{{ duration }}</span>
  }
  <app-button
    page-header-extra
    variant="primary"
    label="tradebot.runReport.header.rerun"
    [disabled]="!vm().canRerun || busy()"
    (buttonClick)="rerun.emit()"
  />
</app-page-header>
<tb-run-metric-strip [items]="metrics()" />
```

```ts
// components/run/run-status-badge/run-status-badge.component.ts — lá
@Component({
  selector: 'tb-run-status-badge',
  standalone: false,
  template: `<app-badge [label]="badge().label | translateContent" [variant]="badge().variant" />`,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RunStatusBadgeComponent {
  readonly status = input.required<RunStatus>();
  protected readonly badge = computed(() => RUN_STATUS_BADGE[this.status()]);
}
```

Khung ở ví dụ nhận `run` qua input vì page đã có sẵn; khung cần dữ liệu riêng (bảng lệnh có phân trang) thì inject store của màn.

### 14.7. Spec

```ts
// run-report.vm.spec.ts
describe('toRunHeaderVm', () => {
  it('cho chạy lại khi run đã kết thúc', () => {
    expect(toRunHeaderVm(aRun({ status: 'FAILED' })).canRerun).toBe(true);
  });

  it('không cho chạy lại khi run đang chạy', () => {
    expect(toRunHeaderVm(aRun({ status: 'RUNNING' })).canRerun).toBe(false);
  });
});

// run-status-badge.component.spec.ts
it('hiện nhãn và màu theo trạng thái', () => {
  fixture.componentRef.setInput('status', 'FAILED');
  fixture.detectChanges();
  expect(badge().variant).toBe('danger');
});
```

**Sai:** một `run-report.component.html` 400 dòng tự vẽ header, thẻ số liệu, bảng, gọi `HttpClient` trong page và dùng `Record<string, any>` cho run.

---

## 15. Hiện trạng code và cách sửa dần

Code hiện có lệch rule ở các điểm sau. Không bắt sửa hết một lần; **file nào đụng tới thì sửa phần lệch trong file đó**. Code mới phải theo rule.

| Hiện trạng | Ví dụ | Hướng sửa |
|---|---|---|
| Component dùng `@Input`/`@Output` decorator | Đa số `features/**`, toàn bộ `shared/ui` | File mới dùng `input()`/`output()`; shared cũ giữ kiểu cũ khi sửa nhỏ |
| Thiếu OnPush | Khoảng một nửa component feature | Thêm khi sửa component |
| Store để signal ghi được ở public | `quant-backtest-state.service.ts` | `private` + `computed`/`asReadonly()` |
| Dựng `HttpParams` bằng chuỗi `if` | `quant-backtest-api.service.ts` | Tạo `toHttpParams` ở `core/http`, thay dần |
| Mỗi feature tự bóc `errorMessage` | `koc-campaign-list.component.ts`, `candle-data-api.service.ts` | Tạo `extractErrorMessage`, `unwrapData` ở `core/http` |
| Import thẳng thư viện chart trong component feature | `candle-chart.component.ts`, `equity-chart.component.ts` | Bọc thành `app-*` theo mục 12 khi làm chart tradebot |
| Feature import thẳng, không nạp lười | `app-feature.module.ts` | Feature mới dùng `loadChildren` |
| Bộ lọc dạng `Record<string, unknown>` | `quant-backtest-state.service.ts` | Interface tiêu chí lọc riêng |
| CSS desktop-first (`max-width`) | `table.css`, `drawer.component.css`, `page-header.component.css`, `filter-panel.component.css` | Đổi sang `min-width` khi sửa file |
| Thiếu `eslint.config.mjs` và thư mục `.storybook` trong repo | `npm run lint`, `npm run storybook` trỏ tới nhưng file không có | Bổ sung cấu hình trước khi bắt buộc lint/story ở CI; tới lúc đó ranh giới import kiểm bằng review |

---

## 16. Checklist review

**Cấu trúc**
- [ ] File mới nằm đúng thư mục (mục 2.2); component dùng một màn ở `pages/<màn>`, dùng nhiều màn ở `components/<nhóm>`.
- [ ] Không import ngược chiều (mục 2.3); không import nội bộ feature khác; `shared` không import `features`.
- [ ] Feature mới đăng ký đủ module, route, i18n, spec route và i18n (mục 2.6).

**Component**
- [ ] Mỗi vùng có tiêu đề riêng trên mockup là một component; không file nào vượt giới hạn mục 3.
- [ ] Component lá không inject store, API, Router; chỉ page đọc route và điều hướng.
- [ ] Không component chỉ chuyển tiếp (mục 3).
- [ ] `standalone: false`, OnPush, `input()`/`output()`, `inject()` cho file mới.

**Tên**
- [ ] Hậu tố file/class, tiền tố selector đúng mục 4; output không có `on`; không tên cấm ở 5.4.
- [ ] Trạng thái là union literal; bảng nhãn/màu dùng `Record<Union, …>`.

**Dữ liệu và state**
- [ ] DTO khai báo rõ; mapper viết tay; không `any`, không `Record<string, any>` cho dữ liệu biết trước, không `!`.
- [ ] Store giữ state `private`, công khai qua `computed`; store của màn cung cấp ở page.
- [ ] Không `effect` set signal; không gọi method tính toán trong template; `@for` có `track` theo khoá.
- [ ] Mọi `subscribe` có `takeUntilDestroyed`; không subscribe lồng.

**Lỗi**
- [ ] API service không `catchError`; store ghi lỗi vào state; page hiện `app-error-state` hoặc toast với `errorMessage` của BE.
- [ ] Không dữ liệu giả khi lỗi; lỗi nghiệp vụ xử lý theo `errorCode`.

**Shared và thư viện**
- [ ] Chỉ dùng `app-*`; không `primeng/*`, không thẻ thô, không `::ng-deep`/`:host-context`.
- [ ] Mở rộng shared có mặc định giữ hành vi cũ, có spec và story; không thêm kiểu cột nghiệp vụ vào `app-table`.
- [ ] Thư viện ngoài chỉ import trong adapter; kiểu thư viện không lọt ra ngoài.

**Giao diện**
- [ ] Màu, khoảng cách qua token; tím chỉ ở variant `ai`; CSS mobile-first; không cuộn ngang ở 375px.
- [ ] Đủ loading/empty/error; một trọng tâm chính trong khung nhìn đầu.
- [ ] Chữ qua i18n `vi` + `en`; nút icon có `ariaLabel`; dùng được bằng bàn phím.
- [ ] Đúng chuẩn màn danh sách (mục 11.4); `theme/ui-consistency.spec.ts` xanh, không thêm vào `ALLOW`.

**Test**
- [ ] Có `.spec.ts` cho mọi file ở bảng 13.1; story khi ≥ 3 trạng thái; E2E ở 375px và 1440px.
- [ ] `npm run test`, `npm run lint`, `npm run typecheck` pass; dev server đã tắt.
