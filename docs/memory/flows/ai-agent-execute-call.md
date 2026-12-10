---
title: ai-agent-mcrs gọi execute service
type: flow
permalink: code/flows/ai-agent-execute-call
tags:
- ai-agent
- feign
- webclient
- flow
updated: 2026-12-08
---

# ai-agent-mcrs gọi execute service

Luồng: FE → `ai-agent-mcrs` → execute service, gọi server-to-server.

## Observations
- [decision] FE không gọi thẳng execute service. Mọi request đi qua `ai-agent-mcrs`, service này proxy hoặc tổng hợp kết quả
- [why] Execute service là dịch vụ nội bộ, không mở ra ngoài
- [decision] API kiểu CRUD (request/response) gọi bằng OpenFeign, có sẵn trong core-lib
- [decision] API streaming (SSE, chạy lâu) gọi bằng WebClient
- [why] Feign không hỗ trợ streaming. Tách hai cách gọi để tránh dùng nhầm công cụ
- [entrypoint] Khi FE cần thêm API về agent execution hoặc account: tạo endpoint ở `ai-agent-mcrs` trước, rồi gọi sang execute service
- [gotcha] Cả hai cách gọi đều cần token service account (client credentials của Keycloak)
- [gotcha] Execute service hiện không có submodule riêng mang tên `ai-agent-excute-service`. Nên xác minh service đích, có thể là `ai-agent-sdk-service`

## Relations
- part_of [[Tech stack và bố cục dự án]]
