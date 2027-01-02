# Sửa hai lỗi backtest có sẵn trên master

Repo: `trade-bot-mcrs`, nhánh `feature/20270102_backtest_errors` tách từ `master`. Lúc đầu chỉ sửa và test; người dùng sau đó yêu cầu merge và deploy.
Nguyên nhân gốc: xem mục "Lỗi có sẵn trên `master`" trong `2026-12-31-tradebot-ai-flows.md`.

## Trạng thái

| Bước | Kết quả | Commit |
|---|---|---|
| Test đỏ | 61 test chạy riêng, 12 fail, 0 error | `c996666` |
| Code | `mvn test`: 1240 test, 0 fail, 1 skip (gồm 6 chỗ dựng test đã sửa, không nới assertion). Đã push | `4539684` |
| Kiểm trên stack local | 8 request đồng thời: giới hạn 2 → 2×202, 6×429 `BUDGET_EXCEEDED`; giới hạn 20 → 8×202. Walk-forward từng hỏng → `DONE` (maxDD 100, CAGR ≈ -100). Đường AI đồng thời chỉ có unit test | `4539684` |
| Merge và deploy | Ghép với tính năng AI flows, `mvn package` 1428 test 0 fail 1 skip, E2E đầy đủ đạt (E2E-05 SKIP), deploy `trade-bot-mcrs:7ae0e7a-60` | `7ae0e7a` |

## Tiêu chí nghiệm thu

- **AC-01** Nhiều request tạo backtest đồng thời trên một experiment (người gọi không phải AI) không trả 500: mỗi request hoặc thành công, hoặc `TRADE_BOT_BUDGET_EXCEEDED`/lỗi nghiệp vụ tương ứng. `budget.used` và `budget.active` không vượt trần.
- **AC-02** Đường gọi AI vẫn là một transaction (bộ đếm backtest của job, run, ghi chú, liên kết cùng commit hoặc cùng rollback). Xung đột `TransientTransactionError` thì chạy lại cả transaction, có giới hạn số lần.
- **AC-03** Lỗi không phải xung đột tạm thời (kể cả lỗi nghiệp vụ) không bị chạy lại.
- **AC-04** Tại giá vào lệnh thật, nếu `|giá vào - stop-loss| / ATR < guards.minSlAtr` thì lệnh `INVALIDATED` (r = 0, portfolio không nhận). Bằng đúng `minSlAtr` thì vẫn vào. Áp dụng cho BUY và SELL, cho backtest, baseline ngẫu nhiên và theo dõi tín hiệu live.
- **AC-05** Vốn portfolio xuống tới 0 hoặc thấp hơn thì ghi 0, không mở thêm lệnh; walk-forward chạy hết các cửa sổ sau và run `DONE`; `cagrPct` = -100, `maxDrawdownPct` = 100; mọi chỉ số hữu hạn, kể cả cửa sổ bắt đầu với vốn 0.

## Test case (unit/integration)

| Case | AC | Nội dung |
|---|---|---|
| UT-01 | 01 | Đường không AI không chạy trong transaction; gọi `RunCommandService.create` đúng một lần |
| UT-02 | 02 | Đường AI: lỗi tạm thời 1 lần rồi thành công → trả runId, chạy đúng 2 lần, mỗi lần trong transaction mới |
| UT-03 | 02 | Lỗi tạm thời liên tục → dừng ở số lần tối đa, ném lỗi gốc |
| UT-04 | 03 | `ValidationException` (hết lượt job) và lỗi dữ liệu không tạm thời → chạy đúng 1 lần |
| UT-05 | 04 | SELL và BUY vào sát stop hơn `minSlAtr` → `INVALIDATED`; đúng bằng ngưỡng → vào lệnh |
| UT-06 | 04 | Tín hiệu live vào sát stop → trạng thái giống lệnh bị huỷ tại điểm vào hiện có |
| UT-07 | 05 | Hai lệnh -62R cùng lúc với risk 1% → vốn cuối 0, không mở lệnh sau đó, CAGR -100, maxDD 100 |
| UT-08 | 05 | Mô phỏng bắt đầu với vốn 0 → không mở lệnh, đường vốn phẳng 0, mọi chỉ số hữu hạn |
| UT-09 | 05 | Walk-forward mà một cửa sổ làm cháy vốn → các cửa sổ sau vẫn chạy, run hoàn tất |

Kiểm trên stack local sau khi code xong: gửi 8 request đồng thời (không có 500) và chạy lại đúng cấu hình walk-forward đã làm hỏng run (phải `DONE`).
