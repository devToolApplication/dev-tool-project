# GPU Rental Sub Processes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Thuê máy và huỷ máy thành hai sub process dùng chung; luồng audio gọi chúng bằng `callActivity`.

**Architecture:** `aiAgent.gpu.audio` → `aiAgent.gpu.rent.sub` → `aiAgent.gpu.release.sub`. Ba process dùng chung biến `flowData`. Nghiệp vụ nằm trong `modules/gpujob/application`, delegate chỉ gọi một service.

**Tech Stack:** Java 21, Spring Boot 3, Flowable 7, JUnit 5 + AssertJ, engine H2 in-memory. Repo `ai-agent-mcrs`.

**Spec:** `docs/superpowers/specs/2027-01-01-gpu-rental-subflows-design.md` (repo `dev-tool-project`)

## Trạng thái

| Task | Test đỏ | Code xanh |
|---|---|---|
| 1. Bước huỷ máy | 4c5d9d6 | 10d28a2 |
| 2. Ba luồng BPMN | 5cb54d2 | 5d53ca5 |
| 3. Job chết trong luồng con | 94d1d7d | fb2e7c5 |

Code ở nhánh `feature/20270101_gpu_rental_subflows` của `ai-agent-mcrs` (đã push, chưa merge). E2E dưới máy PASS 3 kịch bản (evidence/gpu-rental-subflows/20270101-local); đã merge và deploy (xem cuối file).

## Global Constraints

- Nhánh `feature/20270101_gpu_rental_subflows`, tách từ `origin/master`.
- Process key: `aiAgent.gpu.audio` (giữ nguyên), `aiAgent.gpu.rent.sub`, `aiAgent.gpu.release.sub`. File: `processes/gpu-audio.bpmn20.xml`, `gpu-rent.bpmn20.xml`, `gpu-release.bpmn20.xml`.
- Giữ nguyên: `PT10M`, `PT24H`, `PT30S`, `PT30M`, `PT15S`, `PT60M`, `batchSize` 8, `maxAttempts` 2, `maxSilences` 3, tối đa 2 máy, retry `R3/PT30S`, các chuỗi lỗi `No machine available for 24 hours` và `Machine stopped answering`.
- Huỷ lỗi: thử 3 lần, cách nhau `PT30S`, log `GPU_RELEASE_FAILED`, không làm job thất bại.
- `GpuJobVariables` không đổi (flow đang chạy lưu instance đã serialize).
- Service task gọi ngoài: `flowable:async="true"`, chỉ `delegateExpression`, delegate kế thừa `GpuJobDelegate`.
- Không deploy khi còn document `gpu_job` có `status: RUNNING`.

## Review Focus

- Hai job cùng loại xong gần như cùng lúc: cả hai đã `DONE` nên cả hai gọi huỷ; lần sau lỗi không được làm job thất bại.
- Bước bỏ máy chạy lại sau retry: `lostMachines` không được tăng hai lần.
- Lô không còn chương hợp lệ: không thuê, không huỷ máy.
- Còn job cùng loại đang chờ máy (chưa có `rentalId`): job xong không được huỷ máy.
- Bỏ job chết: không còn process instance con mồ côi.

## File

Gốc `src/main/java/com/lamld/aiAgent/modules/gpujob/`.

| File | Việc |
|---|---|
| `domain/type/ReleaseState.java` | mới |
| `application/GpuReleaseSteps.java` | mới: quyết định và huỷ máy |
| `application/GpuMachines.java` | `lose` thành `forget`, không gọi `tool-mcrs` |
| `application/GpuJobRentalSteps.java`, `GpuJobWorkSteps.java` | chỉ báo `LOST`, bỏ phụ thuộc `GpuMachines` |
| `infrastructure/engine/ReleaseMachineDelegate.java`, `ForgetMachineDelegate.java` | mới |
| `infrastructure/engine/FlowableGpuFlowEngine.java` | `isDead` xét luồng con |
| `src/main/resources/processes/*` | một file sửa, hai file mới |

---

### Task 1: Bước huỷ máy (AC-02, AC-06)

**Files:** Create `domain/type/ReleaseState.java`, `application/GpuReleaseSteps.java`; Modify test fixture `testing/World.java`; Test `application/GpuReleaseStepsTest.java`.

**Interfaces:**
- Produces: `enum ReleaseState { KEPT, RELEASED, FAILED }`; `ReleaseState GpuReleaseSteps.release(String jobId, boolean broken)`; constructor `GpuReleaseSteps(GpuJobRepository jobs, GpuRentalPort rentals)`; `World.releaseSteps`, `boolean World.releaseFails`.

- [ ] **Step 1: Viết test đỏ** (khung `GpuReleaseSteps` ném `UnsupportedOperationException` để compile). `World.rentalPort.release` ném `IllegalStateException` khi `releaseFails`. Mỗi test chuẩn bị job `j` loại `World.TYPE` đã thuê `rental-1`.

| Test | Chuẩn bị | Mong đợi |
|---|---|---|
| `releasesWhenNoOtherJobOfTheType` | job khác cùng loại ở `DONE`, job loại khác ở `RUNNING` | `RELEASED`, `released` = `["rental-1"]` |
| `keepsWhileAnotherJobOfTheTypeRuns` | job khác cùng loại `RUNNING` chưa có `rentalId` | `KEPT`, `released` rỗng |
| `keepsWhileAnotherJobOfTheTypeIsNew` | job khác cùng loại `NEW` | `KEPT`, `released` rỗng |
| `releasesABrokenMachineEvenWhenShared` | job khác cùng loại `RUNNING`, `broken = true` | `RELEASED` |
| `reportsAFailedRelease` | `releaseFails = true` | `FAILED`, không ném lỗi |
| `keepsWhenTheJobHoldsNoMachine` | job chưa thuê | `KEPT`, `released` rỗng |

- [ ] **Step 2:** `mvn -q -o test -Dtest=GpuReleaseStepsTest` → FAIL vì `UnsupportedOperationException`. Commit `test: huỷ máy chỉ khi không job nào cần`.
- [ ] **Step 3:** Viết `release`: không có `rentalId` → `KEPT`; không `broken` và `findByStatus(NEW)` hoặc `findByStatus(RUNNING)` có job khác `id`, cùng `llmType` → `KEPT`; còn lại gọi `rentals.release`, `RuntimeException` → log `GPU_RELEASE_FAILED` kèm exception, trả `FAILED`. Không sửa job.
- [ ] **Step 4:** `mvn -q -o clean test` → 0 fail. Commit `feat: bước huỷ máy`.

### Task 2: Ba luồng BPMN (AC-01, AC-03, AC-04, AC-05, AC-06, AC-08)

**Files:** Modify `processes/gpu-audio.bpmn20.xml`, `GpuMachines`, `GpuJobRentalSteps`, `GpuJobWorkSteps`, `CheckMachineDelegate`; Create `gpu-rent.bpmn20.xml`, `gpu-release.bpmn20.xml`, `ReleaseMachineDelegate`, `ForgetMachineDelegate`; Test `GpuAudioFlowTest`, `GpuJobStepsTest`, `World`, `WorkStepsAssembler`, `WorkStepsFactory`.

**Interfaces:**
- Consumes: `GpuReleaseSteps.release(jobId, broken)`.
- Produces: `GpuMachines(GpuJobRepository, AudioRecordRepository, Clock)`, `void forget(String jobId)`; bean `releaseMachineDelegate`, `forgetMachineDelegate`.
- Biến trong luồng huỷ: `brokenMachine` (Boolean, cha truyền vào), `releaseState` (String, tên `ReleaseState`), `releaseAttempts` (Integer). Dùng `setVariable`, không dùng biến local.

- [ ] **Step 1: Sửa test cho đỏ.** Những assertion sau đổi vì **hành vi đổi theo spec**, không phải nới lỏng:
  - `happyPathTwoBatches`: `released` = `["rental-1"]` (trước là rỗng).
  - `GpuJobStepsTest`: `checkMachine` và các bước `submit`/`poll`/`save` trả `LOST` mà `released` rỗng và `lostMachines` chưa đổi; test cho `lose` chuyển sang `forget` (cùng cách tính số lần thử).
  - `everyDelegateExpressionHasABean`: đọc cả ba file; số lần xuất hiện: audio 7, rent 3, release 1.
  - `GpuAudioFlowTest.start`: deploy cả ba file, thêm bean `releaseMachineDelegate`, `forgetMachineDelegate`.

  Test mới:

| Test | Chuẩn bị | Mong đợi |
|---|---|---|
| `keepsTheMachineForAnotherJobOfTheType` | thêm job `k` cùng loại `RUNNING` | job `j` `DONE`, `released` rỗng |
| `aFailingReleaseDoesNotFailTheJob` | `releaseFails = true`, đếm lần gọi `release` | `DONE`, gọi đúng 3 lần |
| `aLostMachineIsReleasedAndReplaced` | worker báo mất một lần rồi trả lời lại | chương `DONE`, `released` = `["rental-1","rental-2"]`, `lostMachines` = 1 |
| `forgetTwiceCountsOneLoss` (ở `GpuJobStepsTest`) | gọi `forget("j")` hai lần | `lostMachines` = 1 |

- [ ] **Step 2:** `mvn -q -o test -Dtest='Gpu*Test'` → FAIL ở assertion. Commit `test: audio gọi sub process thuê và huỷ máy`.
- [ ] **Step 3: Java.** `forget` = `lose` hiện tại bỏ phần `rentals.release`, trả về ngay khi `rentalId == null`. `checkMachine`, `lost`, `workLost` chỉ trả trạng thái. `ReleaseMachineDelegate` gọi `release(jobId, brokenMachine)`, ghi `releaseState`, tăng `releaseAttempts`. `ForgetMachineDelegate` gọi `forget(jobId)`.
- [ ] **Step 4: BPMN** theo ba hình trong spec, có đủ `bpmndi` như file hiện tại.
  - `gpu-release`: `taskReleaseMachine` → `gwReleased`: `releaseState == 'FAILED' && releaseAttempts < 3` → timer `PT30S` → lại `taskReleaseMachine`; còn lại → end. Việc "máy hỏng?" và "job khác đang dùng?" trong hình nằm trong `GpuReleaseSteps`, không thành gateway.
  - `gpu-rent`: giữ nguyên các bước xin, chờ, kiểm tra; `rentalState == 'LOST'` → `callReleaseBroken` (`brokenMachine` = `${true}`) → `taskForgetMachine` → `gwCanReplaceMachine`: `machines < 2` → `taskRentMachine`, còn lại → end. `READY` và `GIVE_UP` → end.
  - `gpu-audio`: `callRentMachine` thay cả cụm thuê; sau nó `gwRented`: `READY` → `taskSubmitBatch`, mặc định → `taskFailJob`. Ba nhánh mất máy → `callReleaseBroken` → `taskForgetMachine` → `gwCanReplaceMachine`. `gwHasMore`/`gwSubmitted` hết việc → `taskFinishJob` → `callReleaseMachine` (`brokenMachine` = `${false}`) → end. `gwHasChapters` không còn chương cũng đi `taskFinishJob` như hiện tại (bước huỷ trả `KEPT` vì job chưa thuê).
  - Mọi `callActivity`: `flowable:inheritVariables="true"`, `flowable:inheritBusinessKey="true"`; `callRentMachine` thêm `<flowable:out source="flowData" target="flowData"/>`.
- [ ] **Step 5:** `mvn -q -o clean test` → 0 fail. `git diff --stat origin/master -- '**/GpuJobVariables.java'` → rỗng. Commit `feat: audio dùng sub process thuê và huỷ máy`.

### Task 3: Job chết trong luồng con (AC-07)

**Files:** Modify `infrastructure/engine/FlowableGpuFlowEngine.java`; Test `GpuAudioFlowTest`.

**Interfaces:** `isDead(String jobId)` và `discard(String jobId)` giữ chữ ký.

- [ ] **Step 1: Test đỏ** `aDeadJobInASubProcessIsFound`: cho `rentalPort.get` ném lỗi khi đang ở `taskCheckMachine` (thêm `boolean World.getFails`); chạy job bằng `executeJob` tới khi job của `taskCheckMachine` vào dead letter (bắt exception, chuyển job bằng `management.moveJobToDeadLetterJob` nếu còn retry). Assert `engine.isDead("j")` là `true`; sau `engine.discard("j")` thì `createProcessInstanceQuery().count()` = 0.
- [ ] **Step 2:** `mvn -q -o test -Dtest=GpuAudioFlowTest` → FAIL: `isDead` trả `false`. Commit `test: phát hiện job chết trong luồng con`.
- [ ] **Step 3:** `isDead` duyệt đệ quy instance con (`createProcessInstanceQuery().superProcessInstanceId(...)`), đúng nếu instance nào có dead letter job.
- [ ] **Step 4:** `mvn -q -o clean test` → 0 fail. Commit `fix: job chết trong sub process được phát hiện`.

---

## Sau khi xong (cần người dùng duyệt merge và deploy)

1. E2E dưới máy với engine thật và `tool-mcrs`/worker giả: một lô audio đi hết, log có đúng một lần huỷ máy.
2. Ngay trước deploy: `gpu_job` có 0 document `status: RUNNING`.
3. Merge vào `master`, build Jenkins `ai-agent-mcrs`, xem pod và log. Rollback cũng chỉ khi không còn job `RUNNING`.

## Đối chiếu checklist review (mục 12)

- Đúng tầng: `enum` ở `domain/type`, nghiệp vụ ở `application`, delegate ở `infrastructure/engine`; `domain` không import thư viện.
- Không lớp chỉ chuyển tiếp ngoài delegate (delegate bắt buộc theo rule Flowable mục 5).
- `GpuJobWorkSteps` còn 8 phụ thuộc, vượt mức 7 của checklist: đang là 9, plan giảm 1, không tách thêm trong đợt này.
- Log lỗi kèm exception, không log secret; không thêm API, controller, cấu hình.
- Có unit test cho mọi service mới hoặc đã sửa.
- Lệch có chủ đích: không thêm `boundaryEvent` và không đổi tên bước cũ (ngoài phạm vi theo spec).

## Deploy 2027-01-01

- `ai-agent-mcrs` master `021caea`, Jenkins build 214, image `021caea-214` (bản trước: `0732141-213`).
- Trước deploy: `gpu_job` không có document nào.
- Sau deploy: rollout xong, pod 1/1, không restart, ba file BPMN được auto deploy, `/v1/internal/audio/dispatch` trả 200, không có log ERROR trong đoạn đã xem.
- Chưa chạy lô audio thật với `tool-mcrs` và máy GPU thật.
- Rollback: `rollout undo`, chỉ khi không còn `gpu_job` nào `RUNNING`.

## Deploy 2027-01-01 (2): thử lại lâu hơn và DNS

- ai-agent-mcrs: master `fe5fc28`, Jenkins build 215, image `fe5fc28-215` (trước đó `021caea-214`). Các bước BPMN của luồng GPU đổi từ `R3/PT30S` sang `R10/PT1M`.
- Lý do: lần chạy audio thật có hai lỗi `UnknownHostException: tool-mcrs`; hết 3 lượt thử thì job bị đánh hỏng và máy thuê không được huỷ.
- Cụm (sửa trực tiếp, không nằm trong repo): deployment `kube-system/coredns` bắt mỗi node một bản, chỉ trên `vmi3498556` và `dinhlamle-738444`; CPU request từ 100m xuống 50m. `kubeadm upgrade` có thể ghi đè, khi đó phải đặt lại.
- Còn lại: luồng BPMN chưa tự huỷ máy khi job bị đánh hỏng do hết lượt thử. Bộ dọn máy của `tool-mcrs` (`RentalReaper`, chạy mỗi phút) vẫn huỷ máy đó: rảnh 10 phút, hoặc quá 240 phút (profile `vieneu-v3`).
