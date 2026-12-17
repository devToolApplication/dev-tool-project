# Trade Bot chọn thay vì gõ tay (đợt 1) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Thay các ô gõ tay có tập giá trị cố định (ngày tải lại, khung thời gian, coin, tag, mã coin khi thêm) bằng ô chọn, kèm một endpoint BE chỉ đọc trả danh sách mã có thể thêm.

**Architecture:** BE thêm một service đọc `MarketDataProvider.findExchangeSymbols()` (adapter Binance đã cache theo TTL) và loại các mã đã có trong instruments; controller admin mới trả danh sách. FE thay từng hộp thoại bằng component `app-*` có sẵn (`date-picker`, `select-multi`, `input-multi`, `auto-complete`), giữ nguyên hợp đồng dữ liệu gửi lên BE.

**Tech Stack:** Java 21 / Spring Boot (trade-bot-mcrs, JUnit + MockMvc), Angular 21 (signals, module-based `TradeBotModule`), vitest, Playwright.

**Spec:** `docs/superpowers/specs/2026-12-14-tradebot-chon-thay-vi-nhap-design.md`

## Global Constraints

- BE theo `docs/standards/rules/be-code-structure-rules.md` và `services/trade-bot-mcrs/AGENTS.md`: method ≤ 40 dòng, class ≤ 400 dòng, ≤ 4 tham số, ≤ 7 dependency; comment tiếng Việt có dấu; log tiếng Anh `EVENT key=value`; UTF-8 không BOM; controller không try/catch; DTO là `record`, mapping viết tay.
- Controller mới có test 401, 403, 2xx (`docs/standards/rules/be-keycloak-authorization-rules.md`).
- FE theo `docs/standards/rules/fe-code-structure-rules.md`: chỉ dùng `app-*` trong `src/app/shared/ui/`, không import `primeng/*`, không `::ng-deep`; Signals và `@if`/`@for (track ...)`; token `var(--app-*)`; mobile-first; i18n đủ `vi` và `en` trong `src/app/core/i18n/features/trade-bot.i18n.json`.
- No-Fallback: danh sách không tải được thì hiện lỗi và cho thử lại; không quay về ô gõ tay, không dữ liệu giả.
- `mvn test` và `npm test` phải pass 100%; có Playwright e2e (chạy trên dữ liệu mock tích hợp với cờ `dangerously-skip-permissions`, như `e2e/trade-bot-p5.spec.ts`).
- Hợp đồng gửi lên BE giữ nguyên: resync `from=YYYY-MM-DD` (UTC), universe là mã ngắn (`BTCUSDT`), timeframes là `M15|H1|H4|D1`, tags là `string[]`, thêm coin gửi `{source:'BINANCE_UM', symbol}`.
- Quy tắc nhánh: hỏi người dùng trước khi tạo nhánh; commit kèm trailer `Co-Authored-By` và `Claude-Session` của phiên.

## Rulings so với spec

- Spec ghi nguồn danh sách là `ExchangeInfoRefresher`. Đã kiểm tra: lớp đó chỉ cập nhật các coin đang bật, không lưu danh sách đầy đủ. Nguồn đúng là `MarketDataProvider.findExchangeSymbols()`; adapter `BinanceKlineProvider` đã cache theo `exchangeInfoTtl`, nên không cần thêm cache.
- Chỉ trả mã hợp lệ để thêm: `perpetual == true`, `onboardDate != null`, `status.isTradable()`; đúng điều kiện `InstrumentCommandService.create` chấp nhận (lệnh thêm coin sẽ ném `ExternalServiceException` cho mã vi phạm).
- Giá trị ô chọn coin của hộp thoại Khám phá ý tưởng là mã ngắn, giữ nguyên hợp đồng hiện tại với `ai-agent-mcrs`.

## Review Focus

1. Mã đã thêm (kể cả coin đang tắt) không được xuất hiện lại trong danh sách thêm coin. Test ở Task 1.
2. Tiền tố `q` viết thường hoặc có khoảng trắng vẫn khớp (`btc ` → `BTCUSDT`). Test ở Task 1.
3. Ngày tải lại chọn theo giờ địa phương không được lệch sang ngày trước/sau khi gửi `YYYY-MM-DD` (UTC+7 chọn 01/03 phải gửi `2026-03-01`). Test ở Task 4.
4. Danh sách mã tải lỗi: nút Thêm bị khoá, hiện lỗi kèm thử lại, không cho gõ mã tự do để gửi. Test ở Task 3.
5. Danh sách coin cho Khám phá ý tưởng rỗng (chưa có coin nào): ô chọn hiện trạng thái rỗng, vẫn gửi được `universe: []` (nghĩa là tất cả). Test ở Task 6.

---

### Task 1: BE endpoint danh sách mã có thể thêm

Package: `com.lamld.tradebotmcrs.modules.marketdata` (`api`, `api.response`, `application`, `infrastructure.persistence`).

**Files:**
- Create: `modules/marketdata/application/SymbolQueryService.java`
- Create: `modules/marketdata/api/response/AvailableSymbolResponse.java`
- Modify: `modules/marketdata/api/InstrumentAdminController.java` (đã 124 dòng, thêm một handler)
- Modify: `modules/marketdata/infrastructure/persistence/InstrumentRepository.java` (thêm `List<InstrumentEntity> findBySource(MarketSource source)`)
- Test: `src/test/java/.../marketdata/application/SymbolQueryServiceTest.java`, `.../marketdata/api/InstrumentAdminControllerTest.java`

**Interfaces:**
- Produces: `GET /v1/admin/instruments/symbols?source=BINANCE_UM&q=<tiền tố>&limit=<1..100, mặc định 50>` trả `ApiResponse<List<AvailableSymbolResponse>>`; `record AvailableSymbolResponse(String symbol)`; quyền `Permissions.ADMIN`.
- Produces: `SymbolQueryService#findAvailable(MarketSource source, String prefix, int limit): List<String>` (sắp xếp theo thứ tự chữ cái, đã chuẩn hoá `q` bằng trim + upper-case).

- [ ] **Step 1: Viết test service thất bại** trong `SymbolQueryServiceTest` (mock `MarketDataProvider` và `InstrumentRepository`): `loaiMaDaThem`, `chiTraMaPerpetualDangGiaoDich` (thêm một mã `PENDING_TRADING` và một mã không perpetual, kỳ vọng không có), `locTheoTienToKhongPhanBietHoaThuongVaKhoangTrang` (`" btc "` → chỉ mã bắt đầu bằng `BTC`), `ganGioiHanSoDong` (limit 2 trên 5 mã), `nemValidationKhiSourceKhongHoTro` nếu source không phải `BINANCE_UM`.
- [ ] **Step 2: Chạy** `cd services/trade-bot-mcrs && mvn -q test -Dtest=SymbolQueryServiceTest` — Expected: FAIL (lớp chưa tồn tại).
- [ ] **Step 3: Cài `SymbolQueryService`** (`@Service`, inject `MarketDataProvider`, `InstrumentRepository`); lấy id đã có bằng `findBySource(source)` rồi map sang `symbol`; lọc, sắp xếp, cắt `limit`. Thêm `findBySource` vào repository.
- [ ] **Step 4: Chạy lại test service** — Expected: PASS.
- [ ] **Step 5: Viết test controller thất bại** trong `InstrumentAdminControllerTest`: `symbols_401KhiKhongToken`, `symbols_403VoiRoleViewer`, `symbols_200VoiRoleAdminTraDanhSach` (kiểm `$.data[0].symbol`), `symbols_400KhiLimitNgoaiKhoang` (0 và 101). Theo cách test hiện có của file (JWT giả với role).
- [ ] **Step 6: Chạy** `mvn -q test -Dtest=InstrumentAdminControllerTest` — Expected: FAIL (404 do handler chưa có).
- [ ] **Step 7: Thêm handler** `@GetMapping("/instruments/symbols") @PreAuthorize(Permissions.ADMIN)` với `@RequestParam source` (mặc định `BINANCE_UM`, parse bằng `MarketSource.parse`), `q` (tuỳ chọn), `limit` (`@Min(1) @Max(100)`, mặc định 50); map sang `AvailableSymbolResponse` bằng `from(String)`.
- [ ] **Step 8: Chạy toàn bộ** `mvn test` — Expected: BUILD SUCCESS, 0 failures.
- [ ] **Step 9: Commit** (`git add` đúng các file trên; thông điệp `feat(trade-bot): endpoint danh sách mã có thể thêm`).

### Task 2: FE API và model cho danh sách mã và danh sách coin

Package FE: `features/trade-bot/api`, `features/trade-bot/models/instrument`.

**Files:**
- Modify: `api/instruments-api.service.ts`, `models/instrument/instrument.model.ts`
- Test: `api/instruments-api.service.spec.ts` (tạo mới nếu chưa có; dùng `HttpTestingController` như các spec api khác trong thư mục)

**Interfaces:**
- Produces: `InstrumentsApiService#searchSymbols(prefix: string, limit?: number): Observable<string[]>` gọi `GET {adminBase()}/symbols` với params `source=BINANCE_UM`, `q`, `limit` (mặc định 50), trả mảng `symbol` đã unwrap.
- Produces: `InstrumentsApiService#listSymbols(): Observable<string[]>` trả các `symbol` của coin hiện có (dùng `GET base()` với `size=100`, như `getStats`).

- [ ] **Step 1: Viết test thất bại**: `searchSymbols gửi đúng tham số và unwrap data`, `searchSymbols bỏ qua q rỗng`, `listSymbols trả danh sách mã ngắn`.
- [ ] **Step 2: Chạy** `cd web/dev-tool-web && npx ng test --include='**/instruments-api.service.spec.ts' --watch=false` — Expected: FAIL.
- [ ] **Step 3: Cài hai method** trong `InstrumentsApiService`, dùng `unwrapData` và `toHttpParams` như các method hiện có.
- [ ] **Step 4: Chạy lại** — Expected: PASS.
- [ ] **Step 5: Commit** (`feat(trade-bot): api danh sách mã cho ô chọn`).

### Task 3: Hộp thoại Thêm coin chọn từ danh sách

Package FE: `features/trade-bot/pages/instruments/dialogs`, `stores`.

**Files:**
- Modify: `pages/instruments/dialogs/add-instrument.dialog.ts`, `pages/instruments/instruments.vm.ts`, `stores/instruments.store.ts`, `pages/instruments/instruments.page.ts` (truyền options và sự kiện tìm), `src/app/core/i18n/features/trade-bot.i18n.json`
- Test: `pages/instruments/dialogs/add-instrument.dialog.spec.ts`, `stores/instruments.store.spec.ts`

**Interfaces:**
- Consumes: `InstrumentsApiService#searchSymbols` (Task 2).
- Produces: `InstrumentsStore#symbolOptions: Signal<readonly string[]>`, `symbolsLoading`, `symbolsError: Signal<string | null>`, `searchSymbols(prefix: string): void` (debounce 250 ms, huỷ yêu cầu cũ bằng `switchMap`).
- Produces: `AddInstrumentDialog` thêm input `options = input<readonly string[]>([])`, `loading = input(false)`, `loadError = input<string | null>(null)`, output `search = output<string>()`, `retry = output<void>()`; `confirm` vẫn phát mã in hoa.

- [ ] **Step 1: Viết test thất bại**:
  - store: `searchSymbols debounce và chỉ lấy kết quả của lần gõ cuối`; `lỗi tải đặt symbolsError và để options rỗng`.
  - dialog: `nút Thêm khoá khi giá trị gõ không nằm trong options`; `chọn một mã trong options mở khoá nút và phát confirm đúng mã`; `loadError hiện trạng thái lỗi với nút thử lại và khoá nút Thêm` (Review Focus 4).
- [ ] **Step 2: Chạy** `npx ng test --include='**/add-instrument.dialog.spec.ts' --include='**/instruments.store.spec.ts' --watch=false` — Expected: FAIL.
- [ ] **Step 3: Cài** store (signals + `Subject` debounce), dialog dùng `<app-auto-complete>` với `[options]` dựng từ `options()` thành `SelectOption`; `canSubmit = options().includes(symbol().trim().toUpperCase())`. Bỏ `SYMBOL_PATTERN` khỏi dialog nếu không còn dùng, giữ `validateSymbol` chỉ khi còn nơi khác dùng. Mở hộp thoại thì gọi `searchSymbols('')`.
- [ ] **Step 4: Thêm khoá i18n `vi` và `en`** (`tradeBot.instruments.symbolPick`, `symbolsLoadFailed`, `symbolsEmpty`) và nối vào `instruments.page.ts`.
- [ ] **Step 5: Chạy** hai spec trên — Expected: PASS; sau đó `npx ng test --watch=false` toàn bộ — Expected: 0 failed.
- [ ] **Step 6: Commit** (`feat(trade-bot): thêm coin chọn từ danh sách mã Binance`).

### Task 4: Hộp thoại Tải lại từ… dùng bộ chọn ngày

Package FE: `features/trade-bot/pages/instruments/dialogs`.

**Files:**
- Modify: `pages/instruments/dialogs/resync.dialog.ts`, `pages/instruments/instruments.vm.ts`, `trade-bot.i18n.json`
- Test: `pages/instruments/dialogs/resync.dialog.spec.ts`, `pages/instruments/instruments.vm.spec.ts`

**Interfaces:**
- Produces: `toResyncDate(d: Date): string` trong `instruments.vm.ts`, trả `YYYY-MM-DD` từ năm/tháng/ngày địa phương của `d` (không dùng `toISOString`, để không lệch múi giờ).
- Produces: `RESYNC_PRESETS: readonly { key: string; months: number }[]` = 1, 3, 12 tháng; `presetDate(months: number, now: Date): Date`.
- `validateResyncFrom(raw: string, ...)` thay bằng `validateResyncDate(d: Date | null, now?: number): string | null` (null → `tradeBot.instruments.fromRequired`, tương lai → `fromFuture`).
- `ResyncDialog.confirm` vẫn phát `{ id: string; from: string }`.

- [ ] **Step 1: Viết test thất bại**: vm `toResyncDate dùng ngày địa phương` (đặt `TZ=Asia/Ho_Chi_Minh`, `new Date(2026, 2, 1, 0, 30)` → `2026-03-01`; Review Focus 3), `presetDate trừ đúng số tháng`, `validateResyncDate chặn null và ngày tương lai`; dialog `render date-picker và không còn ô gõ ngày`, `bấm nút nhanh 3 tháng chọn đúng ngày`, `submit phát from đúng định dạng`.
- [ ] **Step 2: Chạy** `npx ng test --include='**/resync.dialog.spec.ts' --include='**/instruments.vm.spec.ts' --watch=false` — Expected: FAIL.
- [ ] **Step 3: Cài** dialog bằng `<app-date-picker>` (`selectionMode="single"`, `dateFormat="dd/mm/yy"`) cộng hàng nút nhanh (`app-button` size sm, `@for ... track p.key`); giữ `linkedSignal` đặt lại mỗi lần mở. Không cho chọn ngày tương lai (kiểm bằng validate; hiện lỗi dưới ô).
- [ ] **Step 4: i18n** `vi`/`en`: `tradeBot.instruments.fromRequired`, `preset1m`, `preset3m`, `preset1y`; bỏ khoá chỉ còn dùng cho định dạng gõ tay (`fromInvalid`) nếu không còn tham chiếu (kiểm bằng grep).
- [ ] **Step 5: Chạy** hai spec rồi toàn bộ `npx ng test --watch=false` — Expected: 0 failed.
- [ ] **Step 6: Commit** (`feat(trade-bot): tải lại dữ liệu chọn ngày bằng date-picker`).

### Task 5: Hộp thoại Sửa phí dùng chip cho tag

Package FE: `features/trade-bot/pages/instruments/dialogs`.

**Files:**
- Modify: `pages/instruments/dialogs/edit-fees.dialog.ts`, `pages/instruments/instruments.page.ts` (truyền gợi ý tag)
- Test: `pages/instruments/dialogs/edit-fees.dialog.spec.ts`

**Interfaces:**
- Produces: `EditFeesDialog` thêm input `tagOptions = input<readonly string[]>([])`; `tags` đổi từ `string` sang `string[]` (`linkedSignal` nạp từ `instrument.tags`); `confirm` vẫn phát `fees.tags: string[]`.
- `InstrumentsPage` tính `tagOptions` = tập tag không trùng từ `store.rows()` (computed).

- [ ] **Step 1: Viết test thất bại**: `nạp sẵn tag hiện có thành chip`, `thêm tag mới bằng Enter được đưa vào confirm`, `không gửi tag trùng hoặc rỗng`, `gợi ý lấy từ tag của các coin khác`.
- [ ] **Step 2: Chạy** `npx ng test --include='**/edit-fees.dialog.spec.ts' --watch=false` — Expected: FAIL.
- [ ] **Step 3: Cài** bằng `<app-input-multi>` với `[options]` từ `tagOptions()`; chuẩn hoá chuỗi (trim, bỏ rỗng, bỏ trùng) khi emit.
- [ ] **Step 4: Chạy** spec rồi toàn bộ — Expected: 0 failed.
- [ ] **Step 5: Commit** (`feat(trade-bot): sửa phí nhập tag bằng chip`).

### Task 6: Hộp thoại Khám phá ý tưởng chọn coin và khung thời gian

Package FE: `features/trade-bot/components/ai-job`.

**Files:**
- Modify: `components/ai-job/explore-idea-dialog/explore-idea-dialog.component.ts`, `components/ai-job/explore-idea.component.ts` (nạp danh sách coin), `trade-bot.i18n.json`
- Test: `explore-idea-dialog.component.spec.ts`, `explore-idea.component.spec.ts`

**Interfaces:**
- Consumes: `InstrumentsApiService#listSymbols` (Task 2).
- Produces: `ExploreIdeaDialogComponent` thêm input `symbolOptions = input<readonly string[]>([])`, `symbolsLoading = input(false)`; `universe` và `timeframe` đổi thành `signal<string[]>([])`; `submitted` vẫn phát `ExploreIdeaRequest { idea; budget; universe: string[]; timeframes: string[] }` (rỗng nghĩa là tất cả).
- Khung thời gian lấy từ `CHART_TFS` (`features/trade-bot/models/chart/chart.model.ts`).

- [ ] **Step 1: Viết test thất bại**: dialog `khung thời gian có đúng 4 lựa chọn M15 H1 H4 D1`, `chọn coin và timeframe được đưa vào submitted`, `để trống gửi mảng rỗng` và `symbolOptions rỗng vẫn gửi được` (Review Focus 5), `không còn ô input-text cho universe/timeframe`; host `nạp danh sách coin một lần khi mở và truyền xuống`.
- [ ] **Step 2: Chạy** `npx ng test --include='**/explore-idea*.spec.ts' --watch=false` — Expected: FAIL.
- [ ] **Step 3: Cài** hai `<app-select-multi>` (`enableFilter` cho coin, `display="chip"`), bỏ hàm `list(text)`; host gọi `listSymbols()` khi hộp thoại mở, lỗi hiện qua trạng thái lỗi chung, không giả danh sách.
- [ ] **Step 4: i18n** thay `universePlaceholder`/`timeframePlaceholder` bằng chữ gợi ý "Tất cả" (`vi`/`en`); xoá khoá thừa nếu không còn tham chiếu.
- [ ] **Step 5: Chạy** spec rồi toàn bộ `npx ng test --watch=false` — Expected: 0 failed.
- [ ] **Step 6: Commit** (`feat(trade-bot): khám phá ý tưởng chọn coin và khung thời gian`).

### Task 7: Mock, e2e và kiểm tra cuối

**Files:**
- Modify: `web/dev-tool-web/src/app/features/trade-bot/testing/mock-p5.ts` (thêm handler `GET /instruments/symbols` trên dữ liệu mock; cùng cách các handler `instruments` hiện có)
- Create: `web/dev-tool-web/e2e/trade-bot-pick-inputs.spec.ts`

- [ ] **Step 1: Thêm handler mock** trả vài mã (ví dụ `ETHUSDT`, `SOLUSDT`, `BNBUSDT`) không trùng coin seed; cập nhật `mock-db.spec.ts` nếu có kiểm tra số route.
- [ ] **Step 2: Viết e2e** (dùng `BYPASS`, viewport 1440 và 375, theme light và dark như `trade-bot-p5.spec.ts`): mở `/trade-bot/instruments`; (a) "Thêm coin" → chọn `SOLUSDT` từ gợi ý → nút Thêm bật, coin xuất hiện trong bảng; (b) "Tải lại từ…" → bấm nút nhanh 1 tháng → xác nhận được, không có ô gõ ngày; (c) "Sửa phí" → thêm tag bằng Enter thành chip; (d) không có cuộn ngang ở cả hai viewport.
- [ ] **Step 3: Chạy** `npx playwright test e2e/trade-bot-pick-inputs.spec.ts --trace off` — Expected: tất cả pass. Nếu môi trường không chạy được Chromium thật với Keycloak, ghi rõ điều đó trong báo cáo, không bỏ qua im lặng.
- [ ] **Step 4: Chạy kiểm tra cuối**: `cd web/dev-tool-web && npx ng test --watch=false && npx tsc --noEmit -p tsconfig.app.json` và `cd services/trade-bot-mcrs && mvn test` — Expected: không test nào fail, tsc không lỗi.
- [ ] **Step 5: Smoke trên môi trường** sau khi người dùng đồng ý push và build: mở trang Coin và dữ liệu, kiểm tra từng hộp thoại.
- [ ] **Step 6: Commit** (`test(trade-bot): e2e các ô chọn thay cho ô gõ tay`).

## Đối chiếu checklist review

Trước khi gọi plan hoàn tất, đối chiếu từng mục tại mục 12 của `docs/standards/rules/fe-code-structure-rules.md` (FE) và checklist cuối của `docs/standards/rules/be-code-structure-rules.md` (BE); ghi kết quả từng mục vào báo cáo cuối của đợt.
