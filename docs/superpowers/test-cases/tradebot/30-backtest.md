# T04 — Backtest, walk-forward, phân tích, báo cáo và duyệt setup (P2)

## Quy ước chạy

- Base URL mặc định: `http://localhost:8080/trade-bot-mcrs`; ghi đè bằng `TRADEBOT_BASE_URL`. Mọi đường dẫn bên dưới tương đối với base này.
- Token chỉ lấy từ biến môi trường. Không ghi token, mật khẩu hay secret vào file hoặc run log.

  | Biến | Client / user | Role |
  |---|---|---|
  | `BT_TOKEN_VIEWER` | user viewer | `TRADE_BOT_VIEWER` |
  | `BT_TOKEN_OPERATOR` | user operator | `TRADE_BOT_OPERATOR` |
  | `BT_TOKEN_ADMIN` | user admin | `TRADE_BOT_ADMIN` |
  | `BT_TOKEN_AI` | client `trade-bot-ai` | `TRADE_BOT_AI` |
  | `BT_TOKEN_SERVICE` | client job-service | `TRADE_BOT_SERVICE` |

- Database riêng `trade-bot-mcrs-e2e-backtest` (`BT_MONGODB_DB`), Mongo thật. Service khởi động với `MONGODB_DB` bằng database này và `tradebot.backtest.workerSlots=2`, `runTimeout=60m` (mặc định).
- Trước khi chạy: khởi tạo biến và hàm `Send-Bt`, `Invoke-BtApi`, `Invoke-BtMongo`, `New-BtRun`, `Wait-BtRun`, chạy `$btSeedCandles`, `$btSetupApi` theo [02-test-data.md §30](02-test-data.md#30-backtest-bt-).
- **Token AI và guard P3:** khi P3 (`AiJobGuardFilter`) chưa có, `BT_TOKEN_AI` gọi thẳng API. Khi P3 đã có, mọi lời gọi bằng token AI phải kèm `X-AI-Job-Id` của job `aij_bt_explore` (`EXPLORE_IDEA`, `RUNNING`, `apiCalls` 2000, `backtests` 200) seed bằng `New-BtAiJob` ở 02 §30; hàm `Send-BtAi` tự thêm header.
- `Loại chạy`: `local` là black-box trên service local bằng `Send-Bt`/`Invoke-BtApi` và `mongosh`; `repo` là test JUnit/Testcontainers cần điều khiển clock, engine giả chậm, hai worker hoặc chạy song song. Tên `BTxxx_...` trong mục Tự động hoá là mã scenario đề xuất; test chưa có ghi **Agent phải viết trước** cùng assert.
- **Trạng thái hiện tại:** module `backtest` mới có `TradeSimulator` của P1. Experiment, run, runner, phân tích, báo cáo, duyệt và summary chưa có. Mọi case ở file này ghi `BLOCKED` cho tới khi plan P2 Task 1–12 xong; BT-180 cần Task 13.
- Response thành công dùng envelope `{traceId,path,status,data}`; lỗi dùng `{traceId,path,status,errorCode,errorMessage}`, lỗi validate có `data.errors[] = {field, code, message}`. Phân trang theo core 1.0.0, `page` bắt đầu từ 0.
- Thời gian chờ: runner claim mỗi 5 giây. Run QUICK trên fixture xong trong 60 giây; run WALK_FORWARD 5 mã × 5 năm với 2 ứng viên xong trong 180 giây (`Wait-BtRun` mặc định 300 giây). Quá giới hạn thì ghi `FAIL` kèm `progress` cuối cùng.
- Số thực: so sánh với dung sai `1e-4` (tuyệt đối) cho R, expectancy, phần trăm; `1e-2` cho equity. Giá trị trong bảng làm tròn 4 chữ số.
- Đường dẫn rút gọn: `backtest.md`, `aijob.md`, `setup.md`, `security.md` = `docs/superpowers/specs/tradebot/trade-bot-mcrs/<file>`; `README` = `docs/superpowers/specs/tradebot/trade-bot-mcrs/README.md`; `P2` = `docs/superpowers/plans/2026-12-04-tradebot-p2-backtest.md`.
- Thứ tự gợi ý: Catalog/Experiment → Tạo run → Hàng đợi → QUICK → Walk-forward → Trades → Loss-analysis → Leaderboard/Compare → Báo cáo → Duyệt → Summary → Parity/E2E → Ma trận quyền → Đo dev. Run tạo ở nhóm trước được nhóm sau dùng lại (`$R1`…`$R9`, xem bảng run).
- Case có giá trị phụ thuộc quyết định ghi `(BT-Qn)` cạnh bước đó; mọi BT-Q đã chốt ngày 2026-12-07 (bảng cuối file), giá trị trong case theo quyết định đã chốt.

### Bộ dữ liệu cố định (chi tiết ở 02 §30)

- Nến M15 "phẳng" `o=100, h=100.4, l=99.6, c=100`, có đủ 96 nến mỗi ngày từ `2019-12-01` tới `2024-12-31` (trừ mã ghi khác). `feeBps = 0`, `slippageBps = 0` trừ `BTFEEUSDT`.
- Mỗi thứ Hai từ `2020-01-06`, gọi `w = (ngày − 2020-01-06) / 7`:
  - Nến M15 `10:15` có `h = 101` → nến H1 `10:00` có high 101.
  - Nến M15 `11:15` theo loại tuần: **W** `l = 97.9`; **L** `h = 101.1`; **T** giữ phẳng.
  - Mẫu **P**: `w mod 3` = 0 → W, 1 → L, 2 → T. Mẫu **Q**: `w mod 10` = 0–4 → L, 5–9 → W.
- Setup chung (mọi code dưới đây, `side SELL`, `triggerTimeframe H1`):
  - rule `SESSION_TIME {hoursUtc:[10], daysOfWeek:["MON"]}` → đúng một tín hiệu mỗi thứ Hai ở nến H1 `10:00`;
  - `stopLoss SWING {lookbackBars 2, bufferAtr 0}` → SL = max(high H1 `09:00`, `10:00`) = **101**;
  - `takeProfit RR {ratio 2}`, `timeExit {maxBars 4}`, `guards {minSlAtr 0.3, maxSlAtr 5}`, `signalExpiryBars 1`.
- Một lệnh: vào `NEXT_OPEN` lúc `11:00` giá 100, rủi ro 1, TP 98.
  - W: nến `11:15` chạm 98 → `TP`, `r = +2`, `barsHeld 1`, `mfeR 2.1`.
  - L: nến `11:15` chạm 101 → `SL`, `r = −1`, `barsHeld 1`, `mfeR 0.4` (bucket `NONE`).
  - T: không chạm → thoát theo thời gian ở close nến H1 `14:00` (nến thứ 4), giá 100, `r = 0`, `barsHeld 4`.
  - Với `tp.ratio 3`: TP 97, nến W không chạm → W thành thoát thời gian `r = 0`. Vì vậy ứng viên `tp.ratio 2` luôn thắng khi dò `[2, 3]`.
  - `slAtr` ≈ 1 / ATR(14) H1 ≈ 1 / 0.8429 ≈ 1.19 → bucket `1–2` cho mọi lệnh.
- Instrument:

  | Mã (`BINANCE_UM:`) | Mẫu | Dữ liệu từ | Ghi chú |
  |---|---|---|---|
  | `BTPAUSDT`, `BTPBUSDT`, `BTPCUSDT`, `BTPDUSDT`, `BTPEUSDT` (P5) | P | 2019-12-01 | |
  | `BTQAUSDT` … `BTQEUSDT` (Q5) | Q | 2019-12-01 | |
  | `BTFEEUSDT` | P | 2019-12-01 | `feeBps 5`, `slippageBps 2` → W `+1.8614`, L `−1.1407`, T `−0.14` |
  | `BTSHRTUSDT` | P | 2022-06-01 | chỉ đủ cửa sổ 5 |
  | `BTNEWUSDT` | P | 2023-01-01 | không đủ cửa sổ nào |
  | `BTGAPUSDT` | P + 3 tuần đặc biệt | 2019-12-01 | xem BT-047 |

- Setup (tạo qua API bằng ADMIN ở `$btSetupApi`, đều `@1 DRAFT`):

  | Code | Universe (theo thứ tự) | Khác setup chung |
  |---|---|---|
  | `BT_SELL_MON` | P5 | |
  | `BT_SELL_Q` | Q5 | |
  | `BT_SELL_ALL11` | P5, Q5, `BTFEEUSDT` | |
  | `BT_SELL_FEE` | `BTFEEUSDT` | |
  | `BT_SELL_SHORT` | P5, `BTSHRTUSDT` | |
  | `BT_SELL_NEW` | `BTNEWUSDT` | |
  | `BT_SELL_GAP` | `BTGAPUSDT` | |
  | `BT_SELL_HOLD` | `BTPAUSDT` | `timeExit.maxBars 200` |

- Walk-forward 24/6/6 trên `2020-01-01..2024-12-31` → 6 cửa sổ:

  | `index` | train | test |
  |---|---|---|
  | 0 | 2020-01..2021-12 | 2022-01..2022-06 |
  | 1 | 2020-07..2022-06 | 2022-07..2022-12 |
  | 2 | 2021-01..2022-12 | 2023-01..2023-06 |
  | 3 | 2021-07..2023-06 | 2023-07..2023-12 |
  | 4 | 2022-01..2023-12 | 2024-01..2024-06 |
  | 5 | 2022-07..2024-06 | 2024-07..2024-12 |

- Run dùng lại giữa các nhóm (tạo ở case ghi trong cột "Tạo ở"), đều trong experiment `$ExpMain` trừ khi ghi khác:

  | Biến | Setup | Mode | Khoảng / khác | Tạo ở | Kết quả mong đợi |
  |---|---|---|---|---|---|
  | `$R1` | `BT_SELL_MON@1` | WALK_FORWARD | 2020-01-01..2024-12-31, `tp.ratio [2,3]` | BT-050 | PASS |
  | `$R2` | `BT_SELL_Q@1` | WALK_FORWARD | như `$R1` | BT-053 | FAIL `maxDrawdownPct` |
  | `$R3` | `BT_SELL_MON@1` | QUICK | 2020-01-01..2024-12-31 | BT-040 | pass + `QUICK_NOT_APPROVABLE` |
  | `$R4` | `BT_SELL_MON@1` | WALK_FORWARD | 2020-07-01..2024-12-31 | BT-054 | FAIL `oosYears` |
  | `$R5` | `BT_SELL_MON@1` | WALK_FORWARD | universe 4 mã `BTPA..BTPD` (`$ExpAux`) | BT-113 | PASS |
  | `$R6` | `BT_SELL_SHORT@1` | WALK_FORWARD | như `$R1` (`$ExpAux`) | BT-055 | PASS |
  | `$R7` | `BT_SELL_FEE@1` | QUICK | 2020-01-01..2020-12-31 (experiment `$ExpAux`) | BT-043 | |
  | `$R8` | `BT_SELL_ALL11@1` | QUICK | 2020-01-01..2020-12-31 (`$ExpAux`) | BT-044 | |
  | `$R9` | `BT_SELL_MON@3` | WALK_FORWARD | như `$R1` (`$ExpAux`) | BT-120 | PASS |

### Con số tính tay

Tính bằng script đối chiếu `Measure-BtOracle` ở 02 §30 (vốn 10 000, rủi ro 1% vốn hiện tại; 5 mã vào cùng lúc nên mỗi tuần vốn nhân `1 + 0.05·r`; CAGR = `(cuối/đầu)^(365.25/số ngày) − 1`, số ngày = từ đầu đoạn test đầu tiên tới hết đoạn test cuối, gồm hai đầu (BT-Q4)).

| Đại lượng | `$R1` OOS P5 (2022–2024) | `$R2` OOS Q5 | `$R3` QUICK P5 (2020–2024) | `$R4` OOS P5 (2022-07..2024) |
|---|---|---|---|---|
| Thứ Hai W / L / T | 52 / 52 / 53 | 80 / 77 / 0 | 87 / 87 / 87 | 43 / 44 / 44 |
| Lệnh (`TP` / `SL` / `TIME_EXIT`) | 785 (260 / 260 / 265) | 785 (400 / 385 / 0) | 1305 (435 / 435 / 435) | 655 (215 / 220 / 220) |
| Tổng R / expectancy | 260 / 0.331210 | 415 / 0.528662 | 435 / 0.333333 | 210 / 0.320611 |
| Win rate % | 33.1210 | 50.9554 | 33.3333 | 32.8244 |
| Profit factor | 2.0 | 2.0779 | 2.0 | 1.9545 |
| Vốn cuối | 98 638.6463 | 394 577.5936 | 460 380.8696 | 63 055.6627 |
| `maxDrawdownPct` | 5.0000 | 22.6219 | 5.0000 | 5.0000 |
| Số ngày / `cagrPct` | 1096 / 114.4240 | 1096 / 240.3477 | 1827 / 115.0240 | 915 / 108.5615 |
| Calmar | 22.8848 | 10.6246 | 23.0048 | 21.7123 |
| `perYear.returnPct` | 2022 111.3377; 2023 132.4714; 2024 100.7708 | 214.0679; 263.6576; 245.4747 | 2020 132.4714; 2021 100.7708; 2022 111.3377; 2023 132.4714; 2024 100.7708 | 2022 35.0996; 2023 132.4714; 2024 100.7708 |
| `perYear.trades` | 260 / 260 / 265 | 260 / 260 / 265 | 260 / 260 / 260 / 260 / 265 | 130 / 260 / 265 |
| Lệnh theo cửa sổ test | 0–4: 130; 5: 135 | 0–4: 130; 5: 135 | — | 5 cửa sổ của run: 0–3: 130; 4: 135 |
| Mỗi mã: lệnh / vốn cuối / maxDD / CAGR | 157 / 16 605.0065 / 1.0000 / 18.4122 | 157 / 22 486.5964 / 4.9010 / 31.0030 | 261 / 23 360.2170 / 1.0000 / 18.4855 | 131 / 15 057.6067 / 1.0000 / 17.7489 |

Lệnh theo năm và loại thoát của `$R1` (dùng cho trades và loss-analysis):

| Năm | TP | SL | TIME_EXIT | Tổng | Tổng R | avgR |
|---|---|---|---|---|---|---|
| 2022 | 85 | 85 | 90 | 260 | 85 | 0.326923 |
| 2023 | 90 | 85 | 85 | 260 | 95 | 0.365385 |
| 2024 | 85 | 90 | 90 | 265 | 80 | 0.301887 |

---

## 1. Catalog ngưỡng và experiment

### BT-001 `GET /v1/catalog/criteria-defaults` trả đủ giá trị mặc định
- Ưu tiên: P1 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `backtest.md` §12.4, §12.5, §12.6, §7.6 · Plan: P2 Task 1 (`CriteriaCatalogController`)
- Vai trò: VIEWER.
- Điều kiện trước: service chạy.
- Bước:
  1. `Invoke-BtApi GET /v1/catalog/criteria-defaults $env:BT_TOKEN_VIEWER`.
     → Mong đợi: HTTP 200; `data.criteria = {oosYears: 3, totalTrades: 100, profitableInstrumentsPct: 70, minInstrumentTrades: 5, minInstrumentWindows: 2, maxDrawdownPct: 20, cagrPct: 15, worstYearPct: -10}`; `data.walkForward = {trainMonths: 24, testMonths: 6, stepMonths: 6, mode: "ROLLING", holdoutMonths: 0}` (BT-Q12: `minTradesTrain` nằm ở `search`); `data.search = {maxCandidates: 200, defaultSeed: 42, minTradesTrain: 30}`; `data.budget = {maxRuns: 200, maxConcurrent: 4}`.
  2. Gọi lại không token.
     → Mong đợi: HTTP 401.
- Không được xảy ra: giá trị khác bảng §12.5; endpoint ghi DB.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT001_criteriaDefaults` | đã có trong plan: `CriteriaCatalogControllerTest`.

### BT-002 ADMIN tạo experiment với giá trị mặc định
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `backtest.md` §7.6, `aijob.md` §13.4 · Plan: P2 Task 6, 7
- Vai trò: ADMIN.
- Điều kiện trước: `$btSetupApi` đã chạy.
- Bước:
  1. `Invoke-BtApi POST /v1/experiments $env:BT_TOKEN_ADMIN '{"title":"BT main","intent":"Bán thứ Hai 10h theo đỉnh 2 nến"}'`.
     → Mong đợi: HTTP 201; `data.id` khớp `^exp_[0-9A-HJKMNP-TV-Z]{26}$`; lưu vào `$ExpMain`.
  2. `Invoke-BtApi GET /v1/experiments/$ExpMain $env:BT_TOKEN_VIEWER`.
     → Mong đợi: `title`, `intent` đúng; `criteria`, `walkForward`, `search` bằng giá trị BT-001; `budget = {maxRuns: 200, used: 0, maxConcurrent: 4}`; `status = "OPEN"`; `notes = []`; `variantsTried = 0`; `distinctSetupVersions = 0`; `createdBy` là user admin; `createdAt` gần `now`.
  3. Tạo experiment phụ `{"title":"BT aux","intent":"Phụ trợ"}` → lưu `$ExpAux`.
- Không được xảy ra: `_id` trùng; `budget.used` khác 0.
- Dọn dẹp: giữ cho các nhóm sau.
- Tự động hoá: JUnit E2E — `BT002_createExperimentDefaults` | đã có trong plan: `ExperimentControllerTest` (201).

### BT-003 Ghi đè ngưỡng, walk-forward, search, budget khi tạo experiment và validate body
- Ưu tiên: P1 · Loại: Pos/Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `backtest.md` §7.6, §12.5 ("experiment có thể ghi đè ngưỡng") · Plan: P2 Task 7 (`ExperimentCreateRequest`)
- Vai trò: ADMIN.
- Điều kiện trước: không.
- Bước:
  1. Tạo `{"title":"BT override","intent":"x","criteria":{"maxDrawdownPct":25},"walkForward":{"trainMonths":12,"testMonths":3,"stepMonths":3,"mode":"ROLLING"},"search":{"maxCandidates":20,"defaultSeed":7},"budget":{"maxRuns":3,"maxConcurrent":1}}` → lưu `$ExpSmall`.
     → Mong đợi: HTTP 201; đọc lại: `criteria.maxDrawdownPct = 25`, các ngưỡng khác giữ mặc định (ghi đè từng phần); `walkForward` 12/3/3; `search.maxCandidates = 20`, `defaultSeed = 7`; `budget = {maxRuns: 3, used: 0, maxConcurrent: 1}`.
  2. Gửi lần lượt các body lỗi:
     - thiếu `title`; `title` rỗng; thiếu `intent`;
     - `walkForward.trainMonths: 0`; `walkForward.mode: "EXPANDING"`;
     - `search.maxCandidates: 0`; `budget.maxRuns: -1`;
     - `criteria.cagrPct: "abc"`.
     → Mong đợi: mỗi body HTTP 400 `VALIDATION_FAILED` (mã validate của core) với `data.errors[].field` tương ứng (`title`, `intent`, `walkForward.trainMonths`, `walkForward.mode`, `search.maxCandidates`, `budget.maxRuns`, `criteria.cagrPct`); không tạo document.
- Không được xảy ra: experiment được tạo khi body sai; trường lạ (`foo`) làm 500.
- Dọn dẹp: giữ `$ExpSmall` cho BT-013, BT-014.
- Tự động hoá: JUnit E2E — `BT003_experimentOverridesAndValidation` | **Agent phải viết trước**: assert ghi đè từng phần và danh sách `field` lỗi.

### BT-004 Đọc experiment, danh sách theo trạng thái và 404
- Ưu tiên: P1 · Loại: Pos/Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.4 · Plan: P2 Task 7
- Vai trò: VIEWER, AI.
- Điều kiện trước: BT-002, BT-003. Đặt một experiment `CLOSED` bằng DB: `Invoke-BtMongo "d.experiments.updateOne({_id:'$ExpSmall'},{`$set:{status:'CLOSED'}})"`, nhớ đặt lại `OPEN` cuối case.
- Bước:
  1. `GET /v1/experiments?status=OPEN&page=0&size=10` (VIEWER).
     → Mong đợi: HTTP 200; có `$ExpMain`, `$ExpAux`; không có `$ExpSmall`; `totalElements` khớp số document `OPEN`.
  2. `GET /v1/experiments?status=CLOSED`.
     → Mong đợi: đúng `$ExpSmall`.
  3. `GET /v1/experiments?size=1&page=1`.
     → Mong đợi: một phần tử; thứ tự ổn định giữa hai lần gọi (sắp `createdAt` giảm dần, BT-Q12).
  4. `GET /v1/experiments/exp_01JZZZZZZZZZZZZZZZZZZZZZZZ`.
     → Mong đợi: HTTP 404 `EXPERIMENT_NOT_FOUND`.
  5. `GET /v1/experiments?status=FOO`.
     → Mong đợi: HTTP 400, `field = status`.
  6. Lặp bước 1 bằng `Send-BtAi`.
     → Mong đợi: HTTP 200.
- Không được xảy ra: 500 với `status` lạ; trả experiment của database khác.
- Dọn dẹp: đặt `$ExpSmall` về `OPEN`.
- Tự động hoá: JUnit E2E — `BT004_readExperiments` | **Agent phải viết trước**.

### BT-005 Ghi chú experiment
- Ưu tiên: P2 · Loại: Pos/Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `backtest.md` §7.6 (`notes[]`), `aijob.md` §13.4 · Plan: P2 Task 6 (`addNote`), Task 7
- Vai trò: ADMIN, AI, OPERATOR.
- Điều kiện trước: BT-002.
- Bước:
  1. `POST /v1/experiments/$ExpMain/notes` (AI) `{"text":"Giả thuyết: SL theo đỉnh 2 nến đủ xa"}`.
     → Mong đợi: HTTP 200 hoặc 201; đọc lại `notes` có 1 phần tử `{at, text}` (kèm `by` nếu có); `at` gần `now`.
  2. Thêm ghi chú thứ hai bằng ADMIN.
     → Mong đợi: `notes` có 2 phần tử theo thứ tự thêm.
  3. `text` rỗng hoặc chỉ khoảng trắng.
     → Mong đợi: HTTP 400 `field = text`; `notes` vẫn 2.
  4. OPERATOR gửi ghi chú.
     → Mong đợi: HTTP 403 (`DRAFT_WRITE` chỉ ADMIN, AI).
  5. Experiment không tồn tại.
     → Mong đợi: HTTP 404 `EXPERIMENT_NOT_FOUND`.
- Không được xảy ra: ghi đè ghi chú cũ; ghi chú rỗng được lưu.
- Dọn dẹp: không (báo cáo experiment BT-101 dùng 2 ghi chú này).
- Tự động hoá: JUnit E2E — `BT005_experimentNotes` | **Agent phải viết trước**.

### BT-006 ADMIN nâng ngân sách experiment
- Ưu tiên: P1 · Loại: Pos/Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `backtest.md` §12.6 ("Admin có thể nâng ngân sách"), `security.md` (ghi đè ngân sách: ADMIN) · Plan: P2 Task 6 (`overrideBudget`, audit), Task 7
- Vai trò: ADMIN, OPERATOR, AI.
- Điều kiện trước: `$ExpSmall` (`maxRuns 3`).
- Bước:
  1. `PATCH /v1/experiments/$ExpSmall/budget` (ADMIN) `{"maxRuns":5}`.
     → Mong đợi: HTTP 200; `budget.maxRuns = 5`, `used`, `maxConcurrent` giữ nguyên; `audit_log` có bản ghi action ghi đè ngân sách (`EXPERIMENT_BUDGET_OVERRIDE`, BT-Q12) với giá trị cũ 3 và mới 5, actor là admin.
  2. OPERATOR và AI gửi cùng body.
     → Mong đợi: HTTP 403; `maxRuns` vẫn 5.
  3. ADMIN gửi `{"maxRuns":0}` và `{"maxRuns": 1}` khi `used = 2` (sau BT-013).
     → Mong đợi: HTTP 400 `field = maxRuns` (không cho thấp hơn `used`, BT-Q8).
  4. Experiment không tồn tại.
     → Mong đợi: HTTP 404 `EXPERIMENT_NOT_FOUND`.
- Không được xảy ra: `used` bị reset; thay đổi không có audit.
- Dọn dẹp: đặt lại `maxRuns 3` bằng PATCH nếu chạy trước BT-013.
- Tự động hoá: JUnit E2E — `BT006_budgetOverride` | **Agent phải viết trước**.

---

## 2. Tạo run, search space và ngân sách

### BT-010 Tạo run QUICK: 202, trạng thái ban đầu và giá trị mặc định
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `backtest.md` §7.7, `aijob.md` §13.4 · Plan: P2 Task 6 (`RunCommandService.create`), Task 7 (202)
- Vai trò: ADMIN.
- Điều kiện trước: BT-002.
- Bước:
  1. `Invoke-BtApi POST /v1/experiments/$ExpAux/runs $env:BT_TOKEN_ADMIN '{"setup":{"code":"BT_SELL_MON","version":1},"mode":"QUICK","period":{"from":"2024-01-01","to":"2024-03-31"}}'`.
     → Mong đợi: HTTP 202; `data.runId` khớp `^run_[0-9A-HJKMNP-TV-Z]{26}$`.
  2. Đọc ngay `Invoke-BtMongo "printjson(d.backtest_runs.findOne({_id:'<runId>'}))"`.
     → Mong đợi: `status` là `QUEUED` hoặc `RUNNING`; `experimentId = $ExpAux`; `universe` = 5 mã P5 đúng thứ tự setup (mặc định lấy universe setup); `seed = 42` (từ `search.defaultSeed`); `engineVersion = "1.0.0"`; `dataFingerprint` là 64 ký tự hex; `createdBy` là admin; `aiJobId` null.
  3. `Wait-BtRun <runId> DONE`.
     → Mong đợi: `startedAt ≤ finishedAt`; `progress.pct = 100`; `error = null`; `experiments.$ExpAux.budget.used = 1`.
  4. Gửi body thiếu `period` (BT-Q13).
     → Mong đợi: HTTP 202; run lưu `period` = toàn bộ dữ liệu chung của universe (`2019-12-01..2024-12-31`). Huỷ run này bằng `DELETE` sau khi kiểm.
- Không được xảy ra: HTTP 200/201 thay vì 202; run tạo khi experiment không tồn tại.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT010_createQuickRun` | đã có trong plan: `RunControllerTest` (202).

### BT-011 Validate run: setup, experiment, mode, period, universe
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.4 · Plan: P2 Task 6 ("setup phải tồn tại"), Task 7
- Vai trò: ADMIN.
- Điều kiện trước: BT-002.
- Bước (mỗi bước một request vào `$ExpAux`, trừ khi ghi khác):
  1. `setup.code = "BT_NOPE"` → Mong đợi: HTTP 404 `SETUP_NOT_FOUND`.
  2. `setup.version = 99` → Mong đợi: HTTP 404 `SETUP_NOT_FOUND`.
  3. Experiment `exp_01JZZZZZZZZZZZZZZZZZZZZZZZ` → Mong đợi: HTTP 404 `EXPERIMENT_NOT_FOUND`.
  4. `mode = "FAST"` → Mong đợi: HTTP 400 `field = mode`.
  5. `period.from = "2024-03-01"`, `period.to = "2024-01-01"` → Mong đợi: HTTP 400 `field = period`.
  6. `universe = ["BINANCE_UM:NOPEUSDT"]` → Mong đợi: HTTP 404 `INSTRUMENT_NOT_FOUND` (BT-Q12).
  7. Experiment `CLOSED` (đặt tạm `$ExpSmall` CLOSED) → Mong đợi: HTTP 409 `EXPERIMENT_CLOSED` (BT-Q8).
  8. Sau mọi bước: `Invoke-BtMongo "print(d.experiments.findOne({_id:'$ExpAux'}).budget.used)"`.
     → Mong đợi: không đổi so với trước case.
- Không được xảy ra: run được lưu khi request lỗi; `budget.used` tăng cho request bị từ chối.
- Dọn dẹp: đặt `$ExpSmall` về `OPEN`.
- Tự động hoá: JUnit E2E — `BT011_runValidation` | **Agent phải viết trước**.

### BT-012 Search space sai → `400 SEARCH_SPACE_INVALID`
- Ưu tiên: P0 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `backtest.md` §7.7 (`searchSpace`), §12.4 · Plan: P2 Global Constraints ("tối đa 6 tham số dò"), Task 6 (`ParamPath.validateSearchSpace`), Review Focus 5
- Vai trò: ADMIN.
- Điều kiện trước: BT-002.
- Bước: gửi WF `BT_SELL_MON@1` vào `$ExpAux` với từng `searchSpace`:
  1. `{"foo.bar":{"values":[1]}}` → Mong đợi: HTTP 400 `SEARCH_SPACE_INVALID`, `data.errors[0].field = "searchSpace.foo.bar"`.
  2. 7 tham số hợp lệ (`sl.lookbackBars`, `sl.bufferAtr`, `tp.ratio`, `exit.maxBars`, và 3 tham số của rule `x.hoursUtc`… nếu không đủ tham số số thì dùng 7 khoá bất kỳ) → Mong đợi: 400 `SEARCH_SPACE_INVALID`, lỗi ở `searchSpace` với code quá số tham số.
  3. `{"sl.lookbackBars":{"min":10,"max":5,"step":1}}` → Mong đợi: 400, field `searchSpace.sl.lookbackBars`.
  4. `{"sl.lookbackBars":{"min":2,"max":60,"step":1}}` (spec `SWING lookbackBars` 2–50) → Mong đợi: 400, field `searchSpace.sl.lookbackBars`.
  5. `{"tp.ratio":{"min":1,"max":3,"step":0}}` → Mong đợi: 400, field `searchSpace.tp.ratio`.
  6. `{"tp.ratio":{"values":[]}}` → Mong đợi: 400.
  7. `{"exit.maxBars":{"values":["abc"]}}` → Mong đợi: 400 (sai kiểu).
  8. QUICK kèm `searchSpace` hợp lệ → Mong đợi: 400 `SEARCH_SPACE_INVALID`, `field = searchSpace` (BT-Q8).
  9. Đếm run: `Invoke-BtMongo "print(d.backtest_runs.countDocuments({experimentId:'$ExpAux', status:'QUEUED'}))"`.
     → Mong đợi: không có run mới từ các bước 1–7; `budget.used` không đổi.
- Không được xảy ra: 500; run được tạo rồi mới `FAILED` vì search space sai.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT012_searchSpaceInvalid` | **Agent phải viết trước**; đơn vị có trong plan Task 4 (`RandomSearchSamplerTest` cho `values` chuỗi).

### BT-013 Ngân sách số run: run vượt `maxRuns` → `429 BUDGET_EXCEEDED`
- Ưu tiên: P0 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `backtest.md` §12.6 · Plan: P2 Task 6 (`findOneAndUpdate` điều kiện `used < maxRuns`)
- Vai trò: ADMIN.
- Điều kiện trước: `$ExpSmall` với `maxRuns 3`, `maxConcurrent 1`, `used 0`.
- Bước:
  1. Tạo QUICK `BT_SELL_MON@1` 2024-01..2024-03 vào `$ExpSmall`, đợi `DONE`. Lặp lại tổng 3 lần (lần 2 là WALK_FORWARD để chứng minh WF cũng tính 1; dùng `period 2022-01-01..2024-12-31`, `walkForward` 12/3/3 của experiment).
     → Mong đợi: mỗi lần 202; `budget.used` lần lượt 1, 2, 3.
  2. Tạo run thứ 4.
     → Mong đợi: HTTP 429 `BUDGET_EXCEEDED`; `errorMessage` nêu `maxRuns 3`; `budget.used` vẫn 3; không có document run mới.
  3. Huỷ (`DELETE`) một run `DONE` rồi tạo lại.
     → Mong đợi: `DELETE` trả 409 `RUN_ALREADY_FINISHED`; tạo lại vẫn 429 (run đã chạy không được hoàn ngân sách).
  4. ADMIN `PATCH budget {"maxRuns":4}` rồi tạo lại.
     → Mong đợi: HTTP 202; `used = 4`.
- Không được xảy ra: `used` vượt `maxRuns`; run bị từ chối vẫn tăng `used`.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT013_budgetMaxRuns` | đã có trong plan: `RunCommandServiceTest` (run thứ 201 → 429).

### BT-014 Tối đa 4 run `QUEUED`+`RUNNING` mỗi experiment
- Ưu tiên: P0 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `backtest.md` §12.6 · Plan: P2 Task 6 (đếm QUEUED+RUNNING < `maxConcurrent`)
- Vai trò: ADMIN.
- Điều kiện trước: experiment `$ExpConc` tạo mới mặc định (`maxConcurrent 4`). Seed 4 run "ma" `RUNNING` với lease còn 1 giờ bằng `New-BtGhostRun $ExpConc run_bt_ghost_1` … `_4` (02 §30), runner không claim lại vì lease chưa hết.
- Bước:
  1. Tạo QUICK vào `$ExpConc`.
     → Mong đợi: HTTP 429 `BUDGET_EXCEEDED` (message nêu giới hạn đồng thời 4); `budget.used` không đổi.
  2. Huỷ `run_bt_ghost_1` bằng `DELETE` (OPERATOR).
     → Mong đợi: HTTP 200/202; run có `cancelRequested = true`. Vì không có worker nào chạy run ma này, đặt `CANCELLED` trực tiếp bằng `Set-BtRunStatus run_bt_ghost_1 CANCELLED` (mô phỏng runner).
  3. Tạo QUICK lại.
     → Mong đợi: HTTP 202.
  4. Với `$ExpSmall` (`maxConcurrent 1`): seed 1 run ma rồi tạo run → 429.
- Không được xảy ra: run `DONE`, `FAILED`, `CANCELLED` bị tính vào giới hạn đồng thời.
- Dọn dẹp: xoá run ma `Invoke-BtMongo "d.backtest_runs.deleteMany({_id:/^run_bt_ghost_/})"`.
- Tự động hoá: JUnit E2E — `BT014_budgetMaxConcurrent` | đã có trong plan: `RunCommandServiceTest` (run thứ 5 khi 4 đang chờ → 429).

### BT-015 50 request tạo run song song với `maxRuns 10` → đúng 10 run
- Ưu tiên: P0 · Loại: Concurrency · Chạy với: Testcontainers Mongo 7
- Loại chạy: repo
- Spec: `backtest.md` §12.6 · Plan: P2 Task 6 Step 2
- Vai trò: ADMIN (service gọi trực tiếp).
- Điều kiện trước: experiment `maxRuns 10`, `maxConcurrent 100` (để chỉ thử `maxRuns`).
- Bước:
  1. 50 luồng gọi `RunCommandService.create` cùng lúc (`CountDownLatch`).
     → Mong đợi: đúng 10 lời gọi trả `runId`, 40 lời gọi ném `BUDGET_EXCEEDED`; `budget.used = 10`; đúng 10 document run.
  2. Lặp với `maxRuns 200`, `maxConcurrent 4`, 20 luồng.
     → Mong đợi: tối đa 4 run `QUEUED`+`RUNNING` sau cùng; `used` = số run tạo thành công.
- Không được xảy ra: `used > maxRuns`; số run khác `used`; quá 4 run chờ (BT-Q8: đếm và tăng trong một thao tác atomic).
- Dọn dẹp: Testcontainers tự huỷ.
- Tự động hoá: JUnit — `BT015_parallelCreateRespectsBudget` | đã có trong plan: `RunCommandServiceTest` (50 request, `maxRuns` 10); bước 2 **Agent phải viết trước**.

### BT-016 Run do AI tạo lưu `aiJobId`; `dataFingerprint` đổi khi dữ liệu đổi
- Ưu tiên: P1 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `backtest.md` §7.7 (`dataFingerprint`), §12.6 (tất định) · Plan: P2 Task 5 (`DataFingerprintCalculator`), Task 6 ("lưu `aiJobId` từ header khi role AI")
- Vai trò: AI, ADMIN.
- Điều kiện trước: BT-002; `aij_bt_explore` seed nếu P3 có (Quy ước).
- Bước:
  1. `Send-BtAi POST /v1/experiments/$ExpAux/runs` QUICK `BT_SELL_MON@1` 2024-01..2024-03.
     → Mong đợi: 202; run có `aiJobId = "aij_bt_explore"` (khi không có P3 guard: giá trị header `X-AI-Job-Id` gửi kèm); `createdBy` là client `trade-bot-ai`.
  2. ADMIN tạo cùng run kèm header `X-AI-Job-Id: aij_fake`.
     → Mong đợi: 202; `aiJobId = null` (chỉ lấy header khi role AI).
  3. So `dataFingerprint` của hai run.
     → Mong đợi: bằng nhau.
  4. Tăng `rev` một ngày dữ liệu trong khoảng: `Invoke-BtMongo "d.candles_m15.updateOne({_id:'BINANCE_UM:BTPAUSDT|2024-02-05'},{`$inc:{rev:1}})"`; tạo lại run QUICK như bước 2.
     → Mong đợi: `dataFingerprint` khác; đặt lại `rev` (`$inc -1`) rồi tạo run thứ tư → fingerprint bằng bước 1.
  5. Tăng `rev` một ngày **ngoài** khoảng (`2023-06-05`) → fingerprint không đổi.
- Không được xảy ra: fingerprint phụ thuộc thời điểm chạy hay thứ tự universe gửi lên.
- Dọn dẹp: đặt lại `rev`.
- Tự động hoá: JUnit E2E — `BT016_aiJobIdAndFingerprint` | **Agent phải viết trước**; đơn vị fingerprint **Agent phải viết trước** (`DataFingerprintCalculatorTest`).

---

## 3. Hàng đợi, runner, huỷ, quá giờ

### BT-020 Runner nhận run, chạy và ghi kết quả
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `backtest.md` §7.7, §7.8, §12.6 · Plan: P2 Task 6 (`BacktestRunner`, `claim`)
- Vai trò: ADMIN.
- Điều kiện trước: BT-010 (một run QUICK 2024-01..2024-03 `DONE` trong `$ExpAux`, gọi là `$RQ`).
- Bước:
  1. Trong lúc run chạy (gọi `GET /v1/runs/<id>` mỗi 500 ms ngay sau khi tạo): ghi lại các trạng thái thấy được.
     → Mong đợi: chuỗi trạng thái con của `QUEUED → RUNNING → DONE`; khi `RUNNING`: `lease.owner` không rỗng, `lease.until` trong khoảng `now + 90..150 giây`, `progress.phase` không rỗng, `progress.pct` không giảm.
  2. `GET /v1/runs/$RQ` (VIEWER).
     → Mong đợi: HTTP 200; `data.status = DONE`; `data.result.portfolio.trades = 65` (13 thứ Hai 2024-01..03 × 5: W 4, L 5, T 4 → 20 TP, 25 SL, 20 TIME_EXIT); không có khoá `oosTrades` ở bất kỳ cấp nào.
  3. `Invoke-BtMongo "printjson(d.backtest_trades.find({runId:'$RQ'},{_id:1,instrumentId:1,n:{`$size:'`$trades'}}).toArray())"`.
     → Mong đợi: 5 document, `_id = "<runId>|BINANCE_UM:BTPxUSDT"`, mỗi document 13 lệnh, `n` của lệnh 1..13 theo `entryTime`.
  4. Đọc `experiments.$ExpAux.variantsTried`.
     → Mong đợi: tăng 1 cho mỗi run QUICK `DONE`.
- Không được xảy ra: run `DONE` thiếu `finishedAt`; `backtest_trades` có document của mã không có lệnh mà thiếu mã có lệnh.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT020_runnerLifecycle` | đã có trong plan: `BacktestRunnerTest` (job xong ghi result + trades).

### BT-021 Hai worker claim cùng lúc chỉ một thắng
- Ưu tiên: P0 · Loại: Concurrency · Chạy với: Testcontainers Mongo 7
- Loại chạy: repo
- Spec: `backtest.md` §12.6 · Plan: P2 Task 6 Step 1, Review Focus 4
- Vai trò: không.
- Điều kiện trước: 1 run `QUEUED`.
- Bước:
  1. Hai luồng gọi `claim("node-1", now, 2m)` và `claim("node-2", now, 2m)` cùng lúc, lặp 100 lần với run mới mỗi lần.
     → Mong đợi: mỗi lần đúng một `Optional` có giá trị; run `RUNNING` với `lease.owner` của bên thắng.
  2. 3 run `QUEUED` với `createdAt` t1 < t2 < t3; claim 3 lần.
     → Mong đợi: thứ tự nhận t1, t2, t3; lần claim thứ tư rỗng.
- Không được xảy ra: hai owner cùng giữ một run.
- Dọn dẹp: Testcontainers.
- Tự động hoá: JUnit — `BT021_claimIsExclusive` | đã có trong plan: `BacktestRunRepositoryImplTest`.

### BT-022 Lease hết hạn → trả về `QUEUED`, `attempts` tăng, rồi chạy xong
- Ưu tiên: P0 · Loại: Recovery · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `backtest.md` §12.6 ("lease hết hạn thì job được trả về `QUEUED`, tối đa 2 lần") · Plan: P2 Task 6 (`requeueExpired`), Review Focus 4
- Vai trò: không (seed DB).
- Điều kiện trước: `New-BtStaleRun $ExpAux run_bt_stale_0 0` — run QUICK `BT_SELL_MON@1` 2024-01..03, `RUNNING`, `lease = {owner: "dead-node", until: now − 1 phút}`, `attempts = 0`.
- Bước:
  1. Đợi tối đa 15 giây, đọc run.
     → Mong đợi: run đã qua `QUEUED` với `attempts = 1` (đọc được `attempts = 1` ở bất kỳ trạng thái sau đó).
  2. `Wait-BtRun run_bt_stale_0 DONE`.
     → Mong đợi: `DONE`; `attempts = 1`; `lease.owner` là node hiện tại (không phải `dead-node`); kết quả 65 lệnh như BT-020.
  3. Seed `run_bt_stale_1` với `attempts = 1`, lease hết hạn → đợi `DONE`.
     → Mong đợi: `attempts = 2`, `DONE`.
- Không được xảy ra: run kẹt `RUNNING` với owner chết quá 15 giây; `attempts` tăng hai lần cho một lần hết hạn.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT022_expiredLeaseRequeued` | đã có trong plan: `BacktestRunRepositoryImplTest` (`requeueExpired` tăng attempts).

### BT-023 Lease hết hạn lần thứ ba → `FAILED LEASE_EXPIRED`
- Ưu tiên: P0 · Loại: Recovery · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `backtest.md` §12.6 · Plan: P2 Task 6 (`attempts < 2` → QUEUED, ngược lại FAILED `LEASE_EXPIRED`)
- Vai trò: không.
- Điều kiện trước: `New-BtStaleRun $ExpAux run_bt_stale_2 2`.
- Bước:
  1. Đợi tối đa 15 giây, đọc run.
     → Mong đợi: `status = FAILED`; `error.code = "LEASE_EXPIRED"`; `attempts = 2`; `finishedAt` có giá trị; không có `backtest_trades` với `runId = run_bt_stale_2`.
  2. `DELETE /v1/runs/run_bt_stale_2` (OPERATOR).
     → Mong đợi: 409 `RUN_ALREADY_FINISHED`.
- Không được xảy ra: run quay lại `QUEUED` lần thứ ba.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT023_leaseExpiredThirdTimeFails` | đã có trong plan: `BacktestRunRepositoryImplTest` (lần 3 FAILED).

### BT-024 Gia hạn lease mỗi 30 giây; `workerSlots` giới hạn số run chạy cùng lúc
- Ưu tiên: P1 · Loại: Pos · Chạy với: Testcontainers Mongo 7
- Loại chạy: repo
- Spec: `backtest.md` §12.6 · Plan: P2 Task 6 (`renew`, `backtestExecutor` = `workerSlots`)
- Vai trò: không.
- Điều kiện trước: engine giả chạy 100 giây; clock thật hoặc lease rút ngắn (`lease 4 s`, gia hạn `1 s`) qua `BacktestProperties`.
- Bước:
  1. Tạo 3 run `QUEUED`, `workerSlots = 2`.
     → Mong đợi: tại mọi thời điểm tối đa 2 run `RUNNING`; run thứ 3 chỉ `RUNNING` sau khi một run xong.
  2. Theo dõi `lease.until` của run đang chạy.
     → Mong đợi: tăng sau mỗi chu kỳ gia hạn; không bao giờ nhỏ hơn `now`; `requeueExpired` không động vào run đang được gia hạn.
- Không được xảy ra: run thứ 3 chạy song song khi slot đầy; lease hết hạn trong lúc worker còn sống.
- Dọn dẹp: Testcontainers.
- Tự động hoá: JUnit — `BT024_leaseRenewAndWorkerSlots` | **Agent phải viết trước**.

### BT-025 Huỷ run `QUEUED` → `CANCELLED` ngay
- Ưu tiên: P0 · Loại: Pos · Chạy với: Testcontainers Mongo 7
- Loại chạy: repo
- Spec: `backtest.md` §12.6 ("hỗ trợ huỷ job"), `aijob.md` §13.4 · Plan: P2 Task 6 (`cancel`: QUEUED → CANCELLED)
- Vai trò: OPERATOR.
- Điều kiện trước: runner tắt (không claim) hoặc slot đầy bởi engine giả chậm; một run `QUEUED`.
- Bước:
  1. `DELETE /v1/runs/{id}` (OPERATOR).
     → Mong đợi: HTTP 200; `status = CANCELLED`, `finishedAt` có giá trị; runner không bao giờ claim run này.
  2. Gọi `DELETE` lần nữa.
     → Mong đợi: 409 `RUN_ALREADY_FINISHED`.
  3. `budget.used` của experiment.
     → Mong đợi: không giảm (BT-Q8); đếm đồng thời giảm 1.
- Không được xảy ra: run đã huỷ vẫn được chạy.
- Dọn dẹp: Testcontainers.
- Tự động hoá: JUnit — `BT025_cancelQueued` | đã có trong plan: `RunCommandServiceTest` (huỷ QUEUED).

### BT-026 Huỷ run `RUNNING` giữa pha tài khoản chung → `CANCELLED`, không ghi lệnh dở dang
- Ưu tiên: P0 · Loại: Pos · Chạy với: Testcontainers Mongo 7
- Loại chạy: repo
- Spec: `backtest.md` §12.6 · Plan: P2 Task 6 Step 3, Review Focus 2
- Vai trò: OPERATOR.
- Điều kiện trước: fixture WF 3 mã × 3 năm với 200 ứng viên; hook trong `ProgressSink` báo khi phase pha tài khoản chung bắt đầu.
- Bước:
  1. Khi phase tài khoản chung của cửa sổ 1 bắt đầu, gọi `cancel`.
     → Mong đợi: `cancelRequested = true` ngay; trong ≤ thời gian xử lý một ứng viên + 1 chu kỳ runner, `status = CANCELLED`; `result = null`; `backtest_trades.countDocuments({runId}) = 0`; ForkJoinPool của job đã shutdown (không còn task chạy sau 5 giây).
  2. Gọi `cancel` lần nữa.
     → Mong đợi: 409 `RUN_ALREADY_FINISHED`.
- Không được xảy ra: `DONE` sau khi đã yêu cầu huỷ; ghi một phần `backtest_trades`.
- Dọn dẹp: Testcontainers.
- Tự động hoá: JUnit — `BT026_cancelRunningStopsForkJoin` | đã có trong plan: `BacktestRunnerTest` (huỷ giữa pha tài khoản chung).

### BT-027 Huỷ run đã kết thúc và run không tồn tại
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.4 · Plan: P2 Task 6 (409 `RUN_ALREADY_FINISHED`), Task 7
- Vai trò: OPERATOR.
- Điều kiện trước: BT-020 (`$RQ` `DONE`), BT-023 (`FAILED`).
- Bước:
  1. `DELETE /v1/runs/$RQ` → Mong đợi: 409 `RUN_ALREADY_FINISHED`; run giữ `DONE` và kết quả.
  2. `DELETE /v1/runs/run_bt_stale_2` → Mong đợi: 409.
  3. `DELETE /v1/runs/run_01JZZZZZZZZZZZZZZZZZZZZZZZ` → Mong đợi: 404 `RUN_NOT_FOUND`.
  4. `GET /v1/runs/run_01JZZZZZZZZZZZZZZZZZZZZZZZ` → Mong đợi: 404 `RUN_NOT_FOUND`.
- Không được xảy ra: xoá document run hoặc `backtest_trades`.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT027_cancelFinishedRun` | đã có trong plan: `RunCommandServiceTest` (huỷ DONE).

### BT-028 Quá `runTimeout` → `FAILED RUN_TIMEOUT`
- Ưu tiên: P1 · Loại: Neg · Chạy với: Testcontainers Mongo 7
- Loại chạy: repo
- Spec: `backtest.md` §12.6 ("timeout mặc định 60 phút") · Plan: P2 Task 6 Step 3 (`runTimeout` 1 s với engine giả chậm)
- Vai trò: không.
- Điều kiện trước: `runTimeout = 1s`, engine giả chạy 10 giây và tôn trọng cờ huỷ.
- Bước:
  1. Tạo run, đợi.
     → Mong đợi: trong ≤ 5 giây `status = FAILED`, `error.code = "RUN_TIMEOUT"`; không có `backtest_trades`; slot worker được trả lại (run kế tiếp được claim).
  2. Kiểm cấu hình mặc định: `BacktestProperties.runTimeout = 60m`, `workerSlots = 2`.
- Không được xảy ra: job tiếp tục chạy ngầm sau khi `FAILED`.
- Dọn dẹp: Testcontainers.
- Tự động hoá: JUnit — `BT028_runTimeout` | đã có trong plan: `BacktestRunnerTest` (timeout).

### BT-029 Khởi động lại service khi run đang chạy
- Ưu tiên: P1 · Loại: Recovery · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `backtest.md` §12.6 · Plan: P2 Task 6
- Vai trò: ADMIN.
- Điều kiện trước: tạo WF `BT_SELL_ALL11@1` 2020–2024 với `searchSpace {"tp.ratio":{"values":[2,3]},"exit.maxBars":{"min":4,"max":200,"step":1}}` (394 tổ hợp → 200 ứng viên, đủ lâu) vào `$ExpAux`.
- Bước:
  1. Khi run `RUNNING`, dừng service (kill process), đợi 3 phút (lease 2 phút hết hạn), khởi động lại.
     → Mong đợi: trong 15 giây sau khi service lên, run được claim lại với `attempts = 1`; sau đó `DONE` hoặc huỷ bằng `DELETE` → `CANCELLED`.
  2. `backtest_trades` của run.
     → Mong đợi: nếu `DONE`: 11 document; nếu `CANCELLED`: 0 document. Không có document thừa từ lần chạy bị ngắt.
- Không được xảy ra: run kẹt `RUNNING` vĩnh viễn; lệnh trùng do lần chạy trước ghi dở.
- Dọn dẹp: huỷ run nếu còn chạy.
- Tự động hoá: thủ công (local) | không tự động hoá ở repo; BT-022 phủ logic.

---

## 4. QUICK: chỉ số, tài khoản chung và giả lập lệnh

### BT-040 QUICK 5 mã × 5 năm: chỉ số tài khoản chung khớp tính tay
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `backtest.md` §12.2, §12.3, §12.4 (QUICK), `aijob.md` §13.4 · Plan: P2 Task 1, 2, 5 (QUICK: verdict + warning `QUICK_NOT_APPROVABLE`)
- Vai trò: ADMIN, VIEWER.
- Điều kiện trước: `$btSeedCandles`, `$btSetupApi`, BT-002.
- Bước:
  1. `$R3 = New-BtRun $ExpMain (Get-BtFx 'run-p-quick.json')`; `Wait-BtRun $R3 DONE`.
     → Mong đợi: `DONE` trong 60 giây.
  2. `GET /v1/runs/$R3` (VIEWER), đọc `data.result.portfolio`.
     → Mong đợi: `trades = 1305`; `exitReasons = {TP: 435, SL: 435, TIME_EXIT: 435}` (khoá `TIME_EXIT`, BT-Q1); `winRatePct = 33.3333`; `expectancyR = 0.333333`; `totalR = 435`; `profitFactor = 2.0`; `maxDrawdownPct = 5.0`; `cagrPct = 115.0240`; `calmar = 23.0048`; `avgBarsHeld = 2.0`; `longestLosingStreak = 5` (5 lệnh `SL` cùng giờ, `r = 0` không tính là thua, BT-Q5).
  3. Đọc `data.result.perYear`.
     → Mong đợi: 5 phần tử 2020..2024; `returnPct` = 132.4714, 100.7708, 111.3377, 132.4714, 100.7708; `maxDdPct = 5.0` mỗi năm; `trades` = 260, 260, 260, 260, 265.
  4. Đọc `data.result.verdict`.
     → Mong đợi: `pass = true`; 6 check có `threshold`, `actual`, `pass`; `warnings` chứa `"QUICK_NOT_APPROVABLE"`; `perWindow = []`; `liveParams = null` (BT-Q12).
  5. Đọc `data.result.perInstrument`.
     → Mong đợi: 5 phần tử theo thứ tự universe; mỗi mã `trades = 261`, `totalR = 87`, `maxDrawdownPct = 1.0`, `cagrPct = 18.4855`.
- Không được xảy ra: `exitReasons` có khoá lạ (`INVALIDATED`, `TIME_EXIT`); lãi đơn thay vì lãi kép (vốn cuối ≠ 460 380.8696 ± 0.01 khi engine trả đường vốn).
- Dọn dẹp: giữ `$R3`.
- Tự động hoá: JUnit E2E — `BT040_quickPortfolioMetrics` | **Agent phải viết trước**: assert đủ các giá trị ở bước 2–5; đơn vị có trong plan Task 1 (`PerformanceCalculatorTest` 3 lệnh 2 năm).

### BT-041 Lệnh của QUICK: trường chi tiết, giá và `context`
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `backtest.md` §7.8, §12.1 · Plan: P2 Task 3 (`CompactTrade`, `SimTrade`, context), Task 6
- Vai trò: VIEWER.
- Điều kiện trước: BT-040.
- Bước:
  1. `GET /v1/runs/$R3/trades?instrument=BINANCE_UM:BTPAUSDT&page=0&size=3`.
     → Mong đợi: 3 lệnh đầu theo `entryTime` (BT-Q12): `n = 1, 2, 3`; thứ Hai 2020-01-06, 2020-01-13, 2020-01-20.
  2. Lệnh `n = 1` (W):
     → Mong đợi: `signalTime = 2020-01-06T10:00:00Z`; `entryTime = 2020-01-06T11:00:00Z`; `entry = 100`; `sl = 101`; `tp = 98`; `exit = 98`; `exitReason = TP`; `r = 2.0`; `mfeR = 2.1`; `maeR = -0.4`; `barsHeld = 1`; `window = null` (QUICK); `portfolioTaken = true`; `context.dow = MON`; `context.slAtr` trong `[1.1, 1.3]`; `context.htfTrend = UNKNOWN`, `context.volRegime = UNKNOWN` (2020-01 chưa đủ 200 nến D1 / 1 năm dữ liệu; BT-Q6, RS-Q10).
  3. Lệnh `n = 2` (L):
     → Mong đợi: `exit = 101`; `exitReason = SL`; `r = -1.0`; `mfeR = 0.4`; `maeR = -1.1` (không cắt ở SL, BT-Q6); `barsHeld = 1`.
  4. Lệnh `n = 3` (T):
     → Mong đợi: `exitReason = TIME_EXIT`; `exit = 100`; `r = 0`; `barsHeld = 4`; `exitTime = 2020-01-20T15:00:00Z` (thời điểm đóng nến H1 thứ 4, BT-Q6).
  5. `context.hourUtc` của cả ba lệnh.
     → Mong đợi: `10` (theo `signalTime`, BT-Q6).
- Không được xảy ra: `entry` là close nến tín hiệu thay vì open nến kế tiếp; TP tính từ close thay vì giá vào.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT041_quickTradeFields` | **Agent phải viết trước**.

### BT-042 Mỗi mã có tài khoản ảo riêng
- Ưu tiên: P1 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `backtest.md` §12.2 ("Theo từng mã") · Plan: P2 Task 1 (`perInstrument`)
- Vai trò: VIEWER.
- Điều kiện trước: BT-040.
- Bước:
  1. Đọc `data.result.perInstrument[0]` của `$R3`.
     → Mong đợi: `instrumentId = BINANCE_UM:BTPAUSDT`; `trades = 261`; `winRatePct = 33.3333`; `expectancyR = 0.333333`; `cagrPct = 18.4855` (vốn cuối 23 360.2170); `maxDrawdownPct = 1.0`; `calmar = 18.4855`.
  2. So 5 phần tử `perInstrument`.
     → Mong đợi: giống nhau trừ `instrumentId` (dữ liệu 5 mã giống hệt).
- Không được xảy ra: chỉ số từng mã dùng vốn của tài khoản chung (CAGR 115%).
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT042_perInstrumentAccount` | **Agent phải viết trước**.

### BT-043 Phí và trượt giá trong R của backtest
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `backtest.md` §12.1 ("phí theo `feeBps` cả hai chiều, trượt giá luôn bất lợi") · Plan: P2 Global Constraints (simulator chung P1)
- Vai trò: ADMIN.
- Điều kiện trước: BT-002.
- Bước:
  1. `$R7 = New-BtRun $ExpAux (Get-BtFx 'run-fee-quick.json')` (QUICK `BT_SELL_FEE@1`, 2020-01-01..2020-12-31); đợi `DONE`.
  2. `GET /v1/runs/$R7/trades?size=3`.
     → Mong đợi: lệnh W `r = 1.8614`; lệnh L `r = -1.1407`; lệnh T `r = -0.14` (mỗi giá trị ± 1e-4); `entry`, `exit` lưu giá thô hoặc giá sau trượt nhất quán với P1 `SimTrade`.
  3. `data.result.portfolio`.
     → Mong đợi: `trades = 52` (W 18, L 17, T 17); `totalR = 11.7333`; `expectancyR = 0.225640`; `winRatePct = 34.6154` (18/52); `exitReasons = {TP: 18, SL: 17, TIME_EXIT: 17}`.
- Không được xảy ra: phí tính một chiều; trượt giá có lợi cho lệnh.
- Dọn dẹp: giữ `$R7` cho BT-083.
- Tự động hoá: JUnit E2E — `BT043_feesAndSlippage` | **Agent phải viết trước**.

### BT-044 Tài khoản chung tối đa 10 vị thế: mã thứ 11 `portfolioTaken = false`
- Ưu tiên: P0 · Loại: Boundary · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `backtest.md` §7.8 (`portfolioTaken`), §12.2 (ưu tiên tín hiệu sớm rồi thứ tự universe) · Plan: P2 Task 2
- Vai trò: ADMIN.
- Điều kiện trước: BT-002.
- Bước:
  1. `$R8 = New-BtRun $ExpAux (Get-BtFx 'run-all11-quick.json')` (QUICK `BT_SELL_ALL11@1`, 2020); đợi `DONE`.
  2. `GET /v1/runs/$R8/trades?instrument=BINANCE_UM:BTFEEUSDT&size=100`.
     → Mong đợi: 52 lệnh, tất cả `portfolioTaken = false`.
  3. Đếm lệnh `portfolioTaken = true` của 10 mã còn lại bằng `Invoke-BtMongo` trên `backtest_trades`.
     → Mong đợi: 520 (10 × 52); không lệnh nào `false`.
  4. `data.result.portfolio`.
     → Mong đợi: `trades = 520`; `totalR = 210` (P5: 5 × (36 − 17) = 95; Q5: 5 × (50 − 27) = 115).
  5. `data.result.perInstrument` của `BTFEEUSDT`.
     → Mong đợi: vẫn có, `trades = 52`, `totalR = 11.7333` (lệnh không được tài khoản chung nhận vẫn tính cho từng mã).
- Không được xảy ra: mã bị bỏ là mã khác `BTFEEUSDT` (sai thứ tự universe); `trades` tài khoản chung tính cả lệnh `portfolioTaken = false`.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT044_portfolioMaxPositions` | đã có trong plan: `PortfolioSimulatorTest` (11 lệnh cùng giờ); E2E **Agent phải viết trước**.

### BT-045 Lãi kép, rủi ro theo vốn hiện tại và mark-to-market
- Ưu tiên: P0 · Loại: Pos · Chạy với: JUnit
- Loại chạy: repo
- Spec: `backtest.md` §12.2, §12.3 · Plan: P2 Task 1, 2
- Vai trò: không.
- Điều kiện trước: không.
- Bước:
  1. `PortfolioSimulator.run` với lệnh +2R rồi lệnh −1R (cùng mã, nối tiếp).
     → Mong đợi: vốn 10 000 → 10 200 → 10 098 (lệnh 2 rủi ro 1% của 10 200).
  2. Lệnh giữ 3 nến với close lần lượt khiến lỗ tạm −0.8R rồi thoát +1R.
     → Mong đợi: đường vốn có điểm 9 920; `maxDrawdownPct = 0.8` (MTM tính cả lỗ chưa chốt).
  3. Hai lệnh cùng `entryTime`, `instrumentOrder` 2 và 1, `maxConcurrent = 1`.
     → Mong đợi: lệnh `instrumentOrder = 1` được nhận.
  4. `PerformanceCalculator`: đường vốn không giảm, CAGR > 0 → `calmar = +∞`; CAGR ≤ 0, DD = 0 → `calmar = 0`.
     → Mong đợi: JSON hoá `+∞` theo quy ước codec (BT-Q12) không làm hỏng response.
  5. Hai lệnh thua cách nhau bởi một lệnh `r = 0` → `longestLosingStreak` theo BT-Q5.
- Không được xảy ra: lãi đơn; DD chỉ tính trên vốn đã chốt.
- Dọn dẹp: không.
- Tự động hoá: JUnit — `BT045_compoundingAndMtm` | đã có trong plan: `PortfolioSimulatorTest`, `PerformanceCalculatorTest`; bước 4–5 **Agent phải viết trước**.

### BT-046 Tín hiệu khi đang giữ lệnh bị bỏ qua
- Ưu tiên: P1 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `backtest.md` §12.1 ("mỗi cặp (setup, mã) chỉ có một vị thế") · Plan: P2 Task 3 Step 1
- Vai trò: ADMIN.
- Điều kiện trước: setup `BT_SELL_HOLD@1` (`BTPAUSDT`, `stopLoss.bufferAtr 1`, `timeExit.maxBars 200`): SL ≈ 101.84, TP ≈ 96.31, không nến nào chạm → mọi lệnh thoát theo thời gian ở `r = 0` sau 200 nến H1 (tới thứ Ba tuần sau 18:00–19:00).
- Bước:
  1. QUICK `BT_SELL_HOLD@1` 2020-01-01..2020-12-31 vào `$ExpAux`; đợi `DONE`.
  2. Đọc trades.
     → Mong đợi: 26 lệnh (thứ Hai `w` chẵn 0, 2, …, 50); `exitReason = TIME_EXIT`, `r = 0`, `barsHeld = 200` cho mọi lệnh; không có lệnh vào thứ Hai `w` lẻ.
- Không được xảy ra: 52 lệnh (tín hiệu khi đang giữ lệnh được nhận); hai lệnh chồng thời gian trên cùng mã.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT046_signalWhileHoldingIgnored` | đã có trong plan: `InstrumentPassTest` (tín hiệu khi đang giữ lệnh bị bỏ qua).

### BT-047 Gap giá, tín hiệu vô hiệu và lỗ hổng dữ liệu trong backtest
- Ưu tiên: P1 · Loại: Edge · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `backtest.md` §12.1 (gap → khớp giá mở; README §19 mục 2 ghi khác, BT-Q14) · Plan: P2 Global Constraints
- Vai trò: ADMIN.
- Điều kiện trước: `BTGAPUSDT` theo mẫu P, thêm 3 tuần đặc biệt (02 §30):
  - 2020-01-06 (W thường): nến M15 `11:15` mở `101.5` (vượt SL 101) → gap khi đang giữ lệnh.
  - 2020-01-13 (L thường): nến M15 `11:00` mở `101.2` → giá vào đã vượt SL → `INVALIDATED`.
  - 2020-01-20 (T thường): thiếu 4 nến M15 `12:00–12:45` → lỗ hổng dữ liệu khi đang giữ lệnh.
- Bước:
  1. QUICK `BT_SELL_GAP@1` 2020-01-01..2020-03-31 vào `$ExpAux`; đợi `DONE`.
  2. Lệnh 2020-01-06.
     → Mong đợi: `exitReason = SL`; `exit = 101.5`; `r = -1.5`; `barsHeld = 1`.
  3. Tín hiệu 2020-01-13.
     → Mong đợi: không có lệnh trong `backtest_trades` (BT-Q2: `INVALIDATED` không lưu, không tính); `result.skipped.invalidated` của `BTGAPUSDT` = 1 (BT-Q2).
  4. Lệnh 2020-01-20.
     → Mong đợi: không có lệnh; `result.skipped.dataGap` của `BTGAPUSDT` = 1; run không `FAILED` (BT-Q3).
  5. `data.result.portfolio`.
     → Mong đợi: `trades = 11`; `exitReasons = {TP: 4, SL: 4, TIME_EXIT: 3}`; `totalR = 3.5`.
- Không được xảy ra: gap khớp ở giá SL 101 (`r = -1`); lệnh `INVALIDATED` được tính `r = 0` làm sai expectancy; run `FAILED` vì một ngày thiếu nến.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT047_gapInvalidatedAndDataHole` | **Agent phải viết trước** (BT-Q2, BT-Q3 đã chốt); đơn vị gap đã có ở P1 `TradeSimulatorTest`.

---

## 5. Walk-forward

### BT-050 Walk-forward P5: cửa sổ, ứng viên, bộ được chọn và `liveParams`
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `backtest.md` §7.7 (`perWindow`, `paramStability`, `liveParams`), §12.4 · Plan: P2 Task 4, 5
- Vai trò: ADMIN, VIEWER.
- Điều kiện trước: BT-002.
- Bước:
  1. `$R1 = New-BtRun $ExpMain (Get-BtFx 'run-p-wf.json')`; `Wait-BtRun $R1 DONE`.
     → Mong đợi: `DONE` trong 180 giây; trong lúc chạy `progress.phase` có dạng `WINDOW k/6` ở một thời điểm.
  2. `GET /v1/runs/$R1` → `data.result.perWindow`.
     → Mong đợi: 6 phần tử, `train`/`test` đúng bảng cửa sổ ở đầu file; mỗi phần tử `candidatesTried = 2`, `bestParams = {"tp.ratio": 2}`, `trainObjective > 0` (Calmar train của ứng viên ratio 2); `test.trades` = 130, 130, 130, 130, 130, 135.
  3. `data.result.paramStability`.
     → Mong đợi: `byParam["tp.ratio"] = {cv: 0, values: [2,2,2,2,2,2]}`; `score = 1.0`; không có warning `LOW_PARAM_STABILITY`.
  4. `data.result.liveParams`.
     → Mong đợi: `{"tp.ratio": 2}`; `liveParamsWindow = ["2023-01", "2024-12"]` (lần chọn thêm trên 24 tháng cuối dữ liệu, không có đoạn test, không tính vào `perWindow`, BT-Q7).
  5. `experiments.$ExpMain.variantsTried`.
     → Mong đợi: tăng đúng 12 (6 cửa sổ × 2 ứng viên) so với trước run; `distinctSetupVersions` tăng 1 nếu là phiên bản setup đầu tiên của experiment.
- Không được xảy ra: cửa sổ có đoạn test vượt 2024-12; `bestParams` là ratio 3.
- Dọn dẹp: giữ `$R1`.
- Tự động hoá: JUnit E2E — `BT050_walkForwardWindowsAndSelection` | đã có trong plan: `BacktestEngineTest` (WF chọn đúng ứng viên), `WalkForwardPlannerTest`.

### BT-051 Walk-forward P5: chỉ số ngoài mẫu và verdict PASS
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `backtest.md` §12.4 (ghép đoạn test), §12.5 · Plan: P2 Task 1, 5
- Vai trò: VIEWER.
- Điều kiện trước: BT-050.
- Bước:
  1. `data.result.portfolio` của `$R1`.
     → Mong đợi: `trades = 785`; `exitReasons = {TP: 260, SL: 260, TIME_EXIT: 265}`; `totalR = 260`; `expectancyR = 0.331210`; `winRatePct = 33.1210`; `profitFactor = 2.0`; `maxDrawdownPct = 5.0`; `cagrPct = 114.4240` (BT-Q4); `calmar = 22.8848`.
  2. `data.result.perYear`.
     → Mong đợi: 2022: `returnPct 111.3377`, `trades 260`; 2023: `132.4714`, 260; 2024: `100.7708`, 265. Không có 2020, 2021.
  3. `data.result.verdict.checks` (thứ tự không quan trọng).
     → Mong đợi:

     | `name` | `threshold` | `actual` | `pass` |
     |---|---|---|---|
     | `oosYears` | 3 | 3.0 (36 tháng test / 12, BT-Q4) | true |
     | `totalTrades` | 100 | 785 | true |
     | `profitableInstrumentsPct` | 70 | 100 | true |
     | `maxDrawdownPct` | 20 | 5.0 | true |
     | `cagrPct` | 15 | 114.4240 | true |
     | `worstYearPct` | −10 | 100.7708 | true |

     `verdict.pass = true`; `warnings` không có `QUICK_NOT_APPROVABLE`, `LOW_PARAM_STABILITY`, `MANY_VARIANTS_TRIED`.
  4. `data.result.perInstrument`.
     → Mong đợi: 5 mã, mỗi mã `trades = 157`, `testWindows = 6`, `cagrPct = 18.4122`, `maxDrawdownPct = 1.0`.
- Không được xảy ra: lệnh của đoạn huấn luyện lọt vào OOS (trades > 785); `oosYears = 2.99` làm check trượt.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT051_walkForwardOosVerdictPass` | **Agent phải viết trước**.

### BT-052 Chỉ lưu lệnh ngoài mẫu của bộ được chọn; collection nén zstd và index
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `backtest.md` §7.7 (index), §7.8 · Plan: P2 Task 6 (`BacktestCollectionsInitializer`)
- Vai trò: không (đọc DB).
- Điều kiện trước: BT-050.
- Bước:
  1. `Invoke-BtMongo "printjson(d.backtest_trades.aggregate([{`$match:{runId:'$R1'}},{`$unwind:'`$trades'},{`$group:{_id:'`$trades.window',n:{`$sum:1},minT:{`$min:'`$trades.entryTime'},maxT:{`$max:'`$trades.entryTime'}}},{`$sort:{_id:1}}]).toArray())"`.
     → Mong đợi: 6 nhóm `window` 0..5 với `n` = 130, 130, 130, 130, 130, 135; `minT` của window 0 ≥ `2022-01-01`; không có lệnh trước 2022.
  2. Đếm document: `d.backtest_trades.countDocuments({runId:'$R1'})`.
     → Mong đợi: 5.
  3. `printjson(d.getCollectionInfos({name:'backtest_trades'})[0].options)`.
     → Mong đợi: `storageEngine.wiredTiger.configString` chứa `block_compressor=zstd`.
  4. `printjson(d.backtest_runs.getIndexes())`.
     → Mong đợi: có `{status: 1, createdAt: 1}` và `{experimentId: 1, createdAt: -1}`.
- Không được xảy ra: lệnh của ứng viên ratio 3 được lưu; mỗi lệnh một document.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT052_onlyOosTradesStoredZstd` | **Agent phải viết trước**.

### BT-053 Walk-forward Q5: verdict FAIL vì thụt vốn 22.62%
- Ưu tiên: P0 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `backtest.md` §12.5 · Plan: P2 Task 1, 5
- Vai trò: ADMIN.
- Điều kiện trước: BT-002.
- Bước:
  1. `$R2 = New-BtRun $ExpMain (Get-BtFx 'run-q-wf.json')`; đợi `DONE`.
  2. `data.result.portfolio`.
     → Mong đợi: `trades = 785`; `exitReasons = {TP: 400, SL: 385}` (`TIME_EXIT` 0); `totalR = 415`; `expectancyR = 0.528662`; `maxDrawdownPct = 22.6219`; `cagrPct = 240.3477`; `calmar = 10.6246`.
  3. `data.result.verdict`.
     → Mong đợi: `pass = false`; check `maxDrawdownPct` = `{threshold: 20, actual: 22.6219, pass: false}`; 5 check còn lại `pass = true` (`worstYearPct actual = 214.0679`).
  4. `data.result.perInstrument[0]`.
     → Mong đợi: `maxDrawdownPct = 4.9010`, `cagrPct = 31.0030`, `trades = 157`.
  5. `GET /v1/runs/$R2` vẫn trả `status = DONE` (verdict FAIL không phải lỗi run).
- Không được xảy ra: verdict FAIL làm run `FAILED`; DD tài khoản chung tính trên một mã.
- Dọn dẹp: giữ `$R2`.
- Tự động hoá: JUnit E2E — `BT053_walkForwardVerdictFailDrawdown` | **Agent phải viết trước**; biên từng check có trong plan: `VerdictPolicyTest`.

### BT-054 Ngoài mẫu 2.5 năm → FAIL `oosYears`
- Ưu tiên: P1 · Loại: Boundary · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `backtest.md` §12.5 (`oosYears ≥ 3`) · Plan: P2 Task 1, 4
- Vai trò: ADMIN.
- Điều kiện trước: BT-002.
- Bước:
  1. `$R4 = New-BtRun $ExpMain (Get-BtFx 'run-p-wf-oos25.json')` (period `2020-07-01..2024-12-31`); đợi `DONE`.
  2. `data.result.perWindow`.
     → Mong đợi: 5 cửa sổ, chỉ số 0..4, test 2022-07..12, 2023-01..06, 2023-07..12, 2024-01..06, 2024-07..12; `test.trades` = 130, 130, 130, 130, 135.
  3. `data.result.portfolio` và `verdict`.
     → Mong đợi: `trades = 655`; `totalR = 210`; `maxDrawdownPct = 5.0`; `cagrPct = 108.5615`; `perYear[2022].returnPct = 35.0996`; check `oosYears = {threshold: 3, actual: 2.5, pass: false}` (30 tháng / 12); các check khác đạt; `pass = false`.
- Không được xảy ra: `oosYears` làm tròn lên 3.
- Dọn dẹp: giữ `$R4`.
- Tự động hoá: JUnit E2E — `BT054_oosYearsBelowThreshold` | **Agent phải viết trước**.

### BT-055 Mã lịch sử ngắn chỉ tham gia cửa sổ đủ dữ liệu; mẫu số `profitableInstrumentsPct`
- Ưu tiên: P0 · Loại: Edge · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `backtest.md` §12.4 (mã lịch sử ngắn), §12.5 (mẫu số ≥ 5 lệnh và ≥ 2 cửa sổ) · Plan: P2 Task 4 (`eligible`), Task 5, Review Focus 3
- Vai trò: ADMIN.
- Điều kiện trước: `BTSHRTUSDT` có dữ liệu từ 2022-06-01 (đủ warmup cho cửa sổ 5, train từ 2022-07; không đủ cho cửa sổ 4, train từ 2022-01 — BT-Q16).
- Bước:
  1. `$R6 = New-BtRun $ExpAux (Get-BtFx 'run-short-wf.json')` (`BT_SELL_SHORT@1`, như `$R1`); đợi `DONE`.
  2. `data.result.perInstrument` của `BTSHRTUSDT`.
     → Mong đợi: `testWindows = 1` (chỉ cửa sổ 5); `trades = 27`; mọi lệnh `window = 5`, `entryTime` trong 2024-07..2024-12; `totalR = 9`.
  3. `data.result.portfolio.trades` và check `profitableInstrumentsPct`.
     → Mong đợi: `trades = 812` (785 + 27); `profitableInstrumentsPct.actual = 100` với mẫu số 5 mã (BTSHRT bị loại vì 1 cửa sổ); nếu response có `denominator`/`eligibleInstruments` thì bằng 5.
  4. `$R1` và `$R6` có cùng `bestParams` mọi cửa sổ.
- Không được xảy ra: `BTSHRTUSDT` có lệnh trước 2024-07; mã này làm run `FAILED`.
- Dọn dẹp: giữ `$R6`.
- Tự động hoá: JUnit E2E — `BT055_shortHistoryInstrument` | đã có trong plan: `BacktestEngineTest` (mã ngắn chỉ có lệnh từ cửa sổ đủ dữ liệu), `VerdictPolicyTest` (mẫu số).

### BT-056 Không mã nào đủ dữ liệu → `FAILED NO_ELIGIBLE_WINDOW`
- Ưu tiên: P0 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `backtest.md` §12.4 · Plan: P2 Review Focus 3, Task 6 (`NO_ELIGIBLE_WINDOW` 422)
- Vai trò: ADMIN.
- Điều kiện trước: `BTNEWUSDT` có dữ liệu từ 2023-01-01.
- Bước:
  1. WF `BT_SELL_NEW@1` 2020-01-01..2024-12-31 vào `$ExpAux` → HTTP 202 (BT-Q8: kiểm khi chạy, không kiểm ở API).
  2. Đợi tối đa 60 giây.
     → Mong đợi: `status = FAILED`; `error.code = "NO_ELIGIBLE_WINDOW"`; `result = null`; không có `backtest_trades`.
  3. QUICK `BT_SELL_NEW@1` 2023-01-01..2024-12-31.
     → Mong đợi: `DONE`, có lệnh (QUICK không cần cửa sổ).
- Không được xảy ra: run `DONE` với 0 lệnh và verdict FAIL thay vì `FAILED`; 500.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT056_noEligibleWindow` | đã có trong plan: Task 4 test, Review Focus 3.

### BT-057 Dò ngẫu nhiên > 200 tổ hợp: seed cố định, `maxCandidates`, chọn khi hoà
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `backtest.md` §12.4 (dò ngẫu nhiên, seed cố định, thử hết khi ≤ `maxCandidates`) · Plan: P2 Task 4 (`RandomSearchSampler`)
- Vai trò: ADMIN.
- Điều kiện trước: BT-002.
- Bước:
  1. WF `BT_SELL_MON@1` như `$R1` nhưng `searchSpace = {"tp.ratio":{"values":[2,3]},"exit.maxBars":{"min":4,"max":200,"step":1}}` (394 tổ hợp), `seed 42`, vào `$ExpAux`; đợi `DONE` (tối đa 600 giây) → `$RS1`.
     → Mong đợi: mỗi cửa sổ `candidatesTried = 200`.
  2. `bestParams` các cửa sổ.
     → Mong đợi: `tp.ratio = 2`; `exit.maxBars ≤ 167` (giữ lệnh ≥ 168 nến bỏ mất tín hiệu tuần sau); các ứng viên ratio 2 với `maxBars ≤ 167` hoà Calmar → chọn ứng viên chỉ số nhỏ nhất (BT-Q9), nên `bestParams` giống nhau ở cả 6 cửa sổ và `paramStability.score = 1.0`.
  3. Tạo lại run y hệt (`$RS2`).
     → Mong đợi: `perWindow[*].bestParams`, `trainObjective` giống `$RS1` từng giá trị.
  4. Run giống bước 1 nhưng `seed 7` (`$RS3`).
     → Mong đợi: `candidatesTried = 200`; `tp.ratio = 2`; `exit.maxBars` có thể khác `$RS1`.
  5. Run giống bước 1 vào `$ExpSmall` (`search.maxCandidates 20`) — cần `PATCH budget` nếu hết.
     → Mong đợi: `candidatesTried = 20` mỗi cửa sổ.
- Không được xảy ra: ứng viên trùng nhau; `candidatesTried` > 200; hai lần cùng seed khác kết quả.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT057_randomSearchSeeded` | đã có trong plan: `RandomSearchSamplerTest` (cùng seed, liệt kê hết khi ≤ 200, không trùng).

### BT-058 `minTradesTrain`: ứng viên ít lệnh không được chọn
- Ưu tiên: P1 · Loại: Boundary · Chạy với: JUnit + Mongo thật
- Loại chạy: repo
- Spec: `backtest.md` §12.4 (`minTradesTrain` 30) · Plan: P2 Task 5 Step 1
- Vai trò: không.
- Điều kiện trước: fixture engine: ứng viên A Calmar cao nhưng 29 lệnh train, ứng viên B Calmar thấp hơn với 30 lệnh.
- Bước:
  1. Chạy WF một cửa sổ.
     → Mong đợi: chọn B; ứng viên 30 lệnh được xét (biên bằng ngưỡng đạt).
  2. Mọi ứng viên < 30 lệnh.
     → Mong đợi: cửa sổ `bestParams = null`, đoạn test không có lệnh, run vẫn `DONE`; `liveParams` theo lần chọn thêm trên 24 tháng cuối; nếu lần đó cũng không ứng viên nào đủ 30 lệnh thì `liveParams = null` và duyệt run này trả `APPROVAL_VERDICT_FAILED` (BT-Q7).
- Không được xảy ra: chọn A; run `FAILED`.
- Dọn dẹp: không.
- Tự động hoá: JUnit — `BT058_minTradesTrain` | đã có trong plan: `BacktestEngineTest` (`minTradesTrain` loại ứng viên ít lệnh); bước 2 **Agent phải viết trước**.

### BT-059 Tất định: cùng đầu vào cho JSON giống hệt; 1 luồng và 6 luồng như nhau
- Ưu tiên: P0 · Loại: Determinism · Chạy với: JUnit + Mongo thật
- Loại chạy: repo, local
- Spec: `backtest.md` §12.6 (tính tất định), README §15 · Plan: P2 Global Constraints, Task 5 Step 2
- Vai trò: ADMIN (local).
- Điều kiện trước: BT-050.
- Bước:
  1. (local) Tạo lại run y hệt `$R1` trong `$ExpAux` → `$R1b`; đợi `DONE`. So `result` của hai run sau khi bỏ khoá phụ thuộc run (`runId` nếu có trong result), bằng `Compare-BtResult $R1 $R1b` (02 §30, so JSON sắp khoá).
     → Mong đợi: giống hệt; `dataFingerprint`, `engineVersion`, `seed` giống.
  2. (local) So `backtest_trades` hai run (bỏ `_id`, `runId`).
     → Mong đợi: giống hệt từng lệnh.
  3. (repo) `BacktestDeterminismTest`: chạy WF hai lần → `codec.toJson(result)` giống; ForkJoinPool 1 luồng và 6 luồng → giống.
- Không được xảy ra: khác ở chữ số thập phân cuối do thứ tự cộng song song.
- Dọn dẹp: không.
- Tự động hoá: JUnit — `BT059_deterministicResult` | đã có trong plan: `BacktestDeterminismTest`; bước 1–2 **Agent phải viết trước** (E2E).

### BT-060 Độ nhạy tham số (`result.sensitivity`)
- Ưu tiên: P2 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: README §21 mục 3 · Plan: P2 "Quyết định trong plan" (bản đồ độ nhạy), Task 5 Step 3
- Vai trò: VIEWER.
- Điều kiện trước: BT-057 (`$RS1`).
- Bước:
  1. `data.result.sensitivity` của `$RS1`.
     → Mong đợi: có `byParam["tp.ratio"]` và `byParam["exit.maxBars"]`; mỗi tham số ≤ 10 nhóm `{from, to, count, meanCalmar, maxCalmar}`; tổng `count` mỗi tham số = 200 (ứng viên của cửa sổ huấn luyện mới nhất); nhóm `tp.ratio = 2` có `meanCalmar` lớn hơn nhóm `3`.
  2. Lưới 2 chiều.
     → Mong đợi: `x = "tp.ratio"`, `y = "exit.maxBars"` (hai tham số đầu của search space); `cells` là ma trận `[len(y)][len(x)]` (hàng theo `y`); ô không có ứng viên là `null`.
  3. `$R1` (2 ứng viên, 1 tham số).
     → Mong đợi: `byParam["tp.ratio"]` 2 nhóm; không có lưới 2 chiều.
- Không được xảy ra: chạy thêm backtest để tính độ nhạy (thời gian run tăng gấp đôi).
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT060_sensitivity` | đã có trong plan: `SensitivityCalculatorTest`.

### BT-061 Mốc ngẫu nhiên (`result.randomBaseline`)
- Ưu tiên: P2 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: README §21 mục 3 · Plan: P2 "Quyết định trong plan" (mốc ngẫu nhiên)
- Vai trò: VIEWER.
- Điều kiện trước: BT-050, BT-059 (`$R1`, `$R1b`).
- Bước:
  1. `data.result.randomBaseline` của `$R1`.
     → Mong đợi: có `repeats = 20` (hoặc tương đương), `expectancyMean`, `expectancyP95`, `beatsBaseline`; trên dữ liệu phẳng lệnh ngẫu nhiên gần như luôn thoát thời gian với `r ≈ 0` → `expectancyP95 < 0.331210` và `beatsBaseline = true`.
  2. So `$R1` và `$R1b`.
     → Mong đợi: `randomBaseline` giống hệt (seed = run seed).
  3. `verdict.pass` không đổi theo `beatsBaseline` (chỉ cảnh báo).
- Không được xảy ra: `beatsBaseline = false` làm verdict FAIL.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT061_randomBaseline` | đã có trong plan: `RandomBaselineCalculatorTest`.

### BT-062 Đoạn giữ lại `holdoutMonths`
- Ưu tiên: P2 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: README §21 mục 3 · Plan: P2 "Quyết định trong plan" (holdout mặc định 0), Task 4
- Vai trò: ADMIN.
- Điều kiện trước: experiment `$ExpHold` tạo với `walkForward {trainMonths 24, testMonths 6, stepMonths 6, mode ROLLING, holdoutMonths 6}`.
- Bước:
  1. WF `BT_SELL_MON@1` 2020-01-01..2024-12-31 vào `$ExpHold`; đợi `DONE`.
  2. `perWindow`.
     → Mong đợi: 5 cửa sổ, test cuối 2024-01..2024-06; không cửa sổ nào chạm 2024-07..12.
  3. `result.holdout`.
     → Mong đợi: `trades = 135` (27 thứ Hai × 5); `totalR = 45`; `maxDrawdownPct = 5.0`.
  4. `liveParams` và `verdict`.
     → Mong đợi: `liveParams = {"tp.ratio": 2}`, `liveParamsWindow = ["2022-07", "2024-06"]` (24 tháng kết thúc trước holdout, BT-Q7); verdict chấm trên OOS 2022-01..2024-06 → `oosYears = 2.5` → `pass = false`; holdout không có trong `checks`.
  5. `backtest_trades` của run.
     → Mong đợi: chỉ lệnh OOS (650 lệnh); lệnh holdout không lưu, chỉ có metrics (BT-Q7).
- Không được xảy ra: lệnh holdout ảnh hưởng verdict; `holdoutMonths` mặc định khác 0.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT062_holdout` | **Agent phải viết trước**.

### BT-063 Đếm phương án đã thử và cảnh báo `MANY_VARIANTS_TRIED`
- Ưu tiên: P2 · Loại: Boundary · Chạy với: Mongo thật
- Loại chạy: local
- Spec: README §21 mục 3 · Plan: P2 "Quyết định trong plan" (đếm phương án), Task 6
- Vai trò: ADMIN.
- Điều kiện trước: experiment `$ExpVar` mới.
- Bước:
  1. QUICK `BT_SELL_MON@1` 2024-01..03 → đợi `DONE`; đọc `variantsTried`.
     → Mong đợi: 1; `distinctSetupVersions = 1`.
  2. Đặt `variantsTried = 999` bằng DB; tạo QUICK nữa → `DONE`.
     → Mong đợi: `variantsTried = 1000`; `verdict.warnings` của run này không có `MANY_VARIANTS_TRIED` (1000 không > 1000).
  3. Tạo QUICK nữa.
     → Mong đợi: `variantsTried = 1001`; `verdict.warnings` chứa `MANY_VARIANTS_TRIED`.
  4. QUICK `BT_SELL_Q@1` cùng experiment.
     → Mong đợi: `distinctSetupVersions = 2`.
- Không được xảy ra: run `FAILED`/`CANCELLED` làm tăng `variantsTried` (BT-Q8).
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT063_variantsTried` | **Agent phải viết trước**.

### BT-064 Độ ổn định tham số thấp → cảnh báo, không chặn
- Ưu tiên: P1 · Loại: Boundary · Chạy với: JUnit
- Loại chạy: repo
- Spec: `backtest.md` §12.4 (độ ổn định) · Plan: P2 Task 1 (`ParamStabilityCalculator`)
- Vai trò: không.
- Điều kiện trước: không.
- Bước:
  1. `score({"lookback": [150,160,140]})`.
     → Mong đợi: CV = độ lệch chuẩn tổng thể / trung bình = 8.1650 / 150 = 0.0544 (BT-Q12); `score = 0.9456`.
  2. Tham số chuỗi `["WICK","WICK","CLOSE"]`.
     → Mong đợi: CV = 1 − 2/3 = 0.3333.
  3. Bộ giá trị cho `score = 0.6` và `0.5999`.
     → Mong đợi: 0.6 không cảnh báo; 0.5999 có `LOW_PARAM_STABILITY`; cả hai `verdict.pass` không đổi.
  4. CV > 1 → `score = 0` (cắt về [0, 1]).
- Không được xảy ra: điểm âm; cảnh báo làm FAIL.
- Dọn dẹp: không.
- Tự động hoá: JUnit — `BT064_paramStability` | đã có trong plan: `ParamStabilityCalculatorTest`.

### BT-065 Ngưỡng verdict đúng bằng ngưỡng là đạt
- Ưu tiên: P0 · Loại: Boundary · Chạy với: JUnit
- Loại chạy: repo
- Spec: `backtest.md` §12.5 · Plan: P2 Task 1 Step 1
- Vai trò: không.
- Điều kiện trước: không.
- Bước: với `OosSummary` dựng tay, mỗi check hai ca:
  1. `oosYears` 3.0 → đạt; 2.99 → trượt.
  2. `totalTrades` 100 → đạt; 99 → trượt.
  3. `profitableInstrumentsPct` 70 → đạt; 69.99 → trượt. Mẫu số loại mã 4 lệnh và mã 1 cửa sổ; mẫu số 0 → check trượt với `actual = 0` (BT-Q12).
  4. `maxDrawdownPct` 20 → đạt; 20.01 → trượt.
  5. `cagrPct` 15 → đạt; 14.99 → trượt.
  6. `worstYearPct` −10 → đạt; −10.01 → trượt.
  7. Experiment ghi đè `maxDrawdownPct 25` → actual 22.62 đạt.
- Không được xảy ra: so sánh chặt (`>`) thay vì `≥`/`≤`.
- Dọn dẹp: không.
- Tự động hoá: JUnit — `BT065_verdictBoundaries` | đã có trong plan: `VerdictPolicyTest`; bước 3 (mẫu số 0) và 7 **Agent phải viết trước**.

---

## 6. Lịch sử lệnh (`GET /runs/{id}/trades`)

### BT-070 Phân trang lệnh, `size` tối đa 500
- Ưu tiên: P0 · Loại: Boundary · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.5 ("size tối đa 500") · Plan: P2 Task 7 (`size=501` → 400)
- Vai trò: VIEWER.
- Điều kiện trước: BT-050 (`$R1`, 785 lệnh OOS).
- Bước:
  1. `GET /v1/runs/$R1/trades?page=0&size=500`.
     → Mong đợi: HTTP 200; 500 phần tử; `totalElements = 785`; `totalPages = 2`; sắp `entryTime` tăng rồi thứ tự universe (BT-Q12); phần tử có `instrumentId`, `n`, `window`, các trường §7.8.
  2. `page=1&size=500`.
     → Mong đợi: 285 phần tử; không trùng phần tử trang 0 (so `instrumentId|n`).
  3. `page=2&size=500`.
     → Mong đợi: 200, mảng rỗng.
  4. `size=501`.
     → Mong đợi: HTTP 400; `data.errors[0].field = "size"`.
  5. `size=0`, `page=-1`.
     → Mong đợi: HTTP 400 với `field` tương ứng.
  6. Không truyền `size`.
     → Mong đợi: kích thước mặc định của core 1.0.0 (ghi lại giá trị).
- Không được xảy ra: trả cả 785 lệnh khi `size` > 500; thứ tự thay đổi giữa hai lần gọi.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT070_tradesPaging` | đã có trong plan: `RunControllerTest` (`size=501` → 400).

### BT-071 Lọc lệnh theo mã, lý do thoát, cửa sổ, năm, khoảng R
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.5 · Plan: P2 Task 7 (lọc `exitReason=SL&year=2024`)
- Vai trò: VIEWER, AI.
- Điều kiện trước: BT-050.
- Bước (đọc `totalElements`, `size=500`):

  | Query | Mong đợi |
  |---|---|
  | `exitReason=SL&year=2024` | 90 |
  | `instrument=BINANCE_UM:BTPAUSDT&exitReason=TP` | 52 |
  | `instrument=BINANCE_UM:BTPAUSDT` | 157 |
  | `window=0` / `window=5` | 130 / 135 |
  | `window=6` | 0 |
  | `year=2022` / `year=2021` | 260 / 0 |
  | `exitReason=TIME_EXIT` | 265 |
  | `minR=1` | 260 |
  | `maxR=-0.5` | 260 |
  | `minR=0&maxR=0` | 265 (hai đầu gồm cả biên, BT-Q12) |
  | `instrument=BINANCE_UM:NOPEUSDT` | 0 |
  | `instrument=BINANCE_UM:BTPAUSDT&exitReason=SL&year=2023&window=2` | 9 (thứ Hai L của 2023-01..06, một mã) |

  Lặp vài query bằng `Send-BtAi`.
  → Mong đợi: kết quả giống VIEWER.
- Không được xảy ra: `year` lọc theo `exitTime` thay vì `entryTime` (cùng ngày nên không phân biệt ở fixture; BT-Q12); lọc `exitReason` phân biệt hoa thường khác tài liệu.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT071_tradesFilters` | **Agent phải viết trước** (bảng query).

### BT-072 Tham số lọc sai và run chưa xong
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.5 · Plan: P2 Task 7
- Vai trò: VIEWER.
- Điều kiện trước: BT-050; một run `RUNNING` ma `run_bt_ghost_t` (`New-BtGhostRun $ExpAux run_bt_ghost_t`).
- Bước:
  1. `exitReason=FOO` → Mong đợi: 400 `field = exitReason`.
  2. `minR=abc` → Mong đợi: 400 `field = minR`.
  3. `minR=2&maxR=1` → Mong đợi: 400 `field = minR` (BT-Q12).
  4. `year=20x4`, `window=-1` → Mong đợi: 400.
  5. Run không tồn tại → Mong đợi: 404 `RUN_NOT_FOUND`.
  6. `GET /v1/runs/run_bt_ghost_t/trades` → Mong đợi: 422 `RUN_NOT_DONE` (BT-Q12).
- Không được xảy ra: 500.
- Dọn dẹp: xoá `run_bt_ghost_t`.
- Tự động hoá: JUnit E2E — `BT072_tradesInvalidQuery` | **Agent phải viết trước**.

---

## 7. Phân tích lệnh thua (`loss-analysis`)

### BT-080 Loss-analysis theo lý do thoát, mã, năm, số nến giữ, MFE trước khi thua
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.5 · Plan: P2 Task 8
- Vai trò: VIEWER.
- Điều kiện trước: BT-050. "Lệnh thua" = `r < 0` (BT-Q5).
- Bước:
  1. `GET /v1/runs/$R1/loss-analysis?dims=exitReason,instrument,year,barsHeldBucket,mfeBeforeLoss`.
     → Mong đợi: HTTP 200; `overall` (nếu có) `trades 785`, `avgR 0.331210`, số lệnh thua 260.
  2. Chiều `exitReason`:

     | Giá trị | `trades` | `winRatePct` | `avgR` | `totalR` | `pctOfLosses` |
     |---|---|---|---|---|---|
     | `TP` | 260 | 100 | 2.0 | 520 | 0 |
     | `SL` | 260 | 0 | −1.0 | −260 | 100 |
     | `TIME_EXIT` | 265 | 0 | 0 | 0 | 0 |

  3. Chiều `instrument`: 5 giá trị, mỗi giá trị `trades 157`, `winRatePct 33.1210`, `avgR 0.331210`, `totalR 52`, `pctOfLosses 20`.
  4. Chiều `year`:

     | Năm | `trades` | `winRatePct` | `avgR` | `totalR` | `pctOfLosses` |
     |---|---|---|---|---|---|
     | 2022 | 260 | 32.6923 | 0.326923 | 85 | 32.6923 |
     | 2023 | 260 | 34.6154 | 0.365385 | 95 | 32.6923 |
     | 2024 | 265 | 32.0755 | 0.301887 | 80 | 34.6154 |

  5. Chiều `barsHeldBucket`: `1–3` → `trades 520`, `winRatePct 50`, `avgR 0.5`, `totalR 260`, `pctOfLosses 100`; `4–8` → `trades 265`, `avgR 0`, `pctOfLosses 0`; các bucket `9–24`, `25–48`, `>48` không xuất hiện (BT-Q12).
  6. Chiều `mfeBeforeLoss` (chỉ trên lệnh thua): `NONE` → `trades 260`, `avgR −1.0`, `pctOfLosses 100`; `GE_0_5R`, `GE_1R` → 0.
  7. `findings`.
     → Mong đợi: đúng các nhóm có `avgR ≤ 0.331210 − 0.3 = 0.031210` và `trades ≥ 20`: `exitReason=SL`, `exitReason=TIME_EXIT`, `barsHeldBucket=4–8`, `mfeBeforeLoss=NONE`. Không có `year=2024` (0.301887), không có `instrument`.
- Không được xảy ra: `pctOfLosses` tính trên tổng lệnh thay vì lệnh thua; `TIME_EXIT` `r = 0` bị tính là thua.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT080_lossAnalysisCoreDims` | **Agent phải viết trước** (bảng trên); đơn vị có trong plan: `LossAnalysisCalculatorTest`.

### BT-081 Đủ 10 chiều, chiều bối cảnh luôn được tính
- Ưu tiên: P1 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.5 ("các chiều bối cảnh luôn được tính, kể cả khi setup không dùng chúng") · Plan: P2 Task 8 (`Dimension`)
- Vai trò: VIEWER.
- Điều kiện trước: BT-050.
- Bước:
  1. `dims=exitReason,htfTrend,volRegime,slAtrBucket,hourUtc,dow,instrument,year,mfeBeforeLoss,barsHeldBucket`.
     → Mong đợi: HTTP 200; đủ 10 chiều; mỗi chiều (trừ `mfeBeforeLoss`) tổng `trades` = 785.
  2. `slAtrBucket`: một nhóm `1–2` với 785 lệnh (BT-Q12 cho nhãn bucket).
  3. `dow`: một nhóm `MON` 785; `hourUtc`: một nhóm `10` với 785 (BT-Q6).
  4. `htfTrend`: một nhóm `UP` 785 (giá = EMA200 → `UP`); `volRegime`: một nhóm `MID` 785 (ATR/giá không đổi → `MID`) (BT-Q6).
  5. Không truyền `dims`.
     → Mong đợi: trả đủ 10 chiều (BT-Q12).
- Không được xảy ra: thiếu chiều bối cảnh vì setup không dùng EMA/ATR.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT081_lossAnalysisAllDims` | **Agent phải viết trước**.

### BT-082 Ngưỡng "phát hiện nổi bật": ít hơn 20 lệnh không thành finding
- Ưu tiên: P0 · Loại: Boundary · Chạy với: Mongo thật + JUnit
- Loại chạy: local, repo
- Spec: `aijob.md` §13.5 (≥ 0.3R và ≥ 20 lệnh) · Plan: P2 Task 8 Step 1
- Vai trò: VIEWER.
- Điều kiện trước: BT-043 (`$R7`, QUICK `BTFEEUSDT` 2020: W 18 `+1.8614`, L 17 `−1.1407`, T 17 `−0.14`; avgR chung 0.225640).
- Bước:
  1. (local) `GET /v1/runs/$R7/loss-analysis?dims=exitReason,mfeBeforeLoss`.
     → Mong đợi: số lệnh thua 34 (SL 17 + TIME_EXIT 17, vì `r < 0`); `exitReason=SL` `pctOfLosses 50`, `avgR −1.1407`; `exitReason=TIME_EXIT` `pctOfLosses 50`, `avgR −0.14`; `mfeBeforeLoss=NONE` `trades 34`, `avgR −0.640350`.
  2. `findings`.
     → Mong đợi: chỉ `mfeBeforeLoss=NONE` (34 lệnh); `SL`, `TIME_EXIT` thấp hơn ngưỡng nhưng chỉ 17 lệnh → không phải finding.
  3. (repo) `LossAnalysisCalculatorTest`: nhóm `volRegime=HIGH` 25 lệnh avgR thấp hơn chung 0.4R → finding; 19 lệnh → không; đúng 20 lệnh và đúng 0.3R → finding (biên gồm).
- Không được xảy ra: finding cho nhóm 17 lệnh; biên 20 lệnh/0.3R bị loại.
- Dọn dẹp: không.
- Tự động hoá: JUnit — `BT082_findingThresholds` | đã có trong plan: `LossAnalysisCalculatorTest` (25 vs 19); biên 20/0.3 và E2E **Agent phải viết trước**.

### BT-083 Loss-analysis: tham số sai, run chưa xong, không tồn tại
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.5 · Plan: P2 Task 8 (`dims` lạ → 400)
- Vai trò: VIEWER.
- Điều kiện trước: BT-050; run ma `RUNNING`.
- Bước:
  1. `dims=exitReason,foo` → Mong đợi: 400 `field = dims`, message nêu `foo`.
  2. `dims=EXIT_REASON` (viết hoa enum) → Mong đợi: 400 `field = dims` (chỉ nhận camelCase, BT-Q12).
  3. Run `RUNNING` → Mong đợi: 422 `RUN_NOT_DONE`.
  4. Run không tồn tại → Mong đợi: 404 `RUN_NOT_FOUND`.
  5. Run `DONE` có 0 lệnh dựng bằng DB (`New-BtEmptyRun run_bt_empty`, setup `BT_EMPTY@1` không có trong `setups` nên không ảnh hưởng summary) → Mong đợi: 200, mọi chiều rỗng, `findings = []`, không chia cho 0.
- Không được xảy ra: 500; `NaN` trong JSON.
- Dọn dẹp: xoá run ma.
- Tự động hoá: JUnit E2E — `BT083_lossAnalysisInvalid` | **Agent phải viết trước**.

---

## 8. Leaderboard và so sánh run

### BT-090 Leaderboard: sắp xếp, lọc verdict, giới hạn và `variantsTried`
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.4 (leaderboard, mỗi dòng kèm check không đạt) · Plan: P2 Task 8 (`LeaderboardQueryService`)
- Vai trò: VIEWER.
- Điều kiện trước: `$ExpMain` chỉ có `$R1`, `$R2`, `$R3`, `$R4` (các run khác tạo trong `$ExpAux`).
- Bước:
  1. `GET /v1/experiments/$ExpMain/leaderboard?sort=calmar`.
     → Mong đợi: thứ tự `$R3` (23.0048), `$R1` (22.8848), `$R4` (21.7123), `$R2` (10.6246); mỗi dòng có `runId`, `setup` (`BT_SELL_MON@1`…), `mode`, chỉ số chính (`cagrPct`, `maxDrawdownPct`, `calmar`, `profitableInstrumentsPct`, `totalTrades`), `pass`, `failedChecks`; đầu response có `variantsTried = 35` (12 + 12 + 1 + 10).
  2. `verdict=FAIL`.
     → Mong đợi: `$R2` với `failedChecks = [{name: maxDrawdownPct, threshold: 20, actual: 22.6219}]`; `$R4` với `failedChecks = [{name: oosYears, threshold: 3, actual: 2.5}]`.
  3. `verdict=PASS`.
     → Mong đợi: `$R1`, `$R3` (QUICK có `pass = true` kèm warning `QUICK_NOT_APPROVABLE`, vẫn có mặt, BT-Q10).
  4. `sort=cagr` → `$R2`, `$R3`, `$R1`, `$R4`. `sort=maxDd` → `$R1`, `$R3`, `$R4` (cùng 5.0, hoà xếp theo `createdAt` tăng, BT-Q9), cuối là `$R2`. `sort=profitablePct` → cả 4 cùng 100, xếp theo quy tắc hoà.
  5. `sort=calmar&limit=2` → 2 dòng `$R3`, `$R1`.
  6. `sort=foo` → 400 `field = sort`; `verdict=MAYBE` → 400; `limit=0` → 400; experiment không tồn tại → 404 `EXPERIMENT_NOT_FOUND`.
  7. Run `FAILED`/`CANCELLED`/`QUEUED` trong experiment (thêm run ma `RUNNING` vào `$ExpMain`).
     → Mong đợi: không xuất hiện trong leaderboard; xoá run ma sau bước này.
- Không được xảy ra: sắp `maxDd` giảm dần (run DD lớn lên đầu); dòng thiếu `failedChecks`.
- Dọn dẹp: xoá run ma.
- Tự động hoá: JUnit E2E — `BT090_leaderboard` | đã có trong plan: `LeaderboardQueryServiceTest` (sắp đúng, lọc PASS).

### BT-091 So sánh hai run cạnh nhau
- Ưu tiên: P1 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.4 (`GET /runs/{a}/compare/{b}`) · Plan: P2 Task 8 (`RunComparisonQueryService`)
- Vai trò: VIEWER.
- Điều kiện trước: BT-050, BT-053, BT-057.
- Bước:
  1. `GET /v1/runs/$R1/compare/$R2`.
     → Mong đợi: hai cột `a`, `b` với setup `BT_SELL_MON@1` / `BT_SELL_Q@1`; `delta.cagrPct = 125.9237` (b − a); `delta.maxDrawdownPct = 17.6219`; `delta.totalTrades = 0`; khác biệt tham số: `liveParams` giống (`tp.ratio 2`), `searchSpace` giống → danh sách khác biệt rỗng.
  2. `GET /v1/runs/$R1/compare/$RS1`.
     → Mong đợi: `searchSpace` khác ở `exit.maxBars` (chỉ có ở b); `liveParams` khác ở `exit.maxBars` nếu có.
  3. `GET /v1/runs/$R1/compare/$R1` → 200, mọi delta 0.
  4. Một run không tồn tại → 404 `RUN_NOT_FOUND`; run chưa `DONE` → 422 `RUN_NOT_DONE`.
- Không được xảy ra: delta ngược dấu với tài liệu API (ghi rõ `b − a` hay `a − b`).
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT091_compareRuns` | đã có trong plan: `AnalysisControllerTest` (compare chỉ ra tham số khác).

---

## 9. Báo cáo

### BT-100 Báo cáo run: JSON và HTML tự chứa
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.6 · Plan: P2 Task 9
- Vai trò: ADMIN, VIEWER.
- Điều kiện trước: BT-050.
- Bước:
  1. `POST /v1/runs/$R1/report` (ADMIN).
     → Mong đợi: HTTP 200/201; `data.reportId` khớp `^rep_[0-9A-HJKMNP-TV-Z]{26}$` → `$Rep1`.
  2. `GET /v1/reports/$Rep1.json` (VIEWER).
     → Mong đợi: envelope `ApiResponse`; `data.kind = RUN`; `data.ref = $R1`; có `verdict.pass = true`, `portfolio.cagrPct = 114.4240`, `perInstrument` (kèm số cửa sổ tham gia 6), `perYear`, `perWindow`, `paramStability`, `sensitivity`, `randomBaseline`, `lossAnalysis`.
  3. `curl.exe -s -D - "$base/v1/reports/$Rep1.html" -H "Authorization: Bearer $env:BT_TOKEN_VIEWER" -o rep1.html`.
     → Mong đợi: HTTP 200; `Content-Type: text/html` (charset UTF-8); không có envelope JSON; file có phần tử với `id` cố định: `summary` (kết luận đạt/không đạt), `equity`, `drawdown`, `per-instrument`, `per-year`, `per-window`, `param-stability`, `sensitivity`, `random-baseline`, `loss-analysis` (`holdout` chỉ khi có, BT-Q11); ít nhất hai `<svg` chứa `<path`; không có `<script src=`, `<link rel="stylesheet" href=`, `http://`/`https://` tải tài nguyên ngoài.
  4. Mở `rep1.html` bằng trình duyệt offline (tắt mạng).
     → Mong đợi: hiển thị đủ biểu đồ và bảng.
  5. `Invoke-BtMongo "printjson(d.reports.findOne({_id:'$Rep1'},{kind:1,ref:1,createdBy:1,createdAt:1}))"`.
     → Mong đợi: có document, `createdBy` admin, không có trường hết hạn/TTL.
- Không được xảy ra: HTML gọi CDN; số liệu trong HTML khác JSON.
- Dọn dẹp: không (báo cáo lưu vĩnh viễn).
- Tự động hoá: JUnit E2E — `BT100_runReport` | đã có trong plan: `ThymeleafReportRendererTest` (tiêu đề, không `<script src=`, SVG `<path`), `ReportControllerTest`.

### BT-101 Báo cáo experiment
- Ưu tiên: P1 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.6 ("báo cáo experiment liệt kê ý tưởng gốc, các phương án đã thử, bảng xếp hạng và ghi chú") · Plan: P2 Task 9
- Vai trò: AI, VIEWER.
- Điều kiện trước: BT-005 (2 ghi chú), BT-090.
- Bước:
  1. `Send-BtAi POST /v1/experiments/$ExpMain/report`.
     → Mong đợi: `reportId` → `$Rep2`; document `reports` có `aiJobId = aij_bt_explore` (khi có header).
  2. `GET /v1/reports/$Rep2.json`.
     → Mong đợi: `kind = EXPERIMENT`; `intent` đúng nguyên văn BT-002; `variantsTried = 35`; leaderboard 4 dòng như BT-090 bước 1; `notes` 2 phần tử.
  3. `GET /v1/reports/$Rep2.html`.
     → Mong đợi: có các `id` `intent`, `variants`, `leaderboard`, `notes` (BT-Q11); chứa nguyên văn `intent`, `35`, 4 `runId`, 2 ghi chú.
- Không được xảy ra: báo cáo experiment thiếu run FAIL.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT101_experimentReport` | **Agent phải viết trước**.

### BT-102 Báo cáo: run chưa xong, không tồn tại, quyền
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.6 · Plan: P2 Task 9 (run chưa `DONE` → 422 `RUN_NOT_DONE`)
- Vai trò: ADMIN, OPERATOR, VIEWER.
- Điều kiện trước: run ma `RUNNING`; run `FAILED` (`run_bt_stale_2`).
- Bước:
  1. `POST /v1/runs/<run ma>/report` (ADMIN) → Mong đợi: 422 `RUN_NOT_DONE`.
  2. `POST /v1/runs/run_bt_stale_2/report` → Mong đợi: 422 `RUN_NOT_DONE`.
  3. `POST /v1/runs/run_01JZZZZZZZZZZZZZZZZZZZZZZZ/report` → Mong đợi: 404 `RUN_NOT_FOUND`.
  4. `GET /v1/reports/rep_01JZZZZZZZZZZZZZZZZZZZZZZZ.json` và `.html` → Mong đợi: 404 `REPORT_NOT_FOUND`, envelope JSON cho cả hai (BT-Q12).
  5. OPERATOR, VIEWER `POST /v1/runs/$R1/report` → Mong đợi: 403.
  6. `GET /v1/reports/$Rep1.xml` → Mong đợi: 404 hoặc 406.
- Không được xảy ra: tạo document `reports` cho request lỗi.
- Dọn dẹp: xoá run ma.
- Tự động hoá: JUnit E2E — `BT102_reportErrors` | đã có trong plan: `ReportCommandServiceTest` (422), `ReportControllerTest` (401/403).

### BT-103 Báo cáo là ảnh chụp bất biến; nội dung người dùng được escape
- Ưu tiên: P1 · Loại: Security · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.6 (lưu vĩnh viễn) · Plan: P2 Task 9
- Vai trò: ADMIN.
- Điều kiện trước: BT-101.
- Bước:
  1. Thêm ghi chú mới vào `$ExpMain`; đọc lại `$Rep2.json`.
     → Mong đợi: vẫn 2 ghi chú (báo cáo đã tạo không đổi).
  2. Tạo experiment `$ExpXss` với `title = "<script>alert(1)</script>"`, `intent = "<img src=x onerror=alert(1)>"`, ghi chú `"</td><script>alert(2)</script>"`; tạo QUICK `BT_SELL_MON@1` 2024-01..03, đợi `DONE`; tạo báo cáo experiment và báo cáo run.
     → Mong đợi: HTML chứa `&lt;script&gt;` và `&lt;img`; không có thẻ `<script>` hay thuộc tính `onerror` thật; mở trình duyệt không bật hộp thoại.
- Không được xảy ra: XSS lưu trữ qua báo cáo.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT103_reportSnapshotAndEscaping` | **Agent phải viết trước**.

---

## 10. Duyệt và tắt setup

Thứ tự chạy: BT-111 → BT-119 (không đổi trạng thái setup `BT_SELL_MON`), BT-110, BT-120, BT-125, nhóm 11, rồi BT-122. Mọi request duyệt dùng body `{"runId": "...", "reason": "..."}`.

### BT-110 ADMIN duyệt `BT_SELL_MON@1` bằng run đạt → `@2 APPROVED` với `liveParams`
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.3 (vòng đời phiên bản) · Plan: P2 Task 10 (`approve`, audit `SETUP_APPROVE`)
- Vai trò: ADMIN.
- Điều kiện trước: BT-050 (`$R1` `DONE`, pass, `finishedAt` trong 30 ngày); `BT_SELL_MON@1` `DRAFT`; chưa có bản `APPROVED`.
- Bước:
  1. `Invoke-BtApi POST /v1/setups/BT_SELL_MON/versions/1/approve $env:BT_TOKEN_ADMIN '{"runId":"<R1>","reason":"Duyệt sau khi xem báo cáo BT"}'`.
     → Mong đợi: HTTP 200; `data.code = BT_SELL_MON`, `data.version = 2`, `data.status = APPROVED`.
  2. `GET /v1/setups/BT_SELL_MON/versions/2`.
     → Mong đợi: `status = APPROVED`; `origin.fromVersion = 1`; `approval = {runId: <R1>, reason, approvedBy: <admin>, approvedAt ≈ now, liveParamsWindow, forced: false}`; `takeProfit.ratio = 2` (đã áp `liveParams`); các phần khác giống `@1`.
  3. `GET /v1/setups/BT_SELL_MON/versions/1`.
     → Mong đợi: vẫn `DRAFT`, không đổi; `$R1.setup` vẫn `{code: BT_SELL_MON, version: 1}`.
  4. `Invoke-BtMongo "printjson(d.audit_log.find({action:'SETUP_APPROVE'}).sort({_id:-1}).limit(1).toArray())"`.
     → Mong đợi: một bản ghi: actor admin, target `BT_SELL_MON@2` (kèm `fromVersion 1`, `runId`), `forced: false`.
  5. `Invoke-BtMongo "printjson(d.setups.getIndexes())"`.
     → Mong đợi: có unique partial index `{code: 1}` với `partialFilterExpression: {status: "APPROVED"}`.
- Không được xảy ra: sửa tại chỗ `@1`; hai bản `APPROVED` cùng code.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT110_approveCreatesNewVersion` | đã có trong plan: `SetupApprovalCommandServiceTest`.

### BT-111 Rào chắn: `reason` trống
- Ưu tiên: P0 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.3 · Plan: P2 Task 10 (`APPROVAL_REASON_REQUIRED`)
- Vai trò: ADMIN.
- Điều kiện trước: BT-050.
- Bước:
  1. Duyệt `BT_SELL_MON@1` bằng `$R1` với `reason` = `""`, `"   "`, và không có trường `reason`.
     → Mong đợi: mỗi lần HTTP 422 `SETUP_APPROVAL_REJECTED`; `data.errors` chứa đúng một phần tử `{field: "reason", code: "APPROVAL_REASON_REQUIRED"}`.
  2. Đếm `d.setups.countDocuments({code:'BT_SELL_MON'})` và audit.
     → Mong đợi: không có phiên bản mới; không có audit `SETUP_APPROVE` mới.
- Không được xảy ra: 400 thay vì 422; tạo phiên bản.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT111_guardReasonRequired` | đã có trong plan: `ApprovalGuardTest`.

### BT-112 Rào chắn: run QUICK, run chưa `DONE`
- Ưu tiên: P0 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.3, `backtest.md` §12.4 ("kết quả QUICK không đủ điều kiện để duyệt") · Plan: P2 Task 10, Review Focus 1
- Vai trò: ADMIN.
- Điều kiện trước: BT-040 (`$R3`); run ma `WALK_FORWARD` `RUNNING` của `BT_SELL_MON@1` (`New-BtGhostRun $ExpAux run_bt_ghost_wf WALK_FORWARD`).
- Bước:
  1. Duyệt `@1` bằng `$R3`.
     → Mong đợi: HTTP 422 `SETUP_APPROVAL_REJECTED`; `data.errors` = `[{field: "runId", code: "APPROVAL_RUN_NOT_WALK_FORWARD"}]` (dù verdict QUICK `pass = true`).
  2. Duyệt `@1` bằng `run_bt_ghost_wf`.
     → Mong đợi: 422; `data.errors` = `[{code: "APPROVAL_RUN_NOT_DONE"}]`; không kèm `APPROVAL_VERDICT_FAILED` (BT-Q17).
- Không được xảy ra: 500 khi run chưa có `result`.
- Dọn dẹp: xoá run ma.
- Tự động hoá: JUnit E2E — `BT112_guardQuickOrNotDone` | đã có trong plan: `ApprovalGuardTest`.

### BT-113 Rào chắn: run khác setup, verdict trượt, universe không phủ
- Ưu tiên: P0 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.3, `backtest.md` §12.6 ("điều kiện duyệt bắt buộc lần chạy phải phủ đủ universe") · Plan: P2 Task 10
- Vai trò: ADMIN.
- Điều kiện trước: BT-053 (`$R2`), BT-054 (`$R4`). Tạo `$R5 = New-BtRun $ExpAux (Get-BtFx 'run-p-wf-4inst.json')` (universe `BTPA..BTPD`), đợi `DONE` → pass (4 mã, `maxDrawdownPct 4.0`).
- Bước:
  1. Duyệt `BT_SELL_MON@1` bằng `$R2` (run của `BT_SELL_Q@1`).
     → Mong đợi: 422; `data.errors` chứa `APPROVAL_RUN_MISMATCH` (có thể kèm `APPROVAL_UNIVERSE_NOT_COVERED` vì universe Q5).
  2. Duyệt `BT_SELL_MON@1` bằng `$R4`.
     → Mong đợi: 422; `data.errors = [{code: "APPROVAL_VERDICT_FAILED"}]`.
  3. Duyệt `BT_SELL_MON@1` bằng `$R5`.
     → Mong đợi: 422; `data.errors = [{code: "APPROVAL_UNIVERSE_NOT_COVERED"}]`; message hoặc `data` nêu mã thiếu `BINANCE_UM:BTPEUSDT`.
- Không được xảy ra: run có universe rộng hơn setup bị từ chối (xem BT-114).
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT113_guardMismatchVerdictUniverse` | đã có trong plan: `ApprovalGuardTest`.

### BT-114 Universe run rộng hơn universe setup vẫn đạt rào chắn phủ
- Ưu tiên: P2 · Loại: Edge · Chạy với: JUnit
- Loại chạy: repo
- Spec: `aijob.md` §13.3 ("không phủ toàn bộ universe") · Plan: P2 Task 10
- Vai trò: không.
- Điều kiện trước: setup universe {A, B}; run universe {A, B, C}, verdict pass.
- Bước:
  1. `ApprovalGuard.check`.
     → Mong đợi: không có `APPROVAL_UNIVERSE_NOT_COVERED`.
  2. Setup universe dạng tag/nhóm (nếu P1 hỗ trợ `universe.tags`): so trên danh sách mã đã phân giải tại thời điểm duyệt.
- Không được xảy ra: so bằng nhau tuyệt đối thay vì tập con.
- Dọn dẹp: không.
- Tự động hoá: JUnit — `BT114_guardUniverseSuperset` | **Agent phải viết trước**.

### BT-115 Rào chắn: run cũ hơn 30 ngày
- Ưu tiên: P1 · Loại: Boundary · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.3 ("run cũ hơn 30 ngày") · Plan: P2 Task 10 (`finishedAt < now − 30 ngày`)
- Vai trò: ADMIN.
- Điều kiện trước: BT-050; lưu `finishedAt` gốc của `$R1`.
- Bước:
  1. Đặt `finishedAt = now − 31 ngày` cho `$R1` bằng DB; duyệt `@1` bằng `$R1`.
     → Mong đợi: 422; `data.errors = [{code: "APPROVAL_RUN_TOO_OLD"}]`.
  2. (repo) `ApprovalGuard.check(now)` với `finishedAt = now − 30 ngày` đúng (biên, BT-Q17) và `now − 29 ngày 23 giờ` → không có `APPROVAL_RUN_TOO_OLD`. Không chạy bước này ở local vì duyệt thành công sẽ đổi trạng thái setup.
  3. Đặt lại `finishedAt` gốc.
- Không được xảy ra: so theo `createdAt` thay vì `finishedAt` (BT-Q17).
- Dọn dẹp: đặt lại `finishedAt` (bắt buộc trước BT-110).
- Tự động hoá: JUnit E2E — `BT115_guardRunTooOld` | đã có trong plan: `ApprovalGuardTest`; biên 30 ngày **Agent phải viết trước**.

### BT-116 Nhiều vi phạm trả cùng lúc
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.3 · Plan: P2 Task 10 (`List<FieldError>`)
- Vai trò: ADMIN.
- Điều kiện trước: BT-040, BT-053.
- Bước:
  1. Duyệt `BT_SELL_MON@1` bằng `$R3` với `reason ""`.
     → Mong đợi: 422; `data.errors` chứa `APPROVAL_REASON_REQUIRED` và `APPROVAL_RUN_NOT_WALK_FORWARD`.
  2. Duyệt `BT_SELL_MON@1` bằng `$R2` với `reason ""`.
     → Mong đợi: chứa `APPROVAL_REASON_REQUIRED`, `APPROVAL_RUN_MISMATCH`, `APPROVAL_VERDICT_FAILED`.
- Không được xảy ra: chỉ trả lỗi đầu tiên.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT116_guardMultipleErrors` | **Agent phải viết trước**.

### BT-117 Duyệt phiên bản hoặc run không tồn tại
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.3 · Plan: P2 Task 10
- Vai trò: ADMIN.
- Điều kiện trước: BT-050.
- Bước:
  1. `POST /v1/setups/BT_SELL_MON/versions/99/approve` bằng `$R1` → Mong đợi: 404 `SETUP_NOT_FOUND`.
  2. `POST /v1/setups/BT_NOPE/versions/1/approve` → Mong đợi: 404 `SETUP_NOT_FOUND`.
  3. `runId = run_01JZZZZZZZZZZZZZZZZZZZZZZZ` → Mong đợi: 404 `RUN_NOT_FOUND` (BT-Q17).
  4. Thiếu `runId` → Mong đợi: 400 `field = runId`.
- Không được xảy ra: 500.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT117_approveNotFound` | **Agent phải viết trước**.

### BT-118 AI, VIEWER, OPERATOR không duyệt và không tắt được
- Ưu tiên: P0 · Loại: Security · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.3 (ADR-001), `security.md` · Plan: P2 Task 10 ("Token AI gọi approve/disable → 403")
- Vai trò: AI, VIEWER, OPERATOR, SERVICE.
- Điều kiện trước: BT-050.
- Bước:
  1. Mỗi vai trò gửi approve `BT_SELL_MON@1` bằng `$R1` (body hợp lệ), cả `?force=true`.
     → Mong đợi: HTTP 403 (AI có/không có `X-AI-Job-Id`); không phiên bản mới.
  2. Mỗi vai trò gửi `POST /v1/setups/BT_SELL_MON/disable {"reason":"x"}`.
     → Mong đợi: HTTP 403.
- Không được xảy ra: AI duyệt được bằng `force`.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT118_approveDisableForbidden` | đã có trong plan: `SetupApprovalControllerTest` (AI → 403, VIEWER → 403).

### BT-119 `force=true` bỏ rào chắn nhưng vẫn audit
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.3 ("`approve?force=true` ... vẫn ghi `audit_log`") · Plan: P2 Task 10
- Vai trò: ADMIN.
- Điều kiện trước: BT-053 (`$R2` FAIL).
- Bước:
  1. `POST /v1/setups/BT_SELL_Q/versions/1/approve?force=true` `{"runId":"<R2>","reason":"Force để kiểm thử"}`.
     → Mong đợi: HTTP 200; `BT_SELL_Q@2` `APPROVED`, `approval.forced = true`, `takeProfit.ratio = 2`; audit `SETUP_APPROVE` có `forced: true`.
  2. `force=true` với `reason ""`.
     → Mong đợi: 422 `APPROVAL_REASON_REQUIRED` (lý do vẫn bắt buộc khi force, BT-Q17).
  3. `force=false` tường minh với `$R2` → Mong đợi: 422 `APPROVAL_VERDICT_FAILED`.
- Không được xảy ra: audit thiếu `forced`; force cho phép duyệt run `RUNNING` không có `liveParams` mà làm hỏng cây (BT-Q17: run không có `liveParams` → giữ tham số gốc).
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT119_forceApprove` | đã có trong plan: `SetupApprovalCommandServiceTest` (`force=true` audit `forced=true`).

### BT-120 Vòng đời phiên bản: duyệt bản mới chuyển bản `APPROVED` cũ sang `DISABLED`
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.3 (vòng đời phiên bản, phiên bản bất biến) · Plan: P2 Task 10 (insert mới → disable cũ)
- Vai trò: ADMIN.
- Điều kiện trước: BT-110 (`@2 APPROVED`).
- Bước:
  1. `POST /v1/setups` (ADMIN) body `setup-mon.json` → Mong đợi: tạo `BT_SELL_MON@3 DRAFT`.
  2. `$R9 = New-BtRun $ExpAux (Get-BtFx 'run-mon3-wf.json')` (`BT_SELL_MON@3`), đợi `DONE` → pass (số liệu như `$R1`).
  3. Duyệt `@3` bằng `$R9`.
     → Mong đợi: HTTP 200; `@4 APPROVED` (`origin.fromVersion 3`, `approval.runId = $R9`); `@2` chuyển `DISABLED`; `@1`, `@3` vẫn `DRAFT`; `d.setups.countDocuments({code:'BT_SELL_MON', status:'APPROVED'}) = 1`.
  4. Thử sửa `@2`/`@4` (PUT/PATCH nếu P1 có) → Mong đợi: 404/405/409 (bất biến); không đổi document.
  5. Duyệt `@3` lần nữa bằng `$R9`.
     → Mong đợi: HTTP 200 tạo `@5`, `@4` → `DISABLED` (cho phép duyệt lại, BT-Q17).
- Không được xảy ra: tại một thời điểm có hai bản `APPROVED`; `@3` bị đổi thành `APPROVED` tại chỗ.
- Dọn dẹp: nếu đã chạy bước 5, các case sau dùng `@5` thay cho `@4`.
- Tự động hoá: JUnit E2E — `BT120_versionLifecycle` | đã có trong plan: `SetupApprovalCommandServiceTest` (duyệt `@4` → `@5`, `@3` → DISABLED).

### BT-121 Hai lệnh duyệt đồng thời → một thành công, một `409 SETUP_ALREADY_APPROVING`
- Ưu tiên: P0 · Loại: Concurrency · Chạy với: Testcontainers Mongo 7
- Loại chạy: repo
- Spec: `aijob.md` §13.3 · Plan: P2 Task 10 (unique partial index)
- Vai trò: ADMIN.
- Điều kiện trước: setup `@1` có run đạt, chưa bản `APPROVED`; thêm trường hợp đã có `@2 APPROVED`.
- Bước:
  1. Hai luồng gọi `approve(code, 1, runId, reason)` cùng lúc (lặp 50 lần với code mới).
     → Mong đợi: mỗi lần đúng một thành công và một `ConflictException SETUP_ALREADY_APPROVING` (HTTP 409); đúng một bản `APPROVED`; audit một bản ghi; bên thua không để lại phiên bản rác.
  2. Lặp khi đã có `@2 APPROVED`.
     → Mong đợi: như trên; `@2` chuyển `DISABLED` đúng một lần.
- Không được xảy ra: hai bản `APPROVED`; không bản nào `APPROVED` sau khi bên thắng trả 200.
- Dọn dẹp: Testcontainers.
- Tự động hoá: JUnit — `BT121_concurrentApprove` | đã có trong plan: `SetupApprovalCommandServiceTest` (hai approve đồng thời → một 409).

### BT-122 Tắt setup
- Ưu tiên: P0 · Loại: Pos/Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.3 (`POST /setups/{code}/disable`) · Plan: P2 Task 10 (`disable`, không có → 404)
- Vai trò: ADMIN.
- Điều kiện trước: chạy **sau** BT-125 và nhóm 11 (`BT_SELL_MON@4` đang `APPROVED`).
- Bước:
  1. `POST /v1/setups/BT_SELL_MON/disable` `{"reason":"Tạm dừng kiểm thử"}`.
     → Mong đợi: HTTP 200; `@4 DISABLED`; không còn bản `APPROVED`; audit `SETUP_DISABLE` có `reason`.
  2. Gọi lại.
     → Mong đợi: 404 `SETUP_NOT_FOUND` (BT-Q17).
  3. `reason` rỗng → Mong đợi: 400 `field = reason` (BT-Q17).
  4. `POST /v1/setups/BT_SELL_FEE/disable` (chưa từng duyệt) → Mong đợi: 404.
  5. `GET /v1/setups/summary?q=BT_SELL_MON` → Mong đợi: `status = DISABLED`, `approvedVersion = null`.
- Không được xảy ra: tắt cả bản `DRAFT`.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT122_disableSetup` | **Agent phải viết trước**.

### BT-125 Live vs backtest
- Ưu tiên: P1 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.2, §13.3 · Plan: P2 Task 10 (`LiveVsBacktestQueryService`)
- Vai trò: VIEWER.
- Điều kiện trước: BT-120 (`@2 DISABLED` từng duyệt bằng `$R1`, `@4 APPROVED` bằng `$R9`); seed signal `$btLvbSignals` (02 §30):

  | `_id` | Phiên bản | `status` | `outcome.state` / `r` |
  |---|---|---|---|
  | `sig_bt_lvb_1` | `@2` | `EXPIRED` | `WIN` / 2.0 |
  | `sig_bt_lvb_2` | `@2` | `EXPIRED` | `LOSS` / −1.0 |
  | `sig_bt_lvb_3` | `@2` | `EXPIRED` | `TIME_EXIT` / 0 |
  | `sig_bt_lvb_4` | `@4` | `EXPIRED` | `WIN` / 2.0 |
  | `sig_bt_lvb_5` | `@4` | `ENTERED` | `WAITING` / null (chưa kết thúc) |
  | `sig_bt_lvb_6` | `@1` | `EXPIRED` | `WIN` / 2.0 (chưa từng duyệt) |
  | `sig_bt_lvb_7` | `@3` | `EXPIRED` | `LOSS` / −1.0 (chưa từng duyệt) |

- Bước:
  1. `GET /v1/setups/BT_SELL_MON/live-vs-backtest`.
     → Mong đợi: `live = {trades: 4, winRatePct: 50, expectancyR: 0.75, totalR: 3}`; `backtestOos = {trades: 785, winRatePct: 33.1210, expectancyR: 0.331210, totalR: 260}` (run của bản `APPROVED` hiện tại `$R9`, giống `$R1`; BT-Q10); `deltaExpectancyR = 0.418790`; `sinceApprovedAt` = `approvedAt` của `@2` (lần duyệt đầu).
  2. Setup chưa từng duyệt `BT_SELL_FEE` → Mong đợi: 200; `live.trades = 0`, `backtestOos = null`, `sinceApprovedAt = null` (BT-Q10).
  3. Code không tồn tại → Mong đợi: 404 `SETUP_NOT_FOUND`.
- Không được xảy ra: tính signal của `@1`, `@3`; tính signal chưa kết thúc.
- Dọn dẹp: giữ signal cho nhóm 11.
- Tự động hoá: JUnit E2E — `BT125_liveVsBacktest` | đã có trong plan: `LiveVsBacktestQueryServiceTest`.

---

## 11. Tổng hợp setup (API-001)

### BT-130 `GET /v1/setups/summary`: mỗi code một dòng đúng các trường
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `setup.md` API-001 · Plan: P2 Task 11
- Vai trò: VIEWER.
- Điều kiện trước: BT-040…BT-125 đã chạy; BT-122 chưa chạy; signal `sig_bt_lvb_*` có `barTime` trong 30 ngày.
- Bước:
  1. `GET /v1/setups/summary?size=50`.
     → Mong đợi: đúng 8 dòng `BT_SELL_*`, mỗi code một dòng.
  2. Dòng `BT_SELL_MON`.
     → Mong đợi: `side SELL`, `status APPROVED`, `approvedVersion 4`, `latestVersion 4`; `latestRun = {runId: <R9>, version: 3, mode: WALK_FORWARD, status: DONE, pass: true, failedChecks: [], cagrPct: 114.4240, maxDrawdownPct: 5.0, profitableInstrumentsPct: 100, totalTrades: 785}`; `live30d = {signals: 5, totalR: 3}` (signal của các bản từng duyệt, BT-Q10); `threadsAwaitingAi = 0`.
  3. Dòng `BT_SELL_Q`.
     → Mong đợi: `status APPROVED`, `approvedVersion 2`, `latestVersion 2`; `latestRun.runId = <R2>`, `version 1`, `pass false`, `failedChecks = [{name: maxDrawdownPct, threshold: 20, actual: 22.6219}]`.
  4. Dòng `BT_SELL_FEE`.
     → Mong đợi: `status DRAFT`, `approvedVersion null`, `latestVersion 1`; `latestRun.runId = <R7>`, `mode QUICK`, `pass false`, `failedChecks` chứa `oosYears` và `totalTrades`.
  5. Dòng `BT_SELL_NEW`.
     → Mong đợi: `latestRun` là run QUICK của BT-056 bước 3 (tạo sau run WF `FAILED`).
- Không được xảy ra: hai dòng cùng code; `latestRun` chỉ xét phiên bản mới nhất.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT130_setupSummaryRows` | đã có trong plan: `SetupSummaryQueryServiceTest` (3 code).

### BT-131 Lọc và tìm trong summary
- Ưu tiên: P1 · Loại: Pos/Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `setup.md` API-001 · Plan: P2 Task 11
- Vai trò: VIEWER, AI.
- Điều kiện trước: BT-130.
- Bước:

  | Query | Mong đợi |
  |---|---|
  | `status=APPROVED` | `BT_SELL_MON`, `BT_SELL_Q` |
  | `verdict=PASS` | `BT_SELL_MON`, `BT_SELL_SHORT` |
  | `verdict=FAIL` | `BT_SELL_Q`, `BT_SELL_FEE`, `BT_SELL_ALL11`, `BT_SELL_GAP`, `BT_SELL_HOLD`, `BT_SELL_NEW` (QUICK ngắn trượt `oosYears`) |
  | `side=SELL` / `side=BUY` | 8 dòng / 0 dòng |
  | `q=BT_SELL_M` | `BT_SELL_MON` (tiền tố code) |
  | `q=bt_sell_mon` | `BT_SELL_MON` (không phân biệt hoa thường, BT-Q12) |
  | `awaitingAi=true` | 0 dòng khi P3 chưa có (`ThreadCountPort` trả 0) |
  | `size=3&page=2` | 2 dòng; thứ tự ổn định theo `code` tăng (BT-Q12) |
  | `status=FOO`, `verdict=MAYBE` | 400 với `field` tương ứng |

- Không được xảy ra: `q` là regex không escape (`q=.*` trả mọi dòng như tiền tố rỗng — phải hiểu là ký tự thường).
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT131_setupSummaryFilters` | đã có trong plan: `SetupSummaryQueryServiceTest` (lọc `verdict=FAIL`, `side=SELL`, `q`, `awaitingAi`).

---

## 12. Đồng nhất quét–backtest và luồng đầy đủ

### BT-140 Parity: tập tín hiệu của quét phát lại từng nến == tín hiệu thô của QUICK
- Ưu tiên: P0 · Loại: Parity · Chạy với: JUnit + Testcontainers
- Loại chạy: repo
- Spec: README §15 (parity), `backtest.md` §12.1 · Plan: P2 Task 12 Step 1 (`ScanBacktestParityTest`)
- Vai trò: không.
- Điều kiện trước: fixture có tín hiệu bị rào chắn loại và tín hiệu khi đang giữ lệnh.
- Bước:
  1. Phát lại fixture từng nến qua `SignalScanCommandService` (Clock dời mỗi 15 phút, `SeriesCache` nạp dần).
  2. Chạy QUICK cùng setup, lấy danh sách tín hiệu thô (trước "một vị thế mỗi mã").
     → Mong đợi: tập `(barTime, instrumentId)` bằng nhau; tín hiệu bị rào chắn loại vắng mặt ở cả hai; `plan.sl`, `plan.tp` của signal bằng `sl`, `tp` của lệnh backtest cùng thời điểm.
- Không được xảy ra: backtest nhìn trước dữ liệu (lookahead) nên có tín hiệu mà quét không có.
- Dọn dẹp: không.
- Tự động hoá: JUnit — `BT140_scanBacktestParity` | đã có trong plan: `ScanBacktestParityTest`.

### BT-141 Parity local: preview setup và QUICK cho cùng thời điểm tín hiệu
- Ưu tiên: P1 · Loại: Parity · Chạy với: Mongo thật
- Loại chạy: local
- Spec: README §15 · Plan: P2 Task 12
- Vai trò: VIEWER.
- Điều kiện trước: BT-020 (`$RQ`, QUICK 2024-01..03).
- Bước:
  1. `$body = '{"spec":{"kind":"SETUP","setup":' + (Get-BtFx 'setup-mon.json') + '},"instrumentId":"BINANCE_UM:BTPAUSDT","from":"2024-01-01T00:00:00Z","to":"2024-03-31T23:59:59Z"}'; Send-Bt POST /v1/rules/preview $env:BT_TOKEN_VIEWER $body`.
     → Mong đợi: `data.matches[].barTime` = 13 thứ Hai `2024-01-01T10:00:00Z` … `2024-03-25T10:00:00Z`; `plan.sl = 101`, `plan.tp = 98`.
  2. `GET /v1/runs/$RQ/trades?instrument=BINANCE_UM:BTPAUSDT&size=50`.
     → Mong đợi: `signalTime` của 13 lệnh trùng 13 `barTime` ở bước 1; `sl`, `tp` trùng.
- Không được xảy ra: lệch một nến (signal ở 11:00 thay vì 10:00).
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `BT141_previewQuickParity` | **Agent phải viết trước**.

### BT-142 Luồng đầy đủ: experiment → walk-forward → leaderboard → loss-analysis → báo cáo → duyệt → quét dùng bản mới
- Ưu tiên: P0 · Loại: E2E · Chạy với: Mongo thật + Testcontainers
- Loại chạy: local, repo
- Spec: `aijob.md` §13.3–13.6 · Plan: P2 Task 12 Step 2 (`BacktestE2ETest`)
- Vai trò: ADMIN, VIEWER.
- Điều kiện trước: database sạch trừ nến và setup `$btSetupApi`.
- Bước:
  1. ADMIN tạo experiment; tạo WF `BT_SELL_MON@1` như `$R1`; đợi `DONE`.
     → Mong đợi: `verdict.pass = true`.
  2. Leaderboard → 1 dòng; loss-analysis `dims=exitReason` → số liệu như BT-080 bước 2.
  3. Tạo báo cáo run → `GET .html` 200.
  4. Duyệt `@1` bằng run → `@2 APPROVED`.
  5. `GET /v1/setups?status=APPROVED` → có `BT_SELL_MON@2`; (repo) gọi `tick` (P1) với clock ở thứ Hai 11:00 sau khi đồng bộ nến → signal mới có `setup.version = 2`.
- Không được xảy ra: tick dùng `@1`.
- Dọn dẹp: chạy khối dọn 02 §30.
- Tự động hoá: JUnit — `BT142_fullFlow` | đã có trong plan: `BacktestE2ETest` (fixture 5 mã × 4 năm, `maxCandidates` 20); bước local thủ công.

---

## 13. Ma trận quyền

### BT-150 Ma trận vai trò cho mọi endpoint P2
- Ưu tiên: P0 · Loại: Security · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `security.md` (bảng role), `aijob.md` §13.3–13.6 · Plan: P2 Global Constraints (quyền), Task 7, 8, 9, 10, 11 (mỗi controller 401/403/2xx)
- Vai trò: không token, VIEWER, OPERATOR, ADMIN, AI, SERVICE.
- Điều kiện trước: `$R1`, `$ExpMain`, `$Rep1` có sẵn; request ghi dùng experiment/run riêng `$ExpSec` để không ảnh hưởng nhóm khác. Request ghi được phép trả 2xx thì kiểm thêm DB có thay đổi; bị cấm thì DB không đổi.
- Bước: gửi từng request, so HTTP status:

  | Endpoint | Không token | VIEWER | OPERATOR | ADMIN | AI | SERVICE |
  |---|---|---|---|---|---|---|
  | `GET /v1/catalog/criteria-defaults` | 401 | 200 | 200 | 200 | 200 | 403 |
  | `POST /v1/experiments` | 401 | 403 | 403 | 201 | 201 | 403 |
  | `GET /v1/experiments`, `/{id}` | 401 | 200 | 200 | 200 | 200 | 403 |
  | `POST /v1/experiments/{id}/notes` | 401 | 403 | 403 | 2xx | 2xx | 403 |
  | `PATCH /v1/experiments/{id}/budget` | 401 | 403 | 403 | 200 | 403 | 403 |
  | `POST /v1/experiments/{id}/runs` | 401 | 403 | 403 | 202 | 202 | 403 |
  | `GET /v1/runs/{id}`, `/trades`, `/loss-analysis`, `/compare/{b}` | 401 | 200 | 200 | 200 | 200 | 403 |
  | `GET /v1/experiments/{id}/leaderboard` | 401 | 200 | 200 | 200 | 200 | 403 |
  | `DELETE /v1/runs/{id}` (run `QUEUED`/ma) | 401 | 403 | 200 | 200 | 200 | 403 |
  | `POST /v1/runs/{id}/report`, `/experiments/{id}/report` | 401 | 403 | 403 | 2xx | 2xx | 403 |
  | `GET /v1/reports/{id}.json`, `.html` | 401 | 200 | 200 | 200 | 200 | 403 |
  | `POST /v1/setups/{code}/versions/{v}/approve` (kể cả `force=true`) | 401 | 403 | 403 | 200/422 | 403 | 403 |
  | `POST /v1/setups/{code}/disable` | 401 | 403 | 403 | 200/404 | 403 | 403 |
  | `GET /v1/setups/{code}/live-vs-backtest` | 401 | 200 | 200 | 200 | 200 | 403 |
  | `GET /v1/setups/summary` | 401 | 200 | 200 | 200 | 200 | 403 |

  → Mong đợi: đúng bảng; 403 dùng envelope lỗi chuẩn của core; ADMIN huỷ run được vì `ADMIN ⊃ OPERATOR` (composite).
- Không được xảy ra: OPERATOR tạo experiment/run (chỉ `DRAFT_WRITE` = ADMIN, AI); SERVICE đọc dữ liệu backtest; token hết hạn được chấp nhận.
- Dọn dẹp: xoá `$ExpSec` và run của nó.
- Tự động hoá: JUnit E2E — `BT150_roleMatrix` | đã có trong plan: mỗi `…ControllerTest` 401/403/2xx; ma trận đầy đủ **Agent phải viết trước**.

### BT-151 Token AI khi có guard P3
- Ưu tiên: P1 · Loại: Security · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `security.md` (AI luôn kèm `X-AI-Job-Id`), `aijob.md` §13.8 · Plan: P2 Task 6 (`aiJobId`), P3 Task 6
- Vai trò: AI.
- Điều kiện trước: P3 xong; job `aij_bt_explore` `RUNNING` (`backtests 2`).
- Bước:
  1. `POST /v1/experiments/{id}/runs` bằng token AI không kèm `X-AI-Job-Id` → Mong đợi: 403 `AI_JOB_NOT_RUNNING`.
  2. Kèm header, tạo 2 run → 202; run thứ 3 → 429 `AI_JOB_LIMIT_EXCEEDED` (giới hạn backtest của job, phủ ở AGT-037), không tăng `experiments.budget.used`.
- Không được xảy ra: run AI tạo mà `aiJobId` null.
- Dọn dẹp: dừng job.
- Tự động hoá: JUnit E2E — `BT151_aiTokenWithGuard` | **Agent phải viết trước** (sau P3).

---

## 14. Đo trên dev (Task 13)

### BT-180 Đo walk-forward thật: 20 mã × 5 năm × 200 ứng viên
- Ưu tiên: P2 · Loại: Performance · Chạy với: môi trường dev
- Loại chạy: thủ công
- Spec: `backtest.md` §12.6 (ước lượng, `-Xmx ≥ 2 GB`) · Plan: P2 Task 13
- Vai trò: ADMIN.
- Điều kiện trước: dev có dữ liệu thật 20 mã từ 2020; setup H1 với search space ≥ 3 tham số (> 200 tổ hợp).
- Bước:
  1. Tạo run WF, theo dõi `progress` và heap (JFR hoặc `jcmd GC.heap_info` mỗi 10 giây).
     → Mong đợi: `DONE`; ghi thời gian pha theo mã, pha tài khoản chung từng cửa sổ, tổng; heap tối đa; ghi vào `services/trade-bot-mcrs/docs/backtest-benchmark.md`.
  2. So với ước lượng §12.6 ("dưới 1 phút trên 8 nhân" cho pha 2).
     → Mong đợi: nếu heap > 2 GB: quyết định giảm `maxCandidates` hoặc ghi lệnh gọn ra đĩa, ghi trong file benchmark; `-Xmx` deployment cập nhật theo số đo.
  3. Trong lúc run chạy, gọi `tick` quét (P1).
     → Mong đợi: quét vẫn xong trong mục tiêu (ForkJoinPool `cores − 2` chừa CPU).
- Không được xảy ra: OOM; quét bị trễ quá mục tiêu.
- Dọn dẹp: không.
- Tự động hoá: thủ công | đã có trong plan: Task 13.

---

## Quyết định đã chốt (2026-12-07)

Chủ dự án chốt cả 17 câu theo phương án đề xuất. Cột cuối là quyết định; case đã ghi giá trị theo quyết định.

| Mã | Câu hỏi | Case bị ảnh hưởng | Đã chốt 2026-12-07 |
|---|---|---|---|
| BT-Q1 | Giá trị `exitReason` khi thoát theo thời gian: spec §7.8 ghi `TIME`, code P1 (`ExitReason`, signal outcome) dùng `TIME_EXIT`, fixture P3 (02 §40) dùng `TIME`. | BT-040, BT-041, BT-051, BT-071, BT-080; AGT-* dùng `run_agt_wf` | Dùng một tên `TIME_EXIT` ở mọi nơi (enum chung với quét); đã sửa `backtest.md` §7.8, case nhóm 30/40 và seed 02 §40. |
| BT-Q2 | Tín hiệu `INVALIDATED` (giá vào đã vượt SL/TP) trong backtest: lưu lệnh `r = 0`, hay bỏ? | BT-047 | Không lưu, không tính vào chỉ số; đếm vào `result.skipped.invalidated` từng mã. |
| BT-Q3 | Lỗ hổng dữ liệu khi đang giữ lệnh (`SimulationResult.gap`) trong backtest. | BT-047 | Bỏ lệnh, đếm `result.skipped.dataGap`; run không `FAILED`. |
| BT-Q4 | Cách tính CAGR và `oosYears`: số ngày từ đầu đoạn test đầu tiên tới hết đoạn test cuối (gồm hai đầu), hay từ điểm đầu tới điểm cuối của đường vốn? `oosYears` theo tháng/12 hay ngày/365.25? Đường vốn OOS có lãi kép nối tiếp qua các cửa sổ không? | BT-040, BT-051, BT-053, BT-054 | CAGR theo số ngày của khoảng (OOS: 2022-01-01..2024-12-31 = 1096 ngày; QUICK: `period`); `oosYears` = tổng tháng test / 12; vốn nối tiếp lãi kép qua các cửa sổ. |
| BT-Q5 | "Lệnh thua" là `r < 0` hay `exitReason = SL`? `longestLosingStreak` đếm theo thứ tự thoát lệnh trên tài khoản chung; lệnh `r = 0` có cắt chuỗi không? | BT-040, BT-045, BT-080, BT-082 | Thua = `r < 0`; chuỗi tính theo thứ tự `exitTime` rồi thứ tự universe; `r = 0` cắt chuỗi. |
| BT-Q6 | Trường lệnh: `context.hourUtc` theo giờ tín hiệu hay giờ vào lệnh; `exitTime` của thoát thời gian là open hay close của nến cuối; `maeR` có cắt ở −1 khi giá vượt SL trong nến chạm SL; `htfTrend`/`volRegime` khi giá đúng bằng EMA hoặc ATR/giá không đổi. | BT-041, BT-081 | `hourUtc`, `dow` theo `signalTime`; `exitTime` = thời điểm đóng nến (open + 1h); `maeR` không cắt (−1.1); giá = EMA → `UP` (≥), mọi giá trị bằng nhau → `MID`. |
| BT-Q7 | `liveParams`: spec nói "cửa sổ huấn luyện mới nhất kết thúc ở cuối dữ liệu", nhưng cửa sổ WF cuối (24/6/6) có train kết thúc 2024-06. Có chạy thêm một lần chọn tham số trên 24 tháng cuối (2023-01..2024-12, không có test) không? Cửa sổ cuối `bestParams = null` thì sao? Lệnh holdout có lưu vào `backtest_trades` không? | BT-050, BT-058, BT-062 | Chạy thêm một lần chọn trên 24 tháng cuối (hoặc tới trước holdout), ghi `liveParamsWindow`; nếu không ứng viên nào đủ `minTradesTrain` thì `liveParams = null` và rào chắn duyệt báo `APPROVAL_VERDICT_FAILED`; lệnh holdout không lưu. |
| BT-Q8 | Chính sách API/ngân sách: experiment `CLOSED` nhận run? hạ `maxRuns` dưới `used`? run huỷ/`FAILED` có hoàn ngân sách và có tính `variantsTried`? QUICK kèm `searchSpace`? `NO_ELIGIBLE_WINDOW` kiểm ngay ở API (422) hay khi chạy (`FAILED`)? Giới hạn đồng thời có chặt tuyệt đối khi tạo song song? | BT-006, BT-011, BT-012, BT-014, BT-015, BT-025, BT-056, BT-063 | `CLOSED` → 409 `EXPERIMENT_CLOSED`; hạ dưới `used` → 400; không hoàn ngân sách; `variantsTried` chỉ tính run `DONE`; QUICK kèm `searchSpace` → 400 `SEARCH_SPACE_INVALID`; `NO_ELIGIBLE_WINDOW` khi chạy; đồng thời chặt (đếm và tăng trong một thao tác atomic). |
| BT-Q9 | Quy tắc hoà: hai ứng viên cùng Calmar train; leaderboard hai run cùng giá trị sắp. | BT-057, BT-090 | Ứng viên: chỉ số nhỏ nhất (thứ tự sampler); leaderboard: `createdAt` tăng rồi `runId`. |
| BT-Q10 | Summary và live-vs-backtest: `live30d` tính signal của mọi phiên bản hay chỉ bản từng duyệt? `latestRun` có tính run `QUEUED`/`FAILED`? Leaderboard `verdict=PASS` có gồm QUICK? Live-vs-backtest khi có nhiều bản từng duyệt so với run nào; setup chưa từng duyệt trả gì? | BT-090, BT-125, BT-130 | `live30d` chỉ bản từng `APPROVED`; `latestRun` là run mới nhất bất kể trạng thái (trường `status` cho biết); QUICK có mặt trong PASS kèm warning; so với run của bản `APPROVED` hiện tại (hoặc gần nhất); chưa từng duyệt → 200 với `live` rỗng và `backtestOos = null`. |
| BT-Q11 | Báo cáo HTML: danh sách tiêu đề/mục cố định để test assert (tên tiếng Việt hay `id`)? | BT-100, BT-101 | Mỗi mục có `id` cố định: `summary`, `equity`, `drawdown`, `per-instrument`, `per-year`, `per-window`, `param-stability`, `sensitivity`, `random-baseline`, `holdout`, `loss-analysis`; experiment thêm `intent`, `variants`, `leaderboard`, `notes`. |
| BT-Q12 | Chi tiết API nhỏ: thứ tự mặc định experiment (`createdAt` giảm) và trades (`entryTime`, thứ tự universe); `minR`/`maxR` gồm biên, `minR > maxR` → 400; trades/compare của run chưa xong → 422 `RUN_NOT_DONE`; `dims` thiếu → đủ 10 chiều, chỉ nhận camelCase; nhãn bucket (`0-0.5`…, chỉ trả bucket có lệnh); report không tồn tại → 404 `REPORT_NOT_FOUND`; universe có mã không tồn tại → 404 `INSTRUMENT_NOT_FOUND`; `minTradesTrain` nằm ở `search`; audit `EXPERIMENT_BUDGET_OVERRIDE`; CV dùng độ lệch chuẩn tổng thể; Calmar vô cực trả `null` kèm cờ; mẫu số `profitableInstrumentsPct` = 0 → check trượt; `q` của summary không phân biệt hoa thường, sắp `code` tăng; QUICK không có `liveParams` (null). | nhiều case ghi `BT-Q12` | Như mô tả trong câu hỏi. |
| BT-Q13 | Run thiếu `period`: lấy khoảng nào? | BT-010 | Từ ngày dữ liệu chung sớm nhất của universe tới ngày đóng cửa gần nhất; ghi `period` thực tế vào run. |
| BT-Q14 | README §19 mục 2 ghi "gap giữ SL/TP và hủy lệnh", mâu thuẫn §12.1 và code P1 (khớp giá mở). | BT-047 | Theo §12.1 (khớp giá mở); đã sửa README §19 mục 2. |
| BT-Q15 | Seed P3 (02 §40) dùng tên trường `entryPrice`, `exitPrice`, `sl`/`tp`/`exit` của setup, `windows`, `result.trades`… khác entity P2 (`entry`, `exit`, `stopLoss`/`takeProfit`/`timeExit`, `result.portfolio`, `perWindow`). | AGT-070…AGT-077 (nhóm 40) | Sau khi code P2, cập nhật `$agtSeed` theo entity thật; giữ nguyên số liệu tính tay của nhóm 40. |
| BT-Q16 | Điều kiện mã "đủ dữ liệu cho cửa sổ": warmup gồm những gì? Chỉ warmup của cây rule + chỉ báo thoát (ATR) trên khung kích hoạt, hay cả EMA200 D1 / phân vị ATR 1 năm của chiều bối cảnh? | BT-055, BT-056 (fixture `BTSHRTUSDT` từ 2022-06-01) | Chỉ warmup của rule và chỉ báo thoát; chiều bối cảnh thiếu dữ liệu trả `UNKNOWN` (như RS-Q10), không chặn mã tham gia. |
| BT-Q17 | Rào chắn duyệt: run chưa `DONE` có kiểm thêm verdict không; run không tồn tại → 404 `RUN_NOT_FOUND` hay lỗi rào chắn; đúng 30 ngày là đạt hay trượt, so `finishedAt`; `force=true` có bỏ cả `reason`; run không có `liveParams` khi force; duyệt lại cùng phiên bản nguồn có cho phép; tắt setup khi không có bản `APPROVED` trả mã gì, `reason` có bắt buộc. | BT-112, BT-115, BT-117, BT-119, BT-120, BT-122 | Chưa `DONE` thì bỏ check verdict; run không tồn tại → 404 `RUN_NOT_FOUND`; đúng 30 ngày đạt, so `finishedAt`; `reason` vẫn bắt buộc khi force; không có `liveParams` → giữ tham số gốc; cho duyệt lại; tắt khi không có bản `APPROVED` → 404 `SETUP_NOT_FOUND`; `reason` bắt buộc (400). |

## Tóm tắt phủ

| Nhóm | Case | Số case | Ghi chú loại chạy |
|---|---|---|---|
| 1. Catalog, experiment | BT-001–BT-006 | 6 | local |
| 2. Tạo run, ngân sách | BT-010–BT-016 | 7 | BT-015 repo |
| 3. Hàng đợi, runner | BT-020–BT-029 | 10 | BT-021, BT-024, BT-025, BT-026, BT-028 repo; BT-029 local thủ công |
| 4. QUICK, simulator | BT-040–BT-047 | 8 | BT-045 repo |
| 5. Walk-forward | BT-050–BT-065 | 16 | BT-058, BT-064, BT-065 repo; BT-059 cả hai |
| 6. Trades | BT-070–BT-072 | 3 | local |
| 7. Loss-analysis | BT-080–BT-083 | 4 | BT-082 cả hai |
| 8. Leaderboard, compare | BT-090–BT-091 | 2 | local |
| 9. Báo cáo | BT-100–BT-103 | 4 | local |
| 10. Duyệt, tắt, live-vs-backtest | BT-110–BT-125 | 14 | BT-114, BT-121 repo |
| 11. Summary | BT-130–BT-131 | 2 | local |
| 12. Parity, E2E | BT-140–BT-142 | 3 | BT-140 repo; BT-142 cả hai |
| 13. Quyền | BT-150–BT-151 | 2 | local |
| 14. Đo dev | BT-180 | 1 | thủ công |
| **Tổng** | | **82** | |
