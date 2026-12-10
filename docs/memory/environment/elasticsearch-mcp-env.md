---
title: Elasticsearch MCP đọc ES_HOST
type: environment
permalink: code/environment/elasticsearch-mcp-env
tags:
- mcp
- elasticsearch
updated: 2026-12-08
---

# Elasticsearch MCP đọc ES_HOST

## Observations
- [gotcha] Package `@awesome-ai/elasticsearch-mcp` đọc `ES_HOST`, không đọc `ES_URL`. Nhiều mẫu cấu hình khác dùng `ES_URL`
- [symptom] Server báo "Elasticsearch URL cannot be empty" rồi thoát. Claude Code chỉ hiện "Connection closed"
- [fix] Dùng `ES_HOST`, `ES_USERNAME`, `ES_PASSWORD`. Thông tin đăng nhập lấy từ secret k8s `system-infra/elastic-static-credentials`
- [gotcha] Cert của ingress tự ký nên cần `NODE_TLS_REJECT_UNAUTHORIZED=0`

## Relations
- relates_to [[MCP nằm trong cấu hình dự án]]
- relates_to [[Bản đồ k8s]]
