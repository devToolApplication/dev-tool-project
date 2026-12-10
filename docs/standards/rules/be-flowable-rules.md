# Quy tắc thiết kế flow (Flowable) cho service

> Mục tiêu: **mọi service dùng Flowable viết flow theo cùng một khuôn: cùng cách đặt tên, cùng cấu trúc biến, cùng cách báo lỗi, cùng dạng message ra vào, để đọc, vận hành và kiểm thử một flow của service này không phải học lại.**
> **PHẢI** = bắt buộc, review sẽ chặn. **NÊN** = mặc định, được lệch nếu ghi lý do trong PR. **[Đề xuất]** = chưa chủ dự án chốt, làm theo khi triển khai nhưng có thể đổi.
> Áp dụng cho mọi service Java dùng Flowable (hiện có `ai-agent-mcrs`). Phần chung được đưa vào module `core-flowable` của core lib Java (mục 12). Ví dụ lấy từ `ai-agent-mcrs` (`modules/workflowprocess`, `modules/usertask`).
> Liên quan: `rules/be-code-structure-rules.md`, `rules/be-keycloak-authorization-rules.md` (đặt tên mã lỗi và tiền tố), `rules/deployment-k8s-rules.md`, `specs/2026-12-03-core-lib-starters-design.md`.

---

## Mục lục

1. [Nguyên tắc](#1-nguyên-tắc)
2. [Cấu hình engine](#2-cấu-hình-engine)
3. [Biến của process](#3-biến-của-process)
4. [Đặt tên](#4-đặt-tên)
5. [Delegate (service task)](#5-delegate-service-task)
6. [Lỗi và thông báo lỗi](#6-lỗi-và-thông-báo-lỗi)
7. [User task](#7-user-task)
8. [Message, signal và sự kiện ra ngoài](#8-message-signal-và-sự-kiện-ra-ngoài)
9. [Async, retry, timeout](#9-async-retry-timeout)
10. [Vận hành: log, correlationId, versioning](#10-vận-hành-log-correlationid-versioning)
11. [Test](#11-test)
12. [Việc core-flowable phải hỗ trợ](#12-việc-core-flowable-phải-hỗ-trợ)
13. [Chuyển flow hiện có](#13-chuyển-flow-hiện-có)
14. [Checklist review](#14-checklist-review)

---

## 1. Nguyên tắc

1. **Flow chỉ điều phối, nghiệp vụ nằm trong service Spring.** Delegate mỏng: nạp dữ liệu, gọi một service ứng dụng, ghi kết quả. Không đặt nghiệp vụ trong biểu thức BPMN hay trong delegate.
2. **Một biến gốc.** Dữ liệu của flow nằm trong một biến `flowData` có kiểu (mục 3), không rải hàng chục biến rời.
3. **Một khuôn lỗi.** Mọi lỗi flow có `code`, `stage`, `message`, ghi vào cùng một chỗ (mục 6).
4. **Tên là hợp đồng.** Process key, message, mã lỗi, `formKey` đổi tên là đổi hợp đồng với flow đang chạy và với client. Đặt đúng một lần (mục 4).
5. **Không tự dựng engine.** Dùng starter của Flowable và cấu hình qua `core-flowable`. Không viết lại `ProcessEngineConfiguration`, `DataSource`, `TransactionManager` trong service.
6. **Flow phải test được tự động.** Mọi file BPMN có test chạy trên engine in-memory và test kiểm tra quy tắc tên (mục 11).

---

## 2. Cấu hình engine

1. **PHẢI** dùng `flowable-spring-boot-starter-process` thông qua `core-flowable`; phiên bản Flowable khóa một chỗ trong `core-parent`. Service không tự khai báo version.
2. **PHẢI** bật bằng **một** cờ `workflow.flowable.enabled`. Cấm giữ thêm cờ thứ hai cho cùng việc (hiện `ai-agent-mcrs` có cả `flowable.process.enabled` và `workflow.flowable.enabled`, cùng đọc `WORKFLOW_FLOWABLE_ENABLED`).
3. **PHẢI** dùng DB Flowable **riêng của service** (không dùng chung schema giữa các service). Khai báo bằng `workflow.flowable.datasource.*` (host, port, database, username, password, pool). `core-flowable` dựng bean `DataSource` đánh `@Primary` (Flowable 7 không có `@FlowableDataSource`, engine lấy DataSource primary), nên service bật Flowable không dùng thêm DataSource JDBC khác; service không tự dựng pool Hikari.
4. **PHẢI** để mật khẩu DB ở Secret của service (`<service>-secret`), không commit (xem `deployment-k8s-rules.md`).
5. **PHẢI** tắt module Flowable không dùng (`cmmn`, `dmn`, `eventregistry`, `idm`) mặc định; chỉ bật khi có lý do ghi trong PR. Nối quyền người dùng với Keycloak, không dùng IDM của Flowable.
6. **NÊN** `database-schema-update=true` ở dev; môi trường chạy thật dùng chiến lược migrate đã chốt trong rule deploy. Cấu hình qua `flowable.*`, không qua thuộc tính tự đặt.
7. File BPMN nằm ở `src/main/resources/processes/*.bpmn20.xml`. Một file một process chính; subprocess dùng `callActivity`.

---

## 3. Biến của process

1. **PHẢI** có đúng một biến gốc tên `flowData` kiểu `FlowData<T extends BaseVariableData>`:

   ```java
   FlowData<KocDiscoveryVariableData> data = FlowableDataUtil.getFlowData(execution, KocDiscoveryVariableData.class);
   ```

   - `commonData` (`CommonFlowData`): phần **chung mọi service**.
   - `variableData` (`T`): phần **riêng nghiệp vụ**, mỗi flow một lớp.
2. **PHẢI** giữ `CommonFlowData` chuẩn, thêm trường mới vào core chứ không vào service:

   | Trường | Ý nghĩa |
   |---|---|
   | `workflowRunId` | Id lần chạy do service quản lý (khác `processInstanceId`) |
   | `workflowDefinitionId` | Id định nghĩa flow trong service |
   | `businessKey` | Khóa nghiệp vụ, dùng để correlate message (mục 8) |
   | `creator` | Người hoặc service account khởi chạy |
   | `approverAssignee` | Người xử lý user task mặc định |
   | `status` | Trạng thái flow (`enum`, mục 3.5) |
   | `startedAt` | Thời điểm bắt đầu |
   | `lastErrorStage`, `lastErrorCode`, `lastErrorMessage`, `lastErrorAtRound` | Lỗi gần nhất (mục 6) |
3. **PHẢI** để `variableData` và mọi thứ trong `flowData` là `Serializable` hoặc JSON ổn định, có `serialVersionUID`/tương thích ngược. Đổi cấu trúc phải tính đến flow đang chạy (mục 13).
4. **PHẢI** gọi biến nội bộ của engine bằng tiền tố `_` (`_runInput`). Không dùng tiền tố `_` cho biến nghiệp vụ.
5. **PHẢI** dùng `enum` cho trạng thái và quyết định (`DiscoveryDecision.FIND_MORE`), không dùng chuỗi rời như `DECISION_FIND_MORE`.
6. **PHẢI** đặt tên biến trong biểu thức BPMN qua hằng, không gõ lặp chuỗi. Hằng **chung** nằm ở `core-flowable`; hằng **nghiệp vụ** nằm ở service. Cấm một file hằng trộn cả hai (hiện `FlowableAiWorkflowConstants` lẫn biến chung với biến KOC).
7. **NÊN** không đưa dữ liệu lớn vào biến process (danh sách hàng nghìn phần tử, JSON thô). Lưu ở Mongo, giữ id trong `variableData`.
8. **PHẢI** không đưa bí mật (token, mật khẩu, cookie đăng nhập) vào biến process vì chúng được lưu vào bảng lịch sử.

---

## 4. Đặt tên

| Đối tượng | Quy tắc | Ví dụ |
|---|---|---|
| Process key | `<service>.<miền>.<tên>`, chữ thường, dấu chấm | `aiAgent.koc.discovery` |
| Subprocess key | Như process, thêm hậu tố `.sub` | `aiAgent.facebook.login.sub` |
| ID phần tử | Tiền tố theo loại: `task`, `userTask`, `call`, `gw`, `evt`, `flow`; theo sau là động từ + danh từ | `taskSubmitAi`, `gwHasNewCandidates` |
| Delegate bean | `<động từ><danh từ>Delegate` | `saveKocCandidatesDelegate` |
| Message | `<SERVICE>.<MIỀN>.<SỰ_KIỆN>` viết hoa | `AI_AGENT.KOC.CANDIDATES_APPROVED` |
| Signal | Như message, thêm tiền tố `SIGNAL.` khi phát cho nhiều flow | `SIGNAL.AI_AGENT.CAMPAIGN_STOPPED` |
| Mã lỗi | `<SERVICE>_<MIỀN>_<LÝ_DO>` | `AI_AGENT_FB_LOGIN_REQUIRED` |
| `formKey` | `UPPER_SNAKE`, duy nhất toàn service | `KOC_CANDIDATE_APPROVAL` |
| Stage lỗi | `UPPER_SNAKE` ngắn, một tập hằng của flow | `SEARCH`, `REVIEW` |

1. **PHẢI** đặt tên theo bảng. Process key đổi là flow mới (mục 13).
2. **PHẢI** viết `name` của phần tử bằng tiếng Việt hoặc tiếng Anh nhất quán trong một flow, mô tả **việc làm**, không mô tả cách làm.
3. Mã lỗi dùng cùng tiền tố service với role Keycloak để dễ lần theo log.

---

## 5. Delegate (service task)

1. **PHẢI** gọi delegate bằng `flowable:delegateExpression="${xxxDelegate}"` (bean Spring). Cấm `flowable:class` và `flowable:expression` gọi nghiệp vụ.
2. **PHẢI** kế thừa `AbstractWorkflowDelegate<T>` của core. Lớp này làm thay mọi delegate:
   - nạp `FlowData<T>`;
   - gọi `doExecute(execution, flowData)` do delegate cài;
   - lưu lại `flowData`;
   - log vào/ra kèm `processInstanceId`, `businessKey`, `correlationId` (mục 10);
   - bắt ngoại lệ theo mục 6.
3. **PHẢI** để delegate chỉ gọi **một** service ứng dụng. Logic điều kiện, lặp, gọi ngoài nằm trong service ứng dụng để test được mà không cần engine.
4. **PHẢI** để delegate **không giữ trạng thái** (singleton Spring). Mọi dữ liệu qua `flowData`.
5. **PHẢI** không bắt `Exception` chung rồi nuốt. Lỗi không rõ phải để engine ghi nhận và retry (mục 6, 9).
6. **PHẢI** để delegate idempotent: chạy lại sau retry không tạo bản ghi trùng (dùng khóa tự nhiên như `workflowRunId` + `stage`).
7. Tham số cố định đặt bằng `<flowable:field>` (kiểu `Expression`); đọc qua helper của core theo thứ tự biến process, rồi expression, rồi mặc định (thay cho `FlowableExpressionUtil.resolveString`).
8. **PHẢI** không gọi `RuntimeService` bên trong delegate để chạy tiếp hay kết thúc flow. Việc rẽ nhánh dùng gateway và biến.

---

## 6. Lỗi và thông báo lỗi

1. **PHẢI** phân hai loại:
   - **Lỗi nghiệp vụ** (đoán trước được, flow có nhánh xử lý): ném `WorkflowException(code, stage, message)`; `AbstractWorkflowDelegate` chuyển thành `BpmnError(code)` để `boundaryEvent` bắt.
   - **Lỗi kỹ thuật** (mạng, DB, lỗi chưa rõ): để ngoại lệ lan lên, engine retry (mục 9).
2. **PHẢI** ghi lỗi vào `commonData.lastError*` theo một khuôn duy nhất. Cấm các cặp biến lỗi riêng cho từng bước (`searchErrorCode`, `reviewErrorCode`...); dùng `lastErrorStage` để phân biệt.
3. **PHẢI** để `lastErrorMessage` là thông điệp **an toàn để hiển thị** cho người vận hành: không chứa token, đường dẫn nội bộ, stack trace. Chi tiết kỹ thuật chỉ vào log.
4. **PHẢI** có `boundaryEvent` bắt lỗi nghiệp vụ cho mọi service task gọi hệ thống ngoài, dẫn tới nhánh: thử lại, chuyển user task, hoặc kết thúc ở trạng thái `FAILED`. Cấm để lỗi nghiệp vụ trôi ra ngoài flow.
5. **PHẢI** có một trạng thái cuối `FAILED` rõ ràng; `commonData.status` luôn cập nhật khi vào trạng thái cuối.
6. `WorkflowException` khai báo `retryable` (có nên thử lại hay không). Mặc định `false` cho lỗi nghiệp vụ.
7. Lỗi trả ra API (admin xem flow) dùng cùng envelope lỗi của core (`NotFoundException`, `ConflictException`...) và `<Service>ErrorCode`. Không trả thẳng `lastErrorMessage` nếu chưa qua bước lọc ở mục 6.3.

---

## 7. User task

1. **PHẢI** khai báo `flowable:formKey` cho mọi `userTask`, và `formKey` phải được đăng ký ở service qua `FormKeyProjector` + `ActionMapper` (mẫu: `GenericApprovalProjector`, `KocCandidateApprovalActionMapper`).
2. **PHẢI** để `Projector` chuyển dữ liệu flow thành **nội dung hiển thị** cho form; `ActionMapper` chuyển **hành động của người dùng** (`approve`, `reject`, `findMore`...) thành biến flow. Cấm form hay API ghi thẳng biến process.
3. **PHẢI** lấy assignee từ `${flowData.commonData.approverAssignee}` hoặc candidate group có tiền tố domain (khớp role Keycloak, rule Keycloak mục 3). Cấm gán cứng tên người dùng trong BPMN.
4. **PHẢI** kiểm tra quyền người xử lý ở API user task (rule Keycloak mục 5) **và** kiểm tra người đó là assignee/candidate. Có test 401, 403, 2xx (rule Keycloak mục 11).
5. **PHẢI** có hành động `invalid`/hết hạn rõ ràng. Khi nhận hành động không hợp lệ thì đi nhánh `FAILED` có mã lỗi, không bỏ qua im lặng.
6. **NÊN** đặt `dueDate` (timeout) cho user task chờ người; hết hạn phát sự kiện `USER_TASK_OVERDUE` (mục 8).

---

## 8. Message, signal và sự kiện ra ngoài

### 8.1. Message và signal trong BPMN

1. **PHẢI** dùng **message** khi gửi tới **một** process instance cụ thể (correlate bằng `businessKey` + tên message). Dùng **signal** chỉ khi cần phát cho nhiều flow; signal nhạy cảm nên mặc định phạm vi `processInstance`.
2. **PHẢI** khai báo `message` và `signal` ở phần `<definitions>` với tên theo mục 4. Cấm tên nằm rải trong code Java dưới dạng chuỗi.
3. **PHẢI** correlate qua API chuẩn của core (`WorkflowMessageService.correlate(messageName, businessKey, variables)`), không gọi `RuntimeService.messageEventReceived` rải rác.
4. **PHẢI** để message mang biến theo cấu trúc đã định (mục 3), không đẩy biến lẻ tùy ý.

### 8.2. Sự kiện ra ngoài (Kafka) **[Đề xuất]**

1. Một listener toàn cục (`FlowableEventListener` trong `core-flowable`) phát `WorkflowEvent` qua `core-kafka`, topic `workflow.<service>.events`:

   ```json
   {
     "eventId": "uuid",
     "type": "PROCESS_STARTED | PROCESS_COMPLETED | PROCESS_FAILED | USER_TASK_CREATED | USER_TASK_COMPLETED | USER_TASK_OVERDUE | JOB_FAILED",
     "service": "ai-agent-mcrs",
     "processKey": "aiAgent.koc.discovery",
     "processInstanceId": "…",
     "businessKey": "…",
     "correlationId": "…",
     "occurredAt": "2026-12-10T10:00:00Z",
     "payload": { }
   }
   ```
2. **PHẢI** có `eventId` (idempotency cho consumer), `correlationId` và `occurredAt` (UTC). `payload` không chứa bí mật và không chứa nguyên `flowData`.
3. **PHẢI** phát sự kiện **sau khi giao dịch engine commit** (không phát khi rollback).
4. Lệnh **vào** (`WorkflowCommand`: correlate message, hoàn tất user task) đi qua REST có xác thực (rule Keycloak), không qua Kafka mở cho mọi người gửi. Service gọi service dùng service account (rule Keycloak mục 7).

---

## 9. Async, retry, timeout

1. **PHẢI** đặt `flowable:async="true"` cho service task gọi hệ thống ngoài (HTTP, AI, DB khác), để lỗi không làm rollback cả giao dịch người dùng.
2. **PHẢI** dùng chính sách retry **chung** của core (mặc định `R3/PT30S`, đổi được bằng `workflow.flowable.retry-cycle`). Cấm tự đặt retry tùy ý trong từng task nếu không có lý do ghi trong PR.
3. **PHẢI** xử lý job hết retry: phát sự kiện `JOB_FAILED` và chuyển flow sang `FAILED` hoặc user task xử lý tay. Không để job chết âm thầm trong bảng job lỗi.
4. **NÊN** có `timerBoundaryEvent` cho bước chờ ngoài (AI trả lời, người duyệt) để không treo vô hạn.
5. `callActivity` dùng `inheritVariables="true"` **chỉ** khi subprocess dùng chung `flowData`; ngược lại truyền biến tường minh bằng `in`/`out`.
6. Số thread async executor cấu hình qua `flowable.async-executor.*` và ghi trong cấu hình deploy; không đặt cứng trong code.

---

## 10. Vận hành: log, correlationId, versioning

1. **PHẢI** truyền `correlationId` (lấy từ `RequestFilter`, header `X-Correlation-Id`) vào biến `_correlationId` khi khởi chạy flow và đặt vào MDC trong mọi delegate/job, để log của delegate chạy bởi job vẫn cùng id với request khởi tạo.
2. **PHẢI** log mỗi bước vào/ra delegate ở mức `info` có `processKey`, `activityId`, `businessKey`. Cấm bật `org.flowable: debug` ở môi trường chạy thật (hiện `application.yml` đang bật `debug`).
3. **PHẢI** có chính sách phiên bản định nghĩa flow: đổi BPMN tạo **phiên bản mới**; flow đang chạy tiếp tục theo bản cũ. Khi đổi cấu trúc `flowData` hoặc tên biến, phải tương thích ngược hoặc có kế hoạch di chuyển (mục 13).
4. **NÊN** đặt mức history phù hợp (`audit` mặc định); chỉ bật `full` khi cần điều tra và có kế hoạch dọn dữ liệu.
5. **NÊN** có job dọn dữ liệu lịch sử quá hạn (theo thời gian giữ do vận hành chốt).
6. **NÊN** xuất metric: số flow chạy, hoàn tất, lỗi, thời gian trung bình theo `processKey`.

---

## 11. Test

1. **PHẢI** có test engine in-memory cho từng process (mẫu hiện có: `FlowableInMemoryEngineContractTest`, `FlowableTestEnvironment`), kiểm tra tối thiểu: đường chính hoàn tất, một nhánh lỗi nghiệp vụ, một nhánh user task.
2. **PHẢI** có test của từng delegate với `DelegateExecution` giả (mẫu hiện có `*DelegateTest`).
3. **PHẢI** chạy bộ **test kiểm tra quy tắc BPMN** (`BpmnRulesContractTest` của `core-flowable/test`) trên mọi file trong `processes/`:
   - process key, ID phần tử, message, signal, mã lỗi đúng mẫu mục 4;
   - mọi `delegateExpression` trỏ tới bean tồn tại và kế thừa `AbstractWorkflowDelegate`;
   - không có `flowable:class`;
   - mọi `userTask` có `formKey` đã đăng ký;
   - service task gọi ngoài có `async="true"`;
   - mọi service task gọi ngoài có `boundaryEvent` lỗi (mục 6.4).
4. **PHẢI** có test tương thích: nạp `flowData` đã serialize ở phiên bản trước vẫn đọc được (`FlowableVersionCoexistenceContractTest` là mẫu).
5. Test chạy với Postgres thật (live) đặt trong profile Maven riêng (`live-flowable-tests`), không chạy mặc định.

---

## 12. Việc core-flowable phải hỗ trợ

Module `core-flowable` trong `develop-tool-core-lib`, package `vn.devTool.core.flowable`:

| Thành phần | Nội dung |
|---|---|
| `config` | Dependency Flowable, bean `DataSource` `@Primary` bind từ `workflow.flowable.datasource.*`, `EngineConfigurationConfigurer`, một cờ `workflow.flowable.enabled`, auto-config |
| `model` | `FlowData<T>`, `CommonFlowData`, `BaseVariableData` |
| `delegate` | `AbstractWorkflowDelegate<T>`, helper đọc `Expression` (thay `FlowableExpressionUtil`) |
| `error` | `WorkflowException`, ánh xạ sang `BpmnError` |
| `event` | `FlowableEventListener`, `WorkflowEvent` **[Đề xuất]**, `WorkflowMessageService` |
| `usertask` | `FormKeyProjector`, `ActionMapper`, registry `formKey` |
| `test` | `FlowableTestEnvironment`, `BpmnRulesContractTest`, fixture BPMN |

Ở lại trong từng service: delegate nghiệp vụ, lớp `variableData`, hằng nghiệp vụ, file BPMN, `Projector`/`ActionMapper` cụ thể.

**Ghi chú:** chỉ tách vào core những gì thật sự dùng chung. Phần cấu hình engine thay bằng cấu hình chuẩn của starter; hai util hiện tại (`FlowableDataUtil`, `FlowableExpressionUtil`) dùng kiểu domain của service nên được tổng quát hóa qua `FlowData<T>` thay vì chuyển nguyên bản.

---

## 13. Chuyển flow hiện có

Đổi tên process key, biến hay `flowData` làm hỏng flow **đang chạy**. Thứ tự an toàn:

1. **Flow mới** theo rule này ngay. **Flow cũ** giữ nguyên tên cho tới khi hết instance đang chạy.
2. Đổi tên: tạo bản BPMN mới với key mới, chạy song song với bản cũ, dừng nhận instance mới ở bản cũ, chờ hết instance cũ rồi mới xóa.
3. Đổi cấu trúc `flowData`: thêm trường mới (không xóa, không đổi kiểu); chỉ xóa trường cũ khi không còn instance dùng. Có test tương thích (mục 11.4).
4. Chuyển hằng: tách `FlowableAiWorkflowConstants` thành hằng chung (core) và hằng KOC (service) mà **không đổi giá trị chuỗi** ở bước này, chỉ đổi nơi khai báo.
5. Cấu hình: bỏ `FlowableConfiguration`, `FlowableProperties` tự dựng, dùng `core-flowable`; giữ nguyên tên biến môi trường `FLOWABLE_DB_*` để không phải đổi Secret.

---

## 14. Checklist review

- [ ] Cấu hình engine qua `core-flowable`; một cờ bật tắt; DB Flowable riêng; mật khẩu ở Secret (mục 2)
- [ ] Một biến gốc `flowData`; không có bí mật và dữ liệu lớn trong biến (mục 3)
- [ ] Process key, ID, message, mã lỗi, `formKey` đúng bảng đặt tên (mục 4)
- [ ] Delegate kế thừa `AbstractWorkflowDelegate`, mỏng, idempotent, không giữ trạng thái (mục 5)
- [ ] Lỗi nghiệp vụ có `boundaryEvent`; lỗi ghi `lastError*`; thông điệp lỗi an toàn (mục 6)
- [ ] User task có `formKey` đã đăng ký, `Projector`, `ActionMapper`, kiểm tra quyền và assignee, test 401/403/2xx (mục 7)
- [ ] Message correlate qua `WorkflowMessageService`; sự kiện ra ngoài có `eventId`, `correlationId` (mục 8)
- [ ] Task gọi ngoài `async`, retry chung, job hết retry được xử lý (mục 9)
- [ ] `correlationId` truyền vào flow; không bật `debug` ở môi trường chạy thật; có chính sách phiên bản (mục 10)
- [ ] Có test engine, test delegate, test quy tắc BPMN, test tương thích (mục 11)
- [ ] Việc chuyển flow cũ theo mục 13, không đổi tên làm hỏng instance đang chạy
