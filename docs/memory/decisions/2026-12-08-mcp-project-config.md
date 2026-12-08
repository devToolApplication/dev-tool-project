---
title: MCP nằm trong cấu hình dự án
type: decision
permalink: code/decisions/2026-12-08-mcp-project-config
tags:
- mcp
- claude-code
- codex
- obot
updated: 2026-12-08
---

# MCP nằm trong cấu hình dự án

## Observations
- [decision] Mọi MCP khai báo trong `.mcp.json` (cho Claude Code) và `.codex/config.toml` (cho Codex). Cấu hình MCP cấp user (`~/.claude.json`) để trống
- [why] Muốn cấu hình MCP gắn với dự án, không rải ở cấp máy
- [decision] Trên máy cá nhân, cho phép lưu bí mật dạng plain text trong hai file này để MCP chạy được ngay
- [gotcha] **`.mcp.json` được git theo dõi.** Không bao giờ commit giá trị bí mật trong file này. Trước khi commit, đổi giá trị thành tham chiếu biến môi trường `${VAR}`, hoặc bỏ file khỏi commit. `.codex/config.toml` thì an toàn vì `.codex/` đã nằm trong `.gitignore`
- [decision] Jenkins MCP chạy trực tiếp bằng `npx @kud/mcp-jenkins`, không qua Obot. Thông tin lấy từ secret `obot-mcp/ms1lw9fx-mcp-config`
- [decision] Bỏ `facebook` (server tự viết, chết) và `GoogleMcp` (token Obot hết hạn, lỗi 401). DevToolMcp cũng đã được gỡ khỏi cấu hình
- [why] DevToolMcp gộp nhiều server và khởi động tuần tự: `initialize` mất khoảng 60 giây, `tools/list` thêm khoảng 75 giây. Chỉ một server con hỏng là cả DevToolMcp hỏng
- [gotcha] Trên Windows, Codex cần bọc lệnh `npx` thành `cmd /c npx …`
- [status] Ngày 2026-12-08 đã gọi thử tool thật trên excel, basic-memory, figma, kubernetes, mongodb, elasticsearch, jenkins và gitnexus. figma cần plugin Figma đang mở, mongodb cần gọi `connect` trước

## Relations
- relates_to [[Elasticsearch MCP đọc ES_HOST]]
- relates_to [[uvx không cài được basic-memory trên Windows]]
- relates_to [[MongoDB MCP trên Obot crash vì thiếu HOME]]
