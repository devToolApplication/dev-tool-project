# Ghi chú setup

- Mã luồng: NOTE
- Service: trade-bot-mcrs, dev-tool-web
- Cập nhật: 2026-12-25
- Tài liệu liên quan: [discussion.md API-004](../../../superpowers/specs/tradebot/trade-bot-mcrs/discussion.md), [rule BE mục 9](../../../standards/rules/be-code-structure-rules.md), [rà soát 2026-12-11 mục 2.3](../../../reviews/2026-12-11-tradebot-full-review.md), test case cũ AGT-090..093 trong [40-ai-job-backend.md](../../../superpowers/test-cases/tradebot/40-ai-job-backend.md)

## Mục tiêu và phạm vi

Luồng: ghi chú (kết luận) của một setup được tạo khi người dùng resolve luồng thảo luận, sau đó được đọc, sửa, xóa. AI chỉ đọc.

Trong phạm vi thay đổi 20261225-setup-note-delete-envelope: response thành công của API xóa ghi chú đổi từ `204` không body sang `200` với envelope `ApiResponse<Void>`.

Ngoài phạm vi: quyền, mã lỗi, audit, API đọc/sửa/tạo ghi chú, giao diện, các mục khác của bản rà soát.

## Luồng

```mermaid
sequenceDiagram
    participant W as dev-tool-web (tab Ghi chú)
    participant C as SetupNoteController
    participant S as SetupNoteCommandService
    participant DB as MongoDB setup_notes
    W->>C: DELETE /v1/setups/{code}/notes/{id}
    C->>S: delete(code, id, actor, admin)
    S->>DB: findByIdAndSetupCode
    S->>S: kiểm chủ ghi chú hoặc ADMIN
    S->>DB: deleteById
    opt ADMIN xóa ghi chú của người khác
        S->>DB: ghi audit_log DELETE_SETUP_NOTE
    end
    C-->>W: 200 {traceId, path, status: 200}
    W->>W: bỏ ghi chú khỏi danh sách
```

Trước thay đổi này, bước trả về là `204` không body.

## Hợp đồng

| API / event / màn hình | Bên gọi → bên nhận | Quyền | Ghi chú |
|---|---|---|---|
| `GET /v1/setups/{code}/notes` | web, MCP `tradebot_list_setup_notes` → trade-bot-mcrs | `TRADE_BOT_READ` | phân trang |
| `PATCH /v1/setups/{code}/notes/{id}` | web → trade-bot-mcrs | OPERATOR (ghi chú của mình), ADMIN | body `{conclusion}`, tối đa 2000 ký tự |
| `DELETE /v1/setups/{code}/notes/{id}` | web → trade-bot-mcrs | OPERATOR (ghi chú của mình), ADMIN | `200`, `ApiResponse<Void>`; field null bị bỏ nên không có `data` |
| `POST /v1/threads/{id}/resolve` | web → trade-bot-mcrs | OPERATOR, ADMIN | tạo ghi chú |

Lỗi của API xóa: 401 chưa đăng nhập; 403 thiếu role; 403 `NOTE_FORBIDDEN` không phải chủ; 404 `NOTE_NOT_FOUND` không có ghi chú hoặc khác setup.

Không có MCP tool nào sửa hay xóa ghi chú.

## Dữ liệu

`SetupNote` (collection `setup_notes`): id, setupCode, runId, sourceThreadId, conclusion, createdBy, createdAt, updatedAt, updatedBy. Xóa cứng. Thay đổi này không đổi dữ liệu đã lưu.

## Tiêu chí chấp nhận

- AC-NOTE-01: Khi OPERATOR là chủ ghi chú, hoặc ADMIN, gọi `DELETE /v1/setups/{code}/notes/{id}` với ghi chú đang có, thì nhận HTTP 200 với body JSON theo envelope (`status` = 200, không có `errorCode`, `errorMessage`, `data`), và `GET /v1/setups/{code}/notes` sau đó không còn ghi chú này.
- AC-NOTE-02: Khi lời gọi xóa bị từ chối thì HTTP status và `errorCode` giữ như trước (401 chưa đăng nhập; 403 với VIEWER, AI, SERVICE; 403 `NOTE_FORBIDDEN` với OPERATOR không phải chủ; 404 `NOTE_NOT_FOUND`), và ghi chú không bị xóa.
