---
name: codex-orchestrator
description: Use when the user wants Claude to coordinate Codex on a feature or bugfix - "điều phối codex", "giao codex làm", "orchestrate", spec and plan by Claude, implementation and tests by Codex, through TDD, E2E, merge and deploy.
---

# Điều phối Codex

Claude viết tài liệu, giao việc, review và nghiệm thu. Codex viết test case, test code và code sản phẩm.

**Claude không tự viết test code hay code sản phẩm.** Claude chỉ sửa: spec, plan, file test case, file trạng thái. Code sai thì trả lại Codex kèm bằng chứng. Codex không chạy được thì DỪNG và báo người dùng, không làm thay.

**Không tin báo cáo của Codex.** Mọi "đã xanh", "đã pass" đều do Claude chạy lại lệnh và đọc output.

## 1. Cấu hình gọi Codex

Dùng Codex CLI trên **máy đang chạy Claude**: máy người dùng, hoặc máy cloud (dựng theo mục 2). Kiểm tra một lần trước khi bắt đầu:

```bash
codex --version
codex login status
```

Ghi prompt (mẫu mục 6) ra file tạm ngoài repo, rồi chạy ở chế độ nền:

```bash
codex exec -m gpt-6-luna -c model_reasoning_effort="xhigh" -s workspace-write -C "$REPO" -o "$REPORT" - < "$PROMPT"
```

- Lấy `session id` ở đầu output, ghi vào bảng trạng thái. Mỗi phase mở một session mới.
- Sửa lỗi trong cùng phase thì tiếp tục session đó. `resume` không nhận `-s` và `-C`, nên đứng trong repo và truyền sandbox qua `-c`:

```bash
cd "$REPO" && codex exec resume "$SESSION_ID" -m gpt-6-luna -c model_reasoning_effort="xhigh" -c sandbox_mode="workspace-write" -o "$REPORT" - < "$PROMPT"
```

- Việc cần mạng (cài package, E2E môi trường thật) mà sandbox chặn: Claude tự chạy lệnh, đưa output cho Codex. Chỉ dùng `danger-full-access` khi người dùng cho phép.
- Model hoặc effort không dùng được: DỪNG và hỏi (thường do CLI cũ, cần cập nhật). Không tự đổi sang model khác.

## 2. Thiếu môi trường trên cloud thì tự dựng

Áp dụng khi Claude chạy trên máy cloud. Thiếu công cụ hay hạ tầng thì tự cài, tự chạy, không dừng lại chỉ vì "máy chưa có". Đọc `pom.xml`, `package.json`, `application.yml`, `config.env` để biết cần gì, kiểm tra cái đã có (`command -v`), chỉ dựng phần thiếu.

| Thiếu | Cách dựng |
|---|---|
| Submodule | `git submodule update --init --recursive` |
| Codex CLI | Đọc `~/.codex/config.toml` và setup script của environment trước. Có bản ghim thì cài đúng bản đó, không tự nâng (từ 0.154.0 mất `mcp-server`) |
| Codex không gọi được | Đã cấu hình provider riêng (ví dụ 9router, khoá trong biến môi trường) thì dùng luôn, `codex login status` báo chưa đăng nhập là bình thường. Cảnh báo thiếu model metadata vẫn chạy được. Không có khoá thì xin qua `request_credential`, vẫn lỗi thì DỪNG và báo |
| JDK, Maven, Node đúng version | Cài đúng version project yêu cầu |
| MongoDB, Keycloak | Chạy `devtool-env-up` nếu có (MongoDB 8.3.8 replica set, Keycloak 26.3.1). Chưa có thì chạy container cùng version |
| Redis, Elasticsearch, ... | Chạy container. Docker daemon thường chưa bật: `dockerd > /tmp/dockerd.log 2>&1 &` |
| Realm, client, role, dữ liệu mẫu | Viết script seed (giao Codex), chỉ dùng mật khẩu test sinh tại chỗ |
| Thư viện nội bộ trong `libs/` | Build và install local trước service |

Quy tắc:
- Script dựng môi trường để ở `e2e/<slug>/env/` (giao Codex viết), chạy lại được bằng một lệnh. Container mất khi phiên kết thúc, nên phải commit script.
- Ghim version image giống môi trường thật.
- Tải bị proxy chặn: đọc `/root/.ccr/README.md`. Host bị network policy chặn thì báo người dùng tên host cần mở, không tìm đường vòng.
- Không chép secret production về máy cloud.
- Bằng chứng E2E ghi rõ `môi trường: tự dựng` hay `thật`. E2E trước merge được chạy trên môi trường tự dựng. **E2E sau deploy (B9) bắt buộc trên môi trường thật**; không truy cập được thì báo "chưa kiểm chứng sau deploy", không lấy môi trường tự dựng thay.
- Jenkins và môi trường deploy không tự dựng để thay thế. Không truy cập được thì dừng trước B8.

## 3. File và trạng thái

`<slug>` là tên tính năng.

| Nội dung | Đường dẫn |
|---|---|
| Spec | `docs/superpowers/specs/YYYY-MM-DD-<slug>-design.md` |
| Plan và trạng thái phase | `docs/superpowers/plans/YYYY-MM-DD-<slug>.md` |
| Test case | `docs/superpowers/test-cases/YYYY-MM-DD-<slug>.md` |
| Script E2E | `e2e/<slug>/` trong repo của service |
| Bằng chứng | `docs/superpowers/evidence/<slug>/<lần-chạy>/` |

Đầu file plan có bảng trạng thái (phase, bước, commit, session id). Cập nhật sau mỗi bước. Mở lại phiên thì đọc bảng này trước.

## 4. Flow

### B0. Chuẩn bị
- Đọc `CLAUDE.md`, rule trong `docs/standards/rules/` và `CLAUDE.md` của service liên quan.
- Tạo nhánh `feature/yyyymmdd_<ten>` trong repo gốc và từng submodule bị sửa.
- Kiểm tra trước: Codex gọi được, test hiện tại chạy được, truy cập được môi trường thật và Jenkins. Trên cloud, dựng phần thiếu theo mục 2; cái không tự dựng được (key, quyền, host bị chặn) thì báo ngay, không đợi tới bước cuối.

### B1. Spec (Claude)
Mục tiêu, phạm vi, ngoài phạm vi, API/dữ liệu, phân quyền, lỗi, tiêu chí nghiệm thu đánh số `AC-01`, `AC-02`... Còn chỗ mơ hồ thì hỏi người dùng.

**Cổng:** người dùng duyệt spec.

### B2. Plan và chia phase (Claude)
- Mỗi task ghi file, package, `AC` liên quan, lệnh kiểm tra.
- Tính năng lớn (nhiều service, hơn khoảng 5 file code, hoặc hơn 3 `AC`) thì chia phase. Mỗi phase nhỏ, test độc lập được, commit được.
- Kết thúc plan bằng đối chiếu checklist review của rule.

### B3. Test case (Codex viết, Claude review)
Codex viết file test case từ spec và plan, chưa viết code. Gồm hai phần `UT-xx` (unit/integration) và `E2E-xx` (môi trường thật). Mỗi case: `AC`, phase, điều kiện đầu, bước, dữ liệu, kết quả mong đợi cụ thể.

Claude review và **tự sửa luôn** trong file:
- Mỗi `AC` có ít nhất một `UT` và một `E2E`.
- Có đường lỗi, biên, dữ liệu rỗng/trùng, đồng thời, 401/403/2xx cho mỗi controller.
- Kết quả mong đợi đo được, không viết "hoạt động đúng".
- E2E dùng dữ liệu riêng có tiền tố `e2e-<slug>-` và tự dọn.

### B4. Test đỏ, theo từng phase (Codex)
Codex chỉ viết test của phase hiện tại theo các `UT-xx`, được thêm khung rỗng (interface, chữ ký) để compile.

**Cổng (Claude chạy test):** test mới phải fail vì thiếu hành vi (assertion, not implemented). Fail do lỗi compile, cấu hình, hoặc pass ngay thì trả lại. Đạt thì commit `test: ...` và ghi mã commit vào bảng trạng thái.

### B5. Code cho xanh (Codex)
Codex viết code sản phẩm, không sửa test đã commit ở B4.

**Cổng (Claude):**
1. Chạy toàn bộ test (`mvn test` hoặc `npm run lint && npm run typecheck && npm test && npm run arch:check`).
2. `git diff <commit test đỏ> -- <thư mục test>`: không được xoá, skip hay nới assertion. Test thật sự sai thì Claude sửa file test case trước, rồi giao Codex sửa test.
3. Review diff theo spec và rule.

Đạt thì commit, sang phase sau, quay lại B4.

### B6. E2E trước merge (Codex)
Chỉ làm khi mọi phase đã xanh. Chạy service của nhánh feature, nối vào hạ tầng thật (DB, Keycloak, ...); không truy cập được thì nối vào môi trường tự dựng (mục 2). Codex viết script E2E chạy lại được bằng một lệnh, nhận URL và credential qua biến môi trường.

Bằng chứng mỗi lần chạy: `summary.md` (commit, URL, thời gian, pass/fail từng `E2E-xx`), log output, request/response, ảnh chụp nếu có UI. **Không lưu token, mật khẩu, cookie, connection string.**

### B7. Nghiệm thu (Claude)
- Đọc script: assertion kiểm đúng kết quả mong đợi, không chỉ kiểm status 200, không mock.
- **Tự chạy lại** script, lưu bằng chứng vào thư mục lần chạy mới.
- Đối chiếu từng `AC`. Thiếu hoặc sai thì quay lại B4 (thêm test đỏ tái hiện lỗi trước).

### B8. Merge và deploy (Claude)
Điều kiện: mọi test và E2E pass ở đúng commit sẽ merge.

1. Cập nhật nhánh từ `main`, chạy lại test.
2. Merge submodule vào `main` của nó trước, sau đó cập nhật con trỏ submodule và merge repo gốc.
3. Trigger job Jenkins của service, theo dõi tới khi `rollout status` xong. Ghi build number và image tag.
4. Pipeline không chạy test, nên bước 1 là bắt buộc.

### B9. E2E sau deploy (Claude)
Xác nhận image tag đang chạy đúng commit vừa merge, chạy lại cùng script với URL đã deploy, lưu bằng chứng.

Fail thì rollback (`rollout undo`), xác nhận bản cũ sẵn sàng, báo người dùng, rồi quay lại B4 trên nhánh mới.

Kết thúc bằng báo cáo: `AC` nào pass, commit, build number, đường dẫn bằng chứng, việc còn lại.

## 5. Khi nào dừng và hỏi

- Cùng một lỗi sau 3 lượt giao Codex.
- Spec sai hoặc thiếu, cần đổi phạm vi.
- Thiếu quyền, secret, hoặc phần môi trường không tự dựng được; rollback thất bại.
- Thao tác phá huỷ dữ liệu thật (xoá, migrate không đảo ngược).

## 6. Mẫu prompt giao Codex

Codex không thấy hội thoại của Claude, nên prompt phải tự đủ.

```
VAI TRÒ: <viết test case | viết test đỏ | code cho xanh | viết E2E>
PHASE: <n> - <tên>
ĐỌC TRƯỚC: <đường dẫn spec, plan, test case, rule>
PHẠM VI ĐƯỢC SỬA: <file/thư mục>
CẤM: sửa ngoài phạm vi; sửa/skip test đã commit; commit, push, merge, deploy; ghi secret vào file
XONG KHI: <lệnh chạy và kết quả mong đợi>
BÁO CÁO: file đã sửa, lệnh đã chạy kèm output, chỗ chưa làm được và lý do
```

## 7. Lý do hay viện ra để đi tắt

| Lý do | Thực tế |
|---|---|
| "Lỗi nhỏ, Claude sửa luôn cho nhanh" | Trả lại Codex. |
| "Codex báo pass rồi" | Chạy lại. |
| "Unit test xanh, bỏ E2E cũng được" | Chưa xong. |
| "Môi trường thật lỗi, mock tạm" | Đó không phải E2E. Báo người dùng. |
| "Deploy xanh là được" | Còn B9. |
| "Máy cloud không có DB/Docker nên bỏ E2E" | Tự dựng theo mục 2. |
