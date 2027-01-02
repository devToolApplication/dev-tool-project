# Flow render video chương (đợt 1: kiểu tranh) — Implementation Plan

> **For agentic workers:** chạy theo `codex-orchestrator:codex-orchestrator` (B3 test case → B4 test đỏ → B5 code xanh → B6–B9). Codex viết test và code, Claude review và chạy lại lệnh.

**Goal:** bấm chương trên web, nhận video tranh vẽ có lia/zoom, khớp audio, dựng trên máy GPU thuê.

**Architecture:** thêm flow `aiAgent.gpu.video` cạnh flow audio, dùng lại `gpu-rent`/`gpu-release`; worker mới `tools/video-worker`; `novel-translate-service` cấp nội dung và giữ trạng thái như audio.

**Tech Stack:** Java 21 + Flowable (`ai-agent-mcrs`), Node/TS (`tool-mcrs`, `novel-translate-service`), Python FastAPI + ffmpeg (worker), Angular (`dev-tool-web`).

**Spec:** `docs/superpowers/specs/2027-01-02-gpu-video-flow-design.md` · Sơ đồ: `2027-01-02-gpu-video-flow.png`

## Trạng thái
| Phase | Task | Test đỏ | Code xanh | Codex session |
|---|---|---|---|---|
| B3 test case (60 + UT-42, 43) | — | xong, đã duyệt | — | 01a2d536-e9eb-76c0-9c70-1f6f622aa5a4 |
| P1 | 2 | ai-agent 6cb997d, tts a49cbda | xong: tts 3ff360f, ai-agent bf89185 (444 + 35 test) | 01a2d546-3a0b-7f82-9558-922c77adc15f |
| P2 | 3, 4 | tool-mcrs, video-worker 297a67f | xong: 241 + 19 test | 01a2d560-e4da-7603-b506-bc4a38c97b7a |
| P3 | 5 | ai-agent 25f4804 | xong: ai-agent 92ae83c (472 test) | 01a2d591-2ddb-73d1-8371-5cbc5ccd7e1b |
| P4 | 6 | ai-agent 3a75b3c | xong: ai-agent 5787bec (491 test) | 01a2d5da-da9a-7562-93e8-f67b4e245040 |
| P5 | 7 | | xong: 533 test ai-agent, 242 test tool-mcrs | 01a2d61d-adaa-7f72-9d61-34bc3a7dea90 |
| P6 | 8 | eef1875 | xong: 775 test | 01a2d6e2-ba9e-7e71-9707-85b1736e911c |
| P7 | 9 (mockup duyệt trước) | | | |

Task 1 (đo model) xong, người dùng đã duyệt chất lượng. Nhánh `tools/` nằm trên `claude/peaceful-noether-b7rct4` vì `tools/tts-worker` chưa có trên `master`.

Mốc trước khi sửa: ai-agent xanh, translate 764 pass, tool-mcrs 236 pass, tts-worker 34 pass (venv trong scratchpad).

## Global Constraints

- Ngoại lệ cho điều "không lưu chữ của chương vào Mongo": bảng tác vụ AI (`agenttask`) lưu lời nhắc như mọi lệnh gọi AI khác (luồng dịch cũng vậy), tự xoá sau 30 ngày. Phần `gpujob` (bản ghi, cảnh, job, biến process, log) vẫn không chứa chữ chương; mô tả cảnh lưu lại chỉ là lời tả hình.
- Nhánh `feature/20270102_chapter_video` trong từng repo bị sửa, cắt từ `master` mới nhất. Không code trên `master`.
- Không thuê máy, merge, deploy, đổi Keycloak/cluster/DB thật khi chưa hỏi người dùng.
- Không lưu `apiKey`, `certPem`, chữ của chương vào Mongo, biến process hay log. Không ghi secret vào file.
- Không đổi Keycloak: API video dùng lại `Permissions.AUDIO` (ai-agent) và `NOVEL_TRANSLATE_AUDIO_SOURCE` (translate), vì cùng cặp service gọi nhau.
- Cùng một lúc chỉ **một** flow video chạy; một job = các chương đang chờ của một truyện.
- `videoMode` khác `still` → chương FAILED `MODE_NOT_SUPPORTED` (kiểu chuyển động là đợt 2).
- Không thêm dependency Java. File video ≤ 200 MB.
- Máy `video-still`: RTX 3060 12 GB, giá trần 0,1 USD/giờ. Cảnh một nhân vật dùng IP-Adapter plus 0.25; cảnh từ hai nhân vật trở lên không dùng ảnh mẫu và tả khung xa.
- Ảnh mẫu và mô tả ngoại hình lưu ở thuật ngữ của `novel-translate-service`; `ai-agent-mcrs` không có collection nhân vật riêng.
- Java: `mvn -o -q test`. TS: lệnh `test`, `typecheck`, `lint`, `arch:check` trong `package.json` của repo. Web: `npm run test`, `npm run build`. Python: `pytest`.

## Hợp đồng dùng chung
```
translate → ai-agent   POST /v1/internal/video/records {chapters[1..200]{novelId, chapterId}}
ai-agent → translate   POST /v1/internal/video/contents {chapters} → [{novelId, chapterId, translationJobId,
                         items[{text, voice}], audioFileId?, error?, fileName, group:"novel-video-<tên truyện>",
                         terms[{id, type, original, translated, aliases, appearance?, sampleFileId?}]}]
ai-agent → translate   POST /v1/internal/video/terms {novelId, terms[{id, appearance?, sampleFileId?}]}  (chỉ điền chỗ trống)
ai-agent → translate   POST /v1/internal/video/callback {recordId, novelId, chapterId, status: DONE|FAILED,
                         fileId?, translationJobId?, error?}
tts-worker content     thêm timings: [{start, end}]  (giây, một phần tử cho mỗi item, đúng thứ tự)
video-worker           PUT  /v1/assets/{id}            (bytes: ảnh mẫu, audio, nhạc)
                       POST /v1/jobs {type:"SAMPLE", samples[{id, prompt, kind: person|creature|place|item}]}
                       POST /v1/jobs {type:"VIDEO", id, width, height, subtitles, audioAssetId?, bgmAssetId?,
                                      scenes[{start, end, prompt, caption, sampleAssetIds[]}]}
                       GET  /v1/jobs/{id}  ·  GET /v1/jobs/{id}/contents/{contentId}/file
                       health/status/xác thực/422/429: giữ đúng như tts-worker
```
Scene do AI trả: `{from, to, prompt, termIds[], focusTermId?}` với `from`/`to` là chỉ số item. Dãy hợp lệ khi phủ liền `0..n-1`, không lùi; một item dài được lặp lại thành nhiều cảnh liên tiếp (`from = to`), thời lượng item chia đều cho chúng.

## Review Focus
1. Job video bị bộ quét audio coi là job treo và xoá → `AudioDispatchService` chỉ đụng job `AUDIO` (test ở Task 5).
2. Chương dịch lại sau khi có audio → `translationJobId` lệch thì bỏ mốc cũ, chương FAILED `AUDIO_OUTDATED` (Task 6).
3. AI trả cảnh thiếu/chồng đoạn hoặc JSON sai → chạy lại tối đa `maxAttempts`, hết thì FAILED `SCENES_INVALID`, không thuê máy vì chương đó (Task 6).
4. Người dùng sửa mô tả hoặc tải ảnh trong lúc video đang chạy → máy không ghi đè (Task 8).
5. Video vượt giới hạn tải lên → FAILED `VIDEO_TOO_LARGE`, không render lại vô hạn (Task 7).

---

### Task 1: Đo model trên máy thuê (spike, không TDD) — **hỏi trước khi thuê**
**Files:** `tools/video-worker/spike/` (không dùng lại trong sản phẩm), `docs/superpowers/evidence/gpu-video/spike/summary.md`.
- [ ] Thuê một máy (đề xuất card 12 GB, **≤ 0,1 USD/giờ** theo người dùng), vẽ 2 ảnh mẫu nhân vật và 20 cảnh dùng lại chúng, dựng 1 đoạn 1 phút bằng ffmpeg.
- [ ] Ghi: model, VRAM, giây mỗi ảnh, thời gian cài, kích thước file, chi phí; huỷ máy và xác nhận đã huỷ.
- [ ] Gửi người dùng xem ảnh và video. **Cổng:** người dùng đồng ý chất lượng thì mới làm Task 2–9. Kết quả chốt `diskGb`, `gpuNames`, `installScript`, `workLimit`.

### Task 2: Mốc thời gian audio (AC-09)
**Files:** `tools/tts-worker/app/main.py`, `tests/`; `ai-agent-mcrs` `modules/gpujob/domain/model/{WorkerContentState,AudioRecord,Timing}.java`, `domain/port/AudioRecordRepository.java`, `application/AudioSaver.java`, `infrastructure/persistence/*AudioRecord*`.
**Produces:** `record Timing(double start, double end)`; `complete(id, fileId, translationJobId, List<Timing> timings)`.
- [ ] Test đỏ: `test_timings_follow_items_and_pause` (item dài 1 s và 2 s, nghỉ 0,45 s → `[{0,1},{1.45,3.45}]`); `savesTimingsWithAudio`; `savesAudioWhenWorkerSendsNoTimings` (worker cũ → list rỗng).
- [ ] Code, chạy `pytest` và `mvn -o -q test`, commit.

### Task 3: Cấu hình máy video ở `tool-mcrs`
**Files:** `src/modules/tts-rental/{domain/model/TtsProfile.ts, api/request/TtsProfileRequest.ts, api/response/TtsProfileResponse.ts, infrastructure/persistence/TtsProfileEntity.ts}` và test cạnh chúng.
**Produces:** `kind: 'tts' | 'video'` (thiếu thì `tts`).
- [ ] Test đỏ: `video` không cần `voices` → 201; `tts` không có `voices` → 400; bản ghi cũ đọc ra `kind: 'tts'`.
- [ ] Code, chạy test/typecheck/lint/arch:check, commit. Web trang cấu hình máy ẩn hồ sơ `video` khỏi danh sách chọn giọng (làm ở Task 9).

### Task 4: `tools/video-worker`
**Files:** `tools/video-worker/{app/main.py, app/engine.py, app/compose.py, tests/, install.sh, requirements.txt}`.
**Produces:** API ở mục hợp đồng; `Engine.draw(prompt, references) -> Image`; `compose(scenes, images, audio, bgm, size) -> Path` (ffmpeg, `-maxrate 1200k`, phụ đề từ `caption`). `engine.py` là nơi duy nhất import model.
- [ ] Test đỏ với engine giả, ffmpeg thật: đúng kích thước và độ dài theo cảnh; có/không audio, phụ đề, nhạc; asset id có `../` → 422; thiếu key → 401; đầy hàng → 429.
- [ ] Code (engine thật theo kết quả Task 1), `pytest`, commit.

### Task 5: `ai-agent-mcrs` — bản ghi, API, dispatch (AC-01, 02, 07)
**Files:** dưới `modules/gpujob/`: `api/video/{VideoInternalController, VideoDispatchController}`, `application/video/{VideoRecordService, VideoDispatchService, VideoNotifier}`, `domain/model/video/VideoRecord`, `domain/port/video/{VideoRecordRepository, VideoSourcePort}`, `infrastructure/persistence/video/`; `integrations/videosource/HttpVideoSourceAdapter`; sửa `domain/model/GpuJob` (`JobKind kind`, thiếu thì `AUDIO`), `application/AudioDispatchService`, `application.yml` (`gpu.video-sources`).
**Produces:** `VideoRecordService.create/get/cancel(source, ...)`; `VideoDispatchService.dispatch(): boolean`; `VideoRecordRepository` cùng bộ thao tác với `AudioRecordRepository`, thêm `assignNovel(novelId, jobId)`.
- [ ] Test đỏ: tạo hai lần một chương → một record mở; huỷ WAITING được, RUNNING → 409; 401/403/2xx cho cả hai controller; đang có job video RUNNING thì không start thêm; `audioSweepIgnoresVideoJobs`; job cũ không có `kind` đọc là `AUDIO`.
- [ ] Code, `mvn -o -q test`, commit.

### Task 6: `ai-agent-mcrs` — chia cảnh và ảnh mẫu (AC-03, 04)
**Files:** `modules/gpujob/application/video/{SceneSplitStep, TermSampleStep, VideoValidationStep}`, `domain/model/video/{ScenePlan, Scene, VisualTerm}`, `domain/service/video/{SceneValidator, SceneReferencePolicy}`, `domain/port/video/{SceneSplitterPort, ScenePlanRepository}`, `infrastructure/ai/AgentSceneSplitter`, `infrastructure/persistence/video/`.
**Consumes:** `AgentTaskCommandService.start`, `AgentTaskQueryService.get`, `PromptQueryService` (prompt mã `video.split_scenes`, sửa được trên web), `UsageContext("aiAgent.gpu.video", jobId, "splitScenes", "AI chia cảnh", 1)`, `terms` từ `VideoSourcePort`.
**Produces:** `SceneSplitterPort.start(SplitRequest) -> String taskId` · `result(taskId) -> Optional<SplitResult>`; `ScenePlan(recordId, translationJobId, List<Scene>)`; `SceneReferencePolicy.referenceTerm(Scene, List<VisualTerm>) -> Optional<String>`; `VideoSourcePort.saveTerms(source, novelId, List<VisualTerm>)`. Một task AI mỗi chương, lần lượt, để mô tả viết ở chương trước được dùng ở chương sau.
- [ ] Test đỏ: dãy cảnh thiếu/chồng/lùi bị từ chối; item lặp liên tiếp được nhận; đã có plan cùng `translationJobId` thì không gọi AI; chỉ thuật ngữ thiếu `sampleFileId` mới được vẽ; quy tắc chọn ảnh mẫu (một người → người đó; không người → địa điểm/vật phẩm chính; hai người → không); loại `skill`/`organization`/`term` bị bỏ qua; `withAudio` mà thiếu `audioFileId` → `AUDIO_MISSING`; bản dịch khác → `AUDIO_OUTDATED`; không chương nào hợp lệ → `NextState.NONE`.
- [ ] Code, test, commit.

**Bổ sung cho prompt `video.split_scenes` (người dùng duyệt):**
- Một cảnh khoảng 10–15 giây đọc, tức khoảng 35–55 từ tiếng Việt: gộp các đoạn ngắn liền nhau, đoạn dài thì lặp lại thành nhiều cảnh.
- Lời tả tiếng Anh dạng thẻ ngắn, theo thứ tự ai, hành động, nơi chốn, góc máy, ánh sáng; tối đa khoảng 40 từ.
- Hai cảnh liền nhau không cùng góc máy và bố cục.
- Ưu tiên khung một người; cảnh buộc phải có nhiều người thì tả khung xa.

### Task 7: `ai-agent-mcrs` — flow, render, lưu (AC-05, 06, 09)
**Files:** `resources/processes/gpu-video.bpmn20.xml`; `infrastructure/engine/video/` (delegate + `FlowableVideoFlowEngine`); `application/video/{VideoSampleSteps, VideoRenderSteps, VideoSaver, SceneTimeline}`; `domain/port/video/VideoWorkerPort`; `integrations/gpuworker/HttpsVideoWorkerAdapter`; `domain/port/FileStorePort` thêm `byte[] load(String fileId)` và loại nội dung khi `save`.
**Produces:** `SceneTimeline.of(ScenePlan, List<Timing>, List<String> items, int sceneSeconds) -> List<TimedScene>`.
Tham số `flowable:field`: `videoMode=still`, `orientation=landscape`, `resolution=1280x720`, `withAudio=true`, `subtitles=true`, `bgmFileId=""`, `sceneSeconds=5`, `style`, `machineProfile=video-still`, `maxAttempts=2`, `maxSilences=3`; `installLimit`/`workLimit` theo Task 1. Flow theo sơ đồ, thêm vòng "chờ–xem" cho bước AI chia cảnh và hai nhánh máy đầy/gửi lỗi như flow audio.
- [ ] Test đỏ: timeline dùng đúng mốc item; không có mốc thì chia theo số chữ trên độ dài audio; không audio thì `sceneSeconds`; flow chạy engine thật trong test với port giả: đường thành công, hết máy, mất máy lúc vẽ và lúc render (ảnh mẫu và chương xong không làm lại), một chương lỗi không dừng lô, quá 200 MB → `VIDEO_TOO_LARGE`.
- [ ] Code, test, cập nhật ảnh sơ đồ từ file BPMN thật, commit.

### Task 8: `novel-translate-service`
**Files:** `src/modules/video/{api/videoRoutes.ts, api/videoInternalRoutes.ts, api/videoSchemas.ts, application/videoService.ts, domain/ports.ts, domain/videoFileName.ts, infrastructure/httpVideoQueue.ts, infrastructure/chapterVideoRepository.ts}`, `src/modules/glossary/{domain/glossaryEntry.ts, api/glossaryRoutes.ts, infrastructure/glossaryRepository.ts}`, `src/app.ts`, `cicd/k8s/config.env`.
**Produces:** `GET|POST /v1/novels/:novelId/video`, `POST .../video/cancel`, hai endpoint internal; trạng thái `QUEUED|DONE|FAILED|CANCELLED` như audio; dùng lại `buildItems` để item trùng khớp bản đã đọc; group `novel-video-<tên truyện>`.
- [ ] Test đỏ: chương chưa dịch bị bỏ qua; đang chờ không gửi lại; contents trả `audioFileId` của audio DONE; callback lặp không đổi kết quả; huỷ chương đang render giữ nguyên; 401/403/2xx.
- [ ] Thuật ngữ thêm `appearance`, `sampleFileId`; sửa được qua API glossary hiện có (quyền như sửa thuật ngữ). Test đỏ: contents chỉ trả thuật ngữ bốn loại có xuất hiện trong chương; `POST /video/terms` chỉ điền chỗ trống, không đụng thuật ngữ đã xoá, 401/403/2xx.
- [ ] Code, test/typecheck/lint/arch:check, commit.

### Task 9: `dev-tool-web` (AC-08, 10)
**Files:** `features/novel-translate/{api/video-api.service.ts, models/video.model.ts, stores/video.store.ts, pages/novel-detail/}`, `shared/ui/patterns/video-player/`, i18n vi/en, `.spec.ts`.
**Consumes:** API Task 8. Thêm ở `components/glossary-tab`: ảnh thu nhỏ, sửa mô tả, tải ảnh, "Vẽ lại" (xoá `sampleFileId`, ghi rõ sẽ vẽ ở lần tạo video kế tiếp).
- [ ] Đọc `docs/standards/rules/fe-code-structure-rules.md`, chạy `ui-ux-pro-max`, vẽ mockup và **cho người dùng duyệt** trước khi code.
- [ ] Test đỏ: nút "Tạo video"/"Huỷ" gửi một request cho cả lô; trạng thái và lỗi hiện theo chương; player chỉ hiện khi DONE; hồ sơ `video` không có trong danh sách giọng.
- [ ] Code, `npm run test`, `npm run build`, commit.

### Task 10 (P8): ảnh theo trạng thái ở `ai-agent-mcrs` và `tools/video-worker` (AC-11)
**Files:** `modules/gpujob/domain/{model/video, service/video}`, `application/video/{TermSampleStep, VideoRenderSteps}`, `integrations/{videosource, gpuworker, agentsdk}`, `prompts/video.split_scenes.md`; worker `app/{main.py, engine.py}`.
**Hợp đồng:** contents `terms[].images[{id,label,note?,fileId?,primary}]`; `POST /v1/internal/video/terms {novelId, terms[{id, appearance?, images?[{id?, fileId}]}]}` (không `id` = tạo ảnh "Mặc định"; có `id` = chỉ điền `fileId` trống); worker `samples[{id,prompt,kind,referenceAssetId?}]`.
- [ ] Test đỏ, code, `mvn test`, `pytest`, commit. Ảnh `primary` vẽ trước, các trạng thái vẽ sau để có ảnh tham chiếu.

### Task 11 (P9): ảnh theo trạng thái ở `novel-translate-service` (AC-11)
**Files:** `modules/glossary/*`, `modules/video/*`. Bỏ `sampleFileId`, thêm `images`; sửa qua API glossary (tối đa 8, đúng một `primary`).
- [ ] Test đỏ, code, typecheck + test, commit.

Thứ tự: P8 → P9 → Task 9 (web, thêm dãy ảnh trạng thái trong hộp thoại sửa thuật ngữ).

## Sau khi xong code
1. E2E local (Codex), worker dùng engine giả; một lượt máy thật với 1 chương ngắn (**hỏi trước khi thuê**).
2. Hỏi trước khi merge và deploy. Thứ tự: `file-mcrs` đặt `MAX_UPLOAD_BYTES=209715200` → `tool-mcrs` → `ai-agent-mcrs` → `novel-translate-service` → web. Máy `tts` đang chạy giữ worker cũ, không sao.
3. Trên môi trường thật (hỏi trước): tạo hồ sơ máy `video-still`, thêm prompt `video.split_scenes`, thêm job `video-dispatch` ở `job-service`, cấu hình `gpu.video-sources`.

## Đối chiếu checklist (`be-code-structure-rules.md` mục 12)
- Package ghi ở từng task; video nằm trong package con `video` vì `gpujob/application` đã quá 10 class.
- `domain` không import Spring/Mongo/HTTP; thư viện ngoài chỉ ở `integrations/` (worker: `engine.py`).
- DTO `record`, trạng thái `enum`, mapping tay `from`/`to`, lỗi dùng exception của core và mã trong `GpuJobErrorCode`.
- Method ≤ 40 dòng, class ≤ 400 dòng, ≤ 7 dependency; vượt thì tách.
- Mỗi controller có test 401/403/2xx; test cho mọi domain và service mới.

## AC → task
AC-01,02,07: 5, 8 · AC-03,04: 6 · AC-05,06: 4, 7 · AC-08: 9 · AC-09: 2, 7 · AC-10: 8, 9.
