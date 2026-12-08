# Basic Memory làm sổ tay chung của team — Thiết kế ngắn

Ngày: 2026-12-08 · Kích thước: thay đổi nhỏ

## Mục đích

- `docs/` (standards, rules, specs) là **luật bắt buộc**: phải tuân theo, có review.
- `docs/memory/` là **sổ tay kinh nghiệm dùng chung cho cả team**: tra khi cần, không bắt buộc. Đọc/ghi qua basic-memory MCP, cả Claude Code lẫn Codex dùng chung một nguồn.
- Thứ gì đã thành quy tắc bắt buộc thì chuyển sang `docs/standards/`, không để trong memory.

## Lưu gì / không lưu gì

Lưu (thứ đọc code hay repo không thấy được):

| Nhóm | Thư mục | Ví dụ |
|---|---|---|
| Code theo service | `services/<tên-service>/` | Bẫy, chỗ dễ hỏng, lý do code có hình dạng hiện tại, điểm vào khi sửa, nợ kỹ thuật đã biết |
| Luồng xuyên service | `flows/` | FE → `ai-agent-mcrs` → execute service: Feign hay WebClient, vì sao |
| Sự cố và cách xử lý | `incidents/` | MongoDB MCP trên Obot crash vì thiếu `HOME` |
| Điều bất ngờ của môi trường | `environment/` | Git Bash đổi path `/tmp`; package ES MCP đọc `ES_HOST`; `uvx` lỗi khóa file |
| Bản đồ hạ tầng | `infra/` | Namespace, ingress, **tên** secret (không ghi giá trị) |
| Quyết định và lý do | `decisions/` | Chuyển MCP vào `.mcp.json`; bỏ Obot cho Jenkins |
| Trạng thái việc đang làm | `work/` | Tradebot đang ở giai đoạn nào, việc dở, đang chờ gì |

Không lưu: rule và chuẩn code (đã có trong `docs/standards/`), cấu trúc code và quan hệ gọi hàm (đã có `gitnexus`), lịch sử commit, mật khẩu, token, chuỗi kết nối, những gì chỉ có ý nghĩa trong một buổi làm việc.

## Cách tiếp cận

| Hướng | Đánh đổi | Kết quả |
|---|---|---|
| **A. Hướng dẫn trong `CLAUDE.md` và `AGENTS.md`** | Đơn giản, giống nhau cho Claude và Codex; AI có thể quên tra | **Chọn** |
| B. A thêm hook cho Claude (nạp danh mục khi mở session, nhắc ghi khi kết thúc) | Ít quên hơn; tốn token, dễ sinh ghi chú vụn, Codex không có hook tương đương | Không chọn: ngược với ý "tra khi cần". Có thể thêm sau nếu AI hay quên tra |
| C. A thêm các skill của basic-memory | Quy trình ghi chú bài bản; chỉ có cho Claude, cách viết chưa khớp chuẩn team | Không chọn |

## Thiết kế

1. **Nơi lưu:** `D:\Code\docs\memory\` trong repo gốc, commit lên. Ghi chú cho mọi service nằm tập trung ở đây, không đặt trong từng submodule.
2. **Project basic-memory:** tên `code`, trỏ tới `docs/memory`.
   - Cấu hình project nằm ở từng máy (`~/.basic-memory/config.json`). `tools/basic-memory/setup.ps1` sẽ đăng ký project này, chạy lặp lại không lỗi.
   - Gỡ project `dev-tool-web`, vì nó đang trỏ vào thư mục mã nguồn frontend.
3. **Định dạng ghi chú:** Markdown chuẩn của basic-memory, gồm:
   - frontmatter có `title`, `type` (theo nhóm ở bảng trên) và `tags`
   - các dòng ghi nhận dạng `- [category] …`
   - các liên kết dạng `- relates_to [[…]]`
   - mỗi ghi chú một chủ đề, có ngày cập nhật
4. **Hướng dẫn cho AI**, thêm một mục ngắn vào `CLAUDE.md` và `AGENTS.md`:
   - **Đọc:** trước khi làm việc trên một service hoặc khi gỡ lỗi, tìm trong project `code` bằng `bm_search`.
   - **Ghi:** gặp bẫy, sự cố, quyết định hoặc trạng thái đáng giữ thì ghi hoặc cập nhật ghi chú, rồi báo người dùng một dòng.
   - **Giới hạn:** không ghi bí mật. Không biến memory thành rule: thứ bắt buộc thì đề xuất đưa vào `docs/standards/`.
5. **Review:** ghi chú trong `docs/memory/` đi cùng PR như tài liệu khác. AI không tự commit.
6. **Chuyển bộ nhớ cũ:** 22 file bộ nhớ tự động của Claude (`~/.claude/projects/D--Code/memory`) được phân loại:
   - kinh nghiệm về dự án → chuyển sang `docs/memory/`
   - thứ đã là quy tắc → đối chiếu với `docs/standards/`, bổ sung nếu thiếu
   - sở thích cá nhân về cách làm việc → giữ lại trong bộ nhớ của Claude

## Để người làm tự quyết

- Danh sách thẻ (`tags`) cụ thể và mẫu frontmatter của từng nhóm.
- Cách phân loại chi tiết từng file trong 22 file bộ nhớ cũ.
- Câu chữ cụ thể của mục hướng dẫn trong `CLAUDE.md` và `AGENTS.md`.
