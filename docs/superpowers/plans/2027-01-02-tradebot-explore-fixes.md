# Plan: sửa luồng "Khám phá ý tưởng"

Spec: `docs/superpowers/specs/2027-01-02-tradebot-explore-fixes-design.md` (đã duyệt).
Test case: `docs/superpowers/test-cases/2027-01-02-tradebot-explore-fixes.md`.
Nhánh: `feature/20270102_tradebot_explore_fixes` ở `trade-bot-mcrs` và `dev-tool-web`, tách từ `master`.

## Trạng thái

| Bước | Phạm vi | Trạng thái | Commit | Session Codex |
|---|---|---|---|---|
| B3 test case | toàn bộ | Xong, Claude đã review | | `01a2d669-6f02-7c43-be8e-165cfe8c5e8b` |
| Phase 1: nhận và kiểm đích job (B4, B5) | trade bot, AC-03, AC-05 | Xong: 1448 test đạt, 1 skip | đỏ `db95c8a`, xanh `185e588` | `01a2d69d-f342-7673-ac04-d3b27f979f95` |
| Phase 2: các block của flow (B4, B5) | trade bot, AC-01, 02, 06, 07, 08 | Xong (chung session và commit với phase 1) | đỏ `db95c8a`, xanh `185e588` | `01a2d69d-f342-7673-ac04-d3b27f979f95` |
| Phase 3: ô chọn coin (B4, B5) | web, AC-04 | Xong: 2420 test và build đạt; lint còn 3 lỗi có sẵn ở `novel-translate` | đỏ `4b96c61`, xanh `0cd1d14` | `01a2d67a-258a-7710-b7f8-a668fcd1e2a9` |
| B6, B7 E2E và nghiệm thu | AC-09 | Xong: 6/6 E2E đạt (`docs/superpowers/evidence/tradebot-explore-fixes/20270102-1702-final`); hồi quy 16 đạt + 2 đạt sau khi đổi kỳ vọng theo AC-08 | trade bot `ca80a56`, web `0cd1d14` | `01a2d6ef-319e-7881-9fbc-12bf49585f32` |
| B8 merge, deploy | hỏi người dùng trước | Xong: merge `master`, Jenkins trade bot #62 rồi web #161, repo cha `main` | `bacaa1e-62`, `5239e51-161`, `4a533e0` | |
| B9 kiểm trên môi trường thật | trade bot, web | Xong: job thật `SUCCEEDED` (`docs/superpowers/evidence/tradebot-explore-fixes/20270102-1735-prod`) | job `aij_01MBBQ6RBJWDFQEJ144DB58QEV` | |

## Ràng buộc chung

- `docs/standards/rules/be-code-structure-rules.md`: method ≤ 40 dòng, class ≤ 400 dòng, ≤ 7 dependency, `domain` không import Spring, mapping viết tay. `DraftFlowBlock` đang 388 dòng và 8 dependency: **không thêm dependency, không để file dài hơn**, logic mới đặt ở class khác.
- Web: `docs/standards/rules/fe-code-structure-rules.md`, chỉ dùng shared `app-*`, chuỗi qua i18n.
- Không đổi prompt, file `.bpmn`, cấu hình `cicd/`, phân quyền.
- Không sửa test đã commit ở bước đỏ.
- Đường dẫn dưới đây tương đối với `src/main/java/com/lamld/tradebotmcrs/modules/` (trade bot).

## Phase 1: nhận và kiểm đích job (trade bot)

File:
- `aijob/domain/model/AiJobTarget.java`
- `aijob/domain/policy/AiJobTargetPolicy.java`
- `aijob/application/AiJobTargetLookup.java`
- `marketdata/application/InstrumentQueryService.java`

Quyết định:
- `IdeaTarget(String idea, Integer budget, List<String> universe, List<String> timeframes)`. `toMap` ghi `timeframes` khi không rỗng. `fromMap` đọc `timeframes`; job cũ chỉ có `timeframe` (chuỗi) thì thành danh sách một phần tử.
- `InstrumentQueryService.findReadyIds()`: mọi mã đang bật và `SyncStatus.READY`, dạng `SOURCE:SYMBOL`, xếp tăng dần. Phần phân trang đang nằm ở `DraftFlowBlock.availableInstruments()` chuyển vào đây.
- `TargetLookup` thêm `Set<String> readyInstruments()`.
- `universe`: vắng, `null` hoặc `[]` là mọi mã. Có giá trị thì phải là mảng chuỗi, mỗi phần tử nằm trong `readyInstruments()`; bỏ trùng, giữ thứ tự chọn. Sai kiểu, sai định dạng, không có trong danh sách: lỗi trường `target.universe`. Rỗng mà không có mã nào sẵn sàng: cũng lỗi `target.universe`.
- `timeframes`: nhận `timeframes` (mảng) hoặc `timeframe` (chuỗi); có cả hai thì lấy `timeframes`. Giá trị phải đúng tên enum `Timeframe`; bỏ trùng. Sai: lỗi trường `target.timeframes`.
- Lỗi dùng cùng kiểu exception và mã lỗi với các lỗi target hiện có.

Kiểm tra: `mvn -q test`.

## Phase 2: các block của flow (trade bot)

File:
- `aiflow/application/block/DraftFlowBlock.java`
- `aiflow/application/block/BacktestFlowBlock.java`
- `aiflow/application/ExploreRoundQueryService.java`
- `aiflow/domain/model/ExploreRound.java`
- class mới trong `aiflow/application/` cho phần universe và khung thời gian của job khám phá

Quyết định:
- **Universe hiệu lực** (L1): `IdeaTarget.universe()` nếu không rỗng, ngược lại `findReadyIds()`.
- `prepare` của `tradebot-draft` với job khám phá: `data.universe` là universe hiệu lực; `data.timeframe` là `"H1, H4"` (nối bằng `, `) hoặc `null`. Giữ nguyên tên khoá vì prompt đang dùng.
- `apply` với job khám phá: thay `universe.instruments` trong `setupJson` bằng universe hiệu lực **trước khi** parse, để mã sai do AI viết không làm hỏng parse.
- `apply`: có chọn khung mà `triggerTimeframe` nằm ngoài thì ném `ValidationException` trường `setupJson.triggerTimeframe`, thông báo nêu các khung được phép, **trước khi** tạo rule hay setup.
- Job `DRAFT_RULE` giữ nguyên hành vi.
- **previousRounds** (L4), chỉ ở `tradebot-draft`:

```text
{ round, setupCode, setupVersion, backtestRunId, pass, failReason,
  metrics: { expectancyR, trades, winRatePct, profitFactor, maxDrawdownPct, cagrPct },
  failedChecks: [ { name, threshold, actual } ],
  setup: { side, triggerTimeframe, rule, stopLoss, takeProfit, timeExit, guards, trailingStop, partialTakeProfit } }
```

- `metrics` và `failedChecks` ghi vào kết quả của bước backtest. Số không hữu hạn (ví dụ profit factor vô cực) ghi `null`.
- `setup` đọc theo `setupCode@setupVersion`; không tìm thấy hoặc vòng không có setup thì `null`. `rule` dùng `RuleSpecParser.toMap`, giữ `alias`.
- Vòng trượt ở `tradebot-check` cũng có `setupCode`, `setupVersion`, `setup` khi job đã có link setup của vòng đó.
- Bản ghi bước cũ chỉ có `expectancyR`: các trường mới để trống, không lỗi.
- `tradebot-explore-report` giữ nguyên dữ liệu đang đưa.
- **L5**: bước backtest sắp trả `FAIL` sau khi đã tạo run, mà `usage.backtests >= limits.backtests` (đọc lại job sau khi tạo run) thì trả `EXHAUSTED`, giữ nguyên kết quả (run, metrics, `failReason`). Đạt thì vẫn `PASS`.

Kiểm tra: `mvn -q test`.

## Phase 3: ô chọn coin (web)

File trong `src/app/features/trade-bot/components/ai-job/`:
- `explore-idea.component.ts`
- `explore-idea-dialog/explore-idea-dialog.component.ts`

Quyết định:
- `explore-idea.component` dùng `instruments.listChoices()` (đã có: `{value: id, label: symbol}`) thay `listSymbols()`.
- Input `symbolOptions` của dialog thành `readonly { value: string; label: string }[]`; giá trị gửi đi là `value`.
- Không đổi tên trường gửi đi (`universe`, `timeframes`). Lỗi tải danh sách giữ nguyên cách báo.
- `listSymbols()` còn chỗ khác dùng thì để lại; không còn thì xoá cùng test của nó.

Kiểm tra: `npm run lint && npm run test && npm run build`.

## E2E (AC-09)

Script ở `trade-bot-mcrs/e2e/tradebot-explore-fixes/`, dùng lại hạ tầng của `e2e/tradebot-ai-flows/` và stack ở `tools/local-e2e/`. Dữ liệu thử có tiền tố `e2e-explore-`. Chạy lại bộ `tradebot-ai-flows` để kiểm hồi quy.

## Đối chiếu checklist review

- Core lib: không đổi pom; lỗi qua `ValidationException` và `TradeBotErrorCode` sẵn có; không thêm cache.
- Cấu trúc: kiểm đích job ở `domain/policy`; tra mã qua `InstrumentQueryService` của module `marketdata`, không dùng repository module khác; logic khám phá ở `aiflow/application`.
- Đặt tên: `findReadyIds`, `readyInstruments`.
- Kích thước: ràng buộc `DraftFlowBlock` ở trên; Claude kiểm lại số dòng và dependency khi review.
- Thư viện ngoài, Spring: không thêm gì.
- Test: unit test cho policy, query service và block đã sửa; không đổi endpoint nên không thêm test 401/403 mới, các test controller hiện có giữ nguyên.
- Web (mục 16): shared `app-*` giữ nguyên, không chuỗi mới, có test component.
