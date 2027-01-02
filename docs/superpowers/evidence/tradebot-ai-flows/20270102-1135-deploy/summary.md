# Deploy và kiểm trên môi trường thật, 2027-01-02

## Bản đã deploy (namespace `dev-tool-application`)

| Service | Commit `master` | Jenkins | Image tag | Bản cũ (để rollback) |
|---|---|---|---|---|
| ai-agent-sdk-service | `7317f58` | #182 | `7317f58-182` | `47cc5b8-181` |
| trade-bot-mcrs (tính năng + sửa backtest) | `7ae0e7a` | #60 | `7ae0e7a-60` | `2076538-59` |
| trade-bot-mcrs (bật hai cờ AI) | `6a39056` | #61 | `6a39056-61` | `7ae0e7a-60` |
| ai-agent-mcrs | `619f808` | #217 | `619f808-217` | `107bc8b-216` |
| develop-tool-portal-web | `cc8f3ca` | #160 | `cc8f3ca-160` | `7e35873-159` |
| job-service (chỉ khởi động lại để nạp job mới) | `1e939e2` | #23 | `1e939e2-23` | `1e939e2-22` |

Mọi rollout đều xong, pod `1/1`, không rollback.

## Đã kiểm trên môi trường thật

| Kiểm | Kết quả |
|---|---|
| 7 flow `tradebot.*` trong `workflow_definitions` | đủ, `publishedVersion` 1 |
| Agent `trade-bot-flow-agent` và workspace `trade-bot` trong pod SDK | có |
| Job `tradebot-ai-watch` (lịch `37 1 * * *` UTC) | đã nạp; chạy một lần `SUCCESS`, HTTP 200, `opened: []`, `skipped: 1` |
| Job `tradebot-tick` trên bản mới | `SUCCESS`, đồng bộ và quét bình thường |
| URL công khai | web 200; API trade-bot và ai-agent không token → 401 |
| Log `ERROR` từ 09:55 UTC | một dòng `JOB_REDIS_ERROR Connection timeout` của job-service lúc 10:30 (pod vừa khởi động); job sau đó chạy `SUCCESS` |
| Quyền service account trong Keycloak | đủ, không đổi |

## Chưa kiểm trên môi trường thật

- Chưa có lời gọi AI nào của trade-bot chạy trên môi trường thật. Review, so sánh, trả lời, soạn nháp và khám phá cần người dùng đăng nhập; chấm điểm tín hiệu chờ tín hiệu mới; theo dõi setup chỉ mở luồng khi setup lệch quá ngưỡng.
- Script E2E không chạy trên môi trường thật: nó ghi nến giả và dữ liệu thử vào database, khởi động lại trade-bot và cần tài khoản thử mà môi trường thật không có. E2E chạy trên stack local đúng commit `7ae0e7a` (`../20270102-0940-release/`): mọi ca đạt trừ E2E-05 `SKIP`.
- Không dùng màn quản trị để khai agent: SDK nạp agent từ thư mục trong image.
