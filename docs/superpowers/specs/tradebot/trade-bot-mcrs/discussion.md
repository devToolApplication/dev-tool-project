# Tradebot – Review AI, thảo luận và ghi chú (discussion)

- Ngày: 2026-12-04
- Trạng thái: **chờ duyệt**
- Phạm vi: Review có cấu trúc của AI cho từng lần chạy, luồng thảo luận gắn vào run/lệnh/phương án, ghi chú của setup, `GET /threads/awaiting-ai`.
- Phụ thuộc: `backtest` (run, lệnh làm bằng chứng), `setup` (ghi chú), `aijob` (agent ghi review và trả lời qua `X-AI-Job-Id`).
- Quy ước: **[Đã chốt]** chủ dự án đã quyết; **[Đề xuất]** người thiết kế tự quyết.

---

**Chưa thiết kế:** schema collection (`run_reviews`, `discussion_threads`, `setup_notes`), index, quy tắc kiểm tra bằng chứng (server từ chối bằng chứng trỏ tới lệnh/run không tồn tại) và giả thuyết trước mỗi lần chạy (roadmap Phase 3). Phải viết trước khi code Phase 3.

## Hợp đồng API

Hợp đồng dưới đây chuyển từ spec giao diện (mã API giữ nguyên để giao diện tham chiếu). Đường dẫn tương đối với `/trade-bot-mcrs`. Response theo envelope của core 1.0.0. Quyền ghi theo role Keycloak (bảng role ↔ permission FE ở [security.md](security.md) §14).

### API-002 Review AI
- `POST /v1/runs/{runId}/reviews` (chỉ agent: role `TRADE_BOT_AI` kèm `X-AI-Job-Id`): tạo một phiên bản review mới.
- `GET /v1/runs/{runId}/reviews` và `GET /v1/runs/{runId}/reviews/latest`.
```json
{ "id": "rev_1", "runId": "run_8f2", "version": 2, "createdAt": "...", "author": "ai",
  "summary": "…",
  "sections": {
    "strengths":   [ { "id": "s1", "text": "…", "evidence": [ ... ] } ],
    "weaknesses":  [ { "id": "w1", "text": "41% lệnh thua rơi vào lúc biến động cao",
                       "evidence": [ { "type": "LOSS_GROUP", "label": "volRegime = HIGH", "count": 87,
                                       "params": { "dimension": "volRegime", "bucket": "HIGH" } } ] } ],
    "lossCauses":  [ ... ],
    "suggestions": [ ... ] } }
```
`evidence.type` theo REQ-022. Server PHẢI kiểm tra `params` của bằng chứng là hợp lệ với run (coin, cửa sổ, nhóm có tồn tại) và trả lỗi nếu sai, để AI không trích bằng chứng không có thật.

### API-003 Thảo luận
- `GET /v1/threads?runId=&setupCode=&status=&days=&page=` và `GET /v1/threads/{id}`. `days` (1–365) giữ lại luồng có `updatedAt` trong số ngày gần nhất.
- `GET /v1/threads/counts?runId=&setupCode=&days=` (quyền `TRADE_BOT_READ`): trả `{ awaitingAi, aiReplied, resolved }`, dùng cùng bộ lọc với danh sách nhưng bỏ qua `status`.
- `POST /v1/threads` với body `{ runId, anchor: { type, ref }, body }`, trạng thái `AWAITING_AI`.
- `POST /v1/threads/{id}/messages` với body `{ body, assessment? }`:
  - Người gửi (người hay AI) xác định theo xác thực: token Keycloak của người dùng thì là người; token service account có role `TRADE_BOT_AI` kèm `X-AI-Job-Id` thì là AI.
  - Tin của người chuyển luồng về `AWAITING_AI`; tin của AI chuyển luồng sang `AI_REPLIED`.
  - `assessment` chỉ AI được gửi: `{ supported: [{ text, evidence[] }], notSupported: [{ text, evidence[] }] }`.
- `POST /v1/threads/{id}/resolve` với body `{ conclusion }`: luồng chuyển `RESOLVED` và tạo ghi chú (API-004).
- `POST /v1/threads/{id}/reopen`
- `GET /v1/threads/awaiting-ai`: endpoint để AI lấy việc, trả luồng kèm đủ ngữ cảnh (run, chỗ gắn, các tin nhắn trước).
- Collection `discussion_threads`: `{ _id, runId, setupCode, anchor, status, messages: [{ id, author: {type: USER|AI, id, name}, body, assessment?, createdAt }], conclusion?, createdAt, updatedAt }`.

### API-004 Ghi chú của setup
- `GET /v1/setups/{code}/notes`, `PATCH /v1/setups/{code}/notes/{id}`, `DELETE /v1/setups/{code}/notes/{id}`.
- AI đọc ghi chú qua cùng endpoint trước khi tạo phương án mới cho setup đó.

