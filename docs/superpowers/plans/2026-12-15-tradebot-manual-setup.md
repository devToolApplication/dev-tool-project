# Tạo setup thủ công trên giao diện Trade Bot — Plan triển khai

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Thêm trang "Tạo setup thủ công" (`setups/new`) cho phép dựng đủ một setup (chung, cây điều kiện, vào/thoát lệnh), kiểm tra, xem trước và lưu nháp mà không cần AI.

**Architecture:** Một đối tượng nháp có kiểu (`SetupDraft`) là nguồn sự thật duy nhất; form, cây điều kiện (sơ đồ hoặc danh sách) và tab JSON đều chỉnh đối tượng này qua store của trang. Form tham số sinh từ catalog backend (JSON Schema của bộ đánh giá, `exit-types`). Sơ đồ vẽ bằng `ngx-vflow` bọc trong một component `app-*` có adapter riêng.

**Tech Stack:** Angular 22.3.3 (NgModule, `standalone: false`, Signals, OnPush), vitest, Storybook, Playwright, `ngx-vflow` 3.0.1 (thêm mới, chỉ trong adapter).

**Spec:** `docs/superpowers/specs/2026-12-15-tradebot-manual-setup-design.md` (mockup: artifact "Trade Bot — Mockup tạo setup thủ công", kiểu C sơ đồ + kiểu A danh sách cho mobile).

Mọi đường dẫn tính từ `web/dev-tool-web/src/app` (viết tắt `F` = `features/trade-bot`). Lệnh chạy trong `web/dev-tool-web`. Commit nằm trong submodule `web/dev-tool-web`; con trỏ ở repo cha cập nhật sau, chỉ khi người dùng cho phép.

## Global Constraints

- Chỉ dùng `app-*` trong `shared/ui`; không `<table>` thô, không import `primeng/*` hay `@angular/cdk` ngoài `shared/ui`, không `::ng-deep`/`:host-context`.
- Component mới: `standalone: false`, OnPush, `input()`/`output()`, `inject()`, khai báo trong `trade-bot.module.ts`; selector feature dùng tiền tố `tb-`.
- Signals và `@if`/`@for (track …)`/`@switch`; màu, khoảng cách `var(--app-*)` (thiếu token thì thêm vào `tokens.css` và `dark.css`); số liệu `tabular-nums`; không `#000000`, không tím (trừ variant `ai`).
- Mobile-first (`grid-cols-1 sm:grid-cols-2`, footer dialog `flex-col-reverse sm:flex-row`), không cuộn ngang ở 375px.
- i18n: mọi chữ qua key trong `core/i18n/features/trade-bot.i18n.json`, đủ `vi` và `en` cùng bộ key.
- No-Fallback: không dữ liệu giả khi API lỗi, API service không `catchError`, store ghi lỗi vào state; không tự điền giá trị thay người dùng.
- Thư viện ngoài chỉ import trong adapter; kiểu thư viện không lọt ra input/output/model; PR ghi lý do và kích thước bundle.
- Giới hạn: template lá ≤ 60 dòng (tách khi > 80), class lá ≤ 80 (tách > 120), page/khung ≤ 150 (tách > 200), store ≤ 200 (tách > 300), method ≤ 20 (tách > 35), input ≤ 5, `inject()` ≤ 4.
- `liveParams` (spec mục 6.1 khối 4) chỉ chỉnh qua tab JSON ở Task 8; không có form riêng (ruling của plan: catalog chưa mô tả `liveParams`, nên chưa có gì để sinh form).
- Quyền: route và nút chỉ cho `TRADE_BOT_CONFIG_WRITE` (admin). Không đổi backend, trừ khi test hợp đồng ở Task 1 chứng minh form cho nhập tổ hợp backend từ chối: khi đó sửa form.
- Unit test `npm run test` 100% pass; `npm run lint` và `npm run typecheck` sạch; Playwright e2e chạy Chromium ở 375px và 1440px; tắt dev server sau khi chạy.
- File UTF-8 không BOM; comment tiếng Việt có dấu.

## Hợp đồng backend đã kiểm (plan dựa vào đây)

- `POST /v1/setups/validate` (body = spec) và `POST /v1/rules/validate` (body `{ spec }`): thành công trả `data: { valid, warmupBars, facts[] }`. Thất bại là **HTTP 400** với `errorCode` `TRADE_BOT_SETUP_VALIDATION_FAILED` / `TRADE_BOT_RULE_VALIDATION_FAILED` và `data.errors: [{ field, code, message }]`; parser ném ở lỗi đầu tiên nên **mỗi lần chỉ có một lỗi**. `SetupsApiService.validateSetup` hiện đọc `errors` từ 200 nên không bao giờ nhận được lỗi này.
- Nút cây rule: `{ alias, rule: { kind: 'ATOMIC' | 'GROUP' | 'NOT' | 'SEQUENCE' | 'REF', … } }`. ATOMIC: `evaluator`, `params`, `timeframe?`. GROUP: `operator` (`AND`|`OR`), `children[]`. NOT: `child`. SEQUENCE: `steps[{ alias, rule, withinBars }]`. REF: `ref`, `version`, `paramOverrides?`, `timeframe?`. Mọi nút bắt buộc có `alias` không rỗng. Đường dẫn lỗi dạng `rule.rule.children[2].rule.child.rule.params…`.
- Body setup (`SetupCreateRequest`): `code`, `side` (`BUY`|`SELL`, không phải LONG/SHORT), `triggerTimeframe`, `universe.instruments[]`, `rule`, `entry.type` (`NEXT_OPEN`), `stopLoss{type,lookbackBars,fact,bufferAtr,atrMult}`, `takeProfit{type,lookbackBars,fact,ratio,atrMult}`, `timeExit{maxBars}`, `guards{minSlAtr,maxSlAtr,minRr}`, `signalExpiryBars`, `liveParams`, `trailingStop{type,atrPeriod,multiplier,activateR}`, `partialTakeProfit{levels[{atR,fraction}],breakevenAfterFirst}`. Nút `rule` có `kind` ở gốc thì backend tự bọc alias `root`.
- `GET /v1/catalog/rule-types`: `[{ name, concepts[], params: JSON Schema, facts[] }]`; kiểu tham số: `number`, `integer` (có `minimum`/`maximum`/`multipleOf`), `string` với `enum`, `array` của enum chuỗi hoặc của integer, kèm `required[]` và (chỉ `PRICE_MA`) `allOf[{if,then}]`. `GET /v1/catalog/exit-types`: `{ stopLoss[], takeProfit[], timeExit, guards{}, entry }`, mỗi `TypeDefinition{ type, params{ tên: {min,max,step,values} } }`.
- `F/models/rule/catalog.mapper.ts` hiện **chỉ giữ tham số kiểu số**; chưa có API cho `exit-types`.

## Review Focus

1. Validate thất bại là HTTP 400 một lỗi mỗi lần (không phải 200 + danh sách): lỗi hiện đúng nút/ô; đường dẫn không khớp nút nào thì hiện ở đầu trang. Pin ở Task 1 và Task 3.
2. Alias trùng hoặc rỗng: nhân bản/thêm nút luôn sinh alias duy nhất; backend từ chối alias rỗng. Pin ở Task 2.
3. Cây suy biến (không có điều kiện, nhóm rỗng, NOT thiếu con, chuỗi 0 bước): chặn lưu bằng lỗi cục bộ, không gửi lên backend. Pin ở Task 2.
4. JSON người dùng sửa lỗi cú pháp, hoặc chứa evaluator/tham số catalog không biết: nháp không đổi, báo lỗi; tham số lạ không bị mất khi chuyển qua lại form↔JSON. Pin ở Task 2 và Task 8.
5. Ô số: rỗng khác 0, `NaN`, ngoài `min`/`max`, không khớp `step`; `PRICE_MA` bắt buộc `crossMode` khi `mode` là `CROSS_ABOVE`/`CROSS_BELOW`. Bấm Lưu hai lần liên tiếp chỉ gửi một request. Pin ở Task 4 và Task 3.

---

### Task 1: Catalog đầy đủ và hợp đồng validate

**Files:**
- Modify: `F/models/rule/rule.model.ts`, `F/models/rule/catalog.mapper.ts`, `F/api/catalog-api.service.ts`, `F/api/setups-api.service.ts`, `F/api/rules-api.service.ts`
- Create: `F/models/setup/exit-types.model.ts`, `F/models/setup/exit-types.mapper.ts`, `F/models/setup/validation.mapper.ts`
- Test: `catalog.mapper.spec.ts`, `exit-types.mapper.spec.ts`, `validation.mapper.spec.ts`, `catalog-api.service.spec.ts`, `api-services.spec.ts`

**Interfaces:**
- Produces:
  - `CatalogParam` giữ `name,min,max,default` cũ, thêm `kind: 'number'|'integer'|'enum'|'enumList'|'integerList'`, `step: number|null`, `values: readonly string[]`, `required: boolean`, `defaultValue: unknown`.
  - `CatalogEntry` thêm `conditionals: readonly { whenParam: string; whenIn: readonly string[]; require: readonly string[] }[]`.
  - `ExitTypes { stopLoss, takeProfit: readonly ExitTypeDef[]; timeExit: ExitTypeDef; guards: Readonly<Record<string, ParamBounds>>; entry: string }`, `ExitTypeDef { type: string; params: Readonly<Record<string, ParamBounds>> }`, `ParamBounds { min,max,step: number|null; values: readonly string[] }`.
  - `CatalogApiService.getExitTypes(): Observable<ExitTypes>`.
  - `SetupsApiService.checkSetup(spec: unknown): Observable<SetupCheck>`, `RulesApiService.checkRule(spec: unknown): Observable<SetupCheck>`; `SetupCheck { warmupBars: number; facts: readonly string[] }`. Hai hàm không `catchError`.
  - `toValidationIssues(error: unknown): readonly ValidationIssue[]` (đọc `HttpErrorResponse.error.data.errors[]` → `{ field, message }`; không phải lỗi validate → `[]`).
- Không đổi hành vi `validateSetup`/`validateRule` cũ (ghi ruling nếu thấy nơi gọi cần chuyển sang `check…`).

- [ ] **Step 1: Viết test mapper (đỏ).** `catalog.mapper.spec.ts`: `giữ tham số enum với values`, `giữ integerList với min max của items`, `đánh dấu required theo mảng required`, `đọc allOf if/then của PRICE_MA thành conditionals`, `tham số số cũ giữ nguyên min max default`. `exit-types.mapper.spec.ts`: `đổi stopLoss/takeProfit/timeExit/guards theo ExitTypeResponse`, `bounds thiếu giá trị thành null`. `validation.mapper.spec.ts`: `lấy errors từ HttpErrorResponse 400`, `lỗi khác trả mảng rỗng`.
- [ ] **Step 2: Chạy `npx vitest run <3 file spec>`.** Expected: FAIL (hàm chưa có).
- [ ] **Step 3: Cài đặt mapper và kiểu** theo Interfaces; mapper viết tay, dùng `dto()`/`dtoList()` có sẵn.
- [ ] **Step 4: Viết test API (đỏ):** `getExitTypes gọi GET /catalog/exit-types và map`, `checkSetup trả warmupBars và facts khi 200`, `checkSetup đẩy nguyên HttpErrorResponse khi 400`, tương tự `checkRule`.
- [ ] **Step 5: Cài đặt API** (`checkSetup` POST `/setups/validate` body = spec; `checkRule` POST `/rules/validate` body `{ spec }`); chạy lại, Expected: PASS.
- [ ] **Step 6: Chạy toàn bộ `npm run test`, `npm run typecheck`.** Expected: pass (đặc biệt `rule-catalog.component.spec.ts` dùng `CatalogParam`).
- [ ] **Step 7: Commit** (`git add` các file trên; trailer theo quy ước dự án).

### Task 2: Mô hình nháp, mapper và thao tác cây (hàm thuần)

**Files:**
- Create: `F/models/setup/setup-draft.model.ts`, `F/models/setup/setup-draft.mapper.ts`, `F/models/setup/condition-tree.ts`, `F/models/setup/draft-checks.ts`
- Test: `setup-draft.mapper.spec.ts`, `condition-tree.spec.ts`, `draft-checks.spec.ts`

**Interfaces:**
- Consumes: `ValidationIssue` (Task 1), `ParamBounds`/`CatalogEntry` (Task 1).
- Produces:
  - `type ConditionKind = 'ATOMIC'|'GROUP'|'NOT'|'SEQUENCE'|'REF'`; `interface ConditionNode { id: string; alias: string; kind: ConditionKind; evaluator?: string; params?: Record<string, unknown>; timeframe?: string; operator?: 'AND'|'OR'; children?: ConditionNode[]; child?: ConditionNode; steps?: { alias: string; withinBars: number; node: ConditionNode }[]; ref?: string; version?: number; paramOverrides?: Record<string, unknown> }` (`id` chỉ ở FE, không gửi).
  - `interface SetupDraft { code: string; side: 'BUY'|'SELL'; triggerTimeframe: string; instruments: string[]; signalExpiryBars: number|null; rule: ConditionNode|null; entryType: string; stopLoss, takeProfit, timeExit, trailingStop, partialTakeProfit, guards: …; liveParams: Record<string, unknown> }` (trường con theo body ở "Hợp đồng backend").
  - `emptyDraft(): SetupDraft`; `toSetupCreateRequest(d: SetupDraft): Record<string, unknown>` (bỏ `id`, bỏ trường `null`); `fromSetupSpec(spec: unknown): SetupDraft` (giữ nguyên tham số lạ).
  - `condition-tree.ts`: `addChild(root, parentId, node)`, `removeNode(root, id)`, `moveNode(root, id, delta: -1|1)`, `duplicateNode(root, id)`, `updateNode(root, id, patch)`, `wrapInGroup(root, id, op)`, `uniqueAlias(root, base)`: trả cây mới, không đổi cây cũ.
  - `resolveIssueTarget(field: string, root: ConditionNode|null): { nodeId: string; param: string|null } | null`: bỏ các đoạn `.rule`, `children[i]`→con thứ i, `child`→con NOT, `steps[i]`→bước i, `params.<tên>`→tham số; không khớp → `null`.
  - `localIssues(d: SetupDraft): readonly { nodeId: string|null; messageKey: string }[]`: cây `null`, nhóm 0 con, NOT thiếu con, chuỗi 0 bước, alias rỗng/trùng, `code` rỗng, `instruments` rỗng.

- [ ] **Step 1: Viết test (đỏ).** `setup-draft.mapper.spec.ts`: `toSetupCreateRequest bỏ id và trường null`, `fromSetupSpec rồi toSetupCreateRequest cho spec cũ (round-trip)`, `giữ tham số evaluator lạ`, `nhận rule có kind ở gốc (alias root)`. `condition-tree.spec.ts`: `duplicateNode sinh alias duy nhất và id mới`, `addChild vào GROUP`, `addChild vào ATOMIC bị từ chối`, `moveNode biên đầu/cuối không đổi`, `removeNode gốc → null`, `không đổi cây gốc (bất biến)`, `resolveIssueTarget cho rule.rule.children[2].rule.child.rule.params.period`, `resolveIssueTarget không khớp → null`. `draft-checks.spec.ts`: `cây null`, `nhóm rỗng`, `NOT thiếu con`, `chuỗi 0 bước`, `alias trùng`, `đủ điều kiện → mảng rỗng`.
- [ ] **Step 2: Chạy 3 spec.** Expected: FAIL.
- [ ] **Step 3: Cài đặt** theo Interfaces; `id` sinh bằng bộ đếm trong module (không `Math.random`), test được.
- [ ] **Step 4: Chạy lại 3 spec.** Expected: PASS. Kiểm file ≤ 400 dòng (tách `condition-tree.ts` nếu vượt).
- [ ] **Step 5: Commit.**

### Task 3: Store của trang tạo setup

**Files:**
- Create: `F/stores/manual-setup.store.ts`
- Test: `F/stores/manual-setup.store.spec.ts`

**Interfaces:**
- Consumes: `SetupsApiService.checkSetup/createSetup`, `CatalogApiService.listRuleTypes/getExitTypes`, mọi hàm ở Task 2, `toValidationIssues` (Task 1).
- Produces (`@Injectable()`, cung cấp ở page): readonly `draft`, `catalog`, `exitTypes`, `issues: readonly { nodeId: string|null; param: string|null; message: string }[]`, `localIssues`, `isChecking`, `isSaving`, `error`, `canSave` (computed: không lỗi cục bộ, không đang lưu); actions `loadCatalog()`, `patch(partial)`, `updateCondition(fn)`, `check()`, `save(): void` (kết quả qua signal `savedCode: string|null`), `replaceDraft(d)`, `reset()`.

- [ ] **Step 1: Viết test (đỏ).** `loadCatalog tải rule-types và exit-types`, `loadCatalog lỗi ghi error và không có dữ liệu giả`, `check thành công xoá issues`, `check lỗi 400 map vào đúng nodeId qua resolveIssueTarget`, `check lỗi đường dẫn lạ vào issues với nodeId null`, `check lỗi mạng ghi error, không ghi issues`, `save khi còn lỗi cục bộ không gọi API`, `save hai lần liên tiếp chỉ một POST`, `save thành công phát savedCode`, `save lỗi giữ nguyên draft`, `patch đổi draft làm issues cũ hết hiệu lực`.
- [ ] **Step 2: Chạy `npx vitest run F/stores/manual-setup.store.spec.ts`.** Expected: FAIL.
- [ ] **Step 3: Cài đặt** (state private, công khai qua `computed`; `takeUntilDestroyed`; không `effect` set signal).
- [ ] **Step 4: Chạy lại.** Expected: PASS.
- [ ] **Step 5: Commit.**

### Task 4: Form tham số sinh từ catalog và khối Chung / Vào-thoát lệnh

**Files:**
- Create (package `F/components/rule/param-form/`): `param-field.component.ts|html|css`, `param-form.component.ts|html|css`, `param-form.vm.ts`; (package `F/pages/setup-create/panels/`): `general-panel.component.*`, `exits-panel.component.*`, `exit-form.vm.ts`
- Modify: `F/trade-bot.module.ts` (declarations)
- Test: `param-form.vm.spec.ts`, `param-field.component.spec.ts`, `param-form.component.spec.ts`, `general-panel.component.spec.ts`, `exits-panel.component.spec.ts`, `param-form.stories.ts`

**Interfaces:**
- Consumes: `CatalogEntry`/`CatalogParam` (Task 1), `ExitTypes` (Task 1), `SetupDraft` (Task 2).
- Produces:
  - `<tb-param-form [entry]="CatalogEntry" [params]="Record<string, unknown>" [issues]="Record<string, string>" (paramsChange)>`; lá, không store. Ô theo `kind`: `number`/`integer` → `app-input-number` (min/max/step), `enum` → `app-select`, `enumList` → `app-input-multi`, `integerList` → ô nhập danh sách số. Ô rỗng ⇒ tham số bị bỏ khỏi `params` (không gửi `0`/`null`).
  - `param-form.vm.ts`: `buildParamFields(entry, params): ParamFieldVm[]` (gồm nhãn, giới hạn, bắt buộc, lỗi cục bộ min/max/step), `applyConditionals(entry, params): string[]` (tham số bắt buộc thêm theo `conditionals`).
  - `<tb-general-panel [draft] [instrumentOptions] (draftChange)>`, `<tb-exits-panel [draft] [exitTypes] [issues] (draftChange)>`: form theo `exit-types` (SWING/FACT/ATR cho SL, RR/SWING/ATR/FACT cho TP, trailing, chốt lời từng phần, thoát theo thời gian, guards); trường và biên đọc từ `ExitTypes`, không hard-code.

- [ ] **Step 1: Viết test vm (đỏ).** `ô số rỗng bị bỏ khỏi params`, `giá trị 0 được giữ`, `NaN báo lỗi`, `dưới min / trên max báo lỗi`, `không khớp step báo lỗi`, `PRICE_MA mode CROSS_ABOVE bắt buộc crossMode`, `PRICE_MA mode khác không bắt buộc`, `enumList lấy values làm option`.
- [ ] **Step 2: Chạy `npx vitest run param-form.vm.spec.ts`.** Expected: FAIL.
- [ ] **Step 3: Cài đặt `param-form.vm.ts`.** Chạy lại, Expected: PASS.
- [ ] **Step 4: Viết test component (đỏ):** `param-field hiện đúng điều khiển theo kind`, `phát paramsChange khi sửa`, `hiện lỗi theo issues`; `param-form dựng một ô cho mỗi tham số của entry`; `general-panel phát draftChange khi đổi hướng/khung/instrument/hạn tín hiệu`; `exits-panel đổi loại SL thì đổi bộ trường theo exit-types`, `guards hiện biên min/max`.
- [ ] **Step 5: Cài đặt component** (dùng `app-select`, `app-input-number`, `app-input-text`, `app-input-multi`, `app-button`; lưới `grid-cols-1 sm:grid-cols-2`); thêm story ≥ 3 trạng thái cho `tb-param-form` (rỗng, có lỗi, đủ kiểu tham số).
- [ ] **Step 6: Thêm key i18n** `tradeBot.setupCreate.*` (vi và en) và chạy `trade-bot.i18n.spec.ts`; chạy `npx vitest run` cho các spec Task 4. Expected: PASS.
- [ ] **Step 7: Commit.**

### Task 5: Cây điều kiện chế độ danh sách (kiểu A) và bảng sửa

**Files:**
- Create (package `F/components/rule/condition-editor/`): `condition-list.component.*`, `condition-row.component.*`, `condition-detail.component.*`, `condition-sentence.ts`
- Modify: `F/trade-bot.module.ts`
- Test: `condition-sentence.spec.ts`, `condition-list.component.spec.ts`, `condition-detail.component.spec.ts`, `condition-list.stories.ts`

**Interfaces:**
- Consumes: `ConditionNode` và thao tác cây (Task 2), `tb-param-form` (Task 4), `CatalogEntry`.
- Produces:
  - `conditionSentence(node, catalog): { key: string; values: Record<string, string|number> }` trả key i18n + tham số (không trả chữ đã dịch); mọi `kind` có câu; evaluator không có trong catalog → key `tradeBot.setupCreate.unknownEvaluator`.
  - `<tb-condition-list [root] [catalog] [selectedId] [issues] (select) (rootChange)>`: cây thụt lề, nhóm AND/OR/NOT, nút thêm điều kiện/nhóm/chuỗi/tham chiếu, lên/xuống, nhân bản, xoá; bấm dòng phát `select`.
  - `<tb-condition-detail [node] [catalog] [issues] (nodeChange)>`: bảng sửa của nút đang chọn (ATOMIC dùng `tb-param-form`; GROUP đổi AND/OR; SEQUENCE sửa bước + `withinBars`; REF chọn rule active, version, `paramOverrides` theo schema của rule được tham chiếu).

- [ ] **Step 1: Viết test câu (đỏ):** `ATOMIC RSI_THRESHOLD ra key kèm period/threshold/timeframe`, `GROUP AND/OR`, `NOT`, `SEQUENCE`, `REF`, `evaluator lạ`.
- [ ] **Step 2: Chạy `npx vitest run condition-sentence.spec.ts`.** Expected: FAIL; cài `condition-sentence.ts`; chạy lại PASS.
- [ ] **Step 3: Viết test component (đỏ):** `hiện mỗi nút một dòng, thụt lề theo độ sâu`, `bấm dòng phát select`, `thêm điều kiện vào nhóm phát rootChange với alias duy nhất`, `nút xoá nhóm gốc bị vô hiệu`, `dòng có lỗi hiện chấm đỏ và aria-label`, `phím mũi tên đổi dòng chọn`, `detail ATOMIC hiện form tham số`, `detail REF liệt kê rule active`.
- [ ] **Step 4: Cài đặt component** (a11y: `role="tree"`/`treeitem`, nút icon có `ariaLabel`; mobile: bảng sửa hiện bằng `app-drawer` full-width).
- [ ] **Step 5: i18n vi/en, story (rỗng, nhiều tầng, có lỗi), chạy các spec.** Expected: PASS.
- [ ] **Step 6: Commit.**

### Task 6: Spike thư viện sơ đồ rồi component `app-condition-diagram`

**Files:**
- Modify: `web/dev-tool-web/package.json`, `package-lock.json` (thêm `ngx-vflow` 3.0.1 chính xác)
- Create (package `shared/ui/patterns/condition-diagram/`): `condition-diagram.component.ts|html|css`, `condition-diagram.models.ts`, `vflow-condition-diagram.adapter.ts`, `condition-diagram.layout.ts`, specs, `condition-diagram.stories.ts`; ghi kết quả spike ở `docs/superpowers/specs/2026-12-15-tradebot-manual-setup-design.md` mục 8
- Modify: `shared/shared.module.ts`

**Interfaces:**
- Produces: `<app-condition-diagram [nodes]="DiagramNode[]" [edges]="DiagramEdge[]" [selectedId]="string|null" (nodeSelect) (nodeMove)>`; `DiagramNode { id; kind: 'AND'|'OR'|'NOT'|'LEAF'|'SEQUENCE'|'REF'; title: string; subtitle: string; invalid: boolean }` (kiểu của dự án, không lộ kiểu thư viện); `layoutTree(nodes, edges): Record<string, {x:number;y:number}>` hàm thuần (trái→phải, gốc bên trái).

- [ ] **Step 1: Spike (không viết vào repo chính).** Trong thư mục tạm cài `ngx-vflow@3.0.1`, dựng thử 7 nút + 6 cạnh như mockup kiểu C. Ghi go/no-go theo 5 tiêu chí: (1) chạy với Angular 22.3.3, (2) kích thước bundle tăng (đo `npm run build`), (3) bố cục cây trái→phải làm được bằng `layoutTree` tự viết, (4) chọn nút bằng bàn phím, (5) màu lấy được từ `var(--app-*)` ở cả hai chủ đề. Ghi kết quả và kích thước vào spec mục 8.
- [ ] **Step 2: Quyết định.** Không đạt tiêu chí (1), (4) hoặc (5) ⇒ ledger `Ruling: bỏ chế độ sơ đồ, chỉ dùng danh sách`, bỏ qua Step 3–8 của task này và các bước sơ đồ ở Task 7; người dùng được báo trong tin nhắn cuối. Đạt ⇒ tiếp tục.
- [ ] **Step 3: Viết test hàm thuần (đỏ):** `layoutTree đặt gốc bên trái, mỗi cấp một cột`, `anh em không chồng nhau`, `cây một nút`, `cây rỗng trả {}`.
- [ ] **Step 4: Chạy; cài `condition-diagram.layout.ts`; PASS.**
- [ ] **Step 5: Viết test adapter (đỏ, thư viện mock ở ranh giới):** `đổi DiagramNode sang nút thư viện`, `phát nodeSelect khi chọn`, `huỷ listener khi destroy`, `đổi kiểu thư viện không lọt ra output`.
- [ ] **Step 6: Cài adapter và component** (adapter tạo trong `afterNextRender`, huỷ trong `DestroyRef.onDestroy`, màu qua `resolveThemeColor`); story: có dữ liệu, rỗng, nút lỗi, chủ đề tối; toolbar thu phóng/vừa khung/tự sắp xếp dùng `app-button` có `ariaLabel`.
- [ ] **Step 7: Chạy `npx vitest run` cho spec của task và `npm run build`.** Expected: PASS; ghi kích thước bundle cho PR.
- [ ] **Step 8: Commit.**

### Task 7: Trang, route, module, nút vào trang

**Files:**
- Create (package `F/pages/setup-create/`): `setup-create.page.ts|html|css`, `setup-create.vm.ts`, `panels/condition-section.component.*`
- Modify: `F/trade-bot.routes.ts`, `F/trade-bot.module.ts`, `F/pages/setups-list/setups-list.page.html|ts`, `F/unsaved-changes.guard.ts` (nếu cần dùng chung), `core/i18n/features/trade-bot.i18n.json`
- Test: `setup-create.page.spec.ts`, `setup-create.vm.spec.ts`, `trade-bot.routes.spec.ts`, `setups-list.page.spec.ts`

**Interfaces:**
- Consumes: store (Task 3), panel (Task 4), `tb-condition-list`/`tb-condition-detail` (Task 5), `app-condition-diagram` (Task 6, nếu không bị bỏ).
- Produces: route `setups/new` (đứng **trước** `setups/:code`) có `permissions: ['TRADE_BOT_CONFIG_WRITE']`, `canDeactivate: [unsavedChangesGuard]`; `tb-condition-section` chọn chế độ `diagram | list`: mặc định `diagram` từ 1024px trở lên, `list` bên dưới; đọc kích thước qua service viewport có sẵn của `core` (không `window` trực tiếp; nếu chưa có thì thêm `core/layout/viewport.service.ts` có spec).

- [ ] **Step 1: Viết test (đỏ):** route `setups/new có guard quyền ghi và đứng trước setups/:code`; `trang hiện ba trạng thái tải/lỗi/đủ catalog`; `Lưu nháp bị khoá khi còn lỗi cục bộ hoặc có issue`; `Kiểm tra gọi store.check`; `lưu thành công điều hướng setups/<code>`; `rời trang có nháp chưa lưu hỏi xác nhận`; `chế độ mặc định theo viewport`; `setups-list có nút Tạo thủ công chỉ khi canWrite`.
- [ ] **Step 2: Chạy.** Expected: FAIL.
- [ ] **Step 3: Cài đặt page** (`providers: [ManualSetupStore]`, page chỉ ghép panel, đọc route, điều hướng) và thêm nút cạnh "Explore idea".
- [ ] **Step 4: Chạy các spec Task 7 và `trade-bot.i18n.spec.ts`.** Expected: PASS.
- [ ] **Step 5: Commit.**

### Task 8: Tab JSON hai chiều, xem trước và lưu cây thành rule

**Files:**
- Move: `F/pages/setup-detail/json-config-editor/*` → `F/components/setup/json-config-editor/` (cập nhật import ở `setup-detail`, `trade-bot.module.ts`, spec)
- Create: `F/pages/setup-create/panels/json-tab.component.*`, `F/pages/setup-create/panels/save-rule-dialog.component.*`
- Modify: `F/pages/setup-create/setup-create.page.html|ts`, `F/stores/manual-setup.store.ts`
- Test: `json-tab.component.spec.ts`, `save-rule-dialog.component.spec.ts`, `manual-setup.store.spec.ts` (bổ sung)

**Interfaces:**
- Consumes: `fromSetupSpec`/`toSetupCreateRequest` (Task 2), `JsonConfigEditorComponent` (di chuyển), `RulePreviewPanelComponent` có sẵn, `RulesApiService.createRule/checkRule`.
- Produces: tab JSON hiển thị `toSetupCreateRequest(draft)`; sửa JSON hợp lệ → `store.replaceDraft(fromSetupSpec(json))`; JSON lỗi cú pháp (dùng `checkJsonSyntax`) → nháp không đổi, hiện dòng/cột; `store.preview()` dùng panel xem trước sẵn có; `store.saveConditionAsRule(code: string)` gọi `createRule({ spec: <cây> })`.

- [ ] **Step 1: Viết test (đỏ):** `JSON hợp lệ thay nháp`, `JSON lỗi cú pháp giữ nguyên nháp và báo vị trí`, `JSON chứa evaluator lạ giữ tham số và báo cảnh báo`, `form → JSON → form không mất tham số`, `lưu cây thành rule gọi createRule với spec của cây`, `lưu rule lỗi ghi error và không đổi nháp`, `xem trước dùng spec hiện tại`.
- [ ] **Step 2: Chạy.** Expected: FAIL.
- [ ] **Step 3: Di chuyển editor (một commit riêng, không đổi hành vi), rồi cài tab JSON, hộp thoại lưu rule, xem trước.**
- [ ] **Step 4: Chạy `npm run test` toàn bộ.** Expected: PASS.
- [ ] **Step 5: Commit** (di chuyển và tính năng là hai commit).

### Task 9: Nhân bản từ setup có sẵn

**Files:**
- Modify: `F/pages/setup-detail/setup-detail.page.html|ts` (nút "Nhân bản"), `F/pages/setup-create/setup-create.page.ts` (đọc `?from=<code>@<version>`), `F/stores/manual-setup.store.ts`
- Test: `setup-detail.page.spec.ts`, `setup-create.page.spec.ts`, `manual-setup.store.spec.ts` (bổ sung)

**Interfaces:**
- Consumes: `SetupsApiService.getVersion(code, version)` (đã có), `fromSetupSpec`.
- Produces: `store.loadFrom(code: string, version: number)` nạp spec vào nháp với `code` rỗng (người dùng đặt mới).

- [ ] **Step 1: Viết test (đỏ):** `nút Nhân bản chỉ hiện khi canWrite`, `điều hướng setups/new?from=code@version`, `loadFrom nạp nháp và xoá code`, `loadFrom lỗi ghi error, nháp rỗng giữ nguyên`, `from sai định dạng bị bỏ qua và báo lỗi`.
- [ ] **Step 2: Chạy; cài đặt; chạy lại.** Expected: FAIL rồi PASS.
- [ ] **Step 3: Commit.**

### Task 10: E2E, mock, tài liệu và đối chiếu

**Files:**
- Create: `e2e/trade-bot-manual-setup.spec.ts`
- Modify: `F/testing/mock-p5.ts` (thêm `GET /catalog/exit-types`, `POST /setups/validate` 200 và 400 một lỗi, `POST /setups`), `README.md` hoặc doc FE nếu có liệt kê trang
- Test: chính spec e2e

- [ ] **Step 1: Viết e2e (đỏ)** ở 375px và 1440px, chọn phần tử bằng role+tên hoặc `data-testid` dạng `tb-setup-create-<vùng>-<phần tử>`: `mở Tạo thủ công từ danh sách`, `điền chung + thêm điều kiện + thêm nhóm AND/OR`, `Kiểm tra: mock trả 400 một lỗi → lỗi hiện đúng nút, Lưu nháp bị khoá`, `sửa tham số → Kiểm tra pass → Lưu nháp → điều hướng setups/<code>`, `tab JSON sửa tay rồi quay lại form`, `Nhân bản từ setup có sẵn` (mobile dùng chế độ danh sách).
- [ ] **Step 2: Chạy `npm run e2e -- trade-bot-manual-setup --project=chromium`** (tài khoản từ `.env`; tắt dev server sau đó). Expected: FAIL trước khi mock đủ, PASS sau.
- [ ] **Step 3: Chạy toàn bộ:** `npm run test`, `npm run lint`, `npm run typecheck`, `npm run build`. Expected: sạch; ghi ngoại lệ đã biết (`p4:35`, `p5:107`) nếu còn.
- [ ] **Step 4: Cập nhật spec mục 8 với kết quả spike và các ruling; commit.**

---

## Đối chiếu checklist review (mục 16 của `fe-code-structure-rules.md`)

**Cấu trúc**
- [ ] File mới đúng thư mục: dùng một màn ở `pages/setup-create/`, dùng ≥ 2 màn ở `components/rule|setup/` (`tb-param-form` dùng ở trang tạo và có thể ở rule), `condition-diagram` ở `shared/ui/patterns/` (Task 4–8).
- [ ] Không import ngược chiều; `shared` không import `features` (`condition-diagram` chỉ nhận kiểu của chính nó) (Task 6).
- [ ] Không phải feature mới: không cần đăng ký module/route/i18n mới, nhưng route `setups/new`, i18n và spec route đã cập nhật (Task 7).

**Component**
- [ ] Mỗi vùng trên mockup một component; không file vượt giới hạn mục 3; không component chỉ chuyển tiếp (Task 4–7).
- [ ] Lá không inject store/API/Router; chỉ page đọc route và điều hướng (Task 4, 5, 7).
- [ ] `standalone: false`, OnPush, `input()`/`output()`, `inject()` (mọi task).

**Tên**
- [ ] Hậu tố/selector `tb-`/`app-` đúng mục 4; output không có tiền tố `on`; union literal cho `ConditionKind`, `side`.

**Dữ liệu và state**
- [ ] DTO/mapper viết tay, không `any`, không `!`; `Record<string, unknown>` chỉ ở `params` (dạng động theo schema) (Task 1, 2).
- [ ] Store `private` + `computed`, cung cấp ở page; không `effect` set signal; `@for` có `track`; mọi `subscribe` có `takeUntilDestroyed` (Task 3, 7).

**Lỗi**
- [ ] API service không `catchError`; store ghi lỗi vào state; page dùng `app-error-state`/toast với `errorMessage` của BE; không dữ liệu giả khi lỗi (Task 1, 3, 7).

**Shared và thư viện**
- [ ] Chỉ `app-*`; không `primeng/*`, thẻ thô, `::ng-deep` (Task 4–7).
- [ ] `ngx-vflow` chỉ import trong `vflow-condition-diagram.adapter.ts`; mở rộng shared có spec và story; PR ghi lý do và kích thước bundle (Task 6).

**Giao diện**
- [ ] Token `var(--app-*)`, mobile-first, không cuộn ngang ở 375px; đủ loading/empty/error; một trọng tâm đầu trang (Task 4–7, 10).
- [ ] i18n `vi`+`en`; nút icon có `ariaLabel`; dùng được bằng bàn phím (cây, sơ đồ, form) (Task 4–6).

**Test**
- [ ] Có `.spec.ts` cho mọi file ở bảng 13.1; story khi ≥ 3 trạng thái; e2e ở 375px và 1440px (Task 4–10).
- [ ] `npm run test`, `npm run lint`, `npm run typecheck` pass; dev server đã tắt (Task 10).
