# Thiết kế: màn chat với AI agent, điều khiển bằng flow BPMN

- Ngày: 2026-12-30
- Trạng thái: **Chờ duyệt**
- Mockup và sơ đồ: [`mockups/2026-12-30-ai-agent-chat/`](mockups/2026-12-30-ai-agent-chat/README.md)

## 1. Mục đích

Người dùng web dev tool giao việc cho AI agent qua một màn chat. Cuộc chat đi theo một flow BPMN đã phát hành: AI làm, hỏi lại khi thiếu thông tin, rồi trả kết quả và file. Đổi quy trình bằng cách sửa flow, không sửa màn hình.

*Mục đích "giao việc theo quy trình định sẵn" là cách mình hiểu yêu cầu; sửa lại nếu sai.*

## 2. Mục tiêu và ngoài phạm vi

**Mục tiêu**
1. Chat nhiều lượt trong một hội thoại, AI nhớ các lượt trước.
2. AI hỏi lại (có lựa chọn sẵn hoặc trả lời tự do), flow dừng chờ.
3. Gửi file cho AI; tải file AI tạo ra.
4. Flow vẽ và phát hành bằng trình vẽ hiện có.

**Ngoài phạm vi (bản đầu)**
- Chữ hiện dần theo từng từ. Màn hình chỉ báo "AI đang xử lý" và bước đang chạy.
- Hiển thị Markdown (web chưa có thư viện; giữ xuống dòng và khối chữ thường).
- Chia sẻ hội thoại giữa nhiều người; thông báo ngoài trình duyệt; xoá hội thoại.

**Không được xảy ra:** người này đọc được hội thoại hay file của người khác; tin nhắn hoặc file đã gửi bị mất khi một lượt lỗi.

## 3. Cách xây đã cân nhắc

| Cách | Được | Mất | Kết luận |
|---|---|---|---|
| Khối chat nằm trong `ai-agent-mcrs` | Dùng lại trình vẽ, phiên bản flow, phần gọi AI, retry; web gọi một service | Service giữ thêm hội thoại | **Đã chọn** |
| Service chat riêng làm `BlockProvider` | Engine gọn, chat tách riêng | Thêm repo, deploy, client Keycloak; engine vẫn phải sửa để chờ người | Không |
| Màn việc cần xử lý dạng form (`/tasks`) | Theo đúng khung user task đã thiết kế | Mỗi câu hỏi thành một form, không còn là chat | Không |

## 4. Workflow

### 4.1. Mỗi tin nhắn yêu cầu là một lượt chạy

Một hội thoại có nhiều lượt chạy (run). Tin nhắn mới khi hội thoại rảnh sẽ khởi một run; câu trả lời khi AI đang hỏi thì đi tiếp run đó. AI nhớ ngữ cảnh nhờ phiên AI lưu ở hội thoại (`resumeSessionId`).

Lý do: không có process sống mãi; flow mới phát hành có hiệu lực ngay ở lượt sau; bộ đếm "hỏi tối đa 5 lần" tự tính lại mỗi lượt. Phương án bỏ: một process cho cả hội thoại, có nút chờ tin nhắn tiếp theo.

### 4.2. Flow mẫu `chat.incident`

![Flow chat](mockups/2026-12-30-ai-agent-chat/workflow-chat.png)

| Khối | Loại | Làm gì |
|---|---|---|
| `chat.ai` AI xử lý | Service, có AI | Gửi tin nhắn, câu trả lời và file cho agent. Đầu ra: `done`, `need_input`, `blocked` |
| `chat.ask` Hỏi người dùng | Người (`userTask`) | Dừng flow tới khi chủ hội thoại trả lời; hạn chờ mặc định 7 ngày |
| `chat.reply` Trả kết quả và file | Service, không AI | Ghi tin nhắn kết quả kèm file (dùng cơ chế `SKIP` sẵn có) |

AI trả JSON theo schema:

```json
{ "status": "done | need_input | blocked", "message": "…",
  "question": { "text": "…", "options": ["…"] } }
```

Một câu hỏi mỗi lần; `options` có thể rỗng. File kết quả không nằm trong JSON: agent ghi vào thư mục đầu ra (mục 6).

### 4.3. Trình tự

```mermaid
sequenceDiagram
  actor U as Người dùng
  participant W as Web
  participant M as ai-agent-mcrs
  participant F as Flowable
  participant S as ai-agent-sdk-service
  U->>W: chọn flow, nhắn tin, đính kèm file
  W->>M: tải file, gửi tin nhắn
  M->>F: khởi run (businessKey = id hội thoại)
  F->>M: chat.ai
  M->>S: chạy agent (prompt, file, phiên AI)
  S-->>M: need_input + câu hỏi
  M->>F: đi tới userTask, dừng
  W->>M: hỏi trạng thái mỗi 2 giây
  M-->>W: WAITING_USER + câu hỏi
  U->>W: trả lời
  W->>M: gửi tin nhắn
  M->>F: hoàn tất userTask
  F->>M: chat.ai
  M->>S: chạy tiếp cùng phiên AI
  S-->>M: done + file đầu ra
  F->>M: chat.reply
  M-->>W: kết quả + file
```

### 4.4. Trạng thái hội thoại

`IDLE` → `RUNNING` ⇄ `WAITING_USER` → `IDLE`. Lượt lỗi, quá hạn, quá 5 lần hỏi hay bị từ chối: hội thoại về `IDLE`, có tin nhắn lỗi ghi lý do và nút **Chạy lại** (khởi run mới với cùng tin nhắn và file). **Dừng** huỷ run và task AI đang chạy. Mỗi hội thoại chỉ một run; gửi thêm khi đang chạy trả `409`.

## 5. Phải sửa gì trong engine

| Việc | Hiện trạng |
|---|---|
| Cho phép khối `HUMAN` / `userTask`, dựng user task trong process | `FlowValidator` chặn bằng `HUMAN_NOT_SUPPORTED` |
| Hạn chờ cho user task (`dt:maxWaitMinutes`) | Mới có cho nút chờ model |
| Hoàn tất user task theo `formKey` `CHAT_REPLY` | Chưa có |
| Huỷ một run đang chạy | Mới có huỷ lúc chờ |
| `BlockProvider` chạy ngay trong service cho `service = chat` | Mọi provider đang gọi qua HTTP |
| Truyền phiên AI và file vào lượt gọi agent | `AgentRunSpec` chưa có file |

User task làm theo mục 7 của `be-flowable-rules.md`. Flow của `novel-translate-service` không đổi hành vi.

## 6. Dữ liệu, API, file

**Mongo (`ai-agent-mcrs`, module `modules/chat/{api,application,domain,infrastructure}`)**

| Collection | Nội dung chính |
|---|---|
| `chat_conversation` | chủ sở hữu (`sub`), tiêu đề, `workflowKey`, `aiSessionId`, trạng thái, run hiện tại |
| `chat_message` | hội thoại, `USER/AI/SYSTEM`, loại `TEXT/QUESTION/RESULT/ERROR`, nội dung, câu hỏi, id file, run |
| `chat_file` | hội thoại, tên, cỡ, loại, `UPLOADED/GENERATED` |

**API cho web** (`/v1/chat`, quyền mới `AI_AGENT_CHAT`, mọi lời gọi kiểm tra chủ sở hữu, không phải chủ thì `404`)

| Method, đường dẫn | Việc |
|---|---|
| `GET /flows` | Flow chat đã phát hành |
| `GET, POST /conversations` | Danh sách (phân trang), tạo |
| `GET /conversations/{id}` | Trạng thái và các bước của lượt hiện tại |
| `GET, POST /conversations/{id}/messages` | Lịch sử; gửi yêu cầu hoặc câu trả lời |
| `POST /conversations/{id}/cancel`, `/retry` | Dừng, chạy lại |
| `POST /conversations/{id}/files` | Tải file lên |
| `GET /conversations/{id}/files/{fileId}/content` | Tải file xuống |

**File**
- Giới hạn: 20 MB mỗi file, 5 file mỗi tin nhắn.
- Lưu **riêng tư trong `ai-agent-mcrs`** (GridFS, sau port `ChatFileStore`). Không dùng `file-mcrs` cho bản đầu: nó lưu lên Pinata ở chế độ công khai và có đường tải không cần đăng nhập.
- `ai-agent-sdk-service` tải file vào `inputs/` của thư mục làm việc **riêng cho hội thoại**, sau lượt chạy gom file trong `outputs/` và đẩy về `ai-agent-mcrs` bằng service account.
- File người dùng là dữ liệu không tin cậy: agent chat không được có MCP hay quyền ghi vào hệ thống thật; chỉ đọc ghi trong thư mục của hội thoại.

## 7. Giao diện web

Route `/ai-agent/chat` và `/ai-agent/chat/:conversationId`, trong `features/ai-agent`, tiền tố `aa-`.

| Vùng trên mockup | Component | Dựng từ |
|---|---|---|
| Danh sách hội thoại | `aa-conversation-list` | `app-button`, `app-badge` |
| Chọn flow | `aa-flow-picker` | `app-card` |
| Luồng tin nhắn | `aa-message-thread`, `aa-message-item` | `app-alert`, `app-empty-state` |
| Câu AI hỏi | `aa-question-card` | `app-radio-button`, `app-button` |
| Ô nhập và đính kèm | `aa-composer` | `app-input-area`, `app-fileupload` |
| File | `aa-file-card` | `app-button` |
| Tiến trình flow | `aa-run-progress` | `app-timeline` |

- Desktop từ 1280px: ba cột. Hẹp hơn: một cột; danh sách và tiến trình/file mở bằng `app-drawer`.
- Cập nhật bằng cách hỏi lại mỗi 2 giây khi `RUNNING`; dừng khi tab ẩn (`ai-agent-mcrs` chưa có kênh đẩy).
- Tải file qua `HttpClient` (kèm token), không dùng link trực tiếp.
- Chữ qua i18n `vi` và `en`; đủ trạng thái đang tải, rỗng, lỗi.

## 8. Thứ tự làm

1. Engine: chờ người, huỷ run, provider nội bộ.
2. `modules/chat`: hội thoại, tin nhắn, khối chat (chưa có file).
3. File: `ai-agent-mcrs` và `ai-agent-sdk-service`.
4. Web.
5. Keycloak (`AI_AGENT_CHAT`), agent `chat-agent` trong SDK, cấu hình deploy.

Engine hiện tắt mặc định (`WORKFLOW_FLOWABLE_ENABLED=false`); chạy thật cần PostgreSQL `ai_agent_flowable` và được duyệt deploy.

## 9. Kiểm thử

Theo `be-flowable-rules.md` mục 11 (flow chạy trên engine in-memory: đường thẳng, hỏi rồi trả lời, quá 5 lần, quá hạn, huỷ), test 401/403/404 theo chủ sở hữu, spec cho mọi file web theo `fe-code-structure-rules.md` mục 13, E2E ở 375px và 1440px.

## 10. Để người làm quyết

Tên class, chỉ mục Mongo, cách đặt thư mục làm việc và dọn file cũ, câu chữ của prompt `chat.ai`.
