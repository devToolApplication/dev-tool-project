# Job Model Wake Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `job-service` gọi mcrs mỗi phút để chạy tiếp các luồng đang chờ model đã dùng lại được.

**Architecture:** mcrs có một API làm trọn việc (lấy danh sách chờ, hỏi SDK, gửi event). SDK trả lời "model nào dùng được" và bỏ đồng hồ quét. `job-service` chỉ cần cấu hình.

**Tech Stack:** Java/Spring Boot + OpenFeign (mcrs), Node TypeScript + zod (SDK), Keycloak, job-service.

**Spec:** docs/superpowers/specs/2026-12-30-job-model-wake-design.md

## Global Constraints
- Nhánh `feature/20261230_job_model_wake` ở cả hai repo, tách từ `feature/20261229_ai_task_designer` (bản đánh thức theo nhà cung cấp chỉ có ở nhánh này). Deploy việc này kéo theo nhánh AI Task.
- Không push, merge, deploy, đổi Keycloak hay cụm khi chưa được duyệt.
- Giữ nguyên chống lặp 10 phút / 30 phút trong `WaitLifecycleService`.
- mcrs: module gọi qua port; chỉ `integrations/` dùng Feign; DTO là `record`. `mvn test` phải qua.
- SDK: `npm run test`, `lint`, `typecheck` phải qua.
- Không ghi token, mật khẩu vào log hay repo.

## Review Focus
- SDK lỗi hoặc quá thời gian: không luồng nào bị đánh thức, không luồng nào bị đổi trạng thái (test ở Task 2).
- Không có luồng chờ: mcrs không gọi SDK (test ở Task 2).
- Một nhà cung cấp kiểm tra lỗi: các nhà cung cấp khác vẫn được trả lời (test ở Task 1).
- Model chờ không ghi nhà cung cấp: suy ra từ agent; agent không tồn tại thì bỏ qua (test ở Task 1).
- Hai lượt job chồng nhau: job đặt `SKIP_IF_RUNNING` (Task 3).

---

### Task 1: SDK trả lời model nào dùng được

**Files (repo `ai-agent-sdk-service`):**
- Create: `src/modules/waiting-model/modelAvailabilityService.ts` và `.test.ts`
- Modify: `src/modules/ai-task/aiTask.routes.ts`, `aiTask.controller.ts`, `src/bootstrap/providerAccountBootstrap.ts`, `src/main.ts`/`src/app.ts` (nối dependency), `src/modules/openapi/openapiDocument.ts`
- Delete: `waitingModelWakeRunner.ts`, `infrastructure/mcrsWaitingModelsClient.ts`, `src/config/properties/waitingModelWakeProperties.ts` cùng test; `waitingModelWake` trong `env.ts`, `envTypes.ts`; `AI_AGENT_MCRS_BASE_URL` trong `cicd/k8s/config.env`

**Interfaces (Produces):**
- `class ModelAvailabilityService { available(waiting: WaitingModel[]): Promise<{ model: string; provider?: WaitingAgentProvider }[]> }`, `WaitingModel = { model: string; agentCode: string; provider?: WaitingAgentProvider | null }`
- `POST /v1/ai/tasks/models/availability`, body `{ models: WaitingModel[] }` (tối đa 200), trả `data: { models: [{ model, provider? }] }` cùng kiểu bọc và cùng quyền (`AI_SDK_SERVICE`) như `GET /models`.

- [ ] **Step 1:** Chuyển các test hành vi của `waitingModelWakeRunner.test.ts` sang `modelAvailabilityService.test.ts`, khẳng định trên kết quả trả về (alias codex, làm mới quota một lần mỗi nhà cung cấp, một nhà cung cấp lỗi không chặn nhà khác, agent không tồn tại, bỏ trùng).
- [ ] **Step 2:** Test route: 401 không token, 403 thiếu role, 2xx trả danh sách, 400 khi quá 200 mục.
- [ ] **Step 3:** `npm run test` — FAIL vì chưa có service và route.
- [ ] **Step 4:** Chuyển logic `canWake` sang service, thêm route, xoá runner và cấu hình của nó. Log `WAITING_MODEL_ACCOUNT_CHECK_FAILED` giữ nguyên.
- [ ] **Step 5:** `npm run test && npm run lint && npm run typecheck` — PASS.
- [ ] **Step 6:** Commit `feat: answer which waiting models can run`.

### Task 2: API đánh thức ở mcrs

**Files (repo `ai-agent-mcrs`, gốc `src/main/java/com/lamld/aiAgent`):**
- Create: `modules/workflow/domain/model/ModelAvailabilityPort.java`, `modules/workflow/application/ModelWakeService.java`, `modules/workflow/api/response/WakeAvailableResponse.java`, test tương ứng
- Modify: `integrations/agentsdk/AgentSdkFeignClient.java`, `AgentSdkAdapter.java`, `modules/workflow/api/RunInternalController.java`, `common/security/Permissions.java`
- Delete: `GET /waiting-models`, `POST /wake`, `WakeWorkflowRunsRequest`, `WaitingModelResponse`, `WakeWorkflowRunsResponse` cùng test của chúng

**Interfaces:**
- Consumes: API của Task 1; `WaitLifecycleService.waitingModels()` và `wake(provider, model)`.
- Produces:
  - `ModelAvailabilityPort { List<ReadyModel> ready(List<Candidate> candidates); record Candidate(String model, String agentCode, String provider); record ReadyModel(String model, String provider) }`
  - `ModelWakeService.wakeAvailable()` trả `record WakeResult(int waiting, int ready, int woken)`
  - `POST /v1/internal/workflow-runs/wake-available`, không body, `@PreAuthorize(Permissions.WAKE)` với `WAKE = "hasRole('AI_AGENT_WAKE')"`

- [ ] **Step 1:** Test `ModelWakeService`: không có chờ thì không gọi port; chỉ `wake` đúng cặp (provider, model) port trả về; port ném lỗi thì không gọi `wake`; một lần `wake` lỗi không chặn cặp sau.
- [ ] **Step 2:** Test adapter gửi đúng body và đọc `data.models`; test controller 401, 403 (chỉ có `AI_AGENT_SERVICE`), 200 với `AI_AGENT_WAKE`, lỗi chuẩn khi flowable tắt.
- [ ] **Step 3:** `mvn test` — FAIL vì chưa có lớp mới.
- [ ] **Step 4:** Viết code; bỏ hai API cũ.
- [ ] **Step 5:** `mvn test` — PASS.
- [ ] **Step 6:** Commit `feat(workflow): wake waiting runs on request`.

### Task 3: Triển khai và cấu hình (chỉ làm khi được duyệt)

Thứ tự: nhánh AI Task đi cùng theo SDK → translate → mcrs → web. Trong lúc SDK đã mới mà job chưa tạo, luồng đang chờ vẫn nằm chờ, không mất.

- [ ] **Step 1:** Keycloak: tạo realm role `AI_AGENT_WAKE`, gán cho tài khoản dịch vụ của `job-service`, thêm audience `ai-agent-mcrs` cho client đó và đưa role vào scope của client.
- [ ] **Step 2:** Deploy, chờ rollout; hỏng thì `rollout undo`.
- [ ] **Step 3:** Trong `job-service`: tạo service target `ai-agent-mcrs` (`http://ai-agent-mcrs:31001/ai-agent-mcrs`, cùng secret xác thực với target của SDK).
- [ ] **Step 4:** Tạo job `ai-agent-wake-waiting-models`: cron `* * * * *`, `SERVICE` / `ai-agent-mcrs`, `POST /v1/internal/workflow-runs/wake-available`, timeout 60000, `SKIP_IF_RUNNING`, misfire `SKIP`.
- [ ] **Step 5:** Kiểm tra: lịch sử job trả 200 hai lượt liền; log mcrs thấy request; log SDK thấy `availability` khi có luồng chờ.
