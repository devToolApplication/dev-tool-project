# Dedicated Subagent Routing, Bootstrap & Development Enforcement

## ⚠️ BẮT BUỘC: ĐỌC TÀI LIỆU QUY CHUẨN TRƯỚC KHI IMPLEMENT

Trước khi thực hiện bất kỳ task nào liên quan đến Backend hoặc Frontend, AI Agent **BẮT BUỘC PHẢI ĐỌC KỸ** các file hướng dẫn chuẩn hóa:

- **Frontend Development:** Đọc `docs/standards/rules/fe-code-structure-rules.md` (rule chi tiết, gồm quy tắc chia component) và `web/dev-tool-web/CLAUDE.md`
  - **100% Shared UI Components:** Dùng `app-*` trong `src/app/shared/ui/` (layout, table, drawer, dialog). CẤM viết `<table>` thô, cấm import trực tiếp `primeng/*`, cấm dùng `::ng-deep` hay `:host-context`.
  - **Angular 21 Standards:** Bắt buộc dùng Angular Signals và Modern Control Flow (`@if`, `@for (track ...)`, `@switch`).
  - **Design Tokens & Taste Skill:** Dùng 100% biến `var(--app-*)` (`tokens.css`, `dark.css`). Anti-slop: không dùng AI purple (trừ variant `ai` cho hành động AI, xem rule FE mục 11.2), không dùng pure black `#000000`, font `tabular-nums`.
  - **Mobile-First & Responsive:** Form grid `grid-cols-1 sm:grid-cols-2`, modal footer `flex-col-reverse sm:flex-row`, drawer co giãn full-width trên mobile.
  - **Đa ngôn ngữ i18n:** Không hardcode text, file i18n đủ 2 key `"vi"` và `"en"` đăng ký vào `I18nService`.
  - **Testing Bắt buộc (Unit Test + Playwright E2E):** Unit test `npm test` 100% PASS và bắt buộc có Playwright E2E (`e2e/*.spec.ts`) chạy trên Chromium thật với Keycloak auth. Tài khoản test lấy từ biến môi trường `E2E_KEYCLOAK_USERNAME` / `E2E_KEYCLOAK_PASSWORD` (tên biến trong `web/dev-tool-web/.env.example`; giá trị thật để ở file `.env` cục bộ, không commit).
  - **No-Fallback Rule:** Không nuốt lỗi, không fake mock data khi API lỗi.

- **Backend Development:** Đọc bộ chuẩn `docs/standards/` (bắt đầu từ `docs/standards/README.md`); `docs/note/be-code-structure-rules.md` là bản cũ, không dùng nữa.
  - Chia theo nghiệp vụ: `modules/<nghiệp vụ>/{api, application, domain, infrastructure}`; `domain` không import Spring/Mongo/HTTP. Chỉ `integrations/` import thư viện bên thứ ba.
  - Không `extends BaseService`; inject trực tiếp dependency. Không tạo lớp `…Storage` bọc repository; service gọi thẳng repository.
  - Lỗi: ném exception chuẩn của `core-common` (`NotFoundException`, `ConflictException`, ...) kèm `<Service>ErrorCode` riêng. Không tự viết `@RestControllerAdvice`.
  - File encoding UTF-8 No BOM.
  - **Bắt buộc viết Unit Tests** cho domain và service, verify `mvn test` pass 100%.
  - **Giao tiếp liên dịch vụ (Inter-service):** dùng `FeignClient` cho CRUD. Xác thực giữa các service qua **service account Keycloak** của service gọi (xem `docs/standards/rules/be-keycloak-authorization-rules.md`). Secret lấy từ Secret K8s riêng của service, không đặt trong repo hay DB (xem `docs/standards/rules/deployment-k8s-rules.md`).

---

## Danh sách Dedicated Subagents có sẵn

| Subagent Name | Role | Primary Use Case |
|---|---|---|
| `ba-agent` | Business Analyst | Phân tích yêu cầu, bóc tách User Story, Acceptance Criteria, Functional Spec |
| `architect-agent` | Solution / System Architect | Thiết kế kiến trúc, Module folder layout, API Contracts, 2-3 phương án & Trade-off, ADR |
| `dev-be-agent` | Backend Developer | Code Java/Spring Boot/Node/Go/Python, DB query, TDD, Clean Code, SRP, xử lý lỗi |
| `dev-fe-agent` | Frontend Developer | Code Angular/React/Vue, UI components, responsive layout, styling, token system |
| `test-qa-agent` | QA / Test Engineer | Lên test case song song, Local Live Test (chạy service, test FE->BE), Pre-CD Gate |
| `bpmn-agent` | BPMN Specialist | Thiết kế, thẩm định và ánh xạ luồng BPMN 2.0 |
| `trade-analysis-agent` | Trading Specialist | Phân tích quy tắc giao dịch, chỉ báo kỹ thuật, rule engine, risk management |
| `devops-agent` | DevOps & SRE Engineer | Quản trị hạ tầng Docker, Docker Compose, CI/CD pipeline, Nginx reverse proxy |
| `reviewer` | Independent Reviewer | Review độc lập code, tests, contracts, specs và evidence |
| `api-reviewer` | API / Contract Reviewer | Review độc lập API contracts, REST/GraphQL schemas, DTOs, backward compatibility |
| `uiux-reviewer` | UI/UX & A11y Reviewer | Review độc lập giao diện FE, design tokens, responsive, a11y và states |
| `main-orchestrator` | Lead Orchestrator | Phân rã DAG, điều phối song song subagents và kiểm soát quality gates |

## Quy định Spawn Subagent trong Codex

1. **Chỉ định rõ Subagent:** Khi gọi subtask/spawn agent, phải chỉ định chính xác tên subagent: `ba-agent`, `architect-agent`, `dev-be-agent`, `dev-fe-agent`, `test-qa-agent`, `bpmn-agent`, `trade-analysis-agent`, `devops-agent`, `reviewer`, `api-reviewer`, `uiux-reviewer`, `main-orchestrator`.
2. **Không tự tạo prompt agent mới:** Không định nghĩa lại system prompt mới từ đầu cho subagent; subagent sẽ tự động load cấu hình trong `~/.codex/agents/{name}.toml`.
3. **Truyền đúng context:** Cung cấp input đầu vào rõ ràng (task ID, requirements, contract, files liên quan, expected output) để agent thực thi độc lập.
4. **Không chọn model trong task:** Task assignment chỉ khai báo `agent`; cấm truyền `model`, `model_tier`, `provider` hoặc trường tương đương. Model được khóa trong cấu hình runtime của từng agent.

---

## Submodule Management
Repository sử dụng git submodules. Luôn đảm bảo submodules được sync và update đầy đủ:
```bash
git submodule sync --recursive
git submodule update --init --recursive
```

---

## Sổ tay team (basic-memory)

`docs/standards/` là **bắt buộc**; `docs/memory/` là **sổ tay kinh nghiệm**, tra khi cần (xem `docs/memory/README.md`). Truy cập qua basic-memory MCP, project `code`.
- **Đọc:** trước khi làm việc trên một service hoặc khi gỡ lỗi, gọi `bm_search(project="code", ...)` tìm ghi chú liên quan.
- **Ghi:** gặp bẫy, sự cố, quyết định hoặc trạng thái đáng giữ thì `bm_write`/`bm_edit` vào đúng thư mục nhóm (`services/<svc>/`, `flows/`, `incidents/`, `environment/`, `infra/`, `decisions/`, `work/`), rồi báo người dùng một dòng.
- **Giới hạn:** không ghi mật khẩu/token/chuỗi kết nối (chỉ tên secret); không lưu rule (thứ bắt buộc thì đề xuất đưa vào `docs/standards/`); không tự commit.
- Cài trên máy mới: `powershell -File tools/basic-memory/setup.ps1`.

