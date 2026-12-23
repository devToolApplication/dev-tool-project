# Tradebot – Setup: vào và thoát lệnh (setup)

- Ngày: 2026-12-03 (phần của spec service [README.md](README.md))
- Trạng thái: **chờ duyệt**
- Phạm vi: Collection `setups`; quy tắc vào và thoát lệnh; ExitPlan.
- Phụ thuộc: `rule` (tham chiếu `code@version`), `signal` (sinh tín hiệu).
- Quy ước: **[Đã chốt]** chủ dự án đã quyết; **[Đề xuất]** người thiết kế tự quyết.
- Số mục giữ nguyên để tham chiếu `§` không đổi.

---

### 7.4 `setups`
```json
{
  "_id": "SELL_RES_REJECT@4",
  "code": "SELL_RES_REJECT",
  "version": 4,
  "status": "DRAFT | APPROVED | DISABLED",
  "origin": { "by": "AI", "experimentId": "exp_...", "fromRunId": "run_..." },
  "side": "SELL",
  "triggerTimeframe": "H1",
  "universe": { "instruments": ["BINANCE_UM:BTCUSDT", "..."] },
  "rule": {
    "alias": "root", "kind": "GROUP", "operator": "AND",
    "children": [
      { "alias": "trend", "rule": { "kind": "ATOMIC", "evaluator": "PRICE_MA", "timeframe": "D1",
                                    "params": { "maType": "EMA", "mode": "BELOW", "period": 50 } } },
      { "alias": "rej", "rule": { "kind": "SEQUENCE", "steps": [
          { "alias": "touch", "rule": { "kind": "REF", "ref": "TOUCH_RES_PIVOT", "version": 1,
                                        "timeframe": "H4", "paramOverrides": { "lookbackBars": 150 } } },
          { "alias": "rev", "withinBars": 3,
            "rule": { "kind": "GROUP", "operator": "OR", "children": [
              { "alias": "eng", "rule": { "kind": "REF", "ref": "BEAR_ENGULFING", "version": 1 } },
              { "alias": "pin", "rule": { "kind": "REF", "ref": "BEAR_PIN_BAR", "version": 1 } } ] } } ] } }
    ]
  },
  "entry": { "type": "NEXT_OPEN" },
  "stopLoss":  { "type": "FACT", "fact": "rej.touch.zoneTop", "bufferAtr": 0.3 },
  "takeProfit": { "type": "RR", "ratio": 2.0 },
  "timeExit": { "maxBars": 48 },
  "guards": { "minSlAtr": 0.3, "maxSlAtr": 5.0 },
  "signalExpiryBars": 1,
  "approval": null,
  "createdAt": "..."
}
```
- `approval` (khi đã duyệt): `{ runId, reason, approvedBy, approvedAt, liveParamsWindow }`.
- Một `code` chỉ có **tối đa một phiên bản `APPROVED`** tại một thời điểm. Duyệt phiên bản mới thì phiên bản cũ tự chuyển sang `DISABLED`.
- Index: `{ code: 1, version: -1 }` unique, `{ status: 1 }`.

## 9. Setup: vào lệnh và thoát lệnh

- **Vào lệnh:** `NEXT_OPEN`, tức giá mở cửa của nến kế tiếp trên khung kích hoạt. **[Đề xuất]**
- **SL** (một trong ba loại):
  - `SWING`: đỉnh cao nhất (với SELL) hoặc đáy thấp nhất (với BUY) của `lookbackBars` (2–50) nến gần nhất, tính cả nến tín hiệu, cộng thêm `bufferAtr` (0–1).
  - `FACT`: giá trị của một fact, cộng thêm `bufferAtr`.
  - `ATR`: giá vào ± `atrMult` (0.5–5) × ATR.
- **TP** (một trong ba loại):
  - `RR`: `ratio` (1–5) × khoảng cách tới SL.
  - `SWING`: đáy thấp nhất (với SELL) hoặc đỉnh cao nhất (với BUY) của `lookbackBars` (10–300) nến gần nhất.
  - `ATR`: `atrMult` × ATR.
- **Thoát theo thời gian:** `maxBars` (4–500) nến của khung kích hoạt. Quá số nến này thì đóng lệnh ở giá đóng cửa.
- **Rào chắn:** khoảng cách SL tính theo ATR phải nằm trong `[minSlAtr, maxSlAtr]`; TP phải nằm đúng phía. Không đạt thì tín hiệu bị loại, ghi lý do `REJECTED_GUARD` vào log và chỉ số (không lưu thành signal).
- Mức SL và TP tính tại thời điểm tín hiệu, dựa trên `refPrice` là giá đóng của nến tín hiệu. Khi vào lệnh ở `NEXT_OPEN`, **giữ nguyên mức giá SL và TP đã tính**, R được tính lại theo giá vào thực tế. Nếu nến kế tiếp mở cửa đã vượt qua SL hoặc TP thì bỏ lệnh và ghi `INVALIDATED`. **[Đề xuất]**

## API cho giao diện: tổng hợp setup

Hợp đồng dưới đây chuyển từ spec giao diện (mã API giữ nguyên để giao diện tham chiếu). Đường dẫn tương đối với `/trade-bot-mcrs`. Response theo envelope của core 1.0.0. Quyền ghi theo role Keycloak (bảng role ↔ permission FE ở [security.md](security.md) §14).

### API-001 Tổng hợp setup
`GET /v1/setups/summary?status=&verdict=&side=&awaitingAi=&q=&page=&size=` trả mỗi `code` một dòng:
```json
{ "code": "SELL_RES_REJECT", "side": "SELL", "status": "APPROVED", "approvedVersion": 5, "latestVersion": 6,
  "latestRun": { "runId": "run_8f2", "version": 6, "mode": "WALK_FORWARD", "status": "DONE", "pass": false,
                 "failedChecks": [{ "name": "maxDrawdownPct", "threshold": 20, "actual": 24.3 }],
                 "cagrPct": 18.2, "maxDrawdownPct": 24.3, "profitableInstrumentsPct": 74, "totalTrades": 312 },
  "live30d": { "signals": 14, "totalR": 3.2 },
  "threadsAwaitingAi": 2 }
```

`GET /v1/setups/summary/counts` (quyền `TRADE_BOT_READ`) trả số liệu của **mọi** setup, không theo bộ lọc hay trang: `{ total, approved, latestPass, live30Signals, live30R, awaitingAiThreads }`.

### Lịch sử phiên bản setup

`GET /v1/setups/{code}/versions` (role có `TRADE_BOT_READ`) trả mảng phiên bản theo thứ tự `version DESC`; mỗi phần tử gồm `version`, `status`, `createdAt`, `createdBy` và `approvedRunId` (null nếu chưa có approval). Code không tồn tại trả 404 `SETUP_NOT_FOUND`. Endpoint dùng response rút gọn để hiển thị lịch sử, không thay thế API lấy đầy đủ một phiên bản `GET /v1/setups/{code}/versions/{version}`.

