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
(cd <repo ai-agent-sdk-service> && npm ci && npm run build)   # cần NODE_AUTH_TOKEN đọc được GitHub Packages
./run-sdk.sh <repo ai-agent-sdk-service>         # phần chạy AI thật, cần biến NINE_ROUTER_API_KEY
./run-web.sh <repo dev-tool-web>                  # web ở http://localhost:4200, cần npm ci trước
docker compose down -v                           # dọn sạch, mất dữ liệu
```

| Thành phần | Địa chỉ |
|---|---|
| Keycloak | http://localhost:8180 (admin: `admin`, mật khẩu `KEYCLOAK_ADMIN_PASSWORD`) |
| trade-bot-mcrs | http://localhost:8080/trade-bot-mcrs (management 8081) |
| ai-agent-mcrs | http://localhost:31001/ai-agent-mcrs (management 8082) |
| ai-agent-sdk-service | http://localhost:8083/ai-agent-sdk-service (management 8084) |

Người dùng thử (mật khẩu `E2E_USER_PASSWORD`, client `e2e-cli`, password grant): `e2e-admin`, `e2e-operator`, `e2e-viewer`, `e2e-norole`.

## Chưa có

- Dữ liệu nến: phải tự nạp. Ở máy cloud đã thử, `fapi.binance.com` trả 451 (chặn theo vùng), chỉ tải được `data.binance.vision`.

## Chạy AI

`agents/trade-bot-flow-agent/` là khai báo agent chỉ dùng cho local (không MCP). Model gọi qua 9router bằng `NINE_ROUTER_API_KEY`, tốn lượt gọi thật. Thư mục `.runtime/` chứa phiên Codex và khoá, không commit.
