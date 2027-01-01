# Plan: token của từng bước AI

Spec: `../specs/2027-01-01-ai-token-usage-design.md`. Nhánh: `feature/20261231_hien_token` (ai-agent-mcrs, dev-tool-web).

| Phase | Nội dung | Test đỏ | Xanh |
|---|---|---|---|
| 1 | mcrs: lưu và trả usage | 2850ed5 | 13d415f |
| 2 | web: hiển thị | e4b4ffd4 | df798ae0 |
| 3 | E2E local (fake SDK trả usage) | — | 4d205f4, pass 2027-01-01 |

## Task 1 — `integrations/agentsdk`, `modules/agenttask` (AC-01, AC-02)
`modules/agenttask/domain/TokenUsage` (record, Long không null); `SdkRunView.usage`; `AgentTask.recordUsage`; entity + mapper. Kiểm: `mvn -q -o clean test`.

## Task 2 — `modules/agenttask/application`, `modules/workflow/{application,api}` (AC-03)
`AgentTaskDetailView.usage`, `WorkflowTaskResponse.usage`; timeline query gọi application service của agenttask lấy task theo danh sách id (một truy vấn), gắn `aiCalls` vào `WorkflowTimelineStepResponse`. Kiểm: `mvn -q -o clean test`.

## Task 3 — dev-tool-web `features/workflow` (AC-04..06)
`models/workflow.dto.ts`, model thuần tính tổng (`models/token-usage.ts`), `pages/run-timeline` (summary + steps tab), `components/ai-result-drawer`, i18n vi/en. Dùng `app-table`, `app-key-value-list`, không import primeng. Kiểm: `npm run test -- --watch=false`, `npm run build-prod`.

## Task 4 — E2E local
`novel-translate-service/e2e/local/fake-ai-sdk.mjs` trả `usage`; `e2e/chapter-check/run.cjs` kiểm `aiCalls` của timeline và `usage` của một task.

## Đối chiếu checklist review
Package theo nghiệp vụ, `domain` không import Spring/Mongo; chỉ `integrations/` đụng SDK; mapping viết tay; DTO là record; test cho domain/service/component; i18n; responsive; không `primeng/*` trong feature.

## Deploy 2027-01-01
- `ai-agent-mcrs` master `0732141`, Jenkins #213, image `0732141-213` (bản trước `f72e9cb-212`).
- `dev-tool-web` master `a88ed39b`, Jenkins #158, image `a88ed39-158` (bản trước build #157).
- `novel-translate-service` master `d8a03a5`: chỉ đổi E2E, không deploy.
- Chưa kiểm được với model thật: sau deploy chưa có lượt gọi AI nào.
