---
title: Git Bash tự đổi đường dẫn POSIX
type: environment
permalink: code/environment/git-bash-path-conversion
tags:
- windows
- git-bash
- kubectl
updated: 2026-12-08
---

# Git Bash tự đổi đường dẫn POSIX

## Observations
- [gotcha] Git Bash (MSYS) tự đổi tham số dạng `/home/user` hoặc `/tmp` thành `C:/Program Files/Git/...` khi truyền cho chương trình Windows như `kubectl` hay `node`
- [symptom] Lệnh `kubectl set env ... HOME=/home/user` để lại giá trị `C:/Program Files/Git/home/user` trong pod
- [fix] Đặt `export MSYS_NO_PATHCONV=1` trước lệnh, hoặc chạy lệnh đó bằng PowerShell
- [gotcha] Trong `node -e '...'` chạy từ Bash, `\` trong chuỗi bị nuốt. Nên dùng `/` cho đường dẫn Windows

## Relations
- relates_to [[MongoDB MCP trên Obot crash vì thiếu HOME]]
