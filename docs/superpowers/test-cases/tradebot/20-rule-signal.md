# T03 — Rule engine, setup và quét tín hiệu (P1)

## Quy ước chạy

- Base URL mặc định: `http://localhost:8080/trade-bot-mcrs`; ghi đè bằng `TRADEBOT_BASE_URL`. Mọi đường dẫn bên dưới tương đối với base này (ví dụ `/v1/rules`).
- Token chỉ lấy từ biến môi trường `RS_TOKEN_VIEWER`, `RS_TOKEN_OPERATOR`, `RS_TOKEN_ADMIN`, `RS_TOKEN_AI`, `RS_TOKEN_SERVICE`. Không ghi token, mật khẩu hay secret vào file hoặc run log.
- Database riêng `trade-bot-mcrs-e2e-rulesignal` (`RS_MONGODB_DB`), Mongo thật. Service khởi động với `MONGODB_DB` bằng database này. Không chạy seed nền BTC/ETH/SOL ở database này.
- Trước khi chạy: khởi tạo biến và hàm `Send-Rs`, `Get-RsFx`, `New-RsPreview`, `Invoke-RsMongo` theo [02-test-data.md §20](02-test-data.md#20-rule-và-signal-rs-); chạy `$seedAbs`, ghi file JSON mẫu (`$rsJson`). Các case scan/tracker/tick chạy thêm `$seedRel` ngay trước nhóm của mình.
- Mỗi case ghi `Loại chạy`: `local` là black-box trên service local bằng `Send-Rs` và `mongosh`; `repo` là test JUnit/Testcontainers cần điều khiển clock, độ trễ, nhiều thread hoặc dữ liệu lớn. Trong case `repo`, request HTTP là contract để test gửi. Tên `RSxxx_...` trong mục Tự động hoá là mã scenario đề xuất, không khẳng định test đã có; test chưa có ghi **Agent phải viết trước** cùng assert.
- **Trạng thái hiện tại:** module `rule` và `setup` chưa có trong `services/trade-bot-mcrs` (mới có `marketdata`, `secret`, `signal` của tick P0, `tradingconfig`). Mọi case nhóm 20 ghi `BLOCKED` cho tới khi plan P1 Task 1–13 xong. Case phụ thuộc P3 (`AiJobGuardFilter`) ghi rõ trong case.
- Response thành công dùng envelope `{traceId,path,status,data}`; lỗi dùng `{traceId,path,status,errorCode,errorMessage}`, lỗi validate có `data.errors[] = {field, code, message, allowed?}`. Phân trang theo core 1.0.0, `page` bắt đầu từ 0.
- Cửa sổ preview mặc định của `New-RsPreview` là ngày `2026-11-02` (`from=2026-11-02T00:00:00Z`, `to=2026-11-02T23:59:59Z`), node gốc alias `x`, khung kích hoạt M15; nến được chọn theo open time, `from <= openTime <= to`; `rule` của preview `kind=RULE` là `Node {alias, rule}` nên facts có tiền tố alias gốc (`x.open`), còn preview theo `ref` và `kind=SETUP` bỏ alias gốc. Các giá trị số so với tính tay với sai số tuyệt đối `0.0001` trừ khi ghi khác.
- Đường dẫn rút gọn: `rule.md`, `setup.md`, `signal.md`, `aijob.md`, `security.md` = `docs/superpowers/specs/tradebot/trade-bot-mcrs/<file>`; `P1` = `docs/superpowers/plans/2026-12-04-tradebot-p1-rule-signal.md`; `P0` = `docs/superpowers/plans/2026-12-04-tradebot-p0-marketdata.md`.
- Thứ tự gợi ý: Catalog → Rule → Validate → Evaluator/Composite/Preview (dữ liệu tuyệt đối) → Setup/Estimate → `$seedRel` → Scan → Tracker → Signals → Tick → Security. Các case có "Điều kiện trước: sau RS-xxx" phải chạy theo thứ tự đó.

---

## 1. Catalog

### RS-001 Catalog rule-types liệt kê đủ evaluator và JSON Schema
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.4; `aijob.md` §13.1 · Plan: P1 Task 3, 4, 7
- Vai trò: `TRADE_BOT_VIEWER` (`RS_TOKEN_VIEWER`)
- Điều kiện trước: service đã khởi động.
- Bước:
  1. Chạy `Send-Rs GET /v1/catalog/rule-types $env:RS_TOKEN_VIEWER`.
     → Mong đợi: HTTP 200; `data` có đúng 10 evaluator: `PIVOT_LEVEL_TOUCH`, `CANDLE_ENGULFING`, `CANDLE_PIN_BAR`, `RSI_THRESHOLD`, `PRICE_MA`, `MA_MA`, `MA_SLOPE`, `VOL_REGIME`, `HTF_TREND`, `SESSION_TIME`; mỗi phần tử có khái niệm, JSON Schema params, danh sách facts.
  2. Đối chiếu schema của `PIVOT_LEVEL_TOUCH`.
     → Mong đợi: `lookbackBars` min 50 max 500; `pivotLeft`/`pivotRight` 2–10; `minTouches` 1–4; `zoneWidthAtr` 0.1–1.0; `touchMode` enum `WICK`,`CLOSE`; facts `level`,`zoneTop`,`zoneBottom`,`touches`,`distanceAtr`.
  3. Đối chiếu `PRICE_MA`, `MA_MA`, `VOL_REGIME`, `HTF_TREND`, `SESSION_TIME`.
     → Mong đợi: `PRICE_MA.period` 5–200, `crossMode` chỉ bắt buộc khi `mode` là `CROSS_*` (khai báo `if/then`); `MA_MA.fastPeriod` 5–100, `slowPeriod` 20–300; `VOL_REGIME.atrPeriod` 7–21 mặc định 14, `lookbackBars` 100–1000 mặc định 365, `lowPct` 10–45 (33), `highPct` 55–90 (66); `HTF_TREND.period` 20–300 mặc định 200, `maType` mặc định `EMA`, `minDistanceAtr` 0–2; `SESSION_TIME.hoursUtc` phần tử 0–23, `daysOfWeek` `MON..SUN`.
- Không được xảy ra: evaluator `MA_RELATION` cũ xuất hiện; schema không parse được bằng JSON Schema validator.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS001_catalogRuleTypes` | **Agent phải viết trước** `CatalogControllerTest#ruleTypesListTenEvaluatorsWithSchema`; assert 10 tên, khoảng min/max ở bước 2–3, schema parse được.

### RS-002 Catalog concepts chỉ liệt kê rule `ACTIVE`
- Ưu tiên: P1 · Loại: Int · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.1 · Plan: P1 Task 7
- Vai trò: `TRADE_BOT_AI` (`RS_TOKEN_AI`)
- Điều kiện trước: sau RS-012 (`RS_BEAR_ENGULFING@1` là `ACTIVE`); `RS_BEAR_PIN_BAR@1` tồn tại ở `DRAFT` (tạo bằng `Send-Rs POST /v1/rules $env:RS_TOKEN_ADMIN (Get-RsFx 'rule-bear-pin.json')`).
- Bước:
  1. Chạy `Send-Rs GET /v1/catalog/concepts $env:RS_TOKEN_AI`.
     → Mong đợi: HTTP 200; khái niệm `reversal_bearish` có evaluator `CANDLE_ENGULFING`, `CANDLE_PIN_BAR` và rule `RS_BEAR_ENGULFING@1`; khái niệm `resistance`, `support`, `level_touch`, `momentum`, `trend`, `ma_cross`, `volatility`, `session` đều có mặt.
  2. Tìm `RS_BEAR_PIN_BAR` trong toàn bộ response.
     → Mong đợi: không xuất hiện (rule còn `DRAFT`).
- Không được xảy ra: rule `DRAFT` hoặc `ARCHIVED` xuất hiện trong danh sách.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS002_conceptsListOnlyActiveRules` | **Agent phải viết trước** `CatalogControllerTest#conceptsExcludeDraftRules`.

### RS-003 Catalog exit-types trả loại SL/TP và khoảng tham số
- Ưu tiên: P1 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `setup.md` §9; `aijob.md` §13.1 · Plan: P1 Task 7, 8 (`ExitParamSpecs`)
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: không.
- Bước:
  1. Chạy `Send-Rs GET /v1/catalog/exit-types $env:RS_TOKEN_VIEWER`.
     → Mong đợi: HTTP 200; SL có `SWING` (`lookbackBars` 2–50, `bufferAtr` 0–1), `FACT` (`fact`, `bufferAtr` 0–1), `ATR` (`atrMult` 0.5–5); TP có `RR` (`ratio` 1–5), `SWING` (`lookbackBars` 10–300), `ATR` (`atrMult`); `timeExit.maxBars` 4–500; `guards` `minSlAtr`, `maxSlAtr`; entry `NEXT_OPEN`.
- Không được xảy ra: thiếu loại nào trong ba loại SL hoặc ba loại TP.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS003_catalogExitTypes`.

## 2. Rule: tạo, đọc, kích hoạt

### RS-010 Tạo rule nháp phiên bản 1
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §7.3; `aijob.md` §13.2 · Plan: P1 Task 7
- Vai trò: `TRADE_BOT_ADMIN` (`RS_TOKEN_ADMIN`)
- Điều kiện trước: collection `rules` không có `RS_BEAR_ENGULFING`.
- Bước:
  1. Chạy `Send-Rs POST /v1/rules $env:RS_TOKEN_ADMIN (Get-RsFx 'rule-bear-eng.json')`.
     → Mong đợi: HTTP 201; `data.code = "RS_BEAR_ENGULFING"`, `data.version = 1`, `data.status = "DRAFT"`, `data.origin.by = "USER"`, `data.spec` đúng như body.
  2. Chạy `Invoke-RsMongo "printjson(d.rules.findOne({_id:'RS_BEAR_ENGULFING@1'}))"`.
     → Mong đợi: một document `_id="RS_BEAR_ENGULFING@1"`, có `createdAt`, `createdBy` là user của token admin.
- Không được xảy ra: `status` khác `DRAFT`; response 200 thay 201.
- Dọn dẹp: giữ lại, các case sau dùng.
- Tự động hoá: JUnit E2E — `RS010_createRuleDraftV1` | **Agent phải viết trước** `RuleControllerTest#createReturns201Draft`.

### RS-011 Tạo lại cùng code tăng phiên bản, không ghi đè phiên bản cũ
- Ưu tiên: P0 · Loại: Reg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §7.3 ("Không sửa đè phiên bản đã có") · Plan: P1 Task 7, Global Constraints
- Vai trò: `TRADE_BOT_ADMIN`
- Điều kiện trước: sau RS-010.
- Bước:
  1. Gửi lại body với `minBodyAtr` 0.8: `$b = (Get-RsFx 'rule-bear-eng.json').Replace('"minBodyAtr": 0.5','"minBodyAtr": 0.8'); Send-Rs POST /v1/rules $env:RS_TOKEN_ADMIN $b`.
     → Mong đợi: HTTP 201; `data.version = 2`; `data.spec.params.minBodyAtr = 0.8`; `data.status = "DRAFT"`.
  2. Chạy `Send-Rs GET /v1/rules/RS_BEAR_ENGULFING/versions/1 $env:RS_TOKEN_VIEWER`.
     → Mong đợi: HTTP 200; `data.spec.params.minBodyAtr = 0.5` (không đổi).
  3. Đếm `Invoke-RsMongo "print(d.rules.countDocuments({code:'RS_BEAR_ENGULFING'}))"`.
     → Mong đợi: `2`.
- Không được xảy ra: phiên bản 1 bị sửa; hai document cùng `version`.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS011_secondCreateIncrementsVersion` | **Agent phải viết trước** `RuleCommandServiceTest#sameCodeCreatesV1ThenV2`.

### RS-012 Kích hoạt rule và kích hoạt lại
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.2 · Plan: P1 Task 7 (`activate`)
- Vai trò: `TRADE_BOT_AI` (`RS_TOKEN_AI`)
- Điều kiện trước: sau RS-011.
- Bước:
  1. Chạy `Send-Rs POST /v1/rules/RS_BEAR_ENGULFING/versions/1/activate $env:RS_TOKEN_AI`.
     → Mong đợi: HTTP 200; `data.status = "ACTIVE"`, `data.version = 1`.
  2. Ghi lại `updatedAt` của document (`Invoke-RsMongo "printjson(d.rules.findOne({_id:'RS_BEAR_ENGULFING@1'}))"`), rồi gọi lại bước 1.
     → Mong đợi: HTTP 200; `data.status = "ACTIVE"`; document không đổi nội dung `spec`, `status`.
  3. Đọc phiên bản 2.
     → Mong đợi: `RS_BEAR_ENGULFING@2` vẫn `DRAFT`.
- Không được xảy ra: lần gọi thứ hai trả 4xx; phiên bản khác bị đổi trạng thái.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS012_activateIsIdempotent` | **Agent phải viết trước** `RuleCommandServiceTest#activateTwiceReturnsSameRule`.

### RS-013 Kích hoạt rule không tồn tại
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.2 · Plan: P1 Task 7 (`RULE_NOT_FOUND` 404)
- Vai trò: `TRADE_BOT_ADMIN`
- Điều kiện trước: không có `RS_NOPE@1`; có `RS_BEAR_ENGULFING@1`, không có `@9`.
- Bước:
  1. Chạy `Send-Rs POST /v1/rules/RS_NOPE/versions/1/activate $env:RS_TOKEN_ADMIN`.
     → Mong đợi: HTTP 404; `errorCode = "RULE_NOT_FOUND"`.
  2. Chạy `Send-Rs POST /v1/rules/RS_BEAR_ENGULFING/versions/9/activate $env:RS_TOKEN_ADMIN`.
     → Mong đợi: HTTP 404; cùng `errorCode`.
- Không được xảy ra: 500; tạo document mới.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS013_activateMissingRule404`.

### RS-014 Đọc phiên bản rule không tồn tại
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.2 · Plan: P1 Task 7
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: không.
- Bước:
  1. Chạy `Send-Rs GET /v1/rules/RS_NOPE/versions/1 $env:RS_TOKEN_VIEWER`.
     → Mong đợi: HTTP 404; `errorCode = "RULE_NOT_FOUND"`.
  2. Chạy `Send-Rs GET /v1/rules/RS_BEAR_ENGULFING/versions/abc $env:RS_TOKEN_VIEWER`.
     → Mong đợi: HTTP 400 (version không phải số), không 500.
- Không được xảy ra: 500 hoặc 200 với `data = null`.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS014_getMissingRuleVersion404`.

### RS-015 Liệt kê rule theo khái niệm, trạng thái, từ khoá và phân trang
- Ưu tiên: P1 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.2 (`GET /rules?concept=&status=&q=`) · Plan: P1 Task 7
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: sau RS-002 (có `RS_BEAR_ENGULFING@1 ACTIVE`, `@2 DRAFT`, `RS_BEAR_PIN_BAR@1 DRAFT`); tạo thêm `RS_TOUCH_RES_PIVOT@1` bằng `Send-Rs POST /v1/rules $env:RS_TOKEN_ADMIN (Get-RsFx 'rule-touch-res.json')`.
- Bước:
  1. `Send-Rs GET '/v1/rules?concept=reversal_bearish&page=0&size=10' $env:RS_TOKEN_VIEWER`.
     → Mong đợi: HTTP 200; danh sách gồm 3 bản `RS_BEAR_ENGULFING@1`, `@2`, `RS_BEAR_PIN_BAR@1`; không có `RS_TOUCH_RES_PIVOT`.
  2. `Send-Rs GET '/v1/rules?concept=reversal_bearish&status=ACTIVE' $env:RS_TOKEN_VIEWER`.
     → Mong đợi: chỉ `RS_BEAR_ENGULFING@1`.
  3. `Send-Rs GET '/v1/rules?q=TOUCH' $env:RS_TOKEN_VIEWER`.
     → Mong đợi: có `RS_TOUCH_RES_PIVOT@1`; không có rule `BEAR`.
  4. `Send-Rs GET '/v1/rules?concept=reversal_bearish&page=0&size=2' $env:RS_TOKEN_VIEWER` rồi `page=1`.
     → Mong đợi: trang 0 có 2 phần tử, trang 1 có 1 phần tử; tổng số phần tử theo `PageResponse` = 3; hai trang không trùng phần tử.
- Không được xảy ra: `page=0` trả trang thứ hai; lọc `status` bị bỏ qua.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS015_listRulesFilterAndPage`.

### RS-016 Rule do AI tạo ghi `origin.by = AI` và `aiJobId`
- Ưu tiên: P1 · Loại: Int · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §7.3 (`origin`); `aijob.md` §13.2 · Plan: P1 Task 7 (`origin.by`, header `X-AI-Job-Id`)
- Vai trò: `TRADE_BOT_AI`
- Điều kiện trước: `AiJobGuardFilter` (P3) chưa bật. Khi P3 đã bật, cần một AI job `RUNNING` có id `aij_rs_e2e_1` trước; nếu không có thì ghi `BLOCKED`.
- Bước:
  1. `$b = (Get-RsFx 'rule-bear-pin.json').Replace('RS_BEAR_PIN_BAR','RS_AI_PIN'); Send-Rs POST /v1/rules $env:RS_TOKEN_AI $b @{ 'X-AI-Job-Id' = 'aij_rs_e2e_1' }`.
     → Mong đợi: HTTP 201; `data.origin.by = "AI"`; `data.origin.aiJobId = "aij_rs_e2e_1"`; `data.status = "DRAFT"`.
  2. Gửi lại với token admin, không có header, code `RS_USER_PIN`.
     → Mong đợi: `data.origin.by = "USER"`, không có `aiJobId`.
- Không được xảy ra: AI tạo rule ở trạng thái khác `DRAFT`.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS016_aiOriginRecorded`.

### RS-017 Không có API sửa hay xoá phiên bản rule
- Ưu tiên: P2 · Loại: Reg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §7.3 · Plan: P1 Task 7 (chỉ có các endpoint đã liệt kê)
- Vai trò: `TRADE_BOT_ADMIN`
- Điều kiện trước: sau RS-011.
- Bước:
  1. `Send-Rs PUT /v1/rules/RS_BEAR_ENGULFING/versions/1 $env:RS_TOKEN_ADMIN (Get-RsFx 'rule-bear-eng.json')`.
     → Mong đợi: HTTP 404 hoặc 405.
  2. `Send-Rs DELETE /v1/rules/RS_BEAR_ENGULFING/versions/1 $env:RS_TOKEN_ADMIN`.
     → Mong đợi: HTTP 404 hoặc 405; document `RS_BEAR_ENGULFING@1` vẫn còn và không đổi.
- Không được xảy ra: 2xx; document bị đổi.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS017_noUpdateOrDeleteEndpoint`.

### RS-018 Kích hoạt rule đã `ARCHIVED` bị từ chối
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.2 · Plan: P1 Task 7 và "Quyết định trong plan" (chốt 2026-12-06)
- Vai trò: `TRADE_BOT_ADMIN`
- Điều kiện trước: sau RS-015; P1 chưa có API lưu trữ nên đổi trạng thái bằng DB: `Invoke-RsMongo "d.rules.updateOne({_id:'RS_BEAR_PIN_BAR@1'},{`$set:{status:'ARCHIVED'}})"`.
- Bước:
  1. `Send-Rs POST /v1/rules/RS_BEAR_PIN_BAR/versions/1/activate $env:RS_TOKEN_ADMIN`.
     → Mong đợi: HTTP 409; `errorCode = "RULE_STATE_INVALID"`.
  2. Đọc `RS_BEAR_PIN_BAR@1` trong DB.
     → Mong đợi: `status = "ARCHIVED"` (không đổi).
- Không được xảy ra: HTTP 200; rule `ARCHIVED` trở lại `ACTIVE`.
- Dọn dẹp: đưa về `DRAFT` nếu case khác cần: `Invoke-RsMongo "d.rules.updateOne({_id:'RS_BEAR_PIN_BAR@1'},{`$set:{status:'DRAFT'}})"`.
- Tự động hoá: JUnit E2E — `RS018_activateArchived409`.

## 3. Validate và compile

### RS-020 Validate rule hợp lệ không lưu, trả warmup và facts
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.2 (`POST /rules/validate`); `rule.md` §8.5 · Plan: P1 Task 7 (`{valid, warmupBars, facts}`)
- Vai trò: `TRADE_BOT_AI`
- Điều kiện trước: không có `RS_TOUCH_VAL` trong `rules`.
- Bước:
  1. `$b = (Get-RsFx 'rule-touch-res.json').Replace('RS_TOUCH_RES_PIVOT','RS_TOUCH_VAL'); Send-Rs POST /v1/rules/validate $env:RS_TOKEN_AI $b`.
     → Mong đợi: HTTP 200; `data.valid = true`; `data.warmupBars = 66` (`lookbackBars 50 + pivotRight 2 + 14`); `data.facts` là danh sách đường dẫn đầy đủ; rule gốc `ATOMIC` không có alias nên là `level`, `zoneTop`, `zoneBottom`, `touches`, `distanceAtr`.
  2. `Invoke-RsMongo "print(d.rules.countDocuments({code:'RS_TOUCH_VAL'}))"`.
     → Mong đợi: `0`.
- Không được xảy ra: validate ghi document hoặc audit tạo rule.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS020_validateValidRule` | **Agent phải viết trước** `RuleControllerTest#validateDoesNotPersist`.

### RS-021 `warmupBars` theo công thức của từng evaluator
- Ưu tiên: P1 · Loại: Bnd · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.4 (hàm `warmupBars`) · Plan: P1 Task 3, 4
- Vai trò: `TRADE_BOT_ADMIN`
- Điều kiện trước: không.
- Bước (mỗi bước gửi `Send-Rs POST /v1/rules/validate $env:RS_TOKEN_ADMIN '{"code":"RS_WU","name":"wu","description":"wu","concepts":["trend"],"spec":<SPEC>}'`):
  1. `<SPEC>` = `{"kind":"ATOMIC","evaluator":"CANDLE_ENGULFING","params":{"direction":"BEAR","minBodyRatio":1.2,"minBodyAtr":0.5}}`.
     → Mong đợi: `data.warmupBars = 15`.
  2. `RSI_THRESHOLD` `{"period":14,"op":"GT","value":70}`.
     → Mong đợi: `42` (`period × 3`).
  3. `PRICE_MA` `{"maType":"EMA","period":20,"mode":"ABOVE"}`.
     → Mong đợi: `60`; với `maType` `SMA` → `20`.
  4. `MA_SLOPE` `{"maType":"SMA","period":5,"slopeBars":3,"direction":"UP","minSlopeAtr":0.5}`.
     → Mong đợi: `8` (`period + slopeBars`).
  5. `SESSION_TIME` `{"hoursUtc":[8]}`.
     → Mong đợi: `0`.
  6. `MA_MA` `{"maType":"SMA","fastPeriod":5,"slowPeriod":20,"mode":"FAST_ABOVE"}`; rồi `maType` `EMA`.
     → Mong đợi: `20`; với EMA `60`.
  7. `VOL_REGIME` `{"atrPeriod":14,"lookbackBars":100,"lowPct":33,"highPct":66,"regimes":["HIGH"]}`.
     → Mong đợi: `114` (`atrPeriod + lookbackBars`).
  8. `HTF_TREND` `{"maType":"SMA","period":20,"direction":"UP","minDistanceAtr":0}`; rồi `maType` `EMA`, `period` 200.
     → Mong đợi: `20` (`max(20, 15)`); với EMA200 `600`.
  9. `CANDLE_PIN_BAR` `{"direction":"BEAR","minWickBodyRatio":2,"maxBodyRangeRatio":0.3,"minRangeAtr":1}`.
     → Mong đợi: `15`.
- Không được xảy ra: warmup nhỏ hơn công thức (gây đánh giá trên `NaN`).
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS021_warmupPerEvaluator`. Công thức warmup của `MA_MA`, `VOL_REGIME`, `HTF_TREND`, `CANDLE_PIN_BAR` theo P1 "Quyết định trong plan" (chốt 2026-12-06).

### RS-030 Tham số ngoài khoảng báo đúng đường dẫn alias
- Ưu tiên: P0 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.5 (ví dụ envelope), §8.6 · Plan: P1 Task 6
- Vai trò: `TRADE_BOT_ADMIN`
- Điều kiện trước: không.
- Bước:
  1. `Send-Rs POST /v1/rules/validate $env:RS_TOKEN_ADMIN (Get-RsFx 'rule-bad-range.json')`.
     → Mong đợi: HTTP 400; `errorCode = "TRADE_BOT_RULE_VALIDATION_FAILED"`; `data.errors` có phần tử `{field:"rej.touch.lookbackBars", code:"PARAM_OUT_OF_RANGE", allowed:[50,500]}`; có `traceId`, `path = "/trade-bot-mcrs/v1/rules/validate"`.
  2. Gửi cùng body tới `POST /v1/rules`.
     → Mong đợi: HTTP 400 giống bước 1; `d.rules.countDocuments({code:'RS_BAD_RANGE'}) = 0`.
- Không được xảy ra: 500; `field` thiếu tiền tố alias; lỗi dạng text không có `data.errors`.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS030_paramOutOfRangeAliasPath` | **Agent phải viết trước** `RuleCompilerTest#outOfRangeHasAliasPath`.

### RS-031 Biên khoảng tham số `lookbackBars`
- Ưu tiên: P1 · Loại: Bnd · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.4 · Plan: P1 Task 6
- Vai trò: `TRADE_BOT_ADMIN`
- Điều kiện trước: không.
- Bước: với mỗi giá trị `v` ∈ {49, 50, 500, 501}, gửi `Send-Rs POST /v1/rules/validate $env:RS_TOKEN_ADMIN ((Get-RsFx 'rule-touch-res.json').Replace('"lookbackBars": 50','"lookbackBars": ' + v))`.
  1. `v = 50` và `v = 500`.
     → Mong đợi: HTTP 200, `valid = true`; với 500 `warmupBars = 516`.
  2. `v = 49` và `v = 501`.
     → Mong đợi: HTTP 400; `code = "PARAM_OUT_OF_RANGE"`, `allowed = [50,500]`; `field` kết thúc bằng `lookbackBars`.
- Không được xảy ra: chấp nhận 49 hoặc 501; từ chối 50 hoặc 500.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS031_lookbackBoundaries`.

### RS-032 Giá trị enum sai trả `PARAM_INVALID` kèm danh sách cho phép
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.5 bước 1 · Plan: P1 Task 6 (`allowed` = danh sách)
- Vai trò: `TRADE_BOT_ADMIN`
- Điều kiện trước: không.
- Bước:
  1. `Send-Rs POST /v1/rules/validate $env:RS_TOKEN_ADMIN ((Get-RsFx 'rule-touch-res.json').Replace('"WICK"','"BODY"'))`.
     → Mong đợi: HTTP 400; phần tử lỗi `code = "PARAM_INVALID"`, `field` kết thúc bằng `touchMode`, `allowed = ["WICK","CLOSE"]`.
- Không được xảy ra: chuỗi `BODY` được lưu hoặc trả 500.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS032_enumInvalid`.

### RS-033 `MA_MA` với `slowPeriod` không lớn hơn `fastPeriod`
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.4 (`slowPeriod` phải > `fastPeriod`) · Plan: P1 Task 6
- Vai trò: `TRADE_BOT_ADMIN`
- Điều kiện trước: không.
- Bước:
  1. Validate spec `{"kind":"ATOMIC","evaluator":"MA_MA","params":{"maType":"SMA","fastPeriod":30,"slowPeriod":25,"mode":"FAST_ABOVE"}}` (bọc như RS-021).
     → Mong đợi: HTTP 400; `code = "PARAM_INVALID"`; `field` trỏ tới `slowPeriod`.
  2. Validate `fastPeriod 30`, `slowPeriod 30`.
     → Mong đợi: HTTP 400 `PARAM_INVALID` (bằng nhau cũng sai).
  3. Validate `fastPeriod 30`, `slowPeriod 31`.
     → Mong đợi: HTTP 200.
- Không được xảy ra: chấp nhận `slow <= fast` vì mỗi giá trị riêng lẻ nằm trong khoảng.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS033_maMaSlowMustExceedFast`.

### RS-034 `crossMode` bắt buộc chỉ khi `mode` là `CROSS_*`
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.4 (`if/then` trong JSON Schema) · Plan: P1 Task 3
- Vai trò: `TRADE_BOT_ADMIN`
- Điều kiện trước: không.
- Bước:
  1. Validate `PRICE_MA` `{"maType":"SMA","period":20,"mode":"CROSS_ABOVE"}` (thiếu `crossMode`).
     → Mong đợi: HTTP 400; `code = "PARAM_INVALID"`; `field` kết thúc bằng `crossMode`; `allowed = ["CLOSE","CANDLE"]` nếu trả.
  2. Validate `{"maType":"SMA","period":20,"mode":"ABOVE"}`.
     → Mong đợi: HTTP 200.
- Không được xảy ra: bước 1 được chấp nhận rồi dùng giá trị ngầm định.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS034_crossModeRequiredOnlyForCross`.

### RS-035 Alias trùng trong cây
- Ưu tiên: P0 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §7.3 ("alias duy nhất"), §8.5 bước 2 · Plan: P1 Task 6
- Vai trò: `TRADE_BOT_ADMIN`
- Điều kiện trước: không.
- Bước:
  1. Validate spec `{"kind":"GROUP","operator":"AND","children":[{"alias":"x","rule":{"kind":"ATOMIC","evaluator":"SESSION_TIME","params":{"hoursUtc":[8]}}},{"alias":"x","rule":{"kind":"ATOMIC","evaluator":"SESSION_TIME","params":{"hoursUtc":[9]}}}]}`.
     → Mong đợi: HTTP 400; `code = "ALIAS_DUPLICATE"`; `field = "x"`.
  2. Đổi alias thứ hai thành `y`.
     → Mong đợi: HTTP 200.
- Không được xảy ra: facts của hai node ghi đè nhau mà không báo lỗi.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS035_aliasDuplicate`.

### RS-036 `REF` tới rule không tồn tại
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §7.3 (`REF`), §8.5 · Plan: P1 Task 6
- Vai trò: `TRADE_BOT_ADMIN`
- Điều kiện trước: không có `RS_NOT_EXIST@1`.
- Bước:
  1. Validate spec `{"kind":"GROUP","operator":"AND","children":[{"alias":"r","rule":{"kind":"REF","ref":"RS_NOT_EXIST","version":1}}]}`.
     → Mong đợi: HTTP 400; `code = "REF_NOT_FOUND"`; `field = "r"`.
  2. Gửi cùng spec tới `POST /v1/rules` code `RS_REF_BAD`.
     → Mong đợi: HTTP 400; không có document `RS_REF_BAD`.
- Không được xảy ra: 404 thay 400; 500.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS036_refNotFound`.

### RS-037 Vòng tham chiếu `REF`
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.3 (kiểm vòng lúc compile), §8.5 bước 3 · Plan: P1 Task 6
- Vai trò: `TRADE_BOT_ADMIN`
- Điều kiện trước: seed `RS-R-CYCLE` (`RS_CYC_A@1` → `RS_CYC_B@1` → `RS_CYC_A@1`) theo 02-test-data §20.
- Bước:
  1. Validate spec `{"kind":"GROUP","operator":"AND","children":[{"alias":"c","rule":{"kind":"REF","ref":"RS_CYC_A","version":1}}]}`.
     → Mong đợi: HTTP 400 trong ≤ 2 giây; `code = "REF_CYCLE"`; `field` bắt đầu bằng `c`.
- Không được xảy ra: `StackOverflowError`, 500 hoặc request treo.
- Dọn dẹp: `Invoke-RsMongo "d.rules.deleteMany({code:{`$in:['RS_CYC_A','RS_CYC_B']}})"`.
- Tự động hoá: JUnit E2E — `RS037_refCycle` | **Agent phải viết trước** `RuleCompilerTest#refCycleAtoBtoA`.

### RS-038 Nhiều lỗi trả cùng lúc
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.5 · Plan: P1 Task 6 ("thu đủ mọi lỗi rồi mới ném")
- Vai trò: `TRADE_BOT_ADMIN`
- Điều kiện trước: không.
- Bước:
  1. `Send-Rs POST /v1/rules/validate $env:RS_TOKEN_ADMIN (Get-RsFx 'rule-bad-multi.json')`.
     → Mong đợi: HTTP 400; `data.errors` có ít nhất 3 phần tử: `{field:"rej.touch.lookbackBars", code:"PARAM_OUT_OF_RANGE"}`, `{code:"PARAM_INVALID"}` cho `slowPeriod` của node `x` đầu, `{field:"x", code:"ALIAS_DUPLICATE"}`.
- Không được xảy ra: chỉ trả lỗi đầu tiên.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS038_multipleErrorsAtOnce`.

### RS-039 Override `REF` ngoài khoảng báo theo đường dẫn alias
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.6 ("Với node REF, giá trị dò được ghi vào `paramOverrides`") · Plan: P1 Task 6 (`REF` áp `paramOverrides`)
- Vai trò: `TRADE_BOT_ADMIN`
- Điều kiện trước: sau RS-015 (`RS_TOUCH_RES_PIVOT@1` tồn tại).
- Bước:
  1. Validate spec `{"kind":"GROUP","operator":"AND","children":[{"alias":"rej","rule":{"kind":"SEQUENCE","steps":[{"alias":"touch","rule":{"kind":"REF","ref":"RS_TOUCH_RES_PIVOT","version":1,"paramOverrides":{"lookbackBars":600}}}]}}]}`.
     → Mong đợi: HTTP 400; `{field:"rej.touch.lookbackBars", code:"PARAM_OUT_OF_RANGE", allowed:[50,500]}`.
  2. Đổi override thành `150`.
     → Mong đợi: HTTP 200; `warmupBars = 166`.
- Không được xảy ra: override bị bỏ qua (warmup vẫn 66).
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS039_refOverrideOutOfRange`.

### RS-040 Node có khung nhỏ hơn khung kích hoạt của setup
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.5 bước 4 · Plan: P1 Task 6, 8
- Vai trò: `TRADE_BOT_ADMIN`
- Điều kiện trước: seed tuyệt đối đã chạy.
- Bước:
  1. `$s = Get-RsFx 'setup-noshort.json' | ConvertFrom-Json; $s.code='RS_TF_BAD'; $s.side='BUY'; $s.triggerTimeframe='H1'; $s.rule.children[0].rule | Add-Member -NotePropertyName timeframe -NotePropertyValue 'M15'; Send-Rs POST /v1/setups/validate $env:RS_TOKEN_ADMIN ($s | ConvertTo-Json -Depth 20)`.
     → Mong đợi: HTTP 400; phần tử lỗi `code = "TIMEFRAME_BELOW_TRIGGER"`, `field = "eng"`; `errorCode = "TRADE_BOT_SETUP_VALIDATION_FAILED"`.
  2. Đổi `timeframe` của node thành `H4`.
     → Mong đợi: HTTP 200.
- Không được xảy ra: node M15 bị nâng ngầm lên H1.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS040_timeframeBelowTrigger`.

### RS-041 SL tham chiếu fact không tồn tại
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.5 bước 5; `setup.md` §9 (`FACT`) · Plan: P1 Task 6
- Vai trò: `TRADE_BOT_ADMIN`
- Điều kiện trước: sau RS-012.
- Bước:
  1. `$s = Get-RsFx 'setup-sell-eng.json' | ConvertFrom-Json; $s.code='RS_FACT_BAD'; $s.stopLoss.fact='rej.touch.zoneTop'; Send-Rs POST /v1/setups/validate $env:RS_TOKEN_ADMIN ($s | ConvertTo-Json -Depth 20)`.
     → Mong đợi: HTTP 400; `code = "FACT_UNKNOWN"`; `field = "sl.fact"`; `errorCode = "TRADE_BOT_SETUP_VALIDATION_FAILED"`.
  2. Đặt lại `fact = 'eng.high'`.
     → Mong đợi: HTTP 200.
- Không được xảy ra: setup lưu được rồi lỗi lúc scan.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS041_factUnknown`.

### RS-042 Setup SELL với coin không cho bán khống
- Ưu tiên: P0 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.5 bước 6 · Plan: P1 Task 8 Step 2
- Vai trò: `TRADE_BOT_ADMIN`
- Điều kiện trước: `RS-I-NOSHORT` (`allowShort=false`).
- Bước:
  1. `Send-Rs POST /v1/setups $env:RS_TOKEN_ADMIN (Get-RsFx 'setup-noshort.json')`.
     → Mong đợi: HTTP 400; `errorCode = "TRADE_BOT_SETUP_VALIDATION_FAILED"`; `code = "SHORT_NOT_ALLOWED"`; phần tử lỗi nêu `BINANCE_UM:RSNSHUSDT`.
  2. Gửi lại với `side = BUY`.
     → Mong đợi: HTTP 201.
  3. `Invoke-RsMongo "print(d.setups.countDocuments({code:'RS_NOSHORT', side:'SELL'}))"`.
     → Mong đợi: `0`.
- Không được xảy ra: setup SELL được lưu.
- Dọn dẹp: `Invoke-RsMongo "d.setups.deleteMany({code:'RS_NOSHORT'})"`.
- Tự động hoá: JUnit E2E — `RS042_shortNotAllowed` | **Agent phải viết trước** `SetupControllerTest#sellWithNoShortInstrument400`.

### RS-043 Warmup vượt lượng dữ liệu hiện có
- Ưu tiên: P1 · Loại: Bnd · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.5 bước 7 · Plan: P1 Task 6 (`availableBars`)
- Vai trò: `TRADE_BOT_ADMIN`
- Điều kiện trước: `RS-I-SHORTHIST` chỉ có 96 nến.
- Bước:
  1. Tạo body: `$s = Get-RsFx 'setup-noshort.json' | ConvertFrom-Json; $s.code='RS_WU_BAD'; $s.side='BUY'; $s.universe.instruments=@('BINANCE_UM:RSSHHUSDT'); $s.rule.children[0].rule = (('{"kind":"ATOMIC","evaluator":"PIVOT_LEVEL_TOUCH","params":{"levelType":"SUPPORT","pivotLeft":2,"pivotRight":2,"lookbackBars":100,"minTouches":2,"zoneWidthAtr":0.5,"touchMode":"WICK"}}') | ConvertFrom-Json); Send-Rs POST /v1/setups/validate $env:RS_TOKEN_ADMIN ($s | ConvertTo-Json -Depth 20)`.
     → Mong đợi: HTTP 400; `errorCode = "TRADE_BOT_SETUP_VALIDATION_FAILED"`; `code = "WARMUP_EXCEEDS_DATA"` (warmup 116 > 96 nến).
  2. Đổi `lookbackBars` thành 50 (warmup 66).
     → Mong đợi: HTTP 200.
- Không được xảy ra: setup hợp lệ nhưng scan luôn trả `NO_SIGNAL` vì thiếu dữ liệu.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS043_warmupExceedsData`.

### RS-044 Quá 6 tham số dò
- Ưu tiên: P2 · Loại: Bnd · Chạy với: không cần service
- Loại chạy: repo
- Spec: `rule.md` §8.6 ("Tối đa 6 tham số dò") · Plan: P1 Task 6 (`validateSearchSpace`)
- Vai trò: không áp dụng
- Điều kiện trước: P1 chưa có endpoint nhận `searchSpace` (experiment thuộc P2).
- Bước:
  1. Gọi `ParamPath.validateSearchSpace` với 7 đường dẫn hợp lệ (`eng.minBodyRatio`, `eng.minBodyAtr`, `sl.bufferAtr`, `tp.ratio`, `exit.maxBars`, `trend.period`, `trend.minDistanceAtr`).
     → Mong đợi: một lỗi `SEARCH_PARAMS_EXCEEDED`.
  2. Gọi với 6 đường dẫn; một khoảng `tp.ratio {min:0.5,max:3}`.
     → Mong đợi: không có `SEARCH_PARAMS_EXCEEDED`; có `PARAM_OUT_OF_RANGE` cho `tp.ratio`, `allowed [1,5]`.
- Không được xảy ra: chấp nhận 7 tham số.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit — `ParamPathTest#sevenSearchParamsRejected` | **Agent phải viết trước**. Phủ qua API ở nhóm 30 khi có experiment.

### RS-045 Body sai cú pháp hoặc evaluator lạ
- Ưu tiên: P2 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.5 (envelope core 1.0.0) · Plan: P1 Task 6, 7
- Vai trò: `TRADE_BOT_ADMIN`
- Điều kiện trước: không.
- Bước:
  1. `Send-Rs POST /v1/rules/validate $env:RS_TOKEN_ADMIN '{"code":"RS_X","spec":{'`.
     → Mong đợi: HTTP 400 theo envelope lỗi của core; không 500.
  2. Validate spec `{"kind":"ATOMIC","evaluator":"MAGIC","params":{}}`.
     → Mong đợi: HTTP 400; `errorCode = "TRADE_BOT_RULE_VALIDATION_FAILED"`; `data.errors[0] = {field:"evaluator", code:"PARAM_INVALID", allowed:[<10 tên evaluator>]}` (node có alias thì `field = "<alias>.evaluator"`).
  3. Validate spec `{"kind":"LOOP"}`.
     → Mong đợi: HTTP 400; không 500.
- Không được xảy ra: stacktrace trong `errorMessage`.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS045_malformedSpec400`.

## 4. Evaluator và filter (qua preview, dữ liệu cố định)

Các case dùng `New-RsPreview <instrument> '<node ATOMIC>'` với token `RS_TOKEN_VIEWER` và gửi `Send-Rs POST /v1/rules/preview $env:RS_TOKEN_VIEWER (...)`. "Khớp tại T" nghĩa là `data.matches[].barTime` chứa `T` (open time nến M15, UTC). Facts mang tiền tố alias `x.`.

### RS-050 `CANDLE_ENGULFING` BEAR khớp tại nến nhấn chìm
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.4 · Plan: P1 Task 3
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: `RS-I-ENG`.
- Bước:
  1. Preview `BINANCE_UM:RSENGUSDT` với `{"kind":"ATOMIC","evaluator":"CANDLE_ENGULFING","timeframe":"M15","params":{"direction":"BEAR","minBodyRatio":1.2,"minBodyAtr":0.5}}`.
     → Mong đợi: HTTP 200; `data.triggerTimeframe = "M15"`; `data.barsScanned = 96`; đúng 1 match tại `2026-11-02T15:15:00Z` với `x.open = 101`, `x.high = 101.5`, `x.low = 99`, `x.close = 99.5`, `x.bodyAtr = 0.749045` (thân 1.5 / ATR 2.002551; ATR: nến 15:00 TR 1.5 → 1.964286, nến 15:15 TR 2.5 → 2.002551). Tỷ lệ thân 1.5 / 0.8 = 1.875 ≥ 1.2.
- Không được xảy ra: khớp ở nến 15:00 (nến tăng) hoặc ở nến phẳng (thân 0).
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS050_engulfingBearMatch` | **Agent phải viết trước** evaluator test trên cùng chuỗi.

### RS-051 `CANDLE_ENGULFING` không khớp khi thân nhỏ hơn ngưỡng ATR
- Ưu tiên: P1 · Loại: Bnd · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.4 · Plan: P1 Task 3
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: `RS-I-ENG`, `RS-I-FLAT`.
- Bước:
  1. Như RS-050 nhưng `minBodyAtr = 1.0`.
     → Mong đợi: HTTP 200; `data.matches = []` (0.749 < 1.0).
  2. Như RS-050 nhưng `direction = BULL`.
     → Mong đợi: `data.matches = []`.
  3. Như RS-050 trên `BINANCE_UM:RSFLATUSDT`.
     → Mong đợi: `data.matches = []`.
- Không được xảy ra: chia cho thân nến trước bằng 0 làm khớp sai hoặc 500.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS051_engulfingNoMatch`.

### RS-052 `CANDLE_PIN_BAR` BEAR khớp tại nến bóng trên dài
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.4 · Plan: P1 Task 3
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: `RS-I-PIN`.
- Bước:
  1. Preview `BINANCE_UM:RSPINUSDT` với `{"kind":"ATOMIC","evaluator":"CANDLE_PIN_BAR","timeframe":"M15","params":{"direction":"BEAR","minWickBodyRatio":2.0,"maxBodyRangeRatio":0.3,"minRangeAtr":2.0}}`.
     → Mong đợi: đúng 1 match tại `2026-11-02T10:00:00Z`; `x.open = 100`, `x.high = 104`, `x.low = 99.2`, `x.close = 99.5`; `x.wickRatio = 8` (bóng trên 4 / thân 0.5; bóng dưới 0.3 < bóng trên). Tính tay: TR 4.8, ATR = (2×13 + 4.8)/14 = 2.2, biên độ/ATR = 2.1818; thân/biên độ = 0.1042.
- Không được xảy ra: khớp ở nến phẳng.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS052_pinBarBearMatch`.

### RS-053 `CANDLE_PIN_BAR` không khớp ở biên ngưỡng
- Ưu tiên: P1 · Loại: Bnd · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.4 · Plan: P1 Task 3
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: `RS-I-PIN`.
- Bước:
  1. Như RS-052 với `minRangeAtr = 2.5`.
     → Mong đợi: `data.matches = []` (2.1818 < 2.5).
  2. Như RS-052 với `maxBodyRangeRatio = 0.1`.
     → Mong đợi: `data.matches = []` (0.1042 > 0.1).
  3. Như RS-052 với `minWickBodyRatio = 5`.
     → Mong đợi: 1 match (8 ≥ 5).
- Không được xảy ra: bước 3 không khớp.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS053_pinBarThresholds`.

### RS-054 `RSI_THRESHOLD` cắt lên 70 và 75
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.4 · Plan: P1 Task 1 (RSI Wilder), 3
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: `RS-I-RSI`. Tính tay: chuỗi xen kẽ ±1 hội tụ về `avgGain + avgLoss = 1`; sau nến giảm `avgLoss = 14/27`; sau k nến tăng liên tiếp `RSI = 100·(1 − (14/27)·(13/14)^k)`: k7 = 69.13 (14:45), k8 = 71.34 (15:00), k9 = 73.39 (15:15), k10 = 75.29 (15:30); nến phẳng sau đó giữ 75.29.
- Bước:
  1. Preview `BINANCE_UM:RSRSIUSDT` với `{"kind":"ATOMIC","evaluator":"RSI_THRESHOLD","timeframe":"M15","params":{"period":14,"op":"CROSS_ABOVE","value":70}}`.
     → Mong đợi: đúng 1 match tại `2026-11-02T15:00:00Z`; `x.rsi = 71.34` (sai số 0.05).
  2. Đổi `value = 75`.
     → Mong đợi: đúng 1 match tại `2026-11-02T15:30:00Z`; `x.rsi = 75.29` (sai số 0.05).
- Không được xảy ra: match ở đoạn xen kẽ (RSI 48.15–51.85).
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS054_rsiCrossAbove`.

### RS-055 `RSI_THRESHOLD` GT và LT
- Ưu tiên: P1 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.4 · Plan: P1 Task 3, 9 (`STATE`)
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: `RS-I-RSI`.
- Bước:
  1. `op = GT`, `value = 70`.
     → Mong đợi: 36 match liên tiếp từ `15:00` tới `23:45`; node `x` trong `data.nodes` có `kind = "STATE"`.
  2. `op = LT`, `value = 30`.
     → Mong đợi: `data.matches = []`.
- Không được xảy ra: chuỗi phẳng cuối ngày làm RSI về 50 hoặc `NaN`.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS055_rsiGtLt`.

### RS-056 `PIVOT_LEVEL_TOUCH` khớp sau khi pivot đủ xác nhận
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.4 (quy tắc chống nhìn trước của pivot, cách xác định vùng) · Plan: P1 Task 1, 3
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: `RS-I-PIVOT`. Pivot high: A 05:00 (105.0), B 10:00 (105.4) xác nhận từ 10:30 (`p + pivotRight`), C 15:00 (105.2). Nền có đỉnh giảm dần nên không có pivot khác.
- Bước:
  1. Preview `BINANCE_UM:RSPIVUSDT` với `{"kind":"ATOMIC","evaluator":"PIVOT_LEVEL_TOUCH","timeframe":"M15","params":{"levelType":"RESISTANCE","pivotLeft":2,"pivotRight":2,"lookbackBars":50,"minTouches":2,"zoneWidthAtr":0.5,"touchMode":"WICK"}}`.
     → Mong đợi: đúng 1 match tại `2026-11-02T15:00:00Z`; `x.touches = 2`; `x.zoneBottom = 105.0`; `x.zoneTop = 105.4`; `x.level = 105.2`; `x.distanceAtr = 0.401204` (`(105.2 − 104.2) / ATR 2.492495`). Hai pivot cách nhau 0.4 ≤ `0.5 × 2.492495` nên cùng vùng.
  2. Kiểm tra nến `10:15` (`h=105.1`, `c=104.9`).
     → Mong đợi: **không** có match tại `2026-11-02T10:15:00Z` (lúc đó B chưa đủ 2 nến phải, vùng chỉ có 1 pivot).
  3. Đọc `data.overlays.pivots`.
     → Mong đợi: có `{time:"2026-11-02T05:00:00Z", price:105}`, `{time:"2026-11-02T10:00:00Z", price:105.4}`, `{time:"2026-11-02T15:00:00Z", price:105.2}`; không có pivot tại 10:15.
- Không được xảy ra: match tại 10:00 hoặc 10:15 (dấu hiệu nhìn trước).
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS056_pivotTouchAfterConfirmation`.

### RS-057 `PIVOT_LEVEL_TOUCH` không khớp khi thiếu số lần chạm
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.4 · Plan: P1 Task 3
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: `RS-I-PIVOT`.
- Bước:
  1. Như RS-056 với `minTouches = 3`.
     → Mong đợi: `data.matches = []` (tại 15:00 mới có 2 pivot đã xác nhận).
  2. Như RS-056 với `levelType = SUPPORT`.
     → Mong đợi: `data.matches = []`.
  3. Như RS-056 với `touchMode = CLOSE`.
     → Mong đợi: `data.matches = []` (close 104.2 nằm dưới vùng).
- Không được xảy ra: nến C tự tính là chạm vào chính pivot của nó.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS057_pivotTouchNoMatch`.

### RS-058 `PRICE_MA` cắt lên kiểu CLOSE và CANDLE
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.4 (định nghĩa "cắt" của `PRICE_MA`) · Plan: P1 Task 3
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: `RS-I-PMA`, `RS-I-PMG`. Tính tay: SMA5 tại nến mẫu = (4×100 + 102.5)/5 = 100.5; nến trước close 100 = MA 100.
- Bước:
  1. Preview `BINANCE_UM:RSPMAUSDT` với `{"kind":"ATOMIC","evaluator":"PRICE_MA","timeframe":"M15","params":{"maType":"SMA","period":5,"mode":"CROSS_ABOVE","crossMode":"CLOSE","minDistanceAtr":0}}`.
     → Mong đợi: đúng 1 match tại `10:00`; `x.ma = 100.5`; `x.distanceAtr = 0.949153` (2.0 / ATR 2.107143).
  2. Như bước 1 với `crossMode = CANDLE`.
     → Mong đợi: đúng 1 match tại `10:00` (open 100 < 100.5 < close 102.5).
  3. Preview `BINANCE_UM:RSPMGUSDT` với `crossMode = CLOSE`.
     → Mong đợi: đúng 1 match tại `15:00`; `x.distanceAtr = 0.965517`.
  4. Preview `BINANCE_UM:RSPMGUSDT` với `crossMode = CANDLE`.
     → Mong đợi: `data.matches = []` (open 101 đã nằm trên MA 100.5).
- Không được xảy ra: bước 4 có match.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS058_priceMaCrossModes`.

### RS-059 `PRICE_MA` với `minDistanceAtr` và chế độ ABOVE
- Ưu tiên: P1 · Loại: Bnd · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.4 (`minDistanceAtr`) · Plan: P1 Task 3
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: `RS-I-PMA`.
- Bước:
  1. Như RS-058 bước 1 với `minDistanceAtr = 0.9`.
     → Mong đợi: 1 match tại `10:00`.
  2. Với `minDistanceAtr = 1.0`.
     → Mong đợi: `data.matches = []`.
  3. `mode = ABOVE` (không gửi `crossMode`), `minDistanceAtr = 0`.
     → Mong đợi: đúng 1 match tại `10:00` (nến phẳng close 100 không lớn hơn MA).
- Không được xảy ra: so sánh không nghiêm ngặt làm nến phẳng khớp ABOVE.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS059_priceMaDistance`.

### RS-060 `MA_MA` cắt lên, nằm trên, cắt xuống
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.4 · Plan: P1 Task 3
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: `RS-I-MAMA`. Tính tay tại 10:00: SMA5 = 100.2, SMA20 = 100.05, ATR = 2.
- Bước:
  1. Preview `BINANCE_UM:RSMAMAUSDT` với `{"kind":"ATOMIC","evaluator":"MA_MA","timeframe":"M15","params":{"maType":"SMA","fastPeriod":5,"slowPeriod":20,"mode":"FAST_CROSS_ABOVE"}}`.
     → Mong đợi: đúng 1 match tại `10:00`; `x.maFast = 100.2`, `x.maSlow = 100.05`, `x.gapAtr = 0.075`.
  2. `mode = FAST_ABOVE`.
     → Mong đợi: 5 match liên tiếp `10:00`–`11:00`.
  3. `mode = FAST_CROSS_BELOW`.
     → Mong đợi: đúng 1 match tại `11:15` (nến 101 rời cửa sổ 5, SMA5 = 100 < SMA20 = 100.05).
- Không được xảy ra: match trước 10:00 (hai MA bằng nhau).
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS060_maMaModes`.

### RS-061 `MA_MA` không khớp trên chuỗi phẳng
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.4 · Plan: P1 Task 3
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: `RS-I-FLAT`.
- Bước:
  1. Như RS-060 bước 1 trên `BINANCE_UM:RSFLATUSDT`, lần lượt 4 `mode`.
     → Mong đợi: mọi lần `data.matches = []`.
- Không được xảy ra: MA bằng nhau bị coi là "trên".
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS061_maMaFlatNoMatch`.

### RS-062 `MA_SLOPE` UP và DOWN
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.4 · Plan: P1 Task 3
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: `RS-I-RAMP`. Tính tay (ATR = 2 suốt chuỗi; `slopeAtr = (ma[i] − ma[i−3]) / ATR` theo P1 "Quyết định trong plan"): k3 (10:30) SMA5 = 101.2, slopeAtr 0.6; k2 (10:15) 0.3; từ k15 (13:30) 0.3.
- Bước:
  1. Preview `BINANCE_UM:RSRAMPUSDT` với `{"kind":"ATOMIC","evaluator":"MA_SLOPE","timeframe":"M15","params":{"maType":"SMA","period":5,"slopeBars":3,"direction":"UP","minSlopeAtr":0.5}}`.
     → Mong đợi: 12 match liên tiếp `10:30`–`13:15`; match đầu `x.ma = 101.2`, `x.slopeAtr = 0.6`.
  2. `direction = DOWN`.
     → Mong đợi: `data.matches = []`.
- Không được xảy ra: match tại 10:15 hoặc 13:30.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS062_maSlope`.

### RS-063 Filter `HTF_TREND`
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: P1 "Quyết định trong plan" (`HTF_TREND`: UP khi `close > ma + minDistanceAtr×ATR`) · Plan: P1 Task 4
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: `RS-I-RAMP`. Tính tay: 11:00 close 105, SMA20 = 100.75, khoảng cách 4.25 = 2.125 ATR; 10:45 khoảng cách 3.5 = 1.75 ATR; 13:45 khoảng cách 4.25; 14:00 khoảng cách 3.75.
- Bước:
  1. Preview `BINANCE_UM:RSRAMPUSDT` với `{"kind":"ATOMIC","evaluator":"HTF_TREND","timeframe":"M15","params":{"maType":"SMA","period":20,"direction":"UP","minDistanceAtr":2.0}}`.
     → Mong đợi: 12 match liên tiếp `11:00`–`13:45`; match đầu `x.ma = 100.75`, `x.distanceAtr = 2.125`, `x.trend = "UP"`.
  2. `direction = DOWN`, `minDistanceAtr = 0`.
     → Mong đợi: `data.matches = []`.
  3. Validate `period = 10`.
     → Mong đợi: HTTP 400 `PARAM_OUT_OF_RANGE`, `allowed [20,300]`.
- Không được xảy ra: match tại 10:45.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS063_htfTrendFilter`.

### RS-064 Filter `VOL_REGIME`
- Ưu tiên: P1 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: P1 "Quyết định trong plan" (`VOL_REGIME`) · Plan: P1 Task 4
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: `RS-I-VOL` (biên độ tăng đều nên `ATR/close` tăng nghiêm ngặt; giá trị hiện tại luôn là lớn nhất trong `lookbackBars`).
- Bước:
  1. Preview `BINANCE_UM:RSVOLUSDT` với `{"kind":"ATOMIC","evaluator":"VOL_REGIME","timeframe":"M15","params":{"atrPeriod":14,"lookbackBars":100,"lowPct":33,"highPct":66,"regimes":["HIGH"]}}`.
     → Mong đợi: 78 match liên tiếp `04:30`–`23:45` (warmup 114 nến tính từ `2026-11-01T00:00Z`); tại `15:00` `x.regime = "HIGH"`, `x.percentile = 100`, `x.atrPct = 2.430002` (ATR Wilder 2.430002 / close 100 × 100).
  1b. `regimes = ["MID"]`.
     → Mong đợi: `data.matches = []` (phân vị luôn 100).
  2. `regimes = ["LOW"]`.
     → Mong đợi: `data.matches = []`.
  3. Validate `regimes = []`.
     → Mong đợi: HTTP 400 `PARAM_INVALID` (ít nhất 1 phần tử).
- Không được xảy ra: phân vị tính cả nến tương lai.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS064_volRegimeFilter` | **Agent phải viết trước** `VolRegimeEvaluatorTest#sameAsMarketContextCalculatorDefaults`.

### RS-065 Filter `SESSION_TIME`
- Ưu tiên: P1 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: P1 "Quyết định trong plan" (`SESSION_TIME`, xét theo open time nến kích hoạt, `warmupBars = 0`) · Plan: P1 Task 4
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: `RS-I-FLAT`; `2026-11-02` là Thứ hai, `2026-11-01` là Chủ nhật.
- Bước:
  1. Preview `BINANCE_UM:RSFLATUSDT` với `{"kind":"ATOMIC","evaluator":"SESSION_TIME","timeframe":"M15","params":{"hoursUtc":[8,9]}}`.
     → Mong đợi: 8 match `08:00`–`09:45`; match đầu `x.hourUtc = 8`, `x.dow = "MON"`.
  2. Thêm `"daysOfWeek":["SAT","SUN"]`.
     → Mong đợi: `data.matches = []`.
  3. Như bước 2 với cửa sổ `2026-11-01T00:00:00Z`–`2026-11-01T23:59:59Z` (`New-RsPreview ... '2026-11-01T00:00:00Z' '2026-11-01T23:59:59Z'`).
     → Mong đợi: 8 match, `x.dow = "SUN"`.
  4. Validate `hoursUtc = [24]`.
     → Mong đợi: HTTP 400 `PARAM_OUT_OF_RANGE`.
- Không được xảy ra: dùng close time (lệch 15 phút: khớp 08:15–10:00).
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS065_sessionTimeFilter`.

### RS-066 Node H1 trên khung kích hoạt M15 chỉ đọc nến H1 đã đóng
- Ưu tiên: P0 · Loại: Sec · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.1 (ánh xạ sang khung khác: nến X cuối có `closeTime <= T`) · Plan: P1 Task 2, 5
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: `RS-I-H1ENG`. H1 09:00 = `100/101/99.6/100.8`, H1 10:00 = `101/101.5/99/99.5` (BEAR engulfing trên H1, `bodyAtr` = 1.5/1.995918 = 0.751533).
- Bước:
  1. `Send-Rs POST /v1/rules/preview $env:RS_TOKEN_VIEWER (Get-RsFx 'preview-setup-h1eng.json')`.
     → Mong đợi: HTTP 200; `data.triggerTimeframe = "M15"`; đúng 4 match tại `10:45`, `11:00`, `11:15`, `11:30` (T = 11:00–11:45, nến H1 10:00 đã đóng); `eng.open = 101`, `eng.close = 99.5`, `eng.bodyAtr = 0.751533`; mỗi match có `plan` với `sl > refPrice > tp` và `rr = 2`.
  2. Kiểm tra match tại `10:00`, `10:15`, `10:30`.
     → Mong đợi: không có (nến H1 10:00 chưa đóng tại T = 10:15–10:45).
- Không được xảy ra: match trước 10:45 (nhìn trước); match tại 11:45 (đã sang nến H1 11:00).
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS066_higherTimeframeNoLookahead`.

### RS-067 Truncation: kết quả không đổi khi thêm dữ liệu tương lai
- Ưu tiên: P0 · Loại: Sec · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.1 ("Rule chỉ được đọc dữ liệu tới chỉ số đã ánh xạ"); README §15 · Plan: P1 Task 5
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: `RS-I-PIVOT` (đủ ngày), `RS-I-PIVCUT` (cắt ở 10:15, cùng dữ liệu trước đó).
- Bước:
  1. Preview `PIVOT_LEVEL_TOUCH` như RS-056 trên `BINANCE_UM:RSPIVUSDT` với cửa sổ `2026-11-02T00:00:00Z`–`2026-11-02T10:15:00Z`.
     → Mong đợi: `data.matches = []`; ghi lại `data.nodes`.
  2. Cùng request trên `BINANCE_UM:RSPIVCUSDT`.
     → Mong đợi: `data.matches` và `data.nodes[].count` giống hệt bước 1.
  3. Lặp lại hai bước với evaluator `CANDLE_ENGULFING` trên `RSENGUSDT` cửa sổ tới `15:15` so với cùng chuỗi đã xoá nến sau 15:15 (`Invoke-RsMongo` đặt `null` các slot 62–95 của `BINANCE_UM:RSENGUSDT|2026-11-02` rồi khôi phục bằng `$seedAbs`).
     → Mong đợi: match tại 15:15 và facts giống hệt trước khi xoá.
- Không được xảy ra: bất kỳ khác biệt nào giữa hai lần.
- Dọn dẹp: chạy lại `Invoke-RsMongo $seedAbs`.
- Tự động hoá: JUnit E2E — `RS067_truncationLocal`.

### RS-068 Truncation cho mọi evaluator và cây mẫu
- Ưu tiên: P0 · Loại: Sec · Chạy với: không cần service
- Loại chạy: repo
- Spec: `rule.md` §8.1; README §15 · Plan: P1 Task 5 (`LookaheadTruncationTest`)
- Vai trò: không áp dụng
- Điều kiện trước: chuỗi fixture của test.
- Bước:
  1. Với mỗi evaluator trong 10 evaluator và cây mẫu §7.4, đánh giá tại mọi `triggerIndex` trên chuỗi đầy đủ và trên chuỗi cắt tại `triggerIndex`.
     → Mong đợi: `matched` và `facts` giống hệt ở mọi chỉ số.
- Không được xảy ra: sai khác ở bất kỳ chỉ số nào.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit — `LookaheadTruncationTest` | **Agent phải viết trước** theo plan Task 5; chạy `mvn -Dtest=LookaheadTruncationTest test`.

### RS-069 Coin ít dữ liệu hơn warmup trả `NO`, không lỗi
- Ưu tiên: P1 · Loại: Bnd · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.1 · Plan: P1 Review Focus 4 (`WARMUP`)
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: `RS-I-SHORTHIST` (96 nến).
- Bước:
  1. Preview `BINANCE_UM:RSSHHUSDT` với `PIVOT_LEVEL_TOUCH` `lookbackBars 100` (warmup 116).
     → Mong đợi: HTTP 200; `data.matches = []`; không 500.
  2. Preview `RSI_THRESHOLD` `period 21`, `op GT`, `value 10` trên cùng coin.
     → Mong đợi: HTTP 200; không có match trong 63 nến đầu (warmup); RSI trên chuỗi phẳng không làm 500.
- Không được xảy ra: `NaN` trong `facts` của match; HTTP 500.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS069_warmupReturnsNo` | **Agent phải viết trước** `IndicatorsTest#shorterThanPeriodAllNaN`.

## 5. Rule ghép

### RS-080 `GROUP AND`, số lần khớp theo nhánh và `strongestFilter`
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.3; API-012 (`nodes`, `strongestFilter`) · Plan: P1 Task 5, 9
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: `RS-I-RAMP`. `trend` khớp 11:00–13:45 (12 nến, RS-063); `slope` khớp 10:30–13:15 (RS-062).
- Bước:
  1. `Send-Rs POST /v1/rules/preview $env:RS_TOKEN_VIEWER (Get-RsFx 'preview-and-ramp.json')`.
     → Mong đợi: HTTP 200; 10 match liên tiếp `11:00`–`13:15`; facts mỗi match có `root.trend.ma`, `root.trend.distanceAtr`, `root.trend.trend`, `root.slope.ma`, `root.slope.slopeAtr` (preview `RULE` gửi `Node` nên có tiền tố alias gốc `root`); `data.strongestFilter = {alias:"slope", kept:10, of:12}`.
  2. Đọc `data.nodes`.
     → Mong đợi: node `trend` `kind = "STATE"`, tổng 12 nến khớp (`truePct` = 12/96 = 12.5); node `slope` `kind = "STATE"`, 10 nến khớp trong các nến đã đánh giá (đếm theo phễu: chỉ đánh giá trên 12 nến `trend` đã khớp).
- Không được xảy ra: AND gộp facts của nhánh không khớp; `strongestFilter` trỏ `trend`.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS080_andGroupStrongestFilter`.

### RS-081 `GROUP OR` lấy con khớp đầu tiên
- Ưu tiên: P1 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.3 (`OR`: con đầu tiên khớp, kèm facts của con đó) · Plan: P1 Task 5
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: `RS-I-ENG`.
- Bước:
  1. Preview `BINANCE_UM:RSENGUSDT` với node `{"kind":"GROUP","operator":"OR","children":[{"alias":"eng","rule":{"kind":"ATOMIC","evaluator":"CANDLE_ENGULFING","timeframe":"M15","params":{"direction":"BEAR","minBodyRatio":1.2,"minBodyAtr":0.5}}},{"alias":"sess","rule":{"kind":"ATOMIC","evaluator":"SESSION_TIME","timeframe":"M15","params":{"hoursUtc":[15]}}}]}`.
     → Mong đợi: 4 match `15:00`, `15:15`, `15:30`, `15:45`; match `15:15` có facts `x.eng.*` và **không** có `x.sess.hourUtc`; match `15:00` chỉ có `x.sess.hourUtc = 15`.
- Không được xảy ra: facts của cả hai con xuất hiện ở 15:15.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS081_orFirstMatchFacts`.

### RS-082 `NOT` khớp khi con không khớp, không sinh facts
- Ưu tiên: P1 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.3 · Plan: P1 Task 5
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: `RS-I-FLAT`.
- Bước:
  1. Preview `BINANCE_UM:RSFLATUSDT` với node `{"kind":"NOT","child":{"alias":"s","rule":{"kind":"ATOMIC","evaluator":"SESSION_TIME","timeframe":"M15","params":{"hoursUtc":[8,9]}}}}`.
     → Mong đợi: 88 match (96 − 8); không có match trong 08:00–09:45; mọi match có `facts` rỗng.
- Không được xảy ra: facts của con xuất hiện.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS082_notNoFacts`.

### RS-083 `SEQUENCE` với `withinBars`
- Ưu tiên: P1 · Loại: Bnd · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.3 (`withinBars` theo khung kích hoạt), §8.2 (`<alias>.index`, `<alias>.time`) · Plan: P1 Task 5
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: `RS-I-MAMA` (cắt lên 10:00, cắt xuống 11:15, cách 5 nến).
- Bước:
  1. Preview `BINANCE_UM:RSMAMAUSDT` với node `{"kind":"SEQUENCE","steps":[{"alias":"up","rule":{"kind":"ATOMIC","evaluator":"MA_MA","timeframe":"M15","params":{"maType":"SMA","fastPeriod":5,"slowPeriod":20,"mode":"FAST_CROSS_ABOVE"}}},{"alias":"down","withinBars":5,"rule":{"kind":"ATOMIC","evaluator":"MA_MA","timeframe":"M15","params":{"maType":"SMA","fastPeriod":5,"slowPeriod":20,"mode":"FAST_CROSS_BELOW"}}}]}`.
     → Mong đợi: đúng 1 match tại `11:15`; facts có `x.up.time = "2026-11-02T10:00:00Z"`, `x.down.time = "2026-11-02T11:15:00Z"` và `x.up.index`, `x.down.index` cách nhau 5.
  2. Đổi `withinBars = 4`.
     → Mong đợi: `data.matches = []`.
- Không được xảy ra: bước 2 có match.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS083_sequenceWithinBars`.

### RS-084 `REF` kèm `paramOverrides` trong preview
- Ưu tiên: P1 · Loại: Int · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §7.3 (ba tầng; REF + overrides) · Plan: P1 Task 6, 9
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: sau RS-012; `RS-I-ENG`.
- Bước:
  1. Preview `BINANCE_UM:RSENGUSDT` với node `{"kind":"REF","ref":"RS_BEAR_ENGULFING","version":1}`.
     → Mong đợi: 1 match tại `15:15`, facts như RS-050.
  2. Thêm `"paramOverrides":{"minBodyAtr":1.0}`.
     → Mong đợi: `data.matches = []`; không tạo `RS_BEAR_ENGULFING@3`.
- Không được xảy ra: override ghi ngược vào rule đã lưu.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS084_refOverrideInPreview`.

## 6. Preview API-012

### RS-090 Preview theo `ref` của rule đã lưu
- Ưu tiên: P1 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: API-012 (`ref: {code, version}` thay cho spec) · Plan: P1 Task 9
- Vai trò: `TRADE_BOT_AI`
- Điều kiện trước: sau RS-012.
- Bước:
  1. `Send-Rs POST /v1/rules/preview $env:RS_TOKEN_AI '{"ref":{"code":"RS_BEAR_ENGULFING","version":1},"instrumentId":"BINANCE_UM:RSENGUSDT","from":"2026-11-02T00:00:00Z","to":"2026-11-02T23:59:59Z"}'`.
     → Mong đợi: HTTP 200; đúng 1 match tại `15:15`, `bodyAtr = 0.749045` (facts không có tiền tố vì preview theo `ref`); có `elapsedMs`, `barsScanned`.
  2. `ref` tới `RS_BEAR_ENGULFING@9`.
     → Mong đợi: HTTP 400; `errorCode = "TRADE_BOT_RULE_VALIDATION_FAILED"`; `data.errors[0].code = "REF_NOT_FOUND"`; không 500.
- Không được xảy ra: 500.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS090_previewByRef`.

### RS-091 Preview `SETUP` trả kế hoạch SL/TP đúng tính tay
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: API-012; `setup.md` §9 (`FACT`, `RR`, `refPrice` = close nến tín hiệu) · Plan: P1 Task 8, 9
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: sau RS-012; `RS-I-ENG`.
- Bước:
  1. `$body = '{"spec":{"kind":"SETUP","setup":' + (Get-RsFx 'setup-sell-eng.json') + '},"instrumentId":"BINANCE_UM:RSENGUSDT","from":"2026-11-02T00:00:00Z","to":"2026-11-02T23:59:59Z"}'; Send-Rs POST /v1/rules/preview $env:RS_TOKEN_VIEWER $body`.
     → Mong đợi: HTTP 200; đúng 1 match tại `15:15`; `plan.refPrice = 99.5`; `plan.sl = 102.000638` (`eng.high 101.5 + 0.25 × 2.002551`); `plan.tp = 94.498724` (`99.5 − 2 × 2.500638`); `plan.rr = 2`; `plan.maxBars = 8`; `plan.atr = 2.002551`; `plan.entry = "NEXT_OPEN"`.
  2. `Invoke-RsMongo "print(d.setups.countDocuments({code:'RS_SELL_ENG'}))"` (trước RS-110).
     → Mong đợi: `0` (preview không lưu setup).
- Không được xảy ra: `refPrice` lấy giá mở nến kế tiếp.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS091_previewSetupPlan` | **Agent phải viết trước** `ExitPlanResolverTest#sellFactZoneTopRr2`.

### RS-092 Khoảng xem trước vượt 5000 nến
- Ưu tiên: P1 · Loại: Bnd · Chạy với: Mongo thật
- Loại chạy: local
- Spec: API-012 ("Tối đa 5000 nến khung kích hoạt") · Plan: P1 Task 9 (`PREVIEW_RANGE_TOO_LARGE`)
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: `RS-I-LONG`. 5000 nến M15 tính theo open time từ `2026-09-11T22:00Z` tới `2026-11-02T23:45Z` (`from <= openTime <= to`).
- Bước:
  1. Preview `BINANCE_UM:RSLONGUSDT` với `SESSION_TIME hoursUtc [8]`, `from 2026-09-11T22:00:00Z`, `to 2026-11-02T23:59:59Z`.
     → Mong đợi: HTTP 200; `data.barsScanned = 5000`; `data.dataGaps = []`.
  2. `from 2026-09-11T21:45:00Z` (5001 nến).
     → Mong đợi: HTTP 400; `errorCode = "PREVIEW_RANGE_TOO_LARGE"`.
  3. `from 2026-09-01T00:00:00Z` (6048 nến).
     → Mong đợi: HTTP 400 cùng mã; trả về nhanh (không chờ tính toán).
- Không được xảy ra: cắt bớt rồi trả 200 ở bước 2–3.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS092_previewRangeLimit`.

### RS-093 Preview báo `dataGaps` khi thiếu nến
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: API-012 (`dataGaps`); `rule.md` §8.1 (`DATA_GAP`) · Plan: P1 Task 9
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: `RS-I-GAP` (thiếu nến `2026-11-02T10:00Z`).
- Bước:
  1. Preview `BINANCE_UM:RSGAPUSDT` với `SESSION_TIME hoursUtc [10,11]`.
     → Mong đợi: HTTP 200; 7 match (`10:15`–`11:45`); không có match tại `10:00`; `data.dataGaps` có phần tử chứa `2026-11-02T10:00:00Z`.
  2. Preview với `CANDLE_ENGULFING` `timeframe H1` trên cùng coin và khung kích hoạt M15 (dạng SETUP như RS-066, đổi `instrumentId`).
     → Mong đợi: HTTP 200; `data.dataGaps` nêu nến H1 `10:00` thiếu dữ liệu; không có match nào dùng nến H1 10:00.
- Không được xảy ra: nến thiếu bị nội suy; HTTP 500.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS093_previewDataGaps`.

### RS-094 Preview spec có `REF` không tồn tại trả 400
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: API-012 ("spec sai trả RFC 7807 như `POST /rules/validate`") · Plan: P1 Review Focus 5
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: không có `RS_NOT_EXIST`.
- Bước:
  1. Preview `BINANCE_UM:RSENGUSDT` với node `{"kind":"REF","ref":"RS_NOT_EXIST","version":1}`.
     → Mong đợi: HTTP 400; `errorCode = "TRADE_BOT_RULE_VALIDATION_FAILED"`; `data.errors[0].code = "REF_NOT_FOUND"`.
  2. Preview node có alias trùng (spec RS-035 bước 1).
     → Mong đợi: HTTP 400; `ALIAS_DUPLICATE`.
- Không được xảy ra: 500.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS094_previewInvalidSpec400`.

### RS-095 Preview không ghi DB
- Ưu tiên: P1 · Loại: Reg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: API-012 ("Không ghi gì vào DB") · Plan: P1 Task 9
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: không.
- Bước:
  1. Đếm `rules`, `setups`, `signals`, `scan_cursors`, `audit_log`: `Invoke-RsMongo "printjson(['rules','setups','signals','scan_cursors','audit_log'].map(n=>[n,d.getCollection(n).countDocuments({})]))"`.
  2. Chạy RS-080 bước 1 và RS-091 bước 1.
  3. Đếm lại.
     → Mong đợi: các số đếm giống bước 1.
- Không được xảy ra: tạo signal, cursor hoặc audit.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS095_previewNoWrites`.

### RS-096 Preview quá 10 giây trả 504
- Ưu tiên: P2 · Loại: Neg · Chạy với: giả (evaluator chậm)
- Loại chạy: repo
- Spec: API-012 ("timeout 10 giây") · Plan: P1 Task 9 (`PREVIEW_TIMEOUT` 504)
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: test thay evaluator bằng bản chậm hoặc giảm timeout xuống 200 ms.
- Bước:
  1. Gửi preview 5000 nến.
     → Mong đợi: HTTP 504; `errorCode = "PREVIEW_TIMEOUT"`; luồng tính toán bị huỷ (không còn chạy sau khi trả lỗi).
- Không được xảy ra: 500 hoặc chờ quá timeout + 1 giây.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit — `RulePreviewControllerTest#timeoutReturns504` | **Agent phải viết trước**.

### RS-097 Hiệu năng preview 5000 nến
- Ưu tiên: P2 · Loại: Perf · Chạy với: Mongo thật
- Loại chạy: local
- Spec: P1 Global Constraints ("preview 5000 nến < 10 s") · Plan: P1 Task 9
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: `RS-I-LONG`; service đã khởi động nóng (chạy 1 preview bất kỳ trước).
- Bước:
  1. Preview cây AND của RS-080 (đổi `instrumentId` thành `BINANCE_UM:RSLONGUSDT`, cửa sổ 5000 nến như RS-092 bước 1), đo bằng `Measure-Command`.
     → Mong đợi: HTTP 200; thời gian đáp < 10 giây; `data.elapsedMs < 10000`.
- Không được xảy ra: 504.
- Dọn dẹp: không cần.
- Tự động hoá: Perf — ghi số đo vào run log.

### RS-098 Preview setup không liệt kê nến bị rào chắn loại
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: API-012; `setup.md` §9 (rào chắn) · Plan: P1 Task 9 và "Quyết định trong plan" (chốt 2026-12-06)
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: `RS-I-ENG`, sau RS-012 (slAtr thực tế 1.2487).
- Bước:
  1. Như RS-091 nhưng `guards.minSlAtr = 1.5`: `$s = Get-RsFx 'setup-sell-eng.json' | ConvertFrom-Json; $s.guards.minSlAtr = 1.5; $body = '{"spec":{"kind":"SETUP","setup":' + ($s | ConvertTo-Json -Depth 20) + '},"instrumentId":"BINANCE_UM:RSENGUSDT","from":"2026-11-02T00:00:00Z","to":"2026-11-02T23:59:59Z"}'; Send-Rs POST /v1/rules/preview $env:RS_TOKEN_VIEWER $body`.
     → Mong đợi: HTTP 200; `data.matches = []`; `data.rejectedByGuard = 1`.
  2. Chạy lại với `minSlAtr = 0.3`.
     → Mong đợi: 1 match tại `15:15` có `plan`; `data.rejectedByGuard = 0`.
- Không được xảy ra: match bị loại vẫn nằm trong `matches` với `plan = null`.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS098_previewGuardRejected`.

## 7. Setup và ước lượng tín hiệu

### RS-110 Tạo setup nháp, phiên bản tăng
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `setup.md` §7.4; `aijob.md` §13.2 · Plan: P1 Task 8
- Vai trò: `TRADE_BOT_AI`
- Điều kiện trước: sau RS-012.
- Bước:
  1. `Send-Rs POST /v1/setups $env:RS_TOKEN_AI (Get-RsFx 'setup-sell-eng.json')`.
     → Mong đợi: HTTP 201; `data.code = "RS_SELL_ENG"`, `data.version = 1`, `data.status = "DRAFT"`, `data.origin.by = "AI"`, `data.approval = null`.
  2. Gửi lại cùng body.
     → Mong đợi: HTTP 201; `data.version = 2`.
  3. `Send-Rs GET /v1/setups/RS_SELL_ENG/versions/1 $env:RS_TOKEN_VIEWER`.
     → Mong đợi: HTTP 200; `stopLoss`, `takeProfit`, `timeExit`, `guards`, `signalExpiryBars`, `rule` đúng như body.
- Không được xảy ra: setup tạo ra ở `APPROVED`.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS110_createSetupDraft` | **Agent phải viết trước** `SetupControllerTest#createExampleSetupV1`.

### RS-111 Setup nháp được tham chiếu rule `DRAFT`
- Ưu tiên: P1 · Loại: Int · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `setup.md` §7.4 · Plan: P1 Review Focus 1
- Vai trò: `TRADE_BOT_ADMIN`
- Điều kiện trước: `RS_BEAR_PIN_BAR@1` ở `DRAFT` (RS-002).
- Bước:
  1. `$s = Get-RsFx 'setup-sell-eng.json' | ConvertFrom-Json; $s.code='RS_SELL_PIN'; $s.rule.children[0].alias='pin'; $s.rule.children[0].rule.ref='RS_BEAR_PIN_BAR'; $s.stopLoss.fact='pin.high'; Send-Rs POST /v1/setups $env:RS_TOKEN_ADMIN ($s | ConvertTo-Json -Depth 20)`.
     → Mong đợi: HTTP 201; `data.status = "DRAFT"`.
- Không được xảy ra: 400 chỉ vì rule tham chiếu còn `DRAFT`.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS111_setupRefDraftRuleAllowed`.

### RS-112 Validate setup hợp lệ không lưu
- Ưu tiên: P1 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.2 (`POST /setups/validate`) · Plan: P1 Task 8
- Vai trò: `TRADE_BOT_AI`
- Điều kiện trước: sau RS-012.
- Bước:
  1. `$b = (Get-RsFx 'setup-sell-eng.json').Replace('RS_SELL_ENG','RS_VAL_ONLY'); Send-Rs POST /v1/setups/validate $env:RS_TOKEN_AI $b`.
     → Mong đợi: HTTP 200; kết quả hợp lệ (dạng như RS-020, có `warmupBars = 15`).
  2. `Invoke-RsMongo "print(d.setups.countDocuments({code:'RS_VAL_ONLY'}))"`.
     → Mong đợi: `0`.
- Không được xảy ra: lưu document.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS112_validateSetupNoPersist`.

### RS-113 Tham số thoát lệnh ngoài khoảng
- Ưu tiên: P1 · Loại: Bnd · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `setup.md` §9; `rule.md` §8.6 (`sl.*`, `tp.*`, `exit.maxBars`) · Plan: P1 Task 8 (`ExitParamSpecs`)
- Vai trò: `TRADE_BOT_ADMIN`
- Điều kiện trước: sau RS-012.
- Bước (mỗi bước sửa một trường của `setup-sell-eng.json` rồi gọi `POST /v1/setups/validate`):
  1. `stopLoss = {"type":"SWING","lookbackBars":1,"bufferAtr":0}`.
     → Mong đợi: HTTP 400; `PARAM_OUT_OF_RANGE`, `allowed [2,50]`, `field = "sl.lookbackBars"`; `errorCode = "TRADE_BOT_SETUP_VALIDATION_FAILED"` (mọi bước lỗi của case này dùng mã này).
  2. `stopLoss.bufferAtr = 1.5`.
     → Mong đợi: 400; `field = "sl.bufferAtr"`, `allowed [0,1]`.
  3. `stopLoss = {"type":"ATR","atrMult":0.4}`.
     → Mong đợi: 400; `field = "sl.atrMult"`, `allowed [0.5,5]`.
  4. `takeProfit.ratio = 6`.
     → Mong đợi: 400; `field = "tp.ratio"`, `allowed [1,5]`.
  5. `takeProfit = {"type":"SWING","lookbackBars":9}`.
     → Mong đợi: 400; `field = "tp.lookbackBars"`, `allowed [10,300]`.
  6. `timeExit.maxBars = 3` rồi `501`.
     → Mong đợi: 400; `field = "exit.maxBars"`, `allowed [4,500]` mỗi lần; `maxBars = 4` và `500` → 200.
- Không được xảy ra: giá trị biên 4 và 500 bị từ chối.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS113_exitParamRanges`.

### RS-114 Liệt kê setup theo trạng thái và đọc phiên bản không tồn tại
- Ưu tiên: P1 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.2 (`GET /setups?status=`) · Plan: P1 Task 8 (`SETUP_NOT_FOUND`)
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: sau RS-110, RS-111.
- Bước:
  1. `Send-Rs GET '/v1/setups?status=DRAFT&page=0&size=20' $env:RS_TOKEN_VIEWER`.
     → Mong đợi: HTTP 200; có `RS_SELL_ENG@1`, `@2`, `RS_SELL_PIN@1`.
  2. `Send-Rs GET '/v1/setups?status=APPROVED' $env:RS_TOKEN_VIEWER` (trước khi duyệt qua DB).
     → Mong đợi: không có setup `RS_SELL_*`.
  3. `Send-Rs GET /v1/setups/RS_SELL_ENG/versions/9 $env:RS_TOKEN_VIEWER`.
     → Mong đợi: HTTP 404; `errorCode = "SETUP_NOT_FOUND"`.
- Không được xảy ra: 500; lọc `status` bị bỏ qua.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS114_listSetupsAndNotFound`.

### RS-115 ExitPlan loại ATR cho SL và TP
- Ưu tiên: P1 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `setup.md` §9 (`ATR`) · Plan: P1 Task 8 (`ExitPlanResolver`)
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: `RS-I-ENG`, sau RS-012.
- Bước:
  1. Như RS-091 nhưng `stopLoss = {"type":"ATR","atrMult":1.5}`, `takeProfit = {"type":"ATR","atrMult":3}`.
     → Mong đợi: match `15:15`; `plan.sl = 102.503827` (`99.5 + 1.5 × 2.002551`); `plan.tp = 93.492347` (`99.5 − 3 × 2.002551`); `plan.rr = 2`.
- Không được xảy ra: SL tính từ giá vào thay `refPrice`.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS115_exitPlanAtr`.

### RS-116 ExitPlan loại SWING tính cả nến tín hiệu
- Ưu tiên: P1 · Loại: Bnd · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `setup.md` §9 (`SWING`: "tính cả nến tín hiệu") · Plan: P1 Task 8
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: `RS-I-ENG`, sau RS-012.
- Bước:
  1. Như RS-091 nhưng `stopLoss = {"type":"SWING","lookbackBars":3,"bufferAtr":0}`, `takeProfit = {"type":"SWING","lookbackBars":10}`.
     → Mong đợi: match `15:15`; `plan.sl = 101.5` (đỉnh cao nhất của 14:45, 15:00, 15:15 là high nến tín hiệu); `plan.tp = 99` (đáy thấp nhất 10 nến); `plan.rr = 0.25`.
  2. `stopLoss.lookbackBars = 2`.
     → Mong đợi: `plan.sl = 101.5` (vẫn gồm nến tín hiệu).
- Không được xảy ra: `sl = 101` (bỏ qua nến tín hiệu).
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS116_exitPlanSwingIncludesSignalBar`.

### RS-117 Ước lượng số tín hiệu trên universe
- Ưu tiên: P1 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: P1 "Quyết định trong plan" (`POST /v1/setups/estimate-signals`) · Plan: P1 Task 10
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: sau RS-012; `RS-I-ENG`, `RS-I-FLAT`.
- Bước:
  1. `$body = '{"spec":{"kind":"SETUP","setup":' + (Get-RsFx 'setup-sell-eng.json') + '},"from":"2026-11-01T00:00:00Z","to":"2026-11-02T23:59:59Z"}'; Send-Rs POST /v1/setups/estimate-signals $env:RS_TOKEN_VIEWER $body`.
     → Mong đợi: HTTP 200; `data.total = 1`; `data.perInstrument` có `{instrumentId:"BINANCE_UM:RSENGUSDT", count:1}` và `RSFLATUSDT` count 0 (hoặc vắng mặt); `data.perMonth = [{month:"2026-11", count:1}]`; `data.rejectedByGuard = 0`; `data.dataGaps` rỗng; có `elapsedMs`.
  2. Thêm `"instruments":["BINANCE_UM:RSFLATUSDT"]`.
     → Mong đợi: `data.total = 0` (universe bị thay).
  3. Đổi `guards.minSlAtr = 1.5` (slAtr thực tế 1.2487).
     → Mong đợi: `data.total = 0`; `data.rejectedByGuard = 1`.
- Không được xảy ra: ghi signal vào DB; tính tín hiệu bị guard vào `total`.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS117_estimateSignals` | **Agent phải viết trước** `SignalEstimateQueryServiceTest#countsMatchPreviewLoop`.

### RS-118 Giới hạn của ước lượng tín hiệu
- Ưu tiên: P1 · Loại: Bnd · Chạy với: Mongo thật
- Loại chạy: local
- Spec: P1 "Quyết định trong plan" (tối đa 100 mã, 365 ngày) · Plan: P1 Task 10
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: sau RS-012.
- Bước:
  1. Gửi body RS-117 với `instruments` 101 phần tử: `$ids = (1..101 | % { '"BINANCE_UM:RSX' + $_ + 'USDT"' }) -join ','`; chèn `"instruments":[$ids]`.
     → Mong đợi: HTTP 400; `errorCode = "ESTIMATE_RANGE_TOO_LARGE"`; không bắt đầu tính.
  2. 100 phần tử.
     → Mong đợi: HTTP 404; `errorCode = "INSTRUMENT_NOT_FOUND"` (mã không tồn tại, không phải lỗi số lượng); không có kết quả một phần.
  3. `from 2025-11-01T00:00:00Z`, `to 2026-11-02T00:00:00Z` (366 ngày).
     → Mong đợi: HTTP 400; `errorCode = "ESTIMATE_RANGE_TOO_LARGE"`.
  4. `from 2025-11-02T00:00:00Z`, `to 2026-11-02T00:00:00Z` (365 ngày).
     → Mong đợi: HTTP 200.
  5. `instruments` có 100 phần tử, đều tồn tại (dùng 16 mã `rs-abs`, lặp lại hoặc seed thêm tới 100 mã).
     → Mong đợi: HTTP 200 (đúng biên 100).
- Không được xảy ra: 500; cắt ngầm khoảng thời gian.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS118_estimateLimits`.

### RS-119 Ước lượng quá 60 giây
- Ưu tiên: P2 · Loại: Neg · Chạy với: giả (evaluator chậm)
- Loại chạy: repo
- Spec: P1 "Quyết định trong plan" (timeout 60 s) · Plan: P1 Task 10
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: test giảm timeout xuống 200 ms.
- Bước:
  1. Gửi estimate 2 mã × 365 ngày.
     → Mong đợi: HTTP 504; `errorCode = "ESTIMATE_TIMEOUT"`; không chiếm executor quét quá deadline.
- Không được xảy ra: scan song song bị chậm vì estimate (estimate chạy ưu tiên thấp).
- Dọn dẹp: không cần.
- Tự động hoá: JUnit — `SetupEstimateControllerTest#timeout` | **Agent phải viết trước**.

## 8. Quét tín hiệu

**Chuẩn bị chung cho mục 8–11:** chạy `Invoke-RsMongo $seedRel` (ghi `L`, `HC`, `S`, `Sh` vào run log); tạo setup qua API rồi chuyển trạng thái: `foreach ($n in 'setup-scan-eng.json','setup-scan-guard.json','setup-scan-h1.json','setup-trk-sell.json','setup-trk-h1.json','setup-trk-dis.json') { Send-Rs POST /v1/setups $env:RS_TOKEN_ADMIN (Get-RsFx $n) }`, rồi chạy lệnh "Chuyển trạng thái setup" của 02-test-data §20. `RS_SCAN_ENG` dùng `signalExpiryBars = 8` để signal mới không hết hạn trong lúc test. Nếu đồng hồ sang mốc 15 phút mới giữa seed và scan, chạy lại `$seedRel`.

### RS-130 Quét tạo signal mới với kế hoạch và ngữ cảnh đầy đủ
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `signal.md` §7.5, §11.1 · Plan: P1 Task 11
- Vai trò: `TRADE_BOT_SERVICE` (`RS_TOKEN_SERVICE`)
- Điều kiện trước: chuẩn bị chung; `RS_SCAN_ENG@1` `APPROVED`.
- Bước:
  1. `Send-Rs POST /v1/internal/signals/scan $env:RS_TOKEN_SERVICE '{"setups":["RS_SCAN_ENG"],"instruments":["BINANCE_UM:RSSCNUSDT"]}'`.
     → Mong đợi: HTTP 200; `data.asOf` gần `now`; `data.results` có `{setup:"RS_SCAN_ENG@1", instrument:"BINANCE_UM:RSSCNUSDT", barTime:<L>, status:"NEW_SIGNAL", signalId:<id>}`.
  2. `Invoke-RsMongo "printjson(d.signals.findOne({'setup.code':'RS_SCAN_ENG', instrumentId:'BINANCE_UM:RSSCNUSDT'}))"`.
     → Mong đợi: `triggerTimeframe = "M15"`, `barTime = L`, `side = "SELL"`; `facts.eng.high = 101.5` (hoặc khoá `eng.high`); `plan = {entry:"NEXT_OPEN", refPrice:99.5, sl:102.000638, tp:94.498724, rr:2, maxBars:8, atr:2.002551}`; `context.hourUtc` = giờ UTC của `L`, `context.dow` = thứ của `L`, `htfTrend = "UNKNOWN"`, `volRegime = "UNKNOWN"` (fixture chỉ 2 ngày, thiếu D1); `status = "PENDING_ENTRY"`; `outcome.state = "WAITING"`, `outcome.entryPrice = null` (nến kế tiếp chưa đóng); `createdByJobRun = null`; `createdAt`, `updatedAt` có giá trị.
  3. `Invoke-RsMongo "printjson(d.scan_cursors.findOne({_id:'RS_SCAN_ENG@1|BINANCE_UM:RSSCNUSDT'}))"`.
     → Mong đợi: `lastEvaluatedBar = L`.
- Không được xảy ra: hai signal cho cùng `(setup, mã, barTime)`; `refPrice` khác close nến tín hiệu.
- Dọn dẹp: giữ cho RS-132.
- Tự động hoá: JUnit E2E — `RS130_scanCreatesSignal` | **Agent phải viết trước** `SignalScanCommandServiceTest#newSignalWithContext`.

### RS-131 Quét không khớp trả `NO_SIGNAL` và vẫn ghi cursor
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `signal.md` §11.1 · Plan: P1 Task 11 (bước 6, 8)
- Vai trò: `TRADE_BOT_SERVICE`
- Điều kiện trước: chuẩn bị chung.
- Bước:
  1. `Send-Rs POST /v1/internal/signals/scan $env:RS_TOKEN_SERVICE '{"setups":["RS_SCAN_ENG"],"instruments":["BINANCE_UM:RSSCFUSDT"]}'`.
     → Mong đợi: HTTP 200; kết quả `status = "NO_SIGNAL"` cho `RSSCFUSDT`; không có `signalId`.
  2. Kiểm tra `signals` và `scan_cursors` của cặp này.
     → Mong đợi: không có signal; cursor `RS_SCAN_ENG@1|BINANCE_UM:RSSCFUSDT` có `lastEvaluatedBar = L`.
- Không được xảy ra: tạo signal rỗng.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS131_noSignalWritesCursor`.

### RS-132 Quét lần hai cùng nến trả `NO_NEW_BAR`
- Ưu tiên: P0 · Loại: Reg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `signal.md` §11.1 bước 3 (`scan_cursors`) · Plan: P1 Task 11
- Vai trò: `TRADE_BOT_SERVICE`
- Điều kiện trước: ngay sau RS-130 và RS-131, cùng mốc 15 phút.
- Bước:
  1. `Send-Rs POST /v1/internal/signals/scan $env:RS_TOKEN_SERVICE '{"setups":["RS_SCAN_ENG"],"instruments":["BINANCE_UM:RSSCNUSDT","BINANCE_UM:RSSCFUSDT"]}'`.
     → Mong đợi: HTTP 200; cả hai kết quả `status = "NO_NEW_BAR"`.
  2. Đếm `signals` của `RS_SCAN_ENG`.
     → Mong đợi: vẫn 1.
- Không được xảy ra: đánh giá lại hoặc trả `ALREADY_SIGNALED` (cursor kiểm trước).
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS132_secondScanNoNewBar`.

### RS-133 Đã có `PENDING_ENTRY` thì trả `ALREADY_SIGNALED`
- Ưu tiên: P0 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `signal.md` §11.1 bước 4 · Plan: P1 Task 11 bước 5 (plan chọn mã `ALREADY_SIGNALED`)
- Vai trò: `TRADE_BOT_SERVICE`
- Điều kiện trước: chạy lại `$seedRel` (xoá signal và cursor của `RSSC*`); seed `RS-SIG-PENDING` (`sig_rs_scan_pending`, `barTime = L − 30m`, `PENDING_ENTRY`).
- Bước:
  1. `Send-Rs POST /v1/internal/signals/scan $env:RS_TOKEN_SERVICE '{"setups":["RS_SCAN_ENG"],"instruments":["BINANCE_UM:RSSCNUSDT"]}'`.
     → Mong đợi: HTTP 200; `status = "ALREADY_SIGNALED"`; không có `signalId` mới.
  2. Đếm `d.signals.countDocuments({'setup.code':'RS_SCAN_ENG', instrumentId:'BINANCE_UM:RSSCNUSDT'})`.
     → Mong đợi: `1` (chỉ `sig_rs_scan_pending`).
- Không được xảy ra: tạo signal cho nến `L` khi đang có `PENDING_ENTRY`.
- Dọn dẹp: `Invoke-RsMongo "d.signals.deleteOne({_id:'sig_rs_scan_pending'})"`.
- Tự động hoá: JUnit E2E — `RS133_pendingBlocksNewSignal`.

### RS-134 Trùng khoá unique trả `ALREADY_SIGNALED`
- Ưu tiên: P1 · Loại: Reg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `signal.md` §7.5 (unique index), §11.1 bước 5 · Plan: P1 Task 11 bước 7
- Vai trò: `TRADE_BOT_SERVICE`
- Điều kiện trước: sau RS-130 (signal cho nến `L` đã có), cùng mốc 15 phút; chuyển signal đó sang `EXPIRED` để bước 4 không chặn: `Invoke-RsMongo "d.signals.updateMany({'setup.code':'RS_SCAN_ENG'},{`$set:{status:'EXPIRED'}}); d.scan_cursors.deleteMany({_id:/^RS_SCAN_ENG@1\|/})"`.
- Bước:
  1. Gọi lại scan như RS-130 bước 1.
     → Mong đợi: HTTP 200; `status = "ALREADY_SIGNALED"`.
  2. Đếm signal `RS_SCAN_ENG` trên `RSSCNUSDT`.
     → Mong đợi: vẫn 1.
- Không được xảy ra: HTTP 500 do `DuplicateKeyException`.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS134_duplicateKeyAlreadySignaled`.

### RS-135 Dữ liệu cũ trả `STALE_DATA`
- Ưu tiên: P0 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `signal.md` §11.1 bước 2 · Plan: P1 Task 11
- Vai trò: `TRADE_BOT_ADMIN` (scan cho phép `SERVICE` hoặc `ADMIN`)
- Điều kiện trước: chuẩn bị chung; `RS-I-SCAN-STALE` có `lastClosedOpenTime = L − 15m`, tức `L < floor15(now) − 3m`.
- Bước:
  1. `Send-Rs POST /v1/internal/signals/scan $env:RS_TOKEN_ADMIN '{"setups":["RS_SCAN_ENG"],"instruments":["BINANCE_UM:RSSCSUSDT","BINANCE_UM:RSSCNUSDT"]}'`.
     → Mong đợi: HTTP 200; `RSSCSUSDT` có `status = "STALE_DATA"`, `lastClosedOpenTime = L − 15m`; `RSSCNUSDT` không phải `STALE_DATA`.
  2. Kiểm tra `signals` và `scan_cursors` của `RSSCSUSDT`.
     → Mong đợi: không có signal, không có cursor.
- Không được xảy ra: tạo signal từ mẫu engulfing ở nến cũ.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS135_staleData`.

### RS-136 Công thức dữ liệu cũ theo ví dụ của spec
- Ưu tiên: P0 · Loại: Bnd · Chạy với: clock cố định
- Loại chạy: repo
- Spec: `signal.md` §11.1 bước 2 (`lastClosedOpenTime + 15m < floor15(now) − grace`, grace 3 phút; ví dụ 15:00:20) · Plan: P1 Task 11 (`StaleDataPolicy`)
- Vai trò: không áp dụng
- Điều kiện trước: `Clock` cố định.
- Bước:
  1. `isStale(14:45, now=15:00:20, 3m)`.
     → Mong đợi: `false`.
  2. `isStale(14:30, now=15:00:20, 3m)`.
     → Mong đợi: `true`.
  3. `isStale(14:45, now=15:14:59, 3m)`.
     → Mong đợi: `false`.
  4. `isStale(14:45, now=15:15:00, 3m)`.
     → Mong đợi: `true` (`15:00 < 15:12`).
  5. `isStale(14:30, now=15:02:59, 3m)` và `now=15:00:00`.
     → Mong đợi: cả hai `true` (`14:45 < 14:57`); grace 3 phút không làm tròn theo nến.
- Không được xảy ra: dùng `now` chưa làm tròn.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit — `StaleDataPolicyTest` | **Agent phải viết trước** theo plan Task 11 Step 1; chạy `mvn -Dtest=StaleDataPolicyTest test`.

### RS-137 Nến kích hoạt thiếu M15 trả `DATA_GAP`, không ghi cursor
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §8.1 (`DATA_GAP`); `signal.md` §11.1 · Plan: P1 Review Focus 2
- Vai trò: `TRADE_BOT_SERVICE`
- Điều kiện trước: chuẩn bị chung; `RS-I-SCAN-GAP` thiếu nến `HC + 15m` trong nến H1 `HC`; `RS_SCAN_H1@1` `APPROVED`.
- Bước:
  1. `Send-Rs POST /v1/internal/signals/scan $env:RS_TOKEN_SERVICE '{"setups":["RS_SCAN_H1"],"instruments":["BINANCE_UM:RSSCGUSDT"]}'`.
     → Mong đợi: HTTP 200; `status = "DATA_GAP"`.
  2. Kiểm tra `scan_cursors` `_id = "RS_SCAN_H1@1|BINANCE_UM:RSSCGUSDT"` và `signals`.
     → Mong đợi: không có cursor; không có signal.
  3. Bù nến: `Invoke-RsMongo "const t=new Date(Date.parse('<HC>')+900000), day=t.toISOString().slice(0,10), s=(t.getUTCHours()*60+t.getUTCMinutes())/15, u={}; for (const [k,v] of [['o',100],['h',101],['l',99],['c',100],['v',10],['qv',1000]]) u[k+'.'+s]=v; d.candles_m15.updateOne({_id:'BINANCE_UM:RSSCGUSDT|'+day},{`$set:u,`$inc:{n:1}})"` (thay `<HC>` bằng giá trị đã in), rồi quét lại bước 1.
     → Mong đợi: `status = "NEW_SIGNAL"`, `barTime = HC`; cursor `lastEvaluatedBar = HC`.
- Không được xảy ra: bước 1 ghi cursor (khiến bước 3 trả `NO_NEW_BAR`).
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS137_dataGapNoCursor` | **Agent phải viết trước** `SignalScanCommandServiceTest#dataGapDoesNotWriteCursor`.

### RS-138 Setup H1 quét hai lần trong cùng giờ trả `NO_NEW_BAR`
- Ưu tiên: P1 · Loại: Reg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `signal.md` §11.1 bước 3 (ví dụ setup H1 ở 3 trên 4 lần tick) · Plan: P1 Task 11
- Vai trò: `TRADE_BOT_SERVICE`
- Điều kiện trước: chuẩn bị chung; `RS-I-SCAN-FLAT` đủ dữ liệu tới `L`.
- Bước:
  1. `Send-Rs POST /v1/internal/signals/scan $env:RS_TOKEN_SERVICE '{"setups":["RS_SCAN_H1"],"instruments":["BINANCE_UM:RSSCFUSDT"]}'`.
     → Mong đợi: `status = "NEW_SIGNAL"`, `barTime = HC`; signal có `triggerTimeframe = "H1"`, `plan.refPrice = 100`, `plan.sl = 102`, `plan.tp = 96` (ATR H1 = 2).
  2. Gọi lại ngay.
     → Mong đợi: `status = "NO_NEW_BAR"`.
- Không được xảy ra: đánh giá nến H1 chưa đóng (`barTime = floorHour(now)`).
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS138_h1NoNewBarSameHour`.

### RS-139 Setup không có phiên bản `APPROVED` trả `NOT_APPROVED`
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `signal.md` §11.1 ("Code nào không có phiên bản được duyệt thì trả `NOT_APPROVED`") · Plan: P1 Task 11 bước 1
- Vai trò: `TRADE_BOT_SERVICE`
- Điều kiện trước: `RS_SELL_ENG` chỉ có bản `DRAFT` (RS-110).
- Bước:
  1. `Send-Rs POST /v1/internal/signals/scan $env:RS_TOKEN_SERVICE '{"setups":["RS_SELL_ENG","RS_UNKNOWN_CODE"]}'`.
     → Mong đợi: HTTP 200; kết quả cho `RS_SELL_ENG` và `RS_UNKNOWN_CODE` đều `status = "NOT_APPROVED"` ; `data.results` có đúng 2 phần tử `{setup:"RS_SELL_ENG", status:"NOT_APPROVED"}` và `{setup:"RS_UNKNOWN_CODE", status:"NOT_APPROVED"}`, không có `@version` và không có `instrument`; không signal nào được tạo.
- Không được xảy ra: quét bản `DRAFT`; HTTP 4xx cho cả request.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS139_notApproved`.

### RS-140 Rào chắn SL loại tín hiệu, không lưu
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `setup.md` §9 (rào chắn, "không lưu thành signal") · Plan: P1 Task 11 bước 6
- Vai trò: `TRADE_BOT_SERVICE`
- Điều kiện trước: chuẩn bị chung; `RS_SCAN_GUARD@1` `APPROVED` (`minSlAtr = 1.5`, slAtr thực tế 1.2487).
- Bước:
  1. `Send-Rs POST /v1/internal/signals/scan $env:RS_TOKEN_SERVICE '{"setups":["RS_SCAN_GUARD"]}'`.
     → Mong đợi: HTTP 200; `RSSCNUSDT` có `status = "REJECTED_GUARD"`.
  2. Đếm `signals` của `RS_SCAN_GUARD`; kiểm tra log service.
     → Mong đợi: `0` signal; log có dòng `REJECTED_GUARD` kèm setup và mã.
- Không được xảy ra: lưu signal bị loại.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS140_guardRejectedNotStored`.

### RS-141 `instruments` thu hẹp universe
- Ưu tiên: P2 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `signal.md` §11.1 (`instruments` tuỳ chọn) · Plan: P1 Task 11
- Vai trò: `TRADE_BOT_SERVICE`
- Điều kiện trước: chạy lại `$seedRel`.
- Bước:
  1. `Send-Rs POST /v1/internal/signals/scan $env:RS_TOKEN_SERVICE '{"setups":["RS_SCAN_ENG"],"instruments":["BINANCE_UM:RSSCFUSDT"]}'`.
     → Mong đợi: `data.results` chỉ có 1 phần tử cho `RSSCFUSDT`.
  2. `Send-Rs POST /v1/internal/signals/scan $env:RS_TOKEN_SERVICE '{"setups":["RS_SCAN_ENG"],"instruments":null}'`.
     → Mong đợi: 3 phần tử cho đủ universe (`RSSCN`, `RSSCF`, `RSSCS`); `RSSCF` là `NO_NEW_BAR`.
  3. `instruments = ["BINANCE_UM:RSPINUSDT"]` (ngoài universe).
     → Mong đợi: không quét mã này (kết quả rỗng hoặc không có phần tử cho `RSPINUSDT`).
- Không được xảy ra: `instruments` mở rộng universe.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS141_instrumentsNarrowUniverse`.

### RS-142 Hai lần quét song song chỉ tạo một signal
- Ưu tiên: P1 · Loại: Int · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `signal.md` §7.5 (chống trùng), §11.1 bước 5 · Plan: P1 Review Focus 3, Task 11 Step 1
- Vai trò: `TRADE_BOT_SERVICE`
- Điều kiện trước: chạy lại `$seedRel` (không có signal, cursor của `RSSC*`).
- Bước:
  1. Ghi body: `$sb = Join-Path $fx 'scan-par.json'; [IO.File]::WriteAllText($sb, '{"setups":["RS_SCAN_ENG"],"instruments":["BINANCE_UM:RSSCNUSDT"]}')`. Chạy song song: `$p = 1..2 | % { Start-Process curl.exe -NoNewWindow -PassThru -ArgumentList "-s -X POST `"$base/v1/internal/signals/scan`" -H `"Authorization: Bearer $env:RS_TOKEN_SERVICE`" -H `"Content-Type: application/json`" --data-binary `"@$sb`" -o `"$fx\scan-par-$_.json`"" }; $p | Wait-Process`.
     → Mong đợi: hai file kết quả đều HTTP 200; đúng một kết quả `NEW_SIGNAL`, kết quả còn lại là `ALREADY_SIGNALED` hoặc `NO_NEW_BAR`.
  2. Đếm signal `RS_SCAN_ENG` trên `RSSCNUSDT`; đọc cursor.
     → Mong đợi: `1` signal; `lastEvaluatedBar = L`.
- Không được xảy ra: 2 signal; một request 500.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS142_concurrentScansOneSignal` | **Agent phải viết trước** `SignalScanCommandServiceTest#twoThreadsOneSignal`.

### RS-143 Index của `signals`, `scan_cursors`, `rules`, `setups`
- Ưu tiên: P1 · Loại: Reg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `signal.md` §7.5; `rule.md` §7.3; `setup.md` §7.4 · Plan: P1 Task 7, 8, 11
- Vai trò: không áp dụng (đọc Mongo)
- Điều kiện trước: service đã khởi động (tạo index).
- Bước:
  1. `Invoke-RsMongo "for (const n of ['signals','rules','setups']) printjson(d.getCollection(n).getIndexes().map(i=>({k:i.key,u:!!i.unique})))"`.
     → Mong đợi: `signals` có unique `{setup.code:1, setup.version:1, instrumentId:1, barTime:1}`, index `{status:1, setup.code:1}`, `{instrumentId:1, barTime:-1}`; `rules` có unique `{code:1, version:-1}` và `{concepts:1, status:1}`; `setups` có unique `{code:1, version:-1}` và `{status:1}`.
- Không được xảy ra: thiếu unique index của `signals` (mất cơ chế chống trùng).
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS143_indexesCreated`.

### RS-144 Setup `APPROVED` tham chiếu rule đã `ARCHIVED` vẫn quét được
- Ưu tiên: P1 · Loại: Reg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` §7.3 (bất biến theo phiên bản) · Plan: P1 Review Focus 1
- Vai trò: `TRADE_BOT_ADMIN`, `TRADE_BOT_SERVICE`
- Điều kiện trước: chuẩn bị chung (đã chạy `$seedRel`).
- Bước:
  1. Tạo rule `Send-Rs POST /v1/rules $env:RS_TOKEN_ADMIN (Get-RsFx 'rule-sess-all.json')`, kích hoạt `RS_ARCH_SESS@1`, tạo setup `Send-Rs POST /v1/setups $env:RS_TOKEN_ADMIN (Get-RsFx 'setup-scan-arch.json')`, duyệt qua DB, rồi `Invoke-RsMongo "d.rules.updateOne({_id:'RS_ARCH_SESS@1'},{`$set:{status:'ARCHIVED'}})"`.
     → Mong đợi: các lệnh tạo trả 201/200.
  2. `Send-Rs POST /v1/internal/signals/scan $env:RS_TOKEN_SERVICE '{"setups":["RS_SCAN_ARCH"]}'`.
     → Mong đợi: HTTP 200; `RSSCFUSDT` có `status = "NEW_SIGNAL"`.
- Không được xảy ra: `ERROR` hoặc `REF_NOT_FOUND` vì rule đã `ARCHIVED`.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS144_approvedSetupWithArchivedRule`.

### RS-145 Quét quá thời gian trả `SCAN_TIMEOUT`
- Ưu tiên: P1 · Loại: Neg · Chạy với: giả (evaluator chậm)
- Loại chạy: repo
- Spec: `signal.md` §11.1 bước 7 (timeout 30 giây) · Plan: P1 Task 11 (`SCAN_TIMEOUT` 504)
- Vai trò: `TRADE_BOT_SERVICE`
- Điều kiện trước: deadline 200 ms; evaluator chậm 100 ms mỗi cặp; 1 setup × 10 mã.
- Bước:
  1. Gọi scan.
     → Mong đợi: HTTP 200; các cặp đã xong giữ kết quả thật; các cặp còn lại `status = "ERROR"`, `errorCode = "SCAN_TIMEOUT"`; request kết thúc trong deadline + 1 giây; cursor không được ghi cho cặp `ERROR`.
- Không được xảy ra: request treo tới khi xong mọi cặp; ghi signal sau khi đã trả response.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit — `SignalScanCommandServiceTest#deadlineMarksRemainingScanTimeout` | **Agent phải viết trước**.

### RS-146 Hiệu năng quét 20 setup × 100 mã
- Ưu tiên: P2 · Loại: Perf · Chạy với: Testcontainers Mongo
- Loại chạy: repo
- Spec: `signal.md` §Hiệu năng · Plan: P1 Task 11 Step 2 (`@Tag("perf")`)
- Vai trò: không áp dụng
- Điều kiện trước: 100 mã × 3000 nến M15; 20 setup `APPROVED`; `SeriesCache` nóng.
- Bước:
  1. Chạy `mvn verify` có tag `perf`.
     → Mong đợi: một lần quét toàn bộ < 5 giây.
- Không được xảy ra: đọc Mongo cho mỗi cặp khi cache nóng.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit — `SignalScanPerfTest` | **Agent phải viết trước**.

## 9. Theo dõi signal (tracker)

Tracker chạy trong mỗi lần scan và tick cho **mọi** signal chưa kết thúc. Các case dưới đây kích hoạt tracker bằng scan một setup không duyệt: `Send-Rs POST /v1/internal/signals/scan $env:RS_TOKEN_SERVICE '{"setups":["RS_UNKNOWN_CODE"]}'` (gọi là "lệnh kích tracker"). `outcome.r` là R sau phí theo công thức đã chốt ở P1 "Quyết định trong plan" (phí 5 bps, trượt giá 2 bps mỗi chiều, rủi ro tính theo giá vào thực tế); sai số 0.0001. Đọc signal bằng `Invoke-RsMongo "printjson(d.signals.findOne({_id:'<id>'}))"`.

### RS-160 WIN và vẫn theo dõi sau khi `EXPIRED`
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `signal.md` §7.5 (ý nghĩa trạng thái), §11.1 bước 6 · Plan: P1 Task 12
- Vai trò: `TRADE_BOT_SERVICE`
- Điều kiện trước: chuẩn bị chung; `sig_rs_trk_win` (`S = L − 3h`, `signalExpiryBars = 1`).
- Bước:
  1. Chạy lệnh kích tracker.
     → Mong đợi: HTTP 200; kết quả `RS_UNKNOWN_CODE` là `NOT_APPROVED`; `data.updatedSignals >= 1`.
  2. Đọc `sig_rs_trk_win`.
     → Mong đợi: `status = "EXPIRED"`; `outcome.state = "WIN"`; `outcome.entryPrice = 99.8`, `outcome.entryTime = S + 15m`; `outcome.exitPrice = 96`, `outcome.exitTime = S + 30m`; `outcome.r = 1.664973` (chưa phí 1.727273).
- Không được xảy ra: dừng theo dõi khi `EXPIRED`; `r` tính theo `refPrice` 100.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS160_trackWinAfterExpired` | **Agent phải viết trước** `SignalTrackCommandServiceTest#expiredStillTracked`.

### RS-161 LOSS khi chạm SL
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `signal.md` §11.1 bước 6 · Plan: P1 Task 12
- Vai trò: `TRADE_BOT_SERVICE`
- Điều kiện trước: `sig_rs_trk_los`.
- Bước:
  1. Chạy lệnh kích tracker; đọc `sig_rs_trk_los`.
     → Mong đợi: `outcome.state = "LOSS"`; `entryPrice = 100.2`; `exitPrice = 102`; `exitTime = S + 30m`; `outcome.r = −1.078633` (rủi ro 1.8).
- Không được xảy ra: thoát ở close 102.2.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS161_trackLoss`.

### RS-162 Một nến chạm cả SL và TP thì tính SL
- Ưu tiên: P0 · Loại: Bnd · Chạy với: Mongo thật
- Loại chạy: local
- Spec: README §15 (simulator); P1 Task 12 ("nến chạm cả SL và TP → SL")
- Vai trò: `TRADE_BOT_SERVICE`
- Điều kiện trước: `sig_rs_trk_bot` (nến j2 `h=102.5`, `l=95.5`, khung M15 nên không có dữ liệu nhỏ hơn).
- Bước:
  1. Chạy lệnh kích tracker; đọc `sig_rs_trk_bot`.
     → Mong đợi: `outcome.state = "LOSS"`; `entryPrice = 100`; `exitPrice = 102`; `outcome.r = −1.0707`.
- Không được xảy ra: `WIN`.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS162_bothHitSameBarSlWins`.

### RS-163 Khung H1 dùng nến M15 bên trong để biết SL hay TP chạm trước
- Ưu tiên: P1 · Loại: Int · Chạy với: Mongo thật
- Loại chạy: local
- Spec: README §15; P1 Task 12 ("duyệt theo M15 bên trong từng nến kích hoạt")
- Vai trò: `TRADE_BOT_SERVICE`
- Điều kiện trước: `sig_rs_trk_h1a` (TP chạm ở M15 đầu của H1 `Sh+2h`, SL ở M15 thứ hai), `sig_rs_trk_h1b` (ngược lại).
- Bước:
  1. Chạy lệnh kích tracker; đọc `sig_rs_trk_h1a`.
     → Mong đợi: `outcome.state = "WIN"`; `entryPrice = 99.8`, `entryTime = Sh + 1h`; `exitPrice = 96`, `exitTime = Sh + 2h`; `outcome.r = 1.664973`.
  2. Đọc `sig_rs_trk_h1b`.
     → Mong đợi: `outcome.state = "LOSS"`; `exitPrice = 102`, `exitTime = Sh + 2h`; `outcome.r = −1.064209`.
- Không được xảy ra: `h1a` là `LOSS` (chỉ nhìn nến H1 gộp).
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS163_h1UsesInnerM15Order`.

### RS-164 Đang giữ lệnh, nến mở gap qua SL thì thoát ở giá mở
- Ưu tiên: P0 · Loại: Bnd · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `signal.md` §11.1 bước 6; P1 Task 12 (khớp ở **giá mở**, theo backtest.md §12.1)
- Vai trò: `TRADE_BOT_SERVICE`
- Điều kiện trước: `sig_rs_trk_gap` (vào 100 ở j1; j3 mở 103 > SL 102).
- Bước:
  1. Chạy lệnh kích tracker; đọc `sig_rs_trk_gap`.
     → Mong đợi: `outcome.state = "LOSS"`; `exitPrice = 103`; `exitTime = S + 45m`; `outcome.r = −1.57105` (chưa phí −1.5).
- Không được xảy ra: `exitPrice = 102` (khớp ở mức SL khi giá đã gap qua).
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS164_gapWhileOpenExitsAtOpen` | **Agent phải viết trước** `TradeSimulatorTest#gapThroughSlWhileOpen`.

### RS-165 Nến kế tiếp mở vượt SL thì `INVALIDATED`
- Ưu tiên: P0 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `setup.md` §9; `signal.md` §7.5 · Plan: P1 Task 12
- Vai trò: `TRADE_BOT_SERVICE`
- Điều kiện trước: `sig_rs_trk_inv` (j1 mở 102.3 > SL 102).
- Bước:
  1. Chạy lệnh kích tracker; đọc `sig_rs_trk_inv`.
     → Mong đợi: `status = "INVALIDATED"`; `outcome.state = "WAITING"`; `outcome.entryPrice`, `exitPrice`, `exitTime`, `r`, `mfeR`, `maeR` đều `null`.
  2. Chạy lại lệnh kích tracker.
     → Mong đợi: signal không đổi; không bị chuyển sang `EXPIRED` (vừa quá hạn vừa vô hiệu thì `INVALIDATED` thắng); tracker không mô phỏng tiếp.
- Không được xảy ra: vào lệnh ở 102.3 rồi ghi `LOSS`.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS165_invalidatedOnOpenBeyondSl`.

### RS-166 Thoát theo thời gian `TIME_EXIT`
- Ưu tiên: P1 · Loại: Bnd · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `setup.md` §9 (`maxBars`, đóng ở giá đóng cửa) · Plan: P1 Task 12
- Vai trò: `TRADE_BOT_SERVICE`
- Điều kiện trước: `sig_rs_trk_tim` (`maxBars = 8`; j8 close 100.1, j9 close 100.2).
- Bước:
  1. Chạy lệnh kích tracker; đọc `sig_rs_trk_tim`.
     → Mong đợi: `outcome.state = "TIME_EXIT"`; `entryPrice = 100`; `exitPrice = 100.1`, `exitTime` = close của nến j8 (nến vào lệnh j1 là nến 1); `outcome.r = −0.120035`.
- Không được xảy ra: thoát ở close j9 (100.2) hoặc j7 (100).
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS166_timeExit`.

### RS-167 Lệnh đang mở `OPEN` với MFE/MAE
- Ưu tiên: P1 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `signal.md` §7.5 (`mfeR`, `maeR`) · Plan: P1 Task 12 (`simulateOpen`)
- Vai trò: `TRADE_BOT_SERVICE`
- Điều kiện trước: `sig_rs_trk_opn` (nến tín hiệu `L − 30m`; vào 99.9; rủi ro 2.1).
- Bước:
  1. Chạy lệnh kích tracker; đọc `sig_rs_trk_opn`.
     → Mong đợi: `status = "EXPIRED"` (hết 1 nến M15 sau `barTime + 15m`); `outcome.state = "OPEN"`; `entryPrice = 99.9`; `exitPrice = null`; `mfeR = 0.142857` (`(99.9 − 99.6)/2.1`); `maeR = −0.333333` (`(100.6 − 99.9)/2.1`, mang dấu âm); MFE/MAE không trừ phí.
- Không được xảy ra: `WIN`/`LOSS` khi chưa chạm mức nào.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS167_openWithMfeMae`.

### RS-168 Signal vừa tạo giữ `PENDING_ENTRY` và `WAITING`
- Ưu tiên: P1 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `signal.md` §7.5 (điền giá vào khi nến M15 đầu của nến kế tiếp đã đóng) · Plan: P1 Task 11, 12
- Vai trò: `TRADE_BOT_SERVICE`
- Điều kiện trước: `sig_rs_trk_wai` (`barTime = L`).
- Bước:
  1. Chạy lệnh kích tracker; đọc `sig_rs_trk_wai`.
     → Mong đợi: `status = "PENDING_ENTRY"`; `outcome.state = "WAITING"`; `entryPrice = null`.
- Không được xảy ra: điền `entryPrice` từ nến đang chạy.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS168_freshSignalWaiting`.

### RS-169 Signal của setup `DISABLED` vẫn được theo dõi
- Ưu tiên: P1 · Loại: Reg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `signal.md` §11.1 bước 6 ("setup bị `DISABLED` ... vẫn được theo dõi tới khi kết thúc") · Plan: P1 Task 12 Step 2
- Vai trò: `TRADE_BOT_SERVICE`
- Điều kiện trước: `RS_TRK_DIS@1` `DISABLED`; `sig_rs_trk_dis`.
- Bước:
  1. Chạy lệnh kích tracker; đọc `sig_rs_trk_dis`.
     → Mong đợi: kết quả như RS-160: `outcome.state = "WIN"`, `exitPrice = 96`, `outcome.r = 1.664973`.
- Không được xảy ra: bỏ qua vì setup không `APPROVED` hoặc không có trong body.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS169_disabledSetupStillTracked`.

### RS-170 Signal `ENTERED` giữ nguyên trạng thái, kết quả vẫn được cập nhật
- Ưu tiên: P2 · Loại: Reg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `signal.md` §7.5 (`ENTERED`; "theo dõi `outcome` độc lập với `status`"), §11.1 (process-pending chưa làm) · Plan: P1 Task 12
- Vai trò: `TRADE_BOT_SERVICE`
- Điều kiện trước: `sig_rs_trk_ent` (`status = ENTERED`, `outcome.state = OPEN`, vào 99.8).
- Bước:
  1. Chạy lệnh kích tracker; đọc `sig_rs_trk_ent`.
     → Mong đợi: `status = "ENTERED"` (không thành `EXPIRED`); `outcome.state = "WIN"`; `exitPrice = 96`; `outcome.r = 1.664973`.
  2. Tìm endpoint `POST /v1/internal/orders/process-pending`.
     → Mong đợi: HTTP 404 (giai đoạn sau); P1 không có đường nào chuyển signal sang `ENTERED`.
- Không được xảy ra: tracker đổi `ENTERED` thành `EXPIRED`.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS170_enteredStatusKept`.

### RS-171 Phí và trượt giá làm giảm R
- Ưu tiên: P1 · Loại: Bnd · Chạy với: không cần service
- Loại chạy: repo
- Spec: README §15; P1 Task 12 ("trừ phí 2 chiều + trượt giá")
- Vai trò: không áp dụng
- Điều kiện trước: `CostModel(feeBps=5, slippageBps=2)`.
- Bước:
  1. Mô phỏng SELL vào 99.8, SL 102, TP 96, chạm TP.
     → Mong đợi: `r = 1.664973`; với `CostModel(0,0)` `r = 1.727273`.
  2. Mô phỏng LOSS vào 100.2, thoát 102.
     → Mong đợi: `r = −1.078633`; với phí 0 `r = −1.0`.
  3. Mô phỏng BUY vào 100, SL 98, TP 104, chạm TP.
     → Mong đợi: `r = (104 × 0.9998 − 100 × 1.0002 − 204 × 0.0005) / 2 = 1.9286`.
- Không được xảy ra: phí chỉ trừ một chiều.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit — `TradeSimulatorTest#feesAndSlippageReduceR` | **Agent phải viết trước**.

### RS-172 Chạy tracker hai lần không đổi kết quả
- Ưu tiên: P1 · Loại: Reg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `signal.md` §11.0 ("mọi bước đều idempotent") · Plan: P1 Task 12 Step 2
- Vai trò: `TRADE_BOT_SERVICE`
- Điều kiện trước: sau RS-160–RS-170.
- Bước:
  1. Lưu snapshot: `Invoke-RsMongo "printjson(d.signals.find({_id:/^sig_rs_trk_/},{status:1,outcome:1}).sort({_id:1}).toArray())"`.
  2. Chạy lệnh kích tracker hai lần; chụp lại snapshot.
     → Mong đợi: `status` và `outcome` giống hệt bước 1; `data.updatedSignals` của lần chạy thứ hai không tính các signal đã kết thúc.
- Không được xảy ra: `exitTime` hoặc `r` thay đổi.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS172_trackerIdempotent`.

### RS-173 Hai tracker chồng nhau không ghi lùi
- Ưu tiên: P2 · Loại: Int · Chạy với: Testcontainers Mongo
- Loại chạy: repo
- Spec: `signal.md` §11.0 · Plan: P1 Task 12 (ghi có điều kiện `updatedAt`)
- Vai trò: không áp dụng
- Điều kiện trước: signal `OPEN`; tracker A đọc trạng thái cũ, tracker B ghi `WIN` trước.
- Bước:
  1. Cho A ghi sau B.
     → Mong đợi: ghi của A bị bỏ (điều kiện `updatedAt` không khớp); signal giữ `WIN`.
- Không được xảy ra: `WIN` bị ghi đè về `OPEN`.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit — `SignalTrackCommandServiceTest#staleWriteRejected` | **Agent phải viết trước**.

## 10. API đọc signal

### RS-190 Lọc signal theo setup, mã, trạng thái và thời gian
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.7 · Plan: P1 Task 13
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: seed `RS-SIG-LIST`.
- Bước:
  1. `Send-Rs GET '/v1/signals?setup=RS_LIST_A' $env:RS_TOKEN_VIEWER`.
     → Mong đợi: HTTP 200; đúng 3 signal, theo thứ tự `sig_rs_list_3`, `sig_rs_list_2`, `sig_rs_list_1` (`barTime` giảm dần). `setup=RS_LIST_A@1` cho cùng kết quả; `setup=RS_LIST_A@2` trả rỗng.
  2. `Send-Rs GET '/v1/signals?setup=RS_LIST_A&instrument=BINANCE_UM:BTCUSDT' $env:RS_TOKEN_VIEWER`.
     → Mong đợi: `sig_rs_list_1`, `sig_rs_list_3`.
  3. `Send-Rs GET '/v1/signals?setup=RS_LIST_B&status=ENTERED' $env:RS_TOKEN_VIEWER`.
     → Mong đợi: chỉ `sig_rs_list_5`.
  4. `Send-Rs GET '/v1/signals?from=2026-11-03T00:00:00Z&to=2026-11-04T23:59:59Z' $env:RS_TOKEN_VIEWER`.
     → Mong đợi: `sig_rs_list_3`, `sig_rs_list_4` (lọc theo `barTime`).
  5. Kiểm tra một phần tử.
     → Mong đợi: có `setup`, `instrumentId`, `triggerTimeframe`, `barTime`, `side`, `facts`, `plan`, `context`, `status`, `outcome`, `createdByJobRun`, `correlationId`.
- Không được xảy ra: bỏ qua một tham số lọc.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS190_listSignalsFilters` | **Agent phải viết trước** `SignalControllerTest#filters`.

### RS-191 Phân trang danh sách signal
- Ưu tiên: P1 · Loại: Bnd · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13 (phân trang core 1.0.0, `page` từ 0) · Plan: P1 Task 13
- Vai trò: `TRADE_BOT_AI`
- Điều kiện trước: seed `RS-SIG-LIST`.
- Bước:
  1. `Send-Rs GET '/v1/signals?setup=RS_LIST_A&page=0&size=2' $env:RS_TOKEN_AI`.
     → Mong đợi: `sig_rs_list_3`, `sig_rs_list_2`; tổng 3 theo `PageResponse`.
  2. `page=1`.
     → Mong đợi: chỉ `sig_rs_list_1`.
  3. `page=5`.
     → Mong đợi: danh sách rỗng, HTTP 200.
  4. `size=0` hoặc `page=-1`.
     → Mong đợi: HTTP 400 theo quy ước core.
- Không được xảy ra: trang 0 và 1 trùng phần tử (sắp xếp `barTime` giảm dần, `_id` tăng dần).
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS191_listSignalsPaging`.

### RS-192 Lọc signal theo kết quả `outcome`
- Ưu tiên: P1 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: prompt T03 (lọc theo `outcome`); `aijob.md` §13.7 · Plan: P1 Task 13 và "Quyết định trong plan" (chốt 2026-12-06)
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: seed `RS-SIG-LIST`. Tham số `outcome` đã chốt 2026-12-06 (P1 Task 13).
- Bước:
  1. `Send-Rs GET '/v1/signals?setup=RS_LIST_A&outcome=WIN' $env:RS_TOKEN_VIEWER`.
     → Mong đợi: HTTP 200; chỉ `sig_rs_list_1`.
  2. `Send-Rs GET '/v1/signals?outcome=LOSS&from=2026-11-01T00:00:00Z&to=2026-11-30T23:59:59Z' $env:RS_TOKEN_VIEWER`.
     → Mong đợi: `sig_rs_list_5`, `sig_rs_list_2` (theo thứ tự này).
  3. `outcome=WIN&status=EXPIRED&from=2026-11-01T00:00:00Z&to=2026-11-30T23:59:59Z`.
     → Mong đợi: `sig_rs_list_4`, `sig_rs_list_1`.
  4. `outcome=DONE`.
     → Mong đợi: HTTP 400 (giá trị không thuộc enum).
- Không được xảy ra: tham số lạ bị bỏ qua âm thầm mà tài liệu không ghi.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS192_listSignalsByOutcome`.

### RS-193 Đọc một signal và signal không tồn tại
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.7 (`GET /signals/{id}`) · Plan: P1 Task 13 (`SIGNAL_NOT_FOUND`)
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: seed `RS-SIG-LIST`.
- Bước:
  1. `Send-Rs GET /v1/signals/sig_rs_list_1 $env:RS_TOKEN_VIEWER`.
     → Mong đợi: HTTP 200; `data.id` (hoặc `_id`) = `sig_rs_list_1`; `outcome.state = "WIN"`, `outcome.r = 2.0`; `context.htfTrend = "DOWN"`.
  2. `Send-Rs GET /v1/signals/sig_rs_none $env:RS_TOKEN_VIEWER`.
     → Mong đợi: HTTP 404; `errorCode = "SIGNAL_NOT_FOUND"`.
- Không được xảy ra: 500.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS193_getSignalById`.

## 11. Pipeline tick đầy đủ

**Chuẩn bị:** chuẩn bị chung mục 8 (chạy lại `$seedRel`); tắt fixture tuyệt đối (`active:false`); WireMock `RS-WM-KLINES-EMPTY`.

### RS-200 Tick chạy sync, scan, tracker và ghi job context
- Ưu tiên: P0 · Loại: Int · Chạy với: giả (WireMock Binance, Mongo thật)
- Loại chạy: local
- Spec: `signal.md` §11.0 · Plan: P1 Task 13
- Vai trò: `TRADE_BOT_SERVICE`
- Điều kiện trước: chuẩn bị mục 11.
- Bước:
  1. `Send-Rs POST /v1/internal/pipeline/tick $env:RS_TOKEN_SERVICE '{"source":"BINANCE_UM","setups":["RS_SCAN_ENG"]}' @{ 'X-Job-Run-Id' = 'rs-e2e-run-001'; 'X-Correlation-Id' = 'rs-e2e-corr-001' }`.
     → Mong đợi: HTTP 200; `data.asOf`; `data.jobRunId = "rs-e2e-run-001"`; `data.sync` theo marketdata §10.3; `data.scan.results` có `RSSCNUSDT` `NEW_SIGNAL`, `RSSCFUSDT` `NO_SIGNAL`, `RSSCSUSDT` `STALE_DATA`; `data.tracker.updated >= 1` (các `sig_rs_trk_*`).
  2. Đọc signal `RS_SCAN_ENG` trên `RSSCNUSDT`.
     → Mong đợi: `createdByJobRun = "rs-e2e-run-001"`; `correlationId = "rs-e2e-corr-001"`.
  3. Đọc log service của request.
     → Mong đợi: MDC có `jobRunId=rs-e2e-run-001` và `correlationId=rs-e2e-corr-001`.
- Không được xảy ra: tracker chỉ chạy cho `RS_SCAN_ENG` (phải chạy cả `sig_rs_trk_*`).
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS200_tickFullPipeline`.

### RS-201 Tick lần hai không sinh signal mới
- Ưu tiên: P0 · Loại: Reg · Chạy với: giả (WireMock, Mongo thật)
- Loại chạy: local
- Spec: `signal.md` §11.0 (idempotent, retry giữ `Idempotency-Key`) · Plan: P1 Task 13 Step 1
- Vai trò: `TRADE_BOT_SERVICE`
- Điều kiện trước: ngay sau RS-200, cùng mốc 15 phút.
- Bước:
  1. Gọi lại tick của RS-200 kèm `Idempotency-Key: rs-e2e-idem-001`.
     → Mong đợi: HTTP 200; `RSSCNUSDT` `NO_NEW_BAR`; `data.tracker.updated >= 0`.
  2. Đếm signal `RS_SCAN_ENG`.
     → Mong đợi: vẫn 1.
- Không được xảy ra: signal thứ hai; HTTP 409 vì `Idempotency-Key`.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS201_tickTwiceNoDuplicate`.

### RS-202 Lỗi scan của từng cặp không làm tick trả 503
- Ưu tiên: P1 · Loại: Neg · Chạy với: giả (WireMock, Mongo thật)
- Loại chạy: local
- Spec: `signal.md` §11.0 ("Lỗi riêng của scan ... không làm request trả 503") · Plan: P1 Task 13
- Vai trò: `TRADE_BOT_SERVICE`
- Điều kiện trước: chuẩn bị mục 11.
- Bước:
  1. `Send-Rs POST /v1/internal/pipeline/tick $env:RS_TOKEN_SERVICE '{"source":"BINANCE_UM","setups":["RS_UNKNOWN_CODE","RS_SCAN_H1"]}'`.
     → Mong đợi: HTTP 200; `RS_UNKNOWN_CODE` `NOT_APPROVED`; `RSSCGUSDT` `DATA_GAP`; không có header/response 503.
  2. Gọi không có `X-Job-Run-Id`.
     → Mong đợi: HTTP 200; signal mới (nếu có) có `createdByJobRun = null`; `data.jobRunId = null`.
- Không được xảy ra: 503 hoặc 500.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS202_scanErrorsNot503`.

### RS-203 Sync lỗi thì tick trả 503 theo quy tắc sync
- Ưu tiên: P1 · Loại: Neg · Chạy với: giả (WireMock `RS-WM-KLINES-500`)
- Loại chạy: repo
- Spec: `signal.md` §11.0 ("503 theo đúng quy tắc của sync ở 10.3") · Plan: P1 Task 13 Step 1
- Vai trò: `TRADE_BOT_SERVICE`
- Điều kiện trước: WireMock trả 500 cho mọi klines; các mã cần bù dữ liệu.
- Bước:
  1. Gọi tick.
     → Mong đợi: HTTP 503 đúng điều kiện của marketdata §10.3 (xem case MD tương ứng ở `10-marketdata.md`); khi sync không rơi vào điều kiện 503 thì scan và tracker vẫn chạy.
- Không được xảy ra: 503 do lỗi scan.
- Dọn dẹp: reset WireMock.
- Tự động hoá: JUnit — `PipelineTickCommandServiceTest#sync503Propagates` | **Agent phải viết trước**.

### RS-204 Hai tick chạy chồng
- Ưu tiên: P1 · Loại: Int · Chạy với: giả (WireMock trễ 5 s)
- Loại chạy: repo
- Spec: `signal.md` §11.0 · Plan: P1 Review Focus 3
- Vai trò: `TRADE_BOT_SERVICE`
- Điều kiện trước: tick 1 bị giữ ở bước sync; tick 2 (retry cùng `X-Job-Run-Id`) chạy song song.
- Bước:
  1. Cho hai tick chạy tới hết.
     → Mong đợi: tổng 1 signal mỗi `(setup, mã, barTime)`; `scan_cursors.lastEvaluatedBar` không lùi; outcome không bị ghi lùi.
- Không được xảy ra: 2 signal; cursor về giá trị cũ.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit — `PipelineTickOverlapTest` | **Agent phải viết trước**.

### RS-205 Ngân sách thời gian của tick
- Ưu tiên: P2 · Loại: Bnd · Chạy với: giả (sync và scan chậm)
- Loại chạy: repo
- Spec: `signal.md` §11.0 (90 giây = sync 60 + scan 30) · Plan: P1 Task 13
- Vai trò: `TRADE_BOT_SERVICE`
- Điều kiện trước: clock/độ trễ điều khiển được; deadline thu nhỏ theo tỉ lệ.
- Bước:
  1. Sync chậm quá deadline sync.
     → Mong đợi: sync bị cắt ở deadline của nó; scan vẫn có đủ ngân sách riêng; response trước 90 giây (theo tỉ lệ).
  2. Scan chậm quá deadline.
     → Mong đợi: phần còn lại `SCAN_TIMEOUT` (RS-145); tracker vẫn chạy.
- Không được xảy ra: request vượt tổng ngân sách.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit — `PipelineTickCommandServiceTest#budgets` | **Agent phải viết trước**.

### RS-206 E2E: tick tạo signal rồi cập nhật kết quả sau 4 nến
- Ưu tiên: P0 · Loại: Int · Chạy với: Testcontainers + WireMock + clock điều khiển
- Loại chạy: repo
- Spec: `signal.md` §11.0, §11.1 · Plan: P1 Task 13 Step 2 (`e2e/SignalPipelineE2ETest.java`)
- Vai trò: `TRADE_BOT_SERVICE`
- Điều kiện trước: coin `READY`; setup `APPROVED` tạo thẳng trong DB; fixture có mẫu khớp ở nến cuối.
- Bước:
  1. Tick.
     → Mong đợi: `GET /v1/signals` có 1 signal `PENDING_ENTRY`, `outcome.state = WAITING`.
  2. Đẩy clock 4 nến M15, WireMock trả 4 nến mới; tick.
     → Mong đợi: `outcome.entryPrice` được điền; `outcome.state` thành `OPEN` hoặc kết quả cuối theo dữ liệu; `status = EXPIRED` khi quá `signalExpiryBars`.
- Không được xảy ra: signal thứ hai cho cùng nến.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit — `SignalPipelineE2ETest` | **Agent phải viết trước** theo plan Task 13; chạy `mvn -Dtest=SignalPipelineE2ETest verify`.

### RS-207 Tick với danh sách setup rỗng (hồi quy P0)
- Ưu tiên: P2 · Loại: Reg · Chạy với: giả (WireMock, Mongo thật)
- Loại chạy: local
- Spec: `signal.md` §11.0 · Plan: P0 (tick chỉ sync), P1 Task 13
- Vai trò: `TRADE_BOT_SERVICE`
- Điều kiện trước: chuẩn bị mục 11.
- Bước:
  1. `Send-Rs POST /v1/internal/pipeline/tick $env:RS_TOKEN_SERVICE '{"source":"BINANCE_UM","setups":[]}'`.
     → Mong đợi: HTTP 200; `data.scan.results = []`; `data.tracker` có mặt; `data.sync` như P0.
  2. Gửi body chỉ có `{"source":"BINANCE_UM"}`.
     → Mong đợi: HTTP 200 hoặc 400 rõ ràng (không 500); ghi nhận hành vi.
- Không được xảy ra: 500 khi thiếu `setups`.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS207_tickEmptySetups`.

## 12. Bảo mật

### RS-220 Không có token trả 401 trên mọi endpoint nhóm 20
- Ưu tiên: P0 · Loại: Sec · Chạy với: Keycloak thật
- Loại chạy: local
- Spec: `security.md` §14 · Plan: P1 Global Constraints (quyền)
- Vai trò: không token
- Điều kiện trước: không.
- Bước:
  1. Gọi `Send-Rs <method> <path> ''` cho từng endpoint: `GET /v1/catalog/rule-types`, `GET /v1/catalog/concepts`, `GET /v1/catalog/exit-types`, `GET /v1/rules`, `GET /v1/rules/RS_BEAR_ENGULFING/versions/1`, `POST /v1/rules`, `POST /v1/rules/validate`, `POST /v1/rules/RS_BEAR_ENGULFING/versions/1/activate`, `POST /v1/rules/preview`, `GET /v1/setups`, `GET /v1/setups/RS_SELL_ENG/versions/1`, `POST /v1/setups`, `POST /v1/setups/validate`, `POST /v1/setups/estimate-signals`, `GET /v1/signals`, `GET /v1/signals/sig_rs_list_1`, `POST /v1/internal/signals/scan`, `POST /v1/internal/pipeline/tick` (body `{}` cho POST).
     → Mong đợi: mọi lần HTTP 401 theo envelope lỗi core; không có dữ liệu nghiệp vụ trong body.
- Không được xảy ra: 200, 400 (validate chạy trước xác thực) hoặc 500.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS220_noTokenUnauthorized` | **Agent phải viết trước** test 401 cho mỗi controller (`be-keycloak-authorization-rules.md`).

### RS-221 Quyền ghi nháp chỉ cho ADMIN và AI
- Ưu tiên: P0 · Loại: Sec · Chạy với: Keycloak thật
- Loại chạy: local
- Spec: `aijob.md` §13.2; `security.md` §14 · Plan: P1 (`Permissions.DRAFT_WRITE`)
- Vai trò: VIEWER, OPERATOR, SERVICE, ADMIN, AI
- Điều kiện trước: sau RS-012.
- Bước:
  1. Với `POST /v1/rules` (body `rule-bear-pin.json` đổi code thành `RS_PERM_<role>`), `POST /v1/rules/validate`, `POST /v1/rules/RS_BEAR_ENGULFING/versions/1/activate`, `POST /v1/setups`, `POST /v1/setups/validate`: gọi bằng `RS_TOKEN_VIEWER`, `RS_TOKEN_OPERATOR`, `RS_TOKEN_SERVICE`.
     → Mong đợi: HTTP 403 mọi lần; không tạo document.
  2. Gọi các endpoint trên bằng `RS_TOKEN_ADMIN` và `RS_TOKEN_AI`.
     → Mong đợi: 201 (tạo) hoặc 200 (validate, activate).
- Không được xảy ra: OPERATOR tạo được rule; SERVICE tạo được setup.
- Dọn dẹp: `Invoke-RsMongo "d.rules.deleteMany({code:/^RS_PERM_/}); d.setups.deleteMany({code:/^RS_PERM_/})"`.
- Tự động hoá: JUnit E2E — `RS221_draftWritePermissions`.

### RS-222 Quyền đọc: VIEWER và AI được, SERVICE không
- Ưu tiên: P1 · Loại: Sec · Chạy với: Keycloak thật
- Loại chạy: local
- Spec: `security.md` §14 · Plan: P1 (`Permissions.READ = hasAnyRole('TRADE_BOT_VIEWER','TRADE_BOT_AI')`)
- Vai trò: VIEWER, OPERATOR, ADMIN, AI, SERVICE
- Điều kiện trước: seed `RS-SIG-LIST`.
- Bước:
  1. Gọi `GET /v1/catalog/rule-types`, `GET /v1/rules`, `GET /v1/setups`, `GET /v1/signals`, `POST /v1/rules/preview` (body RS-050), `POST /v1/setups/estimate-signals` (body RS-117) bằng VIEWER, OPERATOR, ADMIN, AI.
     → Mong đợi: HTTP 200 mọi lần (OPERATOR, ADMIN có VIEWER qua group).
  2. Gọi các endpoint trên bằng SERVICE.
     → Mong đợi: HTTP 403.
- Không được xảy ra: SERVICE đọc được dữ liệu nghiệp vụ qua API công khai.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS222_readPermissions`.

### RS-223 Quyền scan: SERVICE và ADMIN
- Ưu tiên: P0 · Loại: Sec · Chạy với: Keycloak thật
- Loại chạy: local
- Spec: `signal.md` §11.1 (role `TRADE_BOT_SERVICE` hoặc `TRADE_BOT_ADMIN`) · Plan: P1 Task 11 (`SERVICE_OR_ADMIN`)
- Vai trò: tất cả
- Điều kiện trước: không.
- Bước:
  1. `Send-Rs POST /v1/internal/signals/scan <token> '{"setups":["RS_UNKNOWN_CODE"]}'` với VIEWER, OPERATOR, AI.
     → Mong đợi: HTTP 403.
  2. Với SERVICE và ADMIN.
     → Mong đợi: HTTP 200.
- Không được xảy ra: AI gọi được `/v1/internal/**`.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS223_scanPermissions`.

### RS-224 Quyền tick chỉ SERVICE
- Ưu tiên: P0 · Loại: Sec · Chạy với: Keycloak thật, WireMock
- Loại chạy: local
- Spec: `signal.md` §11.0 (role `TRADE_BOT_SERVICE`) · Plan: P1 Task 13
- Vai trò: tất cả
- Điều kiện trước: chuẩn bị mục 11.
- Bước:
  1. `Send-Rs POST /v1/internal/pipeline/tick <token> '{"source":"BINANCE_UM","setups":[]}'` với VIEWER, OPERATOR, ADMIN, AI.
     → Mong đợi: HTTP 403.
  2. Với SERVICE.
     → Mong đợi: HTTP 200.
- Không được xảy ra: ADMIN gọi được tick.
- Dọn dẹp: không cần.
- Tự động hoá: JUnit E2E — `RS224_tickPermissions`.

### RS-225 Token sai chữ ký hoặc hết hạn
- Ưu tiên: P1 · Loại: Sec · Chạy với: Keycloak thật
- Loại chạy: local
- Spec: `security.md` §14 · Plan: P1 Global Constraints
- Vai trò: token hỏng
- Điều kiện trước: lấy một token hết hạn từ biến `RS_TOKEN_EXPIRED` (nếu có); tạo token sai chữ ký bằng cách đổi ký tự cuối của `RS_TOKEN_ADMIN` trong biến tạm `$bad`.
- Bước:
  1. `Send-Rs POST /v1/rules/preview $bad (New-RsPreview 'BINANCE_UM:RSENGUSDT' '{"kind":"ATOMIC","evaluator":"SESSION_TIME","timeframe":"M15","params":{"hoursUtc":[8]}}')`.
     → Mong đợi: HTTP 401.
  2. Lặp lại với `$env:RS_TOKEN_EXPIRED`.
     → Mong đợi: HTTP 401.
- Không được xảy ra: ghi token vào log hoặc run log.
- Dọn dẹp: `Remove-Variable bad`.
- Tự động hoá: JUnit E2E — `RS225_invalidToken401`.

### RS-226 AI job guard trên API rule/setup
- Ưu tiên: P2 · Loại: Sec · Chạy với: Keycloak thật
- Loại chạy: local
- Spec: `aijob.md` §13.8 (`AiJobGuardFilter`, P3) · Plan: P3 (ngoài P1)
- Vai trò: `TRADE_BOT_AI`
- Điều kiện trước: **BLOCKED cho tới khi P3 bật `AiJobGuardFilter`**. Có AI job `DONE` id `aij_rs_done`.
- Bước:
  1. `Send-Rs POST /v1/rules $env:RS_TOKEN_AI (Get-RsFx 'rule-bear-pin.json') @{ 'X-AI-Job-Id' = 'aij_rs_done' }`.
     → Mong đợi: HTTP 403; `errorCode` `AI_JOB_NOT_RUNNING` (tiền tố theo `TradeBotErrorCode`).
  2. `Send-Rs POST /v1/internal/signals/scan $env:RS_TOKEN_AI '{"setups":[]}' @{ 'X-AI-Job-Id' = 'aij_rs_running' }`.
     → Mong đợi: HTTP 403 (role và guard đều chặn).
- Không được xảy ra: rule được tạo dưới job đã kết thúc.
- Dọn dẹp: không cần.
- Tự động hoá: chuyển sang nhóm 40 khi P3 xong.

## Câu hỏi mở

Không còn câu hỏi mở: cả 18 câu đã chốt (RS-Q3, Q5, Q6, Q7, Q9 chốt trước; RS-Q1, Q2, Q4, Q8, Q10–Q18 chốt 2026-12-06). Bảng giữ lại để truy vết.

| Mã | Câu hỏi | Case bị ảnh hưởng | Trạng thái |
|---|---|---|---|
| RS-Q1 | Preview `spec.kind = RULE`: `rule` là `Node {alias, rule}` hay chỉ `Spec`? Khung kích hoạt lấy từ đâu khi node không ghi `timeframe` hoặc ghi khung lớn hơn M15? Facts có tiền tố alias gốc (`root.`/`x.`) không? `ref` tới phiên bản không tồn tại trả 400 `REF_NOT_FOUND` hay 404 `RULE_NOT_FOUND`? | RS-050–RS-084, RS-090 | Đã chốt 2026-12-06: `rule` là `Node`; facts có tiền tố alias gốc (preview `RULE`), bỏ alias gốc với `ref`/`SETUP`; khung mặc định M15; `ref` thiếu → 400 `REF_NOT_FOUND`. |
| RS-Q2 | `from`/`to` của preview và estimate bao gồm hai đầu không, và so theo open time hay close time của nến? | RS-050 (`barsScanned`), RS-092, RS-118 | Đã chốt 2026-12-06: open time, gồm cả hai đầu. |
| RS-Q3 | Lỗi của `POST /setups` và `/setups/validate` dùng `TRADE_BOT_SETUP_VALIDATION_FAILED` hay `TRADE_BOT_RULE_VALIDATION_FAILED`? Đường dẫn `field` cho tham số thoát là `sl.lookbackBars` (§8.6) hay `stopLoss.lookbackBars`? | RS-040–RS-043, RS-113 | Đã chốt 2026-12-06: mọi lỗi của `/setups` dùng `TRADE_BOT_SETUP_VALIDATION_FAILED`; `field` theo §8.6 (`sl.*`, `tp.*`, `exit.maxBars`). Ghi ở P1 "Quyết định trong plan"; case đã cập nhật. |
| RS-Q4 | Mã lỗi khi estimate vượt 100 mã, vượt 365 ngày, quá 60 giây; mã không tồn tại trong `instruments` trả gì? | RS-118, RS-119 | Đã chốt 2026-12-06: `ESTIMATE_RANGE_TOO_LARGE` 400, `ESTIMATE_TIMEOUT` 504, `INSTRUMENT_NOT_FOUND` 404. |
| RS-Q5 | `SCAN_TIMEOUT`: request trả 200 với cặp còn lại `ERROR` (lý do `SCAN_TIMEOUT` nằm ở trường nào?), hay cả request trả 504? Plan ghi cả hai. | RS-145, RS-205 | Đã chốt 2026-12-06: HTTP 200, cặp còn lại `status=ERROR`, `errorCode=SCAN_TIMEOUT`. Ghi ở P1 "Quyết định trong plan"; case đã cập nhật. |
| RS-Q6 | `GET /signals`: có lọc `outcome` như prompt T03 yêu cầu không? Tham số `setup` nhận `CODE` hay `CODE@v`? Thứ tự sắp xếp mặc định (cần ổn định để phân trang)? | RS-190–RS-192 | Đã chốt 2026-12-06: có `outcome=`; `setup` nhận `CODE` hoặc `CODE@v`; sắp xếp `barTime` giảm dần, `_id` tăng dần. Ghi ở P1 "Quyết định trong plan"; case đã cập nhật. |
| RS-Q7 | Công thức R có phí và trượt giá; dấu của `mfeR`/`maeR`; `maxBars` đếm từ nến vào lệnh (tính là nến 1) hay từ nến sau đó? | RS-160–RS-171 | Đã chốt 2026-12-06: R sau phí theo công thức trượt giá + phí hai chiều; `mfeR` ≥ 0, `maeR` ≤ 0, không trừ phí; nến vào lệnh là nến 1 của `maxBars`. Ghi ở P1 "Quyết định trong plan"; case đã cập nhật. |
| RS-Q8 | Khi `INVALIDATED`: `outcome.state` là gì, `r = 0` hay `null`? Nếu signal vừa quá hạn vừa bị vô hiệu thì `INVALIDATED` hay `EXPIRED` thắng? | RS-165 | Đã chốt 2026-12-06: `outcome.state = WAITING`, các trường còn lại null; `INVALIDATED` thắng `EXPIRED`. |
| RS-Q9 | Spec chưa định nghĩa: `level`/`zoneTop`/`zoneBottom` của vùng pivot và pivot có tính đỉnh bằng nhau không; `wickRatio` của pin bar; `slopeAtr` của `MA_SLOPE`; đơn vị `atrPct`, cách tính `percentile`; công thức warmup của `MA_MA`, `VOL_REGIME`, `HTF_TREND`. | RS-021, RS-052, RS-056, RS-062, RS-064 | Đã chốt 2026-12-06: logic đơn giản cho ATR, pivot, vùng, engulfing, pin bar, slope, HTF, VOL, warmup. Ghi ở P1 "Quyết định trong plan"; case đã cập nhật. |
| RS-Q10 | `context.htfTrend`/`volRegime` khi coin chưa đủ dữ liệu D1 (fixture chỉ 2 ngày): `null`, `"UNKNOWN"` hay bỏ khoá? | RS-130 | Đã chốt 2026-12-06: `UNKNOWN` cho cả `htfTrend` và `volRegime`. |
| RS-Q11 | "grace mặc định 3 phút, làm tròn theo nến" nghĩa là gì: grace được làm tròn lên 15 phút, hay chỉ dùng `floor15(now)`? | RS-136 | Đã chốt 2026-12-06: đúng công thức, grace 3 phút không làm tròn. |
| RS-Q12 | P1 không có API lưu trữ rule (`ARCHIVED`); kích hoạt rule `ARCHIVED` có được không? | RS-144 | Đã chốt 2026-12-06: kích hoạt `ARCHIVED` → 409 `RULE_STATE_INVALID` (RS-018). |
| RS-Q13 | Trong `GROUP AND` dừng sớm, `nodes[].count` của con phía sau đếm trên các nến đã đánh giá hay toàn bộ cửa sổ? | RS-080 | Đã chốt 2026-12-06: đếm theo phễu. |
| RS-Q14 | `aijob.md` §13.2 còn `GET /setups/{code}/live-vs-backtest`, §13.1 còn `GET /catalog/criteria-defaults`; plan P1 đẩy sang P2. Xác nhận hai endpoint này không thuộc phạm vi kiểm của nhóm 20. | — | Đã chốt 2026-12-06: ngoài nhóm 20. |
| RS-Q15 | Tick không có `X-Job-Run-Id` thì `jobRunId` trong response là `null` hay id tự sinh? | RS-202 | Đã chốt 2026-12-06: `jobRunId = null`. |
| RS-Q16 | Body của `POST /rules/validate` giống `POST /rules` hay chỉ `{spec}`? `data.facts` trả đường dẫn đầy đủ hay tên fact? Evaluator không tồn tại trả mã lỗi gì (`PARAM_INVALID`?). | RS-020, RS-021, RS-045 | Đã chốt 2026-12-06: body giống `POST /rules`; facts đường dẫn đầy đủ; evaluator lạ → `PARAM_INVALID` `<alias>.evaluator`. |
| RS-Q17 | Preview `SETUP` gặp match bị rào chắn loại: vẫn liệt kê không có `plan` hay bỏ khỏi `matches`? | RS-091 (không dùng guard), RS-117 bước 3 (kiểm qua estimate) | Đã chốt 2026-12-06: bỏ khỏi `matches`, thêm `rejectedByGuard` (RS-098). |
| RS-Q18 | Kết quả `NOT_APPROVED` có trường `instrument` không, và `setup` ghi `CODE` hay `CODE@?`? | RS-139 | Đã chốt 2026-12-06: một phần tử mỗi code, không `instrument`, không `@version`. |
## Mục spec chưa phủ

- `aijob.md` §13.1 `GET /catalog/criteria-defaults` và `GET /instruments` (nhóm 10), §13.2 `GET /setups/{code}/live-vs-backtest`: P2 hoặc nhóm khác (phạm vi đã chốt, RS-Q14).
- `setup.md` API-001 `GET /v1/setups/summary` và duyệt/tắt setup §13.3: P2, nhóm 30/40.
- `rule.md` §8.6 search space qua API: chỉ phủ ở mức repo (RS-044) vì experiment thuộc P2.
- `signal.md` `POST /v1/internal/orders/process-pending` và chuyển `ENTERED`: giai đoạn sau; RS-170 chỉ kiểm tracker không đụng `ENTERED`.
- `AiJobGuardFilter` (§13.8): RS-226 BLOCKED tới P3.
