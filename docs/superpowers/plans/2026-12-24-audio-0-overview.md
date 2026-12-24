# Chuyển chương thành audio: Kế hoạch tổng

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans (hoặc subagent-driven-development). Làm từng file theo thứ tự.

**Goal:** Bấm "Chuyển audio" ở màn hình dịch, hệ thống tự thuê một máy GPU mỗi `llmType`, đọc theo lô, lưu MP3, huỷ máy.

**Spec:** `docs/superpowers/specs/2026-12-24-chapter-audio-design.md`

| Thứ tự | File | Repo | Nhánh (tách từ) |
|---|---|---|---|
| 1 | `2026-12-24-audio-1-tts-worker.md` | dev-tool-project | `claude/peaceful-noether-b7rct4` |
| 2 | `2026-12-24-audio-2-tool-mcrs.md` | tool-mcrs | `feature/20261224_chapter_audio` (từ `feature/20261224_vast_machines`) |
| 3 | `2026-12-24-audio-3-sdk.md` | ai-agent-sdk-service | `feature/20261224_chapter_audio` (từ `master`) |
| 4 | `2026-12-24-audio-4-translate-web.md` | novel-translate-service, dev-tool-web, server-install | `feature/20261224_chapter_audio` (web từ `feature/20261224_vast_machines`) |
| 5 | `2026-12-24-audio-5-e2e.md` | tất cả | — (Codex test E2E local, rồi môi trường thật) |

## Global Constraints
- Đọc trước khi code: `docs/standards/rules/backend-nodejs-coding-rules.md`, `be-keycloak-authorization-rules.md`,
  `deployment-k8s-rules.md`, `fe-code-structure-rules.md`; FE thêm UI/UX Pro Max và Taste Skill.
- TDD. Mỗi endpoint mới có test 401/403/2xx. UTF-8 không BOM. Không commit bí mật.
- Không merge, không deploy, không thuê máy Vast khi chưa hỏi.
- `npm ci` cần `GITHUB_TOKEN` để tải core lib; không ghi token vào file trong repo.
- Ngôn ngữ comment và thông điệp theo repo đang sửa.

## Hợp đồng giữa các service (nguồn duy nhất)

**Worker (HTTPS, `Authorization: Bearer <khoá lượt thuê>`)**
- `POST /v1/jobs {contents:[{id, items:[{text, voice}]}]}` → 202 `{id, status, contents:[{id, status, done, total, error}]}`
- `GET /v1/jobs/{id}` → như trên. `status`: `queued|running|done|failed`.
- `GET /v1/jobs/{id}/contents/{contentId}/audio` → MP3; 409 khi chưa xong.
- `GET /v1/status` → `{busy, pending, acceptedJobs}`

**tool-mcrs (role `TOOL_SERVICE`)**
- `GET /v1/internal/tts-profiles` → `[{llmType, name, voices[], enabled}]`
- `POST /v1/internal/rentals {llmType}`, `GET|DELETE /v1/internal/rentals/{id}` →
  `{id, llmType, status, batchSize, endpoint:{host,port}|null, certPem|null, apiKey|null, error|null}`
  `status`: `RENTING|INSTALLING|READY|DESTROYING|FAILED|RELEASED`
  (response còn có `batchSize`; trường `null` bị core bỏ khỏi JSON nên bên gọi coi thiếu là `null`)

**sdk (role `AI_SDK_SERVICE`)**
- `POST /v1/internal/audio/records {llmType, chapters:[{novelId, chapterId}]}` (≤ 200) → `{records:[{id, novelId, chapterId, status}]}`
- `GET /v1/internal/audio/records/{id}`, `POST /v1/internal/audio/records/{id}/cancel`
- `POST /v1/internal/audio/dispatch` → `{started: boolean}`

**translate (role `NOVEL_TRANSLATE_SERVICE`)**
- `POST /v1/internal/audio/contents {chapters:[{novelId, chapterId}]}` (≤ 50) →
  `[{novelId, chapterId, translationJobId|null, items:[{text, voice}], error: null|"NOT_TRANSLATED"}]`
- `POST /v1/internal/audio/callback {recordId, novelId, chapterId, status:"DONE"|"FAILED", fileId?, translationJobId?, error?}`
- Web (không phải nội bộ): `POST /v1/novels/:id/audio/cancel {chapterIds}` → `{cancelled, running}`

## Review Focus
1. Hai lời gọi thuê cùng `llmType` cùng lúc → chỉ một máy (unique index ở tool-mcrs).
2. Lệnh huỷ Vast lỗi → bản ghi ở `DESTROYING`, thử lại mỗi phút, không thuê máy mới cho loại đó.
3. Dev và cụm dùng chung tài khoản Vast → tiền tố nhãn khác nhau, không huỷ máy của nhau.
4. Sdk khởi động lại giữa lô → bản ghi quay về chờ, không callback hai lần cho một chương.
5. Chương bị xoá hoặc chưa dịch trong lúc chờ → chỉ chương đó `FAILED`, lô vẫn chạy.

## Cần người dùng làm hoặc đồng ý khi tới bước
- Thuê một máy rẻ để thử thật (cuối file 2).
- Áp dụng client/role Keycloak, secret K8s, deploy `file-mcrs` bản Node nếu dùng nó (cuối file 4).
- Audio lên `file-mcrs` hiện là Pinata, công khai với ai có link.
- Người nghe cần role `FILE_VIEWER` để tải audio.

## Đối chiếu checklist review
Cuối mỗi file, chạy `lint`/`typecheck`/`test`/`build`/`arch:check` (repo có script nào thì chạy script đó) và soát mục 14.3 của
rule Node.js, mục checklist của rule FE; ghi mục nào không đạt cùng lý do vào báo cáo.
