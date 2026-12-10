# Tradebot – Rule engine (rule)

- Ngày: 2026-12-03 (phần của spec service [README.md](README.md))
- Trạng thái: **chờ duyệt**
- Phạm vi: Collection `rules`; bộ evaluator; rule ghép; compile và kiểm tra; đường dẫn tham số.
- Phụ thuộc: `marketdata` (đọc nến khi xem trước rule).
- Quy ước: **[Đã chốt]** chủ dự án đã quyết; **[Đề xuất]** người thiết kế tự quyết.
- Số mục giữ nguyên để tham chiếu `§` không đổi.

---

### 7.3 `rules`
Mỗi document là một phiên bản. Không sửa đè phiên bản đã có.
```json
{
  "_id": "TOUCH_RES_PIVOT@1",
  "code": "TOUCH_RES_PIVOT",
  "version": 1,
  "name": "Chạm kháng cự (pivot)",
  "description": "Giá chạm vùng kháng cự hình thành từ pivot high đã xác nhận",
  "concepts": ["resistance", "level_touch"],
  "status": "DRAFT | ACTIVE | ARCHIVED",
  "origin": { "by": "AI | USER", "experimentId": "exp_..." },
  "spec": {
    "kind": "ATOMIC",
    "evaluator": "PIVOT_LEVEL_TOUCH",
    "params": { "levelType": "RESISTANCE", "pivotLeft": 3, "pivotRight": 3,
                "lookbackBars": 200, "minTouches": 2, "zoneWidthAtr": 0.3, "touchMode": "WICK" }
  },
  "createdAt": "...", "createdBy": "trade-bot-ai"
}
```
Các loại `spec.kind`:
- `ATOMIC`: `{ evaluator, params, timeframe? }`
- `GROUP`: `{ operator: AND|OR, children: [Node] }`
- `NOT`: `{ child: Node }`
- `SEQUENCE`: `{ steps: [{ alias, rule: Node, withinBars }] }`
- `REF`: `{ ref: code, version, paramOverrides?: {...}, timeframe? }`

`Node = { alias, rule: Spec }`. **Mọi node trong cây phải có `alias` duy nhất**, vì alias được dùng để đặt tên facts và đường dẫn tham số.

**Ba tầng, không nhân bản rule theo tham số:**
1. **Evaluator** (code Java, cố định): ví dụ `CANDLE_ENGULFING`. Mỗi loại logic chỉ có một evaluator.
2. **Rule** (document trong `rules`, không bắt buộc): một **bộ tham số mặc định có tên** để tái sử dụng, ví dụ `BEAR_ENGULFING` = `CANDLE_ENGULFING` + `{direction: BEAR, minBodyRatio: 1.2}`. Chỉ tạo rule khi muốn đặt tên và dùng lại ở nhiều setup.
3. **Node trong setup**: viết thẳng `ATOMIC` (inline), hoặc dùng `REF` tới một rule kèm `paramOverrides`.

Các biến thể tham số do walk-forward dò ra **không tạo rule mới**. Chúng chỉ nằm trong `searchSpace` của lần chạy, và khi duyệt thì nằm trong overrides của phiên bản setup.

Index: `{ code: 1, version: -1 }` unique, `{ concepts: 1, status: 1 }`.

## 8. Rule engine

### 8.1 Hợp đồng
```java
public interface Rule {
    String alias();
    Timeframe timeframe();                       // khung của node; mặc định là triggerTimeframe
    int warmupBars();                            // số nến cần có trước khi đánh giá được
    RuleResult evaluate(EvalContext ctx, int triggerIndex);
}
public record RuleResult(boolean matched, Facts facts) {}
public record EvalContext(InstrumentInfo instrument, MultiSeries series, IndicatorCache indicators) {}
```
- `triggerIndex` là chỉ số của nến trên khung kích hoạt. Thời điểm đánh giá `T = closeTime(trigger bar)`.
- **Ánh xạ sang khung khác:** với node có khung X, engine dùng nến X **cuối cùng có `closeTime <= T`**. Nếu nến X đó thiếu dữ liệu M15 bên trong (chưa đủ) thì node trả `NO` và ghi nhận `DATA_GAP`.
- **Rule chỉ được đọc dữ liệu tới chỉ số đã ánh xạ.** Ràng buộc này được kiểm chứng bằng test truncation, xem mục 15.

### 8.2 Facts
- Mỗi node đặt facts dưới alias của chính nó, ghép theo đường dẫn: `rej.touch.level`, `rej.rev.pin.high`.
- Mọi fact đều là số (double) hoặc enum dạng chuỗi.
- `SEQUENCE` thêm `<alias>.index` và `<alias>.time` cho từng bước.

### 8.3 Rule ghép
- `GROUP AND`: tất cả con khớp. Dừng ngay khi gặp con không khớp. Facts được gộp lại.
- `GROUP OR`: lấy con **đầu tiên** khớp theo thứ tự khai báo, kèm facts của con đó.
- `NOT`: khớp khi con không khớp. Không sinh facts.
- `SEQUENCE`: bước cuối phải khớp tại `triggerIndex`. Mỗi bước `k > 0` có `withinBars = W`, nghĩa là bước `k-1` phải khớp tại một chỉ số `j` thuộc `[idx_k − W, idx_k]` (cho phép trùng nến khi `W = 0`). Engine dò từ gần nhất về xa. `withinBars` luôn **tính theo nến của khung kích hoạt**. **[Đề xuất]**
- Đệ quy kiểm tra vòng tham chiếu (`REF` lặp vòng) ngay lúc compile.

### 8.4 Bộ rule gốc tối thiểu **[Đã chốt: bộ tối thiểu]**
Mọi tham số có thứ nguyên giá đều tính theo **ATR hoặc %**, không dùng số điểm cố định. ATR mặc định là ATR(14) trên khung của node.

| Evaluator | Khái niệm | Tham số (khoảng hợp lệ) | Facts |
|---|---|---|---|
| `PIVOT_LEVEL_TOUCH` | `resistance` / `support`, `level_touch` | `levelType` RESISTANCE/SUPPORT; `pivotLeft` 2–10; `pivotRight` 2–10; `lookbackBars` 50–500; `minTouches` 1–4; `zoneWidthAtr` 0.1–1.0; `touchMode` WICK/CLOSE | `level`, `zoneTop`, `zoneBottom`, `touches`, `distanceAtr` |
| `CANDLE_ENGULFING` | `reversal_bearish` / `reversal_bullish` | `direction` BEAR/BULL; `minBodyRatio` 1.0–2.0 (thân nến này / thân nến trước); `minBodyAtr` 0.2–1.5 | `open`, `high`, `low`, `close`, `bodyAtr` |
| `CANDLE_PIN_BAR` | `reversal_bearish` / `reversal_bullish` | `direction`; `minWickBodyRatio` 1.5–5; `maxBodyRangeRatio` 0.1–0.4; `minRangeAtr` 0.5–3 | `open`, `high`, `low`, `close`, `wickRatio` |
| `RSI_THRESHOLD` | `momentum`, `overbought` / `oversold` | `period` 7–21; `op` GT/LT/CROSS_ABOVE/CROSS_BELOW; `value` 10–90 | `rsi` |
| `PRICE_MA` | `trend`, `ma_cross` | `maType` SMA/EMA; `period` 5–200; `mode` ABOVE/BELOW/CROSS_ABOVE/CROSS_BELOW; `crossMode` CLOSE/CANDLE (chỉ bắt buộc khi CROSS_*); `minDistanceAtr` 0–1 | `ma`, `distanceAtr` |
| `MA_MA` | `trend`, `ma_cross` | `maType`; `fastPeriod` 5–100; `slowPeriod` 20–300 (phải > `fastPeriod`); `mode` FAST_ABOVE/FAST_BELOW/FAST_CROSS_ABOVE/FAST_CROSS_BELOW | `maFast`, `maSlow`, `gapAtr` |
| `MA_SLOPE` | `trend` | `maType`; `period` 5–200; `slopeBars` 3–20; `direction` UP/DOWN; `minSlopeAtr` 0–1 | `ma`, `slopeAtr` |

**[r2]** `MA_RELATION` cũ được tách thành ba evaluator để mỗi evaluator chỉ có tham số có nghĩa. Tham số chỉ dùng cho một vài `mode` (như `crossMode`) được khai báo bằng `if/then` trong JSON Schema.

**Định nghĩa "cắt" của `PRICE_MA`** (với CROSS_ABOVE; CROSS_BELOW làm đối xứng):
- `crossMode = CLOSE`: `close[i−1] <= ma[i−1]` và `close[i] > ma[i]`. Giá đóng cửa vượt từ dưới lên trên MA giữa hai nến liên tiếp.
- `crossMode = CANDLE`: `open[i] < ma[i]` và `close[i] > ma[i]`. Bản thân cây nến cắt xuyên qua MA, mở dưới và đóng trên.
- `minDistanceAtr`: nếu lớn hơn 0 thì `close[i]` phải nằm cách MA ít nhất `minDistanceAtr × ATR`, để loại các lần cắt hời hợt chỉ vượt MA một chút.

Ví dụ node "nến H1 cắt lên trên MA20":
```json
{ "alias": "x20", "rule": { "kind": "ATOMIC", "evaluator": "PRICE_MA", "timeframe": "H1",
  "params": { "maType": "SMA", "period": 20, "mode": "CROSS_ABOVE", "crossMode": "CANDLE", "minDistanceAtr": 0.1 } } }
```

**Quy tắc chống nhìn trước của pivot:** một pivot high tại nến `p` chỉ được tính là đã xác nhận khi đã có thêm `pivotRight` nến đóng sau nó, tức là chỉ dùng được ở các nến có chỉ số `>= p + pivotRight`.

**Cách xác định vùng kháng cự:** gom các pivot nằm cách nhau không quá `zoneWidthAtr`. Vùng có số pivot `>= minTouches` thì hợp lệ. Nến được coi là "chạm" khi `high >= zoneBottom` và `close <= zoneTop` (chế độ WICK), hoặc khi `close` nằm trong vùng (chế độ CLOSE). Với SUPPORT thì làm đối xứng.

Mỗi evaluator khai báo trong code: tên, các khái niệm, **JSON Schema của params** (có min, max, step gợi ý), danh sách facts và hàm tính `warmupBars`. Catalog API được sinh tự động từ phần khai báo này.

### 8.5 Compile và kiểm tra
`RuleCompiler`: chuyển document thành cây `Rule`, có cache theo `code@version` cộng hash của overrides. Các bước kiểm tra:
1. Params đúng schema của evaluator và nằm trong khoảng hợp lệ.
2. Alias duy nhất trong toàn cây.
3. Không có vòng tham chiếu.
4. Khung của node phải lớn hơn hoặc bằng `triggerTimeframe`.
5. Mọi `fact` mà SL/TP tham chiếu phải tồn tại trong danh sách facts có thể sinh ra.
6. `side = SELL` thì mọi mã trong universe phải có `allowShort`.
7. `warmupBars` của cả cây nằm trong lượng dữ liệu hiện có.

Lỗi trả về theo envelope của core 1.0.0 (`docs/standards/specs/2026-12-03-core-lib-starters-design.md` mục 5). Cây rule sai thì ném `ValidationException(TradeBotErrorCode.RULE_VALIDATION_FAILED, errors)`; handler của core đưa danh sách lỗi vào `data` của envelope 400 (thay đổi core-common, xem [core-common](../../../../standards/specs/modules/java/core-common.md)). Mỗi phần tử `{ field: <đường dẫn alias>, code, message, allowed? }`. Ví dụ:

```json
{ "traceId": "…", "path": "/trade-bot-mcrs/v1/rules", "status": 400,
  "errorCode": "TRADE_BOT_RULE_VALIDATION_FAILED", "errorMessage": "Rule không hợp lệ",
  "data": { "errors": [ { "field": "rej.touch.lookbackBars", "code": "PARAM_OUT_OF_RANGE", "allowed": [50, 500] } ] } }
```

Mã lỗi riêng nằm trong enum `TradeBotErrorCode` (implement `ErrorCode` của core-common), status đi theo `errorCode.status()`. Không tự viết exception handler, không có `common/error` hay `common/api` riêng. **[Đã chốt 2026-12-04]**

### 8.6 Đường dẫn tham số (dùng cho search space)
- Tham số của rule: `<đường dẫn alias>.<param>`, ví dụ `rej.touch.lookbackBars`. Với node `REF`, giá trị dò được ghi vào `paramOverrides`, không tạo phiên bản rule mới.
- Tham số thoát lệnh: `sl.bufferAtr`, `sl.lookbackBars`, `sl.atrMult`, `tp.ratio`, `tp.lookbackBars`, `tp.atrMult`, `exit.maxBars`.
- Khoảng dò có hai dạng: `{min, max, step}` hoặc `{values: [...]}`. Khoảng dò phải nằm trong khoảng hợp lệ của tham số.
- **Tối đa 6 tham số dò trong một lần chạy** để giới hạn nguy cơ quá khớp. **[Đề xuất]**

## API xem trước rule

Hợp đồng dưới đây chuyển từ spec giao diện (mã API giữ nguyên để giao diện tham chiếu). Đường dẫn tương đối với `/trade-bot-mcrs`. Response theo envelope của core 1.0.0. Quyền ghi theo role Keycloak (bảng role ↔ permission FE ở [security.md](security.md) §14).

### API-012 Xem trước rule
`POST /v1/rules/preview` (agent role `TRADE_BOT_AI` và người dùng có `TRADE_BOT_VIEWER`):
```json
{ "spec": { "kind": "SETUP" , "setup": { "...": "setup hoặc rule đang sửa, có thể chưa lưu" } },
  "instrumentId": "BINANCE_UM:SOLUSDT", "from": "2025-01-01T00:00:00Z", "to": "2025-07-01T00:00:00Z" }
```
`spec.kind` là `RULE` (một spec rule) hoặc `SETUP` (cả setup, để có SL/TP gợi ý); có thể gửi `ref: {code, version}` thay cho spec.
Trả về:
```json
{ "triggerTimeframe": "H1", "barsScanned": 4320, "elapsedMs": 800,
  "matches": [ { "barTime": "2025-03-14T09:00:00Z", "facts": { "rej.touch.zoneTop": 187.10 }, "plan": { "sl": 187.80, "tp": 183.60 } } ],
  "nodes": [ { "alias": "rej.touch", "timeframe": "H4", "kind": "EVENT", "count": 212, "barTimes": ["..."] },
             { "alias": "trend", "kind": "STATE", "truePct": 61, "ranges": [ { "from": "...", "to": "..." } ] } ],
  "overlays": { "levels": [ { "fact": "rej.touch.zoneTop", "from": "...", "to": "...", "value": 187.10 } ], "pivots": [ { "time": "...", "price": 187.35 } ] },
  "strongestFilter": { "alias": "rej.rev", "kept": 58, "of": 212 },
  "dataGaps": [] }
```
- Dùng đúng `RuleCompiler`, `Evaluator` và `ExitPlanner` của quét tín hiệu và backtest (§8, §9), cùng quy tắc chống nhìn trước.
- Tối đa 5000 nến khung kích hoạt mỗi lần gọi; timeout 10 giây; spec sai trả RFC 7807 như `POST /rules/validate`.
- Không ghi gì vào DB.

## API đọc chi tiết rule

`GET /v1/rules/{code}` (role có `TRADE_BOT_READ`) trả thông tin phiên bản mới nhất của rule cùng lịch sử và các setup đang tham chiếu rule đó:

```json
{ "code": "RS_BEAR_ENGULFING", "name": "RS bearish engulfing",
  "concepts": ["reversal_bearish"], "evaluator": "CANDLE_ENGULFING", "description": "...",
  "versions": [{ "version": 2, "status": "ACTIVE", "createdAt": "..." }],
  "usedBySetups": [{ "code": "SELL_RES_REJECT", "version": 4, "status": "APPROVED" }] }
```

`concepts` là danh sách concept của rule mới nhất; `evaluator` là evaluator gốc với rule atomic, hoặc loại node gốc (`GROUP`, `NOT`, `SEQUENCE`, `REF`) với rule composite. `usedBySetups` gồm mọi phiên bản setup có tham chiếu tới code này, kể cả tham chiếu nằm trong node lồng nhau. Code không tồn tại trả 404 `RULE_NOT_FOUND`.

