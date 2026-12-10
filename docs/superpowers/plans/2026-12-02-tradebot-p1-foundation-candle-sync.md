# Tradebot P1 — Nền tảng và đồng bộ nến REST — Implementation Plan

> **Đã thay thế (2026-12-04).** Plan thay thế là `2026-12-04-tradebot-p0-marketdata.md` (phần marketdata, giữ code Task 1–10 đã làm), sau đó là `2026-12-04-tradebot-p1-rule-signal.md`. Plan này chỉ còn để tham khảo, không thực thi.

> **Lệch với spec hiện tại (ghi chú 2026-12-04).** Plan này viết theo thiết kế r4 (đã xoá; nay là `docs/superpowers/specs/tradebot/trade-bot-mcrs/`) và core-lib `0.0.41`: handler lỗi và `ApiResponse` riêng, lỗi RFC 7807, role chữ thường `trade_bot_*`, Redis trong test E2E, endpoint `/internal/v1/candles/sync` riêng thay vì `tick`. Phần đã code cần chuyển sang core Java 1.0.0 theo `docs/standards/specs/trade-bot-mcrs-migration.md` (plan `2026-12-04-trade-bot-mcrs-migration.md`). Không làm tiếp phần chưa code theo plan này; đọc spec mới trước.


> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Dựng nền `common/` theo `be-code-structure-rules.md` và module `marketdata` đủ để admin thêm coin, job gọi `POST /internal/v1/candles/sync` để tải tiếp nến M15 đã đóng từ Binance USDT-M, dò và đánh dấu chỗ trống, trả 503 đúng quy ước.

**Architecture:** Spring Boot 3.5 trong `services/trade-bot-mcrs`, package gốc `com.lamld.tradebotmcrs`. Module `marketdata` chia `api / application / domain / infrastructure`; logic thuần (gộp nến vào bucket ngày, chính sách 503) nằm ở `domain`, không import Spring. Binance được gọi qua port `MarketDataProvider`; adapter duy nhất là `integrations/binance/BinanceKlineProvider` (JDK `HttpClient`) với bộ giới hạn weight dùng chung. Lỗi API mới trả ProblemDetail theo `docs/api-contracts/v1-common-profile.yaml`.

**Tech Stack:** Java 21, Spring Boot 3.5, Spring Data MongoDB, core-lib `develop-tool-core-lib` (Keycloak JWT, `hasRole('...')`), JUnit 5, Mockito, AssertJ, ArchUnit 1.3, WireMock 3.9, Testcontainers (MongoDB 7, Redis 7), Awaitility. Test E2E (Task 17) cần Docker.

**Tài liệu bắt buộc đã đọc (cổng ở `services/trade-bot-mcrs/CLAUDE.md`):** `docs/note/be-code-structure-rules.md`; `docs/superpowers/specs/2026-12-02-tradebot-design.md` (r4); lộ trình `docs/superpowers/plans/2026-12-02-tradebot-roadmap.md`. Nhánh: `feature/20261202_tradebot_service` ở repo cha và submodule.

---

## Quy ước chung cho mọi task

- Mọi đường dẫn tính từ `services/trade-bot-mcrs/`. Lệnh chạy trong Git Bash tại thư mục đó.
- Chạy một test: `./mvnw -o -q test -Dtest=<TenClassTest>`. Chạy hết: `./mvnw -o test`. (`-o` vì core-lib lấy từ `~/.m2`, đã có bản 0.0.41.)
- File UTF-8 không BOM. Comment tiếng Việt có dấu, log tiếng Anh dạng `EVENT key=value`.
- Commit trong submodule, message kết thúc bằng dòng `Co-Authored-By` theo cấu hình phiên làm việc.
- Role trong code là chữ thường như core-lib: `trade_bot_job`, `trade_bot_ai`, `trade_bot_admin`.
- Module cũ `secret`, `tradingconfig` giữ nguyên (vẫn dùng `BaseService`/`BaseResponse` của core-lib). `ApiExceptionHandler` mới chỉ áp cho controller có `@ProblemDetailApi`, nên lỗi của module cũ vẫn đi qua handler của core-lib.

## Phạm vi P1 và phần để lại

| Có trong P1 | Để lại |
|---|---|
| `instruments`: thêm (`POST /v1/admin/instruments`), sửa (`PATCH`), liệt kê (`GET /v1/instruments`) | Nhận coin đã gỡ qua kho file, `resync`, nạp CSV → P2 |
| Sync tiếp coin `READY` (10.7), dò chỗ trống 3 ngày, `gapsConfirmed`, chuyển `DELISTED` (10.5) | Tải lịch sử, chuyển `NEW → READY` → P2. Trong P1 coin `NEW` chỉ trả `BACKFILLING` |
| `candles_m15` bucket ngày, `n`/`rev` idempotent (7.2), chỗ nối kho file/API (10.8) | `candles_live`, websocket → P2 |
| Giới hạn weight, 429/418, retry mạng (10.9) | Audit log thay đổi instrument → P4 |
| Mã HTTP 503 của sync (10.3) | Endpoint `tick` → P4 |
| | `progress` của coin `BACKFILLING`, trạng thái `BACKFILL_STARTED` → P2 |
| | Cập nhật `SeriesCache` sau sync (10.7 bước 5) → P3 |
| | Ghi `actor` vào log/`audit_log` (14) → P4; metric `tradebot_instrument_sync_error`, metric 429/418 (10.3, 10.9) → P6 |

Khác biệt nhỏ so với thiết kế, ghi lại để không ai thắc mắc:
- Khoá cấu hình `tradebot.sync.failRatioFor503` đặt tên là `tradebot.sync.max-fail-ratio` (binding của Spring không đọc được tên có số ở cuối theo kiểu kebab dễ nhầm).
- Chạy song song theo coin dùng executor giới hạn `candleSyncExecutor` (16 thread) thay vì virtual thread không giới hạn, theo mục 8.8 của file quy tắc.
- `candles_m15` có thêm trường `version` (optimistic locking) để WS, sync và backfill ghi cùng ngày không đè nhau.
- `ExchangeStatus` có thêm giá trị `OTHER` cho trạng thái lạ của sàn (ví dụ `DELIVERING`); được coi như không giao dịch.
- Port tới sàn là `MarketDataProvider` (theo mục 17 r3), không phải `CandleSource.fetchM15(symbol, from, toExclusive)` ở mục 10.4. Port trả cả nến đang chạy; service lọc theo `serverTime` lấy một lần cho cả request (10.7 bước 2). Adapter tên `BinanceKlineProvider` (mục 17), không phải `BinanceUmRestClient` (10.9). `CsvCandleSource` → P2. Thiết kế r4 đã sửa mục 10.4, 10.9 cho khớp.
- Mục 10.7 ghi `limit=1000` "tốn weight 1", nhưng theo 10.9 `limit=1000` tốn weight 5. Plan tính `limit` theo số nến dự kiến (thường 1–3 → weight 1), đúng ước lượng ở 10.13.
- Ghi `candles_m15` bằng đọc – sửa – ghi cả document có optimistic locking, thay vì `$set` theo vị trí (7.2 là **[Đề xuất]**). Lý do: tính `rev` (chỉ tăng khi giá trị đổi) và chặn ghi đè ngày ARCHIVE cần đọc dữ liệu cũ.
- `error` của từng coin là tên `ErrorCode` (`EXTERNAL_RATE_LIMITED`, `SYNC_TIMEOUT`…), không phải `RATE_LIMITED`, `TIMEOUT` như ví dụ ở 10.3/10.9, để một coin lỗi và ProblemDetail dùng cùng bộ mã.
- `instruments` trong request sync là id đầy đủ `BINANCE_UM:BTCUSDT` (cùng dạng với `results[].instrument`), không phải symbol trần.
- `syncState.lastError` là enum `ErrorCode` (quy tắc 4.3). Khi P2 cần ghi tên file lỗi checksum thì thêm trường `lastErrorDetail`.
- Chưa có trường `session` (7.1): chỉ dành cho cổ phiếu, hiện mọi coin là 24x7.
- `exchange.refreshedAt` là lúc sync ghi, không phải lúc tải `exchangeInfo` (bản cache có thể cũ tới 6 giờ).
- Handler lỗi tên `ApiExceptionHandler`, không phải `GlobalExceptionHandler` như mục 8.5/17 và quy tắc mục 9: core-lib đã có bean `globalExceptionHandler`, đặt trùng tên sẽ làm app không khởi động. Hai advice cùng tồn tại; advice mới chỉ áp cho controller `@ProblemDetailApi`.
- `ErrorCode` mang HTTP status dạng `int` thay vì `HttpStatus` của Spring (quy tắc 8.7), để `domain` dùng được mà không import Spring. `ExternalServiceException` nhận cả mã 503 (bị giới hạn/chặn) chứ không chỉ 502.

## Sơ đồ file

```
pom.xml                                                   (sửa: bỏ Binance SDK, thêm ArchUnit, WireMock, Testcontainers)
src/main/resources/application.yml                        (sửa: khối tradebot.*)
src/main/java/com/lamld/tradebotmcrs/
├── TradeBotMcrsApplication.java                          (sửa: @ConfigurationPropertiesScan)
├── common/
│   ├── api/        ApiResponse, ProblemDetailApi, FieldErrorItem, ApiExceptionHandler
│   ├── error/      ErrorCode, AppException, NotFoundException, ValidationException, ConflictException,
│   │               ExternalServiceException, DependencyUnavailableException
│   ├── config/     ClockConfig, ExecutorConfig
│   ├── security/   Permissions
│   └── util/       TextUtils (mới), Ensure (sửa: thêm found(…, resource, id), isTrue)
├── integrations/binance/
│   ├── BinanceProperties, BinanceWeightLimiter, BinanceKlineProvider
└── modules/marketdata/
    ├── api/                 InstrumentAdminController, InstrumentController, CandleInternalController
    │   ├── request/         CreateInstrumentRequest, UpdateInstrumentRequest, SyncCandlesRequest
    │   └── response/        InstrumentResponse, CandleSyncResponse, InstrumentSyncItem
    ├── application/         InstrumentCommandService, InstrumentQueryService, CandleCommandService,
    │   │                    CandleQueryService, CandleSyncCommandService
    │   └── command/         CreateInstrumentCommand, UpdateInstrumentCommand, SyncCandlesCommand
    ├── domain/
    │   ├── type/            Timeframe, MarketSource, CandleOrigin, SyncStatus, ExchangeStatus, AssetClass, ContractType
    │   ├── model/           InstrumentId, Candle, CandleSlot, Instrument, ExchangeInfo, SyncState, TradingCosts,
    │   │   │                InstrumentFilter, UpsertSummary
    │   │   └── exchange/    MarketDataProvider (port), CandleQuery, ExchangeSymbol
    │   ├── series/          CandleValidator, DayBucket, MergeResult
    │   └── sync/            InstrumentSyncStatus, InstrumentSyncResult, CandleSyncResult, SyncFailurePolicy
    └── infrastructure/
        ├── persistence/     InstrumentEntity, ExchangeDocument, SyncStateDocument, InstrumentRepository,
        │                    InstrumentRepositoryCustom, InstrumentRepositoryImpl, CandleDayEntity, CandleDayRepository
        └── config/          SyncProperties
src/test/java/com/lamld/tradebotmcrs/
├── ArchitectureRulesTest.java
├── testsupport/MutableClock.java
├── common/api/ApiExceptionHandlerTest.java, ProblemDetailJacksonConfigTest.java
├── e2e/support/TestJwtIssuer.java, BinanceStubs.java, ApiClient.java
├── e2e/E2eTestBase.java
├── e2e/SecurityE2eTest.java, ApiContractE2eTest.java, InstrumentAdminE2eTest.java
├── e2e/CandleSyncE2eTest.java, CandleSyncFailureE2eTest.java, BinanceRateLimitE2eTest.java
├── common/util/TextUtilsTest.java, EnsureTest.java (sửa)
├── integrations/binance/BinanceWeightLimiterTest.java, BinanceKlineProviderTest.java
└── modules/marketdata/
    ├── domain/type/TimeframeTest.java, CandleOriginTest.java
    ├── domain/model/InstrumentIdTest.java, CandleSlotTest.java, InstrumentTest.java
    ├── domain/series/CandleValidatorTest.java, DayBucketTest.java
    ├── domain/sync/SyncFailurePolicyTest.java
    ├── infrastructure/persistence/CandleDayEntityMongoTest.java, InstrumentRepositoryImplMongoTest.java
    ├── application/CandleCommandServiceTest.java, InstrumentCommandServiceTest.java, CandleSyncCommandServiceTest.java
    └── api/InstrumentAdminControllerTest.java, CandleInternalControllerTest.java
```

---

### Task 1: Dependency

**Files:**
- Modify: `pom.xml`

- [ ] **Step 1: Bỏ Binance SDK, thêm thư viện test**

Xoá khối:
```xml
        <dependency>
            <groupId>io.github.binance</groupId>
            <artifactId>binance-derivatives-trading-usds-futures</artifactId>
            <version>11.0.0</version>
        </dependency>
```
Thêm ngay trước khối `spring-boot-starter-test`:
```xml
        <dependency>
            <groupId>com.tngtech.archunit</groupId>
            <artifactId>archunit-junit5</artifactId>
            <version>1.3.0</version>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.wiremock</groupId>
            <artifactId>wiremock-standalone</artifactId>
            <version>3.9.1</version>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.testcontainers</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.testcontainers</groupId>
            <artifactId>mongodb</artifactId>
            <scope>test</scope>
        </dependency>
```

- [ ] **Step 2: Kiểm tra không còn code dùng SDK và test cũ vẫn pass**

Run: `grep -rn "com.binance" src || echo "no usage"` → Expected: `no usage`
Run: `./mvnw test` (lần đầu không có `-o` để tải ArchUnit/WireMock/Testcontainers)
Expected: `BUILD SUCCESS`, 4 class test cũ pass.

- [ ] **Step 3: Commit**
```bash
git add pom.xml
git commit -m "build(trade-bot): drop binance sdk, add archunit wiremock testcontainers"
```

---

### Task 2: `common/error` và `Ensure`

**Files:**
- Create: `src/main/java/com/lamld/tradebotmcrs/common/error/ErrorCode.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/common/error/AppException.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/common/error/NotFoundException.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/common/error/ValidationException.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/common/error/ConflictException.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/common/error/ExternalServiceException.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/common/error/DependencyUnavailableException.java`
- Modify: `src/main/java/com/lamld/tradebotmcrs/common/util/Ensure.java`
- Test: `src/test/java/com/lamld/tradebotmcrs/common/util/EnsureTest.java`

- [ ] **Step 1: Viết test thất bại cho `Ensure` mới** — thêm vào cuối class `EnsureTest` (giữ test cũ):

```java
    @Test
    void foundWithResourceThrowsNotFoundException() {
        assertThatThrownBy(() -> Ensure.found(Optional.empty(), "Instrument", "BINANCE_UM:XYZUSDT"))
                .isInstanceOf(com.lamld.tradebotmcrs.common.error.NotFoundException.class)
                .hasMessage("Instrument not found: BINANCE_UM:XYZUSDT");
    }

    @Test
    void isTrueThrowsValidationExceptionWhenFalse() {
        assertThatThrownBy(() -> Ensure.isTrue(false, "from must be before to"))
                .isInstanceOf(com.lamld.tradebotmcrs.common.error.ValidationException.class)
                .hasMessage("from must be before to");
    }
```
(Thêm import `static org.assertj.core.api.Assertions.assertThatThrownBy` và `java.util.Optional` nếu file chưa có.)

- [ ] **Step 2: Chạy để thấy lỗi compile**

Run: `./mvnw -o -q test -Dtest=EnsureTest` → Expected: FAIL, `cannot find symbol ... NotFoundException`.

- [ ] **Step 3: Tạo các class lỗi**

`ErrorCode.java`:
```java
package com.lamld.tradebotmcrs.common.error;

/** Mã lỗi máy đọc được kèm HTTP status. Không import Spring để domain dùng được. */
public enum ErrorCode {
    VALIDATION_FAILED(400),
    FORBIDDEN(403),
    NOT_FOUND(404),
    SYMBOL_NOT_FOUND(404),
    CONFLICT(409),
    INTERNAL_ERROR(500),
    BACKFILL_FAILED(500),
    EXTERNAL_SERVICE_FAILED(502),
    EXTERNAL_RATE_LIMITED(503),
    EXTERNAL_IP_BANNED(503),
    DEPENDENCY_UNAVAILABLE(503),
    SYNC_TIMEOUT(504);

    private final int httpStatus;

    ErrorCode(int httpStatus) {
        this.httpStatus = httpStatus;
    }

    public int httpStatus() {
        return httpStatus;
    }
}
```

`AppException.java`:
```java
package com.lamld.tradebotmcrs.common.error;

import java.util.Objects;
import java.util.Optional;

/** Gốc của mọi lỗi nghiệp vụ trong code mới; ApiExceptionHandler đổi thành ProblemDetail. */
public abstract class AppException extends RuntimeException {

    private final ErrorCode errorCode;
    private final transient Object payload;

    protected AppException(ErrorCode errorCode, String message, Object payload, Throwable cause) {
        super(message, cause);
        this.errorCode = Objects.requireNonNull(errorCode, "errorCode");
        this.payload = payload;
    }

    public ErrorCode errorCode() {
        return errorCode;
    }

    /** Dữ liệu đi kèm lỗi, ví dụ kết quả sync từng coin khi trả 503. Được ghi vào thuộc tính "result" của ProblemDetail. */
    public Optional<Object> payload() {
        return Optional.ofNullable(payload);
    }
}
```

`NotFoundException.java`:
```java
package com.lamld.tradebotmcrs.common.error;

public class NotFoundException extends AppException {

    public NotFoundException(String resource, Object id) {
        this(ErrorCode.NOT_FOUND, resource + " not found: " + id);
    }

    public NotFoundException(ErrorCode errorCode, String message) {
        super(errorCode, message, null, null);
    }
}
```

`ValidationException.java`:
```java
package com.lamld.tradebotmcrs.common.error;

public class ValidationException extends AppException {

    public ValidationException(String message) {
        super(ErrorCode.VALIDATION_FAILED, message, null, null);
    }
}
```

`ConflictException.java`:
```java
package com.lamld.tradebotmcrs.common.error;

public class ConflictException extends AppException {

    public ConflictException(String message) {
        super(ErrorCode.CONFLICT, message, null, null);
    }

    public ConflictException(String message, Throwable cause) {
        super(ErrorCode.CONFLICT, message, null, cause);
    }
}
```

`ExternalServiceException.java`:
```java
package com.lamld.tradebotmcrs.common.error;

/** Hệ thống ngoài lỗi. errorCode phân biệt lỗi chung (502) với bị giới hạn/chặn (503). */
public class ExternalServiceException extends AppException {

    public ExternalServiceException(ErrorCode errorCode, String message, Throwable cause) {
        super(errorCode, message, null, cause);
    }
}
```

`DependencyUnavailableException.java`:
```java
package com.lamld.tradebotmcrs.common.error;

/** Trả 503 để job-service retry. payload là kết quả từng phần (có thể null). */
public class DependencyUnavailableException extends AppException {

    public DependencyUnavailableException(String message, Object payload, Throwable cause) {
        super(ErrorCode.DEPENDENCY_UNAVAILABLE, message, payload, cause);
    }
}
```

- [ ] **Step 4: Thêm hai method vào `Ensure`** (giữ nguyên hai method cũ vì module `secret`/`tradingconfig` đang dùng). Thêm import `com.lamld.tradebotmcrs.common.error.NotFoundException`, `com.lamld.tradebotmcrs.common.error.ValidationException` và:

```java
    /** Ensure.found(repository.findById(id), "Instrument", id) → giá trị, hoặc NotFoundException (404). */
    public static <T> T found(Optional<T> value, String resource, Object id) {
        return value.orElseThrow(() -> new NotFoundException(resource, id));
    }

    /** Ensure.isTrue(from.isBefore(to), "from must be before to"); sai → ValidationException (400). */
    public static void isTrue(boolean condition, String message) {
        if (!condition) {
            throw new ValidationException(message);
        }
    }
```
Sửa Javadoc đầu class thành: `/** Kiểm tra ngắn gọn. Hai method đầu dùng BusinessException cho module cũ; method mới dùng exception ở common/error. */`

- [ ] **Step 5: Chạy test** — Run: `./mvnw -o -q test -Dtest=EnsureTest` → Expected: PASS.

- [ ] **Step 6: Commit**
```bash
git add src/main/java/com/lamld/tradebotmcrs/common src/test/java/com/lamld/tradebotmcrs/common
git commit -m "feat(trade-bot): add app exception hierarchy and ensure helpers"
```

---

### Task 3: `common/api` — `ApiResponse` và ProblemDetail

**Files:**
- Create: `src/main/java/com/lamld/tradebotmcrs/common/api/ApiResponse.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/common/api/ProblemDetailApi.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/common/api/FieldErrorItem.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/common/api/ApiExceptionHandler.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/common/api/ProblemDetailJacksonConfig.java`
- Test: `src/test/java/com/lamld/tradebotmcrs/common/api/ApiExceptionHandlerTest.java`
- Test: `src/test/java/com/lamld/tradebotmcrs/common/api/ProblemDetailJacksonConfigTest.java`

- [ ] **Step 1: Viết test thất bại**

```java
package com.lamld.tradebotmcrs.common.api;

import com.lamld.tradebotmcrs.common.error.DependencyUnavailableException;
import com.lamld.tradebotmcrs.common.error.NotFoundException;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import org.junit.jupiter.api.Test;
import org.springframework.dao.DataAccessResourceFailureException;
import org.springframework.http.MediaType;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

class ApiExceptionHandlerTest {

    private final MockMvc mockMvc = MockMvcBuilders.standaloneSetup(new FailingController())
            .setControllerAdvice(new ApiExceptionHandler())
            .build();

    @Test
    void dependencyUnavailableBecomesProblemDetailWithPayload() throws Exception {
        mockMvc.perform(get("/test/unavailable").header("X-Correlation-Id", "corr-1"))
                .andExpect(status().isServiceUnavailable())
                .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_PROBLEM_JSON))
                .andExpect(jsonPath("$.type").value("https://api.devtool.local/problems/dependency-unavailable"))
                .andExpect(jsonPath("$.title").value("Service Unavailable"))
                .andExpect(jsonPath("$.status").value(503))
                .andExpect(jsonPath("$.detail").value("exchange down"))
                .andExpect(jsonPath("$.instance").value("/test/unavailable"))
                .andExpect(jsonPath("$.errorCode").value("DEPENDENCY_UNAVAILABLE"))
                .andExpect(jsonPath("$.correlationId").value("corr-1"))
                .andExpect(jsonPath("$.result.failed").value(3));
    }

    @Test
    void notFoundIs404AndGetsGeneratedCorrelationId() throws Exception {
        mockMvc.perform(get("/test/missing"))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.errorCode").value("NOT_FOUND"))
                .andExpect(jsonPath("$.correlationId").isNotEmpty());
    }

    @Test
    void invalidBodyListsFieldErrors() throws Exception {
        mockMvc.perform(post("/test/body").contentType(MediaType.APPLICATION_JSON).content("{}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.errorCode").value("VALIDATION_FAILED"))
                .andExpect(jsonPath("$.fieldErrors[0].field").value("name"))
                .andExpect(jsonPath("$.fieldErrors[0].code").value("INVALID"));
    }

    @Test
    void databaseFailureIs503() throws Exception {
        mockMvc.perform(get("/test/database"))
                .andExpect(status().isServiceUnavailable())
                .andExpect(jsonPath("$.errorCode").value("DEPENDENCY_UNAVAILABLE"));
    }

    @Test
    void accessDeniedIs403ProblemDetail() throws Exception {
        mockMvc.perform(get("/test/forbidden"))
                .andExpect(status().isForbidden())
                .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_PROBLEM_JSON))
                .andExpect(jsonPath("$.type").value("https://api.devtool.local/problems/forbidden"))
                .andExpect(jsonPath("$.errorCode").value("FORBIDDEN"));
    }

    @Test
    void unreadableBodyIs400() throws Exception {
        mockMvc.perform(post("/test/body").contentType(MediaType.APPLICATION_JSON).content("{\"name\":"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.errorCode").value("VALIDATION_FAILED"));
    }

    @Test
    void parameterWithWrongTypeIs400() throws Exception {
        mockMvc.perform(get("/test/typed").param("count", "abc"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.errorCode").value("VALIDATION_FAILED"))
                .andExpect(jsonPath("$.detail").value("Parameter 'count' has an invalid value"));
    }

    @Test
    void missingParameterIs400() throws Exception {
        mockMvc.perform(get("/test/typed"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.errorCode").value("VALIDATION_FAILED"));
    }

    @Test
    void unexpectedErrorIs500WithoutInternalMessage() throws Exception {
        mockMvc.perform(get("/test/crash"))
                .andExpect(status().isInternalServerError())
                .andExpect(jsonPath("$.errorCode").value("INTERNAL_ERROR"))
                .andExpect(jsonPath("$.detail").value("Unexpected error"));
    }

    @ProblemDetailApi
    @RestController
    static class FailingController {

        @GetMapping("/test/unavailable")
        String unavailable() {
            throw new DependencyUnavailableException("exchange down", new FailurePayload(3), null);
        }

        @GetMapping("/test/missing")
        String missing() {
            throw new NotFoundException("Instrument", "BINANCE_UM:XYZUSDT");
        }

        @GetMapping("/test/database")
        String database() {
            throw new DataAccessResourceFailureException("mongo down");
        }

        @PostMapping("/test/body")
        String body(@RequestBody @Valid NamedBody body) {
            return body.name();
        }

        @GetMapping("/test/forbidden")
        String forbidden() {
            throw new AccessDeniedException("missing role");
        }

        @GetMapping("/test/typed")
        String typed(@RequestParam int count) {
            return String.valueOf(count);
        }

        @GetMapping("/test/crash")
        String crash() {
            throw new IllegalStateException("internal state that must not leak");
        }
    }

    record FailurePayload(int failed) {
    }

    record NamedBody(@NotBlank String name) {
    }
}
```

- [ ] **Step 2: Chạy để thấy lỗi** — Run: `./mvnw -o -q test -Dtest=ApiExceptionHandlerTest` → Expected: FAIL, `cannot find symbol ... ProblemDetailApi`.

- [ ] **Step 3: Viết code**

`ApiResponse.java`:
```java
package com.lamld.tradebotmcrs.common.api;

/** Vỏ response thành công thống nhất cho controller mới. Lỗi không đi qua đây mà là ProblemDetail. */
public record ApiResponse<T>(T data) {

    public static <T> ApiResponse<T> ok(T data) {
        return new ApiResponse<>(data);
    }
}
```

`ProblemDetailApi.java`:
```java
package com.lamld.tradebotmcrs.common.api;

import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

/**
 * Đánh dấu controller theo quy tắc mới: lỗi trả ProblemDetail qua ApiExceptionHandler.
 * Controller cũ (secret, tradingconfig) không gắn annotation này nên vẫn dùng handler của core-lib.
 */
@Documented
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
public @interface ProblemDetailApi {
}
```

`FieldErrorItem.java`:
```java
package com.lamld.tradebotmcrs.common.api;

/** Phần tử fieldErrors của ProblemDetail, theo FieldError trong v1-common-profile.yaml. */
public record FieldErrorItem(String field, String code, String message) {
}
```

`ApiExceptionHandler.java`:
```java
package com.lamld.tradebotmcrs.common.api;

import com.lamld.tradebotmcrs.common.error.AppException;
import com.lamld.tradebotmcrs.common.error.ErrorCode;
import jakarta.servlet.http.HttpServletRequest;
import lombok.extern.slf4j.Slf4j;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.dao.DataAccessResourceFailureException;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.MissingServletRequestParameterException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;

import java.net.URI;
import java.util.List;
import java.util.Locale;
import java.util.UUID;

/**
 * Đổi lỗi của controller @ProblemDetailApi thành ProblemDetail theo docs/api-contracts/v1-common-profile.yaml.
 * Order cao nhất để thắng GlobalExceptionHandler của core-lib (handler đó bắt cả Exception).
 * Mọi exception ném ra từ controller mới đều phải có handler ở đây; thiếu thì lỗi rơi về định dạng BaseResponse
 * của core-lib. Lỗi xảy ra trước khi chọn được controller (404 đường dẫn, 405, 415) không đi qua advice này.
 */
@Slf4j
@Order(Ordered.HIGHEST_PRECEDENCE)
@RestControllerAdvice(annotations = ProblemDetailApi.class)
public class ApiExceptionHandler {

    static final String PROBLEM_TYPE_PREFIX = "https://api.devtool.local/problems/";
    static final String CORRELATION_HEADER = "X-Correlation-Id";

    @ExceptionHandler(AppException.class)
    public ResponseEntity<ProblemDetail> handleAppException(AppException ex, HttpServletRequest request) {
        if (ex.errorCode().httpStatus() >= 500) {
            log.error("API_FAILED path={} errorCode={}", request.getRequestURI(), ex.errorCode(), ex);
        } else {
            log.warn("API_REJECTED path={} errorCode={} detail={}", request.getRequestURI(), ex.errorCode(), ex.getMessage());
        }
        ProblemDetail problem = buildProblem(ex.errorCode(), ex.getMessage(), request);
        ex.payload().ifPresent(payload -> problem.setProperty("result", payload));
        return toResponse(problem);
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<ProblemDetail> handleInvalidBody(MethodArgumentNotValidException ex, HttpServletRequest request) {
        List<FieldErrorItem> fieldErrors = ex.getBindingResult().getFieldErrors().stream()
                .map(error -> new FieldErrorItem(error.getField(), "INVALID", String.valueOf(error.getDefaultMessage())))
                .toList();
        ProblemDetail problem = buildProblem(ErrorCode.VALIDATION_FAILED, "Request body is invalid", request);
        problem.setProperty("fieldErrors", fieldErrors);
        return toResponse(problem);
    }

    @ExceptionHandler(DataAccessResourceFailureException.class)
    public ResponseEntity<ProblemDetail> handleDatabaseFailure(DataAccessResourceFailureException ex, HttpServletRequest request) {
        log.error("DATABASE_UNAVAILABLE path={}", request.getRequestURI(), ex);
        return toResponse(buildProblem(ErrorCode.DEPENDENCY_UNAVAILABLE, "Database is unavailable", request));
    }

    /** @PreAuthorize từ chối trong lúc gọi controller nên lỗi tới được advice; 401 (thiếu token) do filter của core-lib trả. */
    @ExceptionHandler(AccessDeniedException.class)
    public ResponseEntity<ProblemDetail> handleAccessDenied(AccessDeniedException ex, HttpServletRequest request) {
        log.warn("API_FORBIDDEN path={}", request.getRequestURI());
        return toResponse(buildProblem(ErrorCode.FORBIDDEN, "Access denied", request));
    }

    /** JSON hỏng, sai kiểu, enum không tồn tại (ví dụ "source":"NASDAQ"). */
    @ExceptionHandler(HttpMessageNotReadableException.class)
    public ResponseEntity<ProblemDetail> handleUnreadableBody(HttpMessageNotReadableException ex, HttpServletRequest request) {
        log.warn("API_REJECTED path={} errorCode={} detail=unreadable body", request.getRequestURI(), ErrorCode.VALIDATION_FAILED);
        return toResponse(buildProblem(ErrorCode.VALIDATION_FAILED, "Request body is unreadable", request));
    }

    @ExceptionHandler(MethodArgumentTypeMismatchException.class)
    public ResponseEntity<ProblemDetail> handleTypeMismatch(MethodArgumentTypeMismatchException ex, HttpServletRequest request) {
        String detail = "Parameter '" + ex.getName() + "' has an invalid value";
        log.warn("API_REJECTED path={} errorCode={} detail={}", request.getRequestURI(), ErrorCode.VALIDATION_FAILED, detail);
        return toResponse(buildProblem(ErrorCode.VALIDATION_FAILED, detail, request));
    }

    @ExceptionHandler(MissingServletRequestParameterException.class)
    public ResponseEntity<ProblemDetail> handleMissingParameter(MissingServletRequestParameterException ex, HttpServletRequest request) {
        String detail = "Parameter '" + ex.getParameterName() + "' is required";
        log.warn("API_REJECTED path={} errorCode={} detail={}", request.getRequestURI(), ErrorCode.VALIDATION_FAILED, detail);
        return toResponse(buildProblem(ErrorCode.VALIDATION_FAILED, detail, request));
    }

    /** Lỗi không lường trước: log đủ stacktrace, response không lộ message nội bộ. */
    @ExceptionHandler(Exception.class)
    public ResponseEntity<ProblemDetail> handleUnexpected(Exception ex, HttpServletRequest request) {
        log.error("API_UNEXPECTED_ERROR path={}", request.getRequestURI(), ex);
        return toResponse(buildProblem(ErrorCode.INTERNAL_ERROR, "Unexpected error", request));
    }

    private static ProblemDetail buildProblem(ErrorCode errorCode, String detail, HttpServletRequest request) {
        HttpStatus status = HttpStatus.valueOf(errorCode.httpStatus());
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(status, detail);
        problem.setType(URI.create(PROBLEM_TYPE_PREFIX + errorCode.name().toLowerCase(Locale.ROOT).replace('_', '-')));
        problem.setTitle(status.getReasonPhrase());
        problem.setInstance(URI.create(request.getRequestURI()));
        problem.setProperty("errorCode", errorCode.name());
        problem.setProperty("correlationId", resolveCorrelationId(request));
        return problem;
    }

    private static String resolveCorrelationId(HttpServletRequest request) {
        String header = request.getHeader(CORRELATION_HEADER);
        return header == null || header.isBlank() ? UUID.randomUUID().toString() : header;
    }

    private static ResponseEntity<ProblemDetail> toResponse(ProblemDetail problem) {
        return ResponseEntity.status(problem.getStatus())
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .body(problem);
    }
}
```

`ProblemDetailJacksonConfig.java`:
```java
package com.lamld.tradebotmcrs.common.api;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.ProblemDetail;
import org.springframework.http.converter.json.ProblemDetailJacksonMixin;

/**
 * ObjectMapper của core-lib (ObjectMapperConfig) tạo bằng new ObjectMapper(), không qua Jackson2ObjectMapperBuilder,
 * nên thiếu mixin của Spring cho ProblemDetail: errorCode, correlationId, result… bị ghi lồng trong "properties"
 * thay vì ở gốc như v1-common-profile.yaml. MockMvc standalone tự có mixin nên chỉ test E2E (Task 17) bắt được lỗi này.
 */
@Configuration
public class ProblemDetailJacksonConfig {

    public ProblemDetailJacksonConfig(ObjectMapper objectMapper) {
        registerProblemDetailMixIn(objectMapper);
    }

    static void registerProblemDetailMixIn(ObjectMapper objectMapper) {
        objectMapper.addMixIn(ProblemDetail.class, ProblemDetailJacksonMixin.class);
    }
}
```

`ProblemDetailJacksonConfigTest.java`:
```java
package com.lamld.tradebotmcrs.common.api;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.http.ProblemDetail;

import static org.assertj.core.api.Assertions.assertThat;

class ProblemDetailJacksonConfigTest {

    @Test
    void problemDetailPropertiesAreWrittenAtTopLevel() throws Exception {
        // Giống ObjectMapperConfig của core-lib: ObjectMapper trơn
        ObjectMapper objectMapper = new ObjectMapper();
        ProblemDetailJacksonConfig.registerProblemDetailMixIn(objectMapper);
        ProblemDetail problem = ProblemDetail.forStatus(404);
        problem.setProperty("errorCode", "NOT_FOUND");

        JsonNode json = objectMapper.readTree(objectMapper.writeValueAsString(problem));

        assertThat(json.path("errorCode").asText()).isEqualTo("NOT_FOUND");
        assertThat(json.path("status").asInt()).isEqualTo(404);
        assertThat(json.has("properties")).isFalse();
    }
}
```

- [ ] **Step 4: Chạy test** — Run: `./mvnw -o -q test -Dtest='ApiExceptionHandlerTest,ProblemDetailJacksonConfigTest'` → Expected: PASS (9 + 1 test).

- [ ] **Step 5: Commit**
```bash
git add src/main/java/com/lamld/tradebotmcrs/common/api src/test/java/com/lamld/tradebotmcrs/common/api
git commit -m "feat(trade-bot): add problem detail handler for new controllers"
```

---

### Task 4: Quyền, Clock, executor, `TextUtils`, quét properties

**Files:**
- Create: `src/main/java/com/lamld/tradebotmcrs/common/security/Permissions.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/common/config/ClockConfig.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/common/config/ExecutorConfig.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/common/util/TextUtils.java`
- Modify: `src/main/java/com/lamld/tradebotmcrs/TradeBotMcrsApplication.java`
- Test: `src/test/java/com/lamld/tradebotmcrs/common/util/TextUtilsTest.java`

- [ ] **Step 1: Test thất bại cho `TextUtils`**

```java
package com.lamld.tradebotmcrs.common.util;

import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class TextUtilsTest {

    @Test
    void normalizeCodeTrimsAndUppercases() {
        assertThat(TextUtils.normalizeCode(" btcusdt ")).isEqualTo("BTCUSDT");
    }

    @Test
    void normalizeCodeRejectsNull() {
        assertThatThrownBy(() -> TextUtils.normalizeCode(null)).isInstanceOf(NullPointerException.class);
    }
}
```
Run: `./mvnw -o -q test -Dtest=TextUtilsTest` → Expected: FAIL (`cannot find symbol TextUtils`).

- [ ] **Step 2: Viết code**

`TextUtils.java`:
```java
package com.lamld.tradebotmcrs.common.util;

import java.util.Locale;
import java.util.Objects;

public final class TextUtils {

    private TextUtils() {
    }

    /** " btcusdt " → "BTCUSDT". null → NullPointerException. */
    public static String normalizeCode(String value) {
        return Objects.requireNonNull(value, "value").trim().toUpperCase(Locale.ROOT);
    }
}
```

`Permissions.java`:
```java
package com.lamld.tradebotmcrs.common.security;

/**
 * Biểu thức @PreAuthorize dùng chung. Tên role chữ thường vì core-lib map role Keycloak thành ROLE_<tên>
 * và kiểm tra bằng hasRole('trade_bot_admin').
 */
public final class Permissions {

    public static final String TRADE_BOT_ADMIN = "hasRole('trade_bot_admin')";
    public static final String JOB_OR_ADMIN = "hasAnyRole('trade_bot_job', 'trade_bot_admin')";
    public static final String AI_OR_ADMIN = "hasAnyRole('trade_bot_ai', 'trade_bot_admin')";

    private Permissions() {
    }
}
```

`ClockConfig.java`:
```java
package com.lamld.tradebotmcrs.common.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.time.Clock;

@Configuration
public class ClockConfig {

    /** Mọi thời điểm trong hệ thống tính theo UTC; inject Clock để test cố định được giờ. */
    @Bean
    public Clock clock() {
        return Clock.systemUTC();
    }
}
```

`ExecutorConfig.java`:
```java
package com.lamld.tradebotmcrs.common.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class ExecutorConfig {

    public static final String CANDLE_SYNC_EXECUTOR = "candleSyncExecutor";

    // ~100 coin, mỗi coin 1–2 lời gọi REST ngắn; 16 thread đủ xong trong vài giây mà không dồn weight
    private static final int CANDLE_SYNC_THREADS = 16;
    private static final int CANDLE_SYNC_QUEUE_CAPACITY = 500;

    @Bean(name = CANDLE_SYNC_EXECUTOR)
    public ThreadPoolTaskExecutor candleSyncExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(CANDLE_SYNC_THREADS);
        executor.setMaxPoolSize(CANDLE_SYNC_THREADS);
        executor.setQueueCapacity(CANDLE_SYNC_QUEUE_CAPACITY);
        executor.setThreadNamePrefix("candle-sync-");
        return executor;
    }
}
```

Lưu ý: khi đã có một bean `Executor`, Spring Boot không tạo `applicationTaskExecutor` mặc định nữa. Sau Task 16, chạy `grep -rn "@Async\|@EnableAsync" src/main` để chắc rằng không có code nào đang dựa vào executor mặc định. Nếu có, thêm bean `applicationTaskExecutor` riêng.

`TradeBotMcrsApplication.java` — thêm annotation và import:
```java
package com.lamld.tradebotmcrs;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;
import org.springframework.context.annotation.ComponentScan;

@SpringBootApplication
@ConfigurationPropertiesScan("com.lamld.tradebotmcrs")
@ComponentScan({"com.lamld", "vn.devTool.core"})
public class TradeBotMcrsApplication {

  public static void main(String[] args) {
    SpringApplication.run(TradeBotMcrsApplication.class, args);
  }
}
```

- [ ] **Step 3: Chạy test** — Run: `./mvnw -o -q test -Dtest=TextUtilsTest` → Expected: PASS.

- [ ] **Step 4: Commit**
```bash
git add src/main/java/com/lamld/tradebotmcrs src/test/java/com/lamld/tradebotmcrs/common/util/TextUtilsTest.java
git commit -m "feat(trade-bot): add permissions, clock, sync executor and text utils"
```

---

### Task 5: ArchUnit — ép quy tắc cấu trúc

**Files:**
- Test: `src/test/java/com/lamld/tradebotmcrs/ArchitectureRulesTest.java`

- [ ] **Step 1: Viết test**

```java
package com.lamld.tradebotmcrs;

import com.lamld.tradebotmcrs.common.api.ProblemDetailApi;
import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;
import org.springframework.security.access.prepost.PreAuthorize;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.classes;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

/** Ép các quy tắc PHẢI của docs/note/be-code-structure-rules.md (mục 2.3, 10.8). Module cũ được miễn. */
@AnalyzeClasses(packages = "com.lamld.tradebotmcrs", importOptions = ImportOption.DoNotIncludeTests.class)
class ArchitectureRulesTest {

    private static final String[] LEGACY_MODULES = {"..modules.secret..", "..modules.tradingconfig.."};

    @ArchTest
    static final ArchRule thirdPartyOnlyInIntegrations = noClasses()
            .that().resideOutsideOfPackage("..integrations..")
            .should().dependOnClassesThat().resideInAnyPackage(
                    "java.net.http..", "com.binance..", "org.thymeleaf..", "com.networknt..")
            .allowEmptyShould(true);

    @ArchTest
    static final ArchRule domainIsPure = noClasses()
            .that().resideInAPackage("..modules..domain..")
            .should().dependOnClassesThat().resideInAnyPackage(
                    "org.springframework..", "org.bson..", "jakarta.servlet..",
                    "..modules..application..", "..modules..infrastructure..", "..modules..api..", "..integrations..")
            .allowEmptyShould(true);

    @ArchTest
    static final ArchRule apiDoesNotUseInfrastructure = noClasses()
            .that().resideInAPackage("..modules..api..").and().resideOutsideOfPackages(LEGACY_MODULES)
            .should().dependOnClassesThat().resideInAPackage("..modules..infrastructure..")
            .allowEmptyShould(true);

    @ArchTest
    static final ArchRule infrastructureDependsOnlyOnDomain = noClasses()
            .that().resideInAPackage("..modules..infrastructure..").and().resideOutsideOfPackages(LEGACY_MODULES)
            .should().dependOnClassesThat().resideInAnyPackage("..modules..application..", "..modules..api..")
            .allowEmptyShould(true);

    @ArchTest
    static final ArchRule newControllersRequireAuthorization = classes()
            .that().areAnnotatedWith(ProblemDetailApi.class)
            .should().beAnnotatedWith(PreAuthorize.class)
            .allowEmptyShould(true);
}
```

Ghi chú: thiết kế mục 17 và `services/trade-bot-mcrs/CLAUDE.md` gọi test này là `ThirdPartyIsolationTest`. Ở đây gộp quy tắc cô lập thư viện (`thirdPartyOnlyInIntegrations`) với các quy tắc phân tầng vào một class `ArchitectureRulesTest`. Khi làm task này, sửa tên trong `CLAUDE.md` mục 4 cho khớp.

- [ ] **Step 2: Chạy** — Run: `./mvnw -o -q test -Dtest=ArchitectureRulesTest` → Expected: PASS (chưa có class mới vi phạm). Các task sau chạy lại test này ở bước kiểm tra cuối.

- [ ] **Step 3: Commit**
```bash
git add src/test/java/com/lamld/tradebotmcrs/ArchitectureRulesTest.java
git commit -m "test(trade-bot): enforce layering and third-party isolation with archunit"
```

---

### Task 6: Kiểu dữ liệu của `marketdata`

**Files:**
- Create: `src/main/java/com/lamld/tradebotmcrs/modules/marketdata/domain/type/Timeframe.java`
- Create: `.../domain/type/MarketSource.java`, `CandleOrigin.java`, `SyncStatus.java`, `ExchangeStatus.java`, `AssetClass.java`, `ContractType.java` (cùng thư mục `src/main/java/com/lamld/tradebotmcrs/modules/marketdata/domain/type/`)
- Test: `src/test/java/com/lamld/tradebotmcrs/modules/marketdata/domain/type/TimeframeTest.java`, `CandleOriginTest.java`

- [ ] **Step 1: Test thất bại**

`TimeframeTest.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.type;

import org.junit.jupiter.api.Test;

import java.time.Instant;

import static org.assertj.core.api.Assertions.assertThat;

class TimeframeTest {

    @Test
    void floorAlignsToUtcBoundaries() {
        Instant time = Instant.parse("2026-12-02T05:29:59Z");
        assertThat(Timeframe.M15.floor(time)).isEqualTo(Instant.parse("2026-12-02T05:15:00Z"));
        assertThat(Timeframe.H1.floor(time)).isEqualTo(Instant.parse("2026-12-02T05:00:00Z"));
        assertThat(Timeframe.H4.floor(time)).isEqualTo(Instant.parse("2026-12-02T04:00:00Z"));
        assertThat(Timeframe.D1.floor(time)).isEqualTo(Instant.parse("2026-12-02T00:00:00Z"));
    }

    @Test
    void m15CountMatchesTimeframeLength() {
        assertThat(Timeframe.M15.m15Count()).isEqualTo(1);
        assertThat(Timeframe.H1.m15Count()).isEqualTo(4);
        assertThat(Timeframe.H4.m15Count()).isEqualTo(16);
        assertThat(Timeframe.D1.m15Count()).isEqualTo(96);
    }

    @Test
    void candleIsClosedOnlyWhenItsFullDurationHasPassed() {
        Instant openTime = Instant.parse("2026-12-02T14:45:00Z");
        assertThat(Timeframe.M15.isClosedAt(openTime, Instant.parse("2026-12-02T15:00:00Z"))).isTrue();
        assertThat(Timeframe.M15.isClosedAt(openTime, Instant.parse("2026-12-02T14:59:59.999Z"))).isFalse();
    }
}
```

`CandleOriginTest.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.type;

import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class CandleOriginTest {

    @Test
    void combiningDifferentOriginsGivesMixed() {
        assertThat(CandleOrigin.API.combine(CandleOrigin.API)).isEqualTo(CandleOrigin.API);
        assertThat(CandleOrigin.ARCHIVE.combine(CandleOrigin.WS)).isEqualTo(CandleOrigin.MIXED);
        assertThat(CandleOrigin.MIXED.combine(CandleOrigin.API)).isEqualTo(CandleOrigin.MIXED);
    }
}
```
Run: `./mvnw -o -q test -Dtest='TimeframeTest,CandleOriginTest'` → Expected: FAIL (compile).

- [ ] **Step 2: Viết code**

`Timeframe.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.type;

import java.time.Duration;
import java.time.Instant;

/** Khung thời gian. Chỉ lưu M15; khung lớn dựng từ M15, căn mốc theo UTC (D1 từ 00:00, H4 từ 00:00, 04:00…). */
public enum Timeframe {
    M15(15),
    H1(60),
    H4(240),
    D1(1440);

    private final int minutes;

    Timeframe(int minutes) {
        this.minutes = minutes;
    }

    public Duration duration() {
        return Duration.ofMinutes(minutes);
    }

    /** Số nến M15 trong một nến của khung này: H1 → 4, D1 → 96. */
    public int m15Count() {
        return minutes / M15.minutes;
    }

    /** Mốc mở của nến chứa thời điểm time: H4, 05:29 → 04:00. */
    public Instant floor(Instant time) {
        long sizeSeconds = minutes * 60L;
        return Instant.ofEpochSecond(Math.floorDiv(time.getEpochSecond(), sizeSeconds) * sizeSeconds);
    }

    /**
     * Nến mở lúc openTime đã đóng tại now chưa.
     * Binance trả closeTime = openTime + duration − 1 ms và quy ước "bỏ nến có closeTime >= serverTime",
     * tương đương openTime + duration <= now.
     */
    public boolean isClosedAt(Instant openTime, Instant now) {
        return !openTime.plus(duration()).isAfter(now);
    }
}
```

`MarketSource.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.type;

import com.lamld.tradebotmcrs.common.error.ValidationException;

import java.util.Arrays;

/** Nguồn dữ liệu. BINANCE_UM = Binance USDT-M Futures. */
public enum MarketSource {
    BINANCE_UM;

    /** parse("BINANCE_UM") → BINANCE_UM; giá trị lạ → ValidationException. */
    public static MarketSource parse(String code) {
        return Arrays.stream(values())
                .filter(source -> source.name().equals(code))
                .findFirst()
                .orElseThrow(() -> new ValidationException("Unsupported market source: " + code));
    }
}
```

`CandleOrigin.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.type;

/** Nguồn dữ liệu của một ngày nến (trường src của candles_m15). */
public enum CandleOrigin {
    ARCHIVE,
    API,
    WS,
    MIXED;

    /** Nguồn của ngày sau khi nhận thêm dữ liệu từ incoming: khác nguồn → MIXED. */
    public CandleOrigin combine(CandleOrigin incoming) {
        return this == incoming ? this : MIXED;
    }
}
```

`SyncStatus.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.type;

/** Vòng đời đồng bộ của một coin: NEW → BACKFILLING → READY; DELISTED khi sàn gỡ; ERROR khi tải lịch sử lỗi liên tiếp. */
public enum SyncStatus {
    NEW,
    BACKFILLING,
    READY,
    DELISTED,
    ERROR
}
```

`ExchangeStatus.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.type;

/** Trạng thái hợp đồng trên sàn. OTHER = trạng thái sàn trả về mà hệ thống chưa biết (ví dụ DELIVERING). */
public enum ExchangeStatus {
    TRADING,
    SETTLING,
    CLOSE,
    PENDING_TRADING,
    NOT_LISTED,
    OTHER;

    public boolean isTradable() {
        return this == TRADING;
    }
}
```

`AssetClass.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.type;

public enum AssetClass {
    CRYPTO
}
```

`ContractType.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.type;

/** PERP_USDT = hợp đồng vĩnh cửu ký quỹ USDT, được bán khống. */
public enum ContractType {
    PERP_USDT
}
```

- [ ] **Step 3: Chạy test** — Run: `./mvnw -o -q test -Dtest='TimeframeTest,CandleOriginTest'` → Expected: PASS.

- [ ] **Step 4: Commit**
```bash
git add src/main/java/com/lamld/tradebotmcrs/modules/marketdata/domain/type src/test/java/com/lamld/tradebotmcrs/modules/marketdata/domain/type
git commit -m "feat(trade-bot): add marketdata domain types"
```

---

### Task 7: `InstrumentId`, `Candle`, `CandleSlot`, `CandleValidator`

**Files:**
- Create: `src/main/java/com/lamld/tradebotmcrs/modules/marketdata/domain/model/InstrumentId.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/modules/marketdata/domain/model/Candle.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/modules/marketdata/domain/model/CandleSlot.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/modules/marketdata/domain/series/CandleValidator.java`
- Test: `src/test/java/com/lamld/tradebotmcrs/modules/marketdata/domain/model/InstrumentIdTest.java`, `CandleSlotTest.java`
- Test: `src/test/java/com/lamld/tradebotmcrs/modules/marketdata/domain/series/CandleValidatorTest.java`

- [ ] **Step 1: Test thất bại**

`InstrumentIdTest.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.model;

import com.lamld.tradebotmcrs.common.error.ValidationException;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.MarketSource;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class InstrumentIdTest {

    @Test
    void valueJoinsSourceAndNormalizedSymbol() {
        assertThat(new InstrumentId(MarketSource.BINANCE_UM, " btcusdt ").value()).isEqualTo("BINANCE_UM:BTCUSDT");
    }

    @Test
    void parseRoundTrips() {
        assertThat(InstrumentId.parse("BINANCE_UM:ETHUSDT")).isEqualTo(new InstrumentId(MarketSource.BINANCE_UM, "ETHUSDT"));
    }

    @Test
    void parseRejectsMalformedValues() {
        assertThatThrownBy(() -> InstrumentId.parse("ETHUSDT")).isInstanceOf(ValidationException.class);
        assertThatThrownBy(() -> InstrumentId.parse("NASDAQ:AAPL")).isInstanceOf(ValidationException.class);
        assertThatThrownBy(() -> InstrumentId.parse("BINANCE_UM: ")).isInstanceOf(ValidationException.class);
    }
}
```

`CandleSlotTest.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.model;

import com.lamld.tradebotmcrs.common.error.ValidationException;
import org.junit.jupiter.api.Test;

import java.time.Instant;
import java.time.LocalDate;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class CandleSlotTest {

    @Test
    void mapsOpenTimeToDayAndIndex() {
        CandleSlot slot = CandleSlot.of(Instant.parse("2026-12-02T23:45:00Z"));
        assertThat(slot).isEqualTo(new CandleSlot(LocalDate.parse("2026-12-02"), 95));
        assertThat(slot.openTime()).isEqualTo(Instant.parse("2026-12-02T23:45:00Z"));
    }

    @Test
    void rejectsUnalignedOpenTime() {
        assertThatThrownBy(() -> CandleSlot.of(Instant.parse("2026-12-02T10:07:00Z"))).isInstanceOf(ValidationException.class);
    }

    @Test
    void rejectsIndexOutsideDay() {
        assertThatThrownBy(() -> new CandleSlot(LocalDate.parse("2026-12-02"), 96)).isInstanceOf(ValidationException.class);
    }
}
```

`CandleValidatorTest.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.series;

import com.lamld.tradebotmcrs.modules.marketdata.domain.model.Candle;
import org.junit.jupiter.api.Test;

import java.time.Instant;

import static org.assertj.core.api.Assertions.assertThat;

class CandleValidatorTest {

    private static final Instant OPEN_TIME = Instant.parse("2026-12-02T10:00:00Z");

    @Test
    void acceptsConsistentCandle() {
        assertThat(CandleValidator.isValid(new Candle(OPEN_TIME, 100, 110, 90, 105, 10, 1000))).isTrue();
    }

    @Test
    void rejectsHighBelowBody() {
        assertThat(CandleValidator.isValid(new Candle(OPEN_TIME, 100, 101, 90, 105, 10, 1000))).isFalse();
    }

    @Test
    void rejectsLowAboveBody() {
        assertThat(CandleValidator.isValid(new Candle(OPEN_TIME, 100, 110, 101, 105, 10, 1000))).isFalse();
    }

    @Test
    void rejectsNonPositivePrice() {
        assertThat(CandleValidator.isValid(new Candle(OPEN_TIME, 0, 110, 90, 105, 10, 1000))).isFalse();
    }

    @Test
    void rejectsUnalignedOpenTime() {
        assertThat(CandleValidator.isValid(new Candle(Instant.parse("2026-12-02T10:01:00Z"), 100, 110, 90, 105, 10, 1000))).isFalse();
    }
}
```
Run: `./mvnw -o -q test -Dtest='InstrumentIdTest,CandleSlotTest,CandleValidatorTest'` → Expected: FAIL (compile).

- [ ] **Step 2: Viết code**

`InstrumentId.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.model;

import com.lamld.tradebotmcrs.common.error.ValidationException;
import com.lamld.tradebotmcrs.common.util.TextUtils;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.MarketSource;

import java.util.Objects;

/** Khoá của một mã: "<source>:<symbol>", ví dụ "BINANCE_UM:BTCUSDT". Tự chuẩn hoá symbol. */
public record InstrumentId(MarketSource source, String symbol) {

    private static final String SEPARATOR = ":";

    public InstrumentId {
        Objects.requireNonNull(source, "source");
        symbol = TextUtils.normalizeCode(symbol);
        if (symbol.isEmpty()) {
            throw new ValidationException("Instrument symbol must not be blank");
        }
    }

    /** "BINANCE_UM:BTCUSDT" */
    public String value() {
        return source.name() + SEPARATOR + symbol;
    }

    /** parse("BINANCE_UM:BTCUSDT") → InstrumentId; sai định dạng → ValidationException. */
    public static InstrumentId parse(String value) {
        String[] parts = Objects.requireNonNull(value, "value").split(SEPARATOR, -1);
        if (parts.length != 2) {
            throw new ValidationException("Invalid instrument id: " + value);
        }
        return new InstrumentId(MarketSource.parse(parts[0]), parts[1]);
    }
}
```

`Candle.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.model;

import java.time.Instant;
import java.util.Objects;

/** Một nến M15 đã đóng. Giá dùng double vì hiệu năng tính toán (lệch có lý do, mục 17 thiết kế). */
public record Candle(Instant openTime, double open, double high, double low, double close, double volume, double quoteVolume) {

    public Candle {
        Objects.requireNonNull(openTime, "openTime");
    }
}
```

`CandleSlot.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.model;

import com.lamld.tradebotmcrs.common.error.ValidationException;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.Timeframe;

import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.util.Objects;

/** Vị trí của nến M15 trong bucket ngày: index k là nến mở lúc day 00:00 UTC + k × 15 phút. */
public record CandleSlot(LocalDate day, int index) {

    public static final int SLOTS_PER_DAY = 96;

    public CandleSlot {
        Objects.requireNonNull(day, "day");
        if (index < 0 || index >= SLOTS_PER_DAY) {
            throw new ValidationException("Candle slot index out of range: " + index);
        }
    }

    /** 2026-12-02T23:45Z → (2026-12-02, 95). openTime không chia hết 15 phút → ValidationException. */
    public static CandleSlot of(Instant openTime) {
        if (!Timeframe.M15.floor(openTime).equals(openTime)) {
            throw new ValidationException("Open time is not aligned to 15 minutes: " + openTime);
        }
        LocalDateTime utc = LocalDateTime.ofInstant(openTime, ZoneOffset.UTC);
        int index = (utc.getHour() * 60 + utc.getMinute()) / 15;
        return new CandleSlot(utc.toLocalDate(), index);
    }

    public Instant openTime() {
        return day.atStartOfDay(ZoneOffset.UTC).toInstant().plus(Duration.ofMinutes(15L * index));
    }
}
```

`CandleValidator.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.series;

import com.lamld.tradebotmcrs.modules.marketdata.domain.model.Candle;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.Timeframe;

/** Kiểm tra một dòng nến trước khi ghi (mục 10.6 thiết kế). Dòng sai bị bỏ, chỗ trống sẽ được tải bù. */
public final class CandleValidator {

    private CandleValidator() {
    }

    /** Hợp lệ khi: openTime chia hết 15 phút, giá > 0, high ≥ max(open, close), low ≤ min(open, close), volume ≥ 0. NaN → false. */
    public static boolean isValid(Candle candle) {
        boolean isAligned = Timeframe.M15.floor(candle.openTime()).equals(candle.openTime());
        boolean hasPositivePrices = candle.open() > 0 && candle.high() > 0 && candle.low() > 0 && candle.close() > 0;
        boolean isRangeConsistent = candle.high() >= Math.max(candle.open(), candle.close())
                && candle.low() <= Math.min(candle.open(), candle.close());
        boolean hasValidVolume = candle.volume() >= 0 && candle.quoteVolume() >= 0;
        return isAligned && hasPositivePrices && isRangeConsistent && hasValidVolume;
    }
}
```

- [ ] **Step 3: Chạy test** — Run: `./mvnw -o -q test -Dtest='InstrumentIdTest,CandleSlotTest,CandleValidatorTest'` → Expected: PASS.

- [ ] **Step 4: Commit**
```bash
git add src/main/java/com/lamld/tradebotmcrs/modules/marketdata/domain src/test/java/com/lamld/tradebotmcrs/modules/marketdata/domain
git commit -m "feat(trade-bot): add instrument id, candle slot and candle validator"
```

---

### Task 8: `DayBucket` — gộp nến idempotent

**Files:**
- Create: `src/main/java/com/lamld/tradebotmcrs/modules/marketdata/domain/series/DayBucket.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/modules/marketdata/domain/series/MergeResult.java`
- Test: `src/test/java/com/lamld/tradebotmcrs/modules/marketdata/domain/series/DayBucketTest.java`

- [ ] **Step 1: Test thất bại**

```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.series;

import com.lamld.tradebotmcrs.common.error.ValidationException;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.Candle;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.CandleSlot;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.InstrumentId;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.CandleOrigin;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.MarketSource;
import org.junit.jupiter.api.Test;

import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class DayBucketTest {

    private static final InstrumentId BTC = new InstrumentId(MarketSource.BINANCE_UM, "BTCUSDT");
    private static final LocalDate DAY = LocalDate.parse("2026-12-02");

    private static Candle candleAt(int index, double close) {
        Instant openTime = new CandleSlot(DAY, index).openTime();
        return new Candle(openTime, 100, Math.max(110, close), 90, close, 10, 1000);
    }

    @Test
    void mergeIntoEmptyBucketInsertsCandles() {
        MergeResult result = DayBucket.empty(BTC, DAY).merge(List.of(candleAt(0, 105), candleAt(1, 106)), CandleOrigin.API);

        assertThat(result.inserted()).isEqualTo(2);
        assertThat(result.changed()).isZero();
        assertThat(result.modified()).isTrue();
        assertThat(result.bucket().count()).isEqualTo(2);
        assertThat(result.bucket().revision()).isZero();
        assertThat(result.bucket().origin()).isEqualTo(CandleOrigin.API);
    }

    @Test
    void mergingSameCandlesAgainChangesNothing() {
        DayBucket bucket = DayBucket.empty(BTC, DAY).merge(List.of(candleAt(0, 105)), CandleOrigin.API).bucket();

        MergeResult again = bucket.merge(List.of(candleAt(0, 105)), CandleOrigin.WS);

        assertThat(again.modified()).isFalse();
        assertThat(again.bucket().count()).isEqualTo(1);
        assertThat(again.bucket().revision()).isZero();
        assertThat(again.bucket().origin()).isEqualTo(CandleOrigin.API);
    }

    @Test
    void changingAnExistingValueBumpsRevisionOnce() {
        DayBucket bucket = DayBucket.empty(BTC, DAY).merge(List.of(candleAt(0, 105), candleAt(1, 106)), CandleOrigin.API).bucket();

        MergeResult result = bucket.merge(List.of(candleAt(0, 104), candleAt(1, 107)), CandleOrigin.API);

        assertThat(result.changed()).isEqualTo(2);
        assertThat(result.bucket().revision()).isEqualTo(1);
        assertThat(result.bucket().count()).isEqualTo(2);
    }

    @Test
    void completeArchiveDayIsNotOverwrittenByApi() {
        List<Candle> fullDay = new ArrayList<>();
        for (int index = 0; index < CandleSlot.SLOTS_PER_DAY; index++) {
            fullDay.add(candleAt(index, 105));
        }
        DayBucket archived = DayBucket.empty(BTC, DAY).merge(fullDay, CandleOrigin.ARCHIVE).bucket();

        MergeResult result = archived.merge(List.of(candleAt(0, 999)), CandleOrigin.API);

        assertThat(result.modified()).isFalse();
        assertThat(result.bucket().find(0)).contains(candleAt(0, 105));
    }

    @Test
    void differentOriginsBecomeMixed() {
        DayBucket bucket = DayBucket.empty(BTC, DAY).merge(List.of(candleAt(0, 105)), CandleOrigin.ARCHIVE).bucket();

        assertThat(bucket.merge(List.of(candleAt(1, 106)), CandleOrigin.WS).bucket().origin()).isEqualTo(CandleOrigin.MIXED);
    }

    @Test
    void candleFromAnotherDayIsRejected() {
        Candle nextDay = new Candle(Instant.parse("2026-12-03T00:00:00Z"), 100, 110, 90, 105, 10, 1000);

        assertThatThrownBy(() -> DayBucket.empty(BTC, DAY).merge(List.of(nextDay), CandleOrigin.API))
                .isInstanceOf(ValidationException.class);
    }

    @Test
    void missingSlotsExcludeConfirmedGaps() {
        DayBucket bucket = DayBucket.empty(BTC, DAY).confirmGaps(List.of(0, 1)).bucket();

        assertThat(bucket.findMissingSlots()).hasSize(94).doesNotContain(0, 1);
    }

    @Test
    void fillingAConfirmedGapRemovesItFromGaps() {
        DayBucket bucket = DayBucket.empty(BTC, DAY).confirmGaps(List.of(3)).bucket();

        DayBucket filled = bucket.merge(List.of(candleAt(3, 105)), CandleOrigin.API).bucket();

        assertThat(filled.confirmedGaps()).isEmpty();
    }

    @Test
    void confirmingGapsIgnoresFilledSlots() {
        DayBucket bucket = DayBucket.empty(BTC, DAY).merge(List.of(candleAt(0, 105)), CandleOrigin.API).bucket();

        MergeResult result = bucket.confirmGaps(List.of(0, 5));

        assertThat(result.bucket().confirmedGaps()).containsExactly(5);
        assertThat(result.modified()).isTrue();
    }
}
```
Run: `./mvnw -o -q test -Dtest=DayBucketTest` → Expected: FAIL (compile).

- [ ] **Step 2: Viết code**

`MergeResult.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.series;

/** Kết quả một lần thay đổi bucket. modified = false thì không cần ghi DB. */
public record MergeResult(DayBucket bucket, int inserted, int changed, boolean modified) {

    public static MergeResult unchanged(DayBucket bucket) {
        return new MergeResult(bucket, 0, 0, false);
    }
}
```

`DayBucket.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.series;

import com.lamld.tradebotmcrs.common.error.ValidationException;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.Candle;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.CandleSlot;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.InstrumentId;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.CandleOrigin;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.SortedSet;
import java.util.TreeSet;
import java.util.stream.IntStream;

/**
 * Một ngày nến M15 của một mã (document candles_m15). Bất biến: mọi thay đổi trả bản mới.
 *
 * @param slots         96 phần tử, null = chưa có nến ở vị trí đó
 * @param revision      tăng 1 mỗi lần một nến đã có bị đổi giá trị; ghi lặp cùng giá trị không tăng
 * @param origin        nguồn dữ liệu của ngày; null khi chưa có nến nào
 * @param confirmedGaps vị trí đã thử tải bù mà vẫn không có dữ liệu (thường do sàn bảo trì)
 */
public record DayBucket(InstrumentId instrumentId, LocalDate day, List<Candle> slots, long revision,
                        CandleOrigin origin, SortedSet<Integer> confirmedGaps) {

    public DayBucket {
        Objects.requireNonNull(instrumentId, "instrumentId");
        Objects.requireNonNull(day, "day");
        if (slots.size() != CandleSlot.SLOTS_PER_DAY) {
            throw new ValidationException("Day bucket must have " + CandleSlot.SLOTS_PER_DAY + " slots: " + slots.size());
        }
        // List.copyOf không nhận null, nên copy thủ công để giữ vị trí trống
        slots = Collections.unmodifiableList(new ArrayList<>(slots));
        confirmedGaps = Collections.unmodifiableSortedSet(new TreeSet<>(confirmedGaps));
    }

    public static DayBucket empty(InstrumentId instrumentId, LocalDate day) {
        List<Candle> slots = new ArrayList<>(Collections.nCopies(CandleSlot.SLOTS_PER_DAY, (Candle) null));
        return new DayBucket(instrumentId, day, slots, 0, null, new TreeSet<>());
    }

    /** Số nến đã có trong ngày (trường n). */
    public int count() {
        return (int) slots.stream().filter(Objects::nonNull).count();
    }

    public Optional<Candle> find(int index) {
        return Optional.ofNullable(slots.get(index));
    }

    /** Vị trí chưa có nến, không tính các vị trí đã xác nhận là thiếu. */
    public List<Integer> findMissingSlots() {
        return IntStream.range(0, CandleSlot.SLOTS_PER_DAY)
                .filter(index -> slots.get(index) == null && !confirmedGaps.contains(index))
                .boxed()
                .toList();
    }

    /**
     * Ghi nến theo vị trí. Ghi lặp cùng giá trị không đổi gì (idempotent).
     * Ngày đã đủ 96 nến từ kho file thì nguồn khác không ghi đè (mục 10.8 thiết kế).
     */
    public MergeResult merge(List<Candle> candles, CandleOrigin source) {
        if (isProtectedFrom(source)) {
            return MergeResult.unchanged(this);
        }
        List<Candle> updatedSlots = new ArrayList<>(slots);
        SortedSet<Integer> updatedGaps = new TreeSet<>(confirmedGaps);
        int inserted = 0;
        int changed = 0;
        for (Candle candle : candles) {
            int index = slotIndexOf(candle);
            Candle existing = updatedSlots.get(index);
            if (candle.equals(existing)) {
                continue;
            }
            if (existing == null) {
                inserted++;
            } else {
                changed++;
            }
            updatedSlots.set(index, candle);
            updatedGaps.remove(index);
        }
        if (inserted + changed == 0) {
            return MergeResult.unchanged(this);
        }
        CandleOrigin updatedOrigin = origin == null ? source : origin.combine(source);
        long updatedRevision = changed > 0 ? revision + 1 : revision;
        DayBucket updated = new DayBucket(instrumentId, day, updatedSlots, updatedRevision, updatedOrigin, updatedGaps);
        return new MergeResult(updated, inserted, changed, true);
    }

    /** Thêm vị trí vào gapsConfirmed. Vị trí đã có nến bị bỏ qua. */
    public MergeResult confirmGaps(Collection<Integer> indexes) {
        SortedSet<Integer> updatedGaps = new TreeSet<>(confirmedGaps);
        indexes.stream().filter(index -> slots.get(index) == null).forEach(updatedGaps::add);
        if (updatedGaps.equals(confirmedGaps)) {
            return MergeResult.unchanged(this);
        }
        return new MergeResult(new DayBucket(instrumentId, day, slots, revision, origin, updatedGaps), 0, 0, true);
    }

    private boolean isProtectedFrom(CandleOrigin source) {
        return count() == CandleSlot.SLOTS_PER_DAY && origin == CandleOrigin.ARCHIVE && source != CandleOrigin.ARCHIVE;
    }

    private int slotIndexOf(Candle candle) {
        CandleSlot slot = CandleSlot.of(candle.openTime());
        if (!slot.day().equals(day)) {
            throw new ValidationException("Candle " + candle.openTime() + " does not belong to day " + day);
        }
        return slot.index();
    }
}
```

- [ ] **Step 3: Chạy test** — Run: `./mvnw -o -q test -Dtest=DayBucketTest` → Expected: PASS (9 test).

- [ ] **Step 4: Commit**
```bash
git add src/main/java/com/lamld/tradebotmcrs/modules/marketdata/domain/series src/test/java/com/lamld/tradebotmcrs/modules/marketdata/domain/series
git commit -m "feat(trade-bot): add idempotent day bucket merge"
```

---

### Task 9: Model `Instrument` và port `MarketDataProvider`

**Files:**
- Create (trong `src/main/java/com/lamld/tradebotmcrs/modules/marketdata/domain/model/`): `ExchangeInfo.java`, `SyncState.java`, `TradingCosts.java`, `Instrument.java`, `InstrumentFilter.java`, `UpsertSummary.java`
- Create (trong `src/main/java/com/lamld/tradebotmcrs/modules/marketdata/domain/model/exchange/`): `ExchangeSymbol.java`, `CandleQuery.java`, `MarketDataProvider.java` — port tới sàn và kiểu vào/ra của nó. Tách package con để `domain/model` không vượt 10 class (mục 2.4 quy tắc).
- Test: `src/test/java/com/lamld/tradebotmcrs/modules/marketdata/domain/model/InstrumentTest.java`

- [ ] **Step 1: Test thất bại**

```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.model;

import com.lamld.tradebotmcrs.common.error.ErrorCode;
import com.lamld.tradebotmcrs.common.error.ValidationException;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.exchange.CandleQuery;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.ExchangeStatus;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.MarketSource;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.SyncStatus;
import org.junit.jupiter.api.Test;

import java.time.Instant;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class InstrumentTest {

    private static final Instant NOW = Instant.parse("2026-12-02T15:00:00Z");
    private static final InstrumentId BTC = new InstrumentId(MarketSource.BINANCE_UM, "BTCUSDT");
    private static final ExchangeInfo TRADING = new ExchangeInfo(ExchangeStatus.TRADING,
            Instant.parse("2019-09-25T08:00:00Z"), Instant.parse("2100-12-25T08:00:00Z"), 0.1, 0.001, NOW);

    @Test
    void createUsesDefaultsAndStartsFromOnboardDate() {
        Instrument instrument = Instrument.create(BTC, TRADING, true);

        assertThat(instrument.costs()).isEqualTo(new TradingCosts(5, 2));
        assertThat(instrument.allowShort()).isTrue();
        assertThat(instrument.syncState().status()).isEqualTo(SyncStatus.NEW);
        assertThat(instrument.syncState().historyStart()).isEqualTo(Instant.parse("2019-09-25T08:00:00Z"));
    }

    @Test
    void withSyncedNeverMovesLastClosedBackwards() {
        SyncState state = new SyncState(SyncStatus.READY, NOW, Instant.parse("2026-12-02T14:45:00Z"), null, ErrorCode.EXTERNAL_SERVICE_FAILED);

        SyncState synced = state.withSynced(Instant.parse("2026-12-02T14:30:00Z"), NOW);

        assertThat(synced.lastClosedOpenTime()).isEqualTo(Instant.parse("2026-12-02T14:45:00Z"));
        assertThat(synced.lastSyncAt()).isEqualTo(NOW);
        assertThat(synced.lastError()).isNull();
    }

    @Test
    void reactivatingInstrumentWithoutHistoryResetsToNew() {
        Instrument inactive = Instrument.create(BTC, TRADING, false)
                .withSyncState(new SyncState(SyncStatus.ERROR, NOW, null, null, ErrorCode.BACKFILL_FAILED));

        assertThat(inactive.withActive(true).syncState().status()).isEqualTo(SyncStatus.NEW);
    }

    @Test
    void exchangeInfoIsDelistedWhenNotTradingOrPastDelivery() {
        assertThat(TRADING.isDelistedAt(NOW)).isFalse();
        assertThat(TRADING.withStatus(ExchangeStatus.SETTLING, NOW).isDelistedAt(NOW)).isTrue();
        assertThat(TRADING.isDelistedAt(Instant.parse("2101-01-01T00:00:00Z"))).isTrue();
    }

    @Test
    void candleQueryRejectsLimitAboveBinanceMaximum() {
        assertThatThrownBy(() -> new CandleQuery("BTCUSDT", NOW, 1001)).isInstanceOf(ValidationException.class);
    }
}
```
Run: `./mvnw -o -q test -Dtest=InstrumentTest` → Expected: FAIL (compile).

- [ ] **Step 2: Viết code**

`ExchangeSymbol.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.model.exchange;

import com.lamld.tradebotmcrs.modules.marketdata.domain.type.ExchangeStatus;

import java.time.Instant;

/** Thông tin một hợp đồng sàn công bố. perpetual = hợp đồng vĩnh cửu ký quỹ USDT. */
public record ExchangeSymbol(String symbol, ExchangeStatus status, boolean perpetual,
                             Instant onboardDate, Instant deliveryDate, double tickSize, double stepSize) {
}
```

`ExchangeInfo.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.model;

import com.lamld.tradebotmcrs.modules.marketdata.domain.model.exchange.ExchangeSymbol;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.ExchangeStatus;

import java.time.Instant;

/** Trường exchange.* của instrument, lấy từ exchangeInfo của sàn. deliveryDate có thể null. */
public record ExchangeInfo(ExchangeStatus status, Instant onboardDate, Instant deliveryDate,
                           double tickSize, double stepSize, Instant refreshedAt) {

    public static ExchangeInfo from(ExchangeSymbol symbol, Instant refreshedAt) {
        return new ExchangeInfo(symbol.status(), symbol.onboardDate(), symbol.deliveryDate(),
                symbol.tickSize(), symbol.stepSize(), refreshedAt);
    }

    public ExchangeInfo withStatus(ExchangeStatus newStatus, Instant newRefreshedAt) {
        return new ExchangeInfo(newStatus, onboardDate, deliveryDate, tickSize, stepSize, newRefreshedAt);
    }

    /** Coin coi như đã gỡ khi không còn TRADING hoặc đã qua ngày giao (mục 10.5 thiết kế). */
    public boolean isDelistedAt(Instant now) {
        boolean isPastDelivery = deliveryDate != null && deliveryDate.isBefore(now);
        return !status.isTradable() || isPastDelivery;
    }
}
```

`SyncState.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.model;

import com.lamld.tradebotmcrs.common.error.ErrorCode;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.SyncStatus;

import java.time.Instant;
import java.util.Objects;

/**
 * Trường syncState của instrument.
 *
 * @param lastClosedOpenTime open time của nến M15 đã đóng mới nhất trong DB; null khi chưa có
 * @param lastError          mã lỗi lần sync gần nhất; null khi lần gần nhất thành công
 */
public record SyncState(SyncStatus status, Instant historyStart, Instant lastClosedOpenTime,
                        Instant lastSyncAt, ErrorCode lastError) {

    public SyncState {
        Objects.requireNonNull(status, "status");
    }

    public static SyncState initial(Instant historyStart) {
        return new SyncState(SyncStatus.NEW, historyStart, null, null, null);
    }

    /** Ghi nhận sync thành công. lastClosedOpenTime chỉ tăng, không giảm (WS có thể đã ghi nến mới hơn). */
    public SyncState withSynced(Instant closedOpenTime, Instant now) {
        Instant latest = lastClosedOpenTime == null || closedOpenTime.isAfter(lastClosedOpenTime) ? closedOpenTime : lastClosedOpenTime;
        return new SyncState(status, historyStart, latest, now, null);
    }

    public SyncState withError(ErrorCode error, Instant now) {
        return new SyncState(status, historyStart, lastClosedOpenTime, now, error);
    }

    public SyncState withStatus(SyncStatus newStatus) {
        return new SyncState(newStatus, historyStart, lastClosedOpenTime, lastSyncAt, lastError);
    }
}
```

`TradingCosts.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.model;

import com.lamld.tradebotmcrs.common.error.ValidationException;

/** Phí và trượt giá theo basis point. Mặc định taker 0.05% (5 bps) và trượt 2 bps — giả định của backtest. */
public record TradingCosts(int feeBps, int slippageBps) {

    public static final TradingCosts DEFAULT = new TradingCosts(5, 2);

    private static final int MAX_BPS = 1000;

    public TradingCosts {
        if (feeBps < 0 || feeBps > MAX_BPS || slippageBps < 0 || slippageBps > MAX_BPS) {
            throw new ValidationException("Trading costs must be between 0 and " + MAX_BPS + " bps");
        }
    }
}
```

`Instrument.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.model;

import com.lamld.tradebotmcrs.modules.marketdata.domain.type.AssetClass;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.ContractType;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.SyncStatus;

import java.util.List;
import java.util.Objects;

/** Một mã trong bảng cấu hình (collection instruments). */
public record Instrument(InstrumentId id, AssetClass assetClass, ContractType contract, boolean active,
                         ExchangeInfo exchange, TradingCosts costs, boolean allowShort,
                         SyncState syncState, List<String> tags) {

    public Instrument {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(exchange, "exchange");
        Objects.requireNonNull(costs, "costs");
        Objects.requireNonNull(syncState, "syncState");
        tags = List.copyOf(tags);
    }

    /** Coin mới: hợp đồng vĩnh cửu USDT-M, được bán khống, tải lịch sử từ ngày niêm yết. */
    public static Instrument create(InstrumentId id, ExchangeInfo exchange, boolean active) {
        return new Instrument(id, AssetClass.CRYPTO, ContractType.PERP_USDT, active, exchange,
                TradingCosts.DEFAULT, true, SyncState.initial(exchange.onboardDate()), List.of());
    }

    /** Bật lại coin chưa có lịch sử thì quay về NEW để tải lại từ đầu (mục 10.2 thiết kế). */
    public Instrument withActive(boolean newActive) {
        boolean isReactivatedWithoutHistory = newActive && !active && syncState.lastClosedOpenTime() == null;
        SyncState newState = isReactivatedWithoutHistory ? syncState.withStatus(SyncStatus.NEW) : syncState;
        return new Instrument(id, assetClass, contract, newActive, exchange, costs, allowShort, newState, tags);
    }

    public Instrument withCosts(TradingCosts newCosts) {
        return new Instrument(id, assetClass, contract, active, exchange, newCosts, allowShort, syncState, tags);
    }

    public Instrument withTags(List<String> newTags) {
        return new Instrument(id, assetClass, contract, active, exchange, costs, allowShort, syncState, newTags);
    }

    public Instrument withExchange(ExchangeInfo newExchange) {
        return new Instrument(id, assetClass, contract, active, newExchange, costs, allowShort, syncState, tags);
    }

    public Instrument withSyncState(SyncState newSyncState) {
        return new Instrument(id, assetClass, contract, active, exchange, costs, allowShort, newSyncState, tags);
    }
}
```

`InstrumentFilter.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.model;

import com.lamld.tradebotmcrs.modules.marketdata.domain.type.MarketSource;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.SyncStatus;

/** Bộ lọc danh sách instrument. Trường null = không lọc theo trường đó. */
public record InstrumentFilter(MarketSource source, Boolean active, SyncStatus status, String tag) {
}
```

`UpsertSummary.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.model;

/** Tổng số nến thêm mới và số nến đổi giá trị sau một lần ghi nhiều ngày. */
public record UpsertSummary(int inserted, int changed) {

    public static final UpsertSummary EMPTY = new UpsertSummary(0, 0);

    public UpsertSummary plus(int moreInserted, int moreChanged) {
        return new UpsertSummary(inserted + moreInserted, changed + moreChanged);
    }
}
```

`CandleQuery.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.model.exchange;

import com.lamld.tradebotmcrs.common.error.ValidationException;

import java.time.Instant;
import java.util.Objects;

/** Lấy tối đa limit nến M15 bắt đầu từ fromInclusive. limit ≤ 1000 vì trên 1000 Binance tính weight 10. */
public record CandleQuery(String symbol, Instant fromInclusive, int limit) {

    public static final int MAX_LIMIT = 1000;

    public CandleQuery {
        Objects.requireNonNull(symbol, "symbol");
        Objects.requireNonNull(fromInclusive, "fromInclusive");
        if (limit < 1 || limit > MAX_LIMIT) {
            throw new ValidationException("Candle query limit must be between 1 and " + MAX_LIMIT + ": " + limit);
        }
    }
}
```

`MarketDataProvider.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.model.exchange;

import com.lamld.tradebotmcrs.modules.marketdata.domain.model.Candle;

import java.time.Instant;
import java.util.List;

/**
 * Port tới sàn. Module marketdata không biết đang nói chuyện với Binance.
 * Lỗi của sàn được dịch thành ExternalServiceException (EXTERNAL_RATE_LIMITED, EXTERNAL_IP_BANNED, EXTERNAL_SERVICE_FAILED).
 */
public interface MarketDataProvider {

    /** Giờ máy chủ của sàn, dùng để biết nến nào đã đóng. */
    Instant getServerTime();

    /** Nến M15 theo query, có thể gồm cả nến đang chạy ở cuối. Rỗng là bình thường. */
    List<Candle> findM15Candles(CandleQuery query);

    /** Danh sách hợp đồng sàn đang công bố (được cache, mục 10.5 thiết kế). */
    List<ExchangeSymbol> findExchangeSymbols();
}
```

- [ ] **Step 3: Chạy test** — Run: `./mvnw -o -q test -Dtest=InstrumentTest` → Expected: PASS.

- [ ] **Step 4: Commit**
```bash
git add src/main/java/com/lamld/tradebotmcrs/modules/marketdata/domain/model src/test/java/com/lamld/tradebotmcrs/modules/marketdata/domain/model
git commit -m "feat(trade-bot): add instrument model and market data port"
```

---

### Task 10: Persistence — `instruments` và `candles_m15`

**Files:**
- Create: `src/main/java/com/lamld/tradebotmcrs/modules/marketdata/infrastructure/persistence/InstrumentEntity.java`
- Create: `.../infrastructure/persistence/ExchangeDocument.java`, `SyncStateDocument.java`
- Create: `.../infrastructure/persistence/InstrumentRepository.java`, `InstrumentRepositoryCustom.java`, `InstrumentRepositoryImpl.java`
- Create: `.../infrastructure/persistence/CandleDayEntity.java`, `CandleDayRepository.java`
- Test: `src/test/java/com/lamld/tradebotmcrs/modules/marketdata/infrastructure/persistence/CandleDayEntityMongoTest.java`
- Test: `src/test/java/com/lamld/tradebotmcrs/modules/marketdata/infrastructure/persistence/InstrumentRepositoryImplMongoTest.java`

(`...` = `src/main/java/com/lamld/tradebotmcrs/modules/marketdata`)

- [ ] **Step 1: Test thất bại** (cần Docker; không có Docker thì test tự bỏ qua nhờ `disabledWithoutDocker`)

`CandleDayEntityMongoTest.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.infrastructure.persistence;

import com.lamld.tradebotmcrs.modules.marketdata.domain.model.Candle;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.InstrumentId;
import com.lamld.tradebotmcrs.modules.marketdata.domain.series.DayBucket;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.CandleOrigin;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.MarketSource;
import com.mongodb.client.MongoClients;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.time.Instant;
import java.time.LocalDate;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Testcontainers(disabledWithoutDocker = true)
class CandleDayEntityMongoTest {

    @Container
    static final MongoDBContainer MONGO = new MongoDBContainer("mongo:7");

    private static final InstrumentId BTC = new InstrumentId(MarketSource.BINANCE_UM, "BTCUSDT");
    private static final LocalDate DAY = LocalDate.parse("2026-12-02");

    private MongoTemplate mongoTemplate;

    @BeforeEach
    void setUp() {
        mongoTemplate = new MongoTemplate(MongoClients.create(MONGO.getConnectionString()), "trade-bot-test");
        mongoTemplate.dropCollection(CandleDayEntity.class);
    }

    @Test
    void roundTripKeepsEmptySlotsRevisionAndGaps() {
        Candle candle = new Candle(Instant.parse("2026-12-02T00:15:00Z"), 100, 110, 90, 105, 10, 1000);
        DayBucket bucket = DayBucket.empty(BTC, DAY).merge(List.of(candle), CandleOrigin.API).bucket()
                .confirmGaps(List.of(7)).bucket();

        mongoTemplate.save(CandleDayEntity.from(bucket, null));
        CandleDayEntity loaded = mongoTemplate.findById("BINANCE_UM:BTCUSDT|2026-12-02", CandleDayEntity.class);

        assertThat(loaded).isNotNull();
        assertThat(loaded.getN()).isEqualTo(1);
        DayBucket restored = loaded.toDomain();
        assertThat(restored.find(1)).contains(candle);
        assertThat(restored.find(0)).isEmpty();
        assertThat(restored.confirmedGaps()).containsExactly(7);
        assertThat(restored.origin()).isEqualTo(CandleOrigin.API);
    }

    @Test
    void savingWithStaleVersionIsRejected() {
        mongoTemplate.save(CandleDayEntity.from(DayBucket.empty(BTC, DAY), null));
        CandleDayEntity first = mongoTemplate.findById("BINANCE_UM:BTCUSDT|2026-12-02", CandleDayEntity.class);
        CandleDayEntity second = mongoTemplate.findById("BINANCE_UM:BTCUSDT|2026-12-02", CandleDayEntity.class);

        mongoTemplate.save(first);

        assertThatThrownBy(() -> mongoTemplate.save(second)).isInstanceOf(OptimisticLockingFailureException.class);
    }
}
```

`InstrumentRepositoryImplMongoTest.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.infrastructure.persistence;

import com.lamld.tradebotmcrs.modules.marketdata.domain.model.ExchangeInfo;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.Instrument;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.InstrumentFilter;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.InstrumentId;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.SyncState;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.ExchangeStatus;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.MarketSource;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.SyncStatus;
import com.mongodb.client.MongoClients;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.time.Instant;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers(disabledWithoutDocker = true)
class InstrumentRepositoryImplMongoTest {

    @Container
    static final MongoDBContainer MONGO = new MongoDBContainer("mongo:7");

    private static final Instant NOW = Instant.parse("2026-12-02T15:00:00Z");
    private static final ExchangeInfo TRADING = new ExchangeInfo(ExchangeStatus.TRADING,
            Instant.parse("2019-09-25T08:00:00Z"), Instant.parse("2100-12-25T08:00:00Z"), 0.1, 0.001, NOW);

    private MongoTemplate mongoTemplate;
    private InstrumentRepositoryImpl repository;

    @BeforeEach
    void setUp() {
        mongoTemplate = new MongoTemplate(MongoClients.create(MONGO.getConnectionString()), "trade-bot-test");
        mongoTemplate.dropCollection(InstrumentEntity.class);
        repository = new InstrumentRepositoryImpl(mongoTemplate);
    }

    @Test
    void searchFiltersByStatusAndTag() {
        Instrument btc = Instrument.create(new InstrumentId(MarketSource.BINANCE_UM, "BTCUSDT"), TRADING, true)
                .withTags(List.of("top100"));
        Instrument eth = Instrument.create(new InstrumentId(MarketSource.BINANCE_UM, "ETHUSDT"), TRADING, true);
        mongoTemplate.save(InstrumentEntity.from(btc));
        mongoTemplate.save(InstrumentEntity.from(eth));

        List<InstrumentEntity> found = repository.search(new InstrumentFilter(MarketSource.BINANCE_UM, true, SyncStatus.NEW, "top100"));

        assertThat(found).extracting(InstrumentEntity::getId).containsExactly("BINANCE_UM:BTCUSDT");
        assertThat(found.getFirst().toDomain()).isEqualTo(btc);
    }

    @Test
    void updateSyncProgressKeepsAdminFields() {
        Instrument btc = Instrument.create(new InstrumentId(MarketSource.BINANCE_UM, "BTCUSDT"), TRADING, true)
                .withTags(List.of("top100"));
        mongoTemplate.save(InstrumentEntity.from(btc));
        SyncState ready = new SyncState(SyncStatus.READY, TRADING.onboardDate(), Instant.parse("2026-12-02T14:45:00Z"), NOW, null);

        repository.updateSyncProgress("BINANCE_UM:BTCUSDT", TRADING, ready);

        Instrument loaded = mongoTemplate.findById("BINANCE_UM:BTCUSDT", InstrumentEntity.class).toDomain();
        assertThat(loaded.syncState()).isEqualTo(ready);
        assertThat(loaded.tags()).containsExactly("top100");
    }
}
```
Run: `./mvnw -o -q test -Dtest='CandleDayEntityMongoTest,InstrumentRepositoryImplMongoTest'` → Expected: FAIL (compile).

- [ ] **Step 2: Viết code**

`ExchangeDocument.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.infrastructure.persistence;

import com.lamld.tradebotmcrs.modules.marketdata.domain.model.ExchangeInfo;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.ExchangeStatus;

import java.time.Instant;

/** Trường exchange của InstrumentEntity. Tách khỏi record domain để đổi tên field ở domain không âm thầm đổi schema DB. */
public record ExchangeDocument(ExchangeStatus status, Instant onboardDate, Instant deliveryDate,
                               double tickSize, double stepSize, Instant refreshedAt) {

    public static ExchangeDocument from(ExchangeInfo exchange) {
        return new ExchangeDocument(exchange.status(), exchange.onboardDate(), exchange.deliveryDate(),
                exchange.tickSize(), exchange.stepSize(), exchange.refreshedAt());
    }

    public ExchangeInfo toDomain() {
        return new ExchangeInfo(status, onboardDate, deliveryDate, tickSize, stepSize, refreshedAt);
    }
}
```

`SyncStateDocument.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.infrastructure.persistence;

import com.lamld.tradebotmcrs.common.error.ErrorCode;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.SyncState;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.SyncStatus;

import java.time.Instant;

/** Trường syncState của InstrumentEntity. P2 thêm khối backfill (phase, lease, attempts) vào đây. */
public record SyncStateDocument(SyncStatus status, Instant historyStart, Instant lastClosedOpenTime,
                                Instant lastSyncAt, ErrorCode lastError) {

    public static SyncStateDocument from(SyncState state) {
        return new SyncStateDocument(state.status(), state.historyStart(), state.lastClosedOpenTime(),
                state.lastSyncAt(), state.lastError());
    }

    public SyncState toDomain() {
        return new SyncState(status, historyStart, lastClosedOpenTime, lastSyncAt, lastError);
    }
}
```

`InstrumentEntity.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.infrastructure.persistence;

import com.lamld.tradebotmcrs.modules.marketdata.domain.model.Instrument;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.InstrumentId;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.TradingCosts;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.AssetClass;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.ContractType;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.MarketSource;
import lombok.Getter;
import lombok.Setter;
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.index.CompoundIndex;
import org.springframework.data.mongodb.core.index.CompoundIndexes;
import org.springframework.data.mongodb.core.mapping.Document;

import java.util.List;

/** Document của collection instruments (mục 7.1 thiết kế). Trường session (cổ phiếu) chưa có: hiện mọi coin là 24x7. */
@Document("instruments")
@CompoundIndexes({
        @CompoundIndex(name = "source_active", def = "{'source': 1, 'active': 1}"),
        @CompoundIndex(name = "sync_status", def = "{'syncState.status': 1}")
})
@Getter
@Setter
public class InstrumentEntity {

    @Id
    private String id;
    private MarketSource source;
    private String symbol;
    private AssetClass assetClass;
    private ContractType contract;
    private boolean active;
    private ExchangeDocument exchange;
    private int feeBps;
    private int slippageBps;
    private boolean allowShort;
    private SyncStateDocument syncState;
    private List<String> tags;

    public static InstrumentEntity from(Instrument instrument) {
        InstrumentEntity entity = new InstrumentEntity();
        entity.setId(instrument.id().value());
        entity.setSource(instrument.id().source());
        entity.setSymbol(instrument.id().symbol());
        entity.setAssetClass(instrument.assetClass());
        entity.setContract(instrument.contract());
        entity.setActive(instrument.active());
        entity.setExchange(ExchangeDocument.from(instrument.exchange()));
        entity.setFeeBps(instrument.costs().feeBps());
        entity.setSlippageBps(instrument.costs().slippageBps());
        entity.setAllowShort(instrument.allowShort());
        entity.setSyncState(SyncStateDocument.from(instrument.syncState()));
        entity.setTags(instrument.tags());
        return entity;
    }

    public Instrument toDomain() {
        return new Instrument(new InstrumentId(source, symbol), assetClass, contract, active, exchange.toDomain(),
                new TradingCosts(feeBps, slippageBps), allowShort, syncState.toDomain(), tags == null ? List.of() : tags);
    }
}
```

`InstrumentRepository.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.infrastructure.persistence;

import com.lamld.tradebotmcrs.modules.marketdata.domain.type.MarketSource;
import org.springframework.data.mongodb.repository.MongoRepository;

import java.util.List;

public interface InstrumentRepository extends MongoRepository<InstrumentEntity, String>, InstrumentRepositoryCustom {

    List<InstrumentEntity> findBySourceAndActiveTrue(MarketSource source);
}
```

`InstrumentRepositoryCustom.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.infrastructure.persistence;

import com.lamld.tradebotmcrs.modules.marketdata.domain.model.ExchangeInfo;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.InstrumentFilter;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.SyncState;

import java.util.List;

public interface InstrumentRepositoryCustom {

    List<InstrumentEntity> search(InstrumentFilter filter);

    /** Chỉ $set exchange và syncState, để sync không ghi đè active/phí/tags mà admin vừa sửa. */
    void updateSyncProgress(String instrumentId, ExchangeInfo exchange, SyncState syncState);
}
```

`InstrumentRepositoryImpl.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.infrastructure.persistence;

import com.lamld.tradebotmcrs.modules.marketdata.domain.model.ExchangeInfo;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.InstrumentFilter;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.SyncState;
import lombok.RequiredArgsConstructor;
import org.springframework.data.domain.Sort;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;

import java.util.List;

@RequiredArgsConstructor
public class InstrumentRepositoryImpl implements InstrumentRepositoryCustom {

    private final MongoTemplate mongoTemplate;

    @Override
    public List<InstrumentEntity> search(InstrumentFilter filter) {
        Query query = new Query();
        if (filter.source() != null) {
            query.addCriteria(Criteria.where("source").is(filter.source()));
        }
        if (filter.active() != null) {
            query.addCriteria(Criteria.where("active").is(filter.active()));
        }
        if (filter.status() != null) {
            query.addCriteria(Criteria.where("syncState.status").is(filter.status()));
        }
        if (filter.tag() != null) {
            query.addCriteria(Criteria.where("tags").is(filter.tag()));
        }
        query.with(Sort.by("_id"));
        return mongoTemplate.find(query, InstrumentEntity.class);
    }

    @Override
    public void updateSyncProgress(String instrumentId, ExchangeInfo exchange, SyncState syncState) {
        Update update = new Update()
                .set("exchange", ExchangeDocument.from(exchange))
                .set("syncState", SyncStateDocument.from(syncState));
        mongoTemplate.updateFirst(Query.query(Criteria.where("_id").is(instrumentId)), update, InstrumentEntity.class);
    }
}
```

`CandleDayEntity.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.infrastructure.persistence;

import com.lamld.tradebotmcrs.modules.marketdata.domain.model.Candle;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.CandleSlot;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.InstrumentId;
import com.lamld.tradebotmcrs.modules.marketdata.domain.series.DayBucket;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.CandleOrigin;
import lombok.Getter;
import lombok.Setter;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.mongodb.core.index.CompoundIndex;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.TreeSet;
import java.util.function.ToDoubleFunction;

/**
 * Document của candles_m15: mỗi document là một ngày của một mã (mục 7.2 thiết kế).
 * Mảng o/h/l/c/v/qv có 96 phần tử, null = chưa có nến. version dùng cho optimistic locking giữa WS, sync và backfill.
 */
@Document("candles_m15")
@CompoundIndex(name = "instrument_day", def = "{'i': 1, 'd': 1}")
@Getter
@Setter
public class CandleDayEntity {

    private static final String ID_SEPARATOR = "|";

    @Id
    private String id;
    @Field("i")
    private String instrumentId;
    @Field("d")
    private String day;
    private List<Double> o;
    private List<Double> h;
    private List<Double> l;
    private List<Double> c;
    private List<Double> v;
    private List<Double> qv;
    private int n;
    private long rev;
    private CandleOrigin src;
    private List<Integer> gapsConfirmed;
    @Version
    private Long version;

    /** "BINANCE_UM:BTCUSDT|2026-12-02" */
    public static String idOf(InstrumentId instrumentId, LocalDate day) {
        return instrumentId.value() + ID_SEPARATOR + day;
    }

    /** version = null nghĩa là document mới (insert); khác null thì Mongo chỉ ghi khi version trong DB khớp. */
    public static CandleDayEntity from(DayBucket bucket, Long version) {
        CandleDayEntity entity = new CandleDayEntity();
        entity.setId(idOf(bucket.instrumentId(), bucket.day()));
        entity.setInstrumentId(bucket.instrumentId().value());
        entity.setDay(bucket.day().toString());
        entity.setO(column(bucket, Candle::open));
        entity.setH(column(bucket, Candle::high));
        entity.setL(column(bucket, Candle::low));
        entity.setC(column(bucket, Candle::close));
        entity.setV(column(bucket, Candle::volume));
        entity.setQv(column(bucket, Candle::quoteVolume));
        entity.setN(bucket.count());
        entity.setRev(bucket.revision());
        entity.setSrc(bucket.origin());
        entity.setGapsConfirmed(List.copyOf(bucket.confirmedGaps()));
        entity.setVersion(version);
        return entity;
    }

    public DayBucket toDomain() {
        LocalDate date = LocalDate.parse(day);
        List<Candle> slots = new ArrayList<>(CandleSlot.SLOTS_PER_DAY);
        for (int index = 0; index < CandleSlot.SLOTS_PER_DAY; index++) {
            slots.add(toCandle(date, index));
        }
        List<Integer> gaps = gapsConfirmed == null ? List.of() : gapsConfirmed;
        return new DayBucket(InstrumentId.parse(instrumentId), date, slots, rev, src, new TreeSet<>(gaps));
    }

    private Candle toCandle(LocalDate date, int index) {
        if (o.get(index) == null) {
            return null;
        }
        return new Candle(new CandleSlot(date, index).openTime(),
                o.get(index), h.get(index), l.get(index), c.get(index), v.get(index), qv.get(index));
    }

    private static List<Double> column(DayBucket bucket, ToDoubleFunction<Candle> valueOf) {
        List<Double> column = new ArrayList<>(CandleSlot.SLOTS_PER_DAY);
        for (Candle candle : bucket.slots()) {
            column.add(candle == null ? null : valueOf.applyAsDouble(candle));
        }
        return column;
    }
}
```

`CandleDayRepository.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.infrastructure.persistence;

import org.springframework.data.mongodb.repository.MongoRepository;

public interface CandleDayRepository extends MongoRepository<CandleDayEntity, String> {
}
```

- [ ] **Step 3: Chạy test** — Run: `./mvnw -o -q test -Dtest='CandleDayEntityMongoTest,InstrumentRepositoryImplMongoTest'`
Expected: PASS khi có Docker; không có Docker thì `Tests run: 4, Skipped: 4`. Ghi rõ kết quả nào xảy ra vào báo cáo task.

- [ ] **Step 4: Commit**
```bash
git add src/main/java/com/lamld/tradebotmcrs/modules/marketdata/infrastructure src/test/java/com/lamld/tradebotmcrs/modules/marketdata/infrastructure
git commit -m "feat(trade-bot): add instrument and candle day persistence"
```

---

### Task 11: `CandleCommandService`, `CandleQueryService`

**Files:**
- Create: `src/main/java/com/lamld/tradebotmcrs/modules/marketdata/application/CandleCommandService.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/modules/marketdata/application/CandleQueryService.java`
- Test: `src/test/java/com/lamld/tradebotmcrs/modules/marketdata/application/CandleCommandServiceTest.java`

- [ ] **Step 1: Test thất bại**

```java
package com.lamld.tradebotmcrs.modules.marketdata.application;

import com.lamld.tradebotmcrs.common.error.ConflictException;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.Candle;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.InstrumentId;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.UpsertSummary;
import com.lamld.tradebotmcrs.modules.marketdata.domain.series.DayBucket;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.CandleOrigin;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.MarketSource;
import com.lamld.tradebotmcrs.modules.marketdata.infrastructure.persistence.CandleDayEntity;
import com.lamld.tradebotmcrs.modules.marketdata.infrastructure.persistence.CandleDayRepository;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.dao.OptimisticLockingFailureException;

import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CandleCommandServiceTest {

    private static final InstrumentId BTC = new InstrumentId(MarketSource.BINANCE_UM, "BTCUSDT");
    private static final LocalDate DAY = LocalDate.parse("2026-12-02");
    private static final String DAY_ID = "BINANCE_UM:BTCUSDT|2026-12-02";

    @Mock
    private CandleDayRepository candleDayRepository;

    @InjectMocks
    private CandleCommandService service;

    private static Candle candleAt(String openTime) {
        return new Candle(Instant.parse(openTime), 100, 110, 90, 105, 10, 1000);
    }

    @Test
    void upsertIntoMissingDayInsertsNewDocument() {
        when(candleDayRepository.findById(DAY_ID)).thenReturn(Optional.empty());

        UpsertSummary summary = service.upsertCandles(BTC, List.of(candleAt("2026-12-02T00:00:00Z")), CandleOrigin.API);

        ArgumentCaptor<CandleDayEntity> saved = ArgumentCaptor.forClass(CandleDayEntity.class);
        verify(candleDayRepository).save(saved.capture());
        assertThat(saved.getValue().getN()).isEqualTo(1);
        assertThat(saved.getValue().getVersion()).isNull();
        assertThat(summary).isEqualTo(new UpsertSummary(1, 0));
    }

    @Test
    void upsertingSameCandleAgainSkipsWrite() {
        DayBucket existing = DayBucket.empty(BTC, DAY).merge(List.of(candleAt("2026-12-02T00:00:00Z")), CandleOrigin.API).bucket();
        when(candleDayRepository.findById(DAY_ID)).thenReturn(Optional.of(CandleDayEntity.from(existing, 4L)));

        UpsertSummary summary = service.upsertCandles(BTC, List.of(candleAt("2026-12-02T00:00:00Z")), CandleOrigin.API);

        verify(candleDayRepository, never()).save(any());
        assertThat(summary).isEqualTo(UpsertSummary.EMPTY);
    }

    @Test
    void candlesSpanningTwoDaysWriteTwoDocuments() {
        when(candleDayRepository.findById(any())).thenReturn(Optional.empty());

        UpsertSummary summary = service.upsertCandles(BTC,
                List.of(candleAt("2026-12-01T23:45:00Z"), candleAt("2026-12-02T00:00:00Z")), CandleOrigin.API);

        verify(candleDayRepository, times(2)).save(any());
        assertThat(summary.inserted()).isEqualTo(2);
    }

    @Test
    void writeConflictIsRetriedWithFreshData() {
        when(candleDayRepository.findById(DAY_ID)).thenReturn(Optional.empty());
        when(candleDayRepository.save(any()))
                .thenThrow(new OptimisticLockingFailureException("stale"))
                .thenAnswer(invocation -> invocation.getArgument(0));

        service.upsertCandles(BTC, List.of(candleAt("2026-12-02T00:00:00Z")), CandleOrigin.WS);

        verify(candleDayRepository, times(2)).findById(DAY_ID);
        verify(candleDayRepository, times(2)).save(any());
    }

    @Test
    void persistentConflictBecomesConflictException() {
        when(candleDayRepository.findById(DAY_ID)).thenReturn(Optional.empty());
        when(candleDayRepository.save(any())).thenThrow(new OptimisticLockingFailureException("stale"));

        assertThatThrownBy(() -> service.upsertCandles(BTC, List.of(candleAt("2026-12-02T00:00:00Z")), CandleOrigin.API))
                .isInstanceOf(ConflictException.class);
        verify(candleDayRepository, times(3)).save(any());
    }

    @Test
    void confirmGapsStoresMissingSlots() {
        when(candleDayRepository.findById(DAY_ID)).thenReturn(Optional.empty());

        service.confirmGaps(BTC, DAY, List.of(37));

        ArgumentCaptor<CandleDayEntity> saved = ArgumentCaptor.forClass(CandleDayEntity.class);
        verify(candleDayRepository).save(saved.capture());
        assertThat(saved.getValue().getGapsConfirmed()).containsExactly(37);
    }
}
```
Run: `./mvnw -o -q test -Dtest=CandleCommandServiceTest` → Expected: FAIL (compile).

- [ ] **Step 2: Viết code**

`CandleCommandService.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.application;

import com.lamld.tradebotmcrs.common.error.ConflictException;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.Candle;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.CandleSlot;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.InstrumentId;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.UpsertSummary;
import com.lamld.tradebotmcrs.modules.marketdata.domain.series.DayBucket;
import com.lamld.tradebotmcrs.modules.marketdata.domain.series.MergeResult;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.CandleOrigin;
import com.lamld.tradebotmcrs.modules.marketdata.infrastructure.persistence.CandleDayEntity;
import com.lamld.tradebotmcrs.modules.marketdata.infrastructure.persistence.CandleDayRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.stereotype.Service;

import java.time.LocalDate;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.TreeMap;
import java.util.function.Function;
import java.util.stream.Collectors;

/** Ghi nến M15 đã đóng vào candles_m15. Dùng chung cho sync REST (P1), backfill và websocket (P2). */
@Slf4j
@Service
@RequiredArgsConstructor
public class CandleCommandService {

    private static final int MAX_WRITE_ATTEMPTS = 3;

    private final CandleDayRepository candleDayRepository;

    /** Ghi theo vị trí; ghi lặp cùng giá trị không đổi n/rev và không ghi DB. */
    public UpsertSummary upsertCandles(InstrumentId instrumentId, List<Candle> candles, CandleOrigin origin) {
        Map<LocalDate, List<Candle>> candlesByDay = candles.stream()
                .collect(Collectors.groupingBy(candle -> CandleSlot.of(candle.openTime()).day(), TreeMap::new, Collectors.toList()));
        UpsertSummary summary = UpsertSummary.EMPTY;
        for (Map.Entry<LocalDate, List<Candle>> entry : candlesByDay.entrySet()) {
            MergeResult result = upsertDay(instrumentId, entry.getKey(), bucket -> bucket.merge(entry.getValue(), origin));
            summary = summary.plus(result.inserted(), result.changed());
        }
        return summary;
    }

    /** Đánh dấu các vị trí đã thử tải bù mà sàn vẫn không có dữ liệu; lần sau không gọi lại. */
    public void confirmGaps(InstrumentId instrumentId, LocalDate day, List<Integer> slots) {
        upsertDay(instrumentId, day, bucket -> bucket.confirmGaps(slots));
    }

    /** Đọc – sửa – ghi có optimistic locking; xung đột thì đọc lại và thử tối đa MAX_WRITE_ATTEMPTS lần. */
    private MergeResult upsertDay(InstrumentId instrumentId, LocalDate day, Function<DayBucket, MergeResult> change) {
        String id = CandleDayEntity.idOf(instrumentId, day);
        for (int attempt = 1; ; attempt++) {
            Optional<CandleDayEntity> stored = candleDayRepository.findById(id);
            DayBucket bucket = stored.map(CandleDayEntity::toDomain).orElseGet(() -> DayBucket.empty(instrumentId, day));
            MergeResult result = change.apply(bucket);
            if (!result.modified()) {
                return result;
            }
            // version null = document chưa có, Spring Data sẽ insert
            Long version = stored.map(CandleDayEntity::getVersion).orElse(null);
            try {
                candleDayRepository.save(CandleDayEntity.from(result.bucket(), version));
                return result;
            } catch (OptimisticLockingFailureException | DuplicateKeyException ex) {
                if (attempt >= MAX_WRITE_ATTEMPTS) {
                    throw new ConflictException("Candle day write conflict: " + id, ex);
                }
                log.warn("CANDLE_DAY_WRITE_RETRY id={} attempt={}", id, attempt);
            }
        }
    }
}
```

`CandleQueryService.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.application;

import com.lamld.tradebotmcrs.modules.marketdata.domain.model.InstrumentId;
import com.lamld.tradebotmcrs.modules.marketdata.domain.series.DayBucket;
import com.lamld.tradebotmcrs.modules.marketdata.infrastructure.persistence.CandleDayEntity;
import com.lamld.tradebotmcrs.modules.marketdata.infrastructure.persistence.CandleDayRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;

import java.time.LocalDate;
import java.util.List;

@Service
@RequiredArgsConstructor
public class CandleQueryService {

    private final CandleDayRepository candleDayRepository;

    /** Vị trí chưa có nến trong ngày, không tính gapsConfirmed. Ngày chưa có document → cả 96 vị trí. */
    public List<Integer> findMissingSlots(InstrumentId instrumentId, LocalDate day) {
        return candleDayRepository.findById(CandleDayEntity.idOf(instrumentId, day))
                .map(CandleDayEntity::toDomain)
                .orElseGet(() -> DayBucket.empty(instrumentId, day))
                .findMissingSlots();
    }
}
```

- [ ] **Step 3: Chạy test** — Run: `./mvnw -o -q test -Dtest=CandleCommandServiceTest` → Expected: PASS (6 test).

- [ ] **Step 4: Commit**
```bash
git add src/main/java/com/lamld/tradebotmcrs/modules/marketdata/application src/test/java/com/lamld/tradebotmcrs/modules/marketdata/application
git commit -m "feat(trade-bot): add candle write and query services with optimistic retry"
```

---

### Task 12: `integrations/binance` — properties và giới hạn weight

**Files:**
- Create: `src/main/java/com/lamld/tradebotmcrs/integrations/binance/BinanceProperties.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/integrations/binance/BinanceWeightLimiter.java`
- Create: `src/test/java/com/lamld/tradebotmcrs/testsupport/MutableClock.java`
- Test: `src/test/java/com/lamld/tradebotmcrs/integrations/binance/BinanceWeightLimiterTest.java`

- [ ] **Step 1: Test thất bại**

`MutableClock.java`:
```java
package com.lamld.tradebotmcrs.testsupport;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;

/** Clock cho test: đứng yên cho tới khi gọi advance. */
public final class MutableClock extends Clock {

    private Instant now;

    public MutableClock(Instant now) {
        this.now = now;
    }

    public void advance(Duration duration) {
        now = now.plus(duration);
    }

    /** Test E2E dùng chung một bean clock giữa các test nên phải đặt lại giờ ở đầu mỗi test. */
    public void set(Instant newNow) {
        now = newNow;
    }

    @Override
    public ZoneId getZone() {
        return ZoneOffset.UTC;
    }

    @Override
    public Clock withZone(ZoneId zone) {
        return this;
    }

    @Override
    public Instant instant() {
        return now;
    }
}
```

`BinanceWeightLimiterTest.java`:
```java
package com.lamld.tradebotmcrs.integrations.binance;

import com.lamld.tradebotmcrs.common.error.AppException;
import com.lamld.tradebotmcrs.common.error.ErrorCode;
import com.lamld.tradebotmcrs.common.error.ExternalServiceException;
import com.lamld.tradebotmcrs.testsupport.MutableClock;
import org.junit.jupiter.api.Test;

import java.net.URI;
import java.time.Duration;
import java.time.Instant;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatCode;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class BinanceWeightLimiterTest {

    private final MutableClock clock = new MutableClock(Instant.parse("2026-12-02T15:00:10Z"));
    private final BinanceWeightLimiter limiter = new BinanceWeightLimiter(clock,
            new BinanceProperties(URI.create("https://fapi.binance.com"), 100, Duration.ofSeconds(10), List.of(), Duration.ofHours(6)));

    @Test
    void exceedingBudgetPausesUntilNextMinute() {
        limiter.acquire(90);

        assertThatThrownBy(() -> limiter.acquire(20)).satisfies(ex -> assertErrorCode(ex, ErrorCode.EXTERNAL_RATE_LIMITED));

        clock.advance(Duration.ofSeconds(50));
        assertThatCode(() -> limiter.acquire(20)).doesNotThrowAnyException();
    }

    @Test
    void exchangeReportedWeightAboveEightyPercentPauses() {
        limiter.recordUsedWeight(81);

        assertThatThrownBy(() -> limiter.acquire(1)).satisfies(ex -> assertErrorCode(ex, ErrorCode.EXTERNAL_RATE_LIMITED));
    }

    @Test
    void ipBanStopsAllCallsUntilRetryAfter() {
        limiter.pause(Duration.ofSeconds(120), ErrorCode.EXTERNAL_IP_BANNED);

        clock.advance(Duration.ofSeconds(119));
        assertThatThrownBy(() -> limiter.acquire(1)).satisfies(ex -> assertErrorCode(ex, ErrorCode.EXTERNAL_IP_BANNED));

        clock.advance(Duration.ofSeconds(2));
        assertThatCode(() -> limiter.acquire(1)).doesNotThrowAnyException();
    }

    private static void assertErrorCode(Throwable ex, ErrorCode expected) {
        assertThat(ex).isInstanceOf(ExternalServiceException.class);
        assertThat(((AppException) ex).errorCode()).isEqualTo(expected);
    }
}
```
Run: `./mvnw -o -q test -Dtest=BinanceWeightLimiterTest` → Expected: FAIL (compile).

- [ ] **Step 2: Viết code**

`BinanceProperties.java`:
```java
package com.lamld.tradebotmcrs.integrations.binance;

import org.springframework.boot.context.properties.ConfigurationProperties;

import java.net.URI;
import java.time.Duration;
import java.util.List;
import java.util.Objects;

/**
 * Cấu hình gọi Binance USDT-M (tradebot.binance.*).
 *
 * @param weightPerMinute giới hạn tự đặt, mặc định 1200 ≈ một nửa giới hạn của sàn
 * @param retryBackoffs   thời gian chờ giữa các lần thử lại khi lỗi mạng; số phần tử = số lần thử lại
 */
@ConfigurationProperties("tradebot.binance")
public record BinanceProperties(URI restBaseUrl, int weightPerMinute, Duration requestTimeout,
                                List<Duration> retryBackoffs, Duration exchangeInfoTtl) {

    public BinanceProperties {
        Objects.requireNonNull(restBaseUrl, "restBaseUrl");
        Objects.requireNonNull(requestTimeout, "requestTimeout");
        Objects.requireNonNull(exchangeInfoTtl, "exchangeInfoTtl");
        retryBackoffs = List.copyOf(retryBackoffs);
        if (weightPerMinute <= 0) {
            throw new IllegalArgumentException("tradebot.binance.weight-per-minute must be positive");
        }
    }
}
```

`BinanceWeightLimiter.java`:
```java
package com.lamld.tradebotmcrs.integrations.binance;

import com.lamld.tradebotmcrs.common.error.ErrorCode;
import com.lamld.tradebotmcrs.common.error.ExternalServiceException;
import org.springframework.stereotype.Component;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

/**
 * Bộ giới hạn weight dùng chung cho mọi lời gọi fapi (mục 10.9 thiết kế).
 * Không chờ mà ném lỗi ngay: request sync có timeout 60 giây, chờ hết phút thì coin còn lại cũng quá hạn.
 */
@Component
public class BinanceWeightLimiter {

    // Header X-MBX-USED-WEIGHT-1M vượt 80% giới hạn tự đặt thì dừng tới đầu phút kế tiếp
    private static final double PAUSE_RATIO = 0.8;
    private static final long SECONDS_PER_MINUTE = 60;

    private final Clock clock;
    private final int weightPerMinute;

    private long windowMinute = Long.MIN_VALUE;
    private int usedWeight;
    private Instant pausedUntil = Instant.EPOCH;
    private ErrorCode pauseReason = ErrorCode.EXTERNAL_RATE_LIMITED;

    public BinanceWeightLimiter(Clock clock, BinanceProperties properties) {
        this.clock = clock;
        this.weightPerMinute = properties.weightPerMinute();
    }

    /** Giữ chỗ weight trước khi gọi. Đang tạm dừng hoặc hết weight trong phút → ExternalServiceException. */
    public synchronized void acquire(int weight) {
        Instant now = clock.instant();
        if (now.isBefore(pausedUntil)) {
            throw buildPausedError();
        }
        rollWindow(now);
        if (usedWeight + weight > weightPerMinute) {
            pauseUntilNextMinute(now);
            throw buildPausedError();
        }
        usedWeight += weight;
    }

    /** Cập nhật theo weight sàn báo đã dùng trong phút hiện tại. */
    public synchronized void recordUsedWeight(int usedWeightFromExchange) {
        Instant now = clock.instant();
        rollWindow(now);
        usedWeight = Math.max(usedWeight, usedWeightFromExchange);
        if (usedWeight > weightPerMinute * PAUSE_RATIO) {
            pauseUntilNextMinute(now);
        }
    }

    /** Dừng mọi lời gọi trong retryAfter. Dùng cho 429 (EXTERNAL_RATE_LIMITED) và 418 (EXTERNAL_IP_BANNED). */
    public synchronized void pause(Duration retryAfter, ErrorCode reason) {
        Instant until = clock.instant().plus(retryAfter);
        if (until.isAfter(pausedUntil)) {
            pausedUntil = until;
            pauseReason = reason;
        }
    }

    private void rollWindow(Instant now) {
        long minute = now.getEpochSecond() / SECONDS_PER_MINUTE;
        if (minute != windowMinute) {
            windowMinute = minute;
            usedWeight = 0;
        }
    }

    private void pauseUntilNextMinute(Instant now) {
        long nextMinute = now.getEpochSecond() / SECONDS_PER_MINUTE + 1;
        Instant until = Instant.ofEpochSecond(nextMinute * SECONDS_PER_MINUTE);
        if (until.isAfter(pausedUntil)) {
            pausedUntil = until;
            pauseReason = ErrorCode.EXTERNAL_RATE_LIMITED;
        }
    }

    private ExternalServiceException buildPausedError() {
        return new ExternalServiceException(pauseReason, "Binance calls paused until " + pausedUntil, null);
    }
}
```

- [ ] **Step 3: Chạy test** — Run: `./mvnw -o -q test -Dtest=BinanceWeightLimiterTest` → Expected: PASS.

- [ ] **Step 4: Commit**
```bash
git add src/main/java/com/lamld/tradebotmcrs/integrations src/test/java/com/lamld/tradebotmcrs/integrations src/test/java/com/lamld/tradebotmcrs/testsupport
git commit -m "feat(trade-bot): add binance properties and shared weight limiter"
```

---

### Task 13: `BinanceKlineProvider` — adapter REST

**Files:**
- Create: `src/main/java/com/lamld/tradebotmcrs/integrations/binance/BinanceKlineProvider.java`
- Test: `src/test/java/com/lamld/tradebotmcrs/integrations/binance/BinanceKlineProviderTest.java`
- Test: `src/test/java/com/lamld/tradebotmcrs/integrations/binance/BinanceKlineProviderLiveTest.java` (tắt mặc định)

- [ ] **Step 1: Test thất bại**

```java
package com.lamld.tradebotmcrs.integrations.binance;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.github.tomakehurst.wiremock.http.Fault;
import com.github.tomakehurst.wiremock.junit5.WireMockExtension;
import com.github.tomakehurst.wiremock.stubbing.Scenario;
import com.lamld.tradebotmcrs.common.error.AppException;
import com.lamld.tradebotmcrs.common.error.ErrorCode;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.Candle;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.exchange.CandleQuery;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.exchange.ExchangeSymbol;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.ExchangeStatus;
import com.lamld.tradebotmcrs.testsupport.MutableClock;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.RegisterExtension;

import java.net.URI;
import java.time.Duration;
import java.time.Instant;
import java.util.List;

import static com.github.tomakehurst.wiremock.client.WireMock.aResponse;
import static com.github.tomakehurst.wiremock.client.WireMock.equalTo;
import static com.github.tomakehurst.wiremock.client.WireMock.get;
import static com.github.tomakehurst.wiremock.client.WireMock.getRequestedFor;
import static com.github.tomakehurst.wiremock.client.WireMock.okJson;
import static com.github.tomakehurst.wiremock.client.WireMock.urlPathEqualTo;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.wireMockConfig;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class BinanceKlineProviderTest {

    @RegisterExtension
    static WireMockExtension binance = WireMockExtension.newInstance().options(wireMockConfig().dynamicPort()).build();

    private static final Instant OPEN_TIME = Instant.parse("2026-12-02T14:45:00Z");

    private final MutableClock clock = new MutableClock(Instant.parse("2026-12-02T15:00:10Z"));
    private BinanceKlineProvider provider;

    @BeforeEach
    void setUp() {
        BinanceProperties properties = new BinanceProperties(URI.create(binance.baseUrl()), 1200,
                Duration.ofSeconds(2), List.of(Duration.ZERO), Duration.ofHours(6));
        provider = new BinanceKlineProvider(new ObjectMapper(), new BinanceWeightLimiter(clock, properties), properties, clock);
    }

    @Test
    void findM15CandlesParsesKlineRows() {
        long openMillis = OPEN_TIME.toEpochMilli();
        binance.stubFor(get(urlPathEqualTo("/fapi/v1/klines"))
                .withQueryParam("symbol", equalTo("BTCUSDT"))
                .withQueryParam("interval", equalTo("15m"))
                .withQueryParam("startTime", equalTo(String.valueOf(openMillis)))
                .withQueryParam("limit", equalTo("1000"))
                .willReturn(okJson("[[" + openMillis + ",\"97010.1\",\"97120.0\",\"96980.5\",\"97055.3\",\"812.4\","
                        + (openMillis + 899_999) + ",\"78843210.2\",44,\"1\",\"2\",\"0\"]]")
                        .withHeader("X-MBX-USED-WEIGHT-1M", "5")));

        List<Candle> candles = provider.findM15Candles(new CandleQuery("BTCUSDT", OPEN_TIME, 1000));

        assertThat(candles).containsExactly(new Candle(OPEN_TIME, 97010.1, 97120.0, 96980.5, 97055.3, 812.4, 78843210.2));
    }

    @Test
    void rateLimitPausesFollowingCallsWithoutHittingExchange() {
        binance.stubFor(get(urlPathEqualTo("/fapi/v1/time"))
                .willReturn(aResponse().withStatus(429).withHeader("Retry-After", "30")));

        assertThatThrownBy(() -> provider.getServerTime()).satisfies(ex -> assertErrorCode(ex, ErrorCode.EXTERNAL_RATE_LIMITED));
        assertThatThrownBy(() -> provider.getServerTime()).satisfies(ex -> assertErrorCode(ex, ErrorCode.EXTERNAL_RATE_LIMITED));

        binance.verify(1, getRequestedFor(urlPathEqualTo("/fapi/v1/time")));
    }

    @Test
    void ipBanIsReportedAsIpBanned() {
        binance.stubFor(get(urlPathEqualTo("/fapi/v1/time"))
                .willReturn(aResponse().withStatus(418).withHeader("Retry-After", "600")));

        assertThatThrownBy(() -> provider.getServerTime()).satisfies(ex -> assertErrorCode(ex, ErrorCode.EXTERNAL_IP_BANNED));
    }

    @Test
    void networkErrorIsRetried() {
        binance.stubFor(get(urlPathEqualTo("/fapi/v1/time")).inScenario("flaky")
                .whenScenarioStateIs(Scenario.STARTED)
                .willReturn(aResponse().withFault(Fault.CONNECTION_RESET_BY_PEER))
                .willSetStateTo("recovered"));
        binance.stubFor(get(urlPathEqualTo("/fapi/v1/time")).inScenario("flaky")
                .whenScenarioStateIs("recovered")
                .willReturn(okJson("{\"serverTime\":1796137205000}")));

        assertThat(provider.getServerTime()).isEqualTo(Instant.ofEpochMilli(1796137205000L));
        binance.verify(2, getRequestedFor(urlPathEqualTo("/fapi/v1/time")));
    }

    @Test
    void serverErrorBecomesExternalServiceFailed() {
        binance.stubFor(get(urlPathEqualTo("/fapi/v1/time")).willReturn(aResponse().withStatus(500).withBody("boom")));

        assertThatThrownBy(() -> provider.getServerTime()).satisfies(ex -> assertErrorCode(ex, ErrorCode.EXTERNAL_SERVICE_FAILED));
    }

    @Test
    void exchangeInfoIsParsedAndCachedForTtl() {
        binance.stubFor(get(urlPathEqualTo("/fapi/v1/exchangeInfo")).willReturn(okJson("""
                {"symbols":[{"symbol":"BTCUSDT","status":"TRADING","contractType":"PERPETUAL","quoteAsset":"USDT",
                  "onboardDate":1569398400000,"deliveryDate":4133404800000,
                  "filters":[{"filterType":"PRICE_FILTER","tickSize":"0.10"},{"filterType":"LOT_SIZE","stepSize":"0.001"}]},
                 {"symbol":"OLDUSDT","status":"DELIVERING","contractType":"PERPETUAL","quoteAsset":"USDT",
                  "onboardDate":1569398400000,"deliveryDate":1700000000000,
                  "filters":[{"filterType":"PRICE_FILTER","tickSize":"0.01"},{"filterType":"LOT_SIZE","stepSize":"1"}]}]}
                """)));

        List<ExchangeSymbol> symbols = provider.findExchangeSymbols();
        provider.findExchangeSymbols();

        assertThat(symbols.getFirst()).isEqualTo(new ExchangeSymbol("BTCUSDT", ExchangeStatus.TRADING, true,
                Instant.ofEpochMilli(1569398400000L), Instant.ofEpochMilli(4133404800000L), 0.1, 0.001));
        assertThat(symbols.get(1).status()).isEqualTo(ExchangeStatus.OTHER);
        binance.verify(1, getRequestedFor(urlPathEqualTo("/fapi/v1/exchangeInfo")));

        clock.advance(Duration.ofHours(7));
        provider.findExchangeSymbols();
        binance.verify(2, getRequestedFor(urlPathEqualTo("/fapi/v1/exchangeInfo")));
    }

    private static void assertErrorCode(Throwable ex, ErrorCode expected) {
        assertThat(ex).isInstanceOf(AppException.class);
        assertThat(((AppException) ex).errorCode()).isEqualTo(expected);
    }
}
```
Run: `./mvnw -o -q test -Dtest=BinanceKlineProviderTest` → Expected: FAIL (compile).

- [ ] **Step 2: Viết code**

`BinanceKlineProvider.java`:
```java
package com.lamld.tradebotmcrs.integrations.binance;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.lamld.tradebotmcrs.common.error.ErrorCode;
import com.lamld.tradebotmcrs.common.error.ExternalServiceException;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.Candle;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.exchange.CandleQuery;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.exchange.ExchangeSymbol;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.exchange.MarketDataProvider;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.ExchangeStatus;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

/** Adapter REST Binance USDT-M Futures, cài đặt port MarketDataProvider. Nơi duy nhất gọi fapi.binance.com. */
@Slf4j
@Component
public class BinanceKlineProvider implements MarketDataProvider {

    private static final String USED_WEIGHT_HEADER = "X-MBX-USED-WEIGHT-1M";
    private static final Duration DEFAULT_RETRY_AFTER = Duration.ofSeconds(60);
    private static final int LIGHT_REQUEST_WEIGHT = 1;
    private static final int MAX_ERROR_BODY_CHARS = 300;
    private static final int STATUS_OK = 200;
    private static final int STATUS_RATE_LIMITED = 429;
    private static final int STATUS_IP_BANNED = 418;

    private final HttpClient httpClient;
    private final ObjectMapper objectMapper;
    private final BinanceWeightLimiter weightLimiter;
    private final BinanceProperties properties;
    private final Clock clock;
    private volatile CachedSymbols cachedSymbols;

    public BinanceKlineProvider(ObjectMapper objectMapper, BinanceWeightLimiter weightLimiter,
                                BinanceProperties properties, Clock clock) {
        this.httpClient = HttpClient.newBuilder().connectTimeout(properties.requestTimeout()).build();
        this.objectMapper = objectMapper;
        this.weightLimiter = weightLimiter;
        this.properties = properties;
        this.clock = clock;
    }

    @Override
    public Instant getServerTime() {
        JsonNode body = getJson("/fapi/v1/time", Map.of(), LIGHT_REQUEST_WEIGHT);
        return Instant.ofEpochMilli(body.path("serverTime").asLong());
    }

    @Override
    public List<Candle> findM15Candles(CandleQuery query) {
        Map<String, String> params = new LinkedHashMap<>();
        params.put("symbol", query.symbol());
        params.put("interval", "15m");
        params.put("startTime", String.valueOf(query.fromInclusive().toEpochMilli()));
        params.put("limit", String.valueOf(query.limit()));
        JsonNode rows = getJson("/fapi/v1/klines", params, calculateKlinesWeight(query.limit()));
        List<Candle> candles = new ArrayList<>(rows.size());
        for (JsonNode row : rows) {
            candles.add(toCandle(row));
        }
        return candles;
    }

    @Override
    public List<ExchangeSymbol> findExchangeSymbols() {
        Instant now = clock.instant();
        CachedSymbols cached = cachedSymbols;
        if (cached != null && cached.fetchedAt().plus(properties.exchangeInfoTtl()).isAfter(now)) {
            return cached.symbols();
        }
        JsonNode body = getJson("/fapi/v1/exchangeInfo", Map.of(), LIGHT_REQUEST_WEIGHT);
        List<ExchangeSymbol> symbols = new ArrayList<>();
        for (JsonNode node : body.path("symbols")) {
            symbols.add(toExchangeSymbol(node));
        }
        cachedSymbols = new CachedSymbols(List.copyOf(symbols), now);
        return cachedSymbols.symbols();
    }

    /** Weight của klines theo tài liệu Binance: limit < 100 → 1, < 500 → 2, ≤ 1000 → 5. */
    static int calculateKlinesWeight(int limit) {
        if (limit < 100) {
            return 1;
        }
        return limit < 500 ? 2 : 5;
    }

    private JsonNode getJson(String path, Map<String, String> params, int weight) {
        HttpRequest request = HttpRequest.newBuilder(buildUri(path, params)).timeout(properties.requestTimeout()).GET().build();
        List<Duration> backoffs = properties.retryBackoffs();
        for (int attempt = 0; ; attempt++) {
            weightLimiter.acquire(weight);
            try {
                HttpResponse<String> response = httpClient.send(request, HttpResponse.BodyHandlers.ofString());
                response.headers().firstValue(USED_WEIGHT_HEADER).map(Integer::parseInt).ifPresent(weightLimiter::recordUsedWeight);
                return parseBody(path, response);
            } catch (IOException ex) {
                if (attempt >= backoffs.size()) {
                    throw new ExternalServiceException(ErrorCode.EXTERNAL_SERVICE_FAILED, "Binance request failed: " + path, ex);
                }
                log.warn("BINANCE_RETRY path={} attempt={}", path, attempt + 1);
                sleep(backoffs.get(attempt));
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new ExternalServiceException(ErrorCode.EXTERNAL_SERVICE_FAILED, "Binance request interrupted: " + path, ex);
            }
        }
    }

    private JsonNode parseBody(String path, HttpResponse<String> response) {
        int status = response.statusCode();
        if (status == STATUS_RATE_LIMITED || status == STATUS_IP_BANNED) {
            throw pauseForRateLimit(path, response);
        }
        if (status != STATUS_OK) {
            throw new ExternalServiceException(ErrorCode.EXTERNAL_SERVICE_FAILED,
                    "Binance " + path + " returned " + status + ": " + truncate(response.body()), null);
        }
        try {
            return objectMapper.readTree(response.body());
        } catch (JsonProcessingException ex) {
            throw new ExternalServiceException(ErrorCode.EXTERNAL_SERVICE_FAILED, "Binance " + path + " returned invalid JSON", ex);
        }
    }

    private ExternalServiceException pauseForRateLimit(String path, HttpResponse<String> response) {
        boolean isBanned = response.statusCode() == STATUS_IP_BANNED;
        ErrorCode errorCode = isBanned ? ErrorCode.EXTERNAL_IP_BANNED : ErrorCode.EXTERNAL_RATE_LIMITED;
        Duration retryAfter = response.headers().firstValue("Retry-After")
                .map(value -> Duration.ofSeconds(Long.parseLong(value.trim())))
                .orElse(DEFAULT_RETRY_AFTER);
        weightLimiter.pause(retryAfter, errorCode);
        if (isBanned) {
            log.error("BINANCE_IP_BANNED path={} retryAfterSeconds={}", path, retryAfter.toSeconds());
        } else {
            log.warn("BINANCE_RATE_LIMITED path={} retryAfterSeconds={}", path, retryAfter.toSeconds());
        }
        return new ExternalServiceException(errorCode, "Binance " + path + " returned " + response.statusCode(), null);
    }

    private URI buildUri(String path, Map<String, String> params) {
        String base = properties.restBaseUrl().toString().replaceAll("/+$", "");
        String query = params.entrySet().stream()
                .map(entry -> entry.getKey() + "=" + URLEncoder.encode(entry.getValue(), StandardCharsets.UTF_8))
                .collect(Collectors.joining("&"));
        return URI.create(query.isEmpty() ? base + path : base + path + "?" + query);
    }

    // Hàng kline: [openTime, open, high, low, close, volume, closeTime, quoteVolume, ...], giá là chuỗi số
    private static Candle toCandle(JsonNode row) {
        return new Candle(Instant.ofEpochMilli(row.get(0).asLong()),
                row.get(1).asDouble(), row.get(2).asDouble(), row.get(3).asDouble(), row.get(4).asDouble(),
                row.get(5).asDouble(), row.get(7).asDouble());
    }

    private static ExchangeSymbol toExchangeSymbol(JsonNode node) {
        boolean isUsdtPerpetual = "PERPETUAL".equals(node.path("contractType").asText())
                && "USDT".equals(node.path("quoteAsset").asText());
        return new ExchangeSymbol(node.path("symbol").asText(), toExchangeStatus(node.path("status").asText()), isUsdtPerpetual,
                Instant.ofEpochMilli(node.path("onboardDate").asLong()), Instant.ofEpochMilli(node.path("deliveryDate").asLong()),
                getFilterValue(node, "PRICE_FILTER", "tickSize"), getFilterValue(node, "LOT_SIZE", "stepSize"));
    }

    private static ExchangeStatus toExchangeStatus(String raw) {
        return Arrays.stream(ExchangeStatus.values())
                .filter(status -> status.name().equals(raw))
                .findFirst()
                .orElseGet(() -> {
                    log.warn("BINANCE_UNKNOWN_STATUS status={}", raw);
                    return ExchangeStatus.OTHER;
                });
    }

    private static double getFilterValue(JsonNode symbol, String filterType, String field) {
        for (JsonNode filter : symbol.path("filters")) {
            if (filterType.equals(filter.path("filterType").asText())) {
                return filter.path(field).asDouble();
            }
        }
        throw new ExternalServiceException(ErrorCode.EXTERNAL_SERVICE_FAILED,
                "Binance symbol " + symbol.path("symbol").asText() + " has no " + filterType, null);
    }

    private static String truncate(String body) {
        return body.length() <= MAX_ERROR_BODY_CHARS ? body : body.substring(0, MAX_ERROR_BODY_CHARS);
    }

    private static void sleep(Duration duration) {
        try {
            Thread.sleep(duration.toMillis());
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new ExternalServiceException(ErrorCode.EXTERNAL_SERVICE_FAILED, "Interrupted while waiting to retry Binance", ex);
        }
    }

    private record CachedSymbols(List<ExchangeSymbol> symbols, Instant fetchedAt) {
    }
}
```

- [ ] **Step 3: Chạy test** — Run: `./mvnw -o -q test -Dtest='BinanceKlineProviderTest,ArchitectureRulesTest'` → Expected: PASS (6 + 5 test; ArchUnit xác nhận `java.net.http` chỉ nằm trong `integrations`).

- [ ] **Step 4: Test gọi Binance thật (mục 15 thiết kế), chỉ chạy khi bật biến môi trường**

`BinanceKlineProviderLiveTest.java`:
```java
package com.lamld.tradebotmcrs.integrations.binance;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.Candle;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.exchange.CandleQuery;
import com.lamld.tradebotmcrs.modules.marketdata.domain.series.CandleValidator;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;

import java.net.URI;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;

/** Gọi fapi.binance.com thật cho 1 coin trong 1 ngày. Chạy: BINANCE_LIVE_TEST=true ./mvnw -o -q test -Dtest=BinanceKlineProviderLiveTest */
@EnabledIfEnvironmentVariable(named = "BINANCE_LIVE_TEST", matches = "true")
class BinanceKlineProviderLiveTest {

    @Test
    void fetchesOneFullDayOfBtcCandles() {
        Clock clock = Clock.systemUTC();
        BinanceProperties properties = new BinanceProperties(URI.create("https://fapi.binance.com"), 1200,
                Duration.ofSeconds(10), List.of(Duration.ofMillis(500)), Duration.ofHours(6));
        BinanceKlineProvider provider = new BinanceKlineProvider(new ObjectMapper(),
                new BinanceWeightLimiter(clock, properties), properties, clock);
        Instant dayStart = Instant.parse("2026-11-01T00:00:00Z");

        List<Candle> candles = provider.findM15Candles(new CandleQuery("BTCUSDT", dayStart, 96));

        assertThat(candles).hasSize(96).allMatch(CandleValidator::isValid);
        assertThat(candles.getFirst().openTime()).isEqualTo(dayStart);
    }
}
```
Run: `./mvnw -o -q test -Dtest=BinanceKlineProviderLiveTest` → Expected: `Tests run: 1, Skipped: 1` (không bật biến môi trường).

- [ ] **Step 5: Commit**
```bash
git add src/main/java/com/lamld/tradebotmcrs/integrations/binance src/test/java/com/lamld/tradebotmcrs/integrations/binance
git commit -m "feat(trade-bot): add binance usdt-m rest adapter"
```

---

### Task 14: Quản lý instrument — service và API admin

**Files:**
- Create: `src/main/java/com/lamld/tradebotmcrs/modules/marketdata/application/command/CreateInstrumentCommand.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/modules/marketdata/application/command/UpdateInstrumentCommand.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/modules/marketdata/application/InstrumentCommandService.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/modules/marketdata/application/InstrumentQueryService.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/modules/marketdata/api/request/CreateInstrumentRequest.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/modules/marketdata/api/request/UpdateInstrumentRequest.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/modules/marketdata/api/response/InstrumentResponse.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/modules/marketdata/api/InstrumentAdminController.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/modules/marketdata/api/InstrumentController.java`
- Test: `src/test/java/com/lamld/tradebotmcrs/modules/marketdata/application/InstrumentCommandServiceTest.java`
- Test: `src/test/java/com/lamld/tradebotmcrs/modules/marketdata/api/InstrumentAdminControllerTest.java`

- [ ] **Step 1: Test thất bại cho service**

```java
package com.lamld.tradebotmcrs.modules.marketdata.application;

import com.lamld.tradebotmcrs.common.error.AppException;
import com.lamld.tradebotmcrs.common.error.ConflictException;
import com.lamld.tradebotmcrs.common.error.ErrorCode;
import com.lamld.tradebotmcrs.common.error.ValidationException;
import com.lamld.tradebotmcrs.modules.marketdata.application.command.CreateInstrumentCommand;
import com.lamld.tradebotmcrs.modules.marketdata.application.command.UpdateInstrumentCommand;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.exchange.ExchangeSymbol;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.Instrument;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.InstrumentId;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.exchange.MarketDataProvider;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.TradingCosts;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.ExchangeStatus;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.MarketSource;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.SyncStatus;
import com.lamld.tradebotmcrs.modules.marketdata.infrastructure.persistence.InstrumentEntity;
import com.lamld.tradebotmcrs.modules.marketdata.infrastructure.persistence.InstrumentRepository;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Optional;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class InstrumentCommandServiceTest {

    private static final Instant NOW = Instant.parse("2026-12-02T15:00:00Z");
    private static final InstrumentId BTC = new InstrumentId(MarketSource.BINANCE_UM, "BTCUSDT");
    private static final ExchangeSymbol BTC_SYMBOL = new ExchangeSymbol("BTCUSDT", ExchangeStatus.TRADING, true,
            Instant.parse("2019-09-25T08:00:00Z"), Instant.parse("2100-12-25T08:00:00Z"), 0.1, 0.001);

    @Mock
    private InstrumentRepository instrumentRepository;
    @Mock
    private MarketDataProvider marketDataProvider;

    private InstrumentCommandService service;

    @BeforeEach
    void setUp() {
        service = new InstrumentCommandService(instrumentRepository, marketDataProvider, Clock.fixed(NOW, ZoneOffset.UTC));
    }

    @Test
    void createFillsExchangeInfoAndSaves() {
        when(instrumentRepository.existsById("BINANCE_UM:BTCUSDT")).thenReturn(false);
        when(marketDataProvider.findExchangeSymbols()).thenReturn(List.of(BTC_SYMBOL));

        Instrument created = service.createInstrument(new CreateInstrumentCommand(BTC, true));

        assertThat(created.exchange().tickSize()).isEqualTo(0.1);
        assertThat(created.exchange().refreshedAt()).isEqualTo(NOW);
        assertThat(created.syncState().status()).isEqualTo(SyncStatus.NEW);
        verify(instrumentRepository).save(any(InstrumentEntity.class));
    }

    @Test
    void createRejectsDuplicate() {
        when(instrumentRepository.existsById("BINANCE_UM:BTCUSDT")).thenReturn(true);

        assertThatThrownBy(() -> service.createInstrument(new CreateInstrumentCommand(BTC, true))).isInstanceOf(ConflictException.class);
        verify(instrumentRepository, never()).save(any());
    }

    @Test
    void createRejectsUnknownSymbol() {
        when(instrumentRepository.existsById("BINANCE_UM:BTCUSDT")).thenReturn(false);
        when(marketDataProvider.findExchangeSymbols()).thenReturn(List.of());

        assertThatThrownBy(() -> service.createInstrument(new CreateInstrumentCommand(BTC, true)))
                .satisfies(ex -> assertThat(((AppException) ex).errorCode()).isEqualTo(ErrorCode.SYMBOL_NOT_FOUND));
    }

    @Test
    void createRejectsNonPerpetualContract() {
        ExchangeSymbol quarterly = new ExchangeSymbol("BTCUSDT", ExchangeStatus.TRADING, false,
                BTC_SYMBOL.onboardDate(), BTC_SYMBOL.deliveryDate(), 0.1, 0.001);
        when(instrumentRepository.existsById("BINANCE_UM:BTCUSDT")).thenReturn(false);
        when(marketDataProvider.findExchangeSymbols()).thenReturn(List.of(quarterly));

        assertThatThrownBy(() -> service.createInstrument(new CreateInstrumentCommand(BTC, true))).isInstanceOf(ValidationException.class);
    }

    @Test
    void updateChangesOnlyProvidedFields() {
        Instrument existing = Instrument.create(BTC, com.lamld.tradebotmcrs.modules.marketdata.domain.model.ExchangeInfo.from(BTC_SYMBOL, NOW), true);
        when(instrumentRepository.findById("BINANCE_UM:BTCUSDT")).thenReturn(Optional.of(InstrumentEntity.from(existing)));

        Instrument updated = service.updateInstrument(BTC, new UpdateInstrumentCommand(null, 4, null, List.of("top100")));

        assertThat(updated.costs()).isEqualTo(new TradingCosts(4, 2));
        assertThat(updated.tags()).containsExactly("top100");
        assertThat(updated.active()).isTrue();
        verify(instrumentRepository).save(any(InstrumentEntity.class));
    }
}
```
Run: `./mvnw -o -q test -Dtest=InstrumentCommandServiceTest` → Expected: FAIL (compile).

- [ ] **Step 2: Viết command và service**

`CreateInstrumentCommand.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.application.command;

import com.lamld.tradebotmcrs.modules.marketdata.domain.model.InstrumentId;

public record CreateInstrumentCommand(InstrumentId instrumentId, boolean active) {
}
```

`UpdateInstrumentCommand.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.application.command;

import java.util.List;

/** PATCH: trường null = giữ nguyên giá trị hiện tại. */
public record UpdateInstrumentCommand(Boolean active, Integer feeBps, Integer slippageBps, List<String> tags) {
}
```

`InstrumentCommandService.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.application;

import com.lamld.tradebotmcrs.common.error.ConflictException;
import com.lamld.tradebotmcrs.common.error.ErrorCode;
import com.lamld.tradebotmcrs.common.error.NotFoundException;
import com.lamld.tradebotmcrs.common.util.Ensure;
import com.lamld.tradebotmcrs.modules.marketdata.application.command.CreateInstrumentCommand;
import com.lamld.tradebotmcrs.modules.marketdata.application.command.UpdateInstrumentCommand;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.ExchangeInfo;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.exchange.ExchangeSymbol;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.Instrument;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.InstrumentId;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.exchange.MarketDataProvider;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.TradingCosts;
import com.lamld.tradebotmcrs.modules.marketdata.infrastructure.persistence.InstrumentEntity;
import com.lamld.tradebotmcrs.modules.marketdata.infrastructure.persistence.InstrumentRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;

import java.time.Clock;

@Slf4j
@Service
@RequiredArgsConstructor
public class InstrumentCommandService {

    private final InstrumentRepository instrumentRepository;
    private final MarketDataProvider marketDataProvider;
    private final Clock clock;

    /** Thêm coin; thông tin hợp đồng lấy từ exchangeInfo của sàn. Coin đã gỡ (chỉ còn trong kho file) được hỗ trợ ở P2. */
    public Instrument createInstrument(CreateInstrumentCommand command) {
        String id = command.instrumentId().value();
        if (instrumentRepository.existsById(id)) {
            throw new ConflictException("Instrument already exists: " + id);
        }
        ExchangeSymbol symbol = findExchangeSymbol(command.instrumentId().symbol());
        Ensure.isTrue(symbol.perpetual(), "Only USDT-M perpetual contracts are supported: " + id);
        Instrument instrument = Instrument.create(command.instrumentId(), ExchangeInfo.from(symbol, clock.instant()), command.active());
        instrumentRepository.save(InstrumentEntity.from(instrument));
        log.info("INSTRUMENT_CREATED instrument={} active={}", id, command.active());
        return instrument;
    }

    public Instrument updateInstrument(InstrumentId instrumentId, UpdateInstrumentCommand command) {
        Instrument instrument = Ensure.found(instrumentRepository.findById(instrumentId.value()), "Instrument", instrumentId.value())
                .toDomain();
        Instrument updated = applyChanges(instrument, command);
        instrumentRepository.save(InstrumentEntity.from(updated));
        log.info("INSTRUMENT_UPDATED instrument={} active={}", instrumentId.value(), updated.active());
        return updated;
    }

    private ExchangeSymbol findExchangeSymbol(String symbol) {
        return marketDataProvider.findExchangeSymbols().stream()
                .filter(candidate -> candidate.symbol().equals(symbol))
                .findFirst()
                .orElseThrow(() -> new NotFoundException(ErrorCode.SYMBOL_NOT_FOUND, "Symbol not found on exchange: " + symbol));
    }

    private static Instrument applyChanges(Instrument instrument, UpdateInstrumentCommand command) {
        Instrument updated = instrument;
        if (command.active() != null) {
            updated = updated.withActive(command.active());
        }
        if (command.feeBps() != null || command.slippageBps() != null) {
            TradingCosts current = updated.costs();
            int feeBps = command.feeBps() != null ? command.feeBps() : current.feeBps();
            int slippageBps = command.slippageBps() != null ? command.slippageBps() : current.slippageBps();
            updated = updated.withCosts(new TradingCosts(feeBps, slippageBps));
        }
        if (command.tags() != null) {
            updated = updated.withTags(command.tags());
        }
        return updated;
    }
}
```

`InstrumentQueryService.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.application;

import com.lamld.tradebotmcrs.modules.marketdata.domain.model.Instrument;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.InstrumentFilter;
import com.lamld.tradebotmcrs.modules.marketdata.infrastructure.persistence.InstrumentEntity;
import com.lamld.tradebotmcrs.modules.marketdata.infrastructure.persistence.InstrumentRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;

import java.util.List;

@Service
@RequiredArgsConstructor
public class InstrumentQueryService {

    private final InstrumentRepository instrumentRepository;

    /** Khoảng 100 mã nên trả cả danh sách, không phân trang. */
    public List<Instrument> searchInstruments(InstrumentFilter filter) {
        return instrumentRepository.search(filter).stream().map(InstrumentEntity::toDomain).toList();
    }
}
```

Run: `./mvnw -o -q test -Dtest=InstrumentCommandServiceTest` → Expected: PASS (5 test).

- [ ] **Step 3: Test thất bại cho controller admin**

```java
package com.lamld.tradebotmcrs.modules.marketdata.api;

import com.lamld.tradebotmcrs.common.api.ApiExceptionHandler;
import com.lamld.tradebotmcrs.modules.marketdata.application.InstrumentCommandService;
import com.lamld.tradebotmcrs.modules.marketdata.application.command.CreateInstrumentCommand;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.ExchangeInfo;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.Instrument;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.InstrumentId;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.ExchangeStatus;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.MarketSource;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import java.time.Instant;

import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@ExtendWith(MockitoExtension.class)
class InstrumentAdminControllerTest {

    @Mock
    private InstrumentCommandService instrumentCommandService;

    private MockMvc mockMvc;

    @BeforeEach
    void setUp() {
        mockMvc = MockMvcBuilders.standaloneSetup(new InstrumentAdminController(instrumentCommandService))
                .setControllerAdvice(new ApiExceptionHandler())
                .build();
    }

    @Test
    void createReturnsInstrument() throws Exception {
        InstrumentId btc = new InstrumentId(MarketSource.BINANCE_UM, "BTCUSDT");
        ExchangeInfo exchange = new ExchangeInfo(ExchangeStatus.TRADING, Instant.parse("2019-09-25T08:00:00Z"),
                Instant.parse("2100-12-25T08:00:00Z"), 0.1, 0.001, Instant.parse("2026-12-02T15:00:00Z"));
        when(instrumentCommandService.createInstrument(new CreateInstrumentCommand(btc, true)))
                .thenReturn(Instrument.create(btc, exchange, true));

        mockMvc.perform(post("/v1/admin/instruments").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"source\":\"BINANCE_UM\",\"symbol\":\"btcusdt\",\"active\":true}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.id").value("BINANCE_UM:BTCUSDT"))
                .andExpect(jsonPath("$.data.syncStatus").value("NEW"))
                .andExpect(jsonPath("$.data.feeBps").value(5));
    }

    @Test
    void createWithoutSymbolIsRejected() throws Exception {
        mockMvc.perform(post("/v1/admin/instruments").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"source\":\"BINANCE_UM\",\"active\":true}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.fieldErrors[0].field").value("symbol"));
    }
}
```
Run: `./mvnw -o -q test -Dtest=InstrumentAdminControllerTest` → Expected: FAIL (compile).

- [ ] **Step 4: Viết request, response, controller**

`CreateInstrumentRequest.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.api.request;

import com.lamld.tradebotmcrs.modules.marketdata.application.command.CreateInstrumentCommand;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.InstrumentId;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.MarketSource;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public record CreateInstrumentRequest(@NotNull MarketSource source, @NotBlank String symbol, @NotNull Boolean active) {

    public CreateInstrumentCommand toCommand() {
        return new CreateInstrumentCommand(new InstrumentId(source, symbol), active);
    }
}
```

`UpdateInstrumentRequest.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.api.request;

import com.lamld.tradebotmcrs.modules.marketdata.application.command.UpdateInstrumentCommand;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;

import java.util.List;

/** PATCH: bỏ trường nào thì giữ nguyên trường đó. */
public record UpdateInstrumentRequest(Boolean active, @Min(0) @Max(1000) Integer feeBps,
                                      @Min(0) @Max(1000) Integer slippageBps, List<String> tags) {

    public UpdateInstrumentCommand toCommand() {
        return new UpdateInstrumentCommand(active, feeBps, slippageBps, tags);
    }
}
```

`InstrumentResponse.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.api.response;

import com.lamld.tradebotmcrs.common.error.ErrorCode;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.Instrument;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.AssetClass;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.ContractType;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.ExchangeStatus;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.MarketSource;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.SyncStatus;

import java.time.Instant;
import java.util.List;

public record InstrumentResponse(String id, MarketSource source, String symbol, AssetClass assetClass,
                                 ContractType contract, boolean active, ExchangeStatus exchangeStatus,
                                 Instant onboardDate, double tickSize, double stepSize, int feeBps, int slippageBps,
                                 boolean allowShort, SyncStatus syncStatus, Instant historyStart,
                                 Instant lastClosedOpenTime, Instant lastSyncAt, ErrorCode lastError, List<String> tags) {

    public static InstrumentResponse from(Instrument instrument) {
        return new InstrumentResponse(instrument.id().value(), instrument.id().source(), instrument.id().symbol(),
                instrument.assetClass(), instrument.contract(), instrument.active(), instrument.exchange().status(),
                instrument.exchange().onboardDate(), instrument.exchange().tickSize(), instrument.exchange().stepSize(),
                instrument.costs().feeBps(), instrument.costs().slippageBps(), instrument.allowShort(),
                instrument.syncState().status(), instrument.syncState().historyStart(),
                instrument.syncState().lastClosedOpenTime(), instrument.syncState().lastSyncAt(),
                instrument.syncState().lastError(), instrument.tags());
    }
}
```

`InstrumentAdminController.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.api;

import com.lamld.tradebotmcrs.common.api.ApiResponse;
import com.lamld.tradebotmcrs.common.api.ProblemDetailApi;
import com.lamld.tradebotmcrs.common.security.Permissions;
import com.lamld.tradebotmcrs.modules.marketdata.api.request.CreateInstrumentRequest;
import com.lamld.tradebotmcrs.modules.marketdata.api.request.UpdateInstrumentRequest;
import com.lamld.tradebotmcrs.modules.marketdata.api.response.InstrumentResponse;
import com.lamld.tradebotmcrs.modules.marketdata.application.InstrumentCommandService;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.InstrumentId;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@ProblemDetailApi
@RestController
@RequestMapping("/v1/admin/instruments")
@RequiredArgsConstructor
@PreAuthorize(Permissions.TRADE_BOT_ADMIN)
public class InstrumentAdminController {

    private final InstrumentCommandService instrumentCommandService;

    @PostMapping
    public ApiResponse<InstrumentResponse> createInstrument(@RequestBody @Valid CreateInstrumentRequest request) {
        return ApiResponse.ok(InstrumentResponse.from(instrumentCommandService.createInstrument(request.toCommand())));
    }

    @PatchMapping("/{instrumentId}")
    public ApiResponse<InstrumentResponse> updateInstrument(@PathVariable String instrumentId,
                                                            @RequestBody @Valid UpdateInstrumentRequest request) {
        return ApiResponse.ok(InstrumentResponse.from(
                instrumentCommandService.updateInstrument(InstrumentId.parse(instrumentId), request.toCommand())));
    }
}
```

`InstrumentController.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.api;

import com.lamld.tradebotmcrs.common.api.ApiResponse;
import com.lamld.tradebotmcrs.common.api.ProblemDetailApi;
import com.lamld.tradebotmcrs.common.security.Permissions;
import com.lamld.tradebotmcrs.modules.marketdata.api.response.InstrumentResponse;
import com.lamld.tradebotmcrs.modules.marketdata.application.InstrumentQueryService;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.InstrumentFilter;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.MarketSource;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.SyncStatus;
import lombok.RequiredArgsConstructor;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

@ProblemDetailApi
@RestController
@RequestMapping("/v1/instruments")
@RequiredArgsConstructor
@PreAuthorize(Permissions.AI_OR_ADMIN)
public class InstrumentController {

    private final InstrumentQueryService instrumentQueryService;

    /** Danh sách coin kèm syncState, để xem tiến độ tải lịch sử. */
    @GetMapping
    public ApiResponse<List<InstrumentResponse>> searchInstruments(
            @RequestParam(required = false) MarketSource source,
            @RequestParam(required = false) Boolean active,
            @RequestParam(required = false) SyncStatus status,
            @RequestParam(required = false) String tag) {
        InstrumentFilter filter = new InstrumentFilter(source, active, status, tag);
        return ApiResponse.ok(instrumentQueryService.searchInstruments(filter).stream().map(InstrumentResponse::from).toList());
    }
}
```

- [ ] **Step 5: Chạy test** — Run: `./mvnw -o -q test -Dtest='InstrumentCommandServiceTest,InstrumentAdminControllerTest,ArchitectureRulesTest'` → Expected: PASS.

- [ ] **Step 6: Commit**
```bash
git add src/main/java/com/lamld/tradebotmcrs/modules/marketdata src/test/java/com/lamld/tradebotmcrs/modules/marketdata
git commit -m "feat(trade-bot): add instrument admin and listing api"
```

---

### Task 15: Sync nến — chính sách 503 và `CandleSyncCommandService`

**Files:**
- Create (trong `src/main/java/com/lamld/tradebotmcrs/modules/marketdata/domain/sync/`): `InstrumentSyncStatus.java`, `InstrumentSyncResult.java`, `CandleSyncResult.java`, `SyncFailurePolicy.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/modules/marketdata/application/command/SyncCandlesCommand.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/modules/marketdata/infrastructure/config/SyncProperties.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/modules/marketdata/application/CandleSyncCommandService.java`
- Test: `src/test/java/com/lamld/tradebotmcrs/modules/marketdata/domain/sync/SyncFailurePolicyTest.java`
- Test: `src/test/java/com/lamld/tradebotmcrs/modules/marketdata/application/CandleSyncCommandServiceTest.java`

- [ ] **Step 1: Test thất bại cho chính sách 503**

```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.sync;

import com.lamld.tradebotmcrs.common.error.ErrorCode;
import org.junit.jupiter.api.Test;

import java.time.Instant;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;

class SyncFailurePolicyTest {

    private static final Instant LAST = Instant.parse("2026-12-02T14:45:00Z");

    @Test
    void oneFailureOutOfTenIsTolerated() {
        List<InstrumentSyncResult> results = new java.util.ArrayList<>();
        for (int index = 0; index < 9; index++) {
            results.add(InstrumentSyncResult.ok("BINANCE_UM:C" + index, 1, 0, LAST));
        }
        results.add(InstrumentSyncResult.error("BINANCE_UM:BAD", ErrorCode.EXTERNAL_SERVICE_FAILED));

        assertThat(SyncFailurePolicy.shouldFailRequest(results, 0.2)).isFalse();
    }

    @Test
    void moreThanTwentyPercentFailuresFailsRequest() {
        List<InstrumentSyncResult> results = List.of(
                InstrumentSyncResult.ok("BINANCE_UM:A", 1, 0, LAST),
                InstrumentSyncResult.ok("BINANCE_UM:B", 1, 0, LAST),
                InstrumentSyncResult.error("BINANCE_UM:C", ErrorCode.SYNC_TIMEOUT));

        assertThat(SyncFailurePolicy.shouldFailRequest(results, 0.2)).isTrue();
    }

    @Test
    void anyExchangeBlockFailsRequest() {
        List<InstrumentSyncResult> results = List.of(
                InstrumentSyncResult.ok("BINANCE_UM:A", 1, 0, LAST),
                InstrumentSyncResult.error("BINANCE_UM:B", ErrorCode.EXTERNAL_IP_BANNED));

        assertThat(SyncFailurePolicy.shouldFailRequest(results, 0.9)).isTrue();
    }

    @Test
    void backfillFailuresAndBackfillingCoinsAreNotCounted() {
        List<InstrumentSyncResult> results = List.of(
                InstrumentSyncResult.ok("BINANCE_UM:A", 1, 0, LAST),
                InstrumentSyncResult.error("BINANCE_UM:B", ErrorCode.BACKFILL_FAILED),
                InstrumentSyncResult.backfilling("BINANCE_UM:C"));

        assertThat(SyncFailurePolicy.shouldFailRequest(results, 0.2)).isFalse();
    }
}
```
Run: `./mvnw -o -q test -Dtest=SyncFailurePolicyTest` → Expected: FAIL (compile).

- [ ] **Step 2: Viết domain sync**

`InstrumentSyncStatus.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.sync;

/** Trạng thái từng coin trong response sync (mục 10.3 thiết kế). BACKFILL_STARTED dùng từ P2. */
public enum InstrumentSyncStatus {
    OK,
    BACKFILL_STARTED,
    BACKFILLING,
    DELISTED,
    ERROR
}
```

`InstrumentSyncResult.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.sync;

import com.lamld.tradebotmcrs.common.error.ErrorCode;

import java.time.Instant;

/**
 * Kết quả sync một coin. lastClosedOpenTime và error có thể null tuỳ trạng thái.
 * Tên trường trùng với InstrumentSyncItem vì record này được ghi thẳng vào thuộc tính "result" của body 503;
 * không thêm method is…() vì Jackson sẽ ghi chúng thành trường thừa.
 */
public record InstrumentSyncResult(String instrument, InstrumentSyncStatus status, int inserted, int gapsFilled,
                                   Instant lastClosedOpenTime, ErrorCode error) {

    public static InstrumentSyncResult ok(String instrument, int inserted, int gapsFilled, Instant lastClosedOpenTime) {
        return new InstrumentSyncResult(instrument, InstrumentSyncStatus.OK, inserted, gapsFilled, lastClosedOpenTime, null);
    }

    public static InstrumentSyncResult delisted(String instrument, Instant lastClosedOpenTime) {
        return new InstrumentSyncResult(instrument, InstrumentSyncStatus.DELISTED, 0, 0, lastClosedOpenTime, null);
    }

    public static InstrumentSyncResult backfilling(String instrument) {
        return new InstrumentSyncResult(instrument, InstrumentSyncStatus.BACKFILLING, 0, 0, null, null);
    }

    public static InstrumentSyncResult error(String instrument, ErrorCode error) {
        return new InstrumentSyncResult(instrument, InstrumentSyncStatus.ERROR, 0, 0, null, error);
    }
}
```

`CandleSyncResult.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.sync;

import java.time.Instant;
import java.util.List;

/** Tên trường trùng CandleSyncResponse, vì record này là thuộc tính "result" của body 503. */
public record CandleSyncResult(Instant asOf, List<InstrumentSyncResult> results) {

    public CandleSyncResult {
        results = List.copyOf(results);
    }
}
```

`SyncFailurePolicy.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.domain.sync;

import com.lamld.tradebotmcrs.common.error.ErrorCode;

import java.util.EnumSet;
import java.util.List;
import java.util.Set;

/**
 * Quyết định request sync trả 503 hay 200 (mục 10.3 thiết kế).
 * Job-service coi mọi 2xx là thành công và không đọc body, nên lỗi nghiêm trọng phải lộ ra ở mã HTTP.
 */
public final class SyncFailurePolicy {

    private static final Set<ErrorCode> EXCHANGE_BLOCKS = EnumSet.of(ErrorCode.EXTERNAL_RATE_LIMITED, ErrorCode.EXTERNAL_IP_BANNED);

    private SyncFailurePolicy() {
    }

    /** true khi sàn chặn (429/418) hoặc tỷ lệ coin lỗi trên số coin đã thử vượt maxFailRatio. */
    public static boolean shouldFailRequest(List<InstrumentSyncResult> results, double maxFailRatio) {
        boolean isExchangeBlocked = results.stream().anyMatch(result -> EXCHANGE_BLOCKS.contains(result.error()));
        long attempted = results.stream().filter(SyncFailurePolicy::isAttempted).count();
        long failed = countFailed(results);
        boolean isFailRatioExceeded = attempted > 0 && (double) failed / attempted > maxFailRatio;
        return isExchangeBlocked || isFailRatioExceeded;
    }

    /** Số coin READY đã thử sync mà lỗi. */
    public static long countFailed(List<InstrumentSyncResult> results) {
        return results.stream()
                .filter(result -> isAttempted(result) && result.status() == InstrumentSyncStatus.ERROR)
                .count();
    }

    /** Coin READY đã thực sự thử sync lần này. Coin lỗi tải lịch sử (BACKFILL_FAILED) và coin đang tải lịch sử không tính. */
    private static boolean isAttempted(InstrumentSyncResult result) {
        boolean isSyncFailure = result.status() == InstrumentSyncStatus.ERROR && result.error() != ErrorCode.BACKFILL_FAILED;
        return result.status() == InstrumentSyncStatus.OK || result.status() == InstrumentSyncStatus.DELISTED || isSyncFailure;
    }
}
```
(`EnumSet.contains(null)` trả `false`, nên kết quả không lỗi không làm sai phép kiểm tra.)

Run: `./mvnw -o -q test -Dtest=SyncFailurePolicyTest` → Expected: PASS.

- [ ] **Step 3: Test thất bại cho service sync**

```java
package com.lamld.tradebotmcrs.modules.marketdata.application;

import com.lamld.tradebotmcrs.common.error.AppException;
import com.lamld.tradebotmcrs.common.error.DependencyUnavailableException;
import com.lamld.tradebotmcrs.common.error.ErrorCode;
import com.lamld.tradebotmcrs.common.error.ExternalServiceException;
import com.lamld.tradebotmcrs.modules.marketdata.application.command.SyncCandlesCommand;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.Candle;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.exchange.CandleQuery;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.ExchangeInfo;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.exchange.ExchangeSymbol;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.Instrument;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.InstrumentId;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.exchange.MarketDataProvider;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.SyncState;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.UpsertSummary;
import com.lamld.tradebotmcrs.modules.marketdata.domain.sync.CandleSyncResult;
import com.lamld.tradebotmcrs.modules.marketdata.domain.sync.InstrumentSyncStatus;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.CandleOrigin;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.ExchangeStatus;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.MarketSource;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.SyncStatus;
import com.lamld.tradebotmcrs.modules.marketdata.infrastructure.config.SyncProperties;
import com.lamld.tradebotmcrs.modules.marketdata.infrastructure.persistence.InstrumentEntity;
import com.lamld.tradebotmcrs.modules.marketdata.infrastructure.persistence.InstrumentRepository;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.Executor;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyList;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CandleSyncCommandServiceTest {

    private static final Instant SERVER_TIME = Instant.parse("2026-12-02T15:00:05Z");
    private static final Instant ONBOARD = Instant.parse("2019-09-25T08:00:00Z");
    private static final Instant DELIVERY = Instant.parse("2100-12-25T08:00:00Z");
    private static final InstrumentId BTC = new InstrumentId(MarketSource.BINANCE_UM, "BTCUSDT");
    private static final InstrumentId ETH = new InstrumentId(MarketSource.BINANCE_UM, "ETHUSDT");
    private static final SyncCandlesCommand ALL_ACTIVE = new SyncCandlesCommand(MarketSource.BINANCE_UM, List.of());

    @Mock
    private InstrumentRepository instrumentRepository;
    @Mock
    private MarketDataProvider marketDataProvider;
    @Mock
    private CandleCommandService candleCommandService;
    @Mock
    private CandleQueryService candleQueryService;

    private CandleSyncCommandService service;

    @BeforeEach
    void setUp() {
        SyncProperties properties = new SyncProperties(Duration.ofSeconds(5), 3, 0.2, 10);
        Executor directExecutor = Runnable::run;
        service = new CandleSyncCommandService(instrumentRepository, marketDataProvider, candleCommandService,
                candleQueryService, properties, Clock.fixed(SERVER_TIME, ZoneOffset.UTC), directExecutor);
    }

    @Test
    void readyInstrumentWritesOnlyClosedCandles() {
        givenExchange(symbol("BTCUSDT", ExchangeStatus.TRADING));
        givenActiveInstruments(ready(BTC, "2026-12-02T14:15:00Z"));
        // 14:30 → 15:00:05 có 3 nến (2 đã đóng + 1 đang chạy) → limit 3, weight 1
        when(marketDataProvider.findM15Candles(new CandleQuery("BTCUSDT", Instant.parse("2026-12-02T14:30:00Z"), 3)))
                .thenReturn(List.of(candleAt("2026-12-02T14:30:00Z"), candleAt("2026-12-02T14:45:00Z"), candleAt("2026-12-02T15:00:00Z")));
        when(candleCommandService.upsertCandles(eq(BTC), anyList(), eq(CandleOrigin.API))).thenReturn(new UpsertSummary(2, 0));
        when(candleQueryService.findMissingSlots(eq(BTC), any(LocalDate.class))).thenReturn(List.of());

        CandleSyncResult result = service.syncCandles(ALL_ACTIVE);

        verify(candleCommandService).upsertCandles(BTC,
                List.of(candleAt("2026-12-02T14:30:00Z"), candleAt("2026-12-02T14:45:00Z")), CandleOrigin.API);
        assertThat(result.results()).singleElement().satisfies(item -> {
            assertThat(item.status()).isEqualTo(InstrumentSyncStatus.OK);
            assertThat(item.inserted()).isEqualTo(2);
            assertThat(item.lastClosedOpenTime()).isEqualTo(Instant.parse("2026-12-02T14:45:00Z"));
        });
        ArgumentCaptor<SyncState> savedState = ArgumentCaptor.forClass(SyncState.class);
        verify(instrumentRepository).updateSyncProgress(eq("BINANCE_UM:BTCUSDT"), any(ExchangeInfo.class), savedState.capture());
        assertThat(savedState.getValue().lastClosedOpenTime()).isEqualTo(Instant.parse("2026-12-02T14:45:00Z"));
        assertThat(savedState.getValue().status()).isEqualTo(SyncStatus.READY);
    }

    @Test
    void newInstrumentIsReportedAsBackfilling() {
        givenExchange(symbol("BTCUSDT", ExchangeStatus.TRADING));
        givenActiveInstruments(Instrument.create(BTC, exchangeInfo(), true));

        CandleSyncResult result = service.syncCandles(ALL_ACTIVE);

        assertThat(result.results()).singleElement()
                .satisfies(item -> assertThat(item.status()).isEqualTo(InstrumentSyncStatus.BACKFILLING));
        verify(marketDataProvider, never()).findM15Candles(any());
    }

    @Test
    void settlingSymbolMarksInstrumentDelistedAfterLastSync() {
        givenExchange(symbol("BTCUSDT", ExchangeStatus.SETTLING));
        givenActiveInstruments(ready(BTC, "2026-12-02T14:45:00Z"));
        when(marketDataProvider.findM15Candles(any())).thenReturn(List.of());
        when(candleQueryService.findMissingSlots(eq(BTC), any(LocalDate.class))).thenReturn(List.of());

        CandleSyncResult result = service.syncCandles(ALL_ACTIVE);

        assertThat(result.results()).singleElement()
                .satisfies(item -> assertThat(item.status()).isEqualTo(InstrumentSyncStatus.DELISTED));
        ArgumentCaptor<SyncState> savedState = ArgumentCaptor.forClass(SyncState.class);
        verify(instrumentRepository).updateSyncProgress(eq("BINANCE_UM:BTCUSDT"), any(ExchangeInfo.class), savedState.capture());
        assertThat(savedState.getValue().status()).isEqualTo(SyncStatus.DELISTED);
    }

    @Test
    void missingSlotsAreRepairedThenConfirmed() {
        LocalDate yesterday = LocalDate.parse("2026-12-01");
        givenExchange(symbol("BTCUSDT", ExchangeStatus.TRADING));
        givenActiveInstruments(ready(BTC, "2026-12-02T14:45:00Z"));
        when(marketDataProvider.findM15Candles(new CandleQuery("BTCUSDT", Instant.parse("2026-12-02T15:00:00Z"), 1)))
                .thenReturn(List.of(candleAt("2026-12-02T15:00:00Z")));
        when(marketDataProvider.findM15Candles(new CandleQuery("BTCUSDT", Instant.parse("2026-12-01T00:00:00Z"), 96)))
                .thenReturn(List.of());
        when(candleQueryService.findMissingSlots(eq(BTC), any(LocalDate.class)))
                .thenAnswer(invocation -> yesterday.equals(invocation.getArgument(1)) ? List.of(5) : List.of());
        when(candleCommandService.upsertCandles(eq(BTC), anyList(), eq(CandleOrigin.API))).thenReturn(UpsertSummary.EMPTY);

        service.syncCandles(ALL_ACTIVE);

        verify(candleCommandService).confirmGaps(BTC, yesterday, List.of(5));
    }

    @Test
    void tooManyFailedInstrumentsFailsWith503AndKeepsResults() {
        givenExchange(symbol("BTCUSDT", ExchangeStatus.TRADING), symbol("ETHUSDT", ExchangeStatus.TRADING));
        givenActiveInstruments(ready(BTC, "2026-12-02T14:45:00Z"), ready(ETH, "2026-12-02T14:45:00Z"));
        when(marketDataProvider.findM15Candles(any()))
                .thenThrow(new ExternalServiceException(ErrorCode.EXTERNAL_SERVICE_FAILED, "boom", null));

        assertThatThrownBy(() -> service.syncCandles(ALL_ACTIVE))
                .isInstanceOf(DependencyUnavailableException.class)
                .satisfies(ex -> assertThat(((AppException) ex).payload()).get().isInstanceOf(CandleSyncResult.class));
    }

    @Test
    void rateLimitedExchangeFailsWith503BeforeTouchingInstruments() {
        when(marketDataProvider.getServerTime())
                .thenThrow(new ExternalServiceException(ErrorCode.EXTERNAL_RATE_LIMITED, "429", null));

        assertThatThrownBy(() -> service.syncCandles(ALL_ACTIVE)).isInstanceOf(DependencyUnavailableException.class);
        verifyNoInteractions(instrumentRepository);
    }

    private void givenExchange(ExchangeSymbol... symbols) {
        when(marketDataProvider.getServerTime()).thenReturn(SERVER_TIME);
        when(marketDataProvider.findExchangeSymbols()).thenReturn(List.of(symbols));
    }

    private void givenActiveInstruments(Instrument... instruments) {
        when(instrumentRepository.findBySourceAndActiveTrue(MarketSource.BINANCE_UM))
                .thenReturn(Arrays.stream(instruments).map(InstrumentEntity::from).toList());
    }

    private static ExchangeInfo exchangeInfo() {
        return new ExchangeInfo(ExchangeStatus.TRADING, ONBOARD, DELIVERY, 0.1, 0.001, SERVER_TIME);
    }

    private static Instrument ready(InstrumentId id, String lastClosedOpenTime) {
        Instrument created = Instrument.create(id, exchangeInfo(), true);
        return created.withSyncState(new SyncState(SyncStatus.READY, ONBOARD, Instant.parse(lastClosedOpenTime), null, null));
    }

    private static ExchangeSymbol symbol(String name, ExchangeStatus status) {
        return new ExchangeSymbol(name, status, true, ONBOARD, DELIVERY, 0.1, 0.001);
    }

    private static Candle candleAt(String openTime) {
        return new Candle(Instant.parse(openTime), 100, 110, 90, 105, 10, 1000);
    }
}
```
Run: `./mvnw -o -q test -Dtest=CandleSyncCommandServiceTest` → Expected: FAIL (compile).

- [ ] **Step 4: Viết command, properties, service**

`SyncCandlesCommand.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.application.command;

import com.lamld.tradebotmcrs.common.util.Ensure;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.InstrumentId;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.MarketSource;

import java.util.List;
import java.util.Objects;

/** instrumentIds rỗng = mọi coin active của source. Mọi id phải cùng source (kiểm tra nhiều trường → Ensure, mục 9 quy tắc). */
public record SyncCandlesCommand(MarketSource source, List<InstrumentId> instrumentIds) {

    public SyncCandlesCommand {
        Objects.requireNonNull(source, "source");
        instrumentIds = List.copyOf(instrumentIds);
        instrumentIds.forEach(id -> Ensure.isTrue(id.source() == source,
                "Instrument " + id.value() + " is not from source " + source));
    }
}
```

`SyncProperties.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.infrastructure.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

import java.time.Duration;

/**
 * tradebot.sync.*
 *
 * @param gapRepairDays         số ngày đã qua gần nhất được dò chỗ trống mỗi lần sync
 * @param maxFailRatio          tỷ lệ coin lỗi tối đa trước khi trả 503 (thiết kế gọi là failRatioFor503)
 * @param maxPagesPerInstrument số trang 1000 nến tối đa mỗi coin mỗi lần (≈ 10 ngày, đủ bù khi hệ thống dừng lâu)
 */
@ConfigurationProperties("tradebot.sync")
public record SyncProperties(Duration requestTimeout, int gapRepairDays, double maxFailRatio, int maxPagesPerInstrument) {
}
```

`CandleSyncCommandService.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.application;

import com.lamld.tradebotmcrs.common.config.ExecutorConfig;
import com.lamld.tradebotmcrs.common.error.AppException;
import com.lamld.tradebotmcrs.common.error.DependencyUnavailableException;
import com.lamld.tradebotmcrs.common.error.ErrorCode;
import com.lamld.tradebotmcrs.common.error.ExternalServiceException;
import com.lamld.tradebotmcrs.common.util.Ensure;
import com.lamld.tradebotmcrs.modules.marketdata.application.command.SyncCandlesCommand;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.Candle;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.exchange.CandleQuery;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.CandleSlot;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.ExchangeInfo;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.exchange.ExchangeSymbol;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.Instrument;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.InstrumentId;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.exchange.MarketDataProvider;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.SyncState;
import com.lamld.tradebotmcrs.modules.marketdata.domain.series.CandleValidator;
import com.lamld.tradebotmcrs.modules.marketdata.domain.sync.CandleSyncResult;
import com.lamld.tradebotmcrs.modules.marketdata.domain.sync.InstrumentSyncResult;
import com.lamld.tradebotmcrs.modules.marketdata.domain.sync.SyncFailurePolicy;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.CandleOrigin;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.ExchangeStatus;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.SyncStatus;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.Timeframe;
import com.lamld.tradebotmcrs.modules.marketdata.infrastructure.config.SyncProperties;
import com.lamld.tradebotmcrs.modules.marketdata.infrastructure.persistence.InstrumentEntity;
import com.lamld.tradebotmcrs.modules.marketdata.infrastructure.persistence.InstrumentRepository;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.function.Function;
import java.util.stream.Collectors;

/** Sync tiếp nến M15 đã đóng cho coin READY (mục 10.7 thiết kế), dò chỗ trống và chuyển DELISTED (10.5). */
@Slf4j
@Service
public class CandleSyncCommandService {

    private static final int PAGE_LIMIT = CandleQuery.MAX_LIMIT;

    private final InstrumentRepository instrumentRepository;
    private final MarketDataProvider marketDataProvider;
    private final CandleCommandService candleCommandService;
    private final CandleQueryService candleQueryService;
    private final SyncProperties syncProperties;
    private final Clock clock;
    private final Executor syncExecutor;

    public CandleSyncCommandService(InstrumentRepository instrumentRepository, MarketDataProvider marketDataProvider,
                                    CandleCommandService candleCommandService, CandleQueryService candleQueryService,
                                    SyncProperties syncProperties, Clock clock,
                                    @Qualifier(ExecutorConfig.CANDLE_SYNC_EXECUTOR) Executor syncExecutor) {
        this.instrumentRepository = instrumentRepository;
        this.marketDataProvider = marketDataProvider;
        this.candleCommandService = candleCommandService;
        this.candleQueryService = candleQueryService;
        this.syncProperties = syncProperties;
        this.clock = clock;
        this.syncExecutor = syncExecutor;
    }

    /** Sàn chặn hoặc quá nhiều coin lỗi → DependencyUnavailableException (503) kèm kết quả từng coin. */
    public CandleSyncResult syncCandles(SyncCandlesCommand command) {
        ExchangeSnapshot snapshot = buildExchangeSnapshot();
        List<InstrumentSyncResult> results = syncAll(findTargetInstruments(command), snapshot);
        CandleSyncResult result = new CandleSyncResult(clock.instant(), results);
        if (SyncFailurePolicy.shouldFailRequest(results, syncProperties.maxFailRatio())) {
            // Không log ở đây: ApiExceptionHandler log lỗi 5xx kèm stacktrace một lần
            throw new DependencyUnavailableException("Candle sync failed for too many instruments", result, null);
        }
        log.info("CANDLE_SYNC_DONE instruments={} failed={}", results.size(), SyncFailurePolicy.countFailed(results));
        return result;
    }

    private ExchangeSnapshot buildExchangeSnapshot() {
        try {
            Instant serverTime = marketDataProvider.getServerTime();
            Map<String, ExchangeSymbol> symbolsByName = marketDataProvider.findExchangeSymbols().stream()
                    .collect(Collectors.toMap(ExchangeSymbol::symbol, Function.identity(), (first, second) -> first));
            return new ExchangeSnapshot(serverTime, symbolsByName);
        } catch (ExternalServiceException ex) {
            throw new DependencyUnavailableException("Exchange is unavailable: " + ex.errorCode(), null, ex);
        }
    }

    private List<Instrument> findTargetInstruments(SyncCandlesCommand command) {
        List<InstrumentEntity> entities = command.instrumentIds().isEmpty()
                ? instrumentRepository.findBySourceAndActiveTrue(command.source())
                : instrumentRepository.findAllById(command.instrumentIds().stream().map(InstrumentId::value).toList());
        return entities.stream().map(InstrumentEntity::toDomain).filter(Instrument::active).toList();
    }

    private List<InstrumentSyncResult> syncAll(List<Instrument> instruments, ExchangeSnapshot snapshot) {
        Instant deadline = clock.instant().plus(syncProperties.requestTimeout());
        List<CompletableFuture<InstrumentSyncResult>> futures = instruments.stream()
                .map(instrument -> CompletableFuture.supplyAsync(() -> syncInstrument(instrument, snapshot), syncExecutor))
                .toList();
        List<InstrumentSyncResult> results = new ArrayList<>(instruments.size());
        for (int index = 0; index < instruments.size(); index++) {
            results.add(awaitResult(instruments.get(index), futures.get(index), deadline));
        }
        return results;
    }

    private InstrumentSyncResult awaitResult(Instrument instrument, CompletableFuture<InstrumentSyncResult> future, Instant deadline) {
        String id = instrument.id().value();
        long remainingMillis = Math.max(0, Duration.between(clock.instant(), deadline).toMillis());
        try {
            return future.get(remainingMillis, TimeUnit.MILLISECONDS);
        } catch (TimeoutException ex) {
            future.cancel(true);
            log.warn("CANDLE_SYNC_TIMEOUT instrument={}", id);
            return InstrumentSyncResult.error(id, ErrorCode.SYNC_TIMEOUT);
        } catch (ExecutionException ex) {
            log.error("CANDLE_SYNC_UNEXPECTED_ERROR instrument={}", id, ex.getCause());
            return InstrumentSyncResult.error(id, ErrorCode.INTERNAL_ERROR);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            return InstrumentSyncResult.error(id, ErrorCode.SYNC_TIMEOUT);
        }
    }

    private InstrumentSyncResult syncInstrument(Instrument instrument, ExchangeSnapshot snapshot) {
        String id = instrument.id().value();
        return switch (instrument.syncState().status()) {
            case NEW, BACKFILLING -> InstrumentSyncResult.backfilling(id);
            case DELISTED -> InstrumentSyncResult.delisted(id, instrument.syncState().lastClosedOpenTime());
            case ERROR -> InstrumentSyncResult.error(id, ErrorCode.BACKFILL_FAILED);
            case READY -> syncReadyInstrument(instrument, snapshot);
        };
    }

    private InstrumentSyncResult syncReadyInstrument(Instrument instrument, ExchangeSnapshot snapshot) {
        String id = instrument.id().value();
        try {
            TailSync tail = syncTail(instrument, snapshot.serverTime());
            int gapsFilled = syncRecentGaps(instrument, snapshot.serverTime());
            Instrument synced = updateInstrumentProgress(instrument, tail.lastClosedOpenTime(), snapshot);
            Instant lastClosed = synced.syncState().lastClosedOpenTime();
            return synced.syncState().status() == SyncStatus.DELISTED
                    ? InstrumentSyncResult.delisted(id, lastClosed)
                    : InstrumentSyncResult.ok(id, tail.inserted(), gapsFilled, lastClosed);
        } catch (AppException ex) {
            log.warn("CANDLE_SYNC_INSTRUMENT_FAILED instrument={} errorCode={}", id, ex.errorCode(), ex);
            updateInstrumentError(instrument, ex.errorCode());
            return InstrumentSyncResult.error(id, ex.errorCode());
        }
    }

    /** Lấy tiếp từ nến sau lastClosedOpenTime. Bình thường chỉ 1–2 nến; sau khi dừng lâu thì lấy nhiều trang 1000 nến. */
    private TailSync syncTail(Instrument instrument, Instant serverTime) {
        Instant lastClosed = instrument.syncState().lastClosedOpenTime();
        Ensure.isTrue(lastClosed != null, "READY instrument has no lastClosedOpenTime: " + instrument.id().value());
        int inserted = 0;
        for (int page = 0; page < syncProperties.maxPagesPerInstrument(); page++) {
            Instant from = lastClosed.plus(Timeframe.M15.duration());
            CandleQuery query = new CandleQuery(instrument.id().symbol(), from, calculatePageLimit(from, serverTime));
            List<Candle> fetched = marketDataProvider.findM15Candles(query);
            List<Candle> closed = resolveWritableCandles(instrument.id(), fetched, serverTime);
            if (closed.isEmpty()) {
                break;
            }
            inserted += candleCommandService.upsertCandles(instrument.id(), closed, CandleOrigin.API).inserted();
            lastClosed = closed.getLast().openTime();
            // Trang đầy và không có nến đang chạy hay nến lỗi thì có thể còn trang sau
            boolean hasMorePages = fetched.size() == query.limit() && closed.size() == fetched.size();
            if (!hasMorePages) {
                break;
            }
        }
        return new TailSync(inserted, lastClosed);
    }

    /**
     * Số nến cần lấy, tối đa 1000. Mỗi 15 phút thường chỉ 1–2 nến → limit < 100 → weight 1 thay vì 5
     * (Binance tính weight theo limit, mục 10.9 và 10.13 thiết kế).
     */
    private static int calculatePageLimit(Instant from, Instant serverTime) {
        long expectedBars = Duration.between(from, serverTime).dividedBy(Timeframe.M15.duration()) + 1;
        return Math.clamp(expectedBars, 1, PAGE_LIMIT);
    }

    /** Dò chỗ trống trong gapRepairDays ngày đã qua gần nhất (không tính hôm nay, không trước ngày bắt đầu lịch sử). */
    private int syncRecentGaps(Instrument instrument, Instant serverTime) {
        LocalDate today = LocalDate.ofInstant(serverTime, ZoneOffset.UTC);
        LocalDate historyStartDay = LocalDate.ofInstant(instrument.syncState().historyStart(), ZoneOffset.UTC);
        LocalDate firstDay = today.minusDays(syncProperties.gapRepairDays());
        if (firstDay.isBefore(historyStartDay)) {
            firstDay = historyStartDay;
        }
        int filled = 0;
        for (LocalDate day = firstDay; day.isBefore(today); day = day.plusDays(1)) {
            filled += syncGapDay(instrument.id(), day, serverTime);
        }
        return filled;
    }

    private int syncGapDay(InstrumentId instrumentId, LocalDate day, Instant serverTime) {
        if (candleQueryService.findMissingSlots(instrumentId, day).isEmpty()) {
            return 0;
        }
        Instant dayStart = day.atStartOfDay(ZoneOffset.UTC).toInstant();
        List<Candle> fetched = marketDataProvider.findM15Candles(new CandleQuery(instrumentId.symbol(), dayStart, CandleSlot.SLOTS_PER_DAY));
        List<Candle> sameDay = resolveWritableCandles(instrumentId, fetched, serverTime).stream()
                .filter(candle -> CandleSlot.of(candle.openTime()).day().equals(day))
                .toList();
        int filled = candleCommandService.upsertCandles(instrumentId, sameDay, CandleOrigin.API).inserted();
        List<Integer> stillMissing = candleQueryService.findMissingSlots(instrumentId, day);
        if (!stillMissing.isEmpty()) {
            candleCommandService.confirmGaps(instrumentId, day, stillMissing);
            log.info("CANDLE_GAPS_CONFIRMED instrument={} day={} slots={}", instrumentId.value(), day, stillMissing);
        }
        return filled;
    }

    private Instrument updateInstrumentProgress(Instrument instrument, Instant lastClosedOpenTime, ExchangeSnapshot snapshot) {
        Instant now = clock.instant();
        ExchangeSymbol symbol = snapshot.symbolsByName().get(instrument.id().symbol());
        ExchangeInfo exchange = symbol == null
                ? instrument.exchange().withStatus(ExchangeStatus.NOT_LISTED, now)
                : ExchangeInfo.from(symbol, now);
        SyncState state = instrument.syncState().withSynced(lastClosedOpenTime, now);
        if (exchange.isDelistedAt(snapshot.serverTime())) {
            state = state.withStatus(SyncStatus.DELISTED);
            log.info("INSTRUMENT_DELISTED instrument={} exchangeStatus={}", instrument.id().value(), exchange.status());
        }
        instrumentRepository.updateSyncProgress(instrument.id().value(), exchange, state);
        return instrument.withExchange(exchange).withSyncState(state);
    }

    private void updateInstrumentError(Instrument instrument, ErrorCode errorCode) {
        SyncState state = instrument.syncState().withError(errorCode, clock.instant());
        instrumentRepository.updateSyncProgress(instrument.id().value(), instrument.exchange(), state);
    }

    private static List<Candle> resolveWritableCandles(InstrumentId instrumentId, List<Candle> candles, Instant serverTime) {
        List<Candle> closed = candles.stream().filter(candle -> Timeframe.M15.isClosedAt(candle.openTime(), serverTime)).toList();
        List<Candle> valid = closed.stream().filter(CandleValidator::isValid).toList();
        if (valid.size() < closed.size()) {
            // Vị trí của nến sai vẫn trống, lần dò chỗ trống sau sẽ tải lại
            log.warn("CANDLE_INVALID_DROPPED instrument={} dropped={}", instrumentId.value(), closed.size() - valid.size());
        }
        return valid;
    }

    private record ExchangeSnapshot(Instant serverTime, Map<String, ExchangeSymbol> symbolsByName) {
    }

    private record TailSync(int inserted, Instant lastClosedOpenTime) {
    }
}
```

- [ ] **Step 5: Chạy test** — Run: `./mvnw -o -q test -Dtest='SyncFailurePolicyTest,CandleSyncCommandServiceTest,ArchitectureRulesTest'` → Expected: PASS.

- [ ] **Step 6: Kiểm tra kích thước** — Run: `wc -l src/main/java/com/lamld/tradebotmcrs/modules/marketdata/application/CandleSyncCommandService.java`
Expected: dưới 250 dòng. Mỗi method ≤ 25 dòng (đếm tay `syncTail`, `syncGapDay`, `updateInstrumentProgress`). Nếu class vượt 250 dòng, tách `syncRecentGaps` + `syncGapDay` sang class mới `CandleGapRepairService` trong cùng package `application`, và inject vào service này.

- [ ] **Step 7: Commit**
```bash
git add src/main/java/com/lamld/tradebotmcrs/modules/marketdata src/test/java/com/lamld/tradebotmcrs/modules/marketdata
git commit -m "feat(trade-bot): add incremental candle sync with gap repair and 503 policy"
```

---

### Task 16: API sync cho job, cấu hình, chạy toàn bộ

**Files:**
- Create: `src/main/java/com/lamld/tradebotmcrs/modules/marketdata/api/request/SyncCandlesRequest.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/modules/marketdata/api/response/CandleSyncResponse.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/modules/marketdata/api/response/InstrumentSyncItem.java`
- Create: `src/main/java/com/lamld/tradebotmcrs/modules/marketdata/api/CandleInternalController.java`
- Modify: `src/main/resources/application.yml`
- Test: `src/test/java/com/lamld/tradebotmcrs/modules/marketdata/api/CandleInternalControllerTest.java`
- Test: `src/test/java/com/lamld/tradebotmcrs/modules/marketdata/api/ControllerPermissionsTest.java`

- [ ] **Step 1: Test thất bại**

```java
package com.lamld.tradebotmcrs.modules.marketdata.api;

import com.lamld.tradebotmcrs.common.api.ApiExceptionHandler;
import com.lamld.tradebotmcrs.common.error.DependencyUnavailableException;
import com.lamld.tradebotmcrs.common.error.ErrorCode;
import com.lamld.tradebotmcrs.modules.marketdata.application.CandleSyncCommandService;
import com.lamld.tradebotmcrs.modules.marketdata.application.command.SyncCandlesCommand;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.InstrumentId;
import com.lamld.tradebotmcrs.modules.marketdata.domain.sync.CandleSyncResult;
import com.lamld.tradebotmcrs.modules.marketdata.domain.sync.InstrumentSyncResult;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.MarketSource;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import java.time.Instant;
import java.util.List;

import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@ExtendWith(MockitoExtension.class)
class CandleInternalControllerTest {

    private static final Instant AS_OF = Instant.parse("2026-12-02T15:00:12Z");

    @Mock
    private CandleSyncCommandService candleSyncCommandService;

    private MockMvc mockMvc;

    @BeforeEach
    void setUp() {
        mockMvc = MockMvcBuilders.standaloneSetup(new CandleInternalController(candleSyncCommandService))
                .setControllerAdvice(new ApiExceptionHandler())
                .build();
    }

    @Test
    void syncReturnsResultPerInstrument() throws Exception {
        SyncCandlesCommand command = new SyncCandlesCommand(MarketSource.BINANCE_UM,
                List.of(InstrumentId.parse("BINANCE_UM:BTCUSDT")));
        when(candleSyncCommandService.syncCandles(command)).thenReturn(new CandleSyncResult(AS_OF, List.of(
                InstrumentSyncResult.ok("BINANCE_UM:BTCUSDT", 1, 0, Instant.parse("2026-12-02T14:45:00Z")))));

        mockMvc.perform(post("/internal/v1/candles/sync").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"source\":\"BINANCE_UM\",\"instruments\":[\"BINANCE_UM:BTCUSDT\"]}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.results[0].instrument").value("BINANCE_UM:BTCUSDT"))
                .andExpect(jsonPath("$.data.results[0].status").value("OK"))
                .andExpect(jsonPath("$.data.results[0].inserted").value(1))
                .andExpect(jsonPath("$.data.results[0].error").doesNotExist());
    }

    @Test
    void degradedSyncReturns503() throws Exception {
        CandleSyncResult partial = new CandleSyncResult(AS_OF, List.of(
                InstrumentSyncResult.error("BINANCE_UM:BTCUSDT", ErrorCode.EXTERNAL_SERVICE_FAILED)));
        when(candleSyncCommandService.syncCandles(new SyncCandlesCommand(MarketSource.BINANCE_UM, List.of())))
                .thenThrow(new DependencyUnavailableException("Candle sync failed for too many instruments", partial, null));

        mockMvc.perform(post("/internal/v1/candles/sync").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"source\":\"BINANCE_UM\"}"))
                .andExpect(status().isServiceUnavailable())
                .andExpect(jsonPath("$.errorCode").value("DEPENDENCY_UNAVAILABLE"))
                .andExpect(jsonPath("$.result.results[0].instrument").value("BINANCE_UM:BTCUSDT"))
                .andExpect(jsonPath("$.result.results[0].error").value("EXTERNAL_SERVICE_FAILED"));
    }

    @Test
    void instrumentFromAnotherSourceIsRejected() throws Exception {
        mockMvc.perform(post("/internal/v1/candles/sync").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"source\":\"BINANCE_UM\",\"instruments\":[\"OTHER:BTCUSDT\"]}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.errorCode").value("VALIDATION_FAILED"));
    }
}
```
Run: `./mvnw -o -q test -Dtest=CandleInternalControllerTest` → Expected: FAIL (compile).

- [ ] **Step 2: Viết request, response, controller**

`SyncCandlesRequest.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.api.request;

import com.lamld.tradebotmcrs.modules.marketdata.application.command.SyncCandlesCommand;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.InstrumentId;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.MarketSource;
import jakarta.validation.constraints.NotNull;

import java.util.List;

/** instruments bỏ trống = mọi coin active của source (mục 10.3 thiết kế). */
public record SyncCandlesRequest(@NotNull MarketSource source, List<String> instruments) {

    public SyncCandlesCommand toCommand() {
        List<InstrumentId> instrumentIds = instruments == null ? List.of() : instruments.stream().map(InstrumentId::parse).toList();
        return new SyncCandlesCommand(source, instrumentIds);
    }
}
```

`InstrumentSyncItem.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.api.response;

import com.fasterxml.jackson.annotation.JsonInclude;
import com.lamld.tradebotmcrs.common.error.ErrorCode;
import com.lamld.tradebotmcrs.modules.marketdata.domain.sync.InstrumentSyncResult;
import com.lamld.tradebotmcrs.modules.marketdata.domain.sync.InstrumentSyncStatus;

import java.time.Instant;

@JsonInclude(JsonInclude.Include.NON_NULL)
public record InstrumentSyncItem(String instrument, InstrumentSyncStatus status, int inserted, int gapsFilled,
                                 Instant lastClosedOpenTime, ErrorCode error) {

    public static InstrumentSyncItem from(InstrumentSyncResult result) {
        return new InstrumentSyncItem(result.instrument(), result.status(), result.inserted(), result.gapsFilled(),
                result.lastClosedOpenTime(), result.error());
    }
}
```

`CandleSyncResponse.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.api.response;

import com.lamld.tradebotmcrs.modules.marketdata.domain.sync.CandleSyncResult;

import java.time.Instant;
import java.util.List;

public record CandleSyncResponse(Instant asOf, List<InstrumentSyncItem> results) {

    public static CandleSyncResponse from(CandleSyncResult result) {
        return new CandleSyncResponse(result.asOf(), result.results().stream().map(InstrumentSyncItem::from).toList());
    }
}
```

`CandleInternalController.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.api;

import com.lamld.tradebotmcrs.common.api.ApiResponse;
import com.lamld.tradebotmcrs.common.api.ProblemDetailApi;
import com.lamld.tradebotmcrs.common.security.Permissions;
import com.lamld.tradebotmcrs.modules.marketdata.api.request.SyncCandlesRequest;
import com.lamld.tradebotmcrs.modules.marketdata.api.response.CandleSyncResponse;
import com.lamld.tradebotmcrs.modules.marketdata.application.CandleSyncCommandService;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * API cho job-service (mục 10.3 thiết kế). Từ P4 job gọi /internal/v1/pipeline/tick; endpoint này giữ để gọi tay và test.
 * 503 (ProblemDetail, thuộc tính "result" là kết quả từng coin) khi sàn chặn hoặc quá nhiều coin lỗi.
 */
@ProblemDetailApi
@RestController
@RequestMapping("/internal/v1/candles")
@RequiredArgsConstructor
@PreAuthorize(Permissions.JOB_OR_ADMIN)
public class CandleInternalController {

    private final CandleSyncCommandService candleSyncCommandService;

    @PostMapping("/sync")
    public ApiResponse<CandleSyncResponse> syncCandles(@RequestBody @Valid SyncCandlesRequest request) {
        return ApiResponse.ok(CandleSyncResponse.from(candleSyncCommandService.syncCandles(request.toCommand())));
    }
}
```

Lưu ý: thuộc tính `result` trong body 503 là `CandleSyncResult` của domain được Jackson ghi thẳng (controller không được try/catch để đổi sang `CandleSyncResponse`). Vì vậy `CandleSyncResult`/`InstrumentSyncResult` giữ đúng tên trường của response (`asOf`, `results[].instrument`, `status`, …) và không có method `is…()`. Khác biệt duy nhất: body 503 có `"error": null` cho coin không lỗi, body 200 bỏ trường null.

- [ ] **Step 3: Chạy test** — Run: `./mvnw -o -q test -Dtest=CandleInternalControllerTest` → Expected: PASS (3 test). `OTHER:BTCUSDT` bị `MarketSource.parse` từ chối → 400.

- [ ] **Step 3b: Test quyền của từng controller (mục 14, 15 thiết kế)**

MockMvc standalone không chạy Spring Security, nên test này khoá biểu thức `@PreAuthorize` của từng controller. Việc token bị từ chối thật được kiểm bằng JWT ký thật ở Task 17 (`SecurityE2eTest`).

`ControllerPermissionsTest.java`:
```java
package com.lamld.tradebotmcrs.modules.marketdata.api;

import com.lamld.tradebotmcrs.common.security.Permissions;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.springframework.security.access.prepost.PreAuthorize;

import java.util.stream.Stream;

import static org.assertj.core.api.Assertions.assertThat;

class ControllerPermissionsTest {

    @ParameterizedTest
    @MethodSource("controllers")
    void controllerRequiresExpectedRoles(Class<?> controller, String expectedExpression) {
        assertThat(controller.getAnnotation(PreAuthorize.class).value()).isEqualTo(expectedExpression);
    }

    static Stream<Arguments> controllers() {
        return Stream.of(
                Arguments.of(InstrumentAdminController.class, Permissions.TRADE_BOT_ADMIN),
                Arguments.of(InstrumentController.class, Permissions.AI_OR_ADMIN),
                Arguments.of(CandleInternalController.class, Permissions.JOB_OR_ADMIN));
    }
}
```
Run: `./mvnw -o -q test -Dtest=ControllerPermissionsTest` → Expected: PASS (3 test).

- [ ] **Step 4: Cấu hình** — trong `src/main/resources/application.yml`, xoá khối:
```yaml
trade-bot:
  binance:
    usdm:
      base-url: ${BINANCE_USDM_BASE_URL:https://fapi.binance.com}
```
và thêm ở cuối file:
```yaml
tradebot:
  binance:
    rest-base-url: ${BINANCE_USDM_BASE_URL:https://fapi.binance.com}
    weight-per-minute: ${BINANCE_WEIGHT_PER_MINUTE:1200}
    request-timeout: 10s
    retry-backoffs: 500ms,1s,2s
    exchange-info-ttl: 6h
  sync:
    request-timeout: 60s
    gap-repair-days: 3
    max-fail-ratio: 0.2
    max-pages-per-instrument: 10
```
Run: `grep -rn "trade-bot.binance\|usdm" src/main || echo "no old keys"` → Expected: `no old keys`.

- [ ] **Step 5: Chạy toàn bộ test**

Run: `./mvnw -o test`
Expected: `BUILD SUCCESS`; không test nào fail. Test Mongo `Skipped` khi máy không có Docker. Ghi số liệu `Tests run / Failures / Skipped` vào báo cáo.

- [ ] **Step 6: Kiểm tra khởi động** (cần Mongo, Redis và Keycloak như cấu hình hiện tại của service; nếu môi trường không có thì ghi rõ "chưa kiểm khởi động" trong báo cáo, không giả định là chạy được)

Run: `./mvnw -o spring-boot:run` rồi gọi:
```bash
curl -s -o /dev/null -w "%{http_code}\n" -X POST http://localhost:31002/trade-bot-mcrs/internal/v1/candles/sync \
  -H "Content-Type: application/json" -d '{"source":"BINANCE_UM"}'
```
Expected: `401` (chưa có token), chứng tỏ endpoint đã đăng ký và đi qua bảo mật của core-lib. Dừng server sau khi kiểm (Ctrl+C), không để chạy nền.

- [ ] **Step 7: Commit**
```bash
git add src/main/java/com/lamld/tradebotmcrs/modules/marketdata/api src/main/resources/application.yml src/test/java/com/lamld/tradebotmcrs/modules/marketdata/api
git commit -m "feat(trade-bot): expose internal candle sync endpoint and config"
```

- [ ] **Step 8: Cập nhật con trỏ submodule ở repo cha**
```bash
cd ../..
git add services/trade-bot-mcrs
git commit -m "chore: bump trade-bot-mcrs to P1 candle sync"
```

---

### Task 17: Test E2E — chạy cả app thật

Danh sách test case, điều kiện và kết quả mong đợi: `docs/superpowers/plans/2026-12-02-tradebot-p1-e2e-test-cases.md`. Mỗi test có `@DisplayName` bắt đầu bằng mã TC tương ứng.

**Cách chạy:** `@SpringBootTest(RANDOM_PORT)` khởi động đủ app gồm core-lib (security, `RequestFilter`, `ObjectMapper`, handler lỗi). Gọi qua HTTP thật, có context-path `/trade-bot-mcrs`.
- **Mongo 7, Redis 7:** Testcontainers.
- **Keycloak:** WireMock. Phát `openid-configuration` và JWKS; test tự ký JWT bằng khoá RSA sinh lúc chạy, có `realm_access.roles` như Keycloak.
- **Binance USDT-M:** WireMock.
- **Giờ hệ thống:** bean `MutableClock` có `@Primary`, cố định `2026-12-02T15:00:05Z`.

**Những điều đã kiểm trong core-lib 0.0.41 mà test này phụ thuộc:**
- `SecurityConfig` tạo `JwtDecoder` bằng `JwtDecoders.fromIssuerLocation(spring.security.oauth2.resourceserver.jwt.issuer-uri)`, gọi mạng ngay lúc khởi động. Vì vậy stub Keycloak phải có trước khi Spring chạy (khối `static` ở `E2eTestBase`).
- Role lấy từ `realm_access.roles` và `resource_access.*.roles`, thêm tiền tố `ROLE_`.
- `application.yaml` của core-lib có `sasl.jaas.config` dùng `${KAFKA_USERNAME}` và `${KAFKA_PASSWORD}`. Thiếu hai biến này thì context không khởi động.
- `log4j2-spring.xml` của core-lib gửi log sang Elasticsearch, trừ khi đặt biến môi trường `LOG_ELASTIC_ENABLED=false`. Biến này đặt trong surefire.
- App dùng `@ComponentScan("com.lamld")` không có `TypeExcludeFilter`, nên class test nào gắn `@Component`/`@Configuration` cũng bị nạp vào context E2E. Vì vậy cấu hình clock E2E là class thường có `@Bean`, chỉ đưa vào qua `@SpringBootTest(classes = …)`. Controller giả `ApiExceptionHandlerTest.FailingController` cũng bị nạp (thêm `/test/*`); vô hại, không sửa.
- Lỗi xảy ra trước khi Spring chọn được controller (sai Content-Type → 415, sai method → 405, đường dẫn không có → 404) không đi qua `ApiExceptionHandler`, vì advice chỉ áp dụng cho controller `@ProblemDetailApi`. Các lỗi này trả định dạng của core-lib; E2E không khẳng định body của chúng.

**Files:**
- Modify: `pom.xml` (Awaitility; surefire đặt `LOG_ELASTIC_ENABLED=false`)
- Create: `src/test/java/com/lamld/tradebotmcrs/e2e/support/TestJwtIssuer.java`
- Create: `src/test/java/com/lamld/tradebotmcrs/e2e/support/BinanceStubs.java`
- Create: `src/test/java/com/lamld/tradebotmcrs/e2e/support/ApiClient.java`
- Create: `src/test/java/com/lamld/tradebotmcrs/e2e/E2eTestBase.java`
- Test: `src/test/java/com/lamld/tradebotmcrs/e2e/SecurityE2eTest.java` (TC-SEC)
- Test: `src/test/java/com/lamld/tradebotmcrs/e2e/ApiContractE2eTest.java` (TC-API)
- Test: `src/test/java/com/lamld/tradebotmcrs/e2e/InstrumentAdminE2eTest.java` (TC-INS)
- Test: `src/test/java/com/lamld/tradebotmcrs/e2e/CandleSyncE2eTest.java` (TC-SYNC)
- Test: `src/test/java/com/lamld/tradebotmcrs/e2e/CandleSyncFailureE2eTest.java` (TC-FAIL)
- Test: `src/test/java/com/lamld/tradebotmcrs/e2e/BinanceRateLimitE2eTest.java` (TC-RL)

- [ ] **Step 1: Thư viện và biến môi trường cho test** — trong `pom.xml`, thêm vào `<dependencies>`, ngay sau `org.testcontainers:mongodb` (version do Spring Boot quản lý):
```xml
        <dependency>
            <groupId>org.awaitility</groupId>
            <artifactId>awaitility</artifactId>
            <scope>test</scope>
        </dependency>
```
Trong khối `<build><plugins>`, thêm:
```xml
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <configuration>
                    <environmentVariables>
                        <!-- log4j2-spring.xml của core-lib đọc biến môi trường này; không tắt thì test bắn log lên ES thật -->
                        <LOG_ELASTIC_ENABLED>false</LOG_ELASTIC_ENABLED>
                    </environmentVariables>
                </configuration>
            </plugin>
```

- [ ] **Step 2: Hạ tầng test**

`TestJwtIssuer.java`:
```java
package com.lamld.tradebotmcrs.e2e.support;

import com.nimbusds.jose.JOSEException;
import com.nimbusds.jose.JOSEObjectType;
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSHeader;
import com.nimbusds.jose.crypto.RSASSASigner;
import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jose.jwk.gen.RSAKeyGenerator;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;

import java.time.Duration;
import java.time.Instant;
import java.util.Date;
import java.util.List;
import java.util.Map;

/** Keycloak giả: tự sinh khoá RSA, phát JWKS và ký token có realm_access.roles giống Keycloak thật. */
public final class TestJwtIssuer {

    private static final Duration TOKEN_LIFETIME = Duration.ofMinutes(5);
    private static final String KEY_ID = "e2e-key";

    private final String issuer;
    private final RSAKey signingKey = generateKey();
    // Cùng kid nhưng khác khoá: chữ ký không khớp JWKS
    private final RSAKey foreignKey = generateKey();

    public TestJwtIssuer(String issuer) {
        this.issuer = issuer;
    }

    public String issuer() {
        return issuer;
    }

    public String jwksJson() {
        return new JWKSet(signingKey.toPublicJWK()).toString();
    }

    public String openIdConfigurationJson() {
        return """
                {"issuer":"%1$s","jwks_uri":"%1$s/protocol/openid-connect/certs",
                 "subject_types_supported":["public"],"id_token_signing_alg_values_supported":["RS256"]}
                """.formatted(issuer);
    }

    public String tokenWithRoles(String... realmRoles) {
        return sign(signingKey, issuer, Instant.now().plus(TOKEN_LIFETIME), realmRoles);
    }

    public String expiredToken(String... realmRoles) {
        return sign(signingKey, issuer, Instant.now().minus(Duration.ofMinutes(10)), realmRoles);
    }

    public String tokenSignedByForeignKey(String... realmRoles) {
        return sign(foreignKey, issuer, Instant.now().plus(TOKEN_LIFETIME), realmRoles);
    }

    public String tokenFromOtherIssuer(String... realmRoles) {
        return sign(signingKey, "http://other-issuer.local/realms/other", Instant.now().plus(TOKEN_LIFETIME), realmRoles);
    }

    private static String sign(RSAKey key, String issuerValue, Instant expiresAt, String... realmRoles) {
        JWTClaimsSet claims = new JWTClaimsSet.Builder()
                .issuer(issuerValue)
                .subject("e2e-subject")
                .claim("azp", "e2e-client")
                .claim("preferred_username", "e2e-user")
                .claim("realm_access", Map.of("roles", List.of(realmRoles)))
                .issueTime(Date.from(expiresAt.minus(Duration.ofMinutes(15))))
                .expirationTime(Date.from(expiresAt))
                .build();
        JWSHeader header = new JWSHeader.Builder(JWSAlgorithm.RS256).keyID(KEY_ID).type(JOSEObjectType.JWT).build();
        SignedJWT jwt = new SignedJWT(header, claims);
        try {
            jwt.sign(new RSASSASigner(key));
        } catch (JOSEException ex) {
            throw new IllegalStateException("Cannot sign test JWT", ex);
        }
        return jwt.serialize();
    }

    private static RSAKey generateKey() {
        try {
            return new RSAKeyGenerator(2048).keyID(KEY_ID).generate();
        } catch (JOSEException ex) {
            throw new IllegalStateException("Cannot generate test RSA key", ex);
        }
    }
}
```

`BinanceStubs.java`:
```java
package com.lamld.tradebotmcrs.e2e.support;

import com.github.tomakehurst.wiremock.WireMockServer;
import com.github.tomakehurst.wiremock.client.MappingBuilder;
import com.github.tomakehurst.wiremock.client.ResponseDefinitionBuilder;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.Candle;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.CandleSlot;

import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

import static com.github.tomakehurst.wiremock.client.WireMock.equalTo;
import static com.github.tomakehurst.wiremock.client.WireMock.get;
import static com.github.tomakehurst.wiremock.client.WireMock.getRequestedFor;
import static com.github.tomakehurst.wiremock.client.WireMock.okJson;
import static com.github.tomakehurst.wiremock.client.WireMock.urlPathEqualTo;

/** Binance USDT-M giả trên WireMock: /fapi/v1/time, /fapi/v1/exchangeInfo, /fapi/v1/klines. */
public final class BinanceStubs {

    public static final Instant ONBOARD = Instant.parse("2019-09-25T08:00:00Z");
    public static final Instant FAR_DELIVERY = Instant.parse("2100-12-25T08:00:00Z");
    public static final String TIME_PATH = "/fapi/v1/time";
    public static final String EXCHANGE_INFO_PATH = "/fapi/v1/exchangeInfo";
    public static final String KLINES_PATH = "/fapi/v1/klines";
    private static final Duration M15 = Duration.ofMinutes(15);

    private final WireMockServer server;

    public BinanceStubs(WireMockServer server) {
        this.server = server;
    }

    public WireMockServer server() {
        return server;
    }

    /** Xoá stub và lịch sử request của test trước. */
    public void reset() {
        server.resetAll();
    }

    public void stubServerTime(Instant serverTime) {
        server.stubFor(get(urlPathEqualTo(TIME_PATH)).willReturn(okJson("{\"serverTime\":" + serverTime.toEpochMilli() + "}")));
    }

    public void stubExchangeInfo(SymbolSpec... symbols) {
        String body = Arrays.stream(symbols).map(SymbolSpec::toJson).collect(Collectors.joining(",", "{\"symbols\":[", "]}"));
        server.stubFor(get(urlPathEqualTo(EXCHANGE_INFO_PATH)).willReturn(okJson(body)));
    }

    /** Stub đúng (symbol, startTime, limit). Request có limit khác nhận 404 → test fail rõ ràng. */
    public void stubKlines(String symbol, Instant startTime, int limit, List<Candle> candles) {
        server.stubFor(klinesRequest(symbol, startTime)
                .withQueryParam("limit", equalTo(String.valueOf(limit)))
                .willReturn(okJson(toKlineRows(candles)).withHeader("X-MBX-USED-WEIGHT-1M", "1")));
    }

    /** Stub (symbol, startTime) với limit bất kỳ. */
    public void stubKlines(String symbol, Instant startTime, List<Candle> candles) {
        server.stubFor(klinesRequest(symbol, startTime)
                .willReturn(okJson(toKlineRows(candles)).withHeader("X-MBX-USED-WEIGHT-1M", "1")));
    }

    /** Mọi request klines của symbol nhận response này. WireMock ưu tiên stub đăng ký sau cùng. */
    public void stubKlinesResponse(String symbol, ResponseDefinitionBuilder response) {
        server.stubFor(get(urlPathEqualTo(KLINES_PATH)).withQueryParam("symbol", equalTo(symbol)).willReturn(response));
    }

    public void stubResponse(String path, ResponseDefinitionBuilder response) {
        server.stubFor(get(urlPathEqualTo(path)).willReturn(response));
    }

    public int countRequests(String path) {
        return server.findAll(getRequestedFor(urlPathEqualTo(path))).size();
    }

    public int countKlinesRequests(String symbol) {
        return server.findAll(getRequestedFor(urlPathEqualTo(KLINES_PATH)).withQueryParam("symbol", equalTo(symbol))).size();
    }

    public int countKlinesRequests(String symbol, Instant startTime) {
        return server.findAll(getRequestedFor(urlPathEqualTo(KLINES_PATH))
                .withQueryParam("symbol", equalTo(symbol))
                .withQueryParam("startTime", equalTo(String.valueOf(startTime.toEpochMilli())))).size();
    }

    /** count nến M15 liên tiếp từ firstOpenTime; giá tăng theo vị trí để các nến khác nhau và đều hợp lệ. */
    public static List<Candle> candles(Instant firstOpenTime, int count) {
        List<Candle> candles = new ArrayList<>(count);
        for (int index = 0; index < count; index++) {
            double open = 100 + index;
            candles.add(new Candle(firstOpenTime.plus(M15.multipliedBy(index)), open, open + 2, open - 1, open + 1, 10, 1000));
        }
        return candles;
    }

    public static int slotOf(Candle candle) {
        return CandleSlot.of(candle.openTime()).index();
    }

    public static String toKlineRows(List<Candle> candles) {
        return candles.stream().map(BinanceStubs::toKlineRow).collect(Collectors.joining(",", "[", "]"));
    }

    // Định dạng hàng kline của Binance: số dạng chuỗi, closeTime = openTime + 15 phút − 1 ms
    private static String toKlineRow(Candle candle) {
        long openMillis = candle.openTime().toEpochMilli();
        long closeMillis = openMillis + M15.toMillis() - 1;
        return "[%d,\"%s\",\"%s\",\"%s\",\"%s\",\"%s\",%d,\"%s\",10,\"1\",\"1\",\"0\"]".formatted(openMillis,
                candle.open(), candle.high(), candle.low(), candle.close(), candle.volume(), closeMillis, candle.quoteVolume());
    }

    private static MappingBuilder klinesRequest(String symbol, Instant startTime) {
        return get(urlPathEqualTo(KLINES_PATH))
                .withQueryParam("symbol", equalTo(symbol))
                .withQueryParam("interval", equalTo("15m"))
                .withQueryParam("startTime", equalTo(String.valueOf(startTime.toEpochMilli())));
    }

    /** Một hợp đồng trong exchangeInfo. */
    public record SymbolSpec(String symbol, String status, String contractType, Instant onboardDate, Instant deliveryDate) {

        public static SymbolSpec trading(String symbol) {
            return new SymbolSpec(symbol, "TRADING", "PERPETUAL", ONBOARD, FAR_DELIVERY);
        }

        public SymbolSpec withStatus(String newStatus) {
            return new SymbolSpec(symbol, newStatus, contractType, onboardDate, deliveryDate);
        }

        public SymbolSpec withContractType(String newContractType) {
            return new SymbolSpec(symbol, status, newContractType, onboardDate, deliveryDate);
        }

        public SymbolSpec withDeliveryDate(Instant newDeliveryDate) {
            return new SymbolSpec(symbol, status, contractType, onboardDate, newDeliveryDate);
        }

        String toJson() {
            return """
                    {"symbol":"%s","status":"%s","contractType":"%s","quoteAsset":"USDT","onboardDate":%d,"deliveryDate":%d,
                     "filters":[{"filterType":"PRICE_FILTER","tickSize":"0.10"},{"filterType":"LOT_SIZE","stepSize":"0.001"}]}
                    """.formatted(symbol, status, contractType, onboardDate.toEpochMilli(), deliveryDate.toEpochMilli());
        }
    }
}
```

`ApiClient.java`:
```java
package com.lamld.tradebotmcrs.e2e.support;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.MissingNode;
import com.fasterxml.jackson.databind.node.TextNode;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/** Gọi API qua cổng HTTP thật của app: đi qua filter bảo mật của core-lib, context-path và Jackson của app. */
public final class ApiClient {

    private static final ObjectMapper OBJECT_MAPPER = new ObjectMapper();
    private static final Duration REQUEST_TIMEOUT = Duration.ofSeconds(30);
    private static final String CONTENT_TYPE = "Content-Type";

    private final HttpClient httpClient = HttpClient.newHttpClient();
    private final String baseUrl;

    public ApiClient(String baseUrl) {
        this.baseUrl = baseUrl;
    }

    public ApiResult get(String path, String token) {
        return send("GET", path, token, null, Map.of());
    }

    public ApiResult post(String path, String token, String jsonBody) {
        return send("POST", path, token, jsonBody, Map.of());
    }

    public ApiResult patch(String path, String token, String jsonBody) {
        return send("PATCH", path, token, jsonBody, Map.of());
    }

    /** token null = không gửi Authorization; body null = không có body. */
    public ApiResult send(String method, String path, String token, String body, Map<String, String> headers) {
        HttpRequest.BodyPublisher publisher = body == null ? HttpRequest.BodyPublishers.noBody() : HttpRequest.BodyPublishers.ofString(body);
        HttpRequest.Builder builder = HttpRequest.newBuilder(URI.create(baseUrl + path)).timeout(REQUEST_TIMEOUT).method(method, publisher);
        if (body != null && !headers.containsKey(CONTENT_TYPE)) {
            builder.header(CONTENT_TYPE, "application/json");
        }
        if (token != null) {
            builder.header("Authorization", "Bearer " + token);
        }
        headers.forEach(builder::header);
        try {
            HttpResponse<String> response = httpClient.send(builder.build(), HttpResponse.BodyHandlers.ofString());
            String contentType = response.headers().firstValue(CONTENT_TYPE).orElse("");
            return new ApiResult(response.statusCode(), contentType, parseBody(response.body()));
        } catch (IOException ex) {
            throw new UncheckedIOException(ex);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted while calling " + path, ex);
        }
    }

    private static JsonNode parseBody(String body) {
        if (body == null || body.isBlank()) {
            return MissingNode.getInstance();
        }
        try {
            return OBJECT_MAPPER.readTree(body);
        } catch (JsonProcessingException ex) {
            return TextNode.valueOf(body);
        }
    }

    public record ApiResult(int status, String contentType, JsonNode body) {

        public boolean isProblemDetail() {
            return contentType.startsWith("application/problem+json");
        }

        public String errorCode() {
            return body.path("errorCode").asText();
        }

        public List<String> fieldErrorFields() {
            List<String> fields = new ArrayList<>();
            body.path("fieldErrors").forEach(error -> fields.add(error.path("field").asText()));
            return fields;
        }
    }
}
```

`E2eTestBase.java`:
```java
package com.lamld.tradebotmcrs.e2e;

import com.fasterxml.jackson.databind.JsonNode;
import com.github.tomakehurst.wiremock.WireMockServer;
import com.lamld.tradebotmcrs.TradeBotMcrsApplication;
import com.lamld.tradebotmcrs.e2e.support.ApiClient;
import com.lamld.tradebotmcrs.e2e.support.ApiClient.ApiResult;
import com.lamld.tradebotmcrs.e2e.support.BinanceStubs;
import com.lamld.tradebotmcrs.e2e.support.BinanceStubs.SymbolSpec;
import com.lamld.tradebotmcrs.e2e.support.TestJwtIssuer;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.Candle;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.ExchangeInfo;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.Instrument;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.InstrumentId;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.SyncState;
import com.lamld.tradebotmcrs.modules.marketdata.domain.series.DayBucket;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.CandleOrigin;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.ExchangeStatus;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.MarketSource;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.SyncStatus;
import com.lamld.tradebotmcrs.modules.marketdata.infrastructure.persistence.CandleDayEntity;
import com.lamld.tradebotmcrs.modules.marketdata.infrastructure.persistence.InstrumentEntity;
import com.lamld.tradebotmcrs.testsupport.MutableClock;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.TestPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.Arrays;
import java.util.List;
import java.util.Optional;

import static com.github.tomakehurst.wiremock.client.WireMock.get;
import static com.github.tomakehurst.wiremock.client.WireMock.okJson;
import static com.github.tomakehurst.wiremock.client.WireMock.urlPathEqualTo;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.assertj.core.api.Assertions.assertThat;

/**
 * Nền chung cho test E2E: chạy cả app thật trên cổng ngẫu nhiên. Mongo và Redis bằng Testcontainers;
 * Keycloak và Binance bằng WireMock. Tất cả khởi động một lần để mọi class E2E dùng chung một Spring context.
 */
@Testcontainers(disabledWithoutDocker = true)
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        classes = {TradeBotMcrsApplication.class, E2eTestBase.E2eClockConfig.class})
// Giới hạn weight rất cao để các test dùng chung context không chạm ngưỡng; BinanceRateLimitE2eTest đặt lại 1200
@TestPropertySource(properties = "tradebot.binance.weight-per-minute=1000000")
public abstract class E2eTestBase {

    protected static final Instant NOW = Instant.parse("2026-12-02T15:00:05Z");
    protected static final LocalDate TODAY = LocalDate.parse("2026-12-02");
    protected static final String ADMIN = "trade_bot_admin";
    protected static final String JOB = "trade_bot_job";
    protected static final String AI = "trade_bot_ai";
    protected static final String SYNC_PATH = "/internal/v1/candles/sync";
    protected static final String SYNC_ALL_BODY = "{\"source\":\"BINANCE_UM\"}";

    private static final String REALM_PATH = "/realms/trade-bot-e2e";
    private static final int REDIS_PORT = 6379;
    private static final MongoDBContainer MONGO = new MongoDBContainer("mongo:7");
    private static final GenericContainer<?> REDIS = new GenericContainer<>("redis:7-alpine").withExposedPorts(REDIS_PORT);
    private static final WireMockServer KEYCLOAK_SERVER = new WireMockServer(options().dynamicPort());
    private static final WireMockServer BINANCE_SERVER = new WireMockServer(options().dynamicPort());

    protected static final TestJwtIssuer JWT;
    protected static final BinanceStubs BINANCE;

    static {
        MONGO.start();
        REDIS.start();
        KEYCLOAK_SERVER.start();
        BINANCE_SERVER.start();
        JWT = new TestJwtIssuer(KEYCLOAK_SERVER.baseUrl() + REALM_PATH);
        // core-lib gọi JwtDecoders.fromIssuerLocation lúc khởi động: openid-configuration phải có trước khi Spring chạy
        KEYCLOAK_SERVER.stubFor(get(urlPathEqualTo(REALM_PATH + "/.well-known/openid-configuration"))
                .willReturn(okJson(JWT.openIdConfigurationJson())));
        KEYCLOAK_SERVER.stubFor(get(urlPathEqualTo(REALM_PATH + "/protocol/openid-connect/certs"))
                .willReturn(okJson(JWT.jwksJson())));
        BINANCE = new BinanceStubs(BINANCE_SERVER);
    }

    @LocalServerPort
    private int port;
    @Autowired
    protected MongoTemplate mongoTemplate;
    @Autowired
    protected MutableClock clock;
    protected ApiClient api;

    @DynamicPropertySource
    static void e2eProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.mongodb.uri", MONGO::getConnectionString);
        registry.add("spring.data.mongodb.database", () -> "trade-bot-e2e");
        registry.add("spring.data.redis.host", REDIS::getHost);
        registry.add("spring.data.redis.port", () -> REDIS.getMappedPort(REDIS_PORT));
        registry.add("spring.security.oauth2.resourceserver.jwt.issuer-uri", JWT::issuer);
        registry.add("spring.security.oauth2.client.provider.keycloak.token-uri", () -> JWT.issuer() + "/protocol/openid-connect/token");
        // core-lib đặt sasl.jaas.config bằng ${KAFKA_USERNAME}/${KAFKA_PASSWORD}; thiếu thì context không khởi động
        registry.add("KAFKA_USERNAME", () -> "e2e");
        registry.add("KAFKA_PASSWORD", () -> "e2e");
        registry.add("spring.kafka.bootstrap-servers", () -> "localhost:1");
        registry.add("tradebot.binance.rest-base-url", BINANCE_SERVER::baseUrl);
        registry.add("tradebot.binance.retry-backoffs", () -> "10ms,10ms,10ms");
        registry.add("tradebot.binance.request-timeout", () -> "5s");
        // TTL 0: mỗi test tự stub exchangeInfo, không dùng bản cache của test trước
        registry.add("tradebot.binance.exchange-info-ttl", () -> "0s");
        registry.add("tradebot.sync.request-timeout", () -> "3s");
    }

    @BeforeEach
    void resetE2eState() {
        api = new ApiClient("http://localhost:" + port + "/trade-bot-mcrs");
        clock.set(NOW);
        BINANCE.reset();
        mongoTemplate.remove(new Query(), InstrumentEntity.class);
        mongoTemplate.remove(new Query(), CandleDayEntity.class);
    }

    /** Coin READY, lịch sử bắt đầu từ đầu hôm nay để bước dò chỗ trống không gọi thêm Binance. */
    protected static Instrument readyInstrument(String symbol, String lastClosedOpenTime) {
        return readyInstrument(symbol, Instant.parse(lastClosedOpenTime), startOf(TODAY));
    }

    protected static Instrument readyInstrument(String symbol, Instant lastClosedOpenTime, Instant historyStart) {
        return instrumentWithState(symbol, new SyncState(SyncStatus.READY, historyStart, lastClosedOpenTime, null, null));
    }

    protected static Instrument instrumentWithState(String symbol, SyncState syncState) {
        ExchangeInfo exchange = new ExchangeInfo(ExchangeStatus.TRADING, BinanceStubs.ONBOARD, BinanceStubs.FAR_DELIVERY,
                0.1, 0.001, NOW);
        return Instrument.create(instrumentId(symbol), exchange, true).withSyncState(syncState);
    }

    protected static InstrumentId instrumentId(String symbol) {
        return new InstrumentId(MarketSource.BINANCE_UM, symbol);
    }

    protected static Instant startOf(LocalDate day) {
        return day.atStartOfDay(ZoneOffset.UTC).toInstant();
    }

    protected void givenInstruments(Instrument... instruments) {
        Arrays.stream(instruments).map(InstrumentEntity::from).forEach(mongoTemplate::save);
    }

    /** Ngày đủ 96 nến (sinh bằng BinanceStubs.candles), trừ các vị trí missingSlots. */
    protected void givenDay(String symbol, LocalDate day, Integer... missingSlots) {
        List<Integer> missing = List.of(missingSlots);
        List<Candle> candles = BinanceStubs.candles(startOf(day), 96).stream()
                .filter(candle -> !missing.contains(BinanceStubs.slotOf(candle)))
                .toList();
        givenDay(symbol, day, candles);
    }

    protected void givenDay(String symbol, LocalDate day, List<Candle> candles) {
        DayBucket bucket = DayBucket.empty(instrumentId(symbol), day).merge(candles, CandleOrigin.API).bucket();
        mongoTemplate.save(CandleDayEntity.from(bucket, null));
    }

    protected void givenExchange(Instant serverTime, String... tradingSymbols) {
        BINANCE.stubServerTime(serverTime);
        BINANCE.stubExchangeInfo(Arrays.stream(tradingSymbols).map(SymbolSpec::trading).toArray(SymbolSpec[]::new));
    }

    protected Instrument loadInstrument(String symbol) {
        InstrumentEntity entity = mongoTemplate.findById(instrumentId(symbol).value(), InstrumentEntity.class);
        assertThat(entity).as("instrument %s", symbol).isNotNull();
        return entity.toDomain();
    }

    protected Optional<CandleDayEntity> findDay(String symbol, LocalDate day) {
        return Optional.ofNullable(mongoTemplate.findById(CandleDayEntity.idOf(instrumentId(symbol), day), CandleDayEntity.class));
    }

    protected DayBucket loadDay(String symbol, LocalDate day) {
        return findDay(symbol, day).map(CandleDayEntity::toDomain)
                .orElseThrow(() -> new AssertionError("No candle day " + symbol + " " + day));
    }

    protected long countDocuments(Class<?> entityClass) {
        return mongoTemplate.count(new Query(), entityClass);
    }

    protected ApiResult syncAll() {
        return api.post(SYNC_PATH, JWT.tokenWithRoles(JOB), SYNC_ALL_BODY);
    }

    /** Kết quả của một coin, đọc từ data.results (200) hoặc result.results (503). */
    protected static JsonNode resultFor(ApiResult result, String symbol) {
        JsonNode container = result.isProblemDetail() ? result.body().path("result") : result.body().path("data");
        for (JsonNode item : container.path("results")) {
            if (item.path("instrument").asText().equals(instrumentId(symbol).value())) {
                return item;
            }
        }
        throw new AssertionError("No sync result for " + symbol + " in " + result.body());
    }

    /**
     * Không gắn @Configuration/@TestConfiguration: @ComponentScan("com.lamld") của app không có TypeExcludeFilter
     * nên sẽ quét trùng. Class này chỉ vào context qua @SpringBootTest(classes = …).
     */
    public static class E2eClockConfig {

        /** Giờ cố định để biết trước nến nào đã đóng; test tự tiến giờ khi cần (Retry-After). */
        @Bean
        @Primary
        public MutableClock e2eClock() {
            return new MutableClock(NOW);
        }
    }
}
```

- [ ] **Step 3: Khởi động context** — chạy test đầu tiên để chắc app lên được với hạ tầng giả:

Run: `./mvnw -o -q test -Dtest=ApiContractE2eTest` (viết file ở Step 4 trước). Nếu context không lên:
- Đọc dòng `Caused by` đầu tiên.
- Lỗi do thiếu một biến `${…}` của core-lib: thêm biến đó vào `e2eProperties`.
- Lỗi do core-lib gọi một hệ thống ngoài lúc khởi động: thêm stub WireMock cho hệ thống đó.
- Không tắt bean của core-lib, vì E2E phải chạy đúng cấu hình thật.

- [ ] **Step 4: Viết các class test**

`ApiContractE2eTest.java`:
```java
package com.lamld.tradebotmcrs.e2e;

import com.lamld.tradebotmcrs.e2e.support.ApiClient.ApiResult;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

/** TC-API: hình dạng response thành công và ProblemDetail theo v1-common-profile.yaml (mục 8.5 thiết kế). */
class ApiContractE2eTest extends E2eTestBase {

    private static final String MISSING_INSTRUMENT_PATH = "/v1/admin/instruments/BINANCE_UM:NOPEUSDT";

    @Test
    @DisplayName("TC-API-01 Lỗi trả ProblemDetail đủ trường ở gốc, không lồng trong 'properties'")
    void errorIsProblemDetailWithTopLevelExtensions() {
        ApiResult result = api.patch(MISSING_INSTRUMENT_PATH, JWT.tokenWithRoles(ADMIN), "{\"feeBps\":4}");

        assertThat(result.status()).isEqualTo(404);
        assertThat(result.isProblemDetail()).isTrue();
        assertThat(result.body().path("type").asText()).isEqualTo("https://api.devtool.local/problems/not-found");
        assertThat(result.body().path("title").asText()).isEqualTo("Not Found");
        assertThat(result.body().path("status").asInt()).isEqualTo(404);
        assertThat(result.body().path("detail").asText()).isEqualTo("Instrument not found: BINANCE_UM:NOPEUSDT");
        assertThat(result.body().path("instance").asText()).isEqualTo("/trade-bot-mcrs" + MISSING_INSTRUMENT_PATH);
        assertThat(result.errorCode()).isEqualTo("NOT_FOUND");
        assertThat(result.body().path("correlationId").asText()).isNotBlank();
        assertThat(result.body().has("properties")).as("mixin ProblemDetail của Jackson phải được gắn").isFalse();
    }

    @Test
    @DisplayName("TC-API-02 X-Correlation-Id của request được trả lại trong ProblemDetail")
    void correlationIdHeaderIsEchoed() {
        ApiResult result = api.send("PATCH", MISSING_INSTRUMENT_PATH, JWT.tokenWithRoles(ADMIN), "{\"feeBps\":4}",
                Map.of("X-Correlation-Id", "e2e-corr-1"));

        assertThat(result.body().path("correlationId").asText()).isEqualTo("e2e-corr-1");
    }

    @Test
    @DisplayName("TC-API-03 Không có X-Correlation-Id thì server sinh UUID")
    void correlationIdIsGeneratedWhenMissing() {
        ApiResult result = api.patch(MISSING_INSTRUMENT_PATH, JWT.tokenWithRoles(ADMIN), "{\"feeBps\":4}");

        assertThat(UUID.fromString(result.body().path("correlationId").asText())).isNotNull();
    }

    @Test
    @DisplayName("TC-API-04 Thành công trả vỏ {\"data\": …}, thời gian dạng ISO-8601 UTC")
    void successUsesDataEnvelopeAndIsoInstants() {
        givenInstruments(readyInstrument("BTCUSDT", "2026-12-02T14:45:00Z"));

        ApiResult result = api.get("/v1/instruments", JWT.tokenWithRoles(AI));

        assertThat(result.status()).isEqualTo(200);
        List<String> topLevelFields = new ArrayList<>();
        result.body().fieldNames().forEachRemaining(topLevelFields::add);
        assertThat(topLevelFields).containsExactly("data");
        assertThat(result.body().path("data").get(0).path("lastClosedOpenTime").asText()).isEqualTo("2026-12-02T14:45:00Z");
        assertThat(result.body().path("data").get(0).path("historyStart").asText()).isEqualTo("2026-12-02T00:00:00Z");
    }
}
```

`SecurityE2eTest.java`:
```java
package com.lamld.tradebotmcrs.e2e;

import com.lamld.tradebotmcrs.e2e.support.ApiClient.ApiResult;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

import java.util.Map;
import java.util.stream.Stream;

import static org.assertj.core.api.Assertions.assertThat;

/** TC-SEC: xác thực Keycloak JWT qua core-lib và phân quyền theo role (mục 14 thiết kế). */
class SecurityE2eTest extends E2eTestBase {

    private static final String CREATE_BODY = "{\"source\":\"BINANCE_UM\",\"symbol\":\"BTCUSDT\",\"active\":true}";
    private static final String PATCH_PATH = "/v1/admin/instruments/BINANCE_UM:BTCUSDT";
    private static final String PATCH_BODY = "{\"feeBps\":4}";

    @BeforeEach
    void stubExchange() {
        givenExchange(NOW, "BTCUSDT");
    }

    static Stream<Arguments> endpoints() {
        return Stream.of(
                Arguments.of("POST", "/v1/admin/instruments", CREATE_BODY),
                Arguments.of("PATCH", PATCH_PATH, PATCH_BODY),
                Arguments.of("GET", "/v1/instruments", null),
                Arguments.of("POST", SYNC_PATH, SYNC_ALL_BODY));
    }

    @ParameterizedTest(name = "TC-SEC-01 {0} {1}: không có token → 401")
    @MethodSource("endpoints")
    void requestWithoutTokenIsUnauthorized(String method, String path, String body) {
        assertThat(api.send(method, path, null, body, Map.of()).status()).isEqualTo(401);
    }

    @ParameterizedTest(name = "TC-SEC-02 {0} {1}: token hết hạn → 401")
    @MethodSource("endpoints")
    void expiredTokenIsUnauthorized(String method, String path, String body) {
        assertThat(api.send(method, path, JWT.expiredToken(ADMIN), body, Map.of()).status()).isEqualTo(401);
    }

    @ParameterizedTest(name = "TC-SEC-03 {0} {1}: chữ ký không khớp JWKS → 401")
    @MethodSource("endpoints")
    void tokenWithForeignSignatureIsUnauthorized(String method, String path, String body) {
        assertThat(api.send(method, path, JWT.tokenSignedByForeignKey(ADMIN), body, Map.of()).status()).isEqualTo(401);
    }

    @ParameterizedTest(name = "TC-SEC-04 {0} {1}: issuer lạ → 401")
    @MethodSource("endpoints")
    void tokenFromOtherIssuerIsUnauthorized(String method, String path, String body) {
        assertThat(api.send(method, path, JWT.tokenFromOtherIssuer(ADMIN), body, Map.of()).status()).isEqualTo(401);
    }

    @ParameterizedTest(name = "TC-SEC-05 {0} {1}: token không có role tradebot → 403 ProblemDetail")
    @MethodSource("endpoints")
    void tokenWithoutTradeBotRoleIsForbidden(String method, String path, String body) {
        ApiResult result = api.send(method, path, JWT.tokenWithRoles("offline_access"), body, Map.of());

        assertThat(result.status()).isEqualTo(403);
        assertThat(result.isProblemDetail()).isTrue();
        assertThat(result.errorCode()).isEqualTo("FORBIDDEN");
    }

    static Stream<Arguments> roleMatrix() {
        return Stream.of(
                Arguments.of(JOB, "POST", "/v1/admin/instruments", CREATE_BODY, false),
                Arguments.of(JOB, "PATCH", PATCH_PATH, PATCH_BODY, false),
                Arguments.of(JOB, "GET", "/v1/instruments", null, false),
                Arguments.of(JOB, "POST", SYNC_PATH, SYNC_ALL_BODY, true),
                Arguments.of(AI, "POST", "/v1/admin/instruments", CREATE_BODY, false),
                Arguments.of(AI, "PATCH", PATCH_PATH, PATCH_BODY, false),
                Arguments.of(AI, "GET", "/v1/instruments", null, true),
                Arguments.of(AI, "POST", SYNC_PATH, SYNC_ALL_BODY, false),
                Arguments.of(ADMIN, "POST", "/v1/admin/instruments", CREATE_BODY, true),
                Arguments.of(ADMIN, "PATCH", PATCH_PATH, PATCH_BODY, true),
                Arguments.of(ADMIN, "GET", "/v1/instruments", null, true),
                Arguments.of(ADMIN, "POST", SYNC_PATH, SYNC_ALL_BODY, true));
    }

    @ParameterizedTest(name = "TC-SEC-06 role {0}: {1} {2} → được phép = {4}")
    @MethodSource("roleMatrix")
    void roleMatrixIsEnforced(String role, String method, String path, String body, boolean isAllowed) {
        int status = api.send(method, path, JWT.tokenWithRoles(role), body, Map.of()).status();

        if (isAllowed) {
            assertThat(status).isNotIn(401, 403);
        } else {
            assertThat(status).isEqualTo(403);
        }
    }

    @Test
    @DisplayName("TC-SEC-07 Module cũ vẫn dùng định dạng lỗi của core-lib, không bị ApiExceptionHandler đổi")
    void legacyControllerKeepsCoreLibErrorFormat() {
        ApiResult result = api.get("/v1/admin/configs/page", JWT.tokenWithRoles(JOB));

        assertThat(result.status()).isNotIn(200, 401);
        assertThat(result.isProblemDetail()).isFalse();
    }
}
```

`InstrumentAdminE2eTest.java`:
```java
package com.lamld.tradebotmcrs.e2e;

import com.fasterxml.jackson.databind.JsonNode;
import com.lamld.tradebotmcrs.common.error.ErrorCode;
import com.lamld.tradebotmcrs.e2e.support.ApiClient.ApiResult;
import com.lamld.tradebotmcrs.e2e.support.BinanceStubs;
import com.lamld.tradebotmcrs.e2e.support.BinanceStubs.SymbolSpec;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.Instrument;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.SyncState;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.ExchangeStatus;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.SyncStatus;
import com.lamld.tradebotmcrs.modules.marketdata.infrastructure.persistence.CandleDayEntity;
import com.lamld.tradebotmcrs.modules.marketdata.infrastructure.persistence.InstrumentEntity;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.provider.ValueSource;

import java.time.Instant;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

import static com.github.tomakehurst.wiremock.client.WireMock.aResponse;
import static org.assertj.core.api.Assertions.assertThat;

/** TC-INS: thêm, sửa, liệt kê coin (mục 10.2 thiết kế). */
class InstrumentAdminE2eTest extends E2eTestBase {

    private static final String ADMIN_PATH = "/v1/admin/instruments";
    private static final String BTC_PATH = ADMIN_PATH + "/BINANCE_UM:BTCUSDT";

    private String adminToken;

    @BeforeEach
    void stubExchange() {
        adminToken = JWT.tokenWithRoles(ADMIN);
        BINANCE.stubServerTime(NOW);
        BINANCE.stubExchangeInfo(SymbolSpec.trading("BTCUSDT"), SymbolSpec.trading("ETHUSDT"),
                SymbolSpec.trading("BTCUSDT_261225").withContractType("CURRENT_QUARTER"));
    }

    private static String createBody(String symbol) {
        return "{\"source\":\"BINANCE_UM\",\"symbol\":\"" + symbol + "\",\"active\":true}";
    }

    @Test
    @DisplayName("TC-INS-01 Thêm coin: điền exchange.* từ exchangeInfo, phí mặc định, trạng thái NEW")
    void createInstrumentFillsExchangeInfoAndStartsAsNew() {
        ApiResult result = api.post(ADMIN_PATH, adminToken, createBody("BTCUSDT"));

        assertThat(result.status()).isEqualTo(200);
        JsonNode data = result.body().path("data");
        assertThat(data.path("id").asText()).isEqualTo("BINANCE_UM:BTCUSDT");
        assertThat(data.path("contract").asText()).isEqualTo("PERP_USDT");
        assertThat(data.path("active").asBoolean()).isTrue();
        assertThat(data.path("syncStatus").asText()).isEqualTo("NEW");
        assertThat(data.path("feeBps").asInt()).isEqualTo(5);
        assertThat(data.path("slippageBps").asInt()).isEqualTo(2);
        assertThat(data.path("allowShort").asBoolean()).isTrue();
        assertThat(data.path("historyStart").asText()).isEqualTo("2019-09-25T08:00:00Z");
        Instrument stored = loadInstrument("BTCUSDT");
        assertThat(stored.exchange().status()).isEqualTo(ExchangeStatus.TRADING);
        assertThat(stored.exchange().tickSize()).isEqualTo(0.1);
        assertThat(stored.exchange().stepSize()).isEqualTo(0.001);
        assertThat(stored.exchange().refreshedAt()).isEqualTo(NOW);
        assertThat(stored.syncState().status()).isEqualTo(SyncStatus.NEW);
    }

    @Test
    @DisplayName("TC-INS-02 Symbol viết thường, có khoảng trắng được chuẩn hoá")
    void createInstrumentNormalizesSymbol() {
        ApiResult result = api.post(ADMIN_PATH, adminToken, createBody(" ethusdt "));

        assertThat(result.status()).isEqualTo(200);
        assertThat(result.body().path("data").path("id").asText()).isEqualTo("BINANCE_UM:ETHUSDT");
        assertThat(loadInstrument("ETHUSDT").id().symbol()).isEqualTo("ETHUSDT");
    }

    @Test
    @DisplayName("TC-INS-03 Thêm trùng → 409 CONFLICT, không tạo bản ghi thứ hai")
    void duplicateInstrumentIsConflict() {
        api.post(ADMIN_PATH, adminToken, createBody("BTCUSDT"));

        ApiResult second = api.post(ADMIN_PATH, adminToken, createBody("btcusdt"));

        assertThat(second.status()).isEqualTo(409);
        assertThat(second.errorCode()).isEqualTo("CONFLICT");
        assertThat(countDocuments(InstrumentEntity.class)).isEqualTo(1);
    }

    @Test
    @DisplayName("TC-INS-04 Symbol không có trên sàn → 404 SYMBOL_NOT_FOUND")
    void unknownSymbolIsNotFound() {
        ApiResult result = api.post(ADMIN_PATH, adminToken, createBody("XYZUSDT"));

        assertThat(result.status()).isEqualTo(404);
        assertThat(result.errorCode()).isEqualTo("SYMBOL_NOT_FOUND");
        assertThat(countDocuments(InstrumentEntity.class)).isZero();
    }

    @Test
    @DisplayName("TC-INS-05 Hợp đồng không phải vĩnh cửu → 400")
    void nonPerpetualContractIsRejected() {
        ApiResult result = api.post(ADMIN_PATH, adminToken, createBody("BTCUSDT_261225"));

        assertThat(result.status()).isEqualTo(400);
        assertThat(result.errorCode()).isEqualTo("VALIDATION_FAILED");
        assertThat(countDocuments(InstrumentEntity.class)).isZero();
    }

    @ParameterizedTest(name = "TC-INS-06 body {0} → fieldErrors có {1}")
    @CsvSource(delimiter = '|', value = {
            "{\"source\":\"BINANCE_UM\",\"active\":true}|symbol",
            "{\"source\":\"BINANCE_UM\",\"symbol\":\"   \",\"active\":true}|symbol",
            "{\"symbol\":\"BTCUSDT\",\"active\":true}|source",
            "{\"source\":\"BINANCE_UM\",\"symbol\":\"BTCUSDT\"}|active"})
    void createRejectsMissingFields(String body, String field) {
        ApiResult result = api.post(ADMIN_PATH, adminToken, body);

        assertThat(result.status()).isEqualTo(400);
        assertThat(result.errorCode()).isEqualTo("VALIDATION_FAILED");
        assertThat(result.fieldErrorFields()).contains(field);
        assertThat(countDocuments(InstrumentEntity.class)).isZero();
    }

    @ParameterizedTest(name = "TC-INS-07 body không đọc được {0} → 400")
    @ValueSource(strings = {"{\"source\":\"NASDAQ\",\"symbol\":\"BTCUSDT\",\"active\":true}", "{\"source\":", "[]"})
    void unreadableBodyIsBadRequest(String body) {
        ApiResult result = api.post(ADMIN_PATH, adminToken, body);

        assertThat(result.status()).isEqualTo(400);
        assertThat(result.isProblemDetail()).isTrue();
        assertThat(result.errorCode()).isEqualTo("VALIDATION_FAILED");
    }

    @Test
    @DisplayName("TC-INS-08 exchangeInfo lỗi 500 → 502 EXTERNAL_SERVICE_FAILED, không lưu gì")
    void exchangeFailureIsBadGateway() {
        BINANCE.stubResponse(BinanceStubs.EXCHANGE_INFO_PATH, aResponse().withStatus(500).withBody("boom"));

        ApiResult result = api.post(ADMIN_PATH, adminToken, createBody("BTCUSDT"));

        assertThat(result.status()).isEqualTo(502);
        assertThat(result.errorCode()).isEqualTo("EXTERNAL_SERVICE_FAILED");
        assertThat(countDocuments(InstrumentEntity.class)).isZero();
    }

    @Test
    @DisplayName("TC-INS-09 PATCH chỉ đổi trường được gửi")
    void patchChangesOnlyProvidedFields() {
        givenInstruments(readyInstrument("BTCUSDT", "2026-12-02T14:45:00Z"));

        ApiResult result = api.patch(BTC_PATH, adminToken, "{\"feeBps\":4,\"tags\":[\"top100\",\"majors\"]}");

        assertThat(result.status()).isEqualTo(200);
        Instrument stored = loadInstrument("BTCUSDT");
        assertThat(stored.costs().feeBps()).isEqualTo(4);
        assertThat(stored.costs().slippageBps()).isEqualTo(2);
        assertThat(stored.tags()).containsExactly("top100", "majors");
        assertThat(stored.active()).isTrue();
        assertThat(stored.syncState().status()).isEqualTo(SyncStatus.READY);
        assertThat(stored.syncState().lastClosedOpenTime()).isEqualTo(Instant.parse("2026-12-02T14:45:00Z"));
    }

    @ParameterizedTest(name = "TC-INS-10 PATCH {0} → {1}")
    @CsvSource(delimiter = '|', value = {
            "{\"feeBps\":0}|200|",
            "{\"feeBps\":1000}|200|",
            "{\"slippageBps\":0}|200|",
            "{\"slippageBps\":1000}|200|",
            "{\"feeBps\":1001}|400|feeBps",
            "{\"feeBps\":-1}|400|feeBps",
            "{\"slippageBps\":1001}|400|slippageBps",
            "{\"slippageBps\":-1}|400|slippageBps"})
    void patchValidatesCostBoundaries(String body, int expectedStatus, String invalidField) {
        givenInstruments(readyInstrument("BTCUSDT", "2026-12-02T14:45:00Z"));

        ApiResult result = api.patch(BTC_PATH, adminToken, body);

        assertThat(result.status()).isEqualTo(expectedStatus);
        if (invalidField != null) {
            assertThat(result.fieldErrorFields()).contains(invalidField);
            assertThat(loadInstrument("BTCUSDT").costs().feeBps()).isEqualTo(5);
        }
    }

    @Test
    @DisplayName("TC-INS-11 Tắt coin: giữ trạng thái đồng bộ và dữ liệu nến")
    void deactivatingKeepsSyncStateAndCandles() {
        givenInstruments(readyInstrument("BTCUSDT", "2026-12-02T14:45:00Z"));
        givenDay("BTCUSDT", TODAY.minusDays(1));

        ApiResult result = api.patch(BTC_PATH, adminToken, "{\"active\":false}");

        assertThat(result.status()).isEqualTo(200);
        Instrument stored = loadInstrument("BTCUSDT");
        assertThat(stored.active()).isFalse();
        assertThat(stored.syncState().status()).isEqualTo(SyncStatus.READY);
        assertThat(stored.syncState().lastClosedOpenTime()).isEqualTo(Instant.parse("2026-12-02T14:45:00Z"));
        assertThat(countDocuments(CandleDayEntity.class)).isEqualTo(1);
    }

    @Test
    @DisplayName("TC-INS-12a Bật lại coin chưa có lịch sử → NEW")
    void reactivatingInstrumentWithoutHistoryResetsToNew() {
        SyncState failed = new SyncState(SyncStatus.ERROR, BinanceStubs.ONBOARD, null, NOW, ErrorCode.BACKFILL_FAILED);
        givenInstruments(instrumentWithState("BTCUSDT", failed).withActive(false));

        api.patch(BTC_PATH, adminToken, "{\"active\":true}");

        Instrument stored = loadInstrument("BTCUSDT");
        assertThat(stored.active()).isTrue();
        assertThat(stored.syncState().status()).isEqualTo(SyncStatus.NEW);
    }

    @Test
    @DisplayName("TC-INS-12b Bật lại coin đã có lịch sử → giữ READY")
    void reactivatingInstrumentWithHistoryKeepsReady() {
        givenInstruments(readyInstrument("BTCUSDT", "2026-12-02T14:45:00Z").withActive(false));

        api.patch(BTC_PATH, adminToken, "{\"active\":true}");

        assertThat(loadInstrument("BTCUSDT").syncState().status()).isEqualTo(SyncStatus.READY);
    }

    @ParameterizedTest(name = "TC-INS-13 PATCH {0} → {1} {2}")
    @CsvSource({
            "/v1/admin/instruments/BINANCE_UM:NOPEUSDT, 404, NOT_FOUND",
            "/v1/admin/instruments/BTCUSDT, 400, VALIDATION_FAILED",
            "/v1/admin/instruments/NASDAQ:AAPL, 400, VALIDATION_FAILED"})
    void patchRejectsUnknownOrMalformedId(String path, int expectedStatus, String expectedErrorCode) {
        ApiResult result = api.patch(path, adminToken, "{\"feeBps\":4}");

        assertThat(result.status()).isEqualTo(expectedStatus);
        assertThat(result.errorCode()).isEqualTo(expectedErrorCode);
    }

    @ParameterizedTest(name = "TC-INS-14 GET /v1/instruments{0} → [{1}]")
    @CsvSource(delimiter = '|', value = {
            "|BINANCE_UM:BTCUSDT,BINANCE_UM:ETHUSDT,BINANCE_UM:SOLUSDT",
            "?active=true|BINANCE_UM:BTCUSDT,BINANCE_UM:ETHUSDT",
            "?status=READY|BINANCE_UM:BTCUSDT,BINANCE_UM:SOLUSDT",
            "?tag=top100|BINANCE_UM:BTCUSDT,BINANCE_UM:SOLUSDT",
            "?source=BINANCE_UM&status=READY&active=true&tag=top100|BINANCE_UM:BTCUSDT",
            "?tag=none|"})
    void listInstrumentsAppliesFilters(String query, String expectedIds) {
        givenInstruments(
                readyInstrument("BTCUSDT", "2026-12-02T14:45:00Z").withTags(List.of("top100")),
                instrumentWithState("ETHUSDT", SyncState.initial(BinanceStubs.ONBOARD)),
                readyInstrument("SOLUSDT", "2026-12-02T14:45:00Z").withTags(List.of("top100")).withActive(false));

        ApiResult result = api.get("/v1/instruments" + (query == null ? "" : query), JWT.tokenWithRoles(AI));

        assertThat(result.status()).isEqualTo(200);
        List<String> ids = new ArrayList<>();
        result.body().path("data").forEach(item -> ids.add(item.path("id").asText()));
        List<String> expected = expectedIds == null ? List.of() : Arrays.asList(expectedIds.split(","));
        // Repository sắp xếp theo _id
        assertThat(ids).containsExactlyElementsOf(expected);
    }

    @ParameterizedTest(name = "TC-INS-15 GET /v1/instruments{0} → 400")
    @ValueSource(strings = {"?status=FOO", "?active=maybe", "?source=NASDAQ"})
    void listRejectsInvalidFilterValues(String query) {
        ApiResult result = api.get("/v1/instruments" + query, JWT.tokenWithRoles(AI));

        assertThat(result.status()).isEqualTo(400);
        assertThat(result.errorCode()).isEqualTo("VALIDATION_FAILED");
    }
}
```

`CandleSyncE2eTest.java`:
```java
package com.lamld.tradebotmcrs.e2e;

import com.fasterxml.jackson.databind.JsonNode;
import com.lamld.tradebotmcrs.common.error.ErrorCode;
import com.lamld.tradebotmcrs.e2e.support.ApiClient.ApiResult;
import com.lamld.tradebotmcrs.e2e.support.BinanceStubs;
import com.lamld.tradebotmcrs.e2e.support.BinanceStubs.SymbolSpec;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.Candle;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.Instrument;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.SyncState;
import com.lamld.tradebotmcrs.modules.marketdata.domain.series.DayBucket;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.CandleOrigin;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.ExchangeStatus;
import com.lamld.tradebotmcrs.modules.marketdata.domain.type.SyncStatus;
import com.lamld.tradebotmcrs.modules.marketdata.infrastructure.persistence.CandleDayEntity;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;

import static org.assertj.core.api.Assertions.assertThat;

/** TC-SYNC: đồng bộ nến REST khi mọi thứ bình thường (mục 7.2, 10.3, 10.5, 10.7 thiết kế). */
class CandleSyncE2eTest extends E2eTestBase {

    private static final Instant T1430 = Instant.parse("2026-12-02T14:30:00Z");
    private static final Instant T1445 = Instant.parse("2026-12-02T14:45:00Z");
    private static final Instant T1500 = Instant.parse("2026-12-02T15:00:00Z");
    private static final LocalDate YESTERDAY = TODAY.minusDays(1);
    private static final Instant LONG_HISTORY = Instant.parse("2026-11-20T00:00:00Z");

    @Test
    @DisplayName("TC-SYNC-01 Coin READY: ghi đúng nến đã đóng, bỏ nến đang chạy, limit nhỏ (weight 1)")
    void readyInstrumentWritesOnlyClosedCandles() {
        givenExchange(NOW, "BTCUSDT");
        givenInstruments(readyInstrument("BTCUSDT", "2026-12-02T14:15:00Z"));
        // 14:30 → 15:00:05: 2 nến đã đóng + 1 nến đang chạy → service phải xin đúng limit=3
        BINANCE.stubKlines("BTCUSDT", T1430, 3, BinanceStubs.candles(T1430, 3));

        ApiResult result = syncAll();

        assertThat(result.status()).isEqualTo(200);
        assertThat(result.body().path("data").path("asOf").asText()).isEqualTo("2026-12-02T15:00:05Z");
        JsonNode item = resultFor(result, "BTCUSDT");
        assertThat(item.path("status").asText()).isEqualTo("OK");
        assertThat(item.path("inserted").asInt()).isEqualTo(2);
        assertThat(item.path("gapsFilled").asInt()).isZero();
        assertThat(item.path("lastClosedOpenTime").asText()).isEqualTo("2026-12-02T14:45:00Z");
        assertThat(item.has("error")).isFalse();
        DayBucket today = loadDay("BTCUSDT", TODAY);
        assertThat(today.count()).isEqualTo(2);
        assertThat(today.find(58)).contains(BinanceStubs.candles(T1430, 1).getFirst());
        assertThat(today.find(59)).isPresent();
        assertThat(today.find(60)).as("nến 15:00 đang chạy").isEmpty();
        assertThat(today.origin()).isEqualTo(CandleOrigin.API);
        assertThat(today.revision()).isZero();
        SyncState state = loadInstrument("BTCUSDT").syncState();
        assertThat(state.lastClosedOpenTime()).isEqualTo(T1445);
        assertThat(state.lastSyncAt()).isEqualTo(NOW);
        assertThat(state.lastError()).isNull();
        assertThat(BINANCE.countRequests(BinanceStubs.TIME_PATH)).isEqualTo(1);
        assertThat(BINANCE.countKlinesRequests("BTCUSDT")).isEqualTo(1);
    }

    @Test
    @DisplayName("TC-SYNC-02 Gọi lại với cùng nến: không ghi DB, n/rev/version không đổi, không tạo document trùng")
    void repeatedSyncOfSameCandlesIsIdempotent() {
        givenExchange(NOW, "BTCUSDT");
        givenInstruments(readyInstrument("BTCUSDT", "2026-12-02T14:15:00Z"));
        BINANCE.stubKlines("BTCUSDT", T1430, 3, BinanceStubs.candles(T1430, 3));
        syncAll();
        CandleDayEntity afterFirst = findDay("BTCUSDT", TODAY).orElseThrow();
        // Giả lập job retry khi nến đã ghi nhưng tiến độ chưa kịp lưu
        givenInstruments(readyInstrument("BTCUSDT", "2026-12-02T14:15:00Z"));

        ApiResult second = syncAll();

        assertThat(second.status()).isEqualTo(200);
        assertThat(resultFor(second, "BTCUSDT").path("inserted").asInt()).isZero();
        CandleDayEntity afterSecond = findDay("BTCUSDT", TODAY).orElseThrow();
        assertThat(afterSecond.getVersion()).isEqualTo(afterFirst.getVersion());
        assertThat(afterSecond.getN()).isEqualTo(2);
        assertThat(afterSecond.getRev()).isZero();
        assertThat(countDocuments(CandleDayEntity.class)).isEqualTo(1);
    }

    @Test
    @DisplayName("TC-SYNC-03 Chưa có nến mới đóng: OK, inserted 0, không tạo document")
    void syncWithoutNewClosedCandleKeepsProgress() {
        givenExchange(NOW, "BTCUSDT");
        givenInstruments(readyInstrument("BTCUSDT", "2026-12-02T14:45:00Z"));
        BINANCE.stubKlines("BTCUSDT", T1500, 1, BinanceStubs.candles(T1500, 1));

        JsonNode item = resultFor(syncAll(), "BTCUSDT");

        assertThat(item.path("status").asText()).isEqualTo("OK");
        assertThat(item.path("inserted").asInt()).isZero();
        assertThat(item.path("lastClosedOpenTime").asText()).isEqualTo("2026-12-02T14:45:00Z");
        assertThat(findDay("BTCUSDT", TODAY)).isEmpty();
    }

    @ParameterizedTest(name = "TC-SYNC-04 serverTime {0} → nến 14:45 đã đóng = {1}")
    @CsvSource({"2026-12-02T15:00:00Z, true", "2026-12-02T14:59:59.999Z, false"})
    void candleIsClosedExactlyAtItsCloseBoundary(String serverTime, boolean isClosed) {
        givenExchange(Instant.parse(serverTime), "BTCUSDT");
        givenInstruments(readyInstrument("BTCUSDT", "2026-12-02T14:30:00Z"));
        BINANCE.stubKlines("BTCUSDT", T1445, BinanceStubs.candles(T1445, 2));

        JsonNode item = resultFor(syncAll(), "BTCUSDT");

        assertThat(item.path("inserted").asInt()).isEqualTo(isClosed ? 1 : 0);
        assertThat(loadInstrument("BTCUSDT").syncState().lastClosedOpenTime()).isEqualTo(isClosed ? T1445 : T1430);
    }

    @Test
    @DisplayName("TC-SYNC-05 Nến sai (high < close) bị bỏ, vị trí để trống, nến hợp lệ vẫn ghi")
    void invalidCandleIsDropped() {
        givenExchange(NOW, "BTCUSDT");
        givenInstruments(readyInstrument("BTCUSDT", "2026-12-02T14:15:00Z"));
        Candle invalid = new Candle(T1430, 100, 99, 95, 101, 10, 1000);
        BINANCE.stubKlines("BTCUSDT", T1430, List.of(invalid, BinanceStubs.candles(T1445, 1).getFirst()));

        JsonNode item = resultFor(syncAll(), "BTCUSDT");

        assertThat(item.path("status").asText()).isEqualTo("OK");
        assertThat(item.path("inserted").asInt()).isEqualTo(1);
        DayBucket today = loadDay("BTCUSDT", TODAY);
        assertThat(today.find(58)).isEmpty();
        assertThat(today.find(59)).isPresent();
        assertThat(loadInstrument("BTCUSDT").syncState().lastClosedOpenTime()).isEqualTo(T1445);
    }

    @Test
    @DisplayName("TC-SYNC-06 Nến qua nửa đêm UTC được ghi vào đúng hai document ngày")
    void candlesAcrossMidnightGoToTwoDays() {
        givenExchange(NOW, "BTCUSDT");
        Instant firstOpen = Instant.parse("2026-12-01T23:45:00Z");
        givenInstruments(readyInstrument("BTCUSDT", Instant.parse("2026-12-01T23:30:00Z"), startOf(TODAY)));
        // 23:45 hôm qua + 00:00…14:45 hôm nay (61 nến đã đóng) + 15:00 đang chạy
        BINANCE.stubKlines("BTCUSDT", firstOpen, BinanceStubs.candles(firstOpen, 62));

        JsonNode item = resultFor(syncAll(), "BTCUSDT");

        assertThat(item.path("inserted").asInt()).isEqualTo(61);
        DayBucket yesterday = loadDay("BTCUSDT", YESTERDAY);
        assertThat(yesterday.count()).isEqualTo(1);
        assertThat(yesterday.find(95)).isPresent();
        assertThat(loadDay("BTCUSDT", TODAY).count()).isEqualTo(60);
        assertThat(loadInstrument("BTCUSDT").syncState().lastClosedOpenTime()).isEqualTo(T1445);
    }

    @Test
    @DisplayName("TC-SYNC-07 Dừng 11 ngày: tải bù nhiều trang 1000 nến, ghi đủ, đúng số trang")
    void longDowntimeIsCaughtUpWithSeveralPages() {
        Instant lastClosed = Instant.parse("2026-11-21T14:45:00Z");
        Instant firstPageStart = Instant.parse("2026-11-21T15:00:00Z");
        int closedBars = 11 * 96;
        givenExchange(NOW, "BTCUSDT");
        givenInstruments(readyInstrument("BTCUSDT", lastClosed, startOf(TODAY)));
        List<Candle> all = BinanceStubs.candles(firstPageStart, closedBars + 1);
        BINANCE.stubKlines("BTCUSDT", firstPageStart, 1000, all.subList(0, 1000));
        BINANCE.stubKlines("BTCUSDT", all.get(1000).openTime(), all.subList(1000, all.size()));

        JsonNode item = resultFor(syncAll(), "BTCUSDT");

        assertThat(item.path("inserted").asInt()).isEqualTo(closedBars);
        assertThat(item.path("lastClosedOpenTime").asText()).isEqualTo("2026-12-02T14:45:00Z");
        assertThat(BINANCE.countKlinesRequests("BTCUSDT")).isEqualTo(2);
        assertThat(loadDay("BTCUSDT", LocalDate.parse("2026-11-21")).count()).isEqualTo(36);
        assertThat(loadDay("BTCUSDT", LocalDate.parse("2026-11-25")).count()).isEqualTo(96);
        assertThat(loadDay("BTCUSDT", TODAY).count()).isEqualTo(60);
        assertThat(countDocuments(CandleDayEntity.class)).isEqualTo(12);
    }

    @Test
    @DisplayName("TC-SYNC-08 Ngày đã qua thiếu nến: tải lại cả ngày, lấp chỗ trống, không gọi ngày đã đủ")
    void missingSlotIsRepaired() {
        givenExchange(NOW, "BTCUSDT");
        givenInstruments(readyInstrument("BTCUSDT", T1445, LONG_HISTORY));
        givenDay("BTCUSDT", LocalDate.parse("2026-11-29"));
        givenDay("BTCUSDT", LocalDate.parse("2026-11-30"));
        givenDay("BTCUSDT", YESTERDAY, 5);
        BINANCE.stubKlines("BTCUSDT", T1500, BinanceStubs.candles(T1500, 1));
        BINANCE.stubKlines("BTCUSDT", startOf(YESTERDAY), 96, BinanceStubs.candles(startOf(YESTERDAY), 96));

        JsonNode item = resultFor(syncAll(), "BTCUSDT");

        assertThat(item.path("gapsFilled").asInt()).isEqualTo(1);
        DayBucket repaired = loadDay("BTCUSDT", YESTERDAY);
        assertThat(repaired.count()).isEqualTo(96);
        assertThat(repaired.revision()).as("các nến cũ không đổi giá trị").isZero();
        assertThat(repaired.confirmedGaps()).isEmpty();
        assertThat(BINANCE.countKlinesRequests("BTCUSDT", startOf(LocalDate.parse("2026-11-29")))).isZero();
        assertThat(BINANCE.countKlinesRequests("BTCUSDT", startOf(LocalDate.parse("2026-11-30")))).isZero();
    }

    @Test
    @DisplayName("TC-SYNC-09 Sàn cũng không có nến: ghi gapsConfirmed, lần sau không gọi lại")
    void confirmedGapIsNotRequestedAgain() {
        givenExchange(NOW, "BTCUSDT");
        givenInstruments(readyInstrument("BTCUSDT", T1445, LONG_HISTORY));
        givenDay("BTCUSDT", LocalDate.parse("2026-11-29"));
        givenDay("BTCUSDT", LocalDate.parse("2026-11-30"));
        givenDay("BTCUSDT", YESTERDAY, 5, 37);
        List<Candle> exchangeDay = BinanceStubs.candles(startOf(YESTERDAY), 96).stream()
                .filter(candle -> BinanceStubs.slotOf(candle) != 37)
                .toList();
        BINANCE.stubKlines("BTCUSDT", T1500, BinanceStubs.candles(T1500, 1));
        BINANCE.stubKlines("BTCUSDT", startOf(YESTERDAY), 96, exchangeDay);

        JsonNode first = resultFor(syncAll(), "BTCUSDT");
        ApiResult second = syncAll();

        assertThat(first.path("gapsFilled").asInt()).isEqualTo(1);
        DayBucket day = loadDay("BTCUSDT", YESTERDAY);
        assertThat(day.count()).isEqualTo(95);
        assertThat(day.confirmedGaps()).containsExactly(37);
        assertThat(second.status()).isEqualTo(200);
        assertThat(BINANCE.countKlinesRequests("BTCUSDT", startOf(YESTERDAY))).isEqualTo(1);
    }

    @Test
    @DisplayName("TC-SYNC-10 Tải lại ngày có nến bị sàn sửa giá: ghi giá mới, rev tăng đúng 1")
    void correctedCandleBumpsRevision() {
        givenExchange(NOW, "BTCUSDT");
        givenInstruments(readyInstrument("BTCUSDT", T1445, LONG_HISTORY));
        givenDay("BTCUSDT", LocalDate.parse("2026-11-29"));
        givenDay("BTCUSDT", LocalDate.parse("2026-11-30"));
        List<Candle> exchangeDay = BinanceStubs.candles(startOf(YESTERDAY), 96);
        List<Candle> stored = new ArrayList<>(exchangeDay);
        Candle original = stored.getFirst();
        stored.set(0, new Candle(original.openTime(), original.open(), original.high(), original.low(),
                original.close() - 0.5, original.volume(), original.quoteVolume()));
        stored.remove(5);
        givenDay("BTCUSDT", YESTERDAY, stored);
        BINANCE.stubKlines("BTCUSDT", T1500, BinanceStubs.candles(T1500, 1));
        BINANCE.stubKlines("BTCUSDT", startOf(YESTERDAY), 96, exchangeDay);

        syncAll();

        DayBucket day = loadDay("BTCUSDT", YESTERDAY);
        assertThat(day.find(0)).contains(original);
        assertThat(day.count()).isEqualTo(96);
        assertThat(day.revision()).isEqualTo(1);
        assertThat(day.origin()).isEqualTo(CandleOrigin.API);
    }

    @Test
    @DisplayName("TC-SYNC-11 Chỉ dò 3 ngày đã qua gần nhất và không trước historyStart")
    void gapRepairWindowIsLimited() {
        givenExchange(NOW, "BTCUSDT", "ETHUSDT");
        givenInstruments(
                readyInstrument("BTCUSDT", T1445, LONG_HISTORY),
                readyInstrument("ETHUSDT", T1445, Instant.parse("2026-12-01T00:00:00Z")));
        // BTC: 28/11 trống hoàn toàn nhưng nằm ngoài 3 ngày; 29/11 → 01/12 đủ
        givenDay("BTCUSDT", LocalDate.parse("2026-11-29"));
        givenDay("BTCUSDT", LocalDate.parse("2026-11-30"));
        givenDay("BTCUSDT", YESTERDAY);
        // ETH: lịch sử bắt đầu 01/12, nên 29/11 và 30/11 không được dò dù trống
        givenDay("ETHUSDT", YESTERDAY);
        BINANCE.stubKlines("BTCUSDT", T1500, BinanceStubs.candles(T1500, 1));
        BINANCE.stubKlines("ETHUSDT", T1500, BinanceStubs.candles(T1500, 1));

        ApiResult result = syncAll();

        assertThat(result.status()).isEqualTo(200);
        assertThat(BINANCE.countKlinesRequests("BTCUSDT")).isEqualTo(1);
        assertThat(BINANCE.countKlinesRequests("ETHUSDT")).isEqualTo(1);
    }

    @Test
    @DisplayName("TC-SYNC-12 Coin chuyển SETTLING: tải nốt nến đã đóng rồi DELISTED; lần sau không gọi klines")
    void settlingInstrumentBecomesDelisted() {
        BINANCE.stubServerTime(NOW);
        BINANCE.stubExchangeInfo(SymbolSpec.trading("BTCUSDT").withStatus("SETTLING"));
        givenInstruments(readyInstrument("BTCUSDT", "2026-12-02T14:30:00Z"));
        BINANCE.stubKlines("BTCUSDT", T1445, BinanceStubs.candles(T1445, 2));

        JsonNode first = resultFor(syncAll(), "BTCUSDT");
        JsonNode second = resultFor(syncAll(), "BTCUSDT");

        assertThat(first.path("status").asText()).isEqualTo("DELISTED");
        assertThat(first.path("lastClosedOpenTime").asText()).isEqualTo("2026-12-02T14:45:00Z");
        Instrument stored = loadInstrument("BTCUSDT");
        assertThat(stored.syncState().status()).isEqualTo(SyncStatus.DELISTED);
        assertThat(stored.syncState().lastClosedOpenTime()).isEqualTo(T1445);
        assertThat(stored.exchange().status()).isEqualTo(ExchangeStatus.SETTLING);
        assertThat(loadDay("BTCUSDT", TODAY).count()).isEqualTo(1);
        assertThat(second.path("status").asText()).isEqualTo("DELISTED");
        assertThat(BINANCE.countKlinesRequests("BTCUSDT")).isEqualTo(1);
    }

    @Test
    @DisplayName("TC-SYNC-13 Coin biến khỏi exchangeInfo → exchange.status NOT_LISTED, DELISTED")
    void instrumentMissingFromExchangeInfoBecomesDelisted() {
        givenExchange(NOW, "ETHUSDT");
        givenInstruments(readyInstrument("BTCUSDT", "2026-12-02T14:45:00Z"));
        BINANCE.stubKlines("BTCUSDT", T1500, BinanceStubs.candles(T1500, 1));

        JsonNode item = resultFor(syncAll(), "BTCUSDT");

        assertThat(item.path("status").asText()).isEqualTo("DELISTED");
        Instrument stored = loadInstrument("BTCUSDT");
        assertThat(stored.exchange().status()).isEqualTo(ExchangeStatus.NOT_LISTED);
        assertThat(stored.syncState().status()).isEqualTo(SyncStatus.DELISTED);
    }

    @Test
    @DisplayName("TC-SYNC-14 deliveryDate đã qua → DELISTED dù status vẫn TRADING")
    void pastDeliveryDateMeansDelisted() {
        BINANCE.stubServerTime(NOW);
        BINANCE.stubExchangeInfo(SymbolSpec.trading("BTCUSDT").withDeliveryDate(Instant.parse("2026-12-01T08:00:00Z")));
        givenInstruments(readyInstrument("BTCUSDT", "2026-12-02T14:45:00Z"));
        BINANCE.stubKlines("BTCUSDT", T1500, BinanceStubs.candles(T1500, 1));

        JsonNode item = resultFor(syncAll(), "BTCUSDT");

        assertThat(item.path("status").asText()).isEqualTo("DELISTED");
        assertThat(loadInstrument("BTCUSDT").exchange().deliveryDate()).isEqualTo(Instant.parse("2026-12-01T08:00:00Z"));
    }

    @Test
    @DisplayName("TC-SYNC-15 Coin NEW/BACKFILLING/ERROR/DELISTED không gọi klines; ERROR không tính vào ngưỡng 503")
    void nonReadyInstrumentsAreReportedWithoutSync() {
        givenExchange(NOW, "BTCUSDT", "NEWUSDT", "BFUSDT", "ERRUSDT", "OLDUSDT");
        givenInstruments(
                readyInstrument("BTCUSDT", "2026-12-02T14:45:00Z"),
                instrumentWithState("NEWUSDT", SyncState.initial(BinanceStubs.ONBOARD)),
                instrumentWithState("BFUSDT", SyncState.initial(BinanceStubs.ONBOARD).withStatus(SyncStatus.BACKFILLING)),
                instrumentWithState("ERRUSDT", new SyncState(SyncStatus.ERROR, BinanceStubs.ONBOARD, null, NOW, ErrorCode.BACKFILL_FAILED)),
                instrumentWithState("OLDUSDT", new SyncState(SyncStatus.DELISTED, BinanceStubs.ONBOARD,
                        Instant.parse("2026-11-01T00:00:00Z"), NOW, null)));
        BINANCE.stubKlines("BTCUSDT", T1500, BinanceStubs.candles(T1500, 1));

        ApiResult result = syncAll();

        assertThat(result.status()).isEqualTo(200);
        assertThat(resultFor(result, "BTCUSDT").path("status").asText()).isEqualTo("OK");
        assertThat(resultFor(result, "NEWUSDT").path("status").asText()).isEqualTo("BACKFILLING");
        assertThat(resultFor(result, "BFUSDT").path("status").asText()).isEqualTo("BACKFILLING");
        assertThat(resultFor(result, "ERRUSDT").path("status").asText()).isEqualTo("ERROR");
        assertThat(resultFor(result, "ERRUSDT").path("error").asText()).isEqualTo("BACKFILL_FAILED");
        assertThat(resultFor(result, "OLDUSDT").path("status").asText()).isEqualTo("DELISTED");
        assertThat(resultFor(result, "OLDUSDT").path("lastClosedOpenTime").asText()).isEqualTo("2026-11-01T00:00:00Z");
        for (String symbol : List.of("NEWUSDT", "BFUSDT", "ERRUSDT", "OLDUSDT")) {
            assertThat(BINANCE.countKlinesRequests(symbol)).as(symbol).isZero();
        }
    }

    @Test
    @DisplayName("TC-SYNC-16 Coin đã tắt không được sync khi gọi cho cả nguồn")
    void inactiveInstrumentIsSkipped() {
        givenExchange(NOW, "BTCUSDT", "ETHUSDT");
        givenInstruments(
                readyInstrument("BTCUSDT", "2026-12-02T14:45:00Z").withActive(false),
                readyInstrument("ETHUSDT", "2026-12-02T14:45:00Z"));
        BINANCE.stubKlines("ETHUSDT", T1500, BinanceStubs.candles(T1500, 1));

        ApiResult result = syncAll();

        assertThat(result.body().path("data").path("results")).hasSize(1);
        assertThat(resultFor(result, "ETHUSDT").path("status").asText()).isEqualTo("OK");
        assertThat(BINANCE.countKlinesRequests("BTCUSDT")).isZero();
    }

    @Test
    @DisplayName("TC-SYNC-17 Chỉ định instruments: chỉ sync coin active có trong danh sách; id lạ bị bỏ qua")
    void explicitInstrumentListIsRespected() {
        givenExchange(NOW, "BTCUSDT", "ETHUSDT", "SOLUSDT");
        givenInstruments(
                readyInstrument("BTCUSDT", "2026-12-02T14:45:00Z"),
                readyInstrument("ETHUSDT", "2026-12-02T14:45:00Z"),
                readyInstrument("SOLUSDT", "2026-12-02T14:45:00Z").withActive(false));
        BINANCE.stubKlines("ETHUSDT", T1500, BinanceStubs.candles(T1500, 1));
        String body = "{\"source\":\"BINANCE_UM\",\"instruments\":"
                + "[\"BINANCE_UM:ETHUSDT\",\"BINANCE_UM:NOPEUSDT\",\"BINANCE_UM:SOLUSDT\"]}";

        ApiResult result = api.post(SYNC_PATH, JWT.tokenWithRoles(JOB), body);

        assertThat(result.status()).isEqualTo(200);
        assertThat(result.body().path("data").path("results")).hasSize(1);
        assertThat(resultFor(result, "ETHUSDT").path("status").asText()).isEqualTo("OK");
        assertThat(BINANCE.countKlinesRequests("BTCUSDT")).isZero();
        assertThat(BINANCE.countKlinesRequests("SOLUSDT")).isZero();
    }

    @Test
    @DisplayName("TC-SYNC-18 Hai request sync chạy song song: không lỗi, không ghi trùng")
    void concurrentSyncRequestsDoNotCorruptData() {
        givenExchange(NOW, "BTCUSDT");
        givenInstruments(readyInstrument("BTCUSDT", "2026-12-02T14:15:00Z"));
        BINANCE.stubKlines("BTCUSDT", T1430, 3, BinanceStubs.candles(T1430, 3));

        CompletableFuture<ApiResult> first = CompletableFuture.supplyAsync(this::syncAll);
        CompletableFuture<ApiResult> second = CompletableFuture.supplyAsync(this::syncAll);

        assertThat(first.join().status()).isEqualTo(200);
        assertThat(second.join().status()).isEqualTo(200);
        DayBucket today = loadDay("BTCUSDT", TODAY);
        assertThat(today.count()).isEqualTo(2);
        assertThat(today.revision()).isZero();
        assertThat(countDocuments(CandleDayEntity.class)).isEqualTo(1);
        assertThat(loadInstrument("BTCUSDT").syncState().lastClosedOpenTime()).isEqualTo(T1445);
    }
}
```

`CandleSyncFailureE2eTest.java`:
```java
package com.lamld.tradebotmcrs.e2e;

import com.fasterxml.jackson.databind.JsonNode;
import com.github.tomakehurst.wiremock.http.Fault;
import com.github.tomakehurst.wiremock.stubbing.Scenario;
import com.lamld.tradebotmcrs.common.error.ErrorCode;
import com.lamld.tradebotmcrs.e2e.support.ApiClient.ApiResult;
import com.lamld.tradebotmcrs.e2e.support.BinanceStubs;
import com.lamld.tradebotmcrs.modules.marketdata.domain.model.Instrument;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import java.time.Duration;
import java.time.Instant;
import java.util.List;

import static com.github.tomakehurst.wiremock.client.WireMock.aResponse;
import static com.github.tomakehurst.wiremock.client.WireMock.equalTo;
import static com.github.tomakehurst.wiremock.client.WireMock.get;
import static com.github.tomakehurst.wiremock.client.WireMock.okJson;
import static com.github.tomakehurst.wiremock.client.WireMock.urlPathEqualTo;
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

/** TC-FAIL: lỗi của sàn, lỗi từng coin, ngưỡng 20%, timeout, request sai (mục 10.3, 10.9 thiết kế). */
class CandleSyncFailureE2eTest extends E2eTestBase {

    private static final Instant T1430 = Instant.parse("2026-12-02T14:30:00Z");
    private static final Instant T1445 = Instant.parse("2026-12-02T14:45:00Z");
    private static final List<String> HEALTHY_COINS = List.of("AAAUSDT", "BBBUSDT", "CCCUSDT", "DDDUSDT");

    /** 4 coin khoẻ + lastCoin; coin nào cũng READY, đang chờ nến 14:45. */
    private void givenFiveReadyCoins(String lastCoin) {
        givenExchange(NOW, "AAAUSDT", "BBBUSDT", "CCCUSDT", "DDDUSDT", lastCoin);
        for (String symbol : List.of("AAAUSDT", "BBBUSDT", "CCCUSDT", "DDDUSDT", lastCoin)) {
            givenInstruments(readyInstrument(symbol, "2026-12-02T14:30:00Z"));
            BINANCE.stubKlines(symbol, T1445, BinanceStubs.candles(T1445, 2));
        }
    }

    @Test
    @DisplayName("TC-FAIL-01 1/5 coin lỗi (đúng 20%) → 200; coin lỗi giữ tiến độ cũ, ghi lastError")
    void oneFailureOutOfFiveIsTolerated() {
        givenFiveReadyCoins("EEEUSDT");
        BINANCE.stubKlinesResponse("EEEUSDT", aResponse().withStatus(500).withBody("boom"));

        ApiResult result = syncAll();

        assertThat(result.status()).isEqualTo(200);
        JsonNode failed = resultFor(result, "EEEUSDT");
        assertThat(failed.path("status").asText()).isEqualTo("ERROR");
        assertThat(failed.path("error").asText()).isEqualTo("EXTERNAL_SERVICE_FAILED");
        Instrument eee = loadInstrument("EEEUSDT");
        assertThat(eee.syncState().lastError()).isEqualTo(ErrorCode.EXTERNAL_SERVICE_FAILED);
        assertThat(eee.syncState().lastClosedOpenTime()).isEqualTo(T1430);
        assertThat(resultFor(result, "AAAUSDT").path("inserted").asInt()).isEqualTo(1);
    }

    @Test
    @DisplayName("TC-FAIL-02 2/5 coin lỗi (40%) → 503 DEPENDENCY_UNAVAILABLE kèm kết quả; coin khoẻ vẫn được lưu")
    void tooManyFailuresReturn503WithPartialResult() {
        givenFiveReadyCoins("EEEUSDT");
        BINANCE.stubKlinesResponse("DDDUSDT", aResponse().withStatus(500));
        BINANCE.stubKlinesResponse("EEEUSDT", aResponse().withStatus(500));

        ApiResult result = syncAll();

        assertThat(result.status()).isEqualTo(503);
        assertThat(result.isProblemDetail()).isTrue();
        assertThat(result.errorCode()).isEqualTo("DEPENDENCY_UNAVAILABLE");
        assertThat(result.body().path("type").asText()).isEqualTo("https://api.devtool.local/problems/dependency-unavailable");
        assertThat(result.body().path("result").path("results")).hasSize(5);
        assertThat(resultFor(result, "DDDUSDT").path("error").asText()).isEqualTo("EXTERNAL_SERVICE_FAILED");
        assertThat(resultFor(result, "AAAUSDT").path("status").asText()).isEqualTo("OK");
        assertThat(loadInstrument("AAAUSDT").syncState().lastClosedOpenTime()).isEqualTo(T1445);
        assertThat(loadDay("AAAUSDT", TODAY).count()).isEqualTo(1);
    }

    @ParameterizedTest(name = "TC-FAIL-03 {0} lỗi 500 → 503, không gọi klines, không đổi coin")
    @ValueSource(strings = {BinanceStubs.TIME_PATH, BinanceStubs.EXCHANGE_INFO_PATH})
    void exchangeSnapshotFailureReturns503(String failingPath) {
        givenFiveReadyCoins("EEEUSDT");
        BINANCE.stubResponse(failingPath, aResponse().withStatus(500));

        ApiResult result = syncAll();

        assertThat(result.status()).isEqualTo(503);
        assertThat(result.errorCode()).isEqualTo("DEPENDENCY_UNAVAILABLE");
        assertThat(BINANCE.countRequests(BinanceStubs.KLINES_PATH)).isZero();
        assertThat(loadInstrument("AAAUSDT").syncState().lastSyncAt()).isNull();
    }

    @Test
    @DisplayName("TC-FAIL-04 Lỗi mạng một lần: tự thử lại và thành công")
    void transientNetworkErrorIsRetried() {
        givenExchange(NOW, "AAAUSDT");
        givenInstruments(readyInstrument("AAAUSDT", "2026-12-02T14:30:00Z"));
        BINANCE.server().stubFor(get(urlPathEqualTo(BinanceStubs.KLINES_PATH)).withQueryParam("symbol", equalTo("AAAUSDT"))
                .inScenario("flaky").whenScenarioStateIs(Scenario.STARTED)
                .willReturn(aResponse().withFault(Fault.CONNECTION_RESET_BY_PEER))
                .willSetStateTo("recovered"));
        BINANCE.server().stubFor(get(urlPathEqualTo(BinanceStubs.KLINES_PATH)).withQueryParam("symbol", equalTo("AAAUSDT"))
                .inScenario("flaky").whenScenarioStateIs("recovered")
                .willReturn(okJson(BinanceStubs.toKlineRows(BinanceStubs.candles(T1445, 2)))));

        JsonNode item = resultFor(syncAll(), "AAAUSDT");

        assertThat(item.path("status").asText()).isEqualTo("OK");
        assertThat(item.path("inserted").asInt()).isEqualTo(1);
        assertThat(BINANCE.countKlinesRequests("AAAUSDT")).isEqualTo(2);
    }

    @Test
    @DisplayName("TC-FAIL-05 Lỗi mạng liên tục: thử đúng 1 + 3 lần rồi báo EXTERNAL_SERVICE_FAILED")
    void persistentNetworkErrorGivesUpAfterThreeRetries() {
        givenFiveReadyCoins("EEEUSDT");
        BINANCE.stubKlinesResponse("EEEUSDT", aResponse().withFault(Fault.CONNECTION_RESET_BY_PEER));

        ApiResult result = syncAll();

        assertThat(result.status()).isEqualTo(200);
        assertThat(resultFor(result, "EEEUSDT").path("error").asText()).isEqualTo("EXTERNAL_SERVICE_FAILED");
        assertThat(BINANCE.countKlinesRequests("EEEUSDT")).isEqualTo(4);
    }

    @Test
    @DisplayName("TC-FAIL-06 Một coin chậm quá timeout → SYNC_TIMEOUT, các coin khác vẫn OK, request không bị treo")
    void slowInstrumentTimesOutWithoutBlockingOthers() {
        givenFiveReadyCoins("SLOWUSDT");
        BINANCE.stubKlinesResponse("SLOWUSDT",
                okJson(BinanceStubs.toKlineRows(BinanceStubs.candles(T1445, 2))).withFixedDelay(4000));

        long startedNanos = System.nanoTime();
        ApiResult result = syncAll();
        Duration elapsed = Duration.ofNanos(System.nanoTime() - startedNanos);

        assertThat(result.status()).isEqualTo(200);
        assertThat(resultFor(result, "SLOWUSDT").path("error").asText()).isEqualTo("SYNC_TIMEOUT");
        for (String symbol : HEALTHY_COINS) {
            assertThat(resultFor(result, symbol).path("status").asText()).as(symbol).isEqualTo("OK");
        }
        assertThat(elapsed).isLessThan(Duration.ofSeconds(8));
        // Tác vụ chậm vẫn chạy nốt ở nền (CompletableFuture.cancel không ngắt được HTTP đang chờ).
        // Chờ nó ghi tiến độ coin, bước ghi cuối cùng, để dữ liệu không lẫn sang test sau
        await().atMost(Duration.ofSeconds(10))
                .until(() -> T1445.equals(loadInstrument("SLOWUSDT").syncState().lastClosedOpenTime()));
    }

    @Test
    @DisplayName("TC-FAIL-07 Sàn trả JSON hỏng → EXTERNAL_SERVICE_FAILED cho coin đó")
    void invalidJsonFromExchangeIsReported() {
        givenFiveReadyCoins("EEEUSDT");
        BINANCE.stubKlinesResponse("EEEUSDT", aResponse().withStatus(200).withBody("not json"));

        ApiResult result = syncAll();

        assertThat(result.status()).isEqualTo(200);
        assertThat(resultFor(result, "EEEUSDT").path("error").asText()).isEqualTo("EXTERNAL_SERVICE_FAILED");
    }

    @ParameterizedTest(name = "TC-FAIL-08 body {0} → 400, không gọi sàn")
    @ValueSource(strings = {
            "{}",
            "{\"source\":\"FOO\"}",
            "{\"source\":\"BINANCE_UM\",\"instruments\":[\"BTCUSDT\"]}",
            "{\"source\":\"BINANCE_UM\",\"instruments\":[\"OTHER:BTCUSDT\"]}",
            "not-json"})
    void invalidSyncRequestIsRejected(String body) {
        ApiResult result = api.post(SYNC_PATH, JWT.tokenWithRoles(JOB), body);

        assertThat(result.status()).isEqualTo(400);
        assertThat(result.isProblemDetail()).isTrue();
        assertThat(result.errorCode()).isEqualTo("VALIDATION_FAILED");
        assertThat(BINANCE.countRequests(BinanceStubs.TIME_PATH)).isZero();
    }
}
```

`BinanceRateLimitE2eTest.java`:
```java
package com.lamld.tradebotmcrs.e2e;

import com.lamld.tradebotmcrs.e2e.support.ApiClient.ApiResult;
import com.lamld.tradebotmcrs.e2e.support.BinanceStubs;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.TestPropertySource;

import java.time.Duration;
import java.time.Instant;

import static com.github.tomakehurst.wiremock.client.WireMock.aResponse;
import static com.github.tomakehurst.wiremock.client.WireMock.okJson;
import static org.assertj.core.api.Assertions.assertThat;

/**
 * TC-RL: 429, 418, header weight (mục 10.9 thiết kế). Bộ giới hạn weight là singleton giữ trạng thái tạm dừng,
 * nên mỗi test dùng context mới để không làm hỏng test khác.
 */
@TestPropertySource(properties = "tradebot.binance.weight-per-minute=1200")
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_EACH_TEST_METHOD)
class BinanceRateLimitE2eTest extends E2eTestBase {

    private static final Instant T1445 = Instant.parse("2026-12-02T14:45:00Z");

    @BeforeEach
    void givenOneReadyCoin() {
        givenExchange(NOW, "AAAUSDT");
        givenInstruments(readyInstrument("AAAUSDT", "2026-12-02T14:30:00Z"));
    }

    @Test
    @DisplayName("TC-RL-01 429 + Retry-After 30: trả 503; trong 30 giây không gọi sàn; sau đó chạy lại bình thường")
    void rateLimitPausesAllCallsUntilRetryAfter() {
        BINANCE.stubKlinesResponse("AAAUSDT", aResponse().withStatus(429).withHeader("Retry-After", "30"));

        ApiResult first = syncAll();
        int timeCallsAfterFirst = BINANCE.countRequests(BinanceStubs.TIME_PATH);
        ApiResult duringPause = syncAll();

        assertThat(first.status()).isEqualTo(503);
        assertThat(first.errorCode()).isEqualTo("DEPENDENCY_UNAVAILABLE");
        assertThat(resultFor(first, "AAAUSDT").path("error").asText()).isEqualTo("EXTERNAL_RATE_LIMITED");
        assertThat(duringPause.status()).isEqualTo(503);
        assertThat(BINANCE.countRequests(BinanceStubs.TIME_PATH)).as("đang tạm dừng thì không gọi sàn").isEqualTo(timeCallsAfterFirst);

        clock.advance(Duration.ofSeconds(31));
        BINANCE.stubKlines("AAAUSDT", T1445, BinanceStubs.candles(T1445, 2));
        ApiResult afterPause = syncAll();

        assertThat(afterPause.status()).isEqualTo(200);
        assertThat(resultFor(afterPause, "AAAUSDT").path("inserted").asInt()).isEqualTo(1);
    }

    @Test
    @DisplayName("TC-RL-02 418 + Retry-After 120: EXTERNAL_IP_BANNED; còn chặn ở giây 119, mở lại ở giây 121")
    void ipBanBlocksUntilRetryAfter() {
        BINANCE.stubKlinesResponse("AAAUSDT", aResponse().withStatus(418).withHeader("Retry-After", "120"));

        ApiResult first = syncAll();
        clock.advance(Duration.ofSeconds(119));
        ApiResult stillBanned = syncAll();
        clock.advance(Duration.ofSeconds(2));
        BINANCE.stubKlines("AAAUSDT", T1445, BinanceStubs.candles(T1445, 2));
        ApiResult afterBan = syncAll();

        assertThat(first.status()).isEqualTo(503);
        assertThat(resultFor(first, "AAAUSDT").path("error").asText()).isEqualTo("EXTERNAL_IP_BANNED");
        assertThat(stillBanned.status()).isEqualTo(503);
        assertThat(afterBan.status()).isEqualTo(200);
    }

    @Test
    @DisplayName("TC-RL-03 429 ngay ở /fapi/v1/time → 503, không gọi exchangeInfo và klines")
    void rateLimitOnServerTimeStopsBeforeAnyOtherCall() {
        BINANCE.stubResponse(BinanceStubs.TIME_PATH, aResponse().withStatus(429).withHeader("Retry-After", "10"));

        ApiResult result = syncAll();

        assertThat(result.status()).isEqualTo(503);
        assertThat(BINANCE.countRequests(BinanceStubs.EXCHANGE_INFO_PATH)).isZero();
        assertThat(BINANCE.countRequests(BinanceStubs.KLINES_PATH)).isZero();
    }

    @Test
    @DisplayName("TC-RL-04 Header X-MBX-USED-WEIGHT-1M vượt 80% → dừng tới đầu phút sau")
    void usedWeightHeaderAboveThresholdPausesUntilNextMinute() {
        BINANCE.stubResponse(BinanceStubs.TIME_PATH,
                okJson("{\"serverTime\":" + NOW.toEpochMilli() + "}").withHeader("X-MBX-USED-WEIGHT-1M", "1000"));

        ApiResult paused = syncAll();

        assertThat(paused.status()).isEqualTo(503);
        assertThat(BINANCE.countRequests(BinanceStubs.EXCHANGE_INFO_PATH)).isZero();

        // NOW = 15:00:05 → đầu phút sau là 15:01:00
        clock.advance(Duration.ofSeconds(60));
        BINANCE.stubServerTime(NOW);
        BINANCE.stubKlines("AAAUSDT", T1445, BinanceStubs.candles(T1445, 2));
        assertThat(syncAll().status()).isEqualTo(200);
    }

    @Test
    @DisplayName("TC-RL-05 429 không có Retry-After → mặc định dừng 60 giây")
    void rateLimitWithoutRetryAfterUsesDefault() {
        BINANCE.stubKlinesResponse("AAAUSDT", aResponse().withStatus(429));

        syncAll();
        clock.advance(Duration.ofSeconds(59));
        ApiResult stillPaused = syncAll();
        clock.advance(Duration.ofSeconds(2));
        BINANCE.stubKlines("AAAUSDT", T1445, BinanceStubs.candles(T1445, 2));
        ApiResult afterPause = syncAll();

        assertThat(stillPaused.status()).isEqualTo(503);
        assertThat(afterPause.status()).isEqualTo(200);
    }
}
```

- [ ] **Step 5: Chạy toàn bộ E2E**

Run: `./mvnw -o test -Dtest='*E2eTest'`
Expected: `BUILD SUCCESS`, không test nào `Skipped` (máy phải có Docker; không có thì cả nhóm bị bỏ qua — **không được báo là pass**). Thời gian chạy dự kiến 1–3 phút (5 context mới cho `BinanceRateLimitE2eTest`).

Nếu một test fail, xác định lỗi nằm ở code hay ở test trước khi sửa: đọc ProblemDetail trong log và các request WireMock đã nhận (`BINANCE.server().getAllServeEvents()`). Không nới assertion để test qua.

- [ ] **Step 6: Chạy toàn bộ test**

Run: `./mvnw -o test` → Expected: `BUILD SUCCESS`, `Failures: 0, Errors: 0`. Ghi số `Tests run / Skipped` vào báo cáo.

- [ ] **Step 7: Commit**
```bash
git add pom.xml src/test/java/com/lamld/tradebotmcrs/e2e
git commit -m "test(trade-bot): add end-to-end tests for instruments and candle sync"
```

---

## Đối chiếu checklist review (mục 12 của `be-code-structure-rules.md`)

**Cấu trúc**
- [x] Class đúng tầng/package bảng 2.2: `api/{request,response}`, `application/{command}`, `domain/{model,type,series,sync}`, `infrastructure/{persistence,config}`; adapter ở `integrations/binance`.
- [x] Không import ngược chiều; không trả Entity ra API (controller trả `…Response.from(domain)`); không dùng repository của module khác. Ép bằng `ArchitectureRulesTest`.
- [x] Không quá 10 class cùng cấp: `domain/model` có 9 class, port sàn và kiểu vào/ra tách sang `domain/model/exchange/` (3 class). Không có lớp chỉ chuyển tiếp (`CandleQueryService` thêm logic "ngày chưa có = thiếu cả 96").
- [x] Entity không nhúng record domain: `ExchangeDocument`, `SyncStateDocument` map tay `from`/`toDomain`.

**Đặt tên**
- [x] Hậu tố đúng bảng 4.1 (`…CommandService`, `…QueryService`, `…Request/Response`, `…Command`, `…Entity`, `…Repository(Impl)`, `…Validator`, `…Policy`, `BinanceKlineProvider`, `…Properties`, `…Utils`). Tên dùng chung trung lập (`CandleSyncResult`, `MarketDataProvider`); chỉ class trong `integrations/binance` mang tên Binance.
- [x] Động từ bảng 5.1: `get` ném lỗi (`getServerTime`, `getFilterValue`), `find` trả `Optional`/`List`, `create/update/upsert/sync/build/resolve/parse/calculate…`, `is…` cho boolean. Không dùng `process/handle/execute/Helper/Manager`. Vài method private dùng động từ ngoài bảng vì không có từ tương ứng (`acquire`, `pause`, `merge`, `truncate`, `sleep`, `awaitResult`).
- [x] Boolean `is…/has…`; hằng có đơn vị (`SECONDS_PER_MINUTE`, `MAX_ERROR_BODY_CHARS`).

**Kích thước & tách method**
- [x] Method ≤ 40 dòng, class ≤ 400 dòng (Task 15 Step 6 kiểm `CandleSyncCommandService`), ≤ 4 tham số method thường. Constructor record (`Instrument`, `Candle`, `InstrumentResponse`…) nhiều thành phần hơn: đó là dữ liệu, không phải tham số method.
- [ ] ≤ 7 dependency: `CandleSyncCommandService` đúng 7 (đạt mức PHẢI, vượt mức NÊN 5). Nếu P2 cần thêm dependency thì tách `syncRecentGaps`/`syncGapDay` sang `CandleGapRepairService`.
- [x] Không lặp lần thứ 3: vòng đọc–sửa–ghi gom vào `upsertDay`; lọc nến đóng/hợp lệ gom vào `resolveWritableCandles`. `TextUtils`, `Ensure` có test.

**Dễ đọc & an toàn**
- [x] Trạng thái/loại/chế độ là enum; dữ liệu là record. Chỉ `ProblemDetail.setProperty` nhận object tự do (chuẩn của Spring).
- [x] Không 3 ngôi lồng; điều kiện dài đặt tên (`isProtectedFrom`, `isExchangeBlocked`, `isFailRatioExceeded`).
- [x] Không `catch → null`; `ExchangeStatus.OTHER` là giá trị rõ ràng có log cảnh báo, không phải mặc định ẩn. Log lỗi kèm exception; không log rồi ném (503 của sync chỉ được `ApiExceptionHandler` log một lần).
- [x] Kiểm tra nhiều trường (id cùng source) bằng `Ensure.isTrue` trong `SyncCandlesCommand`, không trong Request.
- [x] Comment nói "tại sao"; không code bị comment.
- [x] Mapping viết tay `from`/`to`.
- [x] Song song qua executor giới hạn `candleSyncExecutor`; ghi DB theo ngày, không ghi từng nến.

**Thư viện bên thứ ba**
- [x] Chỉ `integrations/binance` import `java.net.http` (ArchUnit).
- [x] Port `MarketDataProvider` đặt tên theo nghiệp vụ, vào/ra bằng `Candle`, `CandleQuery`, `ExchangeSymbol`.
- [x] Adapter dịch lỗi sang `ExternalServiceException`, có `BinanceKlineProviderTest` (WireMock).

**Spring**
- [x] Constructor injection; không `@Transactional` (mỗi lần ghi là một document); cấu hình bằng `@ConfigurationProperties` record.
- [x] Controller không try/catch; lỗi qua `ApiExceptionHandler`.
- [x] Unit test cho mọi domain class và service mới.
- [x] Test E2E chạy cả app (security, Jackson của core-lib, Mongo và Redis thật; Keycloak và Binance giả) cho mọi endpoint mới: `docs/superpowers/plans/2026-12-02-tradebot-p1-e2e-test-cases.md`, Task 17.

## Self-review đối chiếu thiết kế

| Mục thiết kế | Task |
|---|---|
| 7.1 `instruments` + index | 9, 10 |
| 7.2 `candles_m15`, `n`/`rev` idempotent, `gapsConfirmed`, chỉ ghi nến đã đóng | 8, 10, 11, 15 |
| 8.5 lỗi ProblemDetail + `fieldErrors` | 3, 17 (`ApiContractE2eTest`) |
| 10.2 thêm/sửa/liệt kê coin | 14 (resync, import CSV, coin đã gỡ → P2) |
| 10.3 API sync, 503 khi bị chặn / > 20% lỗi / Mongo lỗi | 3, 15, 16, 17 (Mongo lỗi chỉ có ở unit test Task 3) |
| 10.5 exchangeInfo cache 6 giờ, chuyển DELISTED | 13, 15 |
| 10.7 sync tiếp, nến đóng theo `serverTime`, dò chỗ trống 3 ngày | 15 |
| 10.8 kho file không bị API ghi đè | 8 |
| 10.9 weight 1200/phút, header 80%, 429/418, retry mạng, timeout 60s | 12, 13, 15 |
| 14 role JOB/AI/ADMIN | 4, 14, 16 (`ControllerPermissionsTest`), 17 (`SecurityE2eTest`) |
| 15 test idempotency, closeTime tương lai, 429/418, coin SETTLING → DELISTED, gọi Binance thật (tắt mặc định) | 8, 11, 13, 15 |
| 15 test quyền: token thiếu role bị từ chối | 17 (`SecurityE2eTest`: JWT ký bằng khoá test, JWKS qua WireMock, đủ ma trận role × endpoint) |
