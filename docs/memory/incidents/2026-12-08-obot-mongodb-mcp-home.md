---
title: MongoDB MCP trên Obot crash vì thiếu HOME
type: incident
permalink: code/incidents/2026-12-08-obot-mongodb-mcp-home
tags:
- obot
- mcp
- mongodb
- k8s
updated: 2026-12-08
---

# MongoDB MCP trên Obot crash vì thiếu HOME

Pod `ms1nh8fx` ("MongoDB Database") trong namespace `obot-mcp` bị `CrashLoopBackOff` hơn 1350 lần. Vì một server con hỏng nên DevToolMcp (server tổng hợp của Obot) hỏng theo.

## Observations
- [symptom] Log: `mongodb-mcp-server` (Node 26) báo `uv_os_homedir returned …` khi đọc `os.homedir()`
- [cause] Wrapper `mmmcp` của Obot chỉ truyền cho tiến trình con các biến liệt kê trong `NANOBOT_META_ENV`. Danh sách này chỉ có `MDB_MCP_CONNECTION_STRING`, nên tiến trình con không có `HOME`
- [fix] Thêm `HOME` vào `NANOBOT_META_ENV` của secret `obot-mcp/ms1nh8fx-mcp-config`, và đặt env `HOME=/home/user` trên deployment `ms1nh8fx`
- [gotcha] Đặt `HOME=/` hoặc `/tmp` từ Git Bash thì bị đổi thành đường dẫn Windows, dẫn tới lỗi `mmmcp: storage: sqlite ping failed`
- [gotcha] Obot quản lý deployment và secret này, nên có thể ghi đè bản sửa tay. Cách sửa gốc là thêm `HOME` trong cấu hình server ở giao diện Obot
- [gotcha] Đổi tên thư mục venv pip làm hỏng `*.exe` của nó, vì launcher ghi sẵn đường dẫn tuyệt đối

## Relations
- relates_to [[Git Bash tự đổi đường dẫn POSIX]]
- relates_to [[Bản đồ k8s]]
- relates_to [[MCP nằm trong cấu hình dự án]]
