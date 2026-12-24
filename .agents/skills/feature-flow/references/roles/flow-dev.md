# Bước 4: Dev

Làm mục "Bước 4" trong `SKILL.md`.

- Được sửa: code sản phẩm và `decisions.md`. Không sửa `testcases.md`; thấy testcase sai thì trả `BLOCKED` kèm lý do. Code test do bước 6 viết; test cũ vỡ vì đổi hành vi thì ghi vào báo cáo.
- BE đọc rule BE, Keycloak, Flowable/K8s nếu đụng tới. FE đọc rule FE, `web/dev-tool-web/CLAUDE.md`, dùng skill UI mà file đó yêu cầu.
- Làm theo từng task trong `plan.md`. Cần file ngoài plan thì trả `BLOCKED`.
- `PASS` khi build được và `gate.py verify <thay-doi> --require-tests` ra OK.

## Skill dùng ở bước này

| Khi nào | Skill | Ghi chú |
|---|---|---|
| Luôn | `self-code-review` | trước khi báo xong |
| Luôn | `verification-before-completion` |  |
| Java | `spring-boot-engineer`, `springboot-patterns` |  |
| Đụng phân quyền (Java) | `springboot-security` |  |
| Node.js | `backend-patterns` |  |
| Có màn hình | `taste-skill`, `ui-ux-pro-max`, `dev-fe-design-skills`, `responsive-layout` | CLAUDE.md của FE yêu cầu; Codex không có `dev-fe-design-skills` |
| Test fail không rõ lý do | `systematic-debugging` |  |
| Vòng sửa sau review | `receiving-code-review` |  |
