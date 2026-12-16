# Thiết kế FE: màn "Kết nối và token" của `tool-mcrs` trong `dev-tool-web`

Ngày: 2026-12-16 · Trạng thái: chờ duyệt · Phạm vi: Frontend (Angular, `web/dev-tool-web`)

Mockup đã duyệt: [Tool MCRS – mockup màn hình Kết nối](https://claude.ai/artifact/RX22cGCtMv6sEQcrq9byFK) (artifact `c68c4638-525b-4a29-b3e7-135e2d42bdae`).

Quy chuẩn áp dụng: `docs/standards/rules/fe-code-structure-rules.md` (gọi tắt **Rule FE**), `web/dev-tool-web/AGENTS.md`. Phần BE là việc riêng, chỉ ghi ở mục 5 những gì FE cần.

## 1. Mục đích và lý do

`tool-mcrs` lấy access token từ Keycloak bằng client secret (client `tool-mcrs`) và có provider thứ hai cho client `trade-bot-ai`. Chủ dự án muốn **xem và lấy ngay token mới nhất trên màn hình** để kiểm tra Keycloak, kiểm tra quyền của client và dùng thủ công khi cần (ví dụ gọi thử API với tư cách agent AI).

Màn này cũng là màn đầu tiên của module `tool-mcrs` trong `dev-tool-web`.

## 2. Mục tiêu, không mục tiêu, điều tránh

**Mục tiêu**
- Một màn `Kết nối` ở module `Tool MCRS`: trạng thái lấy token của từng client, xem token, sao chép token, lấy token mới, cấu hình đang dùng (chỉ đọc), lỗi gần đây.
- Đúng mockup, hai ngôn ngữ `vi`/`en`, responsive mobile-first, dùng 100% `app-*`.

**Không mục tiêu**
- Không sửa client secret, không tạo hay sửa client Keycloak từ màn này.
- Không có màn "Nhật ký token" đầy đủ (mục menu đó ẩn đến khi làm, `enabled: false`).
- Không tự làm mới token theo chu kỳ; chỉ làm mới khi người dùng bấm.
- Không đổi code `shared/` ngoài phần mở rộng nhỏ ở mục 6.

**Điều tránh (thất bại dù chạy được)**
- Token hoặc client secret nằm ở `localStorage`, `sessionStorage`, URL, log, toast, query param hay state toàn cục sống lâu hơn màn.
- Token hiện cho người không có quyền `TOOL_TOKEN_READ`.
- Token vào snapshot test, story, fixture hay E2E trace dưới dạng giá trị thật.

## 3. Quyết định đã chốt trong cuộc trao đổi

| Chủ đề | Quyết định |
|---|---|
| Màn hình | "Kết nối và token", đúng mockup |
| Hiện token | Có hiện token đầy đủ trên màn (yêu cầu của chủ dự án), kèm biện pháp giảm rủi ro ở mục 4 |
| Role | `TOOL_ADMIN` thấy khối token; role chưa tồn tại, tạo ở realm (mục 7) |
| Làm mới | Chỉ khi bấm |
| Nội dung token trong mockup | Chuỗi mẫu, không phải token thật |

## 4. Hành vi

### 4.1. Vùng trên màn (theo thứ tự mockup)

1. **Tiêu đề và nút "Kiểm tra lại"**: gọi lại danh sách trạng thái (không làm mới token).
2. **Dải trạng thái tổng**: xanh khi mọi client `OK`, vàng khi có `UNKNOWN`, đỏ khi có `ERROR`; luôn kèm chữ, không chỉ màu.
3. **Dải cảnh báo** (`app-alert` tone cảnh báo): token dùng được ngay, chỉ `TOOL_ADMIN`, mỗi lần Hiện/Sao chép/Lấy token mới đều được ghi kiểm toán, không lưu ở trình duyệt, tự ẩn sau 30 giây.
4. **Thẻ client** (một thẻ mỗi client, hiện hai thẻ `tool-mcrs`, `trade-bot-ai`): tên, mục đích, trạng thái, lần lấy gần nhất, đếm ngược hết hạn, role, số lần thử lại, khối token.
5. **Cấu hình đang dùng** (chỉ đọc): host endpoint token, timeout, số lần thử lại, ngưỡng lấy lại trước hạn.
6. **Lỗi gần đây** (24 giờ): bảng thời gian, client, mã, mô tả, trạng thái.

### 4.2. Khối token của một client

| Hành động | Hành vi |
|---|---|
| Mặc định | Token ẩn, hiện chuỗi chấm; `aria-live="polite"` |
| Hiện | Nếu chưa có token trong bộ nhớ: gọi `GET …/token`; có rồi thì dùng lại. Hiện đầy đủ trong khung cuộn |
| Ẩn | Xoá token khỏi bộ nhớ store (không chỉ ẩn giao diện) |
| Sao chép | Cần có token trong bộ nhớ (gọi `GET` nếu chưa), ghi vào clipboard, toast "Đã sao chép". Không cần hiện ra màn. Nút đổi nhãn "Đã sao chép" 2 giây |
| Lấy token mới | `POST …/token/refresh`; thành công thì thay token trong bộ nhớ, cập nhật thời gian, tự Hiện |
| Tự ẩn | 30 giây sau lần Hiện hoặc Lấy token mới cuối; bấm thêm thì đếm lại. Rời màn, đóng tab, chuyển tab trình duyệt quá 30 giây cũng xoá token |
| Bấm lặp | Nút bị khoá trong lúc đang gọi; không gửi trùng |
| Lỗi | Thẻ giữ nguyên trạng thái trước đó và hiện `app-alert` lỗi trong thẻ với `errorMessage` của BE; không đổi token đang có, không dữ liệu giả |

Đếm ngược "Hết hạn sau": tính từ `expiresAt` bằng `computed` trên một signal thời gian cập nhật mỗi giây; hết hạn thì thẻ hiện "Đã hết hạn" và tự xoá token trong bộ nhớ.

### 4.3. Phân quyền hiển thị

| Quyền FE | Role Keycloak | Thấy gì |
|---|---|---|
| `TOOL_READ` | `TOOL_VIEWER`, `TOOL_ADMIN` | Màn, trạng thái, cấu hình, lỗi gần đây; **không** thấy khối token |
| `TOOL_TOKEN_READ` | `TOOL_ADMIN` | Thêm khối token và ba nút. Không có quyền thì khối token không render (không chỉ khoá nút) |

### 4.4. Ba trạng thái tải (Rule FE 11.4)

Mỗi vùng dữ liệu có đủ tải (`app-skeleton-*`, đúng kích thước vùng thật), rỗng (`app-empty-state`, ví dụ "Chưa có lỗi nào trong 24 giờ") và lỗi (`app-error-state` có `errorMessage`).

### 4.5. Responsive và a11y

- Mobile-first, mốc 375/768/1280/1440. Hai thẻ client xếp dọc dưới 1280px, hai cột từ 1280px. Bảng lỗi cuộn ngang trong khung, không cuộn ngang toàn trang ở 375px.
- Mọi nút có nhãn chữ; nút chỉ icon (nếu có) có `ariaLabel`. Trạng thái dùng chữ kèm màu. Tương phản AA ở cả hai chủ đề.
- Màu và khoảng cách qua token `--app-*`; không dùng tím (đã có token cảnh báo, ok, bad). Nhãn role `TRADE_BOT_AI` dùng variant `ai` theo Rule FE 11.2.

## 5. Hợp đồng API mà FE phụ thuộc (đề xuất, chờ spec BE)

Base: `environment.apiUrl.toolMcrsAdminUrl = https://api.169.58.153.62.nip.io/tool-mcrs/v1/admin`. Response theo envelope chuẩn (`BaseResponse`, `unwrapData`).

| Phương thức | Đường dẫn | Role | Trả về |
|---|---|---|---|
| GET | `/token-clients` | `TOOL_VIEWER` | Danh sách `TokenClientDto`: `clientId`, `purposeKey`, `status` (`OK`/`ERROR`/`UNKNOWN`), `lastFetchedAt`, `expiresAt`, `retryCount`, `roles[]`, `audiences[]` |
| GET | `/token-clients/config` | `TOOL_VIEWER` | `tokenHost`, `timeoutMs`, `maxAttempts`, `backoffMs[]`, `refreshMarginSeconds` |
| GET | `/token-clients/errors?hours=24` | `TOOL_VIEWER` | Tối đa 50 dòng: `at`, `clientId`, `code` (`TOOL_01`/`TOOL_02`), `messageKey`, `state` (`SELF_RECOVERED`/`MANUAL`/`OPEN`) |
| GET | `/token-clients/{clientId}/token` | `TOOL_ADMIN` | `accessToken`, `tokenType`, `expiresAt`. Token đang cache; có kiểm toán |
| POST | `/token-clients/{clientId}/token/refresh` | `TOOL_ADMIN` | Như trên, nhưng buộc lấy token mới từ Keycloak; có kiểm toán |

Yêu cầu FE đặt ra cho BE (phải có trong spec BE): hai endpoint token trả `Cache-Control: no-store`; nội dung token không vào log hay kiểm toán; lỗi theo mã `TOOL_01`/`TOOL_02` (502) trong envelope; `clientId` chỉ nhận giá trị trong danh sách cấu hình. Chuỗi hiển thị trả về dạng key i18n, không trả câu đã dịch.

## 6. Cấu trúc code

Tiền tố selector: **`tm-`**, ghi ở đầu `tool-mcrs.module.ts`. Feature nạp lười tại `loadChildren` trong `app-feature.module.ts`.

```
features/tool-mcrs/
├── tool-mcrs.module.ts / tool-mcrs.routes.ts / tool-mcrs.constants.ts
├── api/token-clients-api.service.ts (+ spec)
├── models/
│   ├── token-client.dto.ts, token-client.model.ts, token-client.mapper.ts (+ spec)
│   ├── token-client-status.ts            # union OK|ERROR|UNKNOWN + Record nhãn/biến thể
│   └── token-error.model.ts / token-error.mapper.ts (+ spec)
├── stores/connection.store.ts (+ spec)
├── components/token/
│   ├── token-client-card/               # tm-token-client-card
│   └── token-box/                       # tm-token-box (khối token ẩn/hiện/sao chép)
├── pages/connection/
│   ├── connection.page.ts/.html/.css/.spec.ts
│   ├── connection.vm.ts (+ spec)        # dải trạng thái tổng, đếm ngược, bảng cấu hình, TableConfig lỗi
│   └── cells/token-error-state-cell/
└── testing/token-client.fixtures.ts     # token mẫu rõ ràng là giả
```

Vai trò (Rule FE mục 3): page đọc route, cung cấp `ConnectionStore` ở `providers`, xếp vùng; `tm-token-client-card` và `tm-token-box` là component lá nhận input và phát output (`revealRequested`, `copyRequested`, `refreshRequested`), không inject store; store giữ state signal `private`, công khai qua `computed`.

State của store: `clients`, `config`, `errors` (mỗi cái có `loading`/`error`), `tokens: Record<clientId, {value, expiresAt, revealedUntil}>`, `busy: Record<clientId, 'reveal'|'copy'|'refresh'|null>`. `tokens` chỉ nằm trong bộ nhớ của store, store cung cấp ở page nên chết theo màn; `DestroyRef` xoá token khi rời màn. Dùng `document.visibilitychange` (qua một service ở `core`) để xoá token nếu tab ẩn quá 30 giây.

**Shared dùng:** `app-page-shell`, `app-page-header`, `app-action-toolbar`, `app-button`, `app-alert`, `app-card`/`app-section-panel`, `app-key-value-list`, `app-badge`, `app-table`, `app-empty-state`, `app-error-state`, `app-skeleton-*`, `app-copyable-text`.

**Mở rộng shared** (mặc định giữ hành vi cũ, kèm spec và story, theo Rule FE 10.3): thêm icon `refresh` vào `app-icon.icons`; `app-copyable-text` cần sao chép một giá trị khác nội dung hiển thị, nên chỉ dùng nó nếu thêm được input `copyValue` (mặc định rỗng = hành vi cũ). Nếu việc đó làm component phức tạp thì khối token tự ghi clipboard qua một service ở `core/integrations/clipboard` (không gọi `navigator.clipboard` trong component).

## 7. Đăng ký (Rule FE 2.6) và đầu mối ngoài FE

1. `tool-mcrs.module.ts`, `tool-mcrs.routes.ts`, route `tool-mcrs/connection` (có `permissionGuard`, `data: {permissions: ['TOOL_READ'], title}`), mặc định redirect `''` → `connection`.
2. `app-feature.module.ts`: thêm `tool-mcrs` nạp lười.
3. `core/i18n/features/tool-mcrs.i18n.json` đủ `vi`/`en`, thêm vào `TRANSLATIONS` của `I18nService`; key dạng `toolMcrs.connection.*`; spec `tool-mcrs.i18n.spec.ts` so bộ key.
4. `app-modules.config.ts`: module `toolMcrs` (`rootRoute: '/tool-mcrs'`, nhóm `Kết nối`, mục `Kết nối` bật; mục `Nhật ký token` `enabled: false`); `menu.config.spec.ts` cập nhật.
5. `permission.service.ts`: thêm quyền `TOOL_READ`, `TOOL_TOKEN_READ`; thêm role `TOOL_VIEWER`, `TOOL_ADMIN` vào `AppRole` và `APP_ROLE_PERMISSIONS` (`TOOL_ADMIN` bao gồm `TOOL_VIEWER`).
6. `environment.ts` và `environment.prod.ts`: thêm `apiUrl.toolMcrsAdminUrl`.
7. Ngoài FE (việc riêng, ghi để không quên): tạo role `TOOL_VIEWER`/`TOOL_ADMIN` (composite) và audience mapper `tool-mcrs` cho client `develop_tool_web` ở `server-install`, đúng Rule Keycloak 2.3; endpoint ở `tool-mcrs` (mục 5).

## 8. Kiểm thử (Rule FE 13)

| File | Kiểm gì |
|---|---|
| `token-client.mapper`, `token-error.mapper`, `connection.vm` | Mọi nhánh trạng thái, `null`/rỗng, đếm ngược ở biên (còn 0 giây, quá hạn), dải tổng khi lẫn `OK`/`ERROR`/`UNKNOWN` |
| `token-clients-api.service` | URL, method, bóc envelope, lỗi đi lên nguyên vẹn, không gửi trùng khi bấm hai lần |
| `connection.store` | Trước/sau mỗi action; Hiện gọi `GET` đúng một lần rồi dùng lại; Ẩn xoá token; Lấy token mới thay token; lỗi giữ token cũ; hết hạn xoá token; rời màn xoá token (giả lập thời gian, không phụ thuộc giờ hệ thống) |
| `tm-token-box`, `tm-token-client-card` | Hiển thị theo input, phát đúng output, mặc định ẩn, nhãn nút theo trạng thái, không render khối token khi thiếu quyền |
| `connection.page` | Ba trạng thái tải/rỗng/lỗi từng vùng; ghép đúng con; gọi đúng action |
| Route, i18n, menu | Path, redirect, guard, `vi`/`en` cùng bộ key, mục `Nhật ký token` ẩn |
| Story | `tm-token-client-card` có ≥ 3 trạng thái (OK, ERROR, UNKNOWN, hết hạn) nên bắt buộc có story |
| E2E (`e2e/tool-mcrs-connection.spec.ts`) | Ở 375px và 1440px: vào màn, Hiện/Ẩn, Lấy token mới, Sao chép, tài khoản `TOOL_VIEWER` không thấy khối token; chọn phần tử theo role và tên hoặc `data-testid` dạng `tm-connection-<vùng>-<phần tử>`; xác nhận token không có trong `localStorage`/`sessionStorage`; không chụp token vào trace |

`npm run test`, `npm run lint`, `npm run typecheck` pass; tắt dev server sau khi chạy.

## 9. Các cách làm đã cân nhắc

| Cách | Ưu / nhược | Kết quả |
|---|---|---|
| A. Feature riêng `tool-mcrs` nạp lười (chọn) | Đúng Rule FE 2.6, tách rạch ròi, mở rộng được khi `tool-mcrs` có thêm màn | **Chọn** |
| B. Đặt màn vào feature `settings` | Ít file hơn, nhưng `settings` không gắn với service này và lẫn quyền | Loại |
| C. Chỉ hiện trạng thái, không hiện token | An toàn nhất | Loại: không đáp ứng yêu cầu của chủ dự án; thay bằng giảm rủi ro ở mục 4.2 |

Cách hiện token cũng có hai hướng: giữ token ở store (chọn, xoá khi Ẩn/rời màn) hay hiện từ response rồi bỏ ngay không giữ. Hướng sau làm Sao chép luôn phải gọi lại API nên bị loại.

## 10. Để người làm quyết

- Nhãn và chữ tiếng Anh cho `en` (người làm viết, chủ dự án rà).
- Biểu tượng menu cho module `toolMcrs`: dùng icon có sẵn (`gear`) cho tới khi có icon riêng.
- Tên key i18n chi tiết và thứ tự cột bảng lỗi (theo mockup).

## 11. Điểm cần chủ dự án xác nhận

1. Chấp nhận hiển thị token đầy đủ với các biện pháp ở 4.2 (quyền `TOOL_TOKEN_READ`, tự ẩn 30 giây, không lưu ở trình duyệt, có kiểm toán). Tôi đề xuất giữ nguyên.
2. Hai role mới `TOOL_VIEWER`/`TOOL_ADMIN` và tiền tố `TOOL_` (Rule Keycloak mục 3.1 yêu cầu tiền tố role theo service).
3. Hợp đồng API ở mục 5 là đề xuất của tôi; nếu BE đổi, mục 5 và `token-clients-api.service` đổi theo.

## 12. Đối chiếu checklist Rule FE mục 16

Cấu trúc (2.2, 2.3, 2.6): đạt, mục 6–7. Component (3): lá không inject store, page cung cấp store: đạt. Tên (4): tiền tố `tm-`, union `TokenClientStatus`, `Record` nhãn: đạt. Dữ liệu và state (9.2): store `private`, `computed`, `takeUntilDestroyed`: đạt. Lỗi: API service không `catchError`, store ghi lỗi, không dữ liệu giả: đạt. Shared: chỉ `app-*`, mở rộng có mặc định cũ, spec và story: đạt, mục 6. Giao diện: token màu, mobile-first, ba trạng thái, i18n `vi`/`en`, `ariaLabel`: đạt, mục 4. Test: bảng mục 8 phủ mọi loại file của bảng 13.1.
