# novel-translate-service — Design

## 1. Intent và why

Xây một microservice mới `novel-translate-service` trong tổ chức `devToolApplication`, dùng AI agent (qua `ai-agent-sdk-service`) để dịch tiểu thuyết dài kỳ Trung–Việt, quản lý bộ nhớ nhân vật/thuật ngữ xuyên chương, QA bản dịch, và sau này phục vụ một "web truyện convert" (FE đọc truyện đã dịch). Đây là bước tiếp theo của ý tưởng `novel-translation-project` (bộ skill file-based ban đầu), nhưng chuyển sang kiến trúc service có API cho FE và dữ liệu lưu MongoDB thay vì file.

## 2. Goals

- Dịch truyện dài kỳ theo chương, giữ bộ nhớ nhân vật/thuật ngữ/sự kiện có bằng chứng (evidence), đúng cutoff (không lộ dữ liệu tương lai).
- API cho FE (`dev-tool-web`): CRUD truyện/chương, trigger dịch, xem tiến độ, QA report, glossary.
- Tận dụng hạ tầng AI agent có sẵn (`ai-agent-sdk-service`) thay vì tự viết agent runtime.
- Có thể mở rộng sang các bước khác (QA, editing, narration/audio) qua cùng một cơ chế gọi agent.
- Theo đúng convention đang dùng trong tổ chức: Node/TS, Express, MongoDB, Keycloak, tsoa OpenAPI, Jenkins/K8s templates, permission model của `dev-tool-web`.

## 3. Non-goals (giai đoạn này)

- Không tự tích hợp TTS/audio (ngoài phạm vi, để sau).
- Không tự crawl/tải nguồn truyện từ web.
- Không xây "web truyện" (trang đọc công khai) — chỉ chuẩn bị API để sau này FE đó gọi.
- Không đi qua `ai-agent-mcrs` (quyết định rõ: gọi thẳng `ai-agent-sdk-service`).

## 4. Anti-goals

- Không để agent đọc được dữ liệu ngoài phạm vi job đang chạy (novelId/cutoff) qua MCP.
- Không commit bản dịch/memory khi QA chưa PASS.
- Không giả lập kết quả audio/QA khi chưa thực sự chạy.

## 5. Constraints

- Phải theo `fe-code-structure-rules.md` (FE) và convention Node service hiện có (`job-service`, `ai-agent-sdk-service`) cho BE — không có `be-code-structure-rules.md` bắt buộc (đó là rule riêng cho Java).
- `ai-agent-sdk-service`: agent là file commit git (`agent-home/source/agents/<tên>/`), build qua AgentSync, cần redeploy khi thêm agent.
- MCP servers của `ai-agent-sdk-service` chạy qua stdio, agent tự khởi chạy theo mỗi lần CLI chạy — không giữ tiến trình nền riêng.
- Keycloak là nguồn xác thực chung toàn tổ chức; mọi service mới phải khai role/permission theo đúng pattern `PermissionService` của FE.

## 6. Approaches đã chốt qua trao đổi (tóm tắt quyết định)

| Quyết định | Lựa chọn | Lý do |
|---|---|---|
| Ngôn ngữ BE | Node.js/TypeScript | Đồng bộ `ai-agent-sdk-service`/`job-service`, tái dùng `@devtoolapplication/core-*`, Keycloak, CI/CD sẵn có |
| Nơi lưu dữ liệu | MongoDB (không file workspace) | Truyện dài → context phải truy vấn chọn lọc, không nhồi hết vào prompt; đơn giản vận hành, không cần PVC share |
| Cách gọi AI dịch | Gọi thẳng `ai-agent-sdk-service` (`/v1/internal/ai/tasks/**`, role `AI_SDK_SERVICE`) | Bỏ qua gateway `ai-agent-mcrs` theo yêu cầu — đổi lại `novel-translate-service` tự quản lý vòng đời task (polling/timeout/retry) |
| Cách agent đọc context dài | MCP server **host trong chính `novel-translate-service`** (giống `trade-bot-mcrs`), tool: `get_chapter_source`, `search_glossary`, `get_memory_facts`, `get_recent_summaries`; auth bằng secret theo từng job, scope theo `novelId`+`cutoff` | Tránh nhồi hết context vào prompt; tránh agent đọc được dữ liệu tương lai |
| Phạm vi repo đụng tới | `novel-translate-service` (mới) + `ai-agent-sdk-service` (thêm agent) + `dev-tool-web` (thêm feature + permission) | Người dùng chốt làm cả 3 trong một lượt |

## 7. Kiến trúc tổng thể

```
dev-tool-web (Angular)
  features/novel-translate/  --- Keycloak JWT (NOVEL_TRANSLATE_*) --->  novel-translate-service

novel-translate-service (Node/TS, Express, Mongo)
  modules/novel          — registry truyện, chương, bản dịch, glossary, memory, QA
  modules/translation-job — tạo/poll/timeout/retry task dịch; gọi ai-agent-sdk-service
  modules/context-mcp     — MCP server in-process, tool đọc context theo job, scope cutoff
        |
        | role AI_SDK_SERVICE (Keycloak client-credentials)
        v
ai-agent-sdk-service (Node, có sẵn)
  agent-home/source/agents/novel-translation-agent/  — agent mới (AGENTS.md, skill, MCP connector entry)
        |
        | MCP stdio connector, bootstrap theo mỗi lần chạy
        v
  MCP tool của novel-translate-service (qua HTTP, secret theo job)
```

## 8. Data model (MongoDB, novel-translate-service)

- `novels`: id, title, sourceLanguage, targetLanguage, genre, translationProfile, profileVersion, chapterCount, rights{status, note}.
- `chapters`: novelId, chapterId (000001...), title, segments[{id, text}], sourceHash.
- `translations`: novelId, chapterId, stage(draft/edited/final), version, segments[{id,text}], sourceHash, createdAt.
- `glossaryEntries`: novelId, original, translated, aliases[], type, scope, status(PROPOSED/APPROVED/LOCKED/DEPRECATED), evidenceRef.
- `memoryFacts`: novelId, entityId, field, value, chapter, evidenceRef, status(PROPOSED/CONFIRMED/REJECTED), effectiveFrom, effectiveTo.
- `summaries`: novelId, chapterId, chapter, text, evidenceRefs[].
- `qualityReports`: novelId, chapterId, sourceVersion, candidateVersion, status(PASS/FAIL/BLOCKED), issues[], checks[].
- `translationJobs`: novelId, chapterId, pipelineId, workflow(TRANSLATE/QA/EDIT/MEMORY_EXTRACT/NARRATE), status(PENDING/RUNNING/PASSED/FAILED/BLOCKED/TIMEOUT), agentTaskId (id bên `ai-agent-sdk-service`), callbackReceivedAt, createdAt/updatedAt. Một "dịch chương" của FE = nhiều `translationJobs` cùng `pipelineId`, chạy nối tiếp (TRANSLATE → QA → EDIT nếu cần → MEMORY_EXTRACT).
- `progress`: novelId, lastContiguousCommitted, chapters{chapterId: status}.

## 9. API v1 (novel-translate-service, cho FE)

- `GET/POST /v1/novels`, `GET /v1/novels/:id`
- `GET /v1/novels/:id/chapters`, `GET /v1/novels/:id/chapters/:n`
- `POST /v1/novels/:id/chapters` — nhập chương mới: nhận raw text (service tự chia segment theo câu/đoạn, giữ hội thoại nguyên vẹn) hoặc `segments[]` đã chia sẵn.
- `POST /v1/novels/:id/chapters/:n/translate` → tạo pipeline `translationJobs` (TRANSLATE→QA→EDIT?→MEMORY_EXTRACT), gọi agent, trả `pipelineId`
- `GET /v1/translation-pipelines/:pipelineId` → trạng thái từng job trong pipeline (cho FE poll)
- `GET /v1/novels/:id/glossary`, `PUT /v1/novels/:id/glossary/:entryId`, `POST /v1/novels/:id/glossary/:entryId/approve` (PROPOSED→APPROVED, quyền CONFIG_WRITE)
- `GET /v1/novels/:id/memory-facts` (đọc; tự CONFIRMED khi QA của chapter tương ứng PASS, không cần duyệt tay)
- `GET /v1/novels/:id/quality/:chapterId`
- Internal: `POST /v1/internal/translation-jobs/:jobId/callback` (nhận callback từ `ai-agent-sdk-service` khi 1 job trong pipeline xong) + reconciler nền quét job `RUNNING` quá hạn (timeout) để retry/đánh dấu `TIMEOUT`, không chỉ dựa vào callback.
- MCP endpoint riêng (không qua router FE, HTTP trực tiếp — đã xác nhận `ai-agent-sdk-service` hỗ trợ `transport: "http"` native qua `mcpConfigResolver.ts`, không cần cầu nối stdio): tool `get_chapter_source(jobId,...)`, `search_glossary(jobId,...)`, `get_memory_facts(jobId,...)`, `get_recent_summaries(jobId,...)`. Auth 2 lớp: (1) bearer token tĩnh cấu hình ở agent runtime (biến môi trường, giống `FACEBOOK_MCP_TOKEN`), xác nhận "đây là agent runtime hợp lệ"; (2) mọi tool call bắt buộc kèm `jobId` — service tra `jobId` phải đang `RUNNING` mới trả dữ liệu, dùng đúng `novelId`/`cutoff` của job đó. Token tĩnh không tự cho phép đọc ngoài phạm vi; phạm vi do tham số `jobId` + trạng thái job quyết định.

## 10. Phân quyền (theo đúng convention `dev-tool-web` PermissionService)

**Role mới** (Keycloak realm role, thêm vào `AppRole` trong `permission.service.ts`):
`NOVEL_TRANSLATE_VIEWER`, `NOVEL_TRANSLATE_OPERATOR`, `NOVEL_TRANSLATE_ADMIN`.

**Permission mới** (`AppPermission`):
`NOVEL_TRANSLATE_READ`, `NOVEL_TRANSLATE_EXECUTE` (trigger dịch/QA), `NOVEL_TRANSLATE_CONFIG_WRITE` (sửa glossary/style profile, tạo truyện mới).

**Mapping** (`APP_ROLE_PERMISSIONS`):
- VIEWER: `ADMIN_OVERVIEW_READ`, `NOVEL_TRANSLATE_READ`
- OPERATOR: + `NOVEL_TRANSLATE_EXECUTE`
- ADMIN: + `NOVEL_TRANSLATE_CONFIG_WRITE`

**Backend** `novel-translate-service` validate cùng role/permission này qua `@devtoolapplication/core-security` (Keycloak JWT), route admin tách riêng khỏi route user theo đúng `SERVICE_GUIDE.md` pattern (`app/controllers/admin` vs `app/controllers`), dù ở đây là TS nên là `src/modules/<domain>/api/admin` vs `api`.

**Service-to-service**: client-credentials của `novel-translate-service` cần role `AI_SDK_SERVICE` (role nội bộ `ai-agent-sdk-service` yêu cầu cho route `/v1/internal/ai/tasks/**`).

**MCP job auth**: secret riêng/job, không phải Keycloak — sinh khi tạo `translationJobs`, truyền cho agent qua config MCP lúc gọi task, agent dùng secret đó gọi MCP tool; `novel-translate-service` tra secret → đúng `novelId`/`cutoff` mới cho đọc.

## 11. Những việc cần làm (builder tự quyết phần chi tiết)

1. Scaffold repo `novel-translate-service` (Express+TS+Mongo+tsoa+Keycloak, theo khung `job-service`).
2. Implement modules: `novel`, `translation-job`, `context-mcp`.
3. Thêm agent `novel-translation-agent` vào `ai-agent-sdk-service` (port skill dịch cũ sang bản "nhận context qua MCP + outputSchema" thay vì đọc/ghi file).
4. Đăng ký callback credential cho clientId của `novel-translate-service` trong `ai-agent-sdk-service`.
5. Thêm feature `features/novel-translate/` vào `dev-tool-web` + role/permission mới trong `permission.service.ts`.
6. Khai báo Keycloak realm roles/permissions mới (không tự thao tác Keycloak admin — ghi rõ cần ai đó cấu hình).

## 12. Những gì chưa quyết — để builder hỏi hoặc tự chọn hợp lý

- Tên chính xác route tsoa/OpenAPI, cấu trúc thư mục chi tiết trong `novel-translate-service`.
- Cơ chế polling/timeout cụ thể trong `translation-job` (interval, số lần retry).
- Format chính xác `outputSchema` gửi cho agent mỗi loại workflow (translate/QA/memory-extract).
