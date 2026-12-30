# Mockup màn chat AI agent (chờ duyệt)

Thiết kế: [`../../2026-12-30-ai-agent-chat-design.md`](../../2026-12-30-ai-agent-chat-design.md)

| File | Nội dung |
|---|---|
| `may-tinh-1-hoi-thoai-moi.png` | Hội thoại mới: chọn flow |
| `may-tinh-2-ai-hoi.png` | AI hỏi, flow dừng chờ |
| `may-tinh-3-tra-file.png` | Kết quả và file tải xuống |
| `may-tinh-4-dang-chay-va-loi.png` | Đang chạy, lượt lỗi, file quá cỡ |
| `dien-thoai-1-ai-hoi.png`, `dien-thoai-2-tra-file.png` | Điện thoại 375px |
| `workflow-chat.png`, `chat.incident.bpmn` | Flow mẫu (BPMN 2.0, mở được bằng bpmn.io) |

Số liệu và tên trong ảnh là dữ liệu giả. Ảnh là mockup HTML dùng màu của web, không phải component `app-*` thật.

`build.py <thư mục>` sinh HTML của mockup; `bpmn.py <file>` sinh file BPMN.

File BPMN chưa qua `FlowValidator` của `ai-agent-mcrs`: các khối `chat.*` và bước chờ người chưa được xây.
