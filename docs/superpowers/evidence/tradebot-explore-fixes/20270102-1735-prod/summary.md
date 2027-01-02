# Deploy và kiểm trên môi trường thật, 2027-01-02

## Bản đã deploy (namespace `dev-tool-application`)

| Service | Commit `master` | Jenkins | Image tag | Bản cũ (để rollback) |
|---|---|---|---|---|
| trade-bot-mcrs | `bacaa1e` | #62 | `bacaa1e-62` | `6a39056-61` |
| develop-tool-portal-web | `5239e51` | #161 | `5239e51-161` | `cc8f3ca-160` |

Rollout xong, pod `1/1`, không rollback. Repo cha: `main` tại `4a533e0` (con trỏ hai submodule).

## Đã kiểm

| Kiểm | AC | Kết quả |
|---|---|---|
| Form web gửi mã đầy đủ (chặn request, không tạo job) | AC-04 | `universe=["BINANCE_UM:BTCUSDT","BINANCE_UM:SOLUSDT"]`, form hiện mã ngắn (`form-1440.png`) |
| API nhận mã ngắn `BTCUSDT` | AC-03 | 422 `AI_JOB_TARGET_INVALID`, field `target.universe` |
| Job từ form, không chọn coin, khung H1 và H4, ngân sách 3 (`aij_01MBBQ6RBJWDFQEJ144DB58QEV`) | AC-01, AC-09 | `SUCCEEDED` sau khoảng 13 phút; cả 3 setup nháp có đủ 10 coin `READY`; backtest chạy tới `DONE` |
| Khung của 3 setup nháp | AC-06 | `H1`, `H4`, `H4` |
| Input bước soạn vòng 3 | AC-07 | `previousRounds` có cấu hình, `metrics`, `failedChecks` của vòng 1 và 2 |
| Lượt backtest cuối không đạt | AC-08 | outcome `EXHAUSTED`, sang tóm tắt; 3 backtest, 3 vòng |
| Log pod trade-bot mới | | 0 `ERROR`; `WARN` gồm `503 TRADE_BOT_FLOW_STEP_PENDING` (chờ backtest) và request 422 ở trên |

## Kết quả nghiên cứu của job kiểm (không phải lỗi)

Không setup nào đạt (`passCount` 0):

| Vòng | Setup | Lệnh | expectancyR | CAGR | Max drawdown |
|---|---|---|---|---|---|
| 1 | `DRAFT_TREND_PULLBACK_H1_BUY@1` | 5.234 | -0,120 | -86,6% | 99,97% |
| 2 | `DRAFT_TREND_PULLBACK_BREAKOUT_H4_BUY@1` | 501 | -0,062 | -9,5% | 39,1% |
| 3 | `DRAFT_TREND_PULLBACK_RECLAIM_H4_SELL@1` | 400 | -0,003 | -3,3% | 34,7% |

Vòng 2 có một bản nháp hỏng (`withinBars` không phải số nguyên); AI soạn lại thành công trong cùng vòng.

## Chưa kiểm trên môi trường thật

- `AC-02` (chọn coin rồi chạy hết job) và `AC-05` (`timeframe` đơn, giá trị lạ): chỉ kiểm trên stack local (`../20270102-1702-final/`).
- Ba setup `DRAFT_*` ở trên còn trong danh sách setup, trạng thái `DRAFT`.
