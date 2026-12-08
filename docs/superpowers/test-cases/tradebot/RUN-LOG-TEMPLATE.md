# Tradebot E2E — Run log

> Tạo bản sao file này cho mỗi lần chạy. Không ghi token, password, client secret, URI có credential hoặc nội dung Secret K8s.

## Thông tin lần chạy

| Trường | Giá trị |
|---|---|
| Ngày, múi giờ | |
| Người chạy | |
| Máy/OS và PowerShell | |
| Môi trường | local / dev cluster / repo test |
| Database E2E | |
| Profile / mock đang dùng | |
| `MD_RUN_REAL_BINANCE` | false / true / N/A |
| Browser và version (nếu UI) | |

### Commit

| Repo | Branch | Commit SHA |
|---|---|---|
| `services/trade-bot-mcrs` | | |
| `services/ai-agent-mcrs` | | |
| `services/ai-agent-sdk-service` | | |
| `services/mcp-platform/tradebotmcp` | | |
| `services/job-service` | | |
| `web/dev-tool-web` | | |
| `infra/server-install` | | |
| Core libraries dùng trong lượt chạy | | |

### Token claim đã kiểm tra

Chỉ ghi `azp`, `aud` và tên role; không ghi JWT hay client credential.

| Vai trò | `azp` | `aud` | Role liên quan |
|---|---|---|---|
| VIEWER | | | |
| OPERATOR | | | |
| ADMIN | | | |
| AI | | | |
| SERVICE | | | |
| JOB | | | |

## Kết quả từng test case

| TC | Kết quả (`PASS`/`FAIL`/`BLOCKED`/`SKIPPED`) | Bằng chứng (lệnh + response rút gọn / ảnh / log) | Bug / ghi chú |
|---|---|---|---|
| | | | |

`SKIPPED` không tính là `PASS`. Với `BLOCKED`, ghi rõ dependency hoặc quyền còn thiếu. Với `FAIL`, giữ bằng chứng đủ để tái hiện nhưng xoá credential và dữ liệu nhạy cảm.

## Tổng kết theo ưu tiên

| Ưu tiên | Tổng case | PASS | FAIL | BLOCKED | SKIPPED |
|---|---:|---:|---:|---:|---:|
| P0 | | | | | |
| P1 | | | | | |
| P2 | | | | | |
| **Tổng** | | | | | |

## Lỗi cần theo dõi

| Mã bug / ticket | TC liên quan | Mức độ | Mô tả ngắn | Trạng thái |
|---|---|---|---|---|
| | | | | |
