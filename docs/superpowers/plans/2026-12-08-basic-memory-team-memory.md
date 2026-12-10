# Basic Memory làm sổ tay chung của team — Kế hoạch triển khai

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `docs/memory/` trở thành sổ tay kinh nghiệm dùng chung cho cả team. Claude Code và Codex đọc và ghi sổ tay này qua basic-memory MCP, project `code`.

**Architecture:** File Markdown trong `docs/memory/` là nguồn gốc, được commit và review qua PR. Mỗi máy đăng ký project basic-memory `code` trỏ tới thư mục này bằng `tools/basic-memory/setup.ps1`. AI được hướng dẫn dùng sổ tay qua một mục ngắn trong `CLAUDE.md` và `AGENTS.md`.

**Tech Stack:** basic-memory 1.1.0 (venv Python 3.12, `~/.basic-memory-venv-py312`), PowerShell, Markdown.

**Spec:** `docs/superpowers/specs/2026-12-08-basic-memory-team-memory-design.md`

## Global Constraints

- Làm trực tiếp trên nhánh `feature/20261202_tradebot_service`, không tạo nhánh riêng (người dùng đã chọn).
- AI không tự commit. Người dùng tự commit sau khi review.
- Không ghi mật khẩu, token hay chuỗi kết nối vào `docs/memory/`. Chỉ ghi **tên** secret và vị trí của nó.
- Tên project basic-memory: `code`. Đường dẫn: `<repo>\docs\memory`.
- Thư mục nhóm: `services/<tên-service>/`, `flows/`, `incidents/`, `environment/`, `infra/`, `decisions/`, `work/`.
- File viết dạng UTF-8 không BOM.

## Review Focus

1. **Chạy lại `setup.ps1` khi project `code` đã có:** phải không lỗi và không tạo project trùng. Task 1 kiểm tra bằng cách chạy script 2 lần.
2. **Máy chưa có project `dev-tool-web`:** bước gỡ project phải bỏ qua êm, không làm script dừng. Task 1 kiểm tra lần chạy thứ 2.
3. **Repo clone ở đường dẫn khác `D:\Code`:** script phải tính đường dẫn từ vị trí của chính nó, không hard-code. Task 1 kiểm tra bằng `bm project list`.
4. **Bí mật lọt vào ghi chú khi chuyển bộ nhớ cũ:** đặc biệt `playwright-test-credentials.md`. Task 3 grep để chắc không còn giá trị bí mật.
5. **Ghi chú mới không tìm thấy được:** ghi xong file nhưng index chưa cập nhật. Task 3 kiểm tra bằng `bm_search` qua MCP.

---

### Task 1: Đăng ký project `code` và khung `docs/memory/`

**Files:**
- Modify: `tools/basic-memory/setup.ps1`
- Create: `docs/memory/README.md`

**Interfaces:**
- Produces: project basic-memory `code` trỏ tới `<repo>\docs\memory`. Các task sau ghi ghi chú vào đây.

- [ ] **Step 1: Thêm bước đăng ký project vào `setup.ps1`.** Sau phần cài venv:
  - tính `$repo` = thư mục cha hai cấp của `$PSScriptRoot`, và `$memDir = Join-Path $repo 'docs\memory'`
  - nếu `bm project list` chưa có `code` thì chạy `& $exe project add code $memDir`
  - nếu có `dev-tool-web` thì chạy `& $exe project remove dev-tool-web`
  - kết thúc bằng `& $exe project list`
- [ ] **Step 2: Tạo `docs/memory/README.md`.** File này nêu:
  - vai trò của sổ tay so với `docs/standards/` (một đoạn)
  - bảng các thư mục nhóm, kèm "lưu gì" và "không lưu gì", chép từ spec
  - mẫu frontmatter (`title`, `type`, `tags`) và ví dụ dòng `- [category] …`, `- relates_to [[…]]`
  - lệnh cài đặt `powershell -File tools/basic-memory/setup.ps1`
- [ ] **Step 3: Chạy script 2 lần.**
  Lệnh: `powershell -NoProfile -File tools/basic-memory/setup.ps1`, chạy hai lần liên tiếp.
  Kết quả mong đợi: cả hai lần thoát với mã 0. `project list` có `code` với đường dẫn `D:\Code\docs\memory`, không còn `dev-tool-web`, `code` chỉ xuất hiện một lần.

### Task 2: Hướng dẫn AI trong `CLAUDE.md` và `AGENTS.md`

**Files:**
- Modify: `CLAUDE.md` (thêm mục mới sau mục "Submodule Synchronization")
- Modify: `AGENTS.md` (thêm mục tương tự sau mục "Submodule Management")

**Interfaces:**
- Consumes: project `code` và `docs/memory/README.md` từ Task 1.

- [ ] **Step 1: Thêm mục `## Sổ tay team (basic-memory)` vào cả hai file, cùng nội dung**, tối đa khoảng 12 dòng:
  - **Vai trò:** `docs/standards/` là bắt buộc, `docs/memory/` là tham khảo; trỏ tới `docs/memory/README.md`.
  - **Đọc:** trước khi làm việc trên một service hoặc khi gỡ lỗi, gọi `bm_search(project="code", …)`.
  - **Ghi:** gặp bẫy, sự cố, quyết định hoặc trạng thái đáng giữ thì dùng `bm_write` hoặc `bm_edit` vào đúng thư mục nhóm, rồi báo người dùng một dòng.
  - **Giới hạn:** không ghi bí mật; thứ cần bắt buộc thì đề xuất đưa vào `docs/standards/`; không tự commit.
- [ ] **Step 2: Kiểm tra.**
  Lệnh: `grep -n "Sổ tay team" CLAUDE.md AGENTS.md`
  Kết quả mong đợi: mỗi file có đúng 1 dòng khớp.

### Task 3: Nạp ghi chú đầu tiên

**Files:**
- Create: các ghi chú trong `docs/memory/<nhóm>/…md`, tạo bằng `bm_write(project="code", …)`

**Interfaces:**
- Consumes: project `code` từ Task 1, định dạng ghi chú trong `docs/memory/README.md`.

- [ ] **Step 1: Chuyển bộ nhớ cũ có tính kinh nghiệm dự án** từ `~/.claude/projects/D--Code/memory/`, viết lại theo định dạng mới:

| File cũ | Đích |
|---|---|
| `project-tech-architecture-baseline.md` | `infra/tech-stack.md` |
| `inter-service-call-pattern.md` + `fe-no-direct-execute-service.md` | `flows/ai-agent-execute-call.md` |
| `codegraph-setup.md` | `environment/codegraph.md` |
| `playwright-cleanup-process.md` | `environment/playwright-cleanup.md` |
| `playwright-test-credentials.md` | `environment/playwright-test-accounts.md` (bỏ hết giá trị bí mật, chỉ giữ nơi lấy) |
| `claude-code-opusmax-effort-config.md` | `environment/claude-code-model-config.md` |

- [ ] **Step 2: Ghi các bài học của phiên 2026-12-08:**
  - `incidents/2026-12-08-obot-mongodb-mcp-home.md`: pod crash vì thiếu `HOME`; cách sửa bằng `NANOBOT_META_ENV` và env `HOME=/home/user`; Obot có thể ghi đè lại
  - `environment/git-bash-path-conversion.md`: dùng `MSYS_NO_PATHCONV=1`
  - `environment/uv-file-lock.md`: `uvx` lỗi khóa file nên dùng venv pip
  - `environment/elasticsearch-mcp-env.md`: đọc `ES_HOST`, không phải `ES_URL`
  - `decisions/2026-12-08-mcp-project-config.md`: MCP nằm trong `.mcp.json` và `.codex/config.toml`; Jenkins chạy trực tiếp, không qua Obot; bỏ facebook và GoogleMcp; DevToolMcp đã bị gỡ; DevToolMcp chậm khoảng 2 phút
  - `infra/k8s-map.md`: namespace `db`, `system-infra`, `obot-mcp`, `cicd-jenkins`, `dev-tool-application`, các ingress chính, tên secret
- [ ] **Step 3: Kiểm tra không lọt bí mật.**
  Lệnh: `grep -rniE "password|token|Bearer|mongodb://[^<]" docs/memory`
  Kết quả mong đợi: chỉ có các dòng mô tả tên biến hoặc chỗ lấy secret, không có giá trị thật.
- [ ] **Step 4: Kiểm tra tìm được qua MCP.** Gọi `bm_search(project="code", query="HOME")` và `bm_search(project="code", query="ES_HOST")`.
  Kết quả mong đợi: mỗi lệnh trả về ghi chú tương ứng ở Step 2.

### Task 4: Đối chiếu rule và dọn bộ nhớ Claude

**Files:**
- Modify (nếu thiếu rule): file rule tương ứng trong `docs/standards/rules/`
- Modify: `~/.claude/projects/D--Code/memory/MEMORY.md` và xóa các file đã chuyển ở Task 3

- [ ] **Step 1: Đối chiếu các rule nằm trong bộ nhớ cũ với `docs/standards/` và `CLAUDE.md`:**
  - `fe-taste-and-ui-ux-promax-rule`, `playwright-e2e-mandatory-rule`, `feedback-ui-shared-components-only`
  - `feedback-no-cross-child-host-css`, `ui-ux-design-rule`, `fe-toast-use-be-error-message`, `request-filter-over-mdc-get`

  Rule nào chưa có trong docs thì liệt kê ra để **người dùng quyết định** có thêm vào `docs/standards/` hay không. Không tự sửa standards.
- [ ] **Step 2: Giữ nguyên sở thích cá nhân trong bộ nhớ Claude:**
  - `code-review-file-workflow`, `feedback-dev-server-cleanup`, `feedback-koc-pipeline-strict-tool-usage`
  - `agent-delegation-session-persistence`, `claude-delegation-auto-resume`, `claude-delegation-codex-token-saving`, `delegate-to-agy-cli`
- [ ] **Step 3: Xóa 7 file đã chuyển ở Task 3 Step 1 khỏi bộ nhớ Claude**, bỏ dòng tương ứng trong `MEMORY.md`, và thêm một dòng trỏ tới `docs/memory/` (project `code`).
  Lệnh kiểm tra: `ls ~/.claude/projects/D--Code/memory | wc -l`
  Kết quả mong đợi: còn 15 file, tức 22 trừ 7.

---

## Đối chiếu checklist

`CLAUDE.md` yêu cầu đối chiếu checklist review (mục 12 của file rule BE/FE). Không áp dụng cho kế hoạch này: đây là thay đổi tài liệu, cấu hình công cụ và script cài đặt, không có code BE hay FE, không có test `mvn` hay `npm`. Phần kiểm tra là các lệnh xác minh ở cuối mỗi task.
