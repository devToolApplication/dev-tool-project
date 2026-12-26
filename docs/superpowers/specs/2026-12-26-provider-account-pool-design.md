# ai-agent-sdk-service: kho tài khoản provider, bỏ phụ thuộc 9router

Ngày: 2026-12-26 · Service: `services/ai-agent-sdk-service` · Đã đối chiếu với commit `e3ba8d7` · Trạng thái: đã duyệt, đã viết plan

## 1. Mục đích

Hiện Codex và Claude đều gọi model qua 9router. Service sẽ tự giữ tài khoản: đăng nhập qua API của service, lưu (mã hoá) vào MongoDB, mỗi lần chạy tự chọn tài khoản còn hạn mức, hết thì đổi sang tài khoản khác và **nối tiếp đúng hội thoại cũ**.

### Mục tiêu
- Mỗi provider (Codex, Claude, agy) có một chỗ lưu hội thoại chung cho mọi tài khoản.
- Nhiều tài khoản chạy song song.
- Thêm, đăng nhập, tắt, xoá tài khoản trên portal (và qua API); không phải vào pod.
- Không còn phụ thuộc 9router sau khi chuyển xong.

### Không làm
- Không chạy nhiều replica (khoá và phiên đăng nhập đang chờ giữ trong bộ nhớ).
- Không làm sandbox cho agent (xem mục 10).
- Không làm runtime `agy` trong spec này (xem mục 9, giai đoạn 3).

### Thất bại nếu
- Refresh token, access token hoặc API key xuất hiện trong log, request log, response hoặc dòng lệnh.
- Task đang chạy bị làm lại việc đã làm (ví dụ gửi mail hai lần) khi đổi tài khoản.
- Tài khoản hết mà service lặng lẽ quay về 9router.

## 2. Đã kiểm và chưa kiểm

Đã thử ngày 2026-12-26 (Codex 0.180.0, hai tài khoản ChatGPT Plus thật):

| Điều | Kết quả |
|---|---|
| Hai tài khoản chạy cùng lúc | được |
| B nối tiếp hội thoại của A, kể cả khi có suy luận mã hoá | được |
| Chạy với `auth.json` **không có refresh token thật** | được |
| Đọc hạn mức (`codex app-server`, `account/rateLimits/read`) | được |
| Model `gpt-6-luna` trên tài khoản trực tiếp | được |
| Lỗi hết hạn mức (máy chủ giả, 429 `usage_limit_reached`) | Codex phát `turn.failed` với câu `... your usage limit ...`; nối tiếp sau đó được, prompt gốc còn trong hội thoại |
| Lỗi 401 (máy chủ giả) | `unexpected status 401 Unauthorized: ..., url: <địa chỉ>`; `thread.started` và `turn.started` phát trước lỗi |
| Nối tiếp sau khi xoá thư mục chạy cũ | chỉ được khi symlink đúng các file cấu hình và `sessions` (mục 4) |

Đã thử với máy chủ giả: `auth.json`, `config.toml`, `AGENTS.md`, `skills/`, `sessions/` đặt sau symlink cho kết quả như file thật; ép `model_provider = "openai"` thì Codex không gọi provider khai trong `config.toml`.

Chưa kiểm (plan phải kiểm trước khi dựa vào):
- Làm mới token bằng `account/read {refreshToken: true}`.
- Luồng `account/login/start` kiểu `chatgptDeviceCode` từ đầu tới cuối (mới xem schema).
- Model `gpt-5.2` (facebook-agent, playwright-agent) trên tài khoản trực tiếp.
- Claude Agent SDK nhận `CLAUDE_CODE_OAUTH_TOKEN` (tài liệu chỉ nói cho CLI/CI) và nối tiếp được giữa hai token.
- Đăng nhập mới qua service có làm mất phiên của 9router không.

## 3. Các cách đã xét

| Cách | Được | Mất |
|---|---|---|
| Giữ 9router | không phải làm gì | vẫn phụ thuộc |
| A: một home, mỗi lúc một tài khoản | đơn giản nhất | không chạy song song hai tài khoản đăng nhập |
| **B: hội thoại chung, mỗi tài khoản một file đăng nhập riêng (đã chọn)** | song song, đổi tài khoản giữa hội thoại | phải dựng thư mục chạy |

Tinh chỉnh so với lúc duyệt B: thay vì thư mục cố định cho từng tài khoản, service dựng **thư mục chạy tạm** cho mỗi lần gọi. Lý do: hướng dẫn và skill đang tách theo agent, và refresh token không nên nằm ở chỗ agent đọc được.

## 4. Thư mục

```
/app/agent-runtime/
├── <agent>/<provider>/          cấu hình agent, như hiện nay (dựng từ image lúc khởi động)
├── _providers/                  PVC, giữ qua restart
│   ├── codex/sessions/<agent>/
│   └── claude/projects/<agent>/
└── _runs/<runId>/               tạm, xoá sau mỗi lần chạy (Codex)
    ├── auth.json                của tài khoản được chọn, quyền 0600, không có refresh token
    ├── config.toml, agent-runtime.toml, AGENTS.md, skills → symlink về <agent>/codex/
    └── sessions                 → symlink về _providers/codex/sessions/<agent>/
```

- Chỉ symlink `config.toml`, `agent-runtime.toml`, `AGENTS.md`, `skills` và `sessions`. **Không** symlink các file Codex tự sinh (`state_*.sqlite`, ...): chúng ghi đường dẫn thư mục chạy, xoá thư mục đó thì lần sau báo `no rollout found` và mất hội thoại (đã thử).
- Lúc khởi động, service đang xoá mọi thư mục trong `agent-runtime/` không trùng tên agent, và liệt kê thư mục có `codex/` như một agent. Thư mục bắt đầu bằng `_` phải được chừa ra ở cả hai chỗ.
- `auth.json` của lần chạy: `auth_mode = "chatgpt"`, giữ `access_token`, `id_token`, `account_id`; `refresh_token` là chuỗi giả; `last_refresh` = lúc dựng (dạng này đã chạy được). Tài khoản `API_KEY` không có file này, key truyền qua tuỳ chọn `apiKey` của SDK.
- Hội thoại chia theo agent như hiện nay: agent này không nối tiếp được hội thoại của agent khác. Mọi tài khoản dùng chung.
- Khi khởi động, xoá `_runs/` còn sót.
- **Claude** không cần thư mục chạy: truyền `CLAUDE_CODE_OAUTH_TOKEN` (`TOKEN`) hoặc `ANTHROPIC_API_KEY` (`API_KEY`); `CLAUDE_CONFIG_DIR` giữ theo agent, chỉ `projects/` trỏ về `_providers/`.

## 5. Dữ liệu và API

Collection `provider_accounts`:

| Trường | Nội dung |
|---|---|
| `provider` | enum `CODEX`, `CLAUDE`, `AGY` |
| `authType` | enum `LOGIN`, `API_KEY`, `TOKEN` |
| `label` | tên do người quản trị đặt |
| `externalId` | id tài khoản phía provider (chỉ với `LOGIN`); unique theo `provider`, đăng nhập lại thì cập nhật bản cũ |
| `secret` | mã hoá `v1` (AES-256-GCM, như `callbackSecretCrypto`), khoá `SECRET_ENCRYPTION_KEY` |
| `status` | enum `ACTIVE`, `DISABLED`, `NEEDS_LOGIN` |
| `maxConcurrent` | số task chạy cùng lúc, **cấu hình riêng từng tài khoản**; số nguyên ≥ 1, không gửi thì là 3 |
| `cooldownUntil`, `quota`, `tokenExpiresAt`, `lastUsedAt` | do service ghi |
| `createdAt`, `createdBy`, `updatedAt` | theo quy ước chung |

API, chỉ role `AI_SDK_ADMIN`, không bao giờ trả `secret`:

| Method | Đường dẫn `/v1/admin/provider-accounts` | Việc |
|---|---|---|
| GET | `/` | danh sách (phân trang, mặc định 100), trạng thái, hạn mức |
| POST | `/` | thêm bằng `API_KEY` hoặc `TOKEN`, kèm `maxConcurrent` nếu muốn |
| PATCH | `/:id` | đổi `label`, bật/tắt, `maxConcurrent` |
| DELETE | `/:id` | xoá |
| POST | `/logins` | bắt đầu đăng nhập (nhận `label`, `maxConcurrent`), trả `loginId`, `verificationUrl`, `userCode` |
| GET | `/logins/:loginId` | `PENDING`, `COMPLETED`, `FAILED`, `EXPIRED` |
| DELETE | `/logins/:loginId` | huỷ |

Đổi `maxConcurrent` qua `PATCH` có hiệu lực ngay từ task kế tiếp; task đang chạy không bị dừng. Muốn ngừng dùng một tài khoản thì tắt nó, không đặt `0`. Đăng nhập lại tài khoản cũ mà không gửi `maxConcurrent` thì giữ giá trị đang có.

`secret` trong body của `POST /` phải bị che ở log của core và ở request log của service (có test).

### Đăng nhập từng loại

- **Codex:** mở `codex app-server` trên thư mục tạm, gọi `account/login/start` kiểu `chatgptDeviceCode`. Người quản trị mở link, nhập mã. Khi có `account/login/completed`, đọc `auth.json`, mã hoá, lưu, xoá thư mục. Hết 15 phút thì huỷ.
- **Claude:** chạy `claude setup-token` trên máy cá nhân rồi dán token qua `POST /` (`authType = TOKEN`), hoặc thêm API key. Không tự động hoá vì lệnh này là giao diện terminal, phải bóc chữ từ màn hình.
- **agy (giai đoạn 3):** `agy login --no-browser` in link kể cả khi không có terminal (đã thử); thêm `POST /logins/:loginId/code` để nộp mã.

### Màn hình trên portal (`web/dev-tool-web`)

Mockup: [mockups/2026-12-26-provider-accounts](mockups/2026-12-26-provider-accounts/README.md). Một trang "Tài khoản provider": danh sách, đăng nhập, thêm bằng key/token, sửa. Theo `docs/standards/rules/fe-code-structure-rules.md`: component `app-*`, chuỗi i18n, dùng được trên điện thoại, có `.spec.ts`.

Màn hình cần thêm ở phần trên:
- `GET /` trả cả số task đang chạy, hạn mức từng cửa sổ kèm giờ reset, và gói (`Plus`, ...).
- `POST /logins` trả thêm `expiresAt` để đếm ngược.
- Trang chờ đăng nhập hỏi `GET /logins/:loginId` mỗi 3 giây, dừng khi đóng.
- Số tổng theo provider và bộ lọc tính ở trình duyệt từ danh sách.

Portal **chưa gọi** `ai-agent-sdk-service`, nên cần thêm: địa chỉ service trong cấu hình portal; token của người dùng có audience `ai-agent-sdk-service`; ánh xạ role `AI_SDK_ADMIN` thành quyền xem trang (`permission.service.ts`). Cấu hình Keycloak sửa trong `server-install`.

## 6. Chạy một task

```
chọn tài khoản → dựng thư mục chạy → chạy → xoá thư mục → đọc lại hạn mức (nền)
```

Hạn mức còn được đọc lúc khởi động và mỗi 10 phút. Tài khoản chưa có số liệu, hoặc loại không đọc được (`API_KEY`, Claude), tính là đã dùng 0%.

**Chọn:** đúng provider, `ACTIVE`, hết thời gian chờ, số task đang chạy < `maxConcurrent`. Ưu tiên mức đã dùng thấp nhất (lấy max của hai cửa sổ), rồi ít task hơn, rồi lâu chưa dùng nhất. Chỉ dùng hạn mức đã lưu, không gọi provider lúc chọn.

**Khoá:** một hội thoại (`threadId`) chỉ chạy một task một lúc.

**Không còn tài khoản:**
- Đang bận hết: chờ, tính vào timeout của task.
- Đang hết hạn mức hoặc cần đăng nhập: task lỗi ngay, mã lỗi riêng, kèm giờ reset sớm nhất.

**Khi lượt chạy lỗi:**
- Hết hạn mức, nhận ra bằng một trong hai: lỗi của provider thuộc loại hết hạn mức (mẫu lỗi lấy khi triển khai), hoặc đọc lại thấy đã chạm trần (`rateLimitReachedType` có giá trị hoặc một cửa sổ ≥ 100%). Đặt `cooldownUntil` = giờ reset (không biết thì 1 giờ), chọn tài khoản khác. Đã có `threadId` thì nối tiếp và gửi: "Lượt trước bị ngắt do hết hạn mức. Làm tiếp, không lặp lại việc đã làm." Chưa có thì gửi lại prompt gốc. `outputSchema` giữ nguyên.
- Lỗi xác thực: làm mới token một lần; vẫn lỗi thì `NEEDS_LOGIN` và chọn tài khoản khác.
- Lỗi khác: trả về như hiện nay.

Mỗi tài khoản thử tối đa một lần cho một task; mọi lần thử dùng chung một deadline. Stream của người gọi có thể nhận thêm output của lượt sau.

**Khi dùng tài khoản từ kho:** bỏ `CODEX_API_KEY`, `OPENAI_*`, `ANTHROPIC_AUTH_TOKEN`, `ANTHROPIC_BASE_URL` khỏi môi trường và ép `model_provider = "openai"`.

**Khi provider không có tài khoản nào khác `DISABLED`:** chạy y như hiện nay (qua 9router). Đây là đường rollback: tắt hết tài khoản. Tài khoản `NEEDS_LOGIN` hay đang chờ reset vẫn tính là đang dùng kho.

### Làm mới token (Codex)

Refresh token chỉ nằm trong DB. Job chạy mỗi giờ lấy tài khoản đang `ACTIVE` có access token còn dưới 48 giờ, ghi `auth.json` đầy đủ vào thư mục tạm, gọi `account/read {refreshToken: true}`, lưu bản mới, xoá thư mục. Mỗi tài khoản một khoá. Service chết giữa lúc làm mới có thể mất refresh token: tài khoản thành `NEEDS_LOGIN`, đăng nhập lại. Tài khoản `DISABLED` không được làm mới, để có thể giữ chung token với 9router trong lúc chuyển đổi.

## 7. Cấu trúc code

```
src/modules/provider-account/
├── api/                  routes (secureRoutes), controller, request/, response/
├── application/          ProviderAccountCommandService, ProviderAccountQueryService,
│                         AccountLoginService, AccountPool, PooledAgentRuntime, TokenRefreshRunner
├── domain/model/         ProviderAccount, ProviderAccountGateway (port: đăng nhập, hạn mức, làm mới)
├── domain/type/          AccountProvider, AuthType, AccountStatus
├── domain/policy/        chọn tài khoản, quyết định khi lỗi (hàm thuần)
└── infrastructure/       persistence/ (MongoDB), config/
src/integrations/codex/   CodexAccountGateway (app-server), CodexRunHome
src/common/security/      Permissions (CAN_MANAGE_PROVIDER_ACCOUNT)
```

Mã lỗi mới nằm trong `common/error` với tiền tố của service. `PooledAgentRuntime` hiện thực `AgentRuntime` và bọc runtime sẵn có, nên `ai-task` gần như không đổi. `modules` không import SDK; `app-server` chỉ xuất hiện trong `integrations/codex`.

## 8. Triển khai

- PVC (`longhorn`) cho `/app/agent-runtime/_providers`; Deployment đã là `strategy: Recreate`, hợp với ổ RWO.
- `SECRET_ENCRYPTION_KEY` thêm vào `ai-agent-sdk-service-secret` và `cicd/k8s/secret.keys`. Có tài khoản trong DB mà thiếu khoá hoặc khoá sai thì service không khởi động. Đổi khoá thì phải đăng nhập lại các tài khoản.
- Chuyển từ 9router: **đăng nhập lại** từng tài khoản qua service, không copy token (hai nơi cùng làm mới một refresh token sẽ làm hỏng nhau). Thử từng agent, rồi gỡ tài khoản khỏi 9router.
- Thực tế chuyển đổi (2026-12-26): người dùng chọn chép hai tài khoản từ 9router vào kho ở trạng thái tắt, và đã bật. Hai kết nối Codex trong 9router đã tắt (không xoá), chỉ còn kho giữ và làm mới refresh token. Quay lại 9router phải bật lại hai kết nối đó rồi mới tắt tài khoản trên portal; sau khi kho đã làm mới token thì còn phải đăng nhập lại trong 9router.
- Tên model riêng của 9router (`translate-model`, `review-translate-model`, `gpt-5.2`, `gpt-5.6-luna`) được đổi sang model thật khi chạy bằng tài khoản trong kho, qua `CODEX_ACCOUNT_MODEL_ALIASES` trong `config.env`.
- Trong giai đoạn chuyển, kiểm tra lúc khởi động (`runtimeSupervisor`) giữ nguyên, vẫn cần key của 9router.
- Sau khi ổn định, một thay đổi riêng: xoá địa chỉ 9router khỏi `config.toml` và `config.env`, bỏ đường rollback, sửa kiểm tra lúc khởi động.

## 9. Giai đoạn

1. **Codex:** kho tài khoản, API, đăng nhập, chọn và đổi tài khoản, làm mới token, PVC, màn hình portal.
2. **Claude:** thêm bằng token hoặc API key; đổi tài khoản theo lỗi (không đọc được hạn mức trước).
3. **agy:** spec riêng. Đây là provider mới, phải đổi image từ Alpine sang Debian, và chưa khảo sát cách truyền hướng dẫn, MCP cho từng agent. Đã biết: đăng nhập in link không cần terminal; chia sẻ hội thoại bằng symlink chạy được với API key; đọc hạn mức bằng `agy usage --json`.

### Kiểm thử
- Unit: chính sách chọn, chính sách khi lỗi, mã hoá, dựng và dọn thư mục chạy, khoá.
- Adapter: máy chủ giả cho Codex (song song, nối tiếp chéo, hết hạn mức).
- API: 401, 403, 2xx cho từng route; không lộ `secret`.
- Toàn bộ `npm run test`, lint, typecheck, `arch:check`, `verify:openapi` pass.
- Trước khi bật production: thử tay với hai tài khoản thật các mục "chưa kiểm" của mục 2.

## 10. Rủi ro

- **Điều khoản.** Chưa đọc điều khoản OpenAI về xoay nhiều tài khoản. Google đã khoá một tài khoản Antigravity của chủ dự án (không rõ nguyên nhân). [Anthropic](https://code.claude.com/docs/en/legal-and-compliance) yêu cầu sản phẩm, dịch vụ dùng API key và cấm bên thứ ba lưu đăng nhập claude.ai; tự dùng nội bộ thì trang đó không nói. Tài khoản bị khoá có thể không lấy lại được.
- **Agent đọc được thông tin đăng nhập.** Agent chạy lệnh có thể đọc access token trong thư mục chạy, và biến môi trường của tiến trình (như hiện nay). Refresh token không nằm ở đó, nhưng đây không phải cô lập thật.
- **`codex app-server` còn ghi là experimental.** Nâng phiên bản Codex phải chạy lại test adapter. Đọc hạn mức hỏng thì vẫn chạy và vẫn đổi được theo lỗi, chỉ chọn tài khoản kém hơn.
