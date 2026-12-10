# Review code marketdata (`services/trade-bot-mcrs`) so với spec, plan P0 và rule BE (2026-12-05)

Phạm vi: `modules/marketdata/{api,application,domain,infrastructure}`, `integrations/binance`, `common/{error,security,config}`, `application.yml`, `pom.xml`, `ArchitectureRulesTest`.
Đối chiếu: `specs/tradebot/trade-bot-mcrs/marketdata.md`, `plans/2026-12-04-tradebot-p0-marketdata.md`, `docs/standards/rules/be-code-structure-rules.md`, `be-keycloak-authorization-rules.md`.
Không sửa code, spec hay plan trong lần review này. Chưa chạy `mvn test` (Bash không có `mvn`).

Hiện trạng: code vẫn là khung (interface, `abstract class`, entity, domain thuần). Chưa có service, controller thật, provider Binance thật. Các mục dưới đây là chỗ khung đã lệch, hoặc chỗ plan cần chỉnh trước khi làm tiếp.

## 1. Lệch MUST (sai spec hoặc rule)

| # | Vị trí | Vấn đề | Cách sửa |
|---|---|---|---|
| C1 | `MarketDataProperties` (`Sync` mặc định), `application.yml` | `maxPagesPerInstrument` mặc định **100**; spec §10.7 bước 1 ghi mặc định **10** (≈ 10 ngày). `gapRepairDays` mặc định **7**; spec §10.7 bước 4 ghi **3 ngày gần nhất** | Đổi về 10 và 3 (hoặc sửa spec nếu đã chủ ý đổi, rồi ghi nhật ký) |
| C2 | `MarketDataProperties` compact constructor | Rule cấm default nằm trong infrastructure; `sync == null ? new Sync(…)` và `tick == null ? …` là default trong code | Bỏ default trong record; để `application.yml` giữ giá trị (hoặc `@DefaultValue` nếu rule cho phép, kiểm lại rule mục cấu hình) |
| C3 | `common/security/Permissions` | Plan Task 1 chốt bộ `READ/OPERATE/ADMIN/SERVICE/SERVICE_OR_ADMIN`; code đang là `CAN_READ/CAN_OPERATE_RUNTIME/CAN_WRITE_CONFIG/CAN_WRITE_DRAFT/CAN_ACCESS_INTERNAL`. Không có hằng nào cho `sync` (SERVICE hoặc ADMIN) và `resync` (chỉ OPERATOR; `CAN_OPERATE_RUNTIME` còn cho ADMIN) | Đổi tên/thêm hằng đúng plan; kiểm `PermissionsTest` theo chuỗi mới |
| C4 | `Permissions.CAN_WRITE_CONFIG` | Còn `'trade_bot_admin'` chữ thường; plan nói role cũ là con của `TRADE_BOT_ADMIN` trong Keycloak nên không cần. Keycloak rule: role có tiền tố, một kiểu viết | Bỏ `trade_bot_admin` sau khi xác nhận mapping Keycloak |
| C5 | `common/error/TradeBotErrorCode` | Chỉ có 3 mã (`CONFIG_KEY_UNSUPPORTED`, `SECRET_*`). Plan Task 1 cần thêm 14 mã (`INSTRUMENT_NOT_FOUND` … `INTERNAL_ERROR`) | Thêm đủ mã và status; test `TradeBotErrorCodeTest` |
| C6 | `domain/type/MarketDataErrorCode` | Enum lỗi thứ hai nằm trong domain, không implement `ErrorCode` của core, trùng nghĩa với `TradeBotErrorCode` và `CommonErrorCode` (`VALIDATION_FAILED`, `FORBIDDEN`, `NOT_FOUND`…). Rule: mã lỗi service nằm ở `<Service>ErrorCode` trong `common/error`, ném exception chuẩn của core | Xoá `MarketDataErrorCode`. Phần `syncState.lastError` lưu `String` (tên mã) hoặc enum nhỏ riêng của domain chỉ gồm mã sync (`EXTERNAL_RATE_LIMITED`, `EXTERNAL_IP_BANNED`, `EXTERNAL_SERVICE_FAILED`, `BACKFILL_FAILED`, `SYNC_TIMEOUT`) |
| C7 | `api/*Controller` | Là `abstract class`, chưa `@RestController`, chưa `@RequestMapping`, chưa `@PreAuthorize`. Rule mục controller bắt buộc cả ba, trả `ApiResponse`/`PageResponse` | Làm ở plan Task 9, nhưng khung hiện tại không test được `ControllerSecurityTest` cho marketdata. Thêm marketdata vào danh sách controller của test 401/403/2xx khi làm |
| C8 | `InstrumentListQuery(…, page, size)`, `InstrumentPageResponse`, `application/query/InstrumentPage` | Tự định nghĩa phân trang. Rule và plan Task 9: `Pageable` của core, trả `ApiResponse<PageResponse<InstrumentResponse>>`; `page` từ 0, `size` mặc định 10, tối đa 100 do core cấu hình; không đặt `one-indexed-parameters` | Bỏ `page/size` khỏi query record, dùng `Pageable`; service trả `Page<Instrument>`; xoá `InstrumentPageResponse` và `InstrumentPage` |
| C9 | `InstrumentQueryService.list(...)` | Bảng verb của rule: danh sách có điều kiện dùng `search…`, không `list…` | Đổi `list` → `search` |
| C10 | `ArchitectureRulesTest` | Thiếu luật: `..modules..application..` không được phụ thuộc `..infrastructure..`/`..api..`; `..integrations..` không phụ thuộc `..application..`/`..api..`/`..infrastructure..`; mọi class tên `*Controller` phải có `@RestController`; không dùng `StringUtils`/`ObjectUtils` Spring (nếu rule 10.x có). Mọi luật dùng `allowEmptyShould(true)`, sẽ không bắt lỗi khi package đổi tên | Thêm các luật trên; bỏ `allowEmptyShould` sau khi có lớp thật |
| C11 | `InstrumentEntity`, `CandleDayEntity`, `CandleLiveEntity` | Không kế thừa `AuditableEntity` của `core-mongo` (rule mục Entity; `ConfigEntity` đã làm). Không có `@Version` cho `instruments` dù spec §7.2 dùng `version`/`rev` để chống ghi đè | Cho `InstrumentEntity` kế thừa `AuditableEntity` (cần `createdBy` cho audit). Với candle: giữ `rev/version` theo spec, ghi rõ trong spec là cố ý không audit nếu muốn |

## 2. Lệch SHOULD

| # | Vị trí | Vấn đề | Cách sửa |
|---|---|---|---|
| N1 | `InstrumentAdminController.resync(...)` trả `void` | Spec trả 202 kèm `InstrumentResponse` hoặc trạng thái; `void` không có envelope `ApiResponse` | Trả `ApiResponse<InstrumentResponse>` với `@ResponseStatus(ACCEPTED)` |
| N2 | `InstrumentAdminController.importCsv(String, InputStream)` | `InputStream` ở tầng api; rule: controller nhận `MultipartFile`, đọc và validate ở api rồi chuyển byte/`InputStream` vào command | Nhận `@RequestParam("file") MultipartFile`; thiếu file → 400 field `file` (MD-050) |
| N3 | `InstrumentSyncResponse.error: MarketDataErrorCode`, `SyncStateResponse.lastError: String` | Hai kiểu khác nhau cho cùng một ý | Theo C6: cùng dùng `String` mã |
| N4 | `InstrumentResponse` phẳng (`feeBps`, `slippageBps`, `ExchangeResponse`, `SyncStateResponse`) | Spec §7.1 nhóm `costs{feeBps,slippageBps}` | Kiểm lại spec §7.1 và test `InstrumentResponseTest`; chọn một dạng, ghi vào spec nếu giữ dạng phẳng |
| N5 | `InstrumentEntity.toDomain()` | `exchange.toDomain()` và `syncState.toDomain()` gây NPE nếu document thiếu field | Test với document cũ/thiếu field; hoặc coi là bất biến và bảo đảm khi ghi |
| N6 | `SyncStateEntity.lastError` kiểu `MarketDataErrorCode` | Mongo lưu tên enum; đổi tên enum hay xoá giá trị sẽ làm đọc lỗi (`IllegalArgumentException`) | Theo C6, lưu `String` |
| N7 | `BinanceArchiveProvider`, `BinanceKlineProvider`, `BinanceLiveCandleStream` | `abstract class` rỗng thay vì lớp `@Component` triển khai port | Làm ở Task 6–10; khi làm, đặt `java.net.http`/Jackson chỉ trong `integrations` (ArchUnit đã chặn) |
| N8 | `ExecutorConfig` (`candleSyncExecutor`, 16 thread, hàng đợi 500) | Hằng số cứng trong code; spec §10.7 ghi 16/500 nhưng rule 8.8 muốn cấu hình | Đưa vào `trade-bot.sync.executor.{threads,queue}` nếu muốn chỉnh theo môi trường; nếu giữ, ghi comment tham chiếu spec |
| N9 | `ClockConfig` (bean `Clock`) | Core `core-client` cũng có bean `Clock` (A4 trong review core); nếu cả hai cùng nạp sẽ trùng tên bean | Chờ sửa A4 ở core, hoặc dùng `@ConditionalOnMissingBean` / bỏ `ClockConfig` nếu core đã cung cấp |

## 3. Đã khớp

- Hướng phụ thuộc api → application → domain ← infrastructure: không có import ngược trong các file đã đọc; domain không import Spring/Mongo.
- Port của domain (`MarketDataProvider`, `CandleArchiveSource`, `LiveCandleStream`) nằm ở `domain/model/exchange|live`, `integrations/binance` implement; module không import `integrations` (ArchUnit có luật).
- `BinanceProperties` dùng prefix `trade-bot.binance`; `application.yml` khối `trade-bot:` đúng prefix đã chốt; URL Binance không có default (rule không default hạ tầng).
- Request: `InstrumentCreateRequest` (`source`/`symbol`/`active` bắt buộc), `CandleSyncRequest`, `InstrumentUpdateRequest` có `toCommand()`; Response có `from(...)`. Đúng quyết định 2026-12-05.
- `SyncState.withSynced` đặt `lastError=null`; `withError` ghi `lastError`/`lastErrorDetail`/`lastSyncAt` (quyết định D4).
- Chính sách lỗi sync: `SyncFailurePolicy` + `SyncFailureSignal` tách khỏi service, ngưỡng `maxFailRatio=0.2` đúng spec §10.3.
- Collection và index: `instruments` (`source_active`, `sync_status`), `candles_m15` (`instrument_day`), `candles_live`; id bucket theo ngày.
- `pom.xml`: parent `develop-tool-core-parent` 1.0.0, `core-starter`, `core-mongo`, archunit, test-jar của core-starter; không có thư viện bên thứ ba ngoài dự kiến (caffeine, websocket).
- Pageable trong `application.yml` (`default-size 10`, `max-size 100`) đúng rule; không có `one-indexed-parameters`.

## 4. Lệch giữa plan và spec (cần chốt, không phải lỗi code)

| # | Vấn đề | Đề xuất |
|---|---|---|
| P1 | Plan Task 1 `READ = hasAnyRole('TRADE_BOT_VIEWER','TRADE_BOT_AI')`; spec và MD-035 cho `/live` thêm OPERATOR và ADMIN. Nếu Keycloak không đặt OPERATOR/ADMIN là composite chứa VIEWER thì hai role này bị 403 | Hoặc sửa `READ` thêm OPERATOR, ADMIN, hoặc ghi trong plan rằng Keycloak đặt composite (và Task Keycloak provisioning phải tạo) |
| P2 | Plan Task 1 ghi `EXTERNAL_RATE_LIMITED`/`EXTERNAL_IP_BANNED` 503 còn spec §10.3 nói 503 `TRADE_BOT_DEPENDENCY_UNAVAILABLE` cho cả request | Đã thống nhất ở T02 (MD-020); ghi rõ trong plan: mã 503 của request là `TRADE_BOT_DEPENDENCY_UNAVAILABLE`, mã per-coin là `lastError` |
| P3 | Plan Task 11 (`exchangeInfo` thiếu symbol thì giữ `READY`) trái với spec §7.1 ("không còn trong exchangeInfo → `NOT_LISTED`") | Plan đã ghi là quyết định riêng; đưa quyết định này vào spec §7.1 để hết lệch |

## 5. Chưa kiểm được

- Hành vi thật: chưa có service/controller nên chưa chạy được test E2E T02.
- Kết quả `mvn test` của 13 test marketdata hiện có (chưa chạy; Bash không có `mvn`). Chạy bằng PowerShell trước khi dựa vào.
- Nội dung chi tiết `CandleDayEntity`, `CandleLiveEntity`, `InstrumentRepositoryImpl`, `Resampler`, `GapDetector`, `SeriesCache` chỉ đọc phần khai báo.

## 6. Ưu tiên chốt theo rule (2026-12-05)

Thứ tự theo mức độ rule: bảo mật và hợp đồng lỗi trước, kiến trúc và API sau, cấu hình và tiện ích cuối.

| Ưu tiên | Mục | Căn cứ rule | Khi nào |
|---|---|---|---|
| P0 | C3, C4 (Permissions, role) | Keycloak rule: role có tiền tố, một kiểu viết, đúng quyền mỗi endpoint (resync chỉ OPERATOR, sync SERVICE/ADMIN) | Task 1, trước mọi controller |
| P0 | C5, C6 (mã lỗi, bỏ `MarketDataErrorCode`) | Lỗi dùng exception chuẩn của core + `TradeBotErrorCode` | Task 1 |
| P0 | C10 (ArchUnit) | Rule kiến trúc phải có test chặn, bỏ `allowEmptyShould` khi có lớp thật | Task 1 |
| P1 | C7, C8, C9, N1, N2 (controller, phân trang, verb, envelope, multipart) | Controller `@RestController` + `@PreAuthorize`, `Pageable`/`PageResponse` của core, bảng verb | Task 9 |
| P1 | C11 (`AuditableEntity`) | Rule Entity | Task 2 |
| P2 | C1, C2 (default cấu hình) | Không default hạ tầng trong code; giá trị theo spec (10 trang, 3 ngày) | Task 1–2, nhỏ |
| P2 | N3–N9 | Nhất quán kiểu, an toàn đọc dữ liệu, cấu hình executor, bean `Clock` | Kèm task sở hữu code |
| Chốt tài liệu | P1–P3 (plan/spec) | Plan và spec phải khớp trước khi code theo | Trước Task 1 |

Ghi chú: C1 là sai spec nhưng ảnh hưởng thấp (chỉ giá trị mặc định), nên xếp P2 dù ở nhóm "lệch MUST".

## Nhật ký sửa tài liệu

Không có sửa spec/plan/test trong lần review này.

## 7. Review lại sau khi sửa (2026-12-05)

`mvnw -o test`: 68 test, 0 lỗi, 0 fail, 0 skip (26 file báo cáo surefire).

Đã xử lý tại thời điểm 2026-12-05: C1 (10 trang, 3 ngày), C2 (không còn default trong record; `executor` đưa vào `trade-bot.sync.executor`, N8), C3, C4, C5, C6 (`MarketDataErrorCode` đã xoá, `lastError` là `String`, N3 và N6), C7 phần annotation (`@RestController`, `@RequestMapping`, `@PreAuthorize`), C8 (`Pageable` và `PageResponse`), C9 (`search`), C10 (thêm luật application, integrations, controller, StringUtils), C11 (lúc đó `InstrumentEntity` kế thừa `AuditableEntity`, có `@Version`; `CandleDayEntity` có `@Version`), N1, N2 (`MultipartFile`, field `file`).

**Đính chính C11 (2026-12-06):** sau khi `_id` của instrument được giữ ở BSON string, `InstrumentEntity` không còn kế thừa `AuditableEntity`; xem C11 trong [review tổng hợp mới](REVIEW-corelib-p0-vs-spec-rule-2026-12-06.md). Phương án đã chốt là tách `AuditFields` không chứa ID.

Còn lại:

| # | Vấn đề | Mức |
|---|---|---|
| R1 | `Permissions.READ` chỉ có VIEWER và AI. Spec/MD-035 cho `/live` và `/instruments` thêm OPERATOR, ADMIN. Chưa chốt P1: sửa `READ` hoặc ghi composite Keycloak vào plan và provisioning | MUST (chờ quyết định) |
| R2 | `InstrumentAdminController.resync(@RequestParam LocalDate from)` thiếu `@DateTimeFormat(iso = DATE)`; không có cấu hình `spring.mvc.format.date=iso` thì `2024-01-01` có thể bị 400 sai. Thiếu hoặc sai `from` phải trả 400 field `from` (MD-047), cần test | SHOULD |
| R3 | Controller vẫn `abstract` (khung), chưa có test 401/403/2xx cho marketdata; `ControllerSecurityTest` mới chỉ có secret và config | Chờ Task 9 |
| R4 | `ClockConfig` có thể trùng bean `Clock` với core-client (A4 của review core) | SHOULD |
| R5 | `CandleLiveEntity` không có audit/version; chấp nhận được nếu spec không yêu cầu, nên ghi rõ trong spec | NIT |
| R6 | Plan/spec: P2, P3 chưa thấy sửa (git status chưa đổi) | Tài liệu |

## 8. Review toàn bộ code marketdata lần 2 (2026-12-05)

Phạm vi: toàn bộ `domain`, `infrastructure/persistence`, `api/request|response`, `common/config`, đối chiếu spec §7.1, §7.2, §10.2, §10.7, §10.10, §10.11 và rule BE. Hiện chưa có lớp `@Service`/`@Component` nào (application và integrations vẫn là interface/abstract), nên chưa kiểm được nghiệp vụ của service. Không có file nào đổi sau mục 7.

Đã khớp thêm: `InstrumentResponse.costs{feeBps,slippageBps}` (spec §7.1), `_id` nghiệp vụ `<source>:<symbol>` qua `@MongoId(STRING)`, `InstrumentEntity` có audit + `@Version`, `candles_m15` đúng schema (`i,d,o,h,l,c,v,qv,n,rev,src,gapsConfirmed,version`, `_id` `id|yyyy-MM-dd`), `n` tính lại từ số phần tử (idempotent), `rev` chỉ tăng khi `changed>0`, ngày ARCHIVE đủ 96 nến không bị nguồn khác ghi đè trừ `OVERWRITE`, `gapsConfirmed` chỉ nhận vị trí đang trống và tự bỏ khi có nến, `withSynced` đặt `lastError=null`, `withError` ghi `lastSyncAt`, `lastError` là chuỗi, phí mặc định 5/2.

### Lệch MUST

| # | Vị trí | Vấn đề | Cách sửa |
|---|---|---|---|
| M1 | `InstrumentRepositoryImpl.updateSyncProgress` | `$set exchange/syncState` không tăng `version` và không cập nhật `updatedAt`. Admin PATCH đọc entity (version 3), runner ghi `syncState` (version vẫn 3), admin lưu lại cả document: `save` vẫn thành công và ghi đè tiến độ sync (mất update). Spec §7.1 yêu cầu optimistic lock | Thêm `.inc("version", 1)` và `.set("updatedAt", now)`, hoặc để PATCH chỉ cập nhật đúng field; thêm test hai luồng ghi |
| M2 | `InstrumentRepositoryCustom.search(filter): List` | Không phân trang, trong khi `InstrumentQueryService.search(criteria, pageable): Page` và rule yêu cầu `Pageable`, sort mặc định `createdAt DESC` + tie-breaker `id`, sort theo field không tồn tại trả 400. Hiện sort cứng theo `_id`, tải cả bảng | Đổi thành `Page<InstrumentEntity> search(InstrumentFilter, Pageable)`; dùng `MongoFilterUtils.allOf` và `withoutPaging` để đếm |
| M3 | `Instrument.withActive` | Dùng `lastClosedOpenTime == null` để quyết định `NEW`. Plan Task 8 và spec 10.2: false→true chuyển `NEW` khi `status ∉ {READY, BACKFILLING}`. Hệ quả sai: coin `BACKFILLING` chưa có `lastClosedOpenTime` bị đặt `NEW` giữa chừng (mất trạng thái tải); coin `ERROR`/`DELISTED` đã có lịch sử không được thử lại | Dùng điều kiện theo `status`; thêm test cho BACKFILLING, ERROR, READY, DELISTED |
| M4 | `InstrumentId` | Symbol không kiểm ký tự. `BTC:USDT` làm `parse(value)` ném lỗi (2 dấu `:`), `A|B` phá id `candles_m15` (`id|ngày`). Spec chỉ nói chống rỗng nhưng id là khoá hệ thống | Giới hạn `[A-Z0-9_]{1,20}` (sau `normalizeCode`) trong `InstrumentId`; thêm test; lỗi trả 400 field `symbol` |
| M5 | `InstrumentUpdateRequest` | Không có ràng buộc: `feeBps`/`slippageBps` âm hoặc > 1000 làm `TradingCosts` ném `ValidationException` không kèm field; `tags` null phần tử, rỗng, quá dài không bị chặn. Spec §10.2 nói "thiếu hoặc sai trả 400 `COMMON_400`, `field` là tên trường" | `@Min(0) @Max(1000)` cho hai phí, `@Size`/`@NotBlank` cho từng tag; PATCH body rỗng (không field nào) nên 400 |

### Lệch SHOULD

| # | Vị trí | Vấn đề | Cách sửa |
|---|---|---|---|
| S1 | `CandleValidator.isValid` | Giá `Infinity` vẫn qua (`> 0` đúng); chỉ trả boolean, không nêu lý do, nên API/CSV không đặt được `row[N]` hay mã/ngày lỗi (spec §10.10: "báo rõ mã nào, ngày nào"). Chưa có kiểm nến nhảy > 50% (cảnh báo) và tỷ lệ thiếu > 0,5% (không tính `gapsConfirmed`) | Thêm `Double.isFinite`; trả `Optional<Violation>`; bổ sung hai kiểm tra series ở task validator |
| S2 | `DayBucket.merge` | Hai nến cùng slot trong một danh sách đầu vào: lần hai tính `changed++` và tăng `rev` dù là một lần ghi. Không kiểm nến hợp lệ (phụ thuộc người gọi) | Gộp theo slot trước khi ghi (hoặc từ chối trùng), và ghi rõ service phải gọi `CandleValidator` trước |
| S3 | `ExchangeInfo.isDelistedAt` | `!status.isTradable()` coi cả `NOT_LISTED` và `PENDING_TRADING` là delisted. Coin `NOT_LISTED` (chỉ có kho file) và coin chờ lên sàn bị chuyển `DELISTED` nếu refresher gọi hàm này | Chỉ `SETTLING`/`CLOSE`/`OTHER` hoặc quá `deliveryDate`; test cho `NOT_LISTED`, `PENDING_TRADING` |
| S4 | `ExecutorConfig.candleSyncExecutor` | Hàng đợi đầy sẽ ném `TaskRejectedException` (AbortPolicy) → 500 `INTERNAL_ERROR`; spec 10.3 nói lỗi hạ tầng là 503. Chưa `setWaitForTasksToCompleteOnShutdown` | Bắt `TaskRejectedException` → `TRADE_BOT_DEPENDENCY_UNAVAILABLE` 503; bật chờ khi shutdown |
| S5 | `CandleSyncRequest.toCommand` | `InstrumentId.parse` ném lỗi không có field `instruments`; chưa kiểm id khác `source` (`INSTRUMENT_SOURCE_MISMATCH` nằm ở service); `instruments: []` chưa có quy ước (tất cả hay không) | Gắn field `instruments[i]` cho lỗi parse; chốt `[]` trong spec §10.3; kiểm ở service và test MD-sync |
| S6 | `InstrumentAdminController.resync` | `LocalDate from` vẫn thiếu `@DateTimeFormat(iso = DATE)` (R2) | Thêm; test thiếu/sai/tương lai → 400 field `from` |
| S7 | `InstrumentEntity.toDomain` | Document thiếu `exchange`/`syncState` được thay bằng giá trị mặc định im lặng (`NOT_LISTED`, `NEW`) thay vì lỗi; che dữ liệu hỏng | Ghi log cảnh báo hoặc ném lỗi dữ liệu; test document thiếu field |
| S8 | `CandleDayEntity.toDomain` | `o.get(index)` NPE nếu mảng ngắn hoặc `o` null (document bị sửa tay) | Kiểm độ dài 96 khi đọc, lỗi rõ ràng |
| S9 | `SyncState.Backfill` | Ném `IllegalArgumentException` (không phải exception của core) khi `monthsDone > monthsTotal`; đọc DB sai dữ liệu → 500 không mã | Dùng exception core hoặc coi là lỗi dữ liệu có mã |

### Còn mở từ mục 7

R1 (`READ` thiếu OPERATOR/ADMIN, chờ quyết định), R3 (controller còn abstract, chưa có test 401/403/2xx), R4 (bean `Clock`), R6 (plan/spec P2, P3).

### Chưa kiểm được (chưa có code)

Toàn bộ nghiệp vụ trong service: tạo/PATCH/resync/import, `sync`, backfill, WS lease, audit `INSTRUMENT_RESYNC`, ngưỡng 20%, kiểm `GapDetector`/`Resampler` (H1=0, H4=1, D1=6), `candles_live` §10.14, các provider Binance. Test hiện có (14 file marketdata, 68 test cả repo pass) mới phủ DTO, `InstrumentId`, `Instrument`, `CandleSlot`, `DayBucket`, `Timeframe`, `CandleOrigin`, mapping entity; chưa có test cho `SyncState`, `ExchangeInfo`, `TradingCosts`, `InstrumentRepositoryImpl`, `ExecutorConfig`.

Ngoài phạm vi code: `D:\Code\.codex-live-secret-code` đang untracked trong repo. Tên file gợi ý chứa bí mật; không commit, nên thêm vào `.gitignore` hoặc xoá.

### Ưu tiên

1. M1, M3, M4, M5, M2 (sai nghiệp vụ hoặc mất dữ liệu), cùng R1.
2. S3, S4, S5, S6 trước khi làm service.
3. S1, S2, S7–S9 cùng task sở hữu.

## 9. Review riêng khung skeleton (2026-12-05)

Phạm vi: chỉ hợp đồng và cấu trúc (interface, port, command/response, controller, cấu hình, ArchUnit), không xét logic nghiệp vụ. Đối chiếu spec §10.2–10.4 và rule BE §2.2–2.3, §9.

Ổn: hướng phụ thuộc và ArchUnit; port nằm ở `domain.model.exchange|live` đúng §10.4 (`MarketDataProvider`, `CandleQuery`, `ExchangeSymbol` khớp nguyên văn); `BinanceProperties` fail-fast, không default URL; env `BINANCE_*` có trong `.env.example` và `cicd/k8s/config.env`; core `GlobalExceptionHandler` đã xử lý `ConstraintViolation`, thiếu param/part, type mismatch, body không đọc được, quá dung lượng upload; controller có `@RestController`, route và `@PreAuthorize`; entity và index đúng spec.

| # | Vấn đề trong khung | Hậu quả | Cách sửa |
|---|---|---|---|
| K1 | **Không có chỗ cho parser CSV nạp tay.** `ArchiveCsvParser` nằm trong `integrations` (module không được import) và trả `ArchiveContent(rejectedRows, daysWithRejectedRows)`: kiểu "bỏ dòng lỗi, đếm". `import-csv` (spec §10.2, MD-046/050) cần ngược lại: ISO hoặc epoch, lỗi theo `row[N]`, trùng slot, atomic, `CSV_INVALID`. Hai hành vi khác nhau nhưng khung chỉ có một hợp đồng | Service import không gọi được parser; không biểu diễn được `row[N]` | Tách hai thứ. Parser nạp tay là code thuần `java.io` đặt ở `application` hoặc `domain.<nhóm>` (trả danh sách nến hoặc ném `ValidationException` kèm field); parser kho Binance giữ trong `integrations` và trả nến cùng thống kê dòng bị bỏ |
| K2 | `CandleSyncCommandService.resync(...)` trả `void` trong khi controller trả `ApiResponse<InstrumentResponse>` (202) | Controller không có dữ liệu để trả | Trả `Instrument` |
| K3 | Service ở `application` là `interface` không có implementation. Rule §2.2: `application` là `@Service` use case (lớp), `domain.<nhóm>` là logic thuần; module secret/tradingconfig cùng service dùng lớp thật | Mỗi interface thêm một lớp `…Impl` không cần thiết; lệch với hai module còn lại | Đổi thành lớp `@Service` ngay trong khung (thân ném `UnsupportedOperationException` hoặc để task sau), giữ interface chỉ cho port |
| K4 | `GapDetector`, `Resampler`, `SyncFailurePolicy` là interface ở `domain` dù là hàm thuần (không I/O). Rule: logic thuần nằm ở `domain.<nhóm>` dạng lớp; interface trong domain chỉ cho hệ thống ngoài | Phần cài đặt sẽ bị đẩy sang infrastructure/application, mất ý nghĩa domain thuần | Đổi thành `final class` với phương thức tĩnh hoặc lớp không trạng thái trong `domain.series|sync`. `SeriesCache` giữ interface (port, cài bằng Caffeine ở infrastructure) |
| K5 | `BinanceArchiveProvider`, `BinanceKlineProvider`, `BinanceLiveCandleStream` là `abstract class` rỗng; 3 controller là `abstract class` có `@RestController`. Spring bỏ qua lớp abstract nên app chạy nhưng không có endpoint; `ControllerSecurityTest` không phủ marketdata; task sau phải viết lại lớp con hoặc sửa chữ ký | Không test được 401/403 ở khung; dễ lệch chữ ký giữa abstract và bản cài thật | Làm controller thành lớp cụ thể gọi service (thân tối thiểu), thêm test 401/403/2xx ngay; adapter Binance đổi thành lớp `@Component` ném `UnsupportedOperationException` hoặc xoá đến khi làm |
| K6 | `CandleImportCommand(InputStream file)`: ai đóng stream chưa rõ; command mang tài nguyên I/O | Rò handle khi lỗi | Đọc `MultipartFile` ở controller rồi truyền `byte[]` hoặc để service đọc và dùng try-with-resources, ghi vào Javadoc |
| K7 | `TradeBotErrorCode` trộn hai kiểu mã: `TRADE_BOT_4001`… và `INSTRUMENT_NOT_FOUND`… | Client và test phải đoán kiểu; spec và test MD dùng tên chữ | Chốt một kiểu (spec dùng tên chữ) và đổi `CONFIG_KEY_UNSUPPORTED`, `SECRET_*` kèm test/doc liên quan, hoặc ghi lý do giữ |
| K8 | `Permissions.READ` thiếu OPERATOR và ADMIN (R1, chờ quyết định) | OPERATOR, ADMIN gọi `/v1/instruments` bị 403 | Chốt R1 |
| K9 | `InstrumentAdminController` đặt `@PreAuthorize(OPERATE)` ở lớp, method ghi đè `ADMIN` bằng `@PreAuthorize` | Quên annotation ở method mới sẽ mở quyền OPERATOR | Bỏ annotation cấp lớp, ghi rõ ở từng method (mỗi endpoint một quyền) |
| K10 | `ClockConfig` (R4) và `resync(@RequestParam LocalDate from)` thiếu `@DateTimeFormat` (R2/S6) | Trùng bean tiềm ẩn; `from` sai định dạng ISO | Như mục 7, 8 |

M1–M5 (mục 8) vẫn áp dụng cho phần đã có code (repository `$set` không tăng version, `search` không phân trang, `withActive`, ký tự symbol, ràng buộc PATCH): M1, M2 và M4 là lỗi hợp đồng của khung nên nên sửa trước khi viết service.

Ưu tiên cho khung: K1, K2, K3, K4, K5 (đổi chữ ký, rẻ khi chưa có code dùng), rồi K7–K9, sau đó K6, K10.

## 10. Review diff code P0 (2026-12-06)

Phạm vi: toàn bộ code marketdata, `integrations/binance`, `common/{audit,task,config}`, `modules/signal`, `application.yml`, `ArchitectureRulesTest`; đối chiếu spec §7, §10.2–10.14, plan P0 Task 1–12 và rule BE. `mvnw -o test`: BUILD SUCCESS, 257 test, 0 lỗi, 7 bị bỏ qua (`MarketDataE2ETest` cần Mongo riêng; `BinanceKlineProviderLiveTest` cần `BINANCE_LIVE_TEST=true`). Tại thời điểm review lúc 03:06, E2E chưa được chạy; test chạy riêng lúc 03:20 đã pass như ghi ở mục 1 của review tổng hợp mới.

Đã xử lý từ mục 7–9: M1 (`$inc version` + `updatedAt`), M2 (`Page` + sort an toàn), M3 (`withActive` theo status), M4 (symbol `[A-Z0-9_]{1,20}`), M5 (ràng buộc PATCH), K1–K10 (service là lớp, parser CSV tách, `resync` trả `Instrument`, mã lỗi cùng kiểu tên chữ, `READ` đúng vì spec chốt VIEWER ⊂ OPERATOR ⊂ ADMIN trong Keycloak), S1–S3, S4 (có handler và `waitForTasksToComplete`), `from` resync parse thủ công trả 400 field `from`, ArchUnit đủ luật.

### Lệch MUST

| # | Vị trí | Vấn đề | Cách sửa |
|---|---|---|---|
| A1 | `SeriesQualityChecker` | Ngưỡng 0,5% tính **theo từng ngày** (`dailySlots`). Một nến thiếu trong ngày = 1/96 ≈ 1,04% > 0,5% nên khoá backtest. Spec §10.10: tỷ lệ thiếu (không tính `gapsConfirmed`) vượt 0,5% **trong khoảng thời gian** được kiểm | Tính tỷ lệ trên toàn khoảng kiểm; vẫn báo ngày thiếu trong detail; test: 1 nến thiếu trong 5 năm → không chặn, 0,6% → chặn |
| A2 | `InstrumentRepositoryImpl.updateSyncProgress`, `updateBackfillState` | Ghi **cả `syncState`** từ ảnh chụp cũ. (a) `ExchangeInfoRefresher` ghi lại toàn bộ `syncState` của mọi coin active ở mỗi lần sync, đè tiến độ/lease backfill đang chạy; (b) sync READY đang chạy mà admin vừa `resync` (status `BACKFILLING`) thì kết thúc ghi `READY`, mất resync; (c) WS ghi `lastClosedOpenTime` rồi sync/backfill ghi giá trị cũ hơn, trái "chỉ tăng, không giảm" (§10.14); (d) `updateBackfillState` kiểm lease nhưng không kiểm status nên ghi đè `DELISTED` thành `READY` | Cập nhật theo field: refresher chỉ `$set exchange.*` và `syncState.status` có điều kiện (`status` hiện tại); sync chỉ `$set lastSyncAt, lastError` và `$max lastClosedOpenTime`; backfill kèm điều kiện `syncState.status = BACKFILLING`; test hai luồng ghi |
| A3 | `ExchangeInfoRefresher` + `BackfillRunner.claim` | Coin `NEW`/`BACKFILLING` mà exchangeInfo báo `SETTLING/CLOSE` bị đổi `DELISTED` ngay; runner chỉ nhận `NEW/BACKFILLING` nên **không bao giờ tải lịch sử**, còn `syncDelistedTail` chỉ chạy tối đa `maxPages` (≈ 10 ngày). Spec §10.5: "Tải nốt phần còn thiếu đến thời điểm gỡ rồi dừng hẳn" | Chỉ chuyển `DELISTED` khi coin đã `READY` (hoặc để backfill nhận cả `DELISTED` chưa tải xong, dừng ở `deliveryDate`); test coin NEW có `deliveryDate` đã qua |

### Lệch SHOULD

| # | Vị trí | Vấn đề | Cách sửa |
|---|---|---|---|
| B1 | `CandleImportCommandService` | Không kiểm instrument tồn tại (id lạ vẫn ghi bucket mồ côi, trả 200), không ghi audit, ghi `OVERWRITE` nên đè cả ngày `ARCHIVE` đủ 96 nến mà spec §10.8 bảo vệ; `quoteVolume = close × volume` là số bịa. Spec chưa nói các điểm này | Trả 404 `INSTRUMENT_NOT_FOUND`; chốt `OVERWRITE` hay `NORMAL` trong spec §10.2; ghi audit `CANDLE_IMPORT`; ghi rõ cách tính `qv` trong spec |
| B2 | `ExecutorConfig` (3 executor) | Handler từ chối ném `ValidationException` với mã 503: sai loại exception (ValidationException là lỗi đầu vào), mã HTTP phụ thuộc handler core | Đổi thành `ExternalServiceException(TRADE_BOT_DEPENDENCY_UNAVAILABLE)`; test hàng đợi đầy → 503 |
| B3 | `BackfillProcessor.repairDay` | Gọi API `limit=1000` (weight 5) rồi chỉ giữ 1 ngày; spec §10.6 "mỗi lần gọi lấy 1000 nến" cho cả đoạn đuôi. Nhiều ngày bị bỏ dòng CSV hoặc coin `NOT_LISTED` thiếu tháng sẽ tốn weight gấp 5–10 lần | Gộp các ngày liền nhau thành một chuỗi trang 1000, hoặc dùng `limit=96` (weight 1) cho từng ngày |
| B4 | `BinanceHttpConfig` / `BinanceKlineProvider` / `BinanceArchiveProvider` | `BinanceKlineProvider` chưa có timeout từng request (chỉ connect timeout 5 s). `BinanceArchiveProvider.sendOnce` đã đặt timeout 30 s cho cả listing và tải file, nhưng hardcode trong `LIST_REQUEST_TIMEOUT` thay vì cấu hình | Kline đặt timeout 10 s, archive 120 s; đọc cả hai từ `BinanceProperties` |
| B5 | `LiveCandleCommandService` / `BinanceLiveCandleSupport` | `@Scheduled(fixedDelayString = "${trade-bot.binance.ws.flush-interval:5s}")` có default trong code. YAML mặc định URL `/market/ws`, còn spec đã cập nhật sang `/market/stream`; client dùng JSON `SUBSCRIBE` và combined payload nên code rewrite đang sai mode/path. URL REST/kho không default | Bỏ default trong annotation, chuyển interval thành property có validate; bỏ rewrite URL và dùng `wss://fstream.binance.com/market/stream` từ cấu hình |
| B6 | `CandleCsvParser` (`application`) | ~170 dòng thuật toán parse; rule bảng §2.2: `application` không chứa thuật toán dài, logic thuần ở `domain.<nhóm>` | Chuyển sang `domain.csv` hoặc tương đương, giữ `@Service` chỉ điều phối |
| B7 | `PipelineTickCommandService` | Chạy sync trên thread của `pipelineTickExecutor` nên log mất `traceId`/`userId` của request; tick và sync đều dùng executor, deadline 90 s rồi mới tới 60 s của sync | Copy MDC khi submit (decorator), ghi trong Javadoc quan hệ deadline |
| B8 | `Resampler` | Khung lớn không có M15 nào thì **bị bỏ** thay vì trả `incomplete`; rule engine thấy lỗ hổng chuỗi, không thấy `DATA_GAP` (§10.11) | Trả bar rỗng đánh dấu `incomplete` hoặc nêu rõ hợp đồng "khung trống nằm ngoài chuỗi" trong spec và test |
| B9 | `GapDetector` | Ngày chứa `historyStart` luôn có `count + gaps < 96` (các slot trước `historyStart` không bao giờ lấp), nên bị dò lại bằng API ở **mọi** lần sync trong 3 ngày đầu của coin | Trừ số slot trước `historyStart` khi so với 96 |
| B10 | `BinanceKlineProvider.parseCandles` | Một nến sai giá trị làm cả phản hồi `EXTERNAL_SERVICE_FAILED`: coin kẹt lỗi cho tới khi Binance sửa. Kho file thì bỏ dòng sai và tải lại bằng API | Loại nến sai, ghi cảnh báo, để `GapDetector`/`confirmGaps` xử lý |
| B11 | `CandleSyncCommandService`, `MarketDataMetrics` | Dùng `Metrics.timer(...)`/`Metrics.counter(...)` tĩnh song song với bean `MarketDataMetrics`; `tradebot_instrument_sync_error` gắn tag `instrument` (cardinality tăng theo số coin) | Gom về `MarketDataMetrics`, bỏ tag `instrument` hoặc giới hạn |
| B12 | `InstrumentCommandService.create` | Nhánh `!exchangeSymbol.perpetual()` không bao giờ chạy vì provider đã lọc `PERPETUAL`+`USDT`; symbol hợp đồng giao ngay hạn như `BTCUSDT_250328` đi vào nhánh kho file và có thể thành `NOT_LISTED` | Từ chối rõ ràng (400 `SYMBOL_NOT_FOUND`) khi symbol không phải perpetual USDT, bỏ nhánh chết |

### Đã khớp (xác nhận trên code)

`TradeBotErrorCode` đủ mã plan; `Permissions` đúng bộ plan; `resync` OPERATOR, `create/update/import` ADMIN, `sync` SERVICE_OR_ADMIN, `tick` SERVICE; thứ tự lỗi resync (400 → 404 → 409), clamp `historyStart`, audit `INSTRUMENT_CREATE/UPDATE/RESYNC`; `instruments: []` → 400, id lạ → 404, source lệch → 400 `INSTRUMENT_SOURCE_MISMATCH`; ngưỡng 20% chỉ tính coin READY, 418/429 và lỗi Mongo → 503 `TRADE_BOT_DEPENDENCY_UNAVAILABLE`; `lastError`/`lastSyncAt` ghi khi lỗi và `null` khi thành công; ghi nến optimistic lock 3 lần → 409 `CANDLE_WRITE_CONFLICT`, ngày ARCHIVE đủ 96 nến được bảo vệ, `gapsConfirmed`; weight `klines` 1/2/5, báo lỗi ngay khi hết weight, tạm dừng 80%, `Retry-After`, retry 0,5 s/1 s/2 s; kiểm checksum SHA-256 thử lại tối đa 3 lần; lease WS 30 s/10 s, nhả lease khi tắt, lệnh SUBSCRIBE/UNSUBSCRIBE theo status; `ids` rỗng → 400 field `ids`, id lạ → 404; nối lại WS 1→60 s, xoay kết nối trước 24 h; H1=0, H4=1, D1=6 trong `Resampler`; ArchUnit đủ luật (`allowEmptyShould` đã bỏ).

### Ưu tiên

1. A1, A2, A3 (sai nghiệp vụ hoặc mất dữ liệu).
2. B1, B2, B4 (an toàn vận hành), B5, B9.
3. B3, B6–B8, B10–B12.

## 11. Rà từng dòng (2026-12-06, bổ sung mục 10)

### Phạm vi đã đọc

**Đọc toàn bộ từng dòng (main):** `common/{security,error,config,task,audit}`, toàn bộ `modules/marketdata` (api, application, application/live, domain, infrastructure: persistence, cache, config gồm `MarketDataMetrics`, `LiveStreamMetrics`, `LiveStreamHealthIndicator`, `MarketDataProperties`), `modules/signal` (tick), toàn bộ `integrations/binance`, `application.yml`.

**Chỉ xem cấu trúc / kích thước, chưa đọc từng dòng:** các file test (mới chỉ đọc `ArchitectureRulesTest`, `ControllerSecurityTest`, và chạy `mvn test`: 257 test pass, 7 skipped; E2E bị skip trong lần chạy này vì không có Docker), diff các module ngoài marketdata (`secret`, `tradingconfig`). E2E được chạy riêng lúc 03:20 bằng Mongo E2E riêng; có 1 test pass. Test mock `JwtDecoder` và dùng WireMock cho Binance, nên không kiểm Keycloak hoặc Binance thật.

**Còn chưa làm:** kiểm tra realm Keycloak đã provision composite `VIEWER ⊂ OPERATOR ⊂ ADMIN`.

### Phát hiện mới

| # | Vị trí | Vấn đề | Mức |
|---|---|---|---|
| W1 | `BinanceLiveCandleSupport.webSocketUri` | Đã đối chiếu [Connect](https://developers.binance.com/en/docs/products/derivatives-trading-usds-futures/websocket-market-streams/Connect) và [Live Subscribe](https://developers.binance.com/en/docs/products/derivatives-trading-usds-futures/websocket-market-streams/Live-Subscribing-Unsubscribing-to-streams): routed Market endpoint là `/market`; client gửi JSON `SUBSCRIBE` và cần combined payload nên dùng `wss://fstream.binance.com/market/stream`. Code vẫn rewrite URL sang `/market/ws`, làm lệch mode/path. Spec đã cập nhật sang `/market/stream`; bỏ rewrite và dùng URL config nguyên trạng | SHOULD |
| W10 | `BinanceLiveCandleStream` | Không có watchdog cho kết nối half-open (TCP còn nhưng không có message). Chỉ có ngưỡng stale 15 s ở tầng đọc, stream không tự reconnect | SHOULD |
| Ar9 | `ArchiveCsvParser` / `BinanceArchiveProvider` | `open_time` trùng trong file CSV làm hỏng cả phase backfill của coin thay vì bỏ qua dòng trùng | SHOULD |
| Ar13 | `BinanceArchiveProvider.normalizeSymbol` | Từ chối `_` trong khi `InstrumentId` chấp nhận (`BTCUSDT_250328`), nên symbol hợp đồng hạn gây 500. Mở rộng B12: chặn từ lúc tạo instrument | SHOULD |

### Đã đọc và không thấy lệch

`CandleDayRepositoryImpl` (insert-if-absent bắt `DuplicateKeyException`, update theo version, `version` null được coi là 0), `CandleLiveRepositoryImpl.bulkUpsert` (UNORDERED), `ExchangeEntity`, `CandleDaySnapshot`, `CandleDayCounts`, các response record (hand-written `from`), `MarketDataProperties` (validate trong constructor), `LiveStreamHealthIndicator`, `LiveStreamMetrics`, `MarketDataMetrics` (gauge nằm trong bean, cập nhật 30 s, giữ giá trị cũ khi lỗi), `AuditLogEntity`, `LeaseDocument`, `MarketDataProviderMetrics`.

Ghi chú nhỏ (không tính lệch): `MarketDataMetrics.refreshInstrumentMetrics` gọi `findAll()` mỗi 30 s, chấp nhận được với số coin hiện tại nhưng nên chuyển sang aggregate khi số instrument lớn; `PipelineTickResponse.scan` kiểu `Object` là chỗ giữ cho P1.

### Ưu tiên (không đổi)

A1–A3 trước, rồi B1, B2, B4, B5, B9, W1, W10; còn lại sau.
