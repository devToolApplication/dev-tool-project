# Trade-Bot AI flows E2E summary

- Started: 2027-01-02T09:19:38.551Z
- Finished: 2027-01-02T09:40:03.000Z
- Trade-Bot URL: http://localhost:8080/trade-bot-mcrs
- AI Agent URL: http://localhost:31001/ai-agent-mcrs
- AI SDK URL: http://localhost:8083/ai-agent-sdk-service
- Web URL: http://localhost:4200/
- Commits: trade-bot-mcrs=bb4e509, ai-agent-mcrs=520f0f8, dev-tool-web=67805d0, dev-tool-project=432013f
- Candle data: FAKE synthetic M15 candles (never Binance data)

| Case | AC | Status | Detail |
|---|---|---|---|
| E2E-01 | AC-17 | PASS | SYNC/ASYNC, 1s timeout, 2-item batch and 401/403/200 permissions measured; 1 instruments use fake M15 candles. |
| E2E-02 | AC-01 | PASS | Measured 401/403/403/200, exact 9-key/17-field block contract and 3 published AI Agent flows. |
| E2E-03 | AC-02 | PASS | Measured callback auth matrix, stable prepare/result replay, one step, no waiting step and idempotent end. |
| E2E-04 | AC-03 | PASS | Observed RUNNING then SUCCEEDED; workflow businessKey matched targetKey, deadline matched startedAt +60m, and one review was linked. |
| E2E-05 | AC-04 | SKIP | chưa kiểm được: AI không chép nguyên văn JSON evidence được yêu cầu. |
| E2E-06 | AC-11 | PASS | Both waiting callbacks returned 200; jobs stayed RUNNING and deadlines matched until/null policy. |
| E2E-07 | AC-05 | PASS | Compared DONE runs with distinct metrics; exactly one comparison step persisted winner=B. |
| E2E-08 | AC-06 | PASS | One prepared thread received one AI reply; the resolved thread was skipped with a reason; no thread was created by the flow. |
| E2E-09 | AC-07 | PASS | AI created four DRAFT setup versions; the real draft flow performed four zero-signal checks then FAILED, while approved setup E2E_AIF_MYE7TWUY_GUARD stayed unchanged. |
| E2E-10 | AC-08, AC-15 | PASS | Pass, budget and rounds outcomes measured; bestRunId resolved to a DONE run with verdict.pass=true; rounds used 11 backtests. |
| E2E-11 | AC-09 | PASS | Concurrent and cancellation prepares returned pending under two-worker backlog; duplicate prepare reused one run; 5s limit cancelled its pending backtest. |
| E2E-12 | AC-10 | PASS | Stop returned STOPPED; workflow STOPPED with USER_CANCELLED; queued/running backtest run_01MBAW1HCBQ72CZ5RPBGDG3ZC3 CANCELLED; late callback unusable; no review/result was written. |
| E2E-13 | AC-15 | PASS | Timeline API has FINISHED check/backtest steps; Chromium screenshots and localized completed label verified at 375px and 1440px. |
| E2E-14 | AC-12 | PASS | Grade flag off still emitted one STOMP notification without a workflow; flag on emitted a notification and persisted NORMAL; both web panels rendered the comment at 375px/1440px. |
| E2E-15 | AC-13 | PASS | Role matrix returned 401/403/200; disabled flag opened none; enabled threshold setup opened once; nine-signal and -0.19R setups did not open; one thread created; setup stayed APPROVED. |
| E2E-16 | AC-14 | PASS | Pre-save run recorded version 33; Web saved 34, and its real SDK task received the revision marker at 1440px. |
| E2E-17 | AC-16 | PASS | CHAT_SESSION aij_01MBAWAE03C4ZHMDDGGCH8AKBM accepted with budget 1; guarded tradebot_get_run returned DONE; stop reached STOPPED; MCP remained reachable. |

## Synthetic candle fixtures

- BINANCE_UM:E2EAIFYE7N9PMSXAUA: 2020-01-01 through 2027-01-02; fake data.
- BINANCE_UM:E2EAIFYE7Q7JBR8RQA: 2020-01-01 through 2027-01-02; fake data.
- BINANCE_UM:E2EAIFYE7VMR3S8JRA: 2020-01-01 through 2027-01-02; fake data.
- BINANCE_UM:E2EAIFYE7XJYXRLIJA: 2024-06-02 through 2027-01-02; fake data.
- BINANCE_UM:E2EAIFYE83ZQ526KXA: 2020-01-01 through 2027-01-02; fake data.
- BINANCE_UM:E2EAIFYE83ZQ526KXB: 2020-01-01 through 2027-01-02; fake data.
- BINANCE_UM:E2EAIFYE83ZQ526KXC: 2020-01-01 through 2027-01-02; fake data.
- BINANCE_UM:E2EAIFYE83ZQ526KXD: 2020-01-01 through 2027-01-02; fake data.
- BINANCE_UM:E2EAIFYE86LRPQVXCA: 2020-01-01 through 2027-01-02; fake data.
- BINANCE_UM:E2EAIFYE86LRPQVXCB: 2020-01-01 through 2027-01-02; fake data.
- BINANCE_UM:E2EAIFYE86LRPQVXCC: 2020-01-01 through 2027-01-02; fake data.
- BINANCE_UM:E2EAIFYE86LRPQVXCD: 2020-01-01 through 2027-01-02; fake data.
- BINANCE_UM:E2EAIFYE87V9W24WLA: 2020-01-01 through 2027-01-02; fake data.
- BINANCE_UM:E2EAIFYE87V9W24WLB: 2020-01-01 through 2027-01-02; fake data.
- BINANCE_UM:E2EAIFYE89EOVH7I5A: 2020-01-01 through 2027-01-02; fake data.
