---
title: uvx không cài được basic-memory trên Windows
type: environment
permalink: code/environment/uv-file-lock
tags:
- uv
- python
- basic-memory
- windows
updated: 2026-12-08
---

# uvx không cài được basic-memory trên Windows

## Observations
- [symptom] `uvx basic-memory` và `uv tool install basic-memory` lỗi `failed to remove directory ... pywin32-312.data` (hoặc `greenlet-...data`): "used by another process"
- [cause] Chưa xác định. Nghi do phần mềm diệt virus hoặc trình lập chỉ mục khóa thư mục tạm. Đặt `UV_LINK_MODE=copy` hay `UV_CONCURRENT_INSTALLS=1` đều không giúp
- [fix] Cài bằng pip trong venv Python 3.12: chạy `powershell -File tools/basic-memory/setup.ps1`. MCP trỏ tới `~/.basic-memory-venv-py312/Scripts/basic-memory.exe`
- [gotcha] Lần chạy đầu tải hơn 100 gói, vượt timeout kết nối 30 giây của Claude Code. Cài trước rồi mới bật MCP
- [gotcha] Khởi động mất khoảng 12–20 giây. Codex đặt `startup_timeout_sec = 120`

## Relations
- relates_to [[MCP nằm trong cấu hình dự án]]
