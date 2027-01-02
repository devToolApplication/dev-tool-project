# Sửa luồng "Khám phá ý tưởng" của trade bot

Ngày 2027-01-02. Nối tiếp `2026-12-31-tradebot-ai-flows-design.md`.

## Vì sao

Khám phá là luồng tự tìm setup: AI soạn, hệ thống backtest, không đạt thì soạn lại. Chạy thử trên môi trường thật (job `aij_01MBB39RPBCBVGAYBPFW0CD4QV` và `aij_01MBB3EBSQMQTX38YG4DSDG08Q`) và đọc code cho thấy năm lỗi. Với hai lỗi đầu, **dùng form trên web thì job hỏng dù có chọn coin hay không**.

| # | Lỗi | Bằng chứng | Nguồn |
|---|---|---|---|
| L1 | Không chọn coin thì job hỏng. Web ghi để trống là "Tất cả", nhưng AI nhận danh sách rỗng và tạo setup không có coin | Job đầu `FAILED` / `UNUSABLE_RESULT` | Luồng AI mới |
| L2 | Chọn coin trên web thì job cũng hỏng. Web gửi `BTCUSDT`, backend chỉ nhận `BINANCE_UM:BTCUSDT` | Đọc code (`InstrumentId.parse`, `listSymbols()`), chưa chạy thử trên web | Web gửi mã ngắn từ trước; luồng mới bắt đúng định dạng |
| L3 | Khung thời gian chọn trên web bị bỏ qua. Web gửi `timeframes` (nhiều), backend đọc `timeframe` (một) | Đọc code | Có từ trước |
| L4 | AI không thấy cấu hình đã thử. Vòng trước chỉ có tên setup, đạt hay không và expectancy | AI ghi trong kết quả là không biết mình có lặp lại không | Luồng AI mới |
| L5 | Hết ngân sách vẫn soạn thêm một vòng, tốn một lượt AI và để lại một setup nháp chưa test | Ngân sách 10, job có 11 vòng và 11 setup nháp | Luồng AI mới |

## Mục tiêu

- Chạy được khám phá từ form web, có chọn hay không chọn coin và khung thời gian.
- Lựa chọn của người dùng được giữ đúng bằng code, không trông vào việc AI làm theo lời dặn.
- AI biết đã thử gì và vì sao trượt.
- Không gọi AI khi đã hết ngân sách.

## Không làm

- Không đổi tiêu chí đạt của backtest. Lần chạy thử không có vòng nào đạt là kết quả hợp lệ.
- Không đổi prompt, sơ đồ flow hay dữ liệu cấu hình trên môi trường thật.
- Không xoá 11 setup nháp và experiment của lần chạy thử.
- Không đổi giới hạn số vòng. Flow cho tối đa 10 lần lặp (11 backtest), nên ngân sách lớn hơn 11 hiện không dùng hết. Muốn nhiều hơn thì sửa trên flow, là việc riêng.

## Cách làm

Chỉ sửa `trade-bot-mcrs` và `dev-tool-web`. `ai-agent-mcrs` không đổi.

### L1. Không chọn coin nghĩa là mọi mã sẵn sàng

- **Universe hiệu lực** là lựa chọn của người dùng, hoặc mọi mã đang bật và đã đồng bộ xong (`READY`) nếu để trống.
- AI nhận universe hiệu lực thay vì danh sách rỗng.
- Với job khám phá, setup nháp luôn lấy universe hiệu lực, bất kể AI trả gì ở `universe`.
- Job vẫn lưu đúng cái người dùng chọn (rỗng vẫn là rỗng).
- Không có mã nào sẵn sàng thì từ chối ngay khi tạo job.

### L2. Mã coin đúng định dạng

- Web: ô chọn coin gửi mã đầy đủ `SOURCE:SYMBOL`, vẫn hiện mã ngắn. Dùng `listChoices()` đã có.
- Backend: khi tạo job, mã sai định dạng, không tồn tại hoặc chưa sẵn sàng thì trả 400, chỉ rõ `target.universe`. Không tự đoán nguồn cho mã ngắn.

### L3. Khung thời gian

- Backend nhận `timeframes` (danh sách). `timeframe` đơn vẫn được nhận, coi như danh sách một phần tử.
- Giá trị ngoài `M15`, `H1`, `H4`, `D1` thì trả 400, chỉ rõ `target.timeframes`.
- AI nhận danh sách khung được phép. Setup nháp dùng khung ngoài danh sách thì coi là kết quả không dùng được và AI soạn lại kèm lý do, theo cơ chế thử lại sẵn có.
- Để trống là khung nào cũng được, như hiện nay.

### L4. Đưa cấu hình và lý do trượt vào các vòng trước

Mỗi vòng trong `previousRounds` thêm:

- **Cấu hình setup:** chiều, khung, rule, stop-loss, take-profit, thoát theo thời gian, guards, trailing stop, chốt lời từng phần.
- **Số đo:** số lệnh, tỷ lệ thắng, expectancy R, profit factor, max drawdown, CAGR.
- **Tiêu chí trượt:** tên, ngưỡng, giá trị thực.

Vòng trượt ở bước kiểm tra bản nháp cũng kèm cấu hình nếu đã có setup. Job đang chạy dở lúc deploy: vòng cũ thiếu số đo thì để trống, không lỗi.

### L5. Hết ngân sách thì tóm tắt luôn

Sau một lượt backtest không đạt, nếu job đã dùng hết ngân sách thì bước backtest trả `exhausted` thay vì `fail`. Flow đã có sẵn nhánh `exhausted` đi thẳng tới tóm tắt. Lượt cuối mà đạt thì vẫn là `pass`.

## Các cách đã cân nhắc

| Việc | Cách chọn | Cách bỏ, vì sao |
|---|---|---|
| L1 | Code tính universe và gán vào setup | Chỉ dặn thêm trong prompt: vẫn trông vào AI, và prompt đã seed trên môi trường thật không tự cập nhật. Bắt buộc chọn coin trên web: API vẫn lỗi |
| L4 | Gắn sẵn cấu hình vào dữ liệu đưa cho AI | Cho agent công cụ tự đọc setup: agent của flow được thiết kế không có MCP |
| L5 | Bước backtest trả `exhausted` | Sửa sơ đồ flow: phải publish lại, và bị bỏ qua nếu ai đó đã sửa flow trên web |

## API

`POST /v1/ai-jobs`, `type = EXPLORE_IDEA`:

```json
{
  "type": "EXPLORE_IDEA",
  "target": {
    "idea": "…",
    "budget": 10,
    "universe": ["BINANCE_UM:BTCUSDT"],
    "timeframes": ["H1", "H4"]
  }
}
```

`universe` và `timeframes` được phép rỗng hoặc vắng. Phân quyền không đổi.

## Tiêu chí nghiệm thu

- `AC-01` Universe rỗng: AI nhận mọi mã sẵn sàng; setup nháp có đúng các mã đó kể cả khi AI trả universe rỗng hoặc khác.
- `AC-02` Universe có chọn: setup nháp có đúng các mã đã chọn, và backtest chạy trên các mã đó.
- `AC-03` Mã sai định dạng, không tồn tại, chưa sẵn sàng, hoặc không có mã nào sẵn sàng: 400, không tạo job.
- `AC-04` Form web gửi mã đầy đủ và hiện mã ngắn.
- `AC-05` `timeframes` và `timeframe` đơn đều được nhận; giá trị lạ trả 400.
- `AC-06` Có chọn khung thì setup nháp chỉ dùng khung trong danh sách; khung khác bị trả lại cho AI kèm lý do.
- `AC-07` Từ vòng 2, AI thấy cấu hình, số đo và tiêu chí trượt của các vòng trước.
- `AC-08` Hết ngân sách sau một lượt không đạt: sang tóm tắt ngay, số lượt soạn không vượt số backtest (không tính lượt soạn lại do bản nháp hỏng). Lượt cuối đạt vẫn là đạt.
- `AC-09` Chạy đầu cuối trên máy với dữ liệu đúng kiểu web gửi (universe rỗng, universe có chọn) tới được bước backtest.

## Kiểm thử và deploy

- Unit test cho từng `AC` ở trade bot; test component cho ô chọn coin ở web.
- E2E trên máy: trade bot, AI agent, SDK, MongoDB, Keycloak thật.
- Trước khi merge hỏi lại. Deploy trade bot trước, web sau. Không cần chỉnh tay gì trên môi trường thật.
- Sau deploy chạy lại một job khám phá từ form web với ngân sách nhỏ. Việc này tốn lượt AI và để lại setup nháp.

## Ghi chú khi nghiệm thu (đã báo người dùng trước khi merge, giữ 422)
- Chỗ nào spec ghi "trả 400" cho đích job sai (AC-03, AC-05) thì thực tế là **422** `AI_JOB_TARGET_INVALID`: đó là mã sẵn có cho mọi lỗi đích job, giữ nguyên để không đổi hợp đồng API. Spec ghi sai mã.
