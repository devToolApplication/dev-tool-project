# Audio qua flow trong ai-agent-mcrs: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `ai-agent-mcrs` nhận chương, gom lô, thuê máy, đọc audio bằng flow Flowable; `ai-agent-sdk-service` không còn phần audio.

**Architecture:** API lưu chương WAITING. `dispatch` (job-service gọi) gom chương theo `llmType` thành `GpuJob` và chạy process `aiAgent.gpu.audio`. Delegate mỏng gọi `GpuJobStepService`; mọi hệ thống ngoài đi qua port, adapter ở `integrations/`.

**Tech Stack:** Java 21, Spring Boot 4.2, develop-tool core 1.3.0 (`core-flowable`, `core-mongo`, `core-client`), Flowable, MongoDB; Node (novel-translate-service, ai-agent-sdk-service); Keycloak realm JSON.

**Spec:** `docs/superpowers/specs/2026-12-30-gpu-job-flow-design.md` (sơ đồ `.bpmn20.xml` cùng tên).

## Global Constraints

- Nhánh `feature/20261230_gpu_audio_flow` ở mọi repo, tách từ `origin/master`. Không code trên master.
- Đọc trước khi code: `docs/standards/rules/be-code-structure-rules.md`, `be-flowable-rules.md`, `be-keycloak-authorization-rules.md`, `deployment-k8s-rules.md`, `ai-agent-mcrs/AGENTS.md`.
- Java: package gốc `com.lamld.aiAgent`; `domain` không import Spring/Mongo/HTTP; DTO `record`; trạng thái `enum`; method ≤ 40 dòng.
- API giữ nguyên hợp đồng của sdk: `/v1/internal/audio/records[/{id}[/cancel]]`, `llmType` `^[a-z0-9-]{2,40}$`, 1–200 chương, id 1–128 ký tự.
- Thời gian: chờ máy sẵn 30 giây/lần, tối đa 30 phút; tiến độ 15 giây/lần, tối đa 60 phút/việc; hết máy chờ 10 phút, tối đa 24 giờ; 2 máy/lô; 2 lần thử/chương; im lặng 3 lần = máy hỏng.
- Không lưu `apiKey`, `certPem`, chữ của chương vào Mongo, biến process hay log.
- Một cờ `workflow.flowable.enabled`; tắt thì `dispatch` trả 503.
- Không đổi Keycloak thật, không deploy, không thuê máy khi chưa hỏi người dùng.
- Test: `./mvnw test`; Node `npm test`.

**Lệch so với rule (ghi vào PR):** delegate báo kết quả bằng biến thay cho `BpmnError` + boundary event (mục 6.4), job hết retry do `dispatch` quét; client worker tự dựng TLS vì mỗi máy một chứng chỉ (mục 9.1).

## Review Focus

1. Máy hỏng được `acquire` trả lại → flow phải `release` trước khi xin máy mới (test ở Task 6).
2. Bước "lưu lô" chạy lại sau lỗi giữa chừng → không gửi trùng lô kế, không lưu lại chương đã DONE (Task 6).
3. Chương bị huỷ giữa lúc gom lô và lúc gửi → không gửi lên máy, không callback DONE (Task 6).
4. Hai `dispatch` chồng nhau → một chương chỉ thuộc một lô (Task 2, 8).
5. Token/cấu hình thiếu cho một nguồn → `create` từ chối ngay, không tạo bản ghi không bao giờ chạy (Task 3).

---

### Task 1: Domain `modules/gpujob/domain`

**Files:** Create `modules/gpujob/domain/{model,type,port}/…`, test `…/domain/model/AudioRecordTest.java`.

**Interfaces — Produces:**
```java
enum AudioStatus { WAITING, RUNNING, DONE, FAILED, CANCELLED }
enum RentalState { NONE, WAITING_MACHINE, GIVE_UP, INSTALLING, READY, LOST }
enum WorkState { RUNNING, DONE, LOST }
enum NextState { RUNNING, PENDING, BUSY, NONE, LOST }
enum GpuJobStatus { NEW, RUNNING, DONE, FAILED }
record ChapterRef(String novelId, String chapterId)
record AudioRecord(String id, String source, String llmType, String novelId, String chapterId, AudioStatus status,
    int attempts, String jobId, String fileId, String translationJobId, String error, boolean callbackPending, Instant createdAt)
record WorkerBatch(String workerJobId, List<String> recordIds)
record GpuJob(String id, String llmType, GpuJobStatus status, String rentalId, Instant rentedAt, Instant waitingMachineSince,
    Instant submittedAt, List<WorkerBatch> current, List<WorkerBatch> next, int silences, int lostMachines, Instant createdAt)
record Rental(String id, RentalStatus status, int batchSize, String host, int port, String certPem, String apiKey, String error)
   // RentalStatus { RENTING, INSTALLING, READY, DESTROYING, FAILED, RELEASED }; toString() che certPem, apiKey
record SpeechItem(String text, String voice)
record ChapterContent(ChapterRef ref, String translationJobId, List<SpeechItem> items, String error, String fileName, String group)
record WorkerContent(String id, List<SpeechItem> items)
record WorkerJob(String status, List<WorkerContentState> contents)  // queued|running|done|failed
record WorkerContentState(String id, String status, String error)
record AudioCallback(String recordId, String novelId, String chapterId, AudioStatus status, String fileId, String translationJobId, String error)

interface GpuRentalPort { Rental acquire(String llmType); Rental get(String id); void release(String id); }
interface GpuWorkerPort { String submit(Rental r, List<WorkerContent> c); WorkerJob job(Rental r, String jobId); byte[] audio(Rental r, String jobId, String contentId); }
   // ném WorkerRejectedException (422), WorkerBusyException (429), WorkerUnreachableException (còn lại, kể cả 404)
interface AudioSourcePort { boolean knows(String source); List<ChapterContent> fetch(String source, List<ChapterRef> refs); void callback(String source, AudioCallback body); }
interface TtsProfilePort { List<TtsProfile> list(); }   // record TtsProfile(String llmType, List<String> voices, boolean enabled)
interface FileStorePort { String save(String fileName, byte[] mp3, String group); }
```
`GpuJobErrorCode implements ErrorCode`: `AI_AGENT_AUDIO_SOURCE_NOT_ALLOWED` 403, `AI_AGENT_AUDIO_RECORD_NOT_FOUND` 404, `AI_AGENT_AUDIO_RECORD_NOT_CANCELLABLE` 409, `AI_AGENT_GPU_ENGINE_DISABLED` 503, `AI_AGENT_GPU_EXTERNAL_UNAVAILABLE` 502.

- [ ] Test `rentalToStringHidesSecrets`: `assertThat(rental.toString()).doesNotContain("KEY-123", "CERT-456")`; chạy, thấy FAIL.
- [ ] Viết các type; `./mvnw test -Dtest=AudioRecordTest` PASS. Commit.

### Task 2: Lưu trữ

**Files:** Create `domain/port/AudioRecordRepository.java`, `GpuJobRepository.java`; `infrastructure/persistence/{AudioRecordDocument,GpuJobDocument,MongoAudioRecordRepository,MongoGpuJobRepository}.java`; test cạnh đó (mock `MongoTemplate`, theo `modules/workflow/infrastructure/persistence`).

**Interfaces — Produces:**
```java
AudioRecordRepository: AudioRecord openOrFind(String source, String llmType, ChapterRef ref, Instant now);
  Optional<AudioRecord> find(String source, String id); Optional<AudioRecord> cancelIfWaiting(String source, String id);
  List<String> unassignedTypes(); long assign(String llmType, String jobId);
  List<AudioRecord> claim(String jobId, int limit); List<AudioRecord> findByIds(List<String> ids);
  void requeue(String id, int attempts); Optional<AudioRecord> complete(String id, String fileId, String translationJobId);
  Optional<AudioRecord> fail(String id, String error, int attempts); List<AudioRecord> unfinished(String jobId);
  void unassign(String jobId); List<AudioRecord> pendingCallbacks(); void callbackSent(String id);
GpuJobRepository: GpuJob save(GpuJob job); Optional<GpuJob> find(String id); List<GpuJob> findByStatus(GpuJobStatus status); void delete(String id);
```
Collection `gpu_audio_record` (index unique `{source,novelId,chapterId}` partial `open=true`; index `{jobId,status}`), `gpu_job`. `open=false` khi DONE/FAILED/CANCELLED. `claim`, `cancelIfWaiting`, `complete`, `fail` dùng `findAndModify` có điều kiện trạng thái.

- [ ] Test: `claimTakesOnlyWaitingOfThisJob` (query có `jobId` và `status=WAITING`, update `RUNNING`); `assignTouchesOnlyUnassignedWaiting` (`jobId=null`); `openOrFindReturnsExistingOnDuplicateKey`; `completeIgnoresCancelled`.
- [ ] FAIL → viết → PASS. Commit.

### Task 3: Nhận chương, huỷ, callback

**Files:** `application/AudioRecordService.java`, `AudioNotifier.java`, `api/AudioInternalController.java`, `api/request/CreateAudioRecordsRequest.java`, `api/response/{AudioRecordResponse,CreatedRecordsResponse}.java`; `common/security/Permissions.java`; tests.

**Interfaces:**
```java
List<AudioRecord> create(String source, String llmType, List<ChapterRef> chapters);  // nguồn lạ: 403
AudioRecord get(String source, String id);  AudioRecord cancel(String source, String id);  // huỷ lại bản đã huỷ: trả bản đó
AudioNotifier: void notify(AudioRecord r); void resendPending();  // lỗi gửi: log warn, giữ callbackPending
Permissions: AUDIO = "hasRole('AI_AGENT_AUDIO')", AUDIO_DISPATCH = "hasRole('AI_AGENT_AUDIO_DISPATCH')"
```
`source` = claim `azp`, như `RunInternalController.caller`. Response giống `audioRecordResponse.ts` và `{records:[{id,novelId,chapterId}]}`.

- [ ] Test service: `unknownSourceCreatesNothing`, `sameChapterTwiceReturnsSameId`, `cancelRunningIs409`, `callbackFailureStaysPending`.
- [ ] Test `@WebMvcTest` theo `RunInternalControllerTest`: 401 không token; 403 `AI_AGENT_VIEWER`; 200 `AI_AGENT_AUDIO` cho POST/GET/cancel; 400 khi 201 chương hoặc `llmType="A B"`.
- [ ] FAIL → viết → PASS. Commit.

### Task 4: Adapter tool-mcrs, file-mcrs, nguồn audio

**Files:** `integrations/toolrental/`, `integrations/filestore/`, `integrations/audiosource/` (adapter + properties); tests với `MockRestServiceServer`.

`RestClient.Builder` + `TokenService` như `TradeBotCallbackAdapter`. Properties: `gpu.tool-base-url`, `gpu.file-base-url`, `gpu.audio-sources.<clientId>.{content-url,callback-url}`; URL chỉ lấy từ cấu hình.
- Rental: `POST/GET/DELETE {tool}/v1/internal/rentals[/{id}]`, JSON `data.{id,llmType,status,batchSize,endpoint{host,port},certPem,apiKey,error}`; trường thiếu = null.
- Profile: `GET {tool}/v1/internal/tts-profiles` → `data[].{llmType,voices,enabled}` (`TtsProfilePort`).
- File: `POST {file}/v1/upload` multipart `file` (audio/mpeg) + `metadata` `{"fileName":…,"group":…}` → `data.id`.
- Nguồn: `POST content-url {chapters}` → `data[]`; `POST callback-url` body `AudioCallback`, bỏ trường null.

- [ ] Test: `acquireMapsReadyRental`, `uploadSendsNameInMetadata`, `callbackOmitsNullFields`, `errorResponseBecomesExternalUnavailable`.
- [ ] FAIL → viết → PASS. Commit.

### Task 5: Adapter worker

**Files:** `integrations/gpuworker/HttpsGpuWorkerAdapter.java`; test chạy `com.sun.net.httpserver.HttpsServer` với chứng chỉ tự ký tạo trong test resources.

`HttpsURLConnection`, trust store chỉ có `certPem` của lượt thuê, bỏ kiểm tên máy, `Authorization: Bearer <apiKey>`, timeout 120 giây, giới hạn thân 200 MB. `POST /v1/jobs {contents}`, `GET /v1/jobs/{id}`, `GET /v1/jobs/{id}/contents/{contentId}/audio`. Lỗi không chứa header.

- [ ] Test: `submitReturnsJobId`; `status422IsRejected`; `status429IsBusy`; `status404IsUnreachable`; `otherCertificateIsRefused`.
- [ ] FAIL → viết → PASS. Commit.

### Task 6: Các bước của lô

**Files:** `application/{GpuJobRentalSteps,GpuJobWorkSteps}.java`; `testing/` fakes trong `src/test`; tests.

**Interfaces — Consumes:** Task 1, 2, 3 (`AudioNotifier`). **Produces:**
```java
GpuJobValidationStep: NextState validate(String jobId, int maxChapterChars);   // PENDING còn chương, NONE hết
// domain: ChapterValidator.problem(ChapterContent, TtsProfile, int maxChars) -> Optional<String> mã lỗi; dùng ở validate và submit
GpuJobRentalSteps: RentalState rent(String jobId); RentalState checkMachine(String jobId);
GpuJobWorkSteps: NextState submit(String jobId); WorkState poll(String jobId);
  NextState saveAndSubmitNext(String jobId); void failRemaining(String jobId, String reason); void finish(String jobId);
```
Quy tắc:
- Mọi ngưỡng là tham số truyền từ delegate (đọc `flowable:field` như `CheckRoundsDelegate`), không hằng trong Java: các số dưới đây là giá trị trong BPMN.
- `validate`: profile không có hoặc tắt → fail cả lô `PROFILE_UNAVAILABLE`; lấy nội dung theo cụm ≤ 50; chương sai → fail + notify; không claim, không lưu chữ.
- `rent`: acquire; lỗi gọi `tool-mcrs` hoặc rental FAILED → `WAITING_MACHINE`, quá 24 giờ kể từ `waitingMachineSince` → `GIVE_UP`; còn lại lưu `rentalId`, `rentedAt`, trả `NONE`.
- `checkMachine`: READY → `READY`; RENTING/INSTALLING chưa quá 30 phút → `INSTALLING`; còn lại → `release` rồi `LOST`, record RUNNING về WAITING, xoá `current/next`.
- `submit`: trước hết trả về WAITING mọi record RUNNING của lô không nằm trong `current/next` (bước trước chết giữa chừng); `fetch` hoặc gửi lỗi thì requeue phần vừa claim rồi mới ném lỗi; worker không trả lời thì requeue, `silences+1`, trả `BUSY`, đủ 3 thì `release` và trả `LOST`; đã có `current` → `RUNNING`; `claim(jobId, batchSize)` (`batchSize` là `flowable:field` của flow, 1–50; không đọc `rental.batchSize`) → `fetch` → lọc item không có chữ/số; chương lỗi hoặc trống → `fail` + notify (`CONTENT_MISSING`, `EMPTY_CONTENT`); worker 422 → gửi lẻ từng chương, chương bị từ chối fail; 429 → requeue, `BUSY`; không còn chương → `NONE`.
- `poll`: unreachable → `silences+1`, đủ 3 → LOST; quá 60 phút → LOST; LOST thì `release` và requeue và tăng `lostMachines` (máy hỏng đầu không tính lần thử của chương, từ máy thứ hai thì tính). `checkMachine` cũng tăng `lostMachines`.
- `saveAndSubmitNext`: nếu `next` rỗng thì claim/gửi lô kế và lưu trước; rồi với record còn RUNNING của `current`: nội dung `done` → tải, `save(fileName ?? novelId-chapterId.mp3, group)`, `complete`, notify; khác → thử lại (dưới 2 lần requeue, không thì fail). Cuối cùng `current = next`, `next = []`. Tải file mà worker không trả lời 3 lần → `release`, requeue chương chưa lưu, trả `LOST`. Trả `RUNNING` nếu còn `current`, `PENDING` nếu còn chương WAITING, không thì `NONE`.

- [ ] Test: `disabledProfileRentsNothing`, `unknownVoiceFailsOnlyThatChapter`, `tooLongChapterFails`, `limitComesFromFlowField`, `toolErrorWaitsForMachine`, `fetchFailureRequeuesClaimed`, `orphanRunningRecordsAreRequeued`, `deadMachineAtSubmitIsReleased`, `deadMachineAtDownloadIsReleased`, `noMachineFor24hGivesUp`, `installOver30MinutesReleasesMachine`, `thirdSilenceReleasesMachine`, `rejectedBatchIsSentOneByOne`, `busyWorkerPutsChaptersBack`, `emptyChapterFailsAndOthersGo`, `retryOfSaveDoesNotResubmitNorResave`, `cancelledChapterIsNeverSent`, `uploadFailureRetriesOnceThenFails`.
- [ ] FAIL → viết → PASS. Commit.

### Task 7: Delegate và BPMN

**Files:** `infrastructure/engine/{GpuJobVariables,ValidateJobDelegate,RentMachineDelegate,CheckMachineDelegate,SubmitBatchDelegate,PollBatchDelegate,SaveBatchDelegate,FailJobDelegate,FinishJobDelegate}.java`; `src/main/resources/processes/gpu-audio.bpmn20.xml`; test engine in-memory theo `FlowEngineTest`.

`GpuJobVariables extends BaseVariableData`: `jobId`, `RentalState rentalState`, `WorkState workState`, `NextState next`, `int machines`. Mọi delegate `extends AbstractWorkflowDelegate<GpuJobVariables>`, `@ConditionalOnProperty(workflow.flowable.enabled)`, gọi đúng một method của Task 6. `RentMachineDelegate` tăng `machines` khi nhận được máy.

BPMN: chép từ file spec, giữ DI (đã có id process, `async`, đường điều kiện, bước `finish`, hai nhánh `LOST`, bước kiểm tra tham số và các `flowable:field`); process id `aiAgent.gpu.audio`; id theo rule mục 4 (`taskRentMachine`, `gwHasMachine`, …); service task `flowable:async="true"`; điều kiện đọc `flowData.variableData.*`. Bước `finish` đặt trước end "Xong lô".

- [ ] Test (fake steps, chạy job và timer bằng tay): `happyPathTwoBatches`; `waitsForMachineThenRuns`; `givesUpAfter24h`; `secondLostMachineFailsRemaining`; `busyThenSent`; `nothingToSendEnds`; `everyDelegateExpressionHasABean`.
- [ ] FAIL → viết → PASS. Commit.

### Task 8: Gom lô và quét (`dispatch`)

**Files:** `application/AudioDispatchService.java`; thêm `POST /v1/internal/audio/dispatch` vào controller (`Permissions.AUDIO_DISPATCH`); tests.

`boolean dispatch()`: (1) quét `gpu_job`: NEW quá 5 phút không có process → `unassign`, xoá; RUNNING có deadletter job hoặc không còn process → `failRemaining(jobId, "FLOW_FAILED")`, xoá process; (2) `notifier.resendPending()`; (3) mỗi `unassignedTypes()`: tạo `GpuJob` NEW, `assign`; 0 bản ghi thì xoá; không thì start process (business key = jobId) và đặt RUNNING. Trả `true` nếu có start.

- [ ] Test: `mergesTwoRequestsIntoOneJob`, `overlappingDispatchDoesNotShareChapters`, `startFailureReturnsChaptersNextSweep`, `deadLetterJobFailsItsChapters`, `disabledEngineIs503`; MockMvc 401/403/200.
- [ ] FAIL → viết → PASS. Commit.

### Task 9: Cấu hình và tài liệu `ai-agent-mcrs`

**Files:** `application.yml`, `cicd/k8s/config.env`, `docs/gpu-audio-flow.md`.
```
TOOL_MCRS_BASE_URL=http://tool-mcrs/tool-mcrs
FILE_MCRS_BASE_URL=http://file-mcrs/file-mcrs
GPU_AUDIO_SOURCES_NOVEL_CONTENT_URL=http://novel-translate-service:31040/novel-translate-service/v1/internal/audio/contents
GPU_AUDIO_SOURCES_NOVEL_CALLBACK_URL=http://novel-translate-service:31040/novel-translate-service/v1/internal/audio/callback
```
- [ ] `application.yml` nối biến vào `gpu.audio-sources.novel-translate-service.{content-url,callback-url}`.
- [ ] Đảm bảo async executor bật khi cờ bật. `./mvnw test` toàn bộ PASS (ghi số test). Commit.

### Task 10: Realm (`server-install`)

**Files:** `realm/roles/ai-agent.yaml`, `clients/{ai-agent-mcrs,novel-translate-service,job-service}.yaml`, `clients/README.md`, `realm/verify-chapter-audio.mjs`.

| Service account | Thêm role | Thêm audience |
|---|---|---|
| ai-agent-mcrs | `TOOL_SERVICE`, `FILE_SERVICE`, `NOVEL_TRANSLATE_SERVICE` | tool-mcrs, file-mcrs, novel-translate-service |
| novel-translate-service | `AI_AGENT_AUDIO` | ai-agent-mcrs |
| job-service | `AI_AGENT_AUDIO_DISPATCH` | ai-agent-mcrs |

Thêm cả `scopeMappings`. Role cũ của sdk giữ tới Task 13.
- [ ] Sửa assert trước, `node verify-chapter-audio.mjs` FAIL → sửa YAML → PASS; `verify-trade-bot-ai-agent.mjs`, `verify-job-service.mjs` PASS. Commit.

### Task 11: `novel-translate-service`

**Files:** `src/app.ts` (dòng tạo `createHttpAudioQueue`), `.env.example`, `cicd/k8s/config.env`; test.

Biến mới `AUDIO_QUEUE_BASE_URL` (mặc định `AI_AGENT_SDK_BASE_URL`, để trả về sdk chỉ cần đổi cấu hình). `AI_AGENT_SDK_BASE_URL` còn dùng cho agent client: không đổi.
- [ ] `modules/audio/api/audioSchemas.ts`: bỏ `.max(50)` của `contentsBody` (giữ `.min(1)`); test `contentsAcceptsMoreThan50`.
- [ ] Test `audioQueueUsesItsOwnBaseUrl` FAIL → sửa → `npm test` PASS. Commit.

### Task 12: Chạy thử cục bộ

- [ ] `ai-agent-mcrs` thật + Mongo + Postgres; worker, tool-mcrs, file-mcrs, nguồn là stub. Gửi 2 request, gọi `dispatch`, thấy một lô, callback DONE đủ chương. Tắt stub worker giữa chừng, thấy `release` rồi xin máy mới.

### Task 13: Chuyển đổi và gỡ khỏi sdk (mỗi bước hỏi trước)

- [ ] Áp realm; deploy `ai-agent-mcrs` (`rollout status`, hỏng thì `rollout undo`).
- [ ] Chờ `audio_records` của sdk không còn WAITING/RUNNING.
- [ ] Đặt `AUDIO_QUEUE_BASE_URL=http://ai-agent-mcrs:<port service>/ai-agent-mcrs`, trỏ job `audio-dispatch` ở job-service sang `POST /v1/internal/audio/dispatch` của mcrs.
- [ ] Thử 1 chương thật; nghe file.
- [ ] `ai-agent-sdk-service`: xoá `src/modules/audio`, `src/integrations/{tool-mcrs,tts-worker,file-mcrs,novel-content}` + `audioClient.ts`, phần dựng trong `app.ts`, mục openapi, `AUDIO_SOURCES`/`TOOL_MCRS_BASE_URL`/`FILE_MCRS_BASE_URL`; `npm test` PASS; rồi gỡ role tương ứng trong realm.

## Đối chiếu checklist (mục 12 rule code)

Tầng/package theo Task 1–8; thư viện và HTTP chỉ ở `integrations/`; lỗi qua exception chuẩn + `GpuJobErrorCode`; mapping `from`/`to`; không lớp `…Storage`; mỗi service method có test; controller có test 401/403/2xx.

## Kết quả thực hiện (2026-12-30)

Task 1–12 xong trên nhánh `feature/20261230_gpu_audio_flow` (ai-agent-mcrs 400/400 test, novel-translate-service 664/664, verify realm pass, e2e cục bộ pass). Task 13 (chuyển đổi và gỡ khỏi sdk) chưa làm.

Khác kế hoạch:
- `Máy đầy` chờ 30 giây rồi gửi lại (`evtWaitQueue`); kế hoạch cũ quay lại ngay, sẽ lặp liên tục.
- Gateway `Có máy?` khai nhánh mặc định.
- `WorkerBatch` giữ thêm `translationJobId`, tên file và group của từng chương (không giữ chữ).
- `Rental` bỏ `batchSize`.
- `dispatch` chỉ coi lô `RUNNING` mất flow là hỏng sau 5 phút, tránh hai lượt chồng nhau.
- `server-install` tách từ `origin/main` (mới hơn `master`).
- Review cuối do người viết tự làm, chưa có người thứ hai đọc code.
- Chưa đối chiếu từng case trong file test case (91) với test đã viết.
