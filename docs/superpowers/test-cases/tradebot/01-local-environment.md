# Tradebot E2E — Môi trường local Windows

## Trạng thái và giới hạn hiện tại

Runbook dùng MongoDB/Redis local, Keycloak dev đang được cấu hình trong repo, còn các service cần chạy trên máy. Cấu hình Keycloak hiện có trỏ tới realm `develop_tool_realm` ở `https://keycloak.169.58.153.62.nip.io`; dùng cấu hình đó thay vì tạo realm local mới.

**Chưa thể khởi động đủ stack E2E từ checkout hiện tại.** `services/mcp-platform/tradebotmcp` chưa có source, `tradebot-mcp` mới có spec/plan. Ngoài ra, repo chưa có `environment.tradeBotMock`, profile `e2e`, cấu hình endpoint S3/WebSocket giả hoặc clock có thể chỉnh cho trade-bot-mcrs. Không dùng lệnh giả định để tuyên bố các phần này đã chạy được. Các ca cần các dependency đó chỉ chuyển sang chạy khi repo có triển khai tương ứng.

Prompt T0 yêu cầu `infra/server-install/clusters/devtool-vps/secrets/dev-tool-application/README.md`, nhưng file không có trong checkout. README triển khai hiện có là `infra/server-install/README.md` và `infra/server-install/k8s-deployment/README.md`. Chỉ dùng tên Secret/key bên dưới để tìm giá trị tại môi trường được cấp quyền; không chép giá trị vào repo, terminal log hoặc run log.

## Yêu cầu máy

- Windows 10/11, PowerShell 7.3+, Git, Java/Maven wrapper, Node.js/npm theo lockfile mỗi repo, Docker Desktop và `kubectl` nếu cần lấy credential từ cluster.
- Có quyền đọc các Secret cần thiết và quyền đăng nhập Keycloak dev. Người quản trị Keycloak cần tạo hoặc xác nhận test user/role trước khi chạy test quyền.
- Kiểm tra công cụ:

```powershell
$PSVersionTable.PSVersion
if ($PSVersionTable.PSVersion -lt [version]'7.3') { throw 'Use PowerShell 7.3 or newer for curl.exe JSON arguments.' }
java -version
node --version
npm --version
docker version
kubectl config current-context
```

### Kiểm tra `curl.exe` giữ nguyên JSON body

Chạy sau khi WireMock Binance ở `http://127.0.0.1:8089` đã sẵn sàng. Bước này bắt lỗi PowerShell truyền sai dấu nháy JSON trước khi chạy các case MD có `--data-raw`:

```powershell
$wiremock = 'http://127.0.0.1:8089'
$bodyPath = Join-Path $env:TEMP 'tradebot-e2e-json-body.json'
$mappingId = [guid]::NewGuid().ToString()
[IO.File]::WriteAllText($bodyPath, '{"a":1}', [Text.UTF8Encoding]::new($false))
$mapping = @{
  id = $mappingId
  request = @{ method = 'POST'; url = '/e2e/json-body' }
  response = @{ status = 200; body = 'ok' }
} | ConvertTo-Json -Depth 8
try {
  Invoke-RestMethod -Method Put -Uri "$wiremock/__admin/mappings/$mappingId" -ContentType 'application/json' -Body $mapping | Out-Null
  Invoke-RestMethod -Method Delete -Uri "$wiremock/__admin/requests" | Out-Null
  $status = & curl.exe -sS -o NUL -w '%{http_code}' -X POST "$wiremock/e2e/json-body" -H 'Content-Type: application/json' --data-binary "@$bodyPath"
  if ($LASTEXITCODE -ne 0 -or $status -ne '200') { throw "WireMock returned HTTP $status for the JSON body check." }
  $record = (Invoke-RestMethod -Uri "$wiremock/__admin/requests").requests |
    Where-Object { $_.request.url -eq '/e2e/json-body' } | Select-Object -Last 1
  if (-not $record -or $record.request.body -cne '{"a":1}') { throw 'WireMock did not receive the exact JSON body {"a":1}.' }
  'PASS: WireMock received exactly {"a":1}.'
}
finally {
  Invoke-RestMethod -Method Delete -Uri "$wiremock/__admin/mappings/$mappingId" -ErrorAction SilentlyContinue | Out-Null
  Remove-Item -LiteralPath $bodyPath -Force -ErrorAction SilentlyContinue
}
```

Kết quả mong đợi: `PASS: WireMock received exactly {"a":1}.` Dùng PowerShell 7.3+ cho các lệnh `curl.exe --data-raw '...JSON...'` trong bộ case; không chạy các lệnh đó từ Windows PowerShell 5.1.

## 1. Dependency local

Chạy MongoDB 7 và Redis 7 trong hai PowerShell terminals:

```powershell
docker run --name tradebot-e2e-mongo -d -p 27017:27017 mongo:7
docker run --name tradebot-e2e-redis -d -p 6379:6379 redis:7-alpine
```

Kiểm tra và dừng:

```powershell
docker ps --filter name=tradebot-e2e-
docker stop tradebot-e2e-mongo tradebot-e2e-redis
```

Lần chạy sau có thể khởi động lại container bằng `docker start tradebot-e2e-mongo tradebot-e2e-redis`. Không gắn volume dùng chung với dữ liệu cá nhân. URI Mongo mặc định local là `mongodb://127.0.0.1:27017`; Redis là `127.0.0.1:6379`.

## 2. Keycloak và token

Issuer, realm và client người dùng theo cấu hình frontend: `https://keycloak.169.58.153.62.nip.io/realms/develop_tool_realm`, client `develop_tool_web`. Existing live Playwright flow dùng password grant với các biến `E2E_KEYCLOAK_URL`, `E2E_KEYCLOAK_REALM`, `E2E_KEYCLOAK_CLIENT_ID`, `E2E_KEYCLOAK_USERNAME`, `E2E_KEYCLOAK_PASSWORD`. Password grant chỉ chạy được nếu client/realm hiện tại cho phép Direct Access Grants.

### User test

Đề nghị quản trị viên tạo ba user riêng và gán group realm như sau. Nếu môi trường đã có user kiểm thử, ghi username hiện có trong run log thay vì tạo trùng.

| Biến username | Group | Role hiệu lực |
|---|---|---|
| `TRADEBOT_E2E_VIEWER_USERNAME` | `trade-bot-viewers` | `TRADE_BOT_VIEWER` |
| `TRADEBOT_E2E_OPERATOR_USERNAME` | `trade-bot-operators` | `TRADE_BOT_OPERATOR` và role composite VIEWER |
| `TRADEBOT_E2E_ADMIN_USERNAME` | `trade-bot-admins` | `TRADE_BOT_ADMIN`, OPERATOR và VIEWER |

Mật khẩu nhập vào biến môi trường cục bộ `TRADEBOT_E2E_VIEWER_PASSWORD`, `TRADEBOT_E2E_OPERATOR_PASSWORD`, `TRADEBOT_E2E_ADMIN_PASSWORD`. Không commit file `.env` cục bộ. Realm plan hiện mô tả role/group/client nhưng trạng thái áp dụng trên Keycloak dev phải được kiểm tra trước khi chạy.

### Token cho VIEWER, OPERATOR và ADMIN

Đoạn PowerShell dưới đây lấy ba access token trong bộ nhớ; nó không in token. Chỉ chạy sau khi đã đặt sáu biến username/password cục bộ ở trên:

```powershell
$issuer = 'https://keycloak.169.58.153.62.nip.io/realms/develop_tool_realm'
$tokenUrl = "$issuer/protocol/openid-connect/token"
function Get-TradebotUserToken([string]$username, [string]$password) {
  $reply = Invoke-RestMethod -Method Post -Uri $tokenUrl -ContentType 'application/x-www-form-urlencoded' -Body @{
    grant_type = 'password'
    client_id = 'develop_tool_web'
    username = $username
    password = $password
  }
  if (-not $reply.access_token) { throw 'Keycloak response did not include access_token.' }
  return $reply.access_token
}
$env:MD_TOKEN_VIEWER = Get-TradebotUserToken $env:TRADEBOT_E2E_VIEWER_USERNAME $env:TRADEBOT_E2E_VIEWER_PASSWORD
$env:MD_TOKEN_OPERATOR = Get-TradebotUserToken $env:TRADEBOT_E2E_OPERATOR_USERNAME $env:TRADEBOT_E2E_OPERATOR_PASSWORD
$env:MD_TOKEN_ADMIN = Get-TradebotUserToken $env:TRADEBOT_E2E_ADMIN_USERNAME $env:TRADEBOT_E2E_ADMIN_PASSWORD
```

### Token cho AI, SERVICE và JOB

Service token dùng `grant_type=client_credentials`. Lấy client ID/secret từ nguồn được cấp quyền, gán tạm vào `TRADEBOT_E2E_CLIENT_ID` và `TRADEBOT_E2E_CLIENT_SECRET`, rồi dùng helper sau. Không echo biến, không dán token vào log.

```powershell
function Get-TradebotClientToken {
  $reply = Invoke-RestMethod -Method Post -Uri $tokenUrl -ContentType 'application/x-www-form-urlencoded' -Body @{
    grant_type = 'client_credentials'
    client_id = $env:TRADEBOT_E2E_CLIENT_ID
    client_secret = $env:TRADEBOT_E2E_CLIENT_SECRET
  }
  if (-not $reply.access_token) { throw 'Keycloak response did not include access_token.' }
  return $reply.access_token
}
```

- AI: client `trade-bot-ai`, role `TRADE_BOT_AI`; credential dự kiến trong Secret `tradebot-mcp-secret` (`TRADEBOT_AI_CLIENT_ID`, `TRADEBOT_AI_CLIENT_SECRET`). Secret/client được mô tả trong spec/plan, nhưng source service MCP chưa có.
- SERVICE: client `ai-agent-mcrs`, role `TRADE_BOT_SERVICE`; credential ở Secret `ai-agent-mcrs-secret` theo cấu hình deployment (`SERVICE_CLIENT_ID`, `SERVICE_CLIENT_SECRET`).
- JOB: client service account của job-service, role `TRADE_BOT_SERVICE`; client credential nằm trong bản ghi `KEYCLOAK_CLIENT_CREDENTIALS` mà job-service dùng. Plan lấy client ID từ bản ghi này; không giả định client ID hay Secret key K8s khác. Nếu cần token riêng, quản trị viên cấp credential qua kênh an toàn rồi gán vào hai biến ở trên.

Sau khi gán token, gọi `Get-TradebotClientToken` lần lượt với từng client và giữ trong biến PowerShell:

```powershell
$env:MD_TOKEN_AI = Get-TradebotClientToken
# Đổi hai biến credential trong phiên PowerShell rồi lấy token SERVICE và JOB:
$env:MD_TOKEN_SERVICE = Get-TradebotClientToken
$env:MD_TOKEN_JOB = Get-TradebotClientToken
```

Đổi biến credential cho từng client bằng cách đọc Secret trong bộ nhớ, không dùng `Write-Output`. Khi token endpoint trả `invalid_client`, dừng và xác nhận Secret/client đã được áp dụng; không thử dùng client khác.

### Decode claim mà không in JWT

```powershell
function Show-TradebotTokenClaims([string]$token) {
  $part = $token.Split('.')[1].Replace('-', '+').Replace('_', '/')
  switch ($part.Length % 4) { 2 { $part += '==' } 3 { $part += '=' } }
  $json = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($part)) | ConvertFrom-Json
  [pscustomobject]@{
    azp = $json.azp
    aud = ($json.aud -join ',')
    roles = ($json.realm_access.roles -join ',')
  }
}
Show-TradebotTokenClaims $env:MD_TOKEN_VIEWER
Show-TradebotTokenClaims $env:MD_TOKEN_OPERATOR
Show-TradebotTokenClaims $env:MD_TOKEN_ADMIN
```

Kỳ vọng: user token có `azp=develop_tool_web`, `aud` có `trade-bot-mcrs` sau khi audience mapper đã áp; roles tương ứng role/group. Token AI có `azp=trade-bot-ai`, role `TRADE_BOT_AI`, không có `TRADE_BOT_SERVICE`. SERVICE/JOB có role `TRADE_BOT_SERVICE`. Ghi claim đã kiểm tra vào run log, không ghi JWT.

## 3. trade-bot-mcrs

- Cổng mặc định trong code là `31002`; context path `/trade-bot-mcrs`. Dùng `8080` để khớp URL mặc định trong test cases.
- Mongo: database riêng `trade-bot-mcrs-e2e-marketdata`; Redis phải trỏ local, tránh default remote.
- Binance REST có thể đổi bằng `BINANCE_USDM_BASE_URL`. Archive/S3 và WebSocket chưa có endpoint override trong cấu hình hiện tại.

Terminal riêng:

```powershell
Set-Location D:\Code\services\trade-bot-mcrs
$env:PORT = '8080'
$env:CONTEXT_PATH = '/trade-bot-mcrs'
$env:MONGODB_URI = 'mongodb://127.0.0.1:27017'
$env:MONGODB_DB = 'trade-bot-mcrs-e2e-marketdata'
$env:REDIS_HOST = '127.0.0.1'
$env:REDIS_PORT = '6379'
$env:BINANCE_USDM_BASE_URL = 'https://fapi.binance.com'
.\mvnw.cmd spring-boot:run
```

Health check: `Invoke-RestMethod http://127.0.0.1:8080/trade-bot-mcrs/actuator/health`. Dừng bằng `Ctrl+C` trong terminal.

### WireMock, agent giả, STOMP giả

- Binance REST: đặt WireMock tại `http://127.0.0.1:8089`, rồi đổi `BINANCE_USDM_BASE_URL` thành URL đó. Các mapping phải nằm trong thư mục `mappings` của instance WireMock; stub tối thiểu cần đúng các path Binance `/fapi/v1/time`, `/fapi/v1/exchangeInfo`, `/fapi/v1/klines`. Mỗi case cần tự nạp response/status/delay tương ứng. Repo hiện không có sẵn thư mục mapping dùng chung.
- Archive tại `data.binance.vision`: hiện không có cấu hình base URL trong `application.yml`; không thể chuyển endpoint archive sang WireMock chỉ bằng biến môi trường.
- Agent giả: mock tại repo test hoặc fake service HTTP cần được cấu hình ở client tương ứng. `ai-agent-mcrs` cho phép đổi `CODEX_SDK_API_URL`, nhưng trade-bot-mcrs chưa có profile local để thay outbound AI service. Không coi đây là mock end-to-end sẵn dùng.
- STOMP/WebSocket và web mock: code hiện tại không khai báo `environment.tradeBotMock`; cấu hình frontend có URL WebSocket local trỏ tới trade-bot-mcrs. STOMP giả chỉ dùng được trong test repo sau khi có fixture/server mock được implement.

## 4. ai-agent-mcrs

Cổng `31001`, context path `/ai-agent-mcrs`, readiness/health ở `/actuator/health`. Mongo và Redis local; Flowable mặc định tắt qua `WORKFLOW_FLOWABLE_ENABLED=false`. SDK URL mặc định `http://127.0.0.1:3000/ai-agent-sdk`. Dùng riêng database `ai-agent-mcrs-e2e`.

```powershell
Set-Location D:\Code\services\ai-agent-mcrs
$env:SERVER_PORT = '31001'
$env:CONTEXT_PATH = '/ai-agent-mcrs'
$env:MONGODB_URI = 'mongodb://127.0.0.1:27017'
$env:MONGODB_DATABASE = 'ai-agent-mcrs-e2e'
$env:REDIS_HOST = '127.0.0.1'
$env:REDIS_PORT = '6379'
$env:OAUTH2_ISSUER_URI = 'https://keycloak.169.58.153.62.nip.io/realms/develop_tool_realm'
$env:OAUTH2_TOKEN_URI = 'https://keycloak.169.58.153.62.nip.io/realms/develop_tool_realm/protocol/openid-connect/token'
$env:CODEX_SDK_API_URL = 'http://127.0.0.1:3000/ai-agent-sdk'
$env:WORKFLOW_FLOWABLE_ENABLED = 'false'
.\mvnw.cmd spring-boot:run
```

Chỉ bật cho nhóm cần AI. Các biến service account chỉ cần khi chạy luồng callback/service; lấy từ Secret local được cấp, không tự điền giá trị. Dừng bằng `Ctrl+C`.

## 5. ai-agent-sdk-service

Cổng mặc định `3000`, health `GET /health`, API path mặc định `/ai-agent-sdk`.

```powershell
Set-Location D:\Code\services\ai-agent-sdk-service
npm.cmd install
$env:PORT = '3000'
$env:BASE_PATH = '/ai-agent-sdk'
npm.cmd run dev
```

Health check: `Invoke-RestMethod http://127.0.0.1:3000/health`. Chạy agent Codex thật cần thiết lập `CODEX_AUTH_MODE`/credential theo `.env.example` và đăng nhập local bằng `npm.cmd run codex:login`; không chạy bước này nếu chỉ kiểm tra API/service. Dừng bằng `Ctrl+C`.

## 6. tradebot-mcp

Spec quy định cổng `8080`, endpoint MCP `/mcp`, health `/healthz`. Checkout hiện không có `services/mcp-platform/tradebotmcp` hoặc `package.json`, nên chưa có lệnh cài/chạy local hay health check thực tế. Không chạy `npm install` ở `services/mcp-platform` để thay thế; đó là catalog, không phải source của tradebot-mcp. Cần hoàn thành implementation theo spec/plan trước khi chạy nhóm AI thật.

## 7. job-service

Cổng mặc định `3001`, health `GET /health`; local Mongo `job-service-e2e`, Redis local, `APP_MODE=all`, `SCHEDULER_ENABLED=false` để không phát job theo lịch trong lúc test.

```powershell
Set-Location D:\Code\services\job-service
npm.cmd install
$env:HOST = '127.0.0.1'
$env:PORT = '3001'
$env:APP_MODE = 'all'
$env:MONGODB_URI = 'mongodb://127.0.0.1:27017'
$env:MONGODB_DATABASE = 'job-service-e2e'
$env:REDIS_HOST = '127.0.0.1'
$env:REDIS_PORT = '6379'
$env:SCHEDULER_ENABLED = 'false'
npm.cmd run dev
```

Health check: `Invoke-RestMethod http://127.0.0.1:3001/health`. Chỉ bật scheduler trong case JOB chỉ định rõ; dừng bằng `Ctrl+C`.

## 8. dev-tool-web

Angular dev server mặc định cổng `4200`. Playwright config dùng `APP_PORT`/`APP_BASE_URL`; một số live test dùng `E2E_APP_BASE_URL`. `.env.example` có `E2E_KEYCLOAK_USERNAME`/`E2E_KEYCLOAK_PASSWORD`; các biến test được đọc từ process environment.

```powershell
Set-Location D:\Code\web\dev-tool-web
npm.cmd install
$env:APP_PORT = '4200'
$env:APP_BASE_URL = 'http://127.0.0.1:4200'
$env:E2E_APP_BASE_URL = 'http://127.0.0.1:4200'
npm.cmd run start:dev -- --host 127.0.0.1 --port 4200
```

Health check: mở `http://127.0.0.1:4200`. Playwright Chromium thật dùng `npm.cmd run e2e -- --project=chromium`; chỉ chạy khi case yêu cầu E2E UI và test credentials đã cấu hình. Dừng bằng `Ctrl+C`.

## 9. Binance thật và agent thật

- T02 `MD-034` là ca duy nhất hiện được chỉ định gọi Binance thật; chỉ chạy với `MD_RUN_REAL_BINANCE=true` và database E2E riêng. Ca này không giả lập Binance. Không chạy các case khác với base URL thật nếu case ghi `giả`.
- Agent `tradebot-analyst` thật phải chạy qua `ai-agent-sdk-service` và `tradebot-mcp`. Khi T05/T06 bổ sung mã case, liệt kê cụ thể các mã đó tại đây. Hiện chưa thể chạy thật do source `tradebot-mcp` chưa có.

## 10. Dọn dữ liệu

Chỉ chạy khi các service đã dừng và URI trỏ tới Mongo local. Xác nhận database là E2E trước khi xoá:

```powershell
$env:MD_MONGODB_DB = 'trade-bot-mcrs-e2e-marketdata'
$dbName = $env:MD_MONGODB_DB
if ($dbName -notlike 'trade-bot-mcrs-e2e*') { throw "Refusing cleanup for non-E2E database: $dbName" }
$cleanupJs = @'
const d = db.getSiblingDB("__DB__");
for (const name of d.getCollectionNames()) d.getCollection(name).deleteMany({});
'@.Replace('__DB__', $dbName)
mongosh $env:MD_MONGODB_URI --eval $cleanupJs
```

Lệnh trên xoá document trong từng collection hiện có của database riêng, giữ index. Collection marketdata hiện dùng: `instruments`, `candles_m15`, `candles_live`, `locks`, `audit_log`. Nhóm khác phải dùng database riêng theo `02-test-data.md`; không dùng database shared của dev/prod.

## Chưa sẵn sàng để giao chạy

1. Source và cách chạy `tradebot-mcp` chưa có trong checkout.
2. Kiểm tra read-only ngày 2026-12-05 trên realm `develop_tool_realm` thấy chưa có group, client ứng dụng `develop_tool_web` không có trong danh sách (chỉ có client mặc định của Keycloak), và không tìm thấy username chứa `tradebot`/`e2e`. Cần quản trị viên provision client, audience mapper, Direct Access Grants, role/group và test user trước khi lấy token.
3. Secret client cho AI/SERVICE/JOB cần được cấp cục bộ; T0 không đọc giá trị.
4. Trade-bot-mcrs chưa có profile E2E cho archive/S3, WebSocket giả và clock điều khiển được; WireMock Binance REST chỉ cấu hình được qua `BINANCE_USDM_BASE_URL`.
5. Không có `environment.tradeBotMock` trong frontend hiện tại.

Vì vậy tài liệu mô tả được phần stack local hiện có nhưng điều kiện nghiệm thu “dựng toàn bộ stack và lấy đủ sáu token không cần hỏi thêm” chưa đạt. Cần giải quyết các mục trên trước khi ghi bộ E2E là fully runnable.
