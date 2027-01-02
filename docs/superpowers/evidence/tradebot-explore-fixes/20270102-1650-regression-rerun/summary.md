# Trade-Bot AI flows E2E summary

- Started: 2027-01-02T16:44:57.718Z
- Finished: 2027-01-02T16:49:59.404Z
- Trade-Bot URL: http://localhost:8080/trade-bot-mcrs
- AI Agent URL: http://localhost:31001/ai-agent-mcrs
- AI SDK URL: http://localhost:8083/ai-agent-sdk-service
- Web URL: http://localhost:4200/
- Commits: trade-bot-mcrs=136a5a8, ai-agent-mcrs=619f808, dev-tool-web=0cd1d14, dev-tool-project=86ccd6c
- Candle data: FAKE synthetic M15 candles (never Binance data)

| Case | AC | Status | Detail |
|---|---|---|---|
| E2E-01 | AC-17 | SKIP | Not selected in this invocation. |
| E2E-02 | AC-01 | SKIP | Not selected in this invocation. |
| E2E-03 | AC-02 | SKIP | Not selected in this invocation. |
| E2E-04 | AC-03 | SKIP | Not selected in this invocation. |
| E2E-05 | AC-04 | SKIP | Not selected in this invocation. |
| E2E-06 | AC-11 | SKIP | Not selected in this invocation. |
| E2E-07 | AC-05 | SKIP | Not selected in this invocation. |
| E2E-08 | AC-06 | SKIP | Not selected in this invocation. |
| E2E-09 | AC-07 | SKIP | Not selected in this invocation. |
| E2E-10 | AC-08, AC-15 | PASS | Pass and budget branches measured. Rounds-exhausted subcase SKIP: E2E_RUN_EXPENSIVE is not 1. Explore run aij_01MBBMMHM6PFA1HX8KCGQZHDJZ is shared with E2E-13. |
| E2E-11 | AC-09 | PASS | Concurrent and cancellation prepares returned pending under two-worker backlog; duplicate prepare reused one run; 5s limit cancelled its pending backtest. |
| E2E-12 | AC-10 | SKIP | Not selected in this invocation. |
| E2E-13 | AC-15 | SKIP | Not selected in this invocation. |
| E2E-14 | AC-12 | SKIP | Not selected in this invocation. |
| E2E-15 | AC-13 | SKIP | Not selected in this invocation. |
| E2E-16 | AC-14 | SKIP | Not selected in this invocation. |
| E2E-17 | AC-16 | SKIP | Not selected in this invocation. |

## Synthetic candle fixtures

- BINANCE_UM:E2EAIFYENJY6VRT4KA: 2020-01-01 through 2027-01-02; fake data.
- BINANCE_UM:E2EAIFYENMFVGBO0HA: 2024-06-02 through 2027-01-02; fake data.
- BINANCE_UM:E2EAIFYENNAIIJB3RA: 2020-01-01 through 2027-01-02; fake data.
- BINANCE_UM:E2EAIFYENNAIIJB3RB: 2020-01-01 through 2027-01-02; fake data.
- BINANCE_UM:E2EAIFYENNAIIJB3RC: 2020-01-01 through 2027-01-02; fake data.
- BINANCE_UM:E2EAIFYENNAIIJB3RD: 2020-01-01 through 2027-01-02; fake data.
