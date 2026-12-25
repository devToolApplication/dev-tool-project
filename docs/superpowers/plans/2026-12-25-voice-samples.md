# Voice sample preview Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. Steps use checkbox syntax.

**Goal:** Nghe thử từng giọng trên web trước khi chọn.
**Architecture:** File mẫu ở file-mcrs (Pinata group `tts-voice-samples`); cấu hình máy lưu `voiceSamples`; translate chuyển tiếp; web tải và phát như audio chương.
**Spec:** docs/superpowers/specs/2026-12-25-voice-samples-design.md

## Global Constraints
- 25 giọng engine; group `tts-voice-samples`; tên file `<tên giọng>.mp3`.
- Web dùng shared UI, i18n; mapping viết tay; làm ở local, không đẩy master.

## Review Focus
- PUT cấu hình không gửi `voiceSamples` (trang quản trị hiện tại): giữ mẫu đã có → Task 1.
- Cấu hình cũ trong DB không có trường: đọc ra `{}` → Task 1.
- translate đọc tool-mcrs bản cũ không trả trường: `{}` → Task 2.
- Bấm giọng khác khi đang phát: dừng cái cũ → Task 3.
- Tải mẫu lỗi: báo toast, nút trở lại bình thường → Task 3.

### Task 1: tool-mcrs lưu voiceSamples
**Files:** `modules/tts-rental/{domain/model/TtsProfile.ts, api/request/TtsProfileRequest.ts, api/response/TtsProfileResponse.ts, infrastructure/persistence/TtsProfileEntity.ts, application/TtsProfileCommandService.ts}`, test `api/TtsProfileRoutes.test.ts`
**Produces:** `voiceSamples: Record<string, string>` (tên giọng → fileId) ở response admin và internal; request: trường tuỳ chọn, bỏ trống khi PUT thì giữ giá trị cũ; entity `voice_samples`.
- [ ] Test: PUT có `voiceSamples` → GET admin và internal trả lại; PUT không có trường → vẫn giữ; hồ sơ mới không gửi → `{}`. Chạy, thấy FAIL.
- [ ] Cài đặt. `npm test` PASS. Commit.

### Task 2: translate chuyển tiếp
**Files:** `modules/audio/{infrastructure/httpTtsProfiles.ts, domain/ports.ts}` + test adapter
**Produces:** `TtsProfile.voiceSamples: Record<string, string>`, mặc định `{}`.
- [ ] Test: adapter giữ `voiceSamples`, thiếu thì `{}`. FAIL → cài → `npm test` PASS. Commit.

### Task 3: web nút nghe thử
**Files:** `features/novel-translate/{models/audio.model.ts, components/audio-settings-tab/*}`, i18n của feature
**Consumes:** `AudioApiService.download(fileId): Observable<Blob>`; `VoiceProfile.voiceSamples?: Readonly<Record<string,string>>`
**Produces:** `preview(voice: string)`, `playing: Signal<string>` (rỗng = không phát), `hasSample(voice): boolean`; nút `data-testid="nt-voice-preview"` cạnh ô kể, thoại, từng nhân vật; nhân vật "theo giọng thoại" nghe giọng thoại.
- [ ] Test: bấm → tải đúng fileId và phát; bấm lại → dừng; bấm giọng khác → dừng cũ; không có mẫu → nút mờ; tải lỗi → toast, `playing()===''`; huỷ component → dừng. FAIL → cài → `npm run test` PASS. Commit.

### Task 4: tạo, đẩy mẫu và khai đủ giọng
**Files:** `tools/voice-samples/{make.py, upload.mjs, README.md}`
**Produces:** `make.py <outDir>` ghi 25 mp3 và `voices.json`; `upload.mjs <dir>` (env `API_BASE`, `TOKEN`, `LLM_TYPE`) upload group `tts-voice-samples` rồi PUT cấu hình với đủ `voices` và `voiceSamples`; chạy lại không upload trùng giọng đã có mẫu.
- [ ] Chạy trên stack local; kiểm 25 file trong group, ffprobe > 0 giây; mở web local, chọn giọng, bấm nghe, chụp ảnh. Commit.

## Đối chiếu checklist
- [ ] domain không import HTTP/Mongo; DTO/mapping viết tay; web dùng `app-button`, `app-select`, i18n; test cho service và component.
