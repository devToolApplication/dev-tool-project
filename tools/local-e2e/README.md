# Hạ tầng local để E2E luồng AI tradebot

Mongo 7.0 (replica set `rs0`), Postgres 16 (Flowable), Redis 7, Keycloak 26 với realm `develop_tool_realm`.
Client, audience và role của service account chép theo realm đang chạy thật. Secret sinh ngẫu nhiên, nằm ở `.env` (không commit).

Cần: Docker có Compose, `bash`, `openssl`, `curl`, Java của service. Trên Windows chạy bằng Git Bash hoặc WSL.

```bash
./up.sh                                          # dựng hạ tầng, chạy lại được nhiều lần
(cd <repo trade-bot-mcrs> && mvn -B -Dmaven.test.skip=true package)
(cd <repo ai-agent-mcrs>  && mvn -B -Dmaven.test.skip=true package)
./run-service.sh trade-bot-mcrs <jar trade-bot>  # bật trade-bot TRƯỚC
./run-service.sh ai-agent-mcrs <jar ai-agent>    # ai-agent đọc danh sách khối của trade-bot khi publish flow
docker compose down -v                           # dọn sạch, mất dữ liệu
```

| Thành phần | Địa chỉ |
|---|---|
| Keycloak | http://localhost:8180 (admin: `admin`, mật khẩu `KEYCLOAK_ADMIN_PASSWORD`) |
| trade-bot-mcrs | http://localhost:8080/trade-bot-mcrs (management 8081) |
| ai-agent-mcrs | http://localhost:31001/ai-agent-mcrs (management 8082) |

Người dùng thử (mật khẩu `E2E_USER_PASSWORD`, client `e2e-cli`, password grant): `e2e-admin`, `e2e-operator`, `e2e-viewer`, `e2e-norole`.

## Chưa có

- Phần chạy AI (`ai-agent-sdk-service`, agent `trade-bot-flow-agent`): flow chạy tới bước AI thì chưa có ai xử lý.
- Dữ liệu nến: phải tự nạp. Ở máy cloud đã thử, `fapi.binance.com` trả 451 (chặn theo vùng), chỉ tải được `data.binance.vision`.
