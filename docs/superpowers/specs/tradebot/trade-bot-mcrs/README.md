# Spec service `trade-bot-mcrs`

- Ngày: 2026-12-04 (r6). Thay cho `docs/superpowers/specs/2026-12-02-tradebot-design.md` (r2–r5) và `tradebot-docs/01-backend/tradebot-design.md`.
- Trạng thái: **chờ duyệt**
- Repo: `services/trade-bot-mcrs` (Java 21, Spring Boot 3.5, context-path `/trade-bot-mcrs`). Package gốc `com.lamld.tradebotmcrs`.
- Toàn cảnh hệ thống, lộ trình và việc của các service khác: [../README.md](../README.md).
- Quy ước: **[Đã chốt]** chủ dự án đã quyết; **[Đề xuất]** người thiết kế tự quyết, chủ dự án có thể sửa.

---

## 0. Dành cho AI nhận service này

**Đọc bắt buộc trước khi viết plan hoặc code:**
1. File này và các file module ở mục 7.
2. `docs/standards/rules/be-code-structure-rules.md`, `docs/standards/rules/be-keycloak-authorization-rules.md`, `docs/standards/rules/deployment-k8s-rules.md`.
3. `docs/standards/specs/trade-bot-mcrs-migration.md` (chuyển sang core 1.0.0, role, deploy) và các spec module core Java trong `docs/standards/specs/modules/java/`.
4. `services/trade-bot-mcrs/CLAUDE.md` (cổng bắt buộc, nhánh, kiểm thử).
5. [ADR-001](../decisions/ADR-001-ai-agent-integration.md).

**Phạm vi của bạn:** chỉ code trong `services/trade-bot-mcrs`. Các việc ở service khác (giao diện, `ai-agent-mcrs`, `ai-agent-sdk-service`, `job-service`, Keycloak) nằm ở spec riêng của từng service (mục 20). Khi cần hợp đồng của service khác, đọc spec của service đó; không tự đổi hợp đồng.

**Thứ tự làm:** theo lộ trình ở [../README.md](../README.md) mục 4. Mỗi phase có cổng hoàn thành làm tiêu chí nghiệm thu.

## 1. Mục đích

Chủ dự án muốn có một hệ thống:

1. **Có dữ liệu nến M15 đầy đủ, tin cậy của các coin USDT-M perpetual trên Binance** trong MongoDB. Coin nào được tải do chủ dự án bật trong bảng cấu hình. Dữ liệu gồm lịch sử từ ngày niêm yết và được cập nhật mỗi 15 phút.
2. **Tìm tín hiệu vào lệnh đúng theo các rule cấu hình trong MongoDB.** Rule gốc như "chạm kháng cự", "nến đảo chiều" được ghép thành rule tổng hợp. Rule tổng hợp kèm hướng lệnh và cách tính SL/TP tạo thành một **setup**. Khi setup khớp thì hệ thống sinh ra **tín hiệu**.
3. **Cho AI dò cấu hình ổn định qua API.** Chủ dự án mô tả ý tưởng bằng lời và bấm nút trên giao diện (ví dụ "chạm kháng cự rồi đảo chiều thì bán"). Tradebot tạo một AI job; agent `tradebot-analyst` của `ai-agent-mcrs` tự gọi API tradebot: tìm rule gốc phù hợp, ghép thành nhiều phương án, giao cho server backtest, đọc kết quả, phân tích vì sao lệnh thua, viết review và trả lời thảo luận.

**Toàn bộ logic nằm trên server.** AI chỉ gọi REST API.

Lý do làm theo cách này: định nghĩa bằng tay từng biến thể của "kháng cự" hay "đảo chiều" rồi backtest thủ công thì quá chậm. Mặt khác, nếu để AI tự dò tham số mà không có rào chắn thì rất dễ ra những cấu hình "đẹp" nhờ may mắn. Hệ thống phải giúp tìm nhanh, và đồng thời phải chặn được kết quả ảo.

## 2. Mục tiêu, không làm và thất bại

### Mục tiêu
- Lưu rule và setup trong MongoDB dạng cây JSON có kiểm tra schema, có phiên bản.
- Hỗ trợ **đa khung thời gian** trong cùng một setup. **[Đã chốt]**
- Một API cho job service: **tick** = đồng bộ nến rồi quét setup trong cùng một request (§11.0). Hai API `sync` và `scan` riêng vẫn có để gọi tay. **[Đã chốt]**
- Đồng bộ nến từ **Binance USDT-M Futures**: lịch sử lấy từ kho file nén, phần gần đây lấy từ REST API, có cả coin đã bị gỡ khỏi sàn. **[Đã chốt]**
- **Luồng realtime qua websocket:** nến M15 đang chạy ghi vào collection riêng mỗi 5 giây; nến vừa đóng ghi ngay vào `candles_m15`. **[Đã chốt]**
- Tín hiệu hợp lệ được lưu với trạng thái `PENDING_ENTRY`. **[Đã chốt]**
- Backtest **walk-forward** trên nhiều mã. Server tự dò tham số, AI chỉ chọn cấu trúc và khoảng dò. **[Đã chốt]**
- Chấm "ổn định" theo bộ ngưỡng cấu hình được. **[Đã chốt]**
- API cho AI (qua AI job) và cho giao diện: lịch sử lệnh, phân tích lệnh thua, xếp hạng, báo cáo, review, thảo luận, chart, realtime.
- **Duyệt setup chỉ do người bấm** (`TRADE_BOT_ADMIN`), có rào chắn. **[Đã chốt ADR-001]**

### Không làm trong giai đoạn này
- Đặt lệnh thật và quản lý vị thế. Chỉ chừa chỗ (trạng thái `ENTERED` và endpoint cho job đặt lệnh sau này).
- Sàn khác, Binance spot, COIN-M; mark price, funding, open interest.
- Tín hiệu sớm từ nến đang chạy. Rule engine **không đọc** nến đang chạy. **[Đã chốt]**
- Cổ phiếu, forex. Chưa có trường `session`; mọi coin giao dịch 24x7. **[Đã chốt]**
- Thông báo (Telegram/email), MCP. **[Đã chốt]**
- Chốt lời từng phần, trailing stop. **[Đã chốt: 1 SL + 1 TP + thoát theo thời gian]**

### Thất bại dù hệ thống vẫn "chạy được"
- Tín hiệu hoặc backtest dùng dữ liệu tương lai: nến chưa đóng, nến khung lớn chưa đóng, pivot chưa được xác nhận.
- Cùng một setup mà backtest và quét thật cho ra tín hiệu khác nhau.
- AI đưa được một setup quá khớp vào chạy thật mà không qua kiểm chứng ngoài mẫu.
- Agent AI gọi được API ngoài phạm vi job, hoặc duyệt được setup.
- Backtest nặng làm trễ việc quét tín hiệu.
- Chạy lại cùng một lần backtest (cùng dữ liệu, cùng seed) mà ra kết quả khác.
- Ghi nhầm nến chưa đóng; có lỗ hổng dữ liệu mà không ai biết; IP bị Binance chặn vì vượt rate limit.

## 3. Ràng buộc

- Java 21, Spring Boot 3.5, Maven, MongoDB 7, **core Java `1.0.0`** (`core-common`, `core-starter`, `core-mongo`, `core-client`, `core-security`). Không dùng Redis. **[Đã chốt 2026-12-04]**
- Triển khai Jenkins + Kaniko + K8s theo `deployment-k8s-rules.md`: cổng `8080` (API), `8081` (actuator), **`replicas: 1`** (websocket và worker lease giả định một tiến trình; lease vẫn giữ để an toàn). **[Đã chốt]**
- Code theo `be-code-structure-rules.md`: mapping viết tay `from`/`to`, service dùng Repository trực tiếp (query phức tạp ở `…RepositoryImpl`), chỉ `integrations/` import thư viện ngoài, file UTF-8 không BOM, unit test cho domain và service.
- Lỗi và response theo core 1.0.0: envelope `ApiResponse`/`PageResponse`, exception chuẩn của `core-common` với enum `TradeBotErrorCode`, `GlobalExceptionHandler` của core. Không tự viết handler. **[Đã chốt 2026-12-04]**
- Xác thực Keycloak JWT, role theo rule Keycloak (§14). Không dùng API key.
- Quy mô khoảng 100 mã, khung nhỏ nhất M15. Chỉ lưu nến **M15**; H1, H4, D1 dựng từ M15. **[Đã chốt]**
- Thời gian lưu theo UTC. Nến D1 tính từ 00:00 UTC, H4 bắt đầu lúc 00:00, 04:00…
- Coin là **hợp đồng vĩnh cửu USDT-M**, được bán khống. Phí taker mặc định 0.05% (mức cơ bản, chưa tính cấp VIP hay giảm phí BNB; chỉnh theo từng coin qua `feeBps`), bỏ qua funding. Đây là **giả định của backtest**, báo cáo phải in rõ. **[Đã chốt]**
- Lưu **toàn bộ** kết quả backtest vĩnh viễn. **[Đã chốt]**
- Server truy cập được `fapi.binance.com`, `fstream.binance.com`, `data.binance.vision`, `s3-ap-northeast-1.amazonaws.com`.

## 4. Các hướng đã cân nhắc

| Hướng | Mô tả | Đánh đổi |
|---|---|---|
| A. Một app, backtest chạy trong thread pool | Đơn giản nhất | Backtest chiếm CPU làm trễ quét tín hiệu; job mất khi restart |
| **B. Một service, hàng đợi backtest lưu trong MongoDB, executor tách riêng** | Quét tín hiệu chạy trên executor ưu tiên; backtest do worker lấy từ hàng đợi | Phải tự viết khoá job và lease. Không thêm hạ tầng |
| C. Microservices + Kafka/RabbitMQ | Mở rộng tốt | Quá nặng cho giai đoạn này |

**Đã chọn B.** Tradebot không tự đặt lịch: job-service gọi `tick`. Backtest đi qua hàng đợi nội bộ. Rule lưu dạng **cây JSON**, không dùng chuỗi biểu thức tự do, để AI ít sai và server kiểm tra được. Cách tải nến ở §10.1.

## 5. Tổng quan kiến trúc

```
 job-service ── POST /v1/internal/pipeline/tick (15 phút, role SERVICE) ──┐
 dev-tool-web ── REST /v1/** + STOMP (role VIEWER/OPERATOR/ADMIN) ─────────┤
 agent tradebot-analyst ── REST /v1/** + X-AI-Job-Id (role AI) ───────────┤
 ai-agent-mcrs ── POST /v1/internal/ai-jobs/{id}/callback (role SERVICE) ─┤
                                                                          ▼
  ┌──────────────────────────── trade-bot-mcrs ─────────────────────────────┐
  │ Security (core-security, Permissions, AiJobGuardFilter)                 │
  │ CandleSync/Backfill/WS ──► Binance UM (REST + kho file + websocket)     │
  │ CandleStore (M15 bucket/ngày) ─► Resampler (H1/H4/D1) ─► SeriesCache    │
  │ RuleCompiler ─► Rule tree ─► Evaluator ◄──────────────────┘             │
  │ SignalScanner (executor ưu tiên)   BacktestRunner (pool riêng)          │
  │ Analysis, Report, Discussion, Chart, AiJob ──Feign──► ai-agent-mcrs      │
  └──────────────────────────────── MongoDB 7 ──────────────────────────────┘
```

**Nguyên tắc cốt lõi: quét thật và backtest dùng chung `Evaluator` và `Simulator`.** Chỉ khác nguồn dữ liệu và cách lặp qua các cây nến.

## 6. Khái niệm

| Khái niệm | Ý nghĩa |
|---|---|
| **Instrument** | Một mã trong bảng cấu hình: nguồn, phí, bước giá, bán khống, cờ `active`, trạng thái đồng bộ |
| **Candle** | Nến M15 đã đóng (OHLCV). Khung lớn hơn là dữ liệu dựng ra, không lưu |
| **Rule** | Một điều kiện. Chỉ trả lời "tại nến này điều kiện đúng không" kèm **facts**. Rule không tự phát tín hiệu |
| **Setup** | Cây rule + hướng lệnh + khung kích hoạt + SL/TP/thoát theo thời gian + danh sách mã + trạng thái. **Là thứ duy nhất phát tín hiệu và được backtest** |
| **Signal** | Một lần setup khớp trên một mã tại một cây nến kích hoạt |
| **Experiment** | Một phiên thử nghiệm cho một ý tưởng, có ngân sách số lần chạy |
| **Backtest run** | Một lần backtest một setup nháp (QUICK hoặc WALK_FORWARD) |
| **Trade** | Một lệnh giả lập trong backtest |
| **AI job** | Một lần bấm nút gọi AI; giới hạn số lời gọi, số backtest, thời gian |
| **Review / Thread / Note** | Review có bằng chứng của AI cho một run; luồng thảo luận; ghi chú của setup |

## 7. Module

| Module | File | Mục |
|---|---|---|
| Dữ liệu nến và coin (`marketdata`) | [marketdata.md](marketdata.md) | §7.1, §7.2, §7.2b, §10 |
| Rule engine (`rule`) | [rule.md](rule.md) | §7.3, §8, API-012 |
| Setup (`setup`) | [setup.md](setup.md) | §7.4, §9, API-001 |
| Quét tín hiệu (`signal`) | [signal.md](signal.md) | §7.5, §11 |
| Backtest và thử nghiệm (`backtest`) | [backtest.md](backtest.md) | §7.6–7.8, §12 |
| API cho AI và AI job (`aijob`, `analysis`, `report`) | [aijob.md](aijob.md) | §7.11–7.13, §13, API-013–017 |
| Review, thảo luận, ghi chú (`discussion`) | [discussion.md](discussion.md) | API-002–004 |
| Chart và realtime (`chart`) | [chart.md](chart.md) | API-010, API-011 |
| Xác thực và quyền | [security.md](security.md) | §7.9, §7.10, §14 |

Mã `API-0xx` là mã hợp đồng mà spec giao diện tham chiếu. Giữ nguyên khi sửa.

### 7.14 Collection đã có, giữ nguyên
`config` (module `tradingconfig`) và `trade_bot_secret` (module `secret`). Thay đổi của hai module này khi lên core 1.0.0 (config có kiểu, bỏ `/page`, status 404/409) ở `trade-bot-mcrs-migration.md` mục 2–3.

## 15. Kiểm thử

- **Test chống nhìn trước (bắt buộc):** với mỗi evaluator và một cây setup mẫu, đánh giá tại nến `i` trên toàn bộ chuỗi phải cho kết quả giống hệt khi đánh giá trên chuỗi bị cắt tại `T(i)`. Chạy với mọi `i` trên dữ liệu thật và dữ liệu ngẫu nhiên.
- **Test dựng khung:** H1/H4/D1 dựng từ M15 khớp dữ liệu chuẩn tính tay; nến thiếu M15 bị đánh dấu `incomplete`.
- Unit test cho từng evaluator với chuỗi nến dựng tay, kể cả trường hợp biên.
- **Simulator:** nến chạm cả SL lẫn TP thì ra SL; nến mở gap; thoát theo thời gian; phí và trượt giá.
- **Tính tất định:** chạy cùng một walk-forward hai lần ra kết quả giống nhau byte-for-byte.
- **Quét và backtest đồng nhất:** phát lại dữ liệu lịch sử từng nến qua luồng quét, tín hiệu phải trùng với backtest QUICK.
- **Idempotency:** gọi sync, scan và tick hai lần liên tiếp thì không sinh dữ liệu trùng; ghi lặp cùng một nến không đổi `n` và `rev`.
- **Mã HTTP của tick:** 418/429 từ Binance, hoặc hơn 20% coin lỗi, thì trả 503; vài coin lỗi lẻ thì trả 200.
- **SignalTracker:** signal của setup đã `DISABLED` vẫn được cập nhật `outcome` tới khi kết thúc.
- **Quyền:** mỗi controller có test 401/403/2xx; agent bị từ chối khi thiếu hoặc sai `X-AI-Job-Id`, khi job đã kết thúc, khi gọi ngoài `allowedEndpoints`, khi gọi duyệt setup; token `trade-bot-ai` không gọi được `/v1/internal/**`.
- **Envelope:** lỗi validate rule trả 400 với danh sách lỗi trong `data`; 404/409 theo core.
- Test adapter bằng WireMock; ArchUnit `ArchitectureRulesTest` (cô lập thư viện, hướng phụ thuộc). `mvn test` pass 100%.
- **Đồng bộ Binance** (giả lập API và kho file bằng WireMock, có sẵn zip mẫu):
  - CSV có và không có dòng tiêu đề; checksum sai; thời gian tính bằng micro giây.
  - API trả nến cuối có `closeTime` ở tương lai thì nến đó không được ghi.
  - Chạy backfill và sync hai lần liên tiếp thì DB giống hệt nhau.
  - Thiếu nến thì tải bù qua API. API cũng không có thì ghi `gapsConfirmed`, lần sau không gọi lại.
  - 429 và 418 thì toàn bộ lời gọi dừng đúng `Retry-After`.
  - Coin không có trong exchangeInfo nhưng có trong kho thì vẫn nhận được. Coin chuyển `SETTLING` thì thành `DELISTED`.
  - Một test gọi Binance thật cho 1 coin trong 1 ngày, tắt mặc định.
- **Websocket** (giả lập server websocket):
  - Message nến đang chạy chỉ ghi vào `candles_live`, không bao giờ vào `candles_m15`.
  - Message `x = true` ghi đúng vị trí trong `candles_m15`; nhận lặp lại không tạo trùng.
  - Message đến sai thứ tự (`E` cũ hơn) thì bị bỏ qua.
  - Rớt kết nối thì tự nối lại; nối lại trước mốc 24 giờ không làm mất message.
  - Bật hoặc tắt `active` thì stream tương ứng được đăng ký hoặc huỷ.
- Integration test bằng Testcontainers MongoDB 7.

## 16. Vận hành

- Log JSON có `traceId`, `runId`, `setup`, `instrument`, `aiJobId`.
- Metrics websocket: xem §10.14.
- Metrics Micrometer/Prometheus trên cổng 8081: thời gian sync và scan, weight Binance đã dùng, số lần 429/418, số coin theo `syncState.status`, tiến độ backfill, số tín hiệu, `STALE_DATA`, độ dài hàng đợi backtest, thời gian mỗi lần chạy, số lần duyệt, số AI job theo trạng thái.
- Probe startup/readiness/liveness tách riêng (rule deploy 5.2); health có kiểm tra Mongo và trạng thái worker.
- Manifest, ConfigMap, Secret `trade-bot-mcrs-secret`, pipeline theo `trade-bot-mcrs-migration.md` mục 5 và `deployment-k8s-rules.md`. Cấu hình graceful shutdown để nhả lease websocket.
- Mongo database: `${MONGODB_DB:trade-bot-mcrs}`.

```yaml
tradebot:
  binance:
    restBaseUrl: https://fapi.binance.com
    archiveBaseUrl: https://data.binance.vision
    archiveListUrl: https://s3-ap-northeast-1.amazonaws.com/data.binance.vision
    weightPerMinute: 1200
    ws:
      enabled: true
      url: wss://fstream.binance.com/market/stream
      maxStreamsPerConnection: 200
      flushInterval: 5s
      staleAfter: 15s
      reconnectBeforeHours: 23
    exchangeInfoTtl: 6h
    archive: { maxConcurrentDownloads: 4, maxConcurrentInstruments: 2 }
  sync:
    requestTimeout: 60s
    gapRepairDays: 3
    maxFailRatio: 0.2
    maxPagesPerInstrument: 10
  tick:
    requestTimeout: 90s
  scan:
    staleGrace: 3m
    requestTimeout: 30s
  backtest:
    workerSlots: 2
    runTimeout: 60m
  ai:
    agentCode: tradebot-analyst
    callbackBaseUrl: http://trade-bot-mcrs.<ns>.svc.cluster.local:8080/trade-bot-mcrs
```

## 17. Cấu trúc code

Mỗi module theo mục 2.2 của `be-code-structure-rules.md`: `api/{request,response}`, `application/{command}`, `domain/{model,type,<nhóm>}`, `infrastructure/{persistence,config}`. `domain` không import Spring/Mongo/HTTP. Chỉ `integrations/` import thư viện ngoài; module gọi qua **port** ở `domain/model` (hoặc `common/port` nếu ≥ 2 module dùng). Envelope, exception và handler lấy từ core 1.0.0.

```
com.lamld.tradebotmcrs
 ├─ common/
 │   ├─ error/        TradeBotErrorCode (enum implements ErrorCode của core-common)
 │   ├─ task/         TaskRunner (vòng đời job nền), LeaseLock (khoá lease Mongo dùng chung)
 │   ├─ config/       executor (scan, backtest, backfill, aijob), Clock, STOMP
 │   ├─ security/     Permissions (hằng role TRADE_BOT_VIEWER/OPERATOR/ADMIN/AI/SERVICE), AiJobGuardFilter
 │   └─ util/         TimeUtils, ListUtils (phần không có trong core-common)
 ├─ integrations/
 │   ├─ binance/      BinanceKlineProvider (implements MarketDataProvider), BinanceArchiveProvider,
 │   │                BinanceKlineStreamClient (implements LiveCandleStream), BinanceWeightLimiter,
 │   │                ArchiveCsvParser, BinanceProperties
 │   ├─ aiagent/      AiAgentTaskFeignClient (implements AgentTaskPort)
 │   ├─ jsonschema/   NetworkntParamSchemaValidator (implements ParamSchemaValidator)
 │   └─ thymeleaf/    ThymeleafReportRenderer (implements ReportRenderer)
 └─ modules/
     ├─ tradingconfig/, secret/   (đã có; sửa theo trade-bot-mcrs-migration.md)
     ├─ marketdata/
     │   ├─ api/            InstrumentAdminController, InstrumentController, CandleInternalController
     │   ├─ application/    InstrumentCommandService, InstrumentQueryService, CandleSyncCommandService,
     │   │                  CandleQueryService, LiveCandleCommandService, BackfillRunner
     │   ├─ domain/
     │   │   ├─ model/      Instrument, InstrumentId, Candle, CandleSlot, ExchangeInfo, SyncState, SeriesKey,
     │   │   │   │          LiveCandleStream (port)
     │   │   │   └─ exchange/  MarketDataProvider (port), CandleQuery, ExchangeSymbol
     │   │   ├─ type/       Timeframe, MarketSource, SyncStatus, ExchangeStatus, BackfillPhase, CandleOrigin
     │   │   ├─ series/     DayBucket, Resampler, SeriesCache, CandleValidator, GapDetector
     │   │   └─ sync/       SyncFailurePolicy, InstrumentSyncResult, CandleSyncResult
     │   └─ infrastructure/persistence/
     │                      InstrumentEntity/Repository, CandleDayEntity/Repository(+Impl), CandleLiveEntity/Repository
     ├─ rule/
     │   ├─ api/            RuleController, CatalogController, RulePreviewController
     │   ├─ application/    RuleCommandService, RuleQueryService, CatalogQueryService, RulePreviewQueryService
     │   ├─ domain/
     │   │   ├─ model/      Rule, RuleResult, Facts, EvalContext, MultiSeries, RuleSpec, ParamSchemaValidator (port)
     │   │   ├─ type/       RuleKind, GroupOperator, RuleStatus
     │   │   ├─ evaluator/  PivotLevelTouchEvaluator, CandleEngulfingEvaluator, CandlePinBarEvaluator,
     │   │   │              RsiThresholdEvaluator, PriceMaEvaluator, MaMaEvaluator, MaSlopeEvaluator, EvaluatorRegistry
     │   │   ├─ composite/  GroupRule, NotRule, SequenceRule
     │   │   ├─ compile/    RuleCompiler, RuleValidator, ParamPath
     │   │   └─ indicator/  AtrCalculator, RsiCalculator, MaCalculator, PivotDetector, LevelZoneDetector, IndicatorCache
     │   └─ infrastructure/persistence/   RuleEntity, RuleRepository
     ├─ setup/      api: SetupController, SetupSummaryController
     │              application: SetupCommandService, SetupQueryService, SetupApprovalCommandService
     │              domain: model (Setup, ExitPlan), type (SetupStatus, Side, StopLossType, TakeProfitType), exit (ExitPlanResolver)
     │              infrastructure/persistence: SetupEntity, AuditLogEntity + Repository
     ├─ signal/     api: PipelineInternalController, SignalInternalController, SignalController
     │              application: PipelineTickCommandService, SignalScanCommandService, SignalTrackCommandService, SignalQueryService
     │              domain: model (Signal, SignalOutcome), type (SignalStatus, OutcomeState, ScanResultStatus)
     │              infrastructure/persistence: SignalEntity, ScanCursorEntity + Repository
     ├─ backtest/   api: ExperimentController, RunController
     │              application: ExperimentCommandService, RunCommandService, RunQueryService, BacktestRunner
     │              domain: simulation (TradeSimulator, PortfolioSimulator), metrics (PerformanceCalculator, VerdictPolicy),
     │                      search (WalkForwardPlanner, RandomSearchSampler), model, type
     │              infrastructure/persistence: ExperimentEntity, BacktestRunEntity (+RepositoryImpl cho hàng đợi), BacktestTradeEntity
     ├─ analysis/   api: AnalysisController
     │              application: LossAnalysisQueryService, LeaderboardQueryService, RunComparisonQueryService
     │              domain: LossAnalysisCalculator
     ├─ report/     api: ReportController · application: ReportCommandService, ReportQueryService
     │              domain/model: ReportRenderer (port) · infrastructure/persistence: ReportEntity
     ├─ discussion/ review, thread, note (chưa thiết kế schema, xem discussion.md)
     ├─ chart/      api: ChartController · STOMP publisher cho nến live và tín hiệu
     └─ aijob/      api: AiJobController, AiJobCallbackInternalController
                    application: AiJobCommandService, AiJobQueryService, AiJobRunner, AiJobTimeoutRunner
                    domain: model (AiJob, AiJobLimits, Playbook, AgentTaskPort), type (AiJobType, AiJobStatus)
                    infrastructure/persistence: AiJobEntity, AiJobLogEntity, AiPlaybookEntity + Repository
```
- Hậu tố `Runner` cho job nền; `Calculator`/`Resolver`/`Simulator`/`Detector`/`Policy` cho logic thuần. Không `Worker`, `Helper`, `Manager`.
- `BinanceKlineProvider` dùng JDK `HttpClient` nhưng vẫn đặt ở `integrations/binance/` vì là HTTP client gọi API ngoài.
- **Lệch có lý do:** domain tính toán (indicator, evaluator, simulator) dùng `double[]` thay `BigDecimal` vì hiệu năng (khoảng 2 tỷ lượt đánh giá nến mỗi run, §12.6). `BigDecimal` chỉ dùng ở biên: response, báo cáo, kết quả lưu DB.
- `ArchitectureRulesTest` cấm import `org.thymeleaf..`, `com.networknt..`, `java.net.http..` ngoài `integrations/`.
- Code P1 đang có `common/error` và `common/api` tự viết: thay bằng core-common khi lên 1.0.0.

Thư viện: Spring Web, Spring WebSocket (STOMP), Spring Data MongoDB, springdoc-openapi, networknt json-schema-validator, Thymeleaf, Micrometer, ArchUnit, Testcontainers, WireMock. **Tự viết indicator**, không dùng ta4j. **Gọi Binance bằng JDK `HttpClient`** (§10.9).

## 18. Để người code tự quyết
- Chi tiết thuật toán gom pivot thành vùng, miễn đúng định nghĩa ở §8.4 và qua test chống nhìn trước.
- Cấu trúc nội bộ của cache và kiểu mảng dữ liệu.
- Giao diện và bố cục báo cáo HTML, miễn có đủ các phần ở §13.6.
- Tên DTO, cách chia controller.

## 19. Tóm tắt quyết định

**Chủ dự án đã chốt:** dữ liệu Binance USDT-M Futures; websocket realtime, rule engine không đọc nến đang chạy; bảng coin với cờ `active`; lịch sử từ kho file nén, phần gần đây từ API; đa khung; bộ rule gốc tối thiểu, `MA_RELATION` tách thành `PRICE_MA`, `MA_MA`, `MA_SLOPE`; ngưỡng ổn định mức vừa phải; walk-forward 24/6/6 lăn, dò ngẫu nhiên tối đa 200 bộ, chọn theo Calmar tài khoản chung; khoảng 100 mã, M15; coin trước; dựng khung lớn từ M15; tính cả theo từng mã lẫn tài khoản chung; 1 SL + 1 TP + thoát theo thời gian; lưu kết quả vĩnh viễn; một API `tick` cho job, trả 503 khi Binance chặn hoặc > 20% coin lỗi; bỏ `shard`; `lastClosedOpenTime`, `lastError` là enum; ghi `candles_m15` bằng đọc–sửa–ghi có `version`; chưa có `session`; đường dẫn `/v1` và `/v1/internal`; gọi Binance bằng JDK HttpClient; lưu tín hiệu `PENDING_ENTRY`, chưa đặt lệnh; phí taker 0.05% kèm ghi chú VIP/BNB.

**Chốt ngày 2026-12-03/04:** AI chạy qua AI job bằng nút trên giao diện (ADR-001); chỉ người duyệt setup; role theo rule Keycloak (VIEWER/OPERATOR/ADMIN/AI/SERVICE); hai client cho AI (`trade-bot-ai` cho tool của agent, giữ ở MCP server `tradebot-mcp`; `ai-agent-mcrs` cho callback); agent gọi tradebot qua MCP; API nội bộ theo rule `/v1/internal/**`; `DRAFT_RULE` và `EXPLORE_IDEA` cần ADMIN; lên thẳng core 1.0.0, ADR-002 thực hiện trong `core-client`; envelope và exception của core, lỗi validate rule nằm trong `data` của envelope 400 (sửa core-common); K8s cổng 8080/8081, không Redis.

**Người thiết kế tự quyết (cần chủ dự án rà lại):**
1. Nến M15 lưu theo bucket mỗi ngày, thay vì time-series collection.
2. Vào lệnh ở `NEXT_OPEN`; nến chạm cả SL lẫn TP thì tính SL; đang giữ lệnh mà nến mở gap qua SL hoặc TP thì khớp ở giá mở (§12.1); giá vào (open nến kế tiếp) đã vượt SL hoặc TP thì hủy lệnh (`INVALIDATED`, không tính vào backtest). **[Chốt 2026-12-07, BT-Q14]**
3. `withinBars` của `SEQUENCE` tính theo nến của khung kích hoạt.
4. Tối đa 6 tham số dò mỗi lần chạy.
5. Tài khoản chung tối đa 10 lệnh mở cùng lúc, rủi ro 1% vốn hiện tại.
6. Độ ổn định tham số chỉ để cảnh báo, không chặn duyệt.
7. Lần chạy dùng để duyệt không cũ quá 30 ngày và phải phủ đủ universe của setup.
8. Lấy lịch sử dài thì chạy nền (`BACKFILL_STARTED`). Chỉ quét nến kích hoạt mới nhất, không quét bù.
9. Ngân sách mỗi experiment: 200 lần chạy, tối đa 4 job đồng thời; toàn hệ thống 2 worker.
10. Chỉ lưu lệnh ngoài mẫu của bộ tham số được chọn; bộ ứng viên chỉ lưu chỉ số tổng hợp.
11. Mã có lịch sử ngắn chỉ tham gia các cửa sổ walk-forward có đủ dữ liệu.
12. `source = BINANCE_UM`, `_id = BINANCE_UM:<symbol>`; thông tin coin lấy từ exchangeInfo, làm mới mỗi 6 giờ.
13. Tải lịch sử từ ngày niêm yết; tắt `active` thì giữ dữ liệu; coin bị gỡ chuyển `DELISTED`.
14. Lưu thêm `qv` (quote volume), `src`, `gapsConfirmed`.
15. Giới hạn 1200 weight/phút, `limit ≤ 1000`; gặp 418 thì dừng toàn bộ lời gọi Binance.
16. Kho file: 4 file và 2 coin song song. Dữ liệu từ kho không bị API ghi đè, trừ khi `resync`.
17. Đọc thời gian dạng micro giây; dùng giá giao dịch cuối, không dùng mark price.
18. Nến khung lớn được dựng dù thiếu tối đa `floor(số M15/16)` nến trong `gapsConfirmed`: H1 = 0, H4 = 1, D1 = 6.
19. Websocket: ghi `candles_live` mỗi 5 giây, cờ `stale` sau 15 giây; ghi nến vừa đóng ngay vào `candles_m15`; nối lại trước mốc 24 giờ; một tiến trình giữ kết nối bằng khoá lease. Sync REST mỗi 15 phút giữ làm lưới an toàn.
20. Giới hạn mặc định của AI job (§13.8), `ai_job_logs` giữ 180 ngày.

## Vận hành

`GET /v1/admin/ops/overview` yêu cầu `TRADE_BOT_RUNTIME_OPERATE` (`TRADE_BOT_OPERATOR` hoặc role kế thừa quyền này). Response gồm năm khối:

- `websocket`: `connections`, `streams`, `reconnects24h`, `lagMs`, `staleInstruments`. Danh sách stale chỉ xét instrument active ở trạng thái sync `READY` hoặc `BACKFILLING` và dùng ngưỡng `staleAfter` của live stream. `reconnects24h` đếm lần reconnect trong 24 giờ gần nhất.
- `sync`: thời điểm sync gần nhất, các instrument có `lastError`, Binance weight hiện dùng/giới hạn, và số HTTP 429/418 trong 24 giờ. Bộ đếm 429/418 là rolling window trong tiến trình hiện tại và được đặt lại khi tiến trình khởi động lại.
- `backfill`: số tháng đã tải và tổng số tháng của mỗi instrument đang backfill.
- `queue`: tối đa 50 run đang chạy và 10 run thất bại gần nhất. Run đang chạy kèm `createdBy` và `byAi` (`true` khi run có AI job tạo ra).
- `aiJobs`: tối đa 50 job đang chạy và 50 job mới nhất; summary chỉ gồm ID, loại, trạng thái, thời điểm và `errorCode`.

Overview gọi query service công khai của marketdata, backtest và aijob. Nếu dependency lỗi hoặc marketdata thiếu sync state cần thiết, request trả lỗi thay vì dựng dữ liệu thay thế.

## 20. Việc ở service khác

| Service | Việc liên quan tới tradebot | Spec |
|---|---|---|
| `dev-tool-web` | Module `trade-bot`, gỡ `quant-backtest` | [../dev-tool-web/README.md](../dev-tool-web/README.md) |
| `ai-agent-mcrs` | Agent `tradebot-analyst`, API nội bộ chạy/huỷ task, callback | [../ai-agent-mcrs.md](../ai-agent-mcrs.md) |
| `ai-agent-sdk-service` | Huỷ task đang chạy; cấu hình MCP cho agent | [../ai-agent-sdk-service.md](../ai-agent-sdk-service.md) |
| `tradebot-mcp` (`services/mcp-platform`) | MCP server bọc API cho AI, giữ secret `trade-bot-ai` | [../tradebot-mcp.md](../tradebot-mcp.md) |
| `job-service` | Job `tradebot-tick`, gỡ module `quant-backtest` | [../job-service.md](../job-service.md) |
| `server-install` | Cấu hình realm dạng code (role, group, client); Secret K8s | [../server-install.md](../server-install.md) |
| core Java | Lỗi validate trong `data`; `core-client` | `docs/standards/specs/modules/java/core-common.md`, `core-client.md` |

## 21. Việc còn mở

Các phần roadmap có nhưng chưa thiết kế chi tiết. Phải viết spec trước khi code phase tương ứng:
1. Rule lọc `VOL_REGIME`, `HTF_TREND`, `SESSION_TIME` (Phase 1): tham số, facts, cách tính khớp với phân tích lệnh thua.
2. Ước lượng số tín hiệu trên toàn universe (Phase 1).
3. Bản đồ độ nhạy tham số, mốc ngẫu nhiên, đoạn giữ lại cuối cùng, đếm số phương án đã thử (Phase 2).
4. Schema review, thread, note; kiểm tra bằng chứng; giả thuyết trước mỗi lần chạy (Phase 3, [discussion.md](discussion.md)).
5. Nội dung playbook, `allowedEndpoints` và `outputSchema` của từng loại AI job (Phase 3, §7.13).
6. Code P1 đang chạy trên core-lib cũ (`0.0.41`, role chữ thường, Redis trong test E2E): chuyển sang core 1.0.0 theo `trade-bot-mcrs-migration.md`.

## Lịch sử

- r2 (2026-12-02): Keycloak thay API key; đường dẫn `/v1`, `/v1/internal`; một API `tick`; `n` idempotent, `rev`; tách `MA_RELATION`; bỏ `shard`.
- r3: theo `be-code-structure-rules.md` (module, port, `integrations/`).
- r4: port `MarketDataProvider`; đọc–sửa–ghi có `version`; mã lỗi từng coin.
- r5 (2026-12-03): gộp bộ tài liệu tradebot-docs: AI job, roadmap, giao diện, ADR.
- r6 (2026-12-04): agent gọi qua MCP `tradebot-mcp`; API nội bộ về `/v1/internal/**`; một spec cho mỗi service; lỗi theo core 1.0.0; hai client cho AI; quyền AI job theo loại; cổng 8080/8081; API giao diện chuyển từ spec FE sang các module.
