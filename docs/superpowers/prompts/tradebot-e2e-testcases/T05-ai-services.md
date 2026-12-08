# T5 — ai-agent-mcrs, ai-agent-sdk-service, tradebot-mcp (file `50-ai-agent-mcrs-sdk-mcp.md`, tiền tố AGT)

Đọc và tuân thủ `docs/superpowers/prompts/tradebot-e2e-testcases/00-common.md`. Điều kiện: T0 và T1 đã xong.

**Đọc:**
- `docs/superpowers/specs/tradebot/ai-agent-mcrs.md`, `docs/superpowers/specs/tradebot/ai-agent-sdk-service.md`, `docs/superpowers/specs/tradebot/tradebot-mcp.md`
- `docs/superpowers/specs/tradebot/decisions/ADR-001-ai-agent-integration.md`
- `docs/superpowers/plans/2026-12-04-tradebot-ai-agent-mcrs.md`, `docs/superpowers/plans/2026-12-04-tradebot-ai-agent-sdk-service.md`, `docs/superpowers/plans/2026-12-04-tradebot-mcp.md`
- `docs/superpowers/plans/2026-12-04-ai-agent-sdk-service-migration.md` (nếu liên quan)

**Phạm vi:**
- ai-agent-mcrs:
  - `POST /v1/internal/sdk/tasks/runs` (giữ nguyên `requestContext.jobId`), cancel;
  - lỗi Feign 404 → `NOT_FOUND`, 5xx → `DEPENDENCY_UNAVAILABLE`;
  - `taskId` sai định dạng → 400;
  - secret `tradebot-callback-auth`.
- sdk-service:
  - chạy agent `tradebot-analyst` với `TRADEBOT_MCP_URL`/`TRADEBOT_MCP_TOKEN`, đủ 11 tool bắt buộc;
  - cancel giết cả cây process (Windows `taskkill /T /F`, Linux `-pid`);
  - trạng thái `CANCELLED`;
  - callback chỉ gửi một lần (complete/fail/cancel có điều kiện, chạy đua nhau);
  - timeout `execution_timeout_ms`.
- tradebot-mcp:
  - đủ 39 tool, mỗi tool gọi đúng path tradebot (bảng trong plan);
  - zod `.strict()` từ chối field lạ;
  - `encodeURIComponent` cho id có `:`;
  - token cache tới 30 giây trước khi hết hạn, chỉ một request lấy token cùng lúc;
  - retry GET khi 503 hoặc lỗi mạng, KHÔNG retry POST;
  - inbound token sai → 401;
  - Streamable HTTP không giữ state;
  - NetworkPolicy chỉ cho phép đúng nguồn.
- Luồng thật (đánh dấu rõ): tradebot gửi task → ai-agent-mcrs → sdk-service → agent gọi tool MCP → tradebot nhận lời gọi có `X-AI-Job-Id` → callback về tradebot.

**Output:**
- `docs/superpowers/test-cases/tradebot/50-ai-agent-mcrs-sdk-mcp.md`;
- điền cột TC trong `99-traceability.md`.
