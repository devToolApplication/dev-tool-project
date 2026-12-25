# ai-agent-sdk-service: chuyển runtime sang SDK chính thức

Ngày: 2026-12-25 · Service: `services/ai-agent-sdk-service` · Đã đối chiếu với commit `acbd323`

## 1. Mục đích

Service đang spawn CLI `codex` và `claude` rồi tự bóc tách stdout: parse hai nơi, đoán mã phiên và lỗi bằng chuỗi, cắt stdout ở 1 MB (mất câu trả lời cuối). Thay cả hai runtime bằng SDK chính thức để kết quả đến dưới dạng dữ liệu có kiểu, và **giữ nguyên mọi tham số đang truyền cho CLI**.

### Mục tiêu
- Câu trả lời, JSON, mã phiên, usage và lỗi nằm ở field riêng.
- API request, hành vi MCP, resume, timeout, huỷ và stream giữ như hiện tại.

### Không làm
- Không thêm provider mới (`agy`, Gemini).
- Không đổi hàng đợi, preflight, callback auth, hay `runtimeSupervisor` (login/version vẫn gọi CLI).
- Không xoá `execution.stdout` trong đợt này.

### Thất bại nếu
- Một tham số trong mục 4 bị mất mà test không phát hiện.
- Token xuất hiện trên dòng lệnh, trong log hoặc response.
- Task bị timeout hoặc huỷ mà còn tiến trình MCP con chạy lại.

## 2. Phương án đã cân nhắc

| Phương án | Được | Mất |
|---|---|---|
| 1. Giữ CLI, gom parser theo provider | Ít thay đổi | Vẫn tự bảo trì parser |
| **2. Thay cả hai runtime bằng SDK (đã chọn)** | Bỏ gần hết phần parse | Đổi nhiều một lúc |
| 3. Từng bước, Claude trước | Lùi được từng phần | Hai cách chạy song song một thời gian |

Người yêu cầu chọn 2, kèm điều kiện giữ đủ tham số hiện tại.

## 3. Kiến trúc

- `AgentRuntime.execute(request, context)` và `AgentRuntimeProvider` không đổi, nên `aiTaskService` và hàng đợi không phải sửa cách gọi.
- Hai adapter mới đặt ở `src/integrations/codex/` và `src/integrations/claude/` theo mục 2.1 của quy chuẩn Node.js; sửa rule `arch:check` để cho phép. Việc lắp ghép ở `main.ts`.
- Xoá khi xong: `agentCliRuntime.ts`, `agentCliOutput.ts`, phần profile trong `agentCliFiles.ts`, `codexCliPath.ts` nếu không còn ai dùng, và parser thứ hai trong `aiTaskCallbackService.ts`.
- `cliProcessRunner.ts` bị xoá; phần dọn cây tiến trình chuyển vào adapter Claude (xem mục 6).
- Phiên bản ghim: `@openai/codex-sdk@0.180.0` (khớp CLI đang dùng), `@anthropic-ai/claude-agent-sdk@0.3.357` (khớp `claude-code` 2.1.357).
- `@modelcontextprotocol/sdk` nâng từ `^0.5.0` lên `^1.29.0` (peer dependency của Claude Agent SDK). `mcpHealthChecker.ts` đang dùng thư viện này nên phải kiểm thử lại. Thêm peer `@anthropic-ai/sdk >=0.93.0`.

## 4. Ánh xạ tham số (bắt buộc giữ đủ)

### Codex

| Hiện tại | Với SDK |
|---|---|
| `exec` + prompt qua stdin | `thread.runStreamed(prompt)` (SDK cũng gửi qua stdin) |
| `--json` | SDK luôn bật |
| `-C <dir>` | `workingDirectory` |
| `--skip-git-repo-check` | `skipGitRepoCheck: true` |
| `--dangerously-bypass-approvals-and-sandbox` (khi agent có MCP) | `sandboxMode: "danger-full-access"` + `approvalPolicy: "never"`, cùng điều kiện. Cần test gọi tool MCP thật |
| `-m` | `model` |
| `-c model_reasoning_effort=…` | `modelReasoningEffort` |
| `--output-schema <file>` | `turnOptions.outputSchema` |
| `resume <threadId>` | `resumeThread(threadId)` |
| `-p <profile>` (bung `${VAR}` trong `config.toml`) | **SDK không hỗ trợ**, xem mục 5 |
| env `CODEX_HOME`, `CODEX_PROJECT_HOME`, `CODEX_AUTH_CREDENTIALS_STORE=file` + env allowlist | `env` (SDK không kế thừa `process.env` khi có `env`, giống hiện tại) |
| `timeoutMs`, `signal` | `AbortSignal.any([signal, AbortSignal.timeout(ms)])` |
| Đường dẫn binary | `codexPathOverride` chỉ dùng nếu cần cho mục 6 |

### Claude

| Hiện tại | Với SDK |
|---|---|
| `--print` + prompt qua stdin | `query({ prompt, options })` |
| `--mcp-config <settings.json> --strict-mcp-config` | `extraArgs` với đúng hai cờ này, để CLI tự bung `${VAR}` như cũ |
| `--output-format json --json-schema` | `outputFormat: { type: "json_schema", schema }` |
| `--include-partial-messages` (khi stream) | `includePartialMessages: true` |
| `--resume` | `resume` |
| `--model`, `--effort` | `model`, `effort` |
| `CLAUDE_CONFIG_DIR` + env allowlist | `env` |
| cwd | `cwd` |
| Binary trong `node_modules/.bin/claude` | `pathToClaudeCodeExecutable` (giữ symlink musl trong Dockerfile) |
| System prompt mặc định của CLI | `systemPrompt: { type: "preset", preset: "claude_code" }`. **Bỏ qua dòng này thì agent đổi hành vi** |
| Nạp `CLAUDE.md`, settings | Không đặt `settingSources` (mặc định nạp hết như CLI) |

### Giữ nguyên ở tầng service
- File JSON tạm cho `requestContext` và đoạn prompt trỏ tới nó.
- Chạy lại phiên mới khi mất session, hoặc (Codex) khi không compact được; vẫn nhận diện bằng thông báo lỗi.
- Kiểm tra kết quả theo `outputSchema` bằng Zod (`OUTPUT_SCHEMA_INVALID`).
- Claude không stream khi có `outputSchema`.
- Toàn bộ field của API request và nội dung callback.

## 5. Thay cho profile của Codex

Không được chuyển token sang `--config` vì sẽ lộ trên dòng lệnh. Cách làm:

1. Trong `agent-home/agents/*/codex/config.toml`, thay header `Authorization = "Bearer ${X}"` bằng `bearer_token_env_var = "X"`.
2. Giá trị không bí mật còn dùng `${VAR}` (ví dụ `url`) được truyền qua tuỳ chọn `config` của SDK.
3. Gặp `${VAR}` ở header hay chỗ chứa bí mật khác: task thất bại với message bắt đầu bằng `BLOCKED_CONFIG:`, không gửi chuỗi chưa bung.
4. `McpConfigResolver` (dùng cho preflight) đọc thêm `bearer_token_env_var`.

Đã thử trên `codex-cli 0.180.0`: `bearer_token_env_var` và ghi đè `url` bằng `-c` đều được nhận (`codex mcp get`). Chưa thử kết nối thật tới MCP server.

`agentHomeTemplateSync` ghi đè `config.toml` mỗi lần khởi động, nên môi trường đang chạy nhận cấu hình mới. Token của `GoogleMcp` dùng biến `GMAIL_MCP_TOKEN` (agent Claude đã tham chiếu biến này nhưng chưa nằm trong allowlist).

### Token đang nằm trong repo
`agent-home/agents/playwright-agent/codex/config.toml` chứa một Bearer token viết thẳng cho `GoogleMcp`. Đợt này chuyển sang biến môi trường. **Token đó cần được thu hồi và cấp lại**, vì đã có trong lịch sử git.

## 6. Kết quả, lỗi và tiến trình

`AgentExecutionResult` và response thêm: `finalText`, `usage`, `errorMessage` (chỉ lỗi provider báo trong event, không kèm stderr). `threadId`, `structuredOutput`, `errorCode` giữ tên.

| Field | Codex | Claude |
|---|---|---|
| `finalText` | `agent_message` cuối cùng | `result` |
| `structuredOutput` | parse `finalText` | `structured_output` |
| `threadId` | event `thread.started` | `session_id` |
| `usage` | `turn.completed` | `result.usage` |
| lỗi | `turn.failed`, `error`, exception | `result.subtype`, exception |

- `finalText` lấy từ event, không phụ thuộc giới hạn 1 MB.
- `execution.stdout`: mỗi event một dòng JSON, vẫn giới hạn 1 MB. Stream `stdout` phát cùng các dòng đó.
- `errorCode`: timeout và huỷ lấy từ signal; còn lại vẫn phân loại `MCP_ERROR` / `MODEL_ERROR` / `CLI_ERROR` theo nội dung lỗi.
- `exitCode`: 0 khi thành công, `null` khi timeout hoặc bị giết, còn lại lấy từ thông báo lỗi của SDK, mặc định 1. `signal` tương tự.
- Callback: dùng `structuredOutput`, nếu không có thì parse JSON từ `finalText`.

**Dọn tiến trình.** Hiện service giết cả process group (SIGTERM, sau 1 giây SIGKILL).
- Claude: giữ nguyên bằng `spawnClaudeCodeProcess`.
- Codex: SDK chỉ gửi SIGTERM cho tiến trình `codex`. Đã thử trên 0.180.0: `codex` tự dọn tiến trình MCP con và cháu, nên không cần wrapper. Nếu `codex` không thoát sau 5 giây, service SIGKILL tiến trình đó (lấy qua `diagnostics_channel` vì SDK không lộ ra), chờ SDK dọn file tạm tối đa 1 giây rồi trả kết quả và log warning.

## 7. Kiểm thử

- Viết lại `agentCliRuntime.test.ts` theo từng hành vi đang có. Dùng **CLI giả** (trỏ qua `codexPathOverride` / `pathToClaudeCodeExecutable`) ghi lại argv, env, stdin, để test đúng những gì SDK thực sự truyền.
- Mỗi dòng trong hai bảng mục 4 có ít nhất một assertion. Có test không token nào nằm trong argv.
- Test mới: kết quả lớn hơn 1 MB vẫn có `finalText`; timeout và huỷ không để lại tiến trình.
- Chạy thật trên môi trường dev: mỗi agent một task có MCP, một lần resume, một lần có `outputSchema`.
- `npm run typecheck`, `lint`, `arch:check`, `verify:openapi`, `test`, và build Docker image phải pass.

## 8. Tương thích

- `ai-agent-mcrs` chỉ đọc `structuredOutput` và `errorCode` (`AgentSdkAdapter.java`). Tìm trong `dev-tool-web` không thấy chỗ đọc `stdout` hay API ai-task.
- Thay đổi nhìn thấy được: `stdout` luôn là JSON theo dòng (trước đây là text thường khi không stream và không có schema).
- Chưa rà: các service khác gọi thẳng API này.

## 9. Để người triển khai quyết định
- Tên file, chia hàm trong `integrations/` (giới hạn của `check-size.mjs`).
- Thứ tự làm. Gợi ý: nâng MCP SDK, rồi Claude, rồi Codex, rồi xoá code cũ.
