---
title: Sổ tay team
type: index
tags:
- memory
- index
permalink: code/readme
---

# Sổ tay team (basic-memory)

`docs/standards/` là **luật bắt buộc**. Thư mục này là **sổ tay kinh nghiệm**: tra khi cần, không bắt buộc. Nó ghi những gì đọc code hay repo không thấy được. Khi một ghi chú trở thành quy tắc bắt buộc, chuyển nó sang `docs/standards/` và xóa ở đây.

Claude Code và Codex đọc và ghi sổ tay qua basic-memory MCP, project `code`. Ghi chú được review cùng PR như mọi tài liệu khác.

## Thư mục

| Thư mục | Lưu gì |
|---|---|
| `services/<tên-service>/` | Bẫy, chỗ dễ hỏng, lý do code có hình dạng hiện tại, điểm vào khi sửa, nợ kỹ thuật đã biết |
| `flows/` | Luồng đi qua nhiều service và lý do chọn cách gọi |
| `incidents/` | Sự cố: triệu chứng, nguyên nhân, cách sửa (đặt tên `YYYY-MM-DD-<chủ-đề>.md`) |
| `environment/` | Điều bất ngờ của máy, công cụ, MCP, CI |
| `infra/` | Bản đồ hạ tầng: namespace, ingress, **tên** secret |
| `decisions/` | Quyết định và lý do (đặt tên `YYYY-MM-DD-<chủ-đề>.md`) |
| `work/` | Trạng thái việc đang làm: giai đoạn, việc dở, đang chờ gì |

**Không lưu:**
- rule và chuẩn code (đã có trong `docs/standards/`)
- cấu trúc code và quan hệ gọi hàm (đã có `gitnexus`)
- lịch sử commit
- **mật khẩu, token, chuỗi kết nối**: chỉ ghi tên secret và nơi lấy
- những gì chỉ có ý nghĩa trong một buổi làm việc

## Định dạng ghi chú

Mỗi ghi chú chỉ nói về một chủ đề. Khi sửa, cập nhật dòng `updated`.

```markdown
---
title: Elasticsearch MCP đọc ES_HOST
type: environment        # services | flow | incident | environment | infra | decision | work
tags: [mcp, elasticsearch]
updated: 2026-12-08
---

# Elasticsearch MCP đọc ES_HOST

Mô tả ngắn gọn bối cảnh.

## Observations
- [gotcha] Package `@awesome-ai/elasticsearch-mcp` đọc `ES_HOST`, không đọc `ES_URL`
- [fix] Đổi tên biến trong `.mcp.json` và `.codex/config.toml`

## Relations
- relates_to [[MCP nằm trong cấu hình dự án]]
```

Các category thường dùng: `gotcha`, `fix`, `cause`, `symptom`, `decision`, `why`, `entrypoint`, `debt`, `status`.

## Cài đặt trên máy mới

```powershell
powershell -File tools/basic-memory/setup.ps1
```

Script cài basic-memory vào venv Python 3.12 và đăng ký project `code` trỏ tới thư mục này. Có thể chạy lại nhiều lần mà không lỗi.
