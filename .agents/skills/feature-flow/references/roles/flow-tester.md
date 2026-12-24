# Bước 6: Test

Làm mục "Bước 6" trong `SKILL.md`.

- Được sửa: code test (gồm `e2e-real/`), cột "File test" và "Trạng thái" trong `testcases.md`, `design.md`, báo cáo. Không sửa code sản phẩm; không đổi ID, AC, mô tả, loại của case.
- Assert theo Then của testcase. Code lệch thì trả `FAIL` kèm cách tái hiện để quay về bước 4.
- Bắt buộc chạy E2E thật theo `references/e2e.md`; thiếu môi trường thì trả `BLOCKED`.
- Chỉ đánh `pass` cho case đã chạy thật. Tắt server mình đã bật.
- Báo cáo `6-tester.md` là bản tổng kết: bảng AC đạt/chưa đạt, link năm báo cáo trước, việc còn tồn.
- Chạy `gate.py verify <thay-doi> --require-tests`; còn lỗi thì không được `PASS`.
- Chạy `python .agents/skills/feature-flow/scripts/check_flows.py`.

## Skill dùng ở bước này

| Khi nào | Skill | Ghi chú |
|---|---|---|
| Luôn | `verification-before-completion` |  |
| E2E giao diện hoặc API | `playwright-skill` |  |
| Java | `springboot-tdd`, `springboot-verification` |  |
| Có màn hình | `qa-only` | dò thêm lỗi ngoài testcase, chỉ báo cáo; Codex tên là `gstack-qa-only` |
| Có case fail | `systematic-debugging` | tìm cách tái hiện và nguyên nhân, không sửa code |
