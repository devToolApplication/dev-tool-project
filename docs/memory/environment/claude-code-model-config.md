---
title: Cấu hình model Claude Code qua proxy OpusMax
type: environment
permalink: code/environment/claude-code-model-config
tags:
- claude-code
- opusmax
- config
updated: 2026-12-08
---

# Cấu hình model Claude Code qua proxy OpusMax

## Observations
- [gotcha] Claude Code cho VS Code chỉ lưu `effortLevel` cho các model ID chuẩn của Claude. Nếu chọn thẳng model ID có dấu chấm của OpusMax thì mất phần chọn effort
- [fix] Trong `~/.claude/settings.json`, đặt `model` là ID chuẩn (ví dụ `claude-opus-4-8`) và ánh xạ sang ID của OpusMax qua `modelOverrides` (ví dụ `claude-opus-4.7`)
- [why] Extension nhận ID chuẩn là model hỗ trợ effort, rồi `modelOverrides` gửi ID thật sang proxy
- [gotcha] ID model đổi theo thời gian, nên kiểm tra lại ID hiện tại trước khi chép

## Relations
- relates_to [[MCP nằm trong cấu hình dự án]]
