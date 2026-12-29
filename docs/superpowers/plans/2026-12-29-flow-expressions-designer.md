# Flow Expressions and Designer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. Người viết code: Codex; Claude soát từng phần.

**Goal:** Điều kiện rẽ nhánh bằng biểu thức, giao diện sơ đồ theo mockup, và lỗi vĩnh viễn không còn bị thử 30 lần.

**Architecture:** mcrs phân tích biểu thức bằng bộ tính riêng ở `domain`, tính trong một service task trước gateway rồi ghi dây được chọn vào trạng thái. Web chỉ sửa thuộc tính trên dây, mcrs là bên kiểm tra khi phát hành.

**Tech Stack:** Java 21, Spring Boot, Flowable; Angular, bpmn-js.

**Spec:** `docs/superpowers/specs/2026-12-29-flow-expressions-designer-design.md`

## Global Constraints

- Cú pháp chỉ gồm `== != < <= > >= && || !`, ngoặc, chuỗi nháy kép, số nguyên, `true`, `false`.
- Biến bản đầu: `result` (chuỗi), `round` (số).
- Không JUEL cho biểu thức người dùng, không gọi hàm, không truy cập thuộc tính.
- `FlowVariables`: chỉ thêm trường; `serialVersionUID = -3059542419194338625L` giữ nguyên.
- Flow đã phát hành không bị biên dịch lại; flow dùng `dt:when` vẫn chạy.
- FE: chỉ component `app-*`, i18n vi và en, mobile-first. BE: theo `docs/standards/rules/be-code-structure-rules.md`, method ≤ 40 dòng, class ≤ 400 dòng.
- Nhánh: mcrs `feature/20261229_flow_expressions`; web tiếp tục `feature/20261229_flow_designer_server`.
- Không merge, không deploy khi chưa được duyệt. Trước mỗi lần deploy mcrs: đếm lượt đang chạy ngay lúc đó.

## Review Focus

1. Trạng thái do bản production tạo ra phải đi tiếp được sau khi thêm trường (Task 1).
2. Bước đang chạy lại vì mất kết nối không được bị đánh là lỗi vĩnh viễn (Task 2).
3. `result` là `unusable` và không biểu thức nào khớp thì đi dây "Còn lại" (Task 4).
4. Biểu thức rất dài hoặc lồng sâu bị từ chối khi phát hành, không làm tràn stack: tối đa 500 ký tự, 20 lớp (Task 3).
5. Mở flow cũ rồi lưu mà không sửa gì không làm mất khối chờ hay đổi đường đi (Task 6).

Gốc đường dẫn BE: `ai-agent-mcrs/src/main/java/com/lamld/aiAgent/modules/workflow/` (test ở cây `src/test/java` tương ứng).

---

### Task 1: Khoá tương thích trạng thái

Package `infrastructure.engine`.

**Files:** Test `FlowStateCompatibilityTest.java`; fixture `src/test/resources/flow-state/flowdata-9843907.bin`.

- [ ] Tạo fixture bằng code tại commit `9843907` (bản đang chạy): tuần tự hoá `FlowData<FlowVariables>` có đủ mọi trường khác rỗng.
- [ ] Test `loadsStateWrittenByTheRunningRelease`: đọc fixture, assert `flowKey == "translation.chapter"`, `visits.get("translate") == 2`, `route == "WAIT"`.
- [ ] `mvn test -Dtest=FlowStateCompatibilityTest` pass; commit.

### Task 2: Lỗi vĩnh viễn thì đóng lượt ngay

Packages `domain.model`, `infrastructure.engine`, `application`.

**Interfaces:** `FlowEngine.List<String> brokenRunIds()` — lượt có job đang chờ thử lại mà nguyên nhân là lỗi vĩnh viễn. `RunSweeper` xử lý như `deadRunIds()`.

Lỗi vĩnh viễn, nhận theo tên lớp trong stacktrace của job: `java.io.InvalidClassException`, `java.lang.ClassNotFoundException`, `PropertyNotFoundException`, `javax.el.ELException`. Mọi lỗi khác là tạm thời.

- [ ] Test `reportsRunWhoseStateCannotBeRead`: job lỗi `InvalidClassException` → có trong `brokenRunIds()`.
- [ ] Test `keepsRetryingWhenTheTargetIsDown`: job lỗi `ConnectException` → không có.
- [ ] Test `closesBrokenRunAsFailed` (RunSweeper): run `FAILED`, process bị `discard`.
- [ ] `mvn test` pass; commit.

### Task 3: Bộ tính biểu thức

Package `domain.expression` (không import Spring, Flowable).

**Interfaces:**
- `record FlowExpression` với `static FlowExpression parse(String source)` và `boolean matches(Map<String,Object> variables)`, `Set<String> variables()`, `Set<String> literalsComparedWith(String variable)`.
- `ExpressionException(ExpressionError error, int position)`; `enum ExpressionError { SYNTAX, UNKNOWN_VARIABLE, TYPE_MISMATCH, NOT_BOOLEAN, TOO_COMPLEX }`.

- [ ] Test: `matchesStringEquality` (`result == "pass"`); `bindsAndTighterThanOr` (`result == "a" || result == "b" && round < 1`, result `a`, round 5 → true); `comparesNumbers` (`round < 5`, 5 → false).
- [ ] Test từ chối: `foo == 1` → `UNKNOWN_VARIABLE`; `round == "1"` → `TYPE_MISMATCH`; `round` → `NOT_BOOLEAN`; `result.length()` → `SYNTAX`; 501 ký tự và 21 lớp ngoặc → `TOO_COMPLEX`.
- [ ] Viết parser đệ quy xuống; pass; commit.

### Task 4: Dây có điều kiện, kiểm tra và chạy

Packages `domain.model`, `domain.validation`, `infrastructure.bpmn`, `infrastructure.engine`.

**Interfaces:**
- XML: `dt:condition`, `dt:order` trên `sequenceFlow`; thuộc tính BPMN `default` trên gateway.
- `record FlowEdge(String id, String source, String target, String when, String condition, Integer order, boolean isDefault)`, giữ constructor 4 tham số.
- `ProblemCode`: `EXPRESSION_INVALID`, `EXPRESSION_UNKNOWN_VARIABLE`, `EXPRESSION_TYPE`, `EXPRESSION_UNKNOWN_RESULT`, `DEFAULT_MISSING`. Lỗi của dây trỏ vào id dây.
- Khối rẽ nhánh có `condition` hoặc `default`: biên dịch thêm service task đồng bộ `taskEvaluate_<gateway>` (`evaluateBranchDelegate`) ghi `FlowVariables.branch = <edgeId>`; điều kiện gateway là `branch == '<edgeId>'`. Khối chỉ có `dt:when` biên dịch như cũ. Trộn hai kiểu trong một khối là `EXPRESSION_INVALID`.

- [ ] Test validator: mỗi mã lỗi một case; flow production hiện tại (`dt:when`) vẫn không có lỗi.
- [ ] Test `takesTheFirstMatchingEdgeByOrder`, `takesTheDefaultWhenNothingMatches` (result `unusable`).
- [ ] Test engine `runsAFlowRoutedByExpressions`: flow pass và fail đi đúng nút cuối.
- [ ] Task 1 vẫn pass; `mvn test` pass; commit.

### Task 5: Web đọc, ghi điều kiện

Repo `dev-tool-web`. `shared/ui/patterns/bpmn-editor`, `features/workflow`. Bắt đầu sau khi nhánh nối máy chủ đã được soát.

**Interfaces:** `FlowEdge` phía web thêm `condition`, `order`, `isDefault`; `FlowEdgePatch` tương ứng; `updateEdge` ghi `dt:condition`, `dt:order`, `default`.

- [ ] Spec: ghi rồi đọc lại XML giữ đủ ba thuộc tính; mở flow `dt:when` rồi lưu không sửa giữ nguyên nội dung.
- [ ] Spec: mã lỗi mới hiện thông báo vi/en tại đúng dây.
- [ ] Pass; commit.

### Task 6: Giao diện theo mockup

`features/workflow/pages/flow-editor` và `panels/`.

- [ ] Panel rẽ nhánh: một ô biểu thức mỗi dây, tên đích là chữ, nút lên/xuống, chip `result`, `round`, mẫu "Theo kết quả chấm" (select). Bỏ select đích trong `node-routes` và `edge-panel`.
- [ ] Panel khối AI: model, mốc thử lại, thời gian chờ đều là `app-select`; bỏ ô tìm model và dãy nút.
- [ ] `block-palette`: một dòng mỗi khối có biểu tượng, hai nhóm "Dùng AI" và "Điều khiển", mô tả khi rê chuột và khi focus bàn phím, "Chờ model" mờ khi đã có; ẩn palette của bpmn-js.
- [ ] Màn hẹp: hai cột bên thành ngăn kéo (`app-drawer`).
- [ ] Spec cho từng panel, gồm chế độ chỉ đọc; `npm test`, typecheck, build pass; chụp màn hình desktop và mobile so với mockup; commit.

## Đối chiếu checklist mục 12

- Đúng tầng: parser ở `domain.expression` không import framework; delegate và BPMN ở `infrastructure`.
- Trạng thái và loại lỗi là `enum`; dữ liệu có hình dạng là `record`.
- Không thêm endpoint, repository hay thư viện ngoài.
- Lỗi phát hành đi qua `FlowProblem` sẵn có.
- Unit test cho mọi domain và service mới hoặc sửa.
