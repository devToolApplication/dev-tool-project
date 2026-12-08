---
title: Tech stack và bố cục dự án
type: infra
permalink: code/infra/tech-stack
tags:
- architecture
- stack
updated: 2026-12-08
---

# Tech stack và bố cục dự án

Workspace `D:\Code` là nền tảng microservices, có một frontend Angular. Mỗi service có Dockerfile riêng và xác thực qua Keycloak. Các service, lib và web là git submodule.

## Observations
- [stack] FE `web/dev-tool-web`: Angular 21 (standalone, signals); PrimeNG bọc trong các component `app-*`; Tailwind CSS 4; ECharts 6, Lightweight Charts 5, CodeMirror 6, JointJS 4; STOMP qua WebSocket; `keycloak-js` 26; Luxon 3
- [stack] BE: Spring Boot 3.5 / Java 21 chạy trên Jetty (không dùng Tomcat); MongoDB, Redis + Caffeine (L1/L2), Kafka, OAuth2 với Keycloak, OpenFeign, Micrometer/Prometheus, Log4j2, SpringDoc
- [stack] Lib dùng chung: `libs/develop-tool-core-lib` (Java) và `libs/develop-tool-nodejs-core-lib` (Node)
- [layout] Service hiện có (2026-12-08): `ai-agent-mcrs`, `ai-agent-sdk-service`, `develop-tool-consumer`, `file-mcrs`, `job-service`, `mcp-platform`, `trade-bot-mcrs`
- [layout] FE `src/app/`: `core/` (auth, http, i18n, models, services), `features/` (admin, dashboard, settings…), `shared/` (component, ui, pipe, utils)
- [gotcha] Bản ghi cũ còn nhắc `ai-agent-excute-service`, `job-scheduler-api`, `craw-service`, `proxy-service`. Không còn submodule nào mang các tên này, cần kiểm tra trước khi dựa vào
- [why] Chuẩn code bắt buộc nằm trong `docs/standards/`. Ghi chú này chỉ là bản đồ để định hướng

## Relations
- relates_to [[Bản đồ k8s]]
- relates_to [[ai-agent-mcrs gọi execute service]]
