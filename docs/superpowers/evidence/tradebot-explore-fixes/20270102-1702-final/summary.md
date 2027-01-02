# Trade-Bot explore fixes E2E summary

- Started: 2027-01-02T17:02:05.055Z
- Finished: 2027-01-02T17:06:15.293Z
- Trade-Bot URL: http://localhost:8080/trade-bot-mcrs
- AI Agent URL: http://localhost:31001/ai-agent-mcrs
- AI SDK URL: http://localhost:8083/ai-agent-sdk-service
- Web URL: http://localhost:4200/
- Keycloak URL: http://localhost:8180/
- Commits: trade-bot-mcrs=ca80a56, dev-tool-web=0cd1d14
- Candle fixtures: synthetic M15 data; never Binance data.
- Shared support cleanup: PASS

| Case | AC | Started | Finished | Status | Detail |
|---|---|---|---|---|---|
| E2E-01 | AC-01, AC-09 | — | 2027-01-02T17:02:56.214Z | PASS | Empty request target stayed empty; setup and backtest used all 6 active READY IDs and the real backtest block finished. |
| E2E-02 | AC-02, AC-09 | — | 2027-01-02T17:03:35.105Z | PASS | Canonical IDs BINANCE_UM:E2EEXPLB02467ABF6B, BINANCE_UM:E2EEXPLB02467ABF6A stayed ordered in the setup and were the only instruments in the real backtest. |
| E2E-03 | AC-04, AC-06 | — | 2027-01-02T17:04:15.141Z | PASS | Real UI displayed the short symbol at 375px and 1440px, submitted canonical universe and H1/H4, and reached a completed backtest. |
| E2E-04 | AC-08 | — | 2027-01-02T17:04:55.756Z | PASS | One failed short-history backtest returned EXHAUSTED, then the report completed with passCount 0 and a non-empty summary. |
| E2E-05 | AC-07 | — | 2027-01-02T17:06:14.986Z | PASS | Second draft received exactly one failed prior round (run_01MBBNSN3VH08RCRNF2TY98MMQ) with setup, metrics, and failed checks. |
| E2E-06 | AC-03, AC-05 | — | 2027-01-02T17:06:15.246Z | PASS | Five invalid target requests were rejected without jobs; legacy timeframe became H1 and its job stopped. |
