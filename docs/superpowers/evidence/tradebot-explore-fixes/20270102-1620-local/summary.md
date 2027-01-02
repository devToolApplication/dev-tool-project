# Trade-Bot explore fixes E2E summary

- Started: 2027-01-02T16:21:01.656Z
- Finished: 2027-01-02T16:25:10.331Z
- Trade-Bot URL: http://localhost:8080/trade-bot-mcrs
- AI Agent URL: http://localhost:31001/ai-agent-mcrs
- AI SDK URL: http://localhost:8083/ai-agent-sdk-service
- Web URL: http://localhost:4200/
- Keycloak URL: http://localhost:8180/
- Commits: trade-bot-mcrs=51b3b8e, dev-tool-web=0cd1d14
- Candle fixtures: synthetic M15 data; never Binance data.
- Shared support cleanup: PASS

| Case | AC | Started | Finished | Status | Detail |
|---|---|---|---|---|---|
| E2E-01 | AC-01, AC-09 | — | 2027-01-02T16:21:40.746Z | PASS | Empty request target stayed empty; setup and backtest used all 6 active READY IDs and the real backtest block finished. |
| E2E-02 | AC-02, AC-09 | — | 2027-01-02T16:22:19.565Z | PASS | Canonical IDs BINANCE_UM:E2EEXPLAE3F1E2D0DB, BINANCE_UM:E2EEXPLAE3F1E2D0DA stayed ordered in the setup and were the only instruments in the real backtest. |
| E2E-03 | AC-04, AC-06 | — | 2027-01-02T16:23:00.320Z | PASS | Real UI displayed the short symbol at 375px and 1440px, submitted canonical universe and H1/H4, and reached a completed backtest. |
| E2E-04 | AC-08 | — | 2027-01-02T16:23:40.984Z | PASS | One failed short-history backtest returned EXHAUSTED, then the report completed with passCount 0 and a non-empty summary. |
| E2E-05 | AC-07 | — | 2027-01-02T16:25:10.215Z | PASS | Second draft received exactly one failed prior round (run_01MBBKE3P9Z5J2FJ6K6X03N309) with setup, metrics, and failed checks. |
