# Màn chỉnh luồng BPMN (dev-tool-web): kế hoạch thực hiện

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Thêm module **Quy trình** vào `dev-tool-web`: xem và sửa luồng bằng sơ đồ bpmn.js, cấu hình khối bằng câu hỏi tiếng Việt, chạy được ở chế độ bản thử khi chưa có máy chủ.

**Architecture:** bpmn.js được bọc trong `shared/ui/patterns/bpmn-editor/` và chỉ đưa ra một đồ thị kiểu của dự án (`FlowGraph`). Kiểm lỗi và tính đường đi là hàm thuần trong `features/workflow/models/`. Dữ liệu đi qua lớp trừu tượng `WorkflowApi`, có bản HTTP và bản thử lưu trong trình duyệt.

**Tech Stack:** Angular 22 (NgModule, signals, OnPush), bpmn-js 18.33.1, vitest, Playwright.

**Spec:** `docs/superpowers/specs/2026-12-26-workflow-editor-ui-design.md`. Bản vẽ tham chiếu: `docs/superpowers/specs/mockups/2026-12-26-workflow-editor/` (gọi là "bản vẽ").

## Global Constraints

- Repo `dev-tool-web`, nhánh `feature/20261226_workflow_editor` cắt từ `origin/main`. Không code trên `main`, không mở PR, không merge, không deploy khi chưa được duyệt.
- Mọi đường dẫn dưới đây tính từ gốc `dev-tool-web`. Viết tắt `WF/` = `src/app/features/workflow/`, `BE/` = `src/app/shared/ui/patterns/bpmn-editor/`.
- Theo `docs/standards/rules/fe-code-structure-rules.md`: `standalone: false`, OnPush, `input()`/`output()`, `inject()`, không `any`, không `!`, không `primeng/*`, mọi chữ qua i18n `vi` + `en`, token màu `var(--app-*)`, CSS mobile-first, không cuộn ngang ở 375px.
- Tiền tố selector của feature: `wf-`.
- Chỉ `BE/bpmn-editor.adapter.ts` được import `bpmn-js`, và import động (`await import(...)`) để thư viện không vào gói khởi động.
- Quyền: xem `AI_AGENT_READ`, sửa và phát hành `AI_AGENT_WORKFLOW_WRITE`. Không thêm quyền mới.
- Thuộc tính mở rộng namespace `urn:devtool:flow`, tiền tố `dt`: khối `block`, `modelRole`, `retry`, `maxRounds`; dây `when`.
- Điều kiện hệ thống: `done`, `blocked`, `retry`, `over`. Mã lỗi: `WORKFLOW_REVISION_CONFLICT` (409), `WORKFLOW_INVALID` (422, `data.errors[]`), `WORKFLOW_DEMO` (bản thử).
- `retry` nhận 0, 1, 3 (mặc định 1). `maxRounds` từ 1 tới 10 (mặc định 5).
- Giữ logo bpmn.io trên sơ đồ.
- Trước khi viết giao diện (Task 7, 9, 10): chạy skill UI/UX Pro Max và Taste theo `AGENTS.md` của web. Bố cục đã duyệt là bản vẽ; không đổi phong cách.
- Chạy test một phần: `npm run test -- --watch=false --include='<glob>'`.
- Mỗi commit kết thúc bằng dòng ghi công của phiên đang làm.

## Review Focus

1. Hai tab cùng sửa một luồng rồi lưu: tab sau phải được báo, không đè, không mất phần đang sửa (Task 8).
2. Nháp hỏng, không mở được: hiện lỗi; nút Lưu và Phát hành khoá, không ghi sơ đồ trống đè lên nháp (Task 5, 8).
3. Nháp dùng khối hoặc vai trò đã bị gỡ: vẫn mở, đánh dấu đỏ, không lặng lẽ xoá (Task 1).
4. Bấm Phát hành khi còn sửa chưa lưu: thứ được phát hành là thứ đang thấy (Task 8).
5. Đóng tab hoặc rời trang khi chưa lưu: có hỏi lại (Task 10).

---

### Task 1: Kiểm lỗi luồng

**Package:** `shared/ui/patterns/bpmn-editor` (kiểu), `features/workflow/{models,api/demo,testing}`

**Files:**
- Create: `BE/bpmn-editor.models.ts`, `WF/models/workflow.dto.ts`, `WF/models/flow-check.ts`, `WF/api/demo/demo-catalog.ts`, `WF/testing/workflow.fixtures.ts`
- Test: `WF/models/flow-check.spec.ts`

**Interfaces — Produces:**

```ts
// bpmn-editor.models.ts
export type FlowNodeKind = 'start' | 'end' | 'task' | 'userTask' | 'gateway' | 'note' | 'unsupported';
export interface FlowNode { readonly id: string; readonly kind: FlowNodeKind; readonly name: string;
  readonly block: string | null; readonly modelRole: string | null; readonly retry: number | null; readonly maxRounds: number | null; }
export interface FlowEdge { readonly id: string; readonly source: string; readonly target: string; readonly name: string; readonly when: string | null; }
export interface FlowGraph { readonly nodes: readonly FlowNode[]; readonly edges: readonly FlowEdge[]; }
export interface FlowNodePatch { readonly name?: string; readonly modelRole?: string; readonly retry?: number; readonly maxRounds?: number; }
export interface FlowEdgePatch { readonly name?: string; readonly when?: string; }
export interface NewFlowNode { readonly kind: 'task' | 'userTask' | 'gateway' | 'end'; readonly block: string; readonly name: string; }

// workflow.dto.ts
export interface LocalizedText { readonly vi: string; readonly en: string; }
export interface DataTagDto { readonly key: string; readonly label: LocalizedText; }
export interface BlockOutcomeDto { readonly key: string; readonly label: LocalizedText; readonly gives: readonly DataTagDto[]; }
export interface BlockDto { readonly key: string; readonly service: string; readonly group: LocalizedText;
  readonly name: LocalizedText; readonly description: LocalizedText; readonly kind: 'service' | 'human';
  readonly needs: readonly DataTagDto[]; readonly gives: readonly DataTagDto[]; readonly revokes: readonly string[];
  readonly outcomes: readonly BlockOutcomeDto[]; readonly usesAi: boolean; readonly defaultModelRole: string | null; }
export interface ModelRoleDto { readonly key: string; readonly name: LocalizedText; readonly hint: LocalizedText; }
export interface FlowSummaryDto { readonly key: string; readonly name: string; readonly publishedVersion: number | null; readonly hasDraft: boolean; readonly updatedAt: string | null; }
export interface FlowDetailDto { readonly key: string; readonly name: string; readonly xml: string; readonly publishedVersion: number | null;
  readonly hasDraft: boolean; readonly revision: number; readonly startGives: readonly string[]; readonly endNeeds: readonly string[]; }
export interface SaveDraftRequest { readonly xml: string; readonly revision: number; }
export interface PublishRequest { readonly revision: number; }
export interface PublishErrorDto { readonly elementId: string | null; readonly message: string; }

// flow-check.ts
export type FlowProblemCode = 'START_COUNT' | 'UNSUPPORTED' | 'NO_BLOCK' | 'UNKNOWN_BLOCK' | 'UNKNOWN_ROLE' | 'UNREACHABLE'
  | 'NO_OUTGOING' | 'MANY_OUTGOING' | 'BRANCH_REQUIRED' | 'BRANCH_SOURCE' | 'WHEN_MISSING' | 'WHEN_DUPLICATE' | 'WHEN_INVALID'
  | 'WHEN_UNCOVERED' | 'LOOP_WITHOUT_LIMIT' | 'NEED_MISSING' | 'END_NEED_MISSING';
export interface FlowProblem { readonly code: FlowProblemCode; readonly elementId: string | null; readonly tag: string | null; }
export interface FlowRules { readonly blocks: ReadonlyMap<string, BlockDto>; readonly roleKeys: ReadonlySet<string>;
  readonly startGives: readonly string[]; readonly endNeeds: readonly string[]; }
export const CONTROL_BLOCKS = ['branch', 'rounds', 'stop', 'done'] as const;
export function checkFlow(graph: FlowGraph, rules: FlowRules): readonly FlowProblem[];
```

`demo-catalog.ts` export `DEMO_BLOCKS: readonly BlockDto[]`, `DEMO_ROLES` (`translate`, `review`, `cheap`, `fast`). Tên, mô tả lấy từ hằng `BLOCKS` của bản vẽ (thêm bản `en`). Thẻ dữ liệu:

| Khối | needs | gives | revokes | outcomes (gives riêng) |
|---|---|---|---|---|
| translate | source | translation | passed | — |
| qa | source, translation | — | — | pass (passed), fail (review-notes) |
| fix | translation, review-notes | translation | passed | — |
| context, summary, events | passed | tên khối | — | — |
| relations | passed, summary | relations | — | — |
| approve (human, không AI) | translation | — | — | approved (passed), rejected (review-notes) |

Fixture `aFlow(): FlowGraph` gồm node `start, translate, qa, result(branch), summary, done, rounds(rounds, maxRounds 5), fix, stopRounds(stop), stopBlocked(stop)`; dây theo đúng thứ tự `f1 start→translate`, `f2 translate→qa`, `f3 qa→result`, `pass result→summary`, `blocked result→stopBlocked`, `fail result→rounds`, `retry rounds→fix`, `over rounds→stopRounds`, `f4 fix→qa`, `f5 summary→done` (id dây rẽ nhánh trùng `when`). Kèm `RULES`, `patchEdge(graph,id,patch)`, `patchNode(graph,id,patch)`, `dropEdge(graph,id)`, `dropNode(graph,id)` (bỏ luôn dây dính vào), `addEdge(graph,id,source,target,when?)`.

- [ ] **Step 1: Viết test hỏng**

```ts
const codes = (g: FlowGraph) => checkFlow(g, RULES).map((p) => `${p.code}:${p.elementId ?? ''}`);

it('luồng mẫu không có lỗi', () => expect(codes(aFlow())).toEqual([]));
it('dây ra ô rẽ nhánh thiếu điều kiện', () => expect(codes(patchEdge(aFlow(), 'pass', { when: null }))).toContain('WHEN_MISSING:result'));
it('thiếu một kết quả của bước chấm', () => expect(codes(dropEdge(aFlow(), 'fail'))).toContain('WHEN_UNCOVERED:result'));
it('Bị chặn được bỏ trống', () => expect(codes(dropNode(aFlow(), 'stopBlocked'))).toEqual([]));
it('khối có kết quả mà không qua rẽ nhánh', () => {
  const g = addEdge(dropNode(aFlow(), 'result'), 'x', 'qa', 'summary');
  expect(codes(g)).toContain('BRANCH_REQUIRED:qa');
});
it('vòng lặp không qua ô lượt', () => expect(codes(patchNode(aFlow(), 'rounds', { block: 'branch' }))).toContain('LOOP_WITHOUT_LIMIT:'));
it('ghi nhớ khi chưa chấm đạt', () => {
  const g = patchEdge(aFlow(), 'f2', { target: 'summary' });
  expect(checkFlow(g, RULES)).toContainEqual({ code: 'NEED_MISSING', elementId: 'summary', tag: 'passed' });
});
it('sửa xong phải chấm lại', () => expect(codes(patchEdge(aFlow(), 'f4', { target: 'summary' }))).toContain('NEED_MISSING:summary'));
it('tới Xong mà chưa dịch', () => expect(codes(patchEdge(aFlow(), 'f1', { target: 'done' }))).toContain('END_NEED_MISSING:done'));
it('khối đã bị gỡ', () => expect(codes(patchNode(aFlow(), 'fix', { block: 'gone' }))).toContain('UNKNOWN_BLOCK:fix'));
it('vai trò model đã bị gỡ', () => expect(codes(patchNode(aFlow(), 'fix', { modelRole: 'gone' }))).toContain('UNKNOWN_ROLE:fix'));
it('khối chưa chọn việc', () => expect(codes(patchNode(aFlow(), 'fix', { block: null }))).toContain('NO_BLOCK:fix'));
it('phần tử máy chưa hỗ trợ', () => expect(codes(patchNode(aFlow(), 'fix', { kind: 'unsupported' }))).toContain('UNSUPPORTED:fix'));
it('hai điểm bắt đầu', () => expect(codes(patchNode(aFlow(), 'done', { kind: 'start' }))).toContain('START_COUNT:'));
it('khối việc có hai dây ra', () => expect(codes(addEdge(aFlow(), 'x', 'translate', 'done'))).toContain('MANY_OUTGOING:translate'));
```

(`patchNode`, `patchEdge` của fixture nhận `Partial` — đây là code test.)

- [ ] **Step 2: Chạy, thấy hỏng** — `npm run test -- --watch=false --include='**/flow-check.spec.ts'`, lỗi "không tìm thấy `flow-check`".
- [ ] **Step 3: Viết `checkFlow`**, mỗi luật một hàm riêng. Ba chỗ test không quyết hết:
  - Kết quả cần phủ của một ô `branch` = `outcomes` của khối việc đứng ngay trước (khối không có `outcomes` thì là `done`). `blocked` được phép khi khối `usesAi`, không bắt buộc. Đứng trước không phải khối việc → `BRANCH_SOURCE`. Ô `rounds` phải có đúng `retry` và `over`.
  - `NO_BLOCK` chỉ áp cho khối việc và điểm kết thúc. Ô rẽ nhánh không có `block` coi là `branch`. `CONTROL_BLOCKS` và `start` không bị báo `UNKNOWN_BLOCK`.
  - Vòng lặp: bỏ mọi ô `rounds` khỏi đồ thị, phần còn lại phải không có chu trình.
  - `needs`: phân tích "bắt buộc có" tới điểm bất động. Vào một node = **giao** của mọi đường vào; ra khỏi khối = (vào − `revokes`) ∪ `gives`; dây của ô rẽ nhánh cộng thêm `gives` của kết quả tương ứng. Khởi đầu mọi node là "có tất cả", node `start` là `startGives`.
- [ ] **Step 4: Chạy, thấy qua** — 15 test pass.
- [ ] **Step 5: Commit** `feat(workflow): kiểm lỗi luồng`

---

### Task 2: Đường đi tiếp của một khối

**Package:** `features/workflow/models`

**Files:** Create `WF/models/flow-routes.ts`; Test `WF/models/flow-routes.spec.ts`

**Interfaces — Consumes:** `FlowGraph`, `FlowRules`, `aFlow()`, `RULES`. **Produces:**

```ts
export interface RouteRow { readonly edgeId: string; readonly whens: readonly string[]; readonly targetId: string; }
export interface NodeRoutes { readonly branched: boolean; readonly rows: readonly RouteRow[]; readonly roundsGateId: string | null; }
export function routesFrom(graph: FlowGraph, nodeId: string): NodeRoutes;
export function conditionsFor(graph: FlowGraph, rules: FlowRules, edgeId: string): readonly string[];
```

- [ ] **Step 1: Test hỏng**

```ts
it('khối chấm liệt kê mọi đích, kể cả quá lượt', () => {
  expect(routesFrom(aFlow(), 'qa')).toEqual({ branched: true, roundsGateId: 'rounds', rows: [
    { edgeId: 'pass', whens: ['pass'], targetId: 'summary' },
    { edgeId: 'blocked', whens: ['blocked'], targetId: 'stopBlocked' },
    { edgeId: 'retry', whens: ['fail', 'retry'], targetId: 'fix' },
    { edgeId: 'over', whens: ['fail', 'over'], targetId: 'stopRounds' },
  ] });
});
it('khối một đường ra', () => expect(routesFrom(aFlow(), 'translate')).toEqual(
  { branched: false, roundsGateId: null, rows: [{ edgeId: 'f2', whens: [], targetId: 'qa' }] }));
it('điều kiện chọn được theo loại dây', () => {
  expect(conditionsFor(aFlow(), RULES, 'pass')).toEqual(['pass', 'fail', 'blocked']);
  expect(conditionsFor(aFlow(), RULES, 'retry')).toEqual(['retry', 'over']);
  expect(conditionsFor(aFlow(), RULES, 'f2')).toEqual([]);
});
it('ô rẽ nhánh nối vòng vào nhau không treo', () => {
  const g = patchEdge(aFlow(), 'retry', { target: 'result' });
  expect(routesFrom(g, 'result').rows.length).toBeGreaterThan(0);
});
```

- [ ] **Step 2:** chạy `--include='**/flow-routes.spec.ts'`, thấy hỏng.
- [ ] **Step 3:** viết hai hàm; `routesFrom` gộp các ô rẽ nhánh nối tiếp, bỏ qua ô đã thăm.
- [ ] **Step 4:** chạy, thấy qua. **Step 5:** commit `feat(workflow): tính đường đi tiếp`

---

### Task 3: API

**Package:** `features/workflow/api`

**Files:** Create `WF/api/workflow-api.ts`, `WF/api/workflow-api.service.ts`; Test `WF/api/workflow-api.service.spec.ts`

**Interfaces — Produces:**

```ts
export abstract class WorkflowApi {
  abstract readonly isDemo: boolean;
  abstract listBlocks(): Observable<readonly BlockDto[]>;
  abstract listModelRoles(): Observable<readonly ModelRoleDto[]>;
  abstract listFlows(): Observable<readonly FlowSummaryDto[]>;
  abstract getFlow(key: string): Observable<FlowDetailDto>;
  abstract saveDraft(key: string, request: SaveDraftRequest): Observable<{ readonly revision: number }>;
  abstract discardDraft(key: string): Observable<void>;
  abstract publishFlow(key: string, request: PublishRequest): Observable<{ readonly version: number }>;
}
export class WorkflowApiService extends WorkflowApi  // isDemo = false
```

Gốc `environment.apiUrl.adminAiGenerator`: `GET /workflow-blocks`, `GET /workflow-model-roles`, `GET /workflows`, `GET /workflows/{key}`, `PUT|DELETE /workflows/{key}/draft`, `POST /workflows/{key}/publish`. Bóc bằng `unwrapData`; không `catchError`.

- [ ] **Step 1: Test hỏng** (`HttpTestingController`): một test mỗi method kiểm method + URL + body; `getFlow('a/b')` mã hoá thành `a%2Fb`; `discardDraft` hoàn thành khi BE trả `{ status: 200 }` không có `data`; envelope có `errorCode` thì observable lỗi với `ApiEnvelopeError`.
- [ ] **Step 2:** chạy `--include='**/workflow-api.service.spec.ts'`, thấy hỏng. **Step 3:** viết. **Step 4:** chạy, thấy qua. **Step 5:** commit `feat(workflow): API luồng`

---

### Task 4: Đọc sơ đồ BPMN thành `FlowGraph`

**Package:** `shared/ui/patterns/bpmn-editor`

**Files:** Modify `package.json` (`npm install --save-exact bpmn-js@18.33.1`); Create `BE/dt-moddle.ts`, `BE/bpmn-graph.ts`; Test `BE/bpmn-graph.spec.ts`

**Interfaces — Produces:**

```ts
export const DEVTOOL_MODDLE  // { name: 'DevTool', uri: 'urn:devtool:flow', prefix: 'dt', xml: { tagAlias: 'lowerCase' },
  // types: Node extends bpmn:FlowNode (block, modelRole: String; retry, maxRounds: Integer), Branch extends bpmn:SequenceFlow (when: String) }
export function toFlowGraph(definitions: ModdleDefinitions): FlowGraph;  // ModdleDefinitions: interface tối thiểu khai trong file
```

Quy đổi: `StartEvent`→`start`, `EndEvent`→`end`, `Task`/`ServiceTask`→`task`, `UserTask`→`userTask`, `ExclusiveGateway`→`gateway`, `TextAnnotation`→`note`. Sự kiện có `eventDefinitions`, participant của collaboration và mọi loại khác → `unsupported`. Bỏ qua `DataObject`, `Association`. `Task` thường có `block = null`.

- [ ] **Step 1: Test hỏng.** Parse XML thật bằng `BpmnModdle({ dt: DEVTOOL_MODDLE })` (`bpmn-moddle` đi kèm bpmn-js, chạy được trong node). Ca: đọc đủ `block/modelRole/retry/maxRounds/when`; `intermediateThrowEvent` → `unsupported`; end event có `messageEventDefinition` → `unsupported`; có collaboration → node `unsupported`; `bpmn:task` thường → `kind 'task'`, `block null`.
- [ ] **Step 2–4:** chạy `--include='**/bpmn-graph.spec.ts'`, hỏng → viết → qua.
- [ ] **Step 5:** commit `feat(bpmn-editor): đọc sơ đồ thành FlowGraph`

---

### Task 5: Component `app-bpmn-editor`

**Package:** `shared/ui/patterns/bpmn-editor`, `shared`, `theme`

**Files:**
- Create: `BE/bpmn-editor.adapter.ts`, `BE/bpmn-labels.ts`, `BE/bpmn-editor.component.{ts,html,css}`, `BE/bpmn-editor.stories.ts`, `src/theme/bpmn.css`
- Modify: `src/app/shared/shared.module.ts` (declare + export), `angular.json` (thêm vào `styles` của build và hai cấu hình storybook: `diagram-js.css`, `bpmn-js.css`, `bpmn-font/css/bpmn-embedded.css`, `src/theme/bpmn.css`), `eslint.config.mjs` (cấm import `bpmn-js*`, trừ adapter), `src/app/core/i18n/common/common.i18n.json` (khoá `shared.bpmn.*`)
- Test: `BE/bpmn-editor.adapter.spec.ts`, `BE/bpmn-editor.component.spec.ts`

**Interfaces — Consumes:** Task 1, 4. **Produces:**

```ts
// adapter: lớp thường, nhận thư viện từ ngoài (theo mẫu lightweight-price-chart.adapter)
export interface BpmnLib { readonly Modeler: BpmnConstructor; readonly Viewer: BpmnConstructor; }
export function loadBpmnLib(): Promise<BpmnLib>;   // import động 'bpmn-js/lib/Modeler', 'bpmn-js/lib/NavigatedViewer'
export class BpmnEditorAdapter {
  constructor(lib: BpmnLib, host: HTMLElement, options: { readOnly: boolean; translate: (template: string) => string },
              events: { changed(graph: FlowGraph): void; selected(id: string | null): void });
  importXml(xml: string): Promise<FlowGraph>;
  exportXml(): Promise<string>;
  setBlock(id: string, node: NewFlowNode): void;
  updateNode(id: string, patch: FlowNodePatch): void;
  updateEdge(id: string, patch: FlowEdgePatch): void;
  reconnect(edgeId: string, targetId: string): boolean;
  startCreate(node: NewFlowNode, event: Event): void;
  select(id: string): void;                          // chọn và đưa khối vào giữa khung
  remove(id: string): void;
  undo(): void;
  zoom(action: 'in' | 'out' | 'fit'): void;
  setMarkers(ids: readonly string[]): void;
  refreshLabels(): void;                             // eventBus.fire('i18n.changed')
  destroy(): void;
}
// component 'app-bpmn-editor'
xml = input.required<string>(); readOnly = input(false); markedIds = input<readonly string[]>([]);
loaded = output<FlowGraph>(); edited = output<FlowGraph>(); selected = output<string | null>(); failed = output<void>();
// và method công khai cùng tên với adapter: exportXml, setBlock, updateNode, updateEdge, reconnect, startCreate, select, remove, undo, zoom
export const BPMN_ADAPTER_FACTORY: InjectionToken<(host, options, events) => Promise<BpmnEditorAdapter>>;
```

`setBlock` và `startCreate` với khối `rounds` ghi luôn `dt:maxRounds` 5. Đổi `readOnly` phải xuất XML đang sửa rồi nạp vào adapter mới, không quay về `xml` ban đầu và không phát `loaded`.

`bpmn-labels.ts`: `BPMN_LABEL_KEYS: Record<string, string>` nối chuỗi tiếng Anh của thanh công cụ và bảng nút cạnh khối sang khoá `shared.bpmn.*`; danh sách và chữ Việt lấy từ hằng `VI` của bản vẽ. Chuỗi không có trong bảng giữ nguyên.

Màu: khởi tạo `bpmnRenderer: { defaultFillColor: 'var(--app-surface)', defaultStrokeColor: 'var(--app-text)', defaultLabelColor: 'var(--app-text)' }` để đổi sáng/tối không cần vẽ lại. `src/theme/bpmn.css` đặt biến màu của palette, context pad, popup bằng token, và lớp đánh dấu `.app-bpmn-problem`.

- [ ] **Step 1: Test adapter hỏng** (thư viện giả truyền qua constructor): `readOnly` dùng `Viewer`, ngược lại `Modeler`; `commandStack.changed` gọi `changed` với đồ thị; `setBlock` trên `bpmn:Task` gọi `bpmnReplace.replaceElement` sang `bpmn:ServiceTask` rồi ghi `dt:block`; `reconnect` không được `rules.allowed` thì trả `false` và không gọi `modeling.reconnectEnd`; `refreshLabels` phát `i18n.changed`; `destroy` gọi `destroy` của thư viện.
- [ ] **Step 2: Test component hỏng** (factory giả): phát `loaded` sau khi import; `importXml` lỗi thì phát `failed`, **không** phát `loaded`, và `exportXml()` bị từ chối; đổi ngôn ngữ gọi `refreshLabels`; đổi `readOnly` tạo adapter mới và giữ phần đang sửa, không phát `loaded`; huỷ component gọi `destroy`, kể cả khi huỷ trước lúc thư viện tải xong.
- [ ] **Step 3:** chạy `--include='**/bpmn-editor*.spec.ts'`, thấy hỏng. **Step 4:** viết adapter, component, CSS, đăng ký. **Step 5:** chạy, thấy qua.
- [ ] **Step 6:** `npm run lint && npm run typecheck && npm run build-prod` qua; trong báo cáo build, bpmn-js nằm ở chunk nạp lười, không ở `initial`.
- [ ] **Step 7:** commit `feat(shared): app-bpmn-editor`

---

### Task 6: Bản thử (không cần máy chủ)

**Package:** `features/workflow/api/demo`, `enviroment`

**Files:** Create `WF/api/demo/demo-flow.xml.ts`, `WF/api/demo/demo-workflow-api.service.ts`, `WF/api/workflow-api.providers.ts`; Modify `src/enviroment/environment.ts`, `environment.prod.ts` (`workflowMock: true` ở cả hai); Test `WF/api/demo/demo-workflow-api.service.spec.ts`

Để ở `api/demo/` chứ không ở `testing/` vì bản thử chạy cả trên web thật; ghi lý do này ở đầu file.

**Interfaces — Consumes:** `WorkflowApi`, `DEMO_BLOCKS`, `toFlowGraph`, `checkFlow`. **Produces:** `provideWorkflowApi(mock: boolean = environment.workflowMock): Provider[]`.

`demo-flow.xml.ts`: `DEMO_FLOW_XML`, lấy từ nút "Xem file BPMN" của bản vẽ (giữ toạ độ), đổi `dt:model` thành `dt:modelRole` với khoá vai trò, ô "Kết quả?" `dt:block="branch"`, ô "Còn lượt sửa?" `dt:block="rounds" dt:maxRounds="5"`, điểm kết thúc `stop`/`done`. Luồng: key `translation.chapter`, tên "Dịch một chương", `publishedVersion 1`, `startGives ['source']`, `endNeeds ['translation']`. Nháp lưu ở `localStorage['workflow-demo-draft:translation.chapter']`.

- [ ] **Step 1: Test hỏng**
  - XML mẫu parse bằng `BpmnModdle` → `toFlowGraph` → `checkFlow` trả `[]`.
  - `saveDraft` rồi `getFlow` trả đúng XML đã lưu, `hasDraft true`, `revision` tăng 1.
  - `saveDraft` với `revision` cũ → lỗi `WORKFLOW_REVISION_CONFLICT`, nháp không đổi (kể cả khi nháp do một instance khác ghi).
  - `discardDraft` → `getFlow` trả lại XML mẫu.
  - `publishFlow` → lỗi `WORKFLOW_DEMO`.
  - `localStorage` chứa rác → `getFlow` trả XML mẫu, `hasDraft false`.
  - `provideWorkflowApi(false)` cho ra `WorkflowApiService`.
- [ ] **Step 2–4:** chạy `--include='**/demo-workflow-api.service.spec.ts'`, hỏng → viết → qua.
- [ ] **Step 5:** commit `feat(workflow): bản thử`

---

### Task 7: Module, menu và danh sách luồng

**Package:** `features/workflow`, `core/i18n`, `app-shell`

**Files:**
- Create: `WF/workflow.module.ts`, `WF/workflow.routes.ts`, `WF/workflow.constants.ts`, `WF/pages/flow-list/flow-list.page.{ts,html,css}`, `WF/pages/flow-list/flow-list.store.ts`, `WF/pages/flow-list/flow-list.vm.ts`, `src/app/core/i18n/features/workflow.i18n.json`
- Modify: `src/app/core/i18n/i18n.service.ts`, `src/app/features/app-feature.module.ts` (`loadChildren`), `src/app/app-shell/navigation/config/app-modules.config.ts`
- Test: `WF/workflow.routes.spec.ts`, `src/app/core/i18n/features/workflow.i18n.spec.ts`, `WF/pages/flow-list/flow-list.{store,vm,page}.spec.ts`, sửa `menu.config.spec.ts`

**Interfaces — Produces:** `WORKFLOW_ROUTES = { flows: '/workflow/flows', flow: (key) => ['/workflow/flows', key] }`; route `flows`, `flows/:key` (quyền `AI_AGENT_READ`); khoá i18n gốc `workflow.`; menu module `{ id: 'workflow', icon: 'flow', rootRoute: '/workflow' }`, mục "Luồng". `WorkflowModule` có `providers: provideWorkflowApi()`.

Danh sách dùng `app-list-page` với `TableConfig<FlowSummaryDto>` dựng trong `flow-list.vm.ts`: Tên, Bản đang chạy, Nháp (ô `app-badge`), Sửa lần cuối (`formatDateTime`, `null` hiện "—"). Bản thử có `app-alert` "Bản thử, chưa chạy thật".

- [ ] **Step 1: Test hỏng:** route có đúng path, guard, quyền; `vi`/`en` cùng khoá; store: đang tải, có dữ liệu, lỗi giữ `errorMessage` của BE và **không** trả danh sách rỗng giả; page: bấm dòng thì điều hướng; menu có mục mới, id duy nhất.
- [ ] **Step 2–4:** chạy `--include='**/{workflow,flow-list,menu}*.spec.ts'`, hỏng → viết → qua. Trang chỉnh ở route `flows/:key` tạm là component trống khai trong module.
- [ ] **Step 5:** commit `feat(workflow): module và danh sách luồng`

---

### Task 8: Store của màn chỉnh

**Package:** `features/workflow/pages/flow-editor`

**Files:** Create `WF/pages/flow-editor/flow-editor.store.ts`; Test `flow-editor.store.spec.ts`

**Interfaces — Consumes:** `WorkflowApi`, `checkFlow`. **Produces:**

```ts
@Injectable() export class FlowEditorStore {
  // signal chỉ đọc
  detail: Signal<FlowDetailDto | null>; blocks: Signal<readonly BlockDto[]>; roles: Signal<readonly ModelRoleDto[]>;
  graph: Signal<FlowGraph | null>; problems: Signal<readonly FlowProblem[]>; rules: Signal<FlowRules | null>;
  isLoading, isSaving, isDirty, isBroken, hasConflict, canSave, canPublish: Signal<boolean>;
  loadError: Signal<string | null>; actionError: Signal<string | null>; publishErrors: Signal<readonly PublishErrorDto[]>;
  xml: Signal<string>;            // chỉ đổi khi load / discard, không đổi khi save
  readonly isDemo: boolean;
  load(key: string): void; graphLoaded(graph: FlowGraph): void; graphEdited(graph: FlowGraph): void; importFailed(): void;
  save(xml: string): void; publish(xml: string): void; discard(): void;
}
```

`canSave` = có sửa, không hỏng, không đang gửi. `canPublish` = không phải bản thử, có đồ thị, không lỗi, không hỏng, không đang gửi, và (có nháp hoặc đang sửa).

- [ ] **Step 1: Test hỏng** (API giả):
  - `load` gọi 3 API, đủ cả 3 mới hết `isLoading`; một cái lỗi → `loadError`.
  - `graphEdited` bật `isDirty`; `save` xong tắt, `revision` mới, `xml()` **không** đổi.
  - `save` hai lần liên tiếp chỉ gọi API một lần.
  - Sửa tiếp trong lúc đang lưu thì lưu xong vẫn `isDirty`.
  - 409 → `hasConflict`, `isDirty` giữ nguyên, `graph` giữ nguyên.
  - `publish` khi đang sửa: gọi `saveDraft` trước, `publishFlow` dùng `revision` mới; lưu lỗi thì không phát hành.
  - 422 → `publishErrors` có `elementId`.
  - `importFailed` → `isBroken`, `canSave` và `canPublish` đều `false`.
  - `discard` nạp lại và đổi `xml()` kể cả khi XML mới trùng chuỗi cũ (store xoá `xml` trước khi nạp).
  - Bản thử: `canPublish` luôn `false`.
- [ ] **Step 2–4:** chạy `--include='**/flow-editor.store.spec.ts'`, hỏng → viết → qua.
- [ ] **Step 5:** commit `feat(workflow): store màn chỉnh`

---

### Task 9: Cột khối, ô thông tin, dòng kiểm lỗi

**Package:** `features/workflow/pages/flow-editor/panels`

**Files:** Create `flow-editor.vm.ts` và `panels/{block-palette,node-panel,node-routes,edge-panel,model-picker,check-bar}/*.component.{ts,html,css}`, mỗi cái kèm `.spec.ts`; `.stories.ts` cho `node-panel`, `check-bar`; Test `flow-editor.vm.spec.ts`

**Interfaces — Consumes:** Task 1, 2, 7. **Produces:**

```ts
export function plainText(text: string): string;                              // bỏ dấu, chữ thường
export interface PaletteEntryVm { readonly block: string; readonly kind: NewFlowNode['kind']; readonly name: string; readonly description: string; readonly group: string; }
// danh sách khối từ máy chủ cộng 4 khối điều khiển (branch, rounds, stop, done; chữ lấy qua translate)
export function toPaletteEntries(blocks, lang: AppLanguage, translate: (key: string) => string): readonly PaletteEntryVm[];
export function groupBlocks(entries: readonly PaletteEntryVm[], query: string): readonly BlockGroupVm[];
export function orderRoles(roles, selected: string | null, fallback: string | null): readonly ModelRoleDto[];
export function toProblemLines(problems, graph, blocks, lang): readonly ProblemLineVm[];   // { key: string; params: { name: string; item: string }; elementId }
```

| Component | Vào | Ra |
|---|---|---|
| `wf-block-palette` | `groups`, `query` | `queryChange`, `pick: {block: string; event: Event}` |
| `wf-node-panel` | `vm` | `rename`, `modelChange`, `retryChange`, `blockChosen`, `removed`, và chuyển tiếp `target`, `rounds` |
| `wf-node-routes` | `vm` | `target: {edgeId; targetId}`, `rounds: {gateId; value}` |
| `wf-edge-panel` | `vm` (điều kiện chọn được, đang chọn) | `whenChange`, `removed` |
| `wf-model-picker` | `roles`, `selected`, `fallback` | `selectedChange` |
| `wf-check-bar` | `lines` | `focus: elementId` |

Ô thông tin của khối việc có mô tả, "Cần có", "Tạo ra", tên trên sơ đồ; `retry` trống hiện 1, `maxRounds` trống hiện 5. Chữ từng mục theo spec mục 6 và bản vẽ: "AI nào làm bước này?", "Gọi AI bị lỗi thì sao?", "Bước tiếp theo" / "Chạy xong thì chuyển sang", "Xong bước này thì sao?" / "Nếu “…” → chuyển sang", "Khối này làm việc gì?". Câu có tham số là một khoá có `{name}`; thay trong component.

- [ ] **Step 1: Test hỏng:** `plainText('Tóm tắt Đạt') === 'tom tat dat'`; `groupBlocks(toPaletteEntries(DEMO_BLOCKS, 'vi', (k) => k), 'tom tat')` còn đúng khối `summary`; `toPaletteEntries` có đủ 4 khối điều khiển, `rounds` có `kind 'gateway'`; `orderRoles` đưa đang chọn lên đầu, mặc định thứ hai; `toProblemLines` dùng tên trên sơ đồ, thiếu tên thì tên khối; mỗi component: hiện đúng theo input, phát đúng output, trạng thái rỗng; số lượt dừng ở 1 và 10.
- [ ] **Step 2–4:** chạy `--include='**/flow-editor/**/*.spec.ts'`, hỏng → viết → qua.
- [ ] **Step 5:** commit `feat(workflow): cột khối và ô thông tin`

---

### Task 10: Trang chỉnh luồng

**Package:** `features/workflow/pages/flow-editor`, `core/browser`

**Files:** Create `src/app/core/browser/viewport.service.ts`, `WF/pages/flow-editor/flow-editor.page.{ts,html,css}`, `WF/pages/flow-editor/panels/editor-toolbar/` (thanh trên, kèm spec), `WF/unsaved-changes.guard.ts` (+spec); Modify `WF/workflow.module.ts`, `WF/workflow.routes.ts`, `workflow.i18n.json`; Test `viewport.service.spec.ts`, `flow-editor.page.spec.ts`

**Interfaces — Consumes:** mọi task trước. **Produces:** `ViewportService { isTabletUp: Signal<boolean>; isDesktop: Signal<boolean> }` (768px, 1280px, qua `matchMedia` từ `DOCUMENT`); `FlowEditorPage implements HasUnsavedChanges`.

Guard: chép `unsaved-changes.guard.ts` của trade-bot vào `WF/` (feature không import của feature khác; chỗ dùng thứ ba mới đưa lên `core`).

Bố cục theo spec mục 6: ≥1280px ba cột; 768–1279px cột khối và ô thông tin trong `app-drawer`; <768px `readOnly`, không có cột khối, chạm khối mở ô thông tin chỉ đọc. `readOnly` cũng bật khi không có quyền sửa. Thanh trên: Hoàn tác, Bỏ nháp (`ConfirmDialogService`), Lưu nháp, Xem file BPMN (`app-dialog` + `app-copyable-text`), Phát hành (hộp xác nhận "Chương đang chạy giữ bản cũ, chương mới dùng bản này"). Bản thử: Phát hành khoá, `app-alert` nói lý do. Đổi số lượt thì đổi luôn tên dây `over` thành "Quá {n} lượt" và tên ô dừng nối với nó. Chọn đích không nối được thì toast báo, ô chọn về giá trị cũ. Chọn điều kiện cho dây thì đặt luôn tên dây bằng nhãn điều kiện.

- [ ] **Step 1: Test hỏng** (store và editor giả): đủ ba trạng thái tải/lỗi/có dữ liệu; không quyền hoặc màn hẹp → `readOnly`, không có nút sửa; bản thử → Phát hành khoá; Lưu lấy XML từ editor rồi gọi `store.save`; `hasUnsavedChanges()` theo `isDirty`; `confirmLeave()` hỏi qua `ConfirmDialogService`; `beforeunload` gọi `preventDefault` khi có sửa; xung đột → hiện cảnh báo kèm nút tải lại, nút tải lại hỏi trước khi bỏ phần đang sửa.
- [ ] **Step 2–4:** chạy `--include='**/{flow-editor.page,viewport}*.spec.ts'`, hỏng → viết → qua.
- [ ] **Step 5:** `npm run dev`, so với bản vẽ ở 1440px, 1024px, 375px, cả sáng và tối; tắt dev server.
- [ ] **Step 6:** commit `feat(workflow): trang chỉnh luồng`

---

### Task 11: E2E và nghiệm thu

**Package:** `e2e`

**Files:** Create `e2e/workflow-flow-editor.spec.ts`

- [ ] **Step 1:** viết E2E trên bản thử, tham số `?dangerously-skip-permissions`, chọn phần tử bằng role/`data-testid` (`wf-…`; khối trên sơ đồ bằng `[data-element-id=…]`):
  - 1440px: thấy "Sơ đồ chạy được"; bấm khối chấm thấy 4 dòng "Nếu…"; giảm lượt → "Quá 4 lượt"; đổi đích "quá lượt" sang khối ghi ngữ cảnh → hiện lỗi; Hoàn tác; kéo một khối thả giữa hai khối; Lưu nháp, tải lại trang vẫn còn; Bỏ nháp; Phát hành khoá.
  - 375px: không cuộn ngang; không có cột khối và nút sửa; chạm khối đọc được thông tin.
- [ ] **Step 2:** `npm run e2e -- e2e/workflow-flow-editor.spec.ts --project=chromium --trace off` qua.
- [ ] **Step 3:** `npm run test -- --watch=false && npm run lint && npm run typecheck && npm run build-prod` — tất cả qua, không tiến trình nào còn chạy.
- [ ] **Step 4:** đối chiếu checklist review mục 16 (bên dưới), ghi kết quả từng nhóm vào báo cáo.
- [ ] **Step 5:** commit `test(workflow): e2e màn chỉnh luồng`, push nhánh. Dừng, chờ duyệt trước khi merge hay deploy.

---

## Đối chiếu checklist review (mục 16 của quy tắc FE)

| Nhóm | Kế hoạch đáp ứng ở | Lệch có chủ ý |
|---|---|---|
| Cấu trúc | 2.2, đăng ký đủ (Task 7) | thư mục `api/demo/` cho bản thử (Task 6) |
| Component | lá ở `panels/`, chỉ page đọc route | `wf-node-panel` chuyển tiếp hai output của `wf-node-routes` |
| Tên | tiền tố `wf-`, output không `on` | — |
| Dữ liệu và state | DTO dùng thẳng, store `private`, không `!` | — |
| Lỗi | API không `catchError`, không dữ liệu giả khi lỗi | — |
| Shared và thư viện | bpmn.js chỉ trong adapter (Task 5) | CSS của thư viện nạp toàn cục |
| Giao diện | token, i18n, 375px (Task 10, 11) | menu "Đổi loại khối" của bpmn.js còn tiếng Anh |
| Test | spec mỗi file, E2E 375 và 1440 | story chỉ cho component ≥ 3 trạng thái |
