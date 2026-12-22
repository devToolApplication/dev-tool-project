# Quy tắc code Backend — Java / Spring Boot

> Mục tiêu duy nhất: **người khác mở file ra là hiểu ngay, sửa không sợ vỡ chỗ khác.**
> **PHẢI** = bắt buộc, review sẽ chặn. **NÊN** = mặc định, được lệch nếu ghi lý do trong PR.
> Áp dụng cho Java 21 + Spring Boot 3, MongoDB.
> Mọi service dùng **core lib `develop-tool-core` ≥ 1.0.0** (parent + `core-starter` + thành phần). Phần dùng chung (envelope response, exception, mã lỗi chung, xử lý lỗi, bảo mật, auditing) lấy từ core lib, service **không tự viết lại** (mục 2.5).
> Thiết kế core lib: `specs/2026-12-03-core-lib-starters-design.md`.
> Bản Node.js của rule này: `rules/backend-nodejs-coding-rules.md`. Hai rule dùng chung cấu trúc thư mục, hậu tố, động từ, mapping và hợp đồng HTTP; chỗ khác có chủ đích liệt kê ở mục 2.6 của rule Node.js. Sửa một quy tắc chung thì sửa cả hai rule trong cùng PR.

---

## Mục lục

1. [5 nguyên tắc cốt lõi](#1-5-nguyên-tắc-cốt-lõi)
2. [Cấu trúc package](#2-cấu-trúc-package) (gồm 2.5 Dùng core lib)
3. [Mỗi loại class làm gì](#3-mỗi-loại-class-làm-gì)
4. [Đặt tên](#4-đặt-tên)
5. [Đặt tên method](#5-đặt-tên-method)
6. [Class util dùng chung](#6-class-util-dùng-chung)
7. [Khi nào tách method — khi nào không](#7-khi-nào-tách-method--khi-nào-không)
8. [Viết code dễ đọc](#8-viết-code-dễ-đọc)
9. [Quy tắc riêng của Spring](#9-quy-tắc-riêng-của-spring)
10. [Thư viện bên thứ ba](#10-thư-viện-bên-thứ-ba)
11. [Ví dụ một module hoàn chỉnh](#11-ví-dụ-một-module-hoàn-chỉnh)
12. [Checklist review](#12-checklist-review)

---

## 1. 5 nguyên tắc cốt lõi

1. **Chia theo nghiệp vụ trước, theo tầng sau.** Mọi thứ của "backtest" nằm trong `modules/backtest/`.
2. **Mỗi class một lý do để sửa.** Controller nhận HTTP. Service điều phối. Domain tính toán. Repository truy vấn.
3. **Kiểu dữ liệu thay cho comment.** Trạng thái là `enum`, dữ liệu là `record`. Không `String` tự do, không `Map<String, Object>` cho dữ liệu có hình dạng biết trước.
4. **Lỗi phải lộ ra.** Không `catch` rồi trả `null`, không tự thay giá trị khi đầu vào sai.
5. **Tính toán tách khỏi I/O.** Logic nghiệp vụ không gọi DB, Redis, HTTP. Nhờ vậy test được bằng unit test thuần.

---

## 2. Cấu trúc package

### 2.1. Toàn service

```
com.company.tradebot/
├── TradeBotApplication.java
│
├── modules/                    # Mỗi nghiệp vụ một module
│   ├── backtest/
│   ├── marketdata/
│   └── strategy/
│
├── integrations/               # Adapter cho hệ thống ngoài và thư viện bên thứ ba (mục 10)
│   ├── binance/
│   ├── s3/
│   └── ta4j/
│
└── common/                     # Dùng ở ≥ 2 module, không thuộc nghiệp vụ nào
    ├── error/                  #   <Service>ErrorCode: mã lỗi RIÊNG của service (mục 8.7)
    ├── security/               #   Permissions: hằng quyền cho @PreAuthorize
    ├── cache/                  #   CacheNames: tên cache của service (mục 9)
    ├── task/                   #   TaskRunner, executor cho job nền
    ├── config/                 #   cấu hình riêng của service (executor, Clock…)
    ├── port/                   #   interface cho năng lực ngoài dùng ở ≥ 2 module (FileStorage…)
    └── util/                   #   class util riêng của service (mục 6); TextUtils, Ensure lấy từ core
```

`ApiResponse`, `PageResponse`, `GlobalExceptionHandler`, `AppException` và các exception chuẩn, `CommonErrorCode` **không nằm trong service**. Chúng do core lib cung cấp (mục 2.5).

### 2.2. Một module

```
modules/backtest/
├── api/                                # HTTP — mỏng nhất có thể
│   ├── BacktestController.java
│   ├── request/
│   │   └── StartBacktestRequest.java
│   └── response/
│       ├── BacktestRunResponse.java
│       └── BacktestTradeResponse.java
│
├── application/                        # Use case: điều phối, transaction
│   ├── BacktestCommandService.java     #   ghi: start, cancel
│   ├── BacktestQueryService.java       #   đọc: get, search
│   └── command/
│       └── StartBacktestCommand.java
│
├── domain/                             # Nghiệp vụ thuần: KHÔNG Spring, KHÔNG DB, KHÔNG HTTP
│   ├── model/                          #   record, value object
│   │   ├── BacktestRun.java
│   │   └── Trade.java
│   ├── type/                           #   enum
│   │   └── RunStatus.java
│   ├── simulation/                     #   nhóm chức năng
│   │   ├── BacktestSimulator.java
│   │   └── ExitResolver.java
│   └── metrics/
│       └── PerformanceCalculator.java
│
└── infrastructure/                     # Kỹ thuật
    ├── persistence/
    │   ├── BacktestRunEntity.java
    │   ├── BacktestRunRepository.java
    │   ├── BacktestRunRepositoryCustom.java
    │   └── BacktestRunRepositoryImpl.java     # query phức tạp bằng MongoTemplate
    └── config/
        └── BacktestProperties.java
```

**Bảng package — chỉ dùng đúng các tên này, chữ thường, số ít:**

| Package | Chứa | Không được chứa |
|---|---|---|
| `api` | `@RestController` | if/else nghiệp vụ, try/catch, gọi repository |
| `api.request` | `record …Request` có `@Valid` | entity |
| `api.response` | `record …Response` | entity, logic |
| `application` | `@Service` use case, `@Transactional` | thuật toán dài, `MongoTemplate` |
| `application.command` | `record …Command`, `…Criteria` | annotation web |
| `domain.model` | `record`, value object, interface cho hệ thống ngoài (port) | annotation Spring / Mongo |
| `domain.type` | `enum` | |
| `domain.<nhóm>` | Logic thuần theo nhóm: `simulation`, `metrics`, `pricing`… | I/O |
| `infrastructure.persistence` | `…Entity`, `…Repository`, `…RepositoryImpl` | logic nghiệp vụ |
| `infrastructure.config` | `@ConfigurationProperties`, `@Configuration` riêng module | |

### 2.3. Hướng phụ thuộc (PHẢI)

```
api ──► application ──► domain
             │             ▲
             ▼             │
       infrastructure ─────┘
```

- `domain` không import gì từ `api`, `application`, `infrastructure`, Spring, Mongo.
- `api` không import `infrastructure` — **không bao giờ trả `Entity` ra ngoài**.
- Module A không dùng repository của module B. Cần dữ liệu của B → gọi `…QueryService` của B.
- `integrations` được gọi qua interface đặt ở `domain.model` của module cần nó (hoặc `common/port`). Module không biết đang nói chuyện với Binance hay Yahoo, S3 hay MinIO.
- Chỉ `integrations` được import thư viện bên thứ ba (ta4j, AWS SDK, Binance connector…). Chi tiết ở mục 10.

### 2.4. Khi nào tạo package con

| Tình huống | Làm gì |
|---|---|
| Hơn **10 class** cùng cấp | PHẢI tách package con theo nhóm chức năng |
| Có **3 class trở lên** phục vụ cùng một chức năng con | NÊN gom package con |
| Chỉ **1 class** và không định thêm | Không tạo package |
| Class lồng (`static class`) dài > 20 dòng hoặc có > 2 class lồng | Tách ra file riêng |
| Module lớn có phần độc lập | Tách module con, lặp lại đúng cấu trúc 2.2 |

### 2.5. Dùng core lib (PHẢI)

**Khai báo dependency.** Service chỉ khai báo **parent + core lib + thành phần cần dùng**, không ghi version:

```xml
<parent>
    <groupId>com.devToolApplication</groupId>
    <artifactId>develop-tool-core-parent</artifactId>
    <version>1.0.0</version>
</parent>

<dependencies>
    <dependency><groupId>com.devToolApplication</groupId><artifactId>core-starter</artifactId></dependency>
    <dependency><groupId>com.devToolApplication</groupId><artifactId>core-mongo</artifactId></dependency>
</dependencies>
```

`develop-tool-core-parent` kế thừa Spring Boot và quản lý version của Spring Cloud, springdoc và mọi module core; nâng core chỉ đổi version parent. Không ghim lại version mà parent đã quản lý. Service bắt buộc giữ parent riêng thì import `develop-tool-core-parent` dạng BOM.

| Artifact | Khai báo khi | Cung cấp |
|---|---|---|
| `core-starter` (core lib) | **Luôn có** | `core-common` (`ApiResponse`, `PageResponse`, `ErrorCode`, `CommonErrorCode`, `AppException` + exception chuẩn, `Status`, `Ensure`, `TextUtils`, `JsonCodec`); trace/user context (`RequestContext`), `GlobalExceptionHandler`, security Keycloak JWT, CORS, Jackson, OpenAPI, phân trang mặc định; logging Log4j2 Console + Elasticsearch (mặc định tắt) |
| `core-mongo` | Dùng MongoDB | `AuditFields` (audit fields không kèm ID), `AuditableEntity` (kế thừa `AuditFields`, ID ObjectId), auditing |
| `core-redis` | Có cache thật sự cần (mục 9) | `RedisCacheManager` cho `@Cacheable`, TTL theo tên cache |
| `core-client` | Gọi service khác hoặc API ngoài | `TokenService`, Feign theo từng client (`service-client.*`), `ErrorDecoder`, `RestClient.Builder` có timeout |
| `core-kafka` | Phát sự kiện Kafka | `EventPublisher` |
| `core-jpa` (chưa có, làm khi service đầu tiên cần) | Dùng PostgreSQL / MySQL | JPA + Flyway, `AuditableJpaEntity`; service tự thêm driver |

**Ranh giới giữa core và service:**

| Đặt trong core lib | Đặt trong service |
|---|---|
| Thứ **mọi service** dùng giống hệt: envelope, exception chuẩn, mã lỗi chung `COMMON_*`, xử lý lỗi, security, auditing | Mọi thứ thuộc nghiệp vụ của service |
| Key/tên cache **được ít nhất 2 service cùng đọc/ghi** (`SharedCacheNames`, ghi rõ service nào dùng) | Key/tên cache chỉ service đó dùng (`common/cache/CacheNames`) |
| Mã lỗi chung (`CommonErrorCode`) | Mã lỗi riêng (`common/error/<Service>ErrorCode implements ErrorCode`) |
| | Hằng quyền (`common/security/Permissions`), Kafka topic, Redis key, Feign client |

Muốn đưa thứ gì vào core: phải chứng minh nó dùng chung ở ≥ 2 service và không chứa nghiệp vụ. Không chắc → để ở service.

**Cấm:**
- `@ComponentScan("vn.devtool.core…")`: các module core tự cấu hình qua auto-configuration.
- Kế thừa class "base" để lấy bean (`extends BaseService`). Inject trực tiếp thứ mình cần.
- Định nghĩa lại bean mà core đã cung cấp (`ObjectMapper`, `RedisConnectionFactory`, `SecurityFilterChain`, `@RestControllerAdvice` thứ hai…) khi không có lý do ghi trong PR.
- Tự viết response wrapper hay exception handler riêng.
- Đưa nghiệp vụ, key, topic hay mã lỗi riêng của service vào core lib.

---

## 3. Mỗi loại class làm gì

| Loại | Việc của nó | Không được làm |
|---|---|---|
| **Controller** | Nhận request, validate (`@Valid`), gọi **một** method service, trả response | Logic, try/catch, gọi 2 service |
| **CommandService** | Một use case ghi: kiểm tra → gọi domain → lưu → phát sự kiện | Thuật toán dài, query thủ công |
| **QueryService** | Use case chỉ đọc | Ghi dữ liệu |
| **Domain class** (`…Simulator`, `…Calculator`, `…Resolver`, `…Policy`) | Logic thuần | Inject repository, gọi HTTP/Redis |
| **Repository** | Truy vấn DB | Logic nghiệp vụ |
| **Adapter** (`integrations`) | Cài đặt port: đổi kiểu, gọi API ngoài / thư viện, dịch lỗi (mục 10) | Lưu DB, chứa nghiệp vụ |
| **Runner** | Chạy job nền qua executor, quản lý vòng đời job | Thuật toán |

### Giới hạn kích thước

| Đối tượng | NÊN | PHẢI tách khi |
|---|---|---|
| Class | ≤ 250 dòng | > 400 |
| Method | ≤ 25 dòng | > 40 |
| Tham số method | ≤ 3 | > 4 → gom thành `record` |
| Dependency inject vào một class | ≤ 5 | > 7 |
| Endpoint trong một controller | ≤ 8 | > 12, hoặc nhiều endpoint chỉ khác một hằng số |
| Mức lồng `if` / `for` / `try` | ≤ 2 | > 3 |

### Không tạo lớp chỉ chuyển tiếp

```java
// ❌ Không thêm gì, chỉ chuyển lời gọi
public RunEntity saveRun(RunEntity run) {
    return runRepository.save(run);
}
```

Một lớp / method chỉ được tồn tại nếu nó **thêm** ít nhất một thứ: transaction, kiểm tra, phân quyền, đổi dữ liệu, cache, hoặc gom nhiều lời gọi thành một ý nghĩa nghiệp vụ.

Cấm lớp `…Storage` / `…Dao` đứng giữa service và repository chỉ để gọi lại repository hoặc để có chỗ dùng `MongoTemplate`. Query phức tạp đặt trong `…RepositoryImpl` (mục 9), service gọi thẳng repository.

---

## 4. Đặt tên

### 4.1. Hậu tố class

| Loại | Hậu tố | Ví dụ |
|---|---|---|
| Controller | `Controller` | `BacktestController` |
| Service ghi / đọc | `CommandService` / `QueryService` | `BacktestCommandService` |
| Request API | `Request` | `StartBacktestRequest` |
| Response API | `Response` | `BacktestRunResponse` |
| Input nội bộ của use case | `Command` (ghi) / `Criteria` (lọc) | `StartBacktestCommand`, `RunSearchCriteria` |
| Document Mongo | `Entity` | `BacktestRunEntity` |
| Repository | `Repository` | `BacktestRunRepository` |
| Logic thuần | `Calculator`, `Resolver`, `Simulator`, `Detector`, `Policy`, `Validator` | `ExitResolver` |
| Adapter thư viện / hệ thống ngoài | `<Thư viện><Port>` | `S3FileStorage`, `Ta4jIndicatorCalculator`, `BinanceMarketDataProvider` |
| Port (interface) | Danh từ năng lực, không tên thư viện | `FileStorage`, `IndicatorCalculator` |
| Job nền | `Runner` | `BacktestRunner` |
| Exception | `Exception` | `NotFoundException` |
| Cấu hình | `Properties` / `Config` | `BacktestProperties` |
| Util | `Utils` | `TextUtils` |
| Enum | Danh từ, không hậu tố | `RunStatus`, `MarketType` |

**Class dùng chung cho nhiều nhà cung cấp → tên trung lập.** `CandleSyncResponse`, không phải `BinanceCandleSyncResponse`. Chỉ class **chỉ** phục vụ một nhà cung cấp mới mang tên nhà cung cấp, và nằm trong `integrations/<tên>`.

### 4.2. Biến, field, hằng

| Loại | Quy tắc | Đúng | Sai |
|---|---|---|---|
| Biến / field | Danh từ đủ nghĩa | `openTrade`, `lastCandleTime` | `t`, `obj`, `tmp`, `dd`, `data2` |
| Boolean | `is` / `has` / `can` / `should` | `isClosed`, `hasGap`, `shouldSkip` | `flag`, `handled`, `check` |
| Collection | Số nhiều | `trades`, `candles` | `tradeList`, `listTrade` |
| Map | `xByY` | `candlesBySymbol` | `map`, `m` |
| Hằng | `static final UPPER_SNAKE_CASE` | `MAX_PAGE_SIZE` | `maxPageSize` |
| Hằng có đơn vị | Ghi đơn vị | `LOCK_TTL_SECONDS`, `POLL_INTERVAL_MS` | `TIMEOUT` |
| Biến vòng lặp | `i` chỉ cho chỉ số; còn lại đủ nghĩa | `for (Candle candle : candles)` | `for (Candle c : candles)` |
| `var` | Chỉ khi kiểu thấy rõ ở vế phải | `var trades = new ArrayList<Trade>()` | `var result = service.run(x)` |

### 4.3. Enum thay cho chuỗi

```java
// ❌
syncService.sync(request, "BACKFILL");
if ("RUNNING".equals(run.getStatus())) { … }

// ✅
syncService.sync(request, SyncMode.BACKFILL);
if (run.status() == RunStatus.RUNNING) { … }
```

Mọi field trạng thái, loại, chế độ trong Entity / Request / Response / Command **PHẢI** là `enum`. Đổi chuỗi ↔ enum chỉ xảy ra ở biên (Jackson, `@PathVariable`), không gọi `.name()` / `valueOf()` rải rác.

### 4.4. Endpoint REST

| Quy tắc | Đúng | Sai |
|---|---|---|
| Danh từ số nhiều, `kebab-case`, có version | `/v1/strategy-configs` | `/strategyConfig` |
| Hành động không phải CRUD → động từ sau id | `POST /v1/backtests/{id}/cancel` | `POST /v1/cancelBacktest` |
| Biến thể chỉ khác tham số → path variable / body | `POST /v1/market-data/sync/{source}/{mode}` | `/sync/yahoo-forex/range`, `/sync/yahoo-commodity/backfill`, … |
| Tìm kiếm có phân trang | `GET /v1/backtests?status=RUNNING&page=0&size=20` | `POST /v1/backtests/search` cho truy vấn đơn giản |

---

## 5. Đặt tên method

**Tên = Động từ + Đối tượng (+ By/For/From).** Đọc tên phải biết: có I/O không, có ghi không, không tìm thấy thì sao.

### 5.1. Bảng động từ

| Động từ | Nghĩa (cam kết) | Trả về | Ví dụ |
|---|---|---|---|
| `get` | Lấy theo khoá, **không có → ném `NotFoundException`** | `T` | `getRun(runId)` |
| `find` | Tìm một, **có thể không có** | `Optional<T>` | `findLatestCandle(key)` |
| `find…s` / `search` | Tìm nhiều, rỗng là bình thường | `List<T>` / `Page<T>` | `findTrades(runId)`, `searchRuns(criteria, page)` |
| `exists` / `count` | Có không / bao nhiêu | `boolean` / `long` | `existsByCode(code)` |
| `create` | Tạo mới, trùng thì lỗi | `T` | `createStrategy(command)` |
| `update` | Sửa bản ghi đã có | `T` | `updateStrategy(id, command)` |
| `save` | Ghi (insert hoặc update) — tầng repository | `T` | `save(entity)` |
| `upsert` | Ghi theo khoá tự nhiên | Kết quả | `upsertCandles(candles)` |
| `delete` / `archive` | Xoá cứng / xoá mềm | `void` | `deleteRun(id)` |
| `start` / `cancel` / `pause` / `resume` | Điều khiển tác vụ | Trạng thái | `startBacktest(command)` |
| `sync` / `import` / `export` | Trao đổi với hệ thống ngoài | Kết quả | `syncCandles(command)` |
| `fetch` | Gọi API ngoài — **chỉ trong adapter (`integrations`)** | Model nội bộ | `fetchKlines(request)` |
| `is` / `has` / `can` / `should` | Hỏi đúng/sai, **không side effect** | `boolean` | `isCancelRequested(id)` |
| `validate` | Kiểm tra, sai → ném `ValidationException` | `void` | `validateDateRange(from, to)` |
| `calculate` | Tính toán thuần | Số / record | `calculateMaxDrawdown(curve)` |
| `resolve` | Chọn giá trị đúng theo quy tắc | Giá trị | `resolveExit(trade, candle)` |
| `detect` | Phát hiện mẫu trong dữ liệu | Kết quả | `detectGaps(candles)` |
| `build` | Lắp object từ nhiều nguồn | Object | `buildSummary(run, trades)` |
| `normalize` | Làm sạch, giữ nguyên kiểu | Cùng kiểu | `normalizeSymbol(" btc ")` → `"BTC"` |
| `parse` | Chuỗi → kiểu rõ ràng, sai thì **ném** | Kiểu đích | `parseTimeframe("15m")` |
| `format` | Giá trị → chuỗi cho người đọc | `String` | `formatPercent(ratio)` |
| `to` | Đổi kiểu 1-1 | Kiểu đích | `toEntity()`, `toDomain()` |
| `from` | Static factory trên kiểu đích | Kiểu đích | `BacktestRunResponse.from(run)` |
| `with` | Bản sao bất biến đổi một field | Cùng kiểu | `range.withStart(next)` |
| `apply` | Áp một quy tắc làm đổi trạng thái | Trạng thái mới | `applyTrailingStop(position, candle)` |
| `publish` | Phát sự kiện / message | `void` | `publishProgress(event)` |
| `on` | Lắng nghe sự kiện | `void` | `onCandleClosed(event)` |

### 5.2. Chuyển đổi dữ liệu

| Bạn đang làm | Dùng | Đặt ở đâu |
|---|---|---|
| Entity / Domain → Response | `XxxResponse.from(x)` | static method trong `record` Response |
| Request → Command | `request.toCommand()` | method trong `record` Request |
| Entity ⇄ Domain | `entity.toDomain()` / `XxxEntity.from(domain)` | trong Entity |
| Dữ liệu ngoài → model nội bộ | `toCandle(row)` | private trong adapter |
| Chuỗi → kiểu | `parseX(raw)` — sai thì ném | Util hoặc static trên kiểu đích |
| Enum → giá trị khác | Method trên chính enum, dùng `switch` | Trong enum |

**Quy tắc:** mapping viết tay bằng `from` / `to`. Compiler báo lỗi khi thiếu field. Không dùng thư viện copy bằng reflection (`BeanUtils.copyProperties`, `ModelMapper`). Đó là thứ lỗi âm thầm khi đổi tên field.

```java
// api/response/BacktestRunResponse.java
public record BacktestRunResponse(String id, String name, RunStatus status, Instant startedAt, BigDecimal profitPercent) {

    public static BacktestRunResponse from(BacktestRun run) {
        return new BacktestRunResponse(run.id(), run.name(), run.status(), run.startedAt(), run.profitPercent());
    }
}

// api/request/StartBacktestRequest.java
public record StartBacktestRequest(
        @NotBlank String strategyId,
        @NotBlank String symbol,
        @NotNull Timeframe timeframe,
        @NotNull Instant from,
        @NotNull Instant to) {

    public StartBacktestCommand toCommand() {
        SeriesKey seriesKey = new SeriesKey(DataSource.BINANCE, MarketType.FUTURES, symbol, timeframe);
        return new StartBacktestCommand(strategyId, seriesKey, new TimeRange(from, to));
    }
}

// domain/type/SyncMode.java — enum tự biết giá trị liên quan
public enum SyncMode {
    LATEST, RANGE, BACKFILL;

    public int maxPages() {
        return switch (this) {
            case LATEST -> 1;
            case RANGE -> 50;
            case BACKFILL -> 500;
        };
    }
}
```

### 5.3. Tên bị cấm

| Cấm | Thay bằng |
|---|---|
| `process`, `handle`, `doWork`, `execute`, `run` (trừ `Runnable.run`) | Động từ cụ thể ở bảng 5.1 |
| `getData`, `getInfo`, `getDetail` | `getRun`, `findTrades` |
| `check…` | `is…` (trả boolean) / `validate…` (ném lỗi) |
| `…2`, `…New`, `…V2`, `…Compat`, `…Old` | Tên theo đúng khác biệt |
| `get…` mà trả `null` | `find…` trả `Optional` |
| `Helper`, `Manager`, `Common`, `Processor` cho tên class | Tên theo việc làm |

---

## 6. Class util dùng chung

### 6.1. Đặt ở đâu

| Code được dùng ở | Đặt tại |
|---|---|
| 1 class | `private` trong class đó |
| Gắn với một khái niệm nghiệp vụ | **Method của `record` / value object đó** — ưu tiên số 1 |
| ≥ 2 class trong một module | `domain/<nhóm>/` của module |
| ≥ 2 module, không gắn nghiệp vụ | `common/util/<Nhóm>Utils.java` (trừ khi core lib đã có: `TextUtils`, `Ensure` lấy từ `core-common`) |
| ≥ 2 **service**, không gắn nghiệp vụ | Đề xuất đưa vào `core-common` (mục 2.5) |
| Cần inject bean | **Không phải util** → `@Component` trong `common/` |

**Luật lần thứ 3:** đoạn code giống nhau xuất hiện lần thứ 3 → PHẢI tách.

**Value object trước, util sau.** Nếu cùng 4–5 tham số luôn đi cùng nhau, hãy gom chúng thành một `record` và đặt logic vào đó. Đừng viết util nhận 5 tham số rời.

```java
// ❌ 5 tham số rời, util chuẩn hoá từng cái, copy ở khắp nơi
String key = buildKey(normalize(source), normalize(market), normalize(feed), normalize(symbol), normalize(timeframe));

// ✅ Value object tự chuẩn hoá, tự sinh khoá
public record SeriesKey(DataSource source, MarketType market, String symbol, Timeframe timeframe) {

    public SeriesKey {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(market, "market");
        symbol = TextUtils.normalizeCode(symbol);
        Objects.requireNonNull(timeframe, "timeframe");
    }

    public String cacheKey() {
        return String.join(":", source.name(), market.name(), symbol, timeframe.code());
    }
}
```

### 6.2. Yêu cầu

1. `public final class XxxUtils` + constructor `private`.
2. Chỉ `public static` method **thuần**: không I/O, không đọc giờ hệ thống ngầm (nhận `Instant` / `Clock` qua tham số).
3. Tên theo **nhóm**: `TextUtils`, `DecimalUtils`, `TimeUtils`. Không `CommonUtils`, `Helper`.
4. Không trùng tên class phổ biến của Spring / Apache (`StringUtils`, `CollectionUtils`) — tránh import nhầm.
5. Javadoc một dòng + ví dụ cho mỗi method.
6. Có `XxxUtilsTest`.
7. Đầu vào sai → ném exception. Không tham số `defaultValue` ẩn.

### 6.3. Bộ util chuẩn

```
core-common (core lib, dùng chung mọi service)
├── TextUtils.java        normalizeCode, normalizeCodeOrNull, isBlank, truncate
├── Ensure.java           found, isTrue — ném exception chuẩn của core
└── JsonCodec.java        toJson, fromJson, convert, tryParse — là bean (inject), không phải util tĩnh; lỗi luôn ném

common/util/ (trong service, khi cần)
├── DecimalUtils.java     percent, divide (có scale chuẩn), isPositive
├── TimeUtils.java        parseDuration, floorTo, max, min
└── ListUtils.java        chunk, indexBy, groupBy, last
```

Service **không** viết lại `TextUtils` / `Ensure`. Các ví dụ dưới đây để minh hoạ cách viết util.

```java
public final class TextUtils {

    private TextUtils() {
    }

    /** " btc-usdt " → "BTC-USDT". null → IllegalArgumentException. */
    public static String normalizeCode(String value) {
        if (value == null) {
            throw new IllegalArgumentException("value must not be null");
        }
        return value.trim().toUpperCase(Locale.ROOT);
    }

    /** null hoặc toàn khoảng trắng → null; còn lại như normalizeCode. Dùng cho tham số lọc không bắt buộc. */
    public static String normalizeCodeOrNull(String value) {
        return value == null || value.isBlank() ? null : normalizeCode(value);
    }
}
```

```java
public final class DecimalUtils {

    public static final int SCALE = 8;
    private static final BigDecimal HUNDRED = BigDecimal.valueOf(100);

    private DecimalUtils() {
    }

    /** divide(1, 3) → 0.33333333. Chia cho 0 → ArithmeticException. */
    public static BigDecimal divide(BigDecimal dividend, BigDecimal divisor) {
        return dividend.divide(divisor, SCALE, RoundingMode.HALF_UP);
    }

    /** percent(25, 200) → 12.50000000 */
    public static BigDecimal percent(BigDecimal part, BigDecimal whole) {
        return divide(part.multiply(HUNDRED), whole);
    }
}
```

```java
public final class ListUtils {

    private ListUtils() {
    }

    /** indexBy(runs, Run::id) → { "r1": run1, "r2": run2 }. Trùng khoá → IllegalStateException. */
    public static <T, K> Map<K, T> indexBy(Collection<T> items, Function<T, K> keyOf) {
        return items.stream().collect(Collectors.toMap(keyOf, Function.identity()));
    }

    /** chunk([1..5], 2) → [[1,2],[3,4],[5]]. Dùng khi ghi DB theo lô. */
    public static <T> List<List<T>> chunk(List<T> items, int size) {
        List<List<T>> chunks = new ArrayList<>();
        for (int start = 0; start < items.size(); start += size) {
            chunks.add(items.subList(start, Math.min(start + size, items.size())));
        }
        return chunks;
    }
}
```

```java
import vn.devtool.core.common.CommonErrorCode;
import vn.devtool.core.common.NotFoundException;

/** Kiểm tra ngắn gọn, ném exception chuẩn của hệ thống. */
public final class Ensure {

    private Ensure() {
    }

    /** Ensure.found(repository.findById(id), "Backtest run", id) */
    public static <T> T found(Optional<T> value, String resource, Object id) {
        return value.orElseThrow(() -> new NotFoundException(CommonErrorCode.NOT_FOUND, resource, id));
    }

    /** Ensure.isTrue(from.isBefore(to), "from must be before to") */
    public static void isTrue(boolean condition, String message) {
        if (!condition) {
            throw new ValidationException(message);
        }
    }
}
```

---

## 7. Khi nào tách method — khi nào không

Tách quá ít → method 150 dòng. Tách quá nhiều → phải nhảy qua 6 method mới hiểu một luồng. **Cả hai đều khó đọc.**

### 7.1. PHẢI tách

| Dấu hiệu | Vì sao |
|---|---|
| Method > 40 dòng | Không đọc hết trong một màn hình |
| Lồng > 3 cấp | Phải nhớ quá nhiều điều kiện cùng lúc |
| Muốn viết comment "đoạn này làm X" | Đoạn đó chính là method `x()` |
| Cùng đoạn code lần thứ 3 | Sửa một chỗ sẽ quên chỗ khác |
| Trộn tính toán với I/O | Tính toán sang `domain`, I/O ở `application` |
| Nhiều service lặp cùng khung `try / catch / finally` | Gom thành một component dùng chung (vd `TaskRunner`) |

### 7.2. KHÔNG tách

| Trường hợp | Vì sao |
|---|---|
| Method mới chỉ gọi lại một method khác | Thêm bước nhảy, không thêm ý nghĩa |
| 1–3 dòng, dùng một lần, đã dễ hiểu | `if (run == null) throw …` không cần `guardRun()` |
| Tách xong method con cần > 4 tham số | Đường cắt sai → gom state vào một object rồi mới tách |
| Overload chỉ để điền giá trị mặc định | Gọi thẳng bản đầy đủ, hoặc để mặc định trong `record` |
| Method con luôn phải sửa cùng method cha | Chúng là một ý |

### 7.3. Phép thử

> Chỉ đọc **tên các method con** trong method cha, từ trên xuống. Nếu nó đọc như một câu chuyện mô tả đúng nghiệp vụ → tách đúng.

```java
public BacktestRunResponse startBacktest(StartBacktestCommand command) {
    validateRange(command.range());
    BacktestRun run = BacktestRun.queued(command.strategyId(), command.seriesKey(), command.range(), clock.instant());
    saveRun(run);
    backtestRunner.submit(run);
    return BacktestRunResponse.from(run);
}
```

---

## 8. Viết code dễ đọc

### 8.1. Comment

**Viết khi:**
- Giải thích **tại sao** — lý do nghiệp vụ, giới hạn của sàn, lỗi thư viện.
- Giả định quan trọng: đơn vị, múi giờ, khoảng đóng / mở.
- Javadoc cho method `public` trong `domain`, `common`, interface.
- Việc còn dở: `// TODO(tên, 2026-12): nội dung — mã ticket`.

**Không viết khi:**
- Nhắc lại code: `// set status`.
- Tên đã nói đủ.
- Giữ code cũ dưới dạng comment → **xoá**.

```java
// ✅ Nói lý do
// Sàn trả closeTime là mili-giây cuối của nến (…999), +1 để trang sau không lặp lại nến này
Instant nextFrom = lastCandle.closeTime().plusMillis(1);

// ❌ Nhắc lại code
// cộng 1 ms
Instant nextFrom = lastCandle.closeTime().plusMillis(1);
```

Comment: **tiếng Việt có dấu**. Log message: **tiếng Anh**, dạng `EVENT key=value`.

### 8.2. Toán tử 3 ngôi hay if/else

**Một câu để nhớ:** `? :` để **chọn giá trị**. `if/else` để **làm việc**. Hơn 2 nhánh → `switch`.

| Dùng `? :` | Dùng `if / else` hoặc `switch` |
|---|---|
| Gán, return, truyền tham số | Mỗi nhánh gọi method, lưu, ném lỗi |
| Vừa một dòng (≤ 100 ký tự) | Hơn 2 nhánh |
| Hai nhánh đơn giản, cùng kiểu | Điều kiện ≥ 3 vế → đặt tên boolean trước |

```java
// ✅ Chọn giá trị
SyncStatus status = failedCount > 0 ? SyncStatus.PARTIAL : SyncStatus.COMPLETED;

// ❌ CẤM lồng 3 ngôi
String color = isDone ? "green" : isFailed ? "red" : "gray";

// ✅ Nhiều nhánh → switch expression (thiếu nhánh → lỗi compile)
String color = switch (status) {
    case COMPLETED -> "green";
    case PARTIAL -> "orange";
    case FAILED -> "red";
    case RUNNING -> "gray";
};

// ✅ Điều kiện dài → đặt tên
boolean canRetry = run.status() == RunStatus.FAILED && run.attempts() < MAX_ATTEMPTS && !run.isArchived();
if (canRetry) { … }
```

### 8.3. Thoát sớm thay vì lồng

```java
// ❌
if (position != null) {
    Optional<Exit> exit = exitResolver.resolve(position, candle);
    if (exit.isPresent()) {
        …
    }
}

// ✅
if (position == null) {
    return state;
}
Optional<Exit> exit = exitResolver.resolve(position, candle);
if (exit.isEmpty()) {
    return state;
}
…
```

### 8.4. Null, Optional, mặc định

| Quy tắc |
|---|
| `find…` trả `Optional<T>`, **không bao giờ trả `null`** |
| `Optional` chỉ làm kiểu trả về, không làm field hay tham số |
| Dùng `orElseThrow(...)`, không dùng `orElse(null)` rồi `if` |
| Collection rỗng thay vì `null` |
| Giá trị mặc định đặt **một chỗ duy nhất**: trong `record` Request/Command hoặc `@ConfigurationProperties` |
| **Cấm** `catch (Exception ignored) { return null; }` |

```java
// ❌ Đầu vào sai → null → NullPointerException ở chỗ khác, mất dấu nguyên nhân
public Duration parseTimeframe(String value) {
    try {
        …
    } catch (RuntimeException ignored) {
        return null;
    }
}

// ✅ Sai thì nói rõ là sai
public static Timeframe parse(String code) {
    return Arrays.stream(values())
            .filter(timeframe -> timeframe.code.equalsIgnoreCase(code))
            .findFirst()
            .orElseThrow(() -> new ValidationException("Unsupported timeframe: " + code));
}
```

### 8.5. Kiểu dữ liệu

| Thay | Bằng |
|---|---|
| `String` cho trạng thái / loại / chế độ | `enum` |
| `Map<String, Object>` cho config / params / kết quả | `record` (`StrategyParams`, `PerformanceSummary`) |
| 3+ tham số cùng kiểu đứng cạnh nhau | `record` (`SeriesKey`, `TimeRange`) |
| DTO, Command, Response | `record` |
| Entity Mongo | class + Lombok `@Getter @Setter` |
| `BigDecimal` với scale lung tung | Luôn qua `DecimalUtils` |
| Config / tham số lưu dạng chuỗi JSON rồi parse thử lúc đọc | Khai báo kiểu cho từng key (enum key → `record`), lưu dạng cấu trúc trong Mongo, kiểm tra kiểu ngay khi ghi |

`Map<String, Object>` chỉ chấp nhận cho dữ liệu **thật sự tự do** (metadata người dùng nhập, payload hiển thị trace) và PHẢI có comment giải thích.

### 8.6. Tham số

- Tối đa **3–4 tham số**. Nhiều hơn → `record`.
- Không truyền boolean làm đổi hành vi: `sync(request, true)` → `syncIncludingOpenCandle(request)` hoặc enum.
- **Không sửa tham số đầu vào.** Cần giá trị khác → tạo object mới (`with…`).

```java
// ❌ 9 tham số, đổi chỗ symbol với timeframe vẫn compile
lockService.markSuccess(source, symbol, timeframe, runId, market, feed, lastOpen, lastClose, total);

// ✅
lockService.markSuccess(seriesKey, runId, new SyncCheckpoint(lastOpen, lastClose, total));
```

### 8.7. Exception và mã lỗi

Toàn bộ cây exception nằm trong `core-common`. Service dùng lại, không tự định nghĩa cây khác.

```
AppException (abstract, có ErrorCode; HTTP status = errorCode.status())   — core-common
├── NotFoundException        404  COMMON_404  — không tìm thấy tài nguyên
├── ValidationException      400  COMMON_400  — đầu vào sai
├── ConflictException        409  COMMON_409  — trùng, sai trạng thái
├── UnauthorizedException    401  COMMON_401  — chưa xác thực
├── ForbiddenException       403  COMMON_403  — không đủ quyền
└── ExternalServiceException 502  COMMON_502  — hệ thống ngoài lỗi
Lỗi không lường trước        500  COMMON_500  — GlobalExceptionHandler tự xử lý
```

**Mã lỗi:**
- **Mã chung** nằm trong `CommonErrorCode` của core (`COMMON_*`). Mỗi loại exception có mã mặc định như cây trên.
- **Mã riêng** do service tự khai báo trong `common/error/<Service>ErrorCode`, một `enum` implement interface `ErrorCode` của core (`code()`, `message()`, `status()`). Truyền mã đó vào exception chuẩn:

```java
// common/error/TradeBotErrorCode.java
public enum TradeBotErrorCode implements ErrorCode {
    STRATEGY_NOT_FOUND("TRADE_STRATEGY_01", "Trade strategy not found", 404);
    // code(), message(), status()
}

// Trong service
throw new NotFoundException(TradeBotErrorCode.STRATEGY_NOT_FOUND, "Strategy", strategyId);
```

- Mã riêng chỉ dùng khi client cần phân biệt lỗi đó với mã chung. Không thì dùng mã mặc định.
- HTTP status đi theo `status()` của mã. Mã riêng nên có status khớp loại exception; khác (ví dụ `424`) thì ghi lý do cạnh hằng trong enum.
- Core chưa có mã cho 429/503/504. Cần thì đề xuất thêm vào `CommonErrorCode` của cả core Java và core Node.js trong cùng release.
- **Không** đưa mã riêng của service vào core lib.
- Chuỗi mã đã công bố là hợp đồng với client: không đổi chuỗi, không dùng lại cho nghĩa khác.

**Response lỗi** luôn theo envelope chuẩn (mục 9): `{traceId, path, status, errorCode, errorMessage}`. Service không tự dựng body lỗi.

| Quy tắc |
|---|
| Ném exception đúng loại; `GlobalExceptionHandler` của core đổi thành response chuẩn |
| Controller **không** try/catch |
| Chỉ `catch` khi xử lý được thật (chuyển trạng thái job sang FAILED, retry có giới hạn) |
| Không `catch (Exception)` trừ ở biên: Runner, exception handler |
| Log lỗi **kèm exception** để có stacktrace: `log.error("BACKTEST_FAILED runId={}", runId, ex)` |
| Không log rồi ném lại cùng exception (log trùng 2 lần) |

### 8.8. Job nền

| Quy tắc |
|---|
| Chạy qua `ThreadPoolTaskExecutor` có giới hạn thread + queue, khai báo trong `common/config` |
| Không `CompletableFuture.runAsync(...)` không truyền executor, không `new Thread(...)` |
| Vòng đời started / completed / failed / cancelled viết **một lần** trong `TaskRunner` |
| Kiểm tra hủy / tạm dừng theo chu kỳ (mỗi N phần tử hoặc mỗi giây), không phải mỗi phần tử |
| Ghi DB trong vòng lặp lớn → gom lô (`insertAll`, `bulkOps`) |
| ID job do **server** sinh |

### 8.9. Thứ tự trong class

```java
@Service
@RequiredArgsConstructor
public class BacktestQueryService {

    // 1. hằng
    private static final int MAX_PAGE_SIZE = 200;

    // 2. dependency
    private final BacktestRunRepository runRepository;

    // 3. public — theo thứ tự: get → find → search
    public BacktestRunResponse getRun(String runId) { … }

    public Page<BacktestRunResponse> searchRuns(RunSearchCriteria criteria, Pageable pageable) { … }

    // 4. private — ngay dưới method public đầu tiên dùng nó
    private BacktestRun requireRun(String runId) { … }
}
```

---

## 9. Quy tắc riêng của Spring

| Chủ đề | Quy tắc |
|---|---|
| Inject | Constructor injection qua `@RequiredArgsConstructor`, field `private final`. Không `@Autowired` field |
| Transaction | `@Transactional` chỉ khi một use case ghi **nhiều document** cần nguyên tử, đặt ở method của `application`. Không đặt ở controller hay repository. Job nền chỉ được submit **sau** khi ghi xong |
| Validate | `@Valid` + Bean Validation trên `record` Request. Kiểm tra liên quan nhiều field → `Ensure.isTrue` trong service |
| Cấu hình | `@ConfigurationProperties` dạng `record`. Không rải `@Value("${…}")`. Prefix của service theo tên service (`trade-bot.*`); `devtool.*` và `service-client.*` là của core lib. Giá trị mặc định nằm trong `record`, không trỏ tới hạ tầng thật (URL, IP); thiếu cấu hình bắt buộc thì phải lỗi lúc khởi động |
| Response | Controller trả `ApiResponse<T>` của core (`ApiResponse.ok(data)`). Danh sách có phân trang trả `ApiResponse<PageResponse<T>>` (`PageResponse.from(page)`). Dạng JSON là chuẩn chung của mọi service: `{traceId, path, status, errorCode, errorMessage, data}`, field null bị bỏ. **Không** tự dựng wrapper khác |
| Phân trang | Mỗi tài nguyên **một** endpoint danh sách có phân trang (`GET /v1/xxx?page=&size=&sort=`). Không tách `/page`, không thêm endpoint trả toàn bộ danh sách. `page` đánh số từ 0, `size` mặc định 10 (`PAGE_SIZE`), tối đa 100 (`MAX_PAGE_SIZE`). Sort mặc định `createdAt DESC` cộng tie-breaker `id`, do core cấu hình; endpoint cần khác thì dùng `@PageableDefault`. Sort theo field không tồn tại trả 400. Không đặt `spring.data.web.pageable.sort-parameter`, không bật `one-indexed-parameters` |
| Lỗi | Dùng `GlobalExceptionHandler` của `core-starter`. Service **không** viết `@RestControllerAdvice` riêng |
| Query | Query đơn giản: method name của Spring Data. Query phức tạp: `…RepositoryImpl` + `MongoTemplate`. Không `MongoTemplate` trong service, không lớp `…Storage` bọc repository (mục 3) |
| Entity | Document có audit kế thừa `AuditableEntity` của `core-mongo`. Nếu `_id` nghiệp vụ phải lưu kiểu không phải ObjectId (ví dụ ID ghép dạng chuỗi), kế thừa `AuditFields` không có ID và khai báo `_id` riêng trong Entity. Thời điểm luôn là `Instant` (UTC), không `LocalDateTime` |
| Cache | **Chỉ thêm khi có luồng đọc nóng thật sự** (bot đọc lúc chạy, API gọi dày), không cache màn hình admin. Đặt ở `QueryService` (`@Cacheable`), xoá ở `CommandService` (`@CacheEvict`). Tên cache là hằng trong `common/cache/CacheNames` của service; chỉ tên được ≥ 2 service dùng chung mới đưa vào `SharedCacheNames` của core. TTL khai báo theo tên cache trong cấu hình. Không dùng `RedisTemplate` trực tiếp để cache, không tự làm cache hai tầng |
| Gọi service khác | `@FeignClient` đặt trong `integrations/<tên-service>/`, sau một port như mục 10. Xác thực cấu hình theo tên client trong `service-client.clients.<tên>` (`SERVICE` / `FORWARD` / `NONE`). Lỗi từ service kia đã được `ErrorDecoder` của core dịch sang exception chuẩn |
| JSON | Không inject `ObjectMapper` hay `new ObjectMapper()` trong `modules/`. HTTP, Feign, Kafka, cache đã tự serialize; chỗ thật sự phải đổi chuỗi JSON thì inject `JsonCodec` của core (lỗi luôn ném, không trả `null`). Chỉ core và adapter trong `integrations/` được dùng `com.fasterxml.jackson.databind`; annotation Jackson trên DTO vẫn dùng bình thường |
| Bảo mật | `@PreAuthorize` ở controller, hằng quyền tập trung trong `common/security/Permissions` của service. Người thực hiện (`createdBy`, tác giả…) lấy từ token qua `RequestContext`, không nhận từ body hay header do client gửi |
| Log | `@Slf4j`. `info` cho sự kiện nghiệp vụ, `warn` cho lỗi có thể tự hồi phục, `error` cho lỗi cần người xem. **Không** log secret, token. Input/output của API do core log (mặc định bật, đã che secret, `LOG_HTTP_BODY=false` để tắt); service không tự log thêm payload |

### 9.1. Gọi API: dùng hàm của `core-client` (PHẢI)

Service **chỉ truyền tham số** (URL, path, body, query). Token, timeout, dịch lỗi và log input/output do core làm.

| Cần gọi | Dùng |
|---|---|
| Service nội bộ khác | `@FeignClient` + `service-client.clients.<tên>` (`SERVICE` / `FORWARD` / `NONE`) |
| API ngoài | inject `RestClient.Builder` của Spring (core đã gắn timeout và log) |

```java
// integrations/mymemory/MyMemoryTranslator.java
MyMemoryTranslator(RestClient.Builder builder, MyMemoryProperties properties) {
    this.client = builder.baseUrl(properties.baseUrl()).build();
}

TranslationResponse get(String text, String langPair) {
    return client.get()
            .uri(uri -> uri.path("/get").queryParam("q", text).queryParam("langpair", langPair).build())
            .retrieve()
            .body(TranslationResponse.class);
}
```

**Không** làm:

- `RestClient.create()`, `new RestTemplate()`, `java.net.http.HttpClient`, OkHttp: mất timeout và log của core.
- Thay `requestFactory` hoặc xoá interceptor trên builder.
- Tự lấy token Keycloak, tự viết interceptor gắn token hoặc log request/response.

Log input/output mặc định bật (core ≥ 1.3.0), tắt bằng `LOG_HTTP_BODY=false`. SDK nhà cung cấp tự gọi HTTP thì nằm trong `integrations/<tên>/` và **không** được core log: ghi rõ trong PR.

---

## 10. Thư viện bên thứ ba

**Một câu để nhớ:** chỉ **một** class được biết thư viện đó tồn tại. Mọi chỗ khác nói chuyện với nó qua interface do mình định nghĩa, bằng kiểu dữ liệu của mình.

Nâng version ta4j đổi tên hàm, AWS SDK đổi cách build request, đổi S3 sang MinIO hay Google Cloud Storage → chỉ sửa class adapter. Service, domain, controller không đổi một dòng.

### 10.1. Khi nào PHẢI bọc

| Bọc (PHẢI) | Không cần bọc |
|---|---|
| SDK gọi dịch vụ ngoài: AWS S3, Binance connector, Telegram, email, payment | JDK (`java.*`) |
| Thư viện tính toán chuyên ngành: ta4j, thư viện thống kê, PDF, Excel, QR | Spring Framework, Spring Data, Spring Security |
| HTTP client tự cấu hình gọi API ngoài (`RestClient`, `WebClient`, OkHttp) | Lombok, SLF4J, Bean Validation (`jakarta.validation`) |
| Thư viện có lịch sử đổi API giữa các version | Annotation Jackson trên DTO (`@JsonProperty`) |
| Thư viện có khả năng bị thay bằng nhà cung cấp khác | Thư viện chỉ dùng trong test (JUnit, Mockito, AssertJ, Testcontainers) |

Không chắc → bọc. Chi phí là một interface và một class; chi phí không bọc là sửa hàng chục service khi nâng version.

### 10.2. Cấu trúc

```
common/
└── port/                              # Interface dùng chung nhiều module
    └── FileStorage.java

modules/strategy/domain/model/
└── IndicatorCalculator.java           # Interface chỉ module strategy dùng

integrations/                          # Nơi DUY NHẤT được import thư viện ngoài
├── s3/
│   ├── S3FileStorage.java             #   implements FileStorage
│   ├── S3Properties.java              #   @ConfigurationProperties("app.s3")
│   └── S3ClientConfig.java            #   @Bean S3Client, S3Presigner
├── ta4j/
│   ├── Ta4jIndicatorCalculator.java   #   implements IndicatorCalculator
│   └── Ta4jSeriesMapper.java          #   List<Candle> ⇄ BarSeries của ta4j
└── binance/
    ├── BinanceMarketDataProvider.java #   implements MarketDataProvider
    └── BinanceProperties.java
```

| Thành phần | Đặt ở | Được import thư viện ngoài? |
|---|---|---|
| **Port** (interface) | `domain/model` của module dùng nó, hoặc `common/port` nếu ≥ 2 module dùng | **Không** |
| Kiểu dữ liệu vào/ra của port | Cạnh port, là `record` / `enum` của mình | **Không** |
| **Adapter** (class cài đặt port) | `integrations/<thư viện>/` | Có |
| Cấu hình bean, properties | `integrations/<thư viện>/` | Có |
| Service, domain, controller | `modules/…` | **Không bao giờ** |

### 10.3. Thiết kế port

| Quy tắc | Đúng | Sai |
|---|---|---|
| Tên theo **năng lực nghiệp vụ**, không theo thư viện | `FileStorage`, `IndicatorCalculator`, `MarketDataProvider` | `S3Service`, `Ta4jHelper`, `BinanceClientWrapper` |
| Method dùng động từ nghiệp vụ (bảng 5.1) | `upload`, `download`, `createDownloadUrl`, `calculateEma` | `putObject`, `getObject`, `presignGetObject` |
| Tham số và kiểu trả về là kiểu của mình | `StoredFile upload(FileUpload file)` | `PutObjectResponse upload(PutObjectRequest req)` |
| Tuỳ chọn là `enum` / `record` của mình | `FileVisibility.PRIVATE` | `ObjectCannedACL.PRIVATE` |
| Lỗi là exception của mình | `ExternalServiceException`, `NotFoundException` | `S3Exception`, `NoSuchKeyException` lọt ra service |
| Chỉ khai báo những gì nghiệp vụ đang cần | 3–5 method | Bê nguyên 40 method của SDK |
| Không lộ khái niệm riêng của thư viện | `objectKey`, `durationMinutes` | `bucket` cứng, `Num`, `BarSeries` của ta4j |

**Phép thử:** xoá dependency thư viện khỏi `pom.xml`. Nếu chỉ các file trong `integrations/<thư viện>/` báo lỗi compile → tách đúng.

### 10.4. Adapter làm gì

1. **Đổi kiểu vào:** kiểu của mình → kiểu của thư viện.
2. **Gọi thư viện.**
3. **Đổi kiểu ra:** kiểu của thư viện → kiểu của mình.
4. **Dịch lỗi:** bắt exception của thư viện, ném exception của mình, giữ nguyên nhân gốc (`cause`) và log có stacktrace.

Adapter **không** chứa nghiệp vụ: không quyết định đặt tên file, không kiểm tra quyền, không tính SL/TP. Những việc đó ở service / domain.

### 10.5. Ví dụ — AWS S3

```java
// common/port/FileStorage.java — không import gì của AWS
public interface FileStorage {

    StoredFile upload(FileUpload file);

    InputStream download(String objectKey);

    URL createDownloadUrl(String objectKey, Duration validity);

    void delete(String objectKey);
}

public record FileUpload(String objectKey, String contentType, long sizeBytes, InputStream content) {
}

public record StoredFile(String objectKey, String contentType, long sizeBytes) {
}
```

```java
// integrations/s3/S3FileStorage.java — nơi duy nhất import software.amazon.awssdk
import vn.devtool.core.common.CommonErrorCode;
import vn.devtool.core.common.ExternalServiceException;
import vn.devtool.core.common.NotFoundException;

@Component
@RequiredArgsConstructor
@Slf4j
public class S3FileStorage implements FileStorage {

    private final S3Client s3Client;
    private final S3Presigner s3Presigner;
    private final S3Properties properties;

    @Override
    public StoredFile upload(FileUpload file) {
        PutObjectRequest request = PutObjectRequest.builder()
                .bucket(properties.bucket())
                .key(file.objectKey())
                .contentType(file.contentType())
                .build();
        try {
            s3Client.putObject(request, RequestBody.fromInputStream(file.content(), file.sizeBytes()));
            return new StoredFile(file.objectKey(), file.contentType(), file.sizeBytes());
        } catch (SdkException ex) {
            log.error("S3_UPLOAD_FAILED key={}", file.objectKey(), ex);
            throw new ExternalServiceException(CommonErrorCode.BAD_GATEWAY,
                    "Upload file failed: " + file.objectKey(), ex);
        }
    }

    @Override
    public InputStream download(String objectKey) {
        GetObjectRequest request = GetObjectRequest.builder().bucket(properties.bucket()).key(objectKey).build();
        try {
            return s3Client.getObject(request);
        } catch (NoSuchKeyException ex) {
            throw new NotFoundException(CommonErrorCode.NOT_FOUND, "File", objectKey);
        } catch (SdkException ex) {
            log.error("S3_DOWNLOAD_FAILED key={}", objectKey, ex);
            throw new ExternalServiceException(CommonErrorCode.BAD_GATEWAY,
                    "Download file failed: " + objectKey, ex);
        }
    }

    // createDownloadUrl, delete: cùng khuôn — đổi kiểu, gọi SDK, dịch lỗi
}
```

```java
// Service chỉ biết FileStorage. Đổi sang MinIO / GCS: thêm adapter mới, service giữ nguyên.
@Service
@RequiredArgsConstructor
public class ReportExportService {

    private final FileStorage fileStorage;

    public URL exportReport(String runId, byte[] csv) {
        String objectKey = "reports/" + runId + ".csv";
        fileStorage.upload(new FileUpload(objectKey, "text/csv", csv.length, new ByteArrayInputStream(csv)));
        return fileStorage.createDownloadUrl(objectKey, Duration.ofMinutes(15));
    }
}
```

### 10.6. Ví dụ — ta4j

Thư viện tính toán cũng bọc như thư viện gọi mạng. Domain làm việc với `Candle` và `BigDecimal` của mình, không bao giờ thấy `BarSeries`, `Num` hay `Indicator<Num>` của ta4j.

```java
// modules/strategy/domain/model/IndicatorCalculator.java
public interface IndicatorCalculator {

    /** Giá trị EMA tại từng nến, cùng thứ tự với candles. Nến chưa đủ dữ liệu → null. */
    List<BigDecimal> calculateEma(List<Candle> candles, int period);

    List<BigDecimal> calculateRsi(List<Candle> candles, int period);

    List<BigDecimal> calculateAtr(List<Candle> candles, int period);
}
```

```java
// integrations/ta4j/Ta4jSeriesMapper.java — đổi kiểu; khi ta4j đổi cách tạo BarSeries chỉ sửa file này
final class Ta4jSeriesMapper {

    private Ta4jSeriesMapper() {
    }

    static BarSeries toBarSeries(List<Candle> candles) {
        BarSeries series = new BaseBarSeriesBuilder().withName("candles").build();
        for (Candle candle : candles) {
            series.addBar(candle.closeTime().atZone(ZoneOffset.UTC),
                    candle.open(), candle.high(), candle.low(), candle.close(), candle.volume());
        }
        return series;
    }

    static List<BigDecimal> toValues(Indicator<Num> indicator, int unstableBars) {
        List<BigDecimal> values = new ArrayList<>();
        for (int index = 0; index < indicator.getBarSeries().getBarCount(); index++) {
            values.add(index < unstableBars ? null : new BigDecimal(indicator.getValue(index).toString()));
        }
        return values;
    }
}
```

```java
// integrations/ta4j/Ta4jIndicatorCalculator.java
@Component
public class Ta4jIndicatorCalculator implements IndicatorCalculator {

    @Override
    public List<BigDecimal> calculateEma(List<Candle> candles, int period) {
        BarSeries series = Ta4jSeriesMapper.toBarSeries(candles);
        return Ta4jSeriesMapper.toValues(new EMAIndicator(new ClosePriceIndicator(series), period), period - 1);
    }

    // calculateRsi, calculateAtr: cùng khuôn
}
```

Nâng ta4j lên bản đổi `addBar(...)` thành builder, hoặc đổi kiểu `Num`: sửa `Ta4jSeriesMapper`, chạy lại test adapter. Không file nào trong `modules/` bị đụng tới.

### 10.7. Test

| Loại | Test cái gì | Cách |
|---|---|---|
| Service / domain | Nghiệp vụ | Mock **port** (`FileStorage`, `IndicatorCalculator`), không mock class của thư viện |
| Adapter gọi mạng (S3, Binance) | Đổi kiểu đúng, dịch lỗi đúng | Testcontainers (LocalStack, MinIO) hoặc WireMock |
| Adapter tính toán (ta4j) | Kết quả đúng | So với bộ số chuẩn cố định (golden values) lưu trong `src/test/resources` |

Test adapter là thứ chạy đầu tiên khi nâng version thư viện: pass là xong, service không cần test lại.

### 10.8. Ép quy tắc bằng ArchUnit

```java
@AnalyzeClasses(packages = "com.company.tradebot")
class ThirdPartyIsolationTest {

    @ArchTest
    static final ArchRule third_party_only_in_integrations = noClasses()
            .that().resideOutsideOfPackage("..integrations..")
            .should().dependOnClassesThat().resideInAnyPackage(
                    "org.ta4j..",
                    "software.amazon.awssdk..",
                    "com.binance.connector..");

    @ArchTest
    static final ArchRule jackson_databind_only_in_integrations = noClasses()
            .that().resideOutsideOfPackage("..integrations..")
            .should().dependOnClassesThat().resideInAPackage("com.fasterxml.jackson.databind..");
}
```

Thêm thư viện mới cần bọc → thêm package của nó vào danh sách trên trong cùng PR.

### 10.9. Không làm

- ❌ Service import `software.amazon.awssdk.*`, `org.ta4j.*`, `com.binance.*`.
- ❌ Port trả về hoặc nhận kiểu của thư viện (`BarSeries`, `PutObjectResponse`, `Num`).
- ❌ Adapter "trong suốt" chuyển nguyên lời gọi: `upload(PutObjectRequest r) { return s3Client.putObject(r); }` — bọc mà không đổi kiểu thì không bảo vệ được gì.
- ❌ Để exception của thư viện lọt ra controller.
- ❌ Hai module tự viết hai adapter cho cùng một thư viện — dùng chung qua `common/port`.

---

## 11. Ví dụ một module hoàn chỉnh

Module "backtest" — bắt đầu một lần chạy và xem kết quả.

```java
// domain/type/RunStatus.java
public enum RunStatus {
    QUEUED, RUNNING, COMPLETED, FAILED, CANCELLED;

    public boolean isFinished() {
        return this == COMPLETED || this == FAILED || this == CANCELLED;
    }
}
```

```java
// domain/model/BacktestRun.java
public record BacktestRun(String id, String strategyId, SeriesKey seriesKey, TimeRange range,
                          RunStatus status, Instant createdAt, BigDecimal profitPercent) {

    public static BacktestRun queued(String strategyId, SeriesKey seriesKey, TimeRange range, Instant now) {
        return new BacktestRun(UUID.randomUUID().toString(), strategyId, seriesKey, range, RunStatus.QUEUED, now, null);
    }

    public BacktestRun withStatus(RunStatus newStatus) {
        return new BacktestRun(id, strategyId, seriesKey, range, newStatus, createdAt, profitPercent);
    }
}
```

```java
// api/request/StartBacktestRequest.java
public record StartBacktestRequest(
        @NotBlank String strategyId,
        @NotBlank String symbol,
        @NotNull Timeframe timeframe,
        @NotNull Instant from,
        @NotNull Instant to) {

    public StartBacktestCommand toCommand() {
        return new StartBacktestCommand(strategyId, new SeriesKey(DataSource.BINANCE, MarketType.FUTURES, symbol, timeframe), new TimeRange(from, to));
    }
}
```

```java
// api/response/BacktestRunResponse.java
public record BacktestRunResponse(String id, String strategyId, RunStatus status, Instant createdAt, BigDecimal profitPercent) {

    public static BacktestRunResponse from(BacktestRun run) {
        return new BacktestRunResponse(run.id(), run.strategyId(), run.status(), run.createdAt(), run.profitPercent());
    }
}
```

```java
// api/BacktestController.java
@RestController
@RequestMapping("/v1/backtests")
@RequiredArgsConstructor
@PreAuthorize(Permissions.CAN_READ)                     // quyền mặc định của controller (rules/be-keycloak-authorization-rules.md, mục 5.1)
public class BacktestController {

    private final BacktestCommandService commandService;
    private final BacktestQueryService queryService;

    @PostMapping
    @PreAuthorize(Permissions.CAN_OPERATE_RUNTIME)      // thao tác cao hơn: ghi đủ quyền ở method
    public ApiResponse<BacktestRunResponse> startBacktest(@RequestBody @Valid StartBacktestRequest request) {
        return ApiResponse.ok(commandService.startBacktest(request.toCommand()));
    }

    @PostMapping("/{runId}/cancel")
    @PreAuthorize(Permissions.CAN_OPERATE_RUNTIME)
    public ApiResponse<BacktestRunResponse> cancelBacktest(@PathVariable String runId) {
        return ApiResponse.ok(commandService.cancelBacktest(runId));
    }

    @GetMapping("/{runId}")
    public ApiResponse<BacktestRunResponse> getRun(@PathVariable String runId) {
        return ApiResponse.ok(queryService.getRun(runId));
    }
}
```

```java
// application/BacktestCommandService.java
@Service
@RequiredArgsConstructor
public class BacktestCommandService {

    private final BacktestRunRepository runRepository;
    private final BacktestRunner backtestRunner;
    private final Clock clock;

    public BacktestRunResponse startBacktest(StartBacktestCommand command) {
        Ensure.isTrue(command.range().from().isBefore(command.range().to()), "from must be before to");
        BacktestRun run = BacktestRun.queued(command.strategyId(), command.seriesKey(), command.range(), clock.instant());
        runRepository.save(BacktestRunEntity.from(run));
        backtestRunner.submit(run);
        return BacktestRunResponse.from(run);
    }

    public BacktestRunResponse cancelBacktest(String runId) {
        BacktestRun run = Ensure.found(runRepository.findById(runId), "Backtest run", runId).toDomain();
        if (run.status().isFinished()) {
            throw new ConflictException("Backtest run already finished: " + runId);
        }
        BacktestRun cancelled = run.withStatus(RunStatus.CANCELLED);
        runRepository.save(BacktestRunEntity.from(cancelled));
        backtestRunner.requestCancel(runId);
        return BacktestRunResponse.from(cancelled);
    }
}
```

```java
// application/BacktestQueryService.java
@Service
@RequiredArgsConstructor
public class BacktestQueryService {

    private final BacktestRunRepository runRepository;

    public BacktestRunResponse getRun(String runId) {
        BacktestRun run = Ensure.found(runRepository.findById(runId), "Backtest run", runId).toDomain();
        return BacktestRunResponse.from(run);
    }
}
```

```java
// infrastructure/persistence/BacktestRunEntity.java
@Document("backtest_runs")
@Getter
@Setter
public class BacktestRunEntity {

    @Id
    private String id;
    private String strategyId;
    private String symbol;
    private Timeframe timeframe;
    private Instant rangeFrom;
    private Instant rangeTo;
    private RunStatus status;
    private Instant createdAt;
    private BigDecimal profitPercent;

    public static BacktestRunEntity from(BacktestRun run) {
        BacktestRunEntity entity = new BacktestRunEntity();
        entity.setId(run.id());
        entity.setStrategyId(run.strategyId());
        entity.setSymbol(run.seriesKey().symbol());
        entity.setTimeframe(run.seriesKey().timeframe());
        entity.setRangeFrom(run.range().from());
        entity.setRangeTo(run.range().to());
        entity.setStatus(run.status());
        entity.setCreatedAt(run.createdAt());
        entity.setProfitPercent(run.profitPercent());
        return entity;
    }

    public BacktestRun toDomain() {
        SeriesKey seriesKey = new SeriesKey(DataSource.BINANCE, MarketType.FUTURES, symbol, timeframe);
        return new BacktestRun(id, strategyId, seriesKey, new TimeRange(rangeFrom, rangeTo), status, createdAt, profitPercent);
    }
}
```

```java
// infrastructure/persistence/BacktestRunRepository.java
public interface BacktestRunRepository extends MongoRepository<BacktestRunEntity, String>, BacktestRunRepositoryCustom {

    List<BacktestRunEntity> findByStatus(RunStatus status);
}
```

---

## 12. Checklist review

**Core lib**
- [ ] Pom chỉ có parent + `core-starter` + thành phần cần dùng, không ghi version; không `@ComponentScan` core; không `extends` class base để lấy bean
- [ ] Trả `ApiResponse` / `PageResponse` của core; lỗi đi qua exception chuẩn + `GlobalExceptionHandler` của core
- [ ] Mã lỗi riêng nằm trong `<Service>ErrorCode` của service; không thêm nghiệp vụ, key, topic, mã riêng vào core
- [ ] Cache chỉ khi có luồng đọc nóng; tên cache là hằng trong service (dùng chung ≥ 2 service mới vào core)

**Cấu trúc**
- [ ] Class nằm đúng tầng và đúng package ở bảng 2.2
- [ ] Không import ngược chiều; không trả `Entity` ra API; không dùng repository của module khác
- [ ] Không quá 10 class cùng cấp; không lớp chỉ chuyển tiếp (kể cả `…Storage` bọc repository)
- [ ] Mỗi tài nguyên một endpoint danh sách có phân trang

**Đặt tên**
- [ ] Hậu tố class đúng bảng 4.1; tên trung lập nếu dùng chung nhiều nhà cung cấp
- [ ] Method dùng động từ ở bảng 5.1; `get` ném lỗi, `find` trả `Optional`; không dùng tên bị cấm
- [ ] Boolean `is/has/can/should`; hằng có đơn vị

**Kích thước & tách method**
- [ ] Method ≤ 40 dòng, class ≤ 400 dòng, ≤ 4 tham số, ≤ 7 dependency
- [ ] Không đoạn code lặp lần thứ 3; util đặt đúng chỗ và có test

**Dễ đọc & an toàn**
- [ ] Trạng thái / loại / chế độ là `enum`; dữ liệu có hình dạng là `record`
- [ ] Không 3 ngôi lồng, không 3 ngôi để làm việc; điều kiện dài có tên
- [ ] Không `catch → null`, không mặc định ẩn; log lỗi kèm exception
- [ ] Comment nói "tại sao"; không code bị comment; TODO có tên + ngày + ticket
- [ ] Mapping viết tay bằng `from` / `to`, không copy bằng reflection
- [ ] Job nền qua executor có giới hạn; không I/O từng phần tử trong vòng lặp lớn; ID do server sinh

**Thư viện bên thứ ba**
- [ ] Gọi API qua `@FeignClient` hoặc `RestClient.Builder` của core, không tự tạo HTTP client (mục 9.1)
- [ ] Không file nào ngoài `integrations/` import thư viện ngoài (ArchUnit ở mục 10.8 pass)
- [ ] Port đặt tên theo nghiệp vụ, vào/ra bằng kiểu của mình, không lộ kiểu thư viện
- [ ] Adapter dịch exception thư viện sang exception của mình; có test adapter riêng

**Spring**
- [ ] Constructor injection; `@Transactional` chỉ khi ghi nhiều document; `@ConfigurationProperties` thay `@Value`
- [ ] Thời điểm là `Instant`; không log secret / token; không tự log body API (core đã log)
- [ ] Không dùng `ObjectMapper` trong `modules/`; JSON thủ công đi qua `JsonCodec`
- [ ] Controller không try/catch; lỗi đi qua `GlobalExceptionHandler`
- [ ] Có unit test cho domain và service mới / đã sửa
