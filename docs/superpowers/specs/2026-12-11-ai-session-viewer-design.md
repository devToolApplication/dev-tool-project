# Thiết kế: Menu xem nội dung hội thoại AI session

Ngày: 2026-12-11. Trạng thái: chờ duyệt.
Repo liên quan: `ai-agent-sdk-service`, `ai-agent-mcrs`, `dev-tool-web`.

## 1. Mục đích

Người dùng `dev-tool-web` cần xem lại nội dung hội thoại giữa hệ thống và AI agent (codex, claude) trong từng session của SDK, qua giao diện, thay vì tra Mongo hoặc log. Mục đích chính là **đọc lại nội dung hội thoại** (không phải debug lỗi hay theo dõi realtime).

"Session" = `threadId` của SDK. Một session gồm nhiều lần chạy (task run) có cùng `threadId`.

## 2. Mục tiêu / Không mục tiêu / Phản mục tiêu

Mục tiêu:
- Menu mới "AI Sessions": danh sách session và trang chi tiết dạng khung chat (prompt người dùng, trả lời agent, tool call gập được).
- Chỉ đọc, qua `ai-agent-mcrs` (FE không gọi SDK trực tiếp).

Không mục tiêu (v1):
- Không đọc file transcript jsonl trên đĩa của CLI.
- Không gửi tin nhắn mới, không resume hay hủy session từ UI.
- Không stream realtime (SSE). Chạy dở thì có nút làm mới và tự poll.
- Không xem session do CLI chạy thủ công ngoài SDK.

Phản mục tiêu (coi là thất bại dù chạy được):
- Làm lộ session của service khác, hoặc cho người không có role xem nội dung prompt/output.
- Dựng khung chat từ đầu, tự viết markdown renderer.

## 3. Ràng buộc

- Tuân `docs/standards/` (be-code-structure, be-keycloak-authorization, fe-code-structure). FE chỉ dùng shared `app-*`, i18n, responsive, có test `.spec.ts`; BE có unit test và test 401/403/2xx cho mỗi controller.
- SDK lọc dữ liệu theo `ownerId` = `clientId` của service account gọi. `ai-agent-mcrs` gọi bằng service account của chính nó nên thấy toàn bộ task đi qua gateway. Không đổi hành vi này.
- Chỉ `integrations/agentsdk` của mcrs được biết SDK.
- Với run có `outputSchema`, SDK chạy không stream nên stdout chỉ là JSON kết quả cuối. Không có tool call cho các run này.
- Writer sự kiện của SDK giới hạn chunk 64KB và buffer 1MB. Cần kiểm tra output lớn có bị mất không.

## 4. Các phương án đã cân nhắc

- **A. Dựng hội thoại từ run trong Mongo (CHỌN).** Dùng dữ liệu có sẵn (`request.prompt`, `events` stdout, `result`), nhóm theo `threadId`. Ưu: có `ownerId` để phân quyền, không phụ thuộc đĩa pod, SDK ít việc. Nhược: thiếu bước trung gian với run có `outputSchema`.
- **B. Đọc file jsonl của CLI trên PVC.** Đầy đủ nhất (kể cả suy luận) nhưng phải viết parser hai định dạng file, không có `ownerId` để phân quyền, phụ thuộc volume. Ban đầu người dùng chọn B, sau khi xác nhận SDK có sẵn stdout dạng JSON lines (`--json`, `stream-json`) thì đổi sang A.
- **C. Hybrid A rồi thêm B.** Để dành, mở lại nếu A không đủ.

## 5. Thiết kế đã chốt

Luồng: `dev-tool-web` → `ai-agent-mcrs` (role người dùng) → `ai-agent-sdk-service` (service account của mcrs).

Các quyết định của người dùng: dùng phương án A; không dựng khung chat từ đầu (dùng thư viện cho markdown).

## 6. Các quyết định của mình (cần người duyệt xem lại)

1. **SDK gộp và chuẩn hoá.** Thêm 2 endpoint đọc ở SDK, lọc theo `ownerId`:
   - `GET /sessions`: danh sách session (nhóm theo `threadId` bằng aggregation, phân trang; lọc theo agentCode, provider, status, khoảng ngày; mỗi dòng có threadId, agentCode, provider, số run, trạng thái run mới nhất, thời gian đầu/cuối, prompt đầu tiên rút gọn).
   - `GET /sessions/:threadId`: các run theo thứ tự, mỗi run gồm `messages[]` đã chuẩn hoá `{role: user|assistant|tool_call|tool_result|system, text, at, toolName?}` cùng trạng thái, lỗi, thời lượng.
   Lý do đặt parser ở SDK: nơi biết định dạng stdout của codex và claude. mcrs và FE chỉ làm việc với một định dạng.
2. **Run không có `threadId`** (chưa trích được từ stdout) được coi là session một run, khoá là `taskId`.
3. **mcrs:** module mới `modules/agentsession/{api,application,domain,infrastructure}`, port `AgentSessionPort` do `integrations/agentsdk` hiện thực; endpoint `GET /v1/agent-sessions` và `GET /v1/agent-sessions/{threadId}`. Role mới `AI_AGENT_SESSION_READ` (tên cuối cùng theo quy tắc đặt tên role trong `be-keycloak-authorization-rules.md`), tách khỏi `AI_AGENT_SERVICE`. Có test 401/403/2xx.
4. **FE:** tab riêng, nằm ngoài menu Trade Bot (yêu cầu của người dùng). Thêm module `aiAgent` ("AI Agent") vào `APP_MODULES` (`app-modules.config.ts`) để hiện trên `app-module-rail`, có sidebar riêng với nhóm "Hội thoại" và mục "AI session". Feature mới `features/ai-sessions`, `rootRoute` `/ai-agent`, route `/ai-agent/sessions` và `/ai-agent/sessions/:threadId`, i18n vi/en, thêm `AppPermission` mới (ví dụ `AI_AGENT_SESSION_READ`) vào `permission.service.ts` và `permissionGuard`. Trên mobile, module chuyển qua nút trong drawer. Mockup: `ai-session-viewer/mockups/` (danh sách, chi tiết, mobile, menu mobile), làm theo style mockup trade-bot cũ.
   - Danh sách: `app-page-shell`, `app-filter-panel`, `app-table` theo `TableConfig<T>`.
   - Chi tiết: component shared mới `app-chat-thread` (bubble user/agent, khối tool call gập được, hiển thị trạng thái run). Bên trong bọc `ngx-markdown` để render markdown và code block; feature không import thư viện này trực tiếp. Không có thư viện chat Angular nào đủ ổn nên không dùng.
   - Tool output dài được rút gọn, có nút mở rộng.
   - Run đang chạy: nút làm mới và tự poll mỗi vài giây, dừng khi run kết thúc.
5. **Dữ liệu nhạy cảm:** chỉ role xem mới thấy nội dung; không ghi nội dung hội thoại vào log của mcrs.

## 7. Để builder quyết

- Định dạng chính xác của JSON lines codex và claude (lấy mẫu stdout thật trước khi viết parser); cách xử lý chunk bị cắt giữa dòng JSON.
- Kiểm tra event bị mất khi output vượt giới hạn buffer.
- Index Mongo cho aggregation theo `ownerId` + `threadId`.
- Tên role cuối cùng, cấu hình Keycloak, tên mục menu và icon.
- Nên bổ sung `ngx-markdown` hay lib tương đương, kèm sanitize HTML (chọn bản tương thích Angular 21).
- Có tái dùng component hiện có của trade-bot (`ai-jobs`) hay không. Component `thread` hiện có là thread thảo luận review, không liên quan.
- Phân trang chi tiết nếu session có rất nhiều run.
- Thứ tự triển khai: SDK → mcrs → FE; kế hoạch ghi package từng task và kết thúc bằng đối chiếu checklist review (mục 12 `be-code-structure-rules.md`).
