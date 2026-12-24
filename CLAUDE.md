# Development Guidelines & AI Instructions

## ⚠️ BẮT BUỘC: ĐỌC TÀI LIỆU QUY CHUẨN TRƯỚC KHI IMPLEMENT

Trước khi bắt tay vào code hoặc sửa đổi bất kỳ phần nào trên hệ thống, AI **BẮT BUỘC PHẢI ĐỌC KỸ** các tài liệu sau:

1. **Frontend (FE):** Bắt buộc đọc `docs/standards/rules/fe-code-structure-rules.md` (cấu trúc feature, chia component nhỏ, mở rộng shared, checklist review).
   - Dùng 100% Shared UI Components của dự án (`app-page-shell`, `app-action-toolbar`, `app-filter-panel`, `app-table`, `app-drawer`, `app-dialog`, `app-button`, `app-copyable-text`). Tuyệt đối không tự viết UI thô hay import `primeng/*` bên ngoài.
   - Bắt buộc kiểm tra & tuân thủ tiêu chuẩn **UI/UX Pro Max** và **Taste Skill** trước khi code giao diện.
   - Tuân thủ interface `TableConfig<T>`.
   - Bắt buộc xử lý đa ngôn ngữ qua i18n.
   - Bắt buộc thiết kế Responsive & Mobile-First.
   - **Bắt buộc viết đầy đủ Unit & Integration Tests (`.spec.ts`)** cho Service, API và Component. Chạy `npm run test` đảm bảo 100% pass.

2. **Backend (BE):** Bắt buộc đọc bộ chuẩn `docs/standards/` (bắt đầu từ `docs/standards/README.md`): rule `docs/standards/rules/be-code-structure-rules.md` (Java), `docs/standards/rules/backend-nodejs-coding-rules.md` (Node.js), spec tương ứng trong `docs/standards/specs/`. `docs/note/be-code-structure-rules.md` là bản cũ, không dùng nữa.
   - Chia theo nghiệp vụ: `modules/<nghiệp vụ>/{api, application, domain, infrastructure}`; `domain` không import Spring/Mongo/HTTP.
   - Chỉ `integrations/` được import thư viện bên thứ ba; module gọi qua port (interface).
   - Mapping viết tay `from`/`to`, không copy bằng reflection. Trạng thái là `enum`, DTO là `record`.
   - Lỗi: ném exception chuẩn của `core-common` (`NotFoundException`, `ConflictException`, ...) kèm `<Service>ErrorCode` riêng; `GlobalExceptionHandler` lấy từ core, service không tự viết.
   - Không `extends BaseService`; không tạo lớp `…Storage` bọc repository, service gọi thẳng repository.
   - File encoding trên Windows luôn là UTF-8 No BOM.
   - **Bắt buộc viết Unit Tests** cho domain và service. Chạy `mvn test` đảm bảo 100% pass.
   - **Phân quyền Keycloak:** đọc `docs/standards/rules/be-keycloak-authorization-rules.md`. Client theo tên service (confidential, Service Accounts); role có tiền tố; không gộp role giữa các client; service gọi service bằng service account; mỗi controller có test 401/403/2xx.
   - **Deploy K8s:** đọc `docs/standards/rules/deployment-k8s-rules.md`. ConfigMap (`config.env`) và Secret (`<service>-secret`) tách riêng, không commit giá trị bí mật vào repo service; cấu trúc `cicd/k8s/` thống nhất; rollout có `rollout status` và `rollout undo` khi hỏng; image non-root, tag theo commit. **Jenkins chỉ build `master`: cấm sửa nhánh của job Jenkins**, kể cả sửa tạm.

3. **Quy tắc nhánh:** `feature/yyyymmdd_<ten_tinh_nang>` (ví dụ `feature/20261202_tradebot_service`). Không code trên `main`.

4. **Trước khi viết plan:** bắt buộc đọc file quy tắc ở mục 2 và `CLAUDE.md` của service liên quan (ví dụ `services/trade-bot-mcrs/CLAUDE.md`). Plan phải ghi package cho từng task và kết thúc bằng đối chiếu checklist review (mục 12 của file quy tắc).

---

## 3) Submodule Synchronization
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


---

## Skill routing

When the user's request matches an available skill, invoke it via the Skill tool. When in doubt, invoke the skill.

Key routing rules:
- Product ideas/brainstorming → invoke /office-hours
- Strategy/scope → invoke /plan-ceo-review
- Architecture → invoke /plan-eng-review
- Design system/plan review → invoke /design-consultation or /plan-design-review
- Full review pipeline → invoke /autoplan
- Bugs/errors → invoke /investigate
- QA/testing site behavior → invoke /qa or /qa-only
- Code review/diff check → invoke /review
- Visual polish → invoke /design-review
- Ship/deploy/PR → invoke /ship or /land-and-deploy
- Save progress → invoke /context-save
- Resume context → invoke /context-restore
- Author a backlog-ready spec/issue → invoke /spec