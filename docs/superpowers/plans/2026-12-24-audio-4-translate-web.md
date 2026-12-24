# Audio 4: translate-service, web, job-service, Keycloak

**Spec:** §5.4–5.7. Hợp đồng: `2026-12-24-audio-0-overview.md`.

## A. novel-translate-service
**Chạy:** `npm run typecheck && npm test && npm run build`. Package: `src/modules/audio/{domain,application,infrastructure,api}`
(theo kiểu đặt tên camelCase sẵn có của repo).

### A1: Dựng `items` theo giọng
**Files:** `domain/{audioSettings.ts, splitSpeech.ts, buildItems.ts}` (+test)
**Produces:**
```ts
type AudioSettings = { novelId; llmType; mode:'SINGLE'|'DIALOGUE'|'CHARACTER'; narratorVoice; dialogueVoice: string|null; characterVoices: Record<string /*glossaryId*/, string> };
splitSpeech(text): { text: string; speech: boolean }[]
buildItems(title, segments, settings, casting?: {segmentId; index; speakerId|null}[]): { text: string; voice: string }[]
```
Thoại là phần trong `“…”` hoặc `"…"`; ngoặc không đóng → coi là lời kể. Tiêu đề đọc bằng giọng kể. Phần chỉ có dấu câu bị bỏ.
- [x] Test đỏ: `Hắn nói: “Đi thôi.” Rồi đi.` → kể/thoại/kể; ngoặc hở; SINGLE giữ nguyên đoạn; CHARACTER không có casting → giọng thoại. → xanh → commit.

### A2: Cài đặt, bản ghi audio, API cho web
**Files:** `infrastructure/{audioSettingsRepository,chapterAudioRepository,httpAudioQueue,httpTtsProfiles}.ts`,
`application/audioService.ts`, `api/audioRoutes.ts`, `app.ts`, `common/security/permissions.ts`, `.env.example`, `cicd/k8s/config.env` (`TOOL_MCRS_BASE_URL`)
- `ChapterAudio = { novelId, chapterId, status:'CASTING'|'QUEUED'|'DONE'|'FAILED'|'CANCELLED', recordId, fileId|null, translationJobId|null, error|null, updatedAt }`.
- `GET /v1/tts-profiles`, `GET|PUT /v1/novels/:id/audio-settings`, `POST /v1/novels/:id/audio {chapterIds}` (≤ 200, `EXECUTE`),
  `GET /v1/novels/:id/audio` → thêm `stale` khi `translationJobId` khác bản dịch đang chọn (`findForChapter` với bản đã duyệt).
- `POST /v1/novels/:id/audio/cancel {chapterIds}` (≤ 200, `EXECUTE`) → `{cancelled: string[], running: string[]}`:
  `QUEUED` thì gọi sdk `records/{recordId}/cancel` (sdk trả 409 → vào `running`), `CASTING` thì huỷ tại chỗ; trạng thái khác bỏ qua.
  Giữ `fileId` cũ. Kết quả casting hoặc callback đến sau khi huỷ bị bỏ.
- [x] Test đỏ: chờ → `CANCELLED`; đang đọc → `running`, giữ `QUEUED`; huỷ lúc `CASTING` thì casting xong không tạo bản ghi; 401/403/2xx.
- Chưa có cài đặt → 409; chương chưa dịch bị bỏ và báo trong kết quả; chương đang `QUEUED` không gửi lại.
- [x] Test đỏ (queue giả) + 401/403/2xx. → xanh → commit.

### A3: API nội bộ cho sdk
**Files:** `api/audioInternalRoutes.ts`, `application/audioService.ts`, `main.ts`
- Role `NOVEL_TRANSLATE_SERVICE` → quyền `NOVEL_TRANSLATE_AUDIO_SOURCE` (chỉ quyền này).
- `contents` (≤ 50): bản dịch đọc tại lúc gọi; `callback`: chỉ nhận khi `recordId` khớp, gọi lại là vô hại.
- `QUEUED` quá 24 giờ → `FAILED` (trong vòng reconciler 60 s sẵn có).
- [x] Test đỏ: chương xoá → `NOT_TRANSLATED`, chương khác vẫn trả; callback lạ bị bỏ; 401/403/2xx. → xanh → commit, push.

Làm khác plan ở phần A (2026-12-24): chỉ đọc tiêu đề đã dịch (tiêu đề gốc là tiếng Trung); trạng thái `CASTING` và test huỷ lúc casting chuyển sang phần C.

## B. dev-tool-web
**Chạy:** `npm run test && npm run lint && npm run typecheck && npm run build`, e2e 375px và 1440px. Đọc UI/UX Pro Max và Taste Skill trước.

### B1: `tool-mcrs` — trang "Cấu hình máy" và cột lượt thuê
**Files:** `features/tool-mcrs/{api/tts-profiles-api.service.ts, models/tts-profile.{dto,model,mapper}.ts, stores/tts-profiles.store.ts,
pages/tts-profiles/*, components/tts-profile/*}`, routes `/tool-mcrs/tts-profiles`, nav, i18n vi/en, `pages/machines/*`
- Ghi cần `TOOL_MACHINE_WRITE`. Bảng `app-table`, form trong `app-drawer`, xoá có xác nhận.
- Cột "Máy thuê": `llmType`, trạng thái, lý do — cần tool-mcrs thêm `GET /v1/admin/rentals` (không khoá); thêm cùng task, test 401/403/2xx.
- [x] Spec đỏ → xanh, story, e2e → commit.

### B2: Audio ở màn hình dịch
**Files:** `features/novel-translate/{api/audio-api.service.ts, models/audio.{dto,model,mapper}.ts, stores/audio.store.ts,
components/audio-settings-tab/*}`, `pages/novel-detail/*`, `shared/ui/audio-player/*` (mới, có spec + story), i18n
- Tab cài giọng; nút "Chuyển audio" và "Huỷ audio" (có xác nhận; báo số chương đang đọc nên không huỷ được) trên `nt-selection-bar`; cột trạng thái; nhãn "audio cũ".
- Nghe: tải blob từ file-mcrs `/v1/download/:fileId` bằng HttpClient rồi tạo object URL (cần đăng nhập, role `FILE_VIEWER`); revoke khi đóng.
- Làm mới trạng thái mỗi 30 s khi còn chương đang chờ.
- [x] Spec đỏ → xanh, e2e → commit, push.

**Đã làm khác plan ở B (2026-12-24):**
- `GET /v1/admin/rentals` đã có sẵn ở tool-mcrs từ phần 2, không phải thêm.
- Không tạo mapper cho cấu hình máy và audio: JSON của BE dùng nguyên được (rule FE 5.2).
- Màn cấu hình máy không có story riêng (dùng `app-list-page` đã có story); `app-audio-player` có story.
- `app-audio-player` đặt ở `shared/ui/patterns/`; repo không có thư mục `audio-player` sẵn.
- Sửa lỗi ở `app-input-multi` dùng chung: giá trị nạp qua `formControlName` không hiện.
- Tab giọng đọc mới có hai kiểu (một giọng, giọng dẫn và thoại); kiểu theo nhân vật thêm ở phần C.
- e2e chạy bằng Chromium cài sẵn, API giả; chưa chạy WebKit và chưa chạy với Keycloak thật.

## C. Giọng theo nhân vật (làm sau cùng)
### C1: Việc `VOICE_CAST` trong hàng đợi AI của translate
**Files:** `work-queue/domain/workItem.ts`, `work-queue/application/{starters,workRequests}.ts`, `audio/domain/{castPrompt,castResult}.ts`,
`audio/infrastructure/castingRepository.ts`, `audio/application/audioService.ts`, route callback theo mẫu `translation-job`
- Đầu vào: các câu thoại `{segmentId, index, text}` cùng đoạn trước sau, danh sách nhân vật (glossary `person`: id, tên, bí danh).
- Kết quả (Zod): `[{segmentId, index, speakerId|null}]`; id lạ → `null`. Lưu theo `translationJobId`.
- `POST audio` ở kiểu CHARACTER: chưa có casting → `CASTING`, xong mới tạo bản ghi ở sdk.
- [x] Test đỏ: dùng lại casting cùng bản dịch; agent trả rác → mọi câu dùng giọng thoại, vẫn chuyển audio. → xanh → commit, push.

**Lệch so với kế hoạch (C):** `castPrompt`/`castResult` gộp vào `audio/domain/casting.ts` và `application/voiceCasting.ts`;
kết quả agent là `{casts: [...]}` (schema đầu ra phải là object như các bước khác); thêm mục `VOICE_CAST` vào skill
`novel-translation` ở sdk; agent không gọi được hoặc im quá hạn thì vẫn chuyển audio bằng giọng thoại; chưa gán giọng cho
nhân vật nào thì không gọi AI. Web thêm kiểu "Theo nhân vật" ở tab Giọng đọc.

## D. Cấu hình hệ thống (HỎI TRƯỚC khi áp dụng)

Tiến độ: role/audience đã khai trong `server-install` (chưa áp); phần làm tay ở `2026-12-24-audio-4d-config.md`.

- [ ] `server-install` Keycloak: role `NOVEL_TRANSLATE_SERVICE`; service account sdk có `TOOL_SERVICE`, `FILE_SERVICE`,
  `NOVEL_TRANSLATE_SERVICE`; translate có `TOOL_SERVICE`, `AI_SDK_SERVICE`; job-service có `AI_SDK_SERVICE`; mỗi dòng ghi lý do.
- [ ] Secret: `KEYCLOAK_CLIENT_SECRET` cho sdk, `VAST_AI_API_KEY` cho tool-mcrs.
- [ ] job-service (cấu hình qua API/màn hình, không sửa code): secret loại `KEYCLOAK_CLIENT_CREDENTIALS`, service target
  `ai-agent-sdk-service`, job `*/5 * * * *` `POST /v1/internal/audio/dispatch`.
- [ ] Nghiệm thu: chuyển 2 chương, chờ quét, nghe được, máy bị huỷ; gọi quét hai lần không thuê hai máy;
  khởi động lại sdk giữa chừng vẫn xong và không còn máy nào.
