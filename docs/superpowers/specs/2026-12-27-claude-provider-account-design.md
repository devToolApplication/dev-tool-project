# ai-agent-sdk-service: tài khoản Claude trong kho, đăng nhập trên portal

Ngày: 2026-12-27 · Repo: `ai-agent-sdk-service`, `dev-tool-web` · Trạng thái: chờ duyệt

Nối tiếp [thiết kế kho tài khoản](2026-12-26-provider-account-pool-design.md) (giai đoạn 2). Chỗ nào khác thì theo file này.

## 1. Mục đích

Agent được chọn chạy Claude dùng tài khoản Claude do service giữ, không qua 9router: đăng nhập trên portal, tự chọn tài khoản còn hạn mức, hết thì đổi tài khoản và nối tiếp hội thoại.

### Mục tiêu
- Thêm tài khoản Claude trên portal bằng hai cách: **đăng nhập** (mở link, dán mã) hoặc **API key**.
- Service tự làm mới token; không phải đăng nhập lại định kỳ.
- Nhiều tài khoản chạy song song, chung hội thoại theo từng agent.

### Không làm
- Không tự nhảy từ Codex sang Claude khi hết hạn mức. Claude chỉ chạy khi agent hoặc lời gọi chọn `provider = claude`, như hiện nay.
- Không làm màn chọn provider cho agent. Vẫn khai trong `agent.toml` hoặc gửi kèm khi gọi.
- Không thêm cấu hình Claude cho agent chưa có (`novel-translation-agent`, `tradebot-analyst`). `facebook-agent` và `playwright-agent` đã có.
- Không dán token tay (`authType = TOKEN`).
- Không đọc hạn mức trước khi chạy (không có API chính thức).
- `agy`: spec riêng, làm sau.

### Thất bại nếu
- Refresh token, access token, API key hoặc mã đăng nhập xuất hiện trong log, request log, response hoặc dòng lệnh.
- Đổi tài khoản làm task chạy lại việc đã làm.
- Làm mới token hỏng khiến tài khoản mất mà portal không báo phải đăng nhập lại.
- Codex chạy khác đi.

## 2. Các cách đã xét

| Cách đăng nhập | Được | Mất |
|---|---|---|
| Token một năm (`claude setup-token`) | không phải làm mới | cần terminal giả, phải đọc token từ chữ trên màn hình |
| **Đăng nhập đầy đủ (`claude auth login`) (đã chọn)** | chạy không cần terminal, kết quả là file rõ ràng | token ngắn hạn, service phải làm mới |
| Dán token tay | ít code nhất | không có nút đăng nhập |

Người dùng chọn cách 2.

## 3. Đã kiểm và chưa kiểm

Đã thử ngày 2026-12-27, Claude Code 2.1.357, token và mã giả:

| Điều | Kết quả |
|---|---|
| `claude auth login --claudeai` chạy với stdin/stdout là pipe | in link đăng nhập, chờ dán mã; mã sai thì báo lỗi, exit 1 |
| Làm mới bằng `CLAUDE_CODE_OAUTH_REFRESH_TOKEN` + `CLAUDE_CODE_OAUTH_SCOPES` | `claude auth login` gọi thẳng máy chủ, không cần trình duyệt (token giả bị 400) |
| File `.credentials.json` có `claudeAiOauth{accessToken, refreshToken, expiresAt, scopes}` | CLI nhận là đã đăng nhập |
| `CLAUDE_CODE_OAUTH_TOKEN` | CLI nhận là đã đăng nhập (chưa gọi model) |

Chưa kiểm, cần tài khoản thật (việc đầu tiên của plan, trước khi viết phần còn lại):
1. Đăng nhập thật: các trường trong `.credentials.json`, chỗ lấy mã tài khoản và email, access token sống bao lâu.
2. Làm mới thật: file mới có gì; refresh token có bị thay; access token cũ còn dùng được không.
3. Chạy một task bằng access token qua biến môi trường.
4. Nối tiếp hội thoại của tài khoản A bằng tài khoản B (cần hai tài khoản).
5. Sự kiện hạn mức (`rate_limit_event`) và câu lỗi hết hạn mức, lỗi xác thực.

Nếu mục 1–3 không đạt thì dừng và bàn lại cách đăng nhập. Nếu mục 4 không đạt thì task hết hạn mức giữa chừng trả lỗi, không tự chạy lại từ đầu.

## 4. Thiết kế

### Đăng nhập
1. `POST /v1/admin/provider-accounts/logins` nhận thêm `provider` (`CODEX` | `CLAUDE`, mặc định `CODEX`). Với Claude trả `loginId`, `authUrl`, `expiresAt` (15 phút), `method = CODE`.
2. Service chạy `claude auth login --claudeai` với `HOME` và `CLAUDE_CONFIG_DIR` tạm, lấy link từ output.
3. `POST /logins/:loginId/code` nhận `{ loginSecretCode }`. Service ghi mã vào stdin, chờ CLI thoát, đọc file đăng nhập, mã hoá, lưu, xoá thư mục tạm.
4. Mã sai: CLI thoát nên lượt đăng nhập thất bại; người dùng bắt đầu lại để lấy link mới.
5. Đăng nhập lại cùng tài khoản (cùng `externalId`) thì cập nhật bản cũ, giữ `maxConcurrent` và liên kết kho.
6. Huỷ, hết giờ, service tắt: giết tiến trình và xoá thư mục tạm. Bắt đầu lượt mới thì huỷ lượt Claude đang chờ.
7. Bước lưu vào kho giữ như Codex, ghi cho trang `claude.ai` với email của tài khoản.

Tên trường `loginSecretCode` để hai lớp che log hiện có (core và request log của service) tự che; phải có test.

### API key
`POST /v1/admin/provider-accounts` nhận `provider = CLAUDE`, `authType = API_KEY`.

### Chạy một task
- Phần chọn, giữ chỗ, đổi tài khoản và khoá hội thoại (`PooledAgentRuntime`) dùng chung cho hai provider. Phần riêng theo provider: chuẩn bị môi trường chạy và nhận ra loại lỗi.
- Claude không cần thư mục chạy: tài khoản đăng nhập truyền `CLAUDE_CODE_OAUTH_TOKEN`, API key truyền `ANTHROPIC_API_KEY`. Bỏ `ANTHROPIC_BASE_URL`, `ANTHROPIC_AUTH_TOKEN` và các key còn lại khỏi môi trường.
- `CLAUDE_CONFIG_DIR` giữ theo agent. Thư mục `projects/` trỏ về `_providers/claude/projects/<agent>/` trên PVC, để hội thoại còn sau restart và dùng chung giữa các tài khoản.
- Không có tài khoản Claude nào khác `DISABLED` thì chạy như hiện nay (qua 9router). Đây là đường lùi.
- Tên model riêng của 9router (nếu có) đổi sang tên thật bằng biến cấu hình, như `CODEX_ACCOUNT_MODEL_ALIASES`.

### Làm mới token
- Refresh token chỉ nằm trong DB; agent chỉ thấy access token.
- Làm mới bằng `claude auth login` với `CLAUDE_CODE_OAUTH_REFRESH_TOKEN` và `CLAUDE_CODE_OAUTH_SCOPES` (lấy từ `scopes` đã lưu) trong thư mục tạm, rồi lưu bản mới. Mỗi tài khoản một khoá.
- Làm mới khi access token còn lại ít hơn thời gian chạy tối đa của task cộng 10 phút: trước khi chạy, và trong job định kỳ hiện có (chạy đủ dày theo tuổi token đo được ở mục 3).
- Lỗi xác thực khi làm mới thì tài khoản thành `NEEDS_LOGIN`. Lỗi mạng thì giữ nguyên, lượt sau thử lại.
- Tài khoản `DISABLED` không được làm mới.

### Hạn mức
- Sau mỗi lượt chạy, lưu phần đã dùng và giờ reset từ `rate_limit_event` của SDK theo từng cửa sổ (5 giờ, 7 ngày).
- Bị từ chối vì hết hạn mức: đặt thời gian chờ tới giờ reset (không biết thì 1 giờ), đổi tài khoản và nối tiếp, như Codex.
- Chưa có số liệu (tài khoản mới, API key) tính là đã dùng 0%.

### Portal
```
Tài khoản provider      [Đăng nhập]  [Thêm API key]

Đăng nhập → Provider: (Codex) (Claude) · Tên · Số task song song
  Claude:  1. [Mở trang đăng nhập]
           2. Dán mã: [______________]  [Hoàn tất]
           3. Lưu vào kho / Bỏ qua        (như Codex)
```
- Hộp thêm API key có chọn provider.
- Cột hạn mức của Claude ghi "chưa có số liệu" tới khi có lượt chạy.
- "Đăng nhập lại" mở đúng provider của tài khoản.
- Theo `fe-code-structure-rules.md`: component `app-*`, i18n vi và en, dùng được trên điện thoại, có `.spec.ts`.

## 5. Kiểm thử
- Unit: chính sách lỗi Claude, làm mới token (khoá, lỗi mạng, lỗi xác thực), đọc file đăng nhập, lưu hạn mức.
- Adapter: CLI giả cho đăng nhập và làm mới (link, mã đúng, mã sai, hết giờ, huỷ).
- API: 401, 403, 2xx cho route mới; không lộ token và mã.
- Toàn bộ test Codex hiện có vẫn pass.
- Trên môi trường thật: đăng nhập một tài khoản, chạy một task `facebook-agent` hoặc `playwright-agent` với `provider = claude`, nối tiếp task đó, kiểm log.

## 6. Rủi ro
- **Điều khoản.** [Anthropic](https://code.claude.com/docs/en/legal-and-compliance) yêu cầu sản phẩm, dịch vụ dùng API key và cấm bên thứ ba lưu đăng nhập claude.ai; tự dùng nội bộ thì trang đó không nói. Tài khoản bị khoá có thể không lấy lại được.
- **Dựa vào hành vi của CLI.** Biến làm mới token và dạng file đăng nhập thấy trong Claude Code 2.1.357, mình không dựa vào tài liệu công khai nào cho chúng. Nâng phiên bản phải chạy lại test adapter và thử thật.
- **Refresh token dùng một lần.** Service chết giữa lúc làm mới có thể mất token: tài khoản thành `NEEDS_LOGIN`, đăng nhập lại.
- **Lùi phiên bản service.** Bản đang chạy giải mã mọi tài khoản lúc khởi động và không hiểu secret đăng nhập Claude, nên muốn lùi phải xoá tài khoản Claude trước (tắt thôi không đủ).
- **Agent đọc được access token** trong biến môi trường của tiến trình, như Codex.

## 7. Để người làm quyết
Tên lớp, cách tách phần riêng theo provider khỏi `PooledAgentRuntime`, chu kỳ job làm mới, cách đọc link từ output.
