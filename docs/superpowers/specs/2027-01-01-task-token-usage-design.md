# Số token sử dụng khi task hoàn thành (ai-agent-sdk-service)

Ngày: 2027-01-01. Trạng thái: **chờ duyệt**.

Mã đã được viết trước spec này, nằm trên nhánh `feature/20270101_token_usage` (`32ad7e5`, `8d6819a`), **chưa gộp và chưa triển khai**. Nếu spec được sửa khi duyệt thì mã sửa theo.

## Mục đích

Bên giao task cần biết mỗi task tốn bao nhiêu token, tính được cả phần cache, và so được giữa Codex, Claude, agy.

## Hợp đồng

Một object `usage`, cùng nghĩa cho cả ba provider, là số của **riêng lần chạy đó**:

| Trường | Nghĩa |
|---|---|
| `inputTokens` | Toàn bộ đầu vào, **gồm** hai trường cache bên dưới |
| `outputTokens` | Toàn bộ đầu ra, gồm cả token suy luận |
| `cachedInputTokens` | Phần đầu vào đọc từ cache |
| `cacheWriteInputTokens` | Phần đầu vào ghi vào cache |

Đầu vào không qua cache = `inputTokens - cachedInputTokens - cacheWriteInputTokens`.

Nơi trả:
- **Callback** (mới): trường `usage` cạnh `result`.
- Phản hồi đồng bộ và API trạng thái task: `execution.usage` (đã có, thêm `cacheWriteInputTokens`).

```json
{ "taskId": "…", "status": "COMPLETED", "threadId": "…", "result": {},
  "usage": { "inputTokens": 9, "outputTokens": 2, "cachedInputTokens": 5, "cacheWriteInputTokens": 3 } }
```

Không biết chắc số thì **bỏ hẳn `usage`**, không gửi 0 hay số ước lượng.

## Cách lấy số theo provider

| Provider | Nguồn | Quy đổi | Đã kiểm bằng |
|---|---|---|---|
| Codex | `turn.completed` của SDK, **cộng dồn cả thread** | Lượt nối tiếp: trừ `total_token_usage` cuối cùng trong file rollout của thread, đọc trước khi chạy | Binary thật, máy chủ model giả |
| Claude | Message `result` của SDK, theo từng lần chạy | `inputTokens = input + cache_read + cache_creation` | Binary thật, máy chủ model giả |
| agy | `usage` trên từng `step_update` trạng thái `DONE` (`usage` ở `result` là cộng dồn cả hội thoại) | Cộng các bước; `inputTokens = input_tokens + cache_read_tokens`; `thinking_tokens` đã nằm trong `output_tokens`; không có số ghi cache nên để 0 | Tài khoản thật (gói Starter), model `gemini-4-hydrogen-low` |

## Các hướng đã cân nhắc (lấy số riêng từng lần chạy của Codex)

1. **Đọc mốc từ file rollout (chọn):** đúng cả khi service khởi động lại hoặc đổi tài khoản vì thư mục phiên dùng chung; phụ thuộc định dạng file của Codex.
2. Lưu tổng cộng dồn theo thread trong MongoDB rồi trừ: không phụ thuộc file, nhưng thêm dữ liệu và sai với thread tạo trước khi có tính năng.
3. Giữ số cộng dồn và ghi rõ là cộng dồn: không phải đổi gì, nhưng mỗi provider một nghĩa.

## Trường hợp biên

| Tình huống | Hành vi |
|---|---|
| Codex nối tiếp thread nhưng không đọc được rollout (gồm cả khi Codex đổi định dạng) | Bỏ `usage` |
| agy nối tiếp hội thoại mà không có số theo bước | Bỏ `usage` |
| Task lỗi | Codex, Claude: không có `usage`. agy: có nếu đã có bước hoàn tất |
| Mất phiên rồi chạy lại, hoặc đổi tài khoản trong pool | Chỉ tính lượt cuối; token của lượt bỏ dở **không** được cộng |
| Hai task cùng nối tiếp một thread Codex song song | Không tính chồng được: Codex từ chối lượt thứ hai (`thread already has an active writer`), đã kiểm bằng binary thật. Service hiện coi lỗi này là mất phiên (đọc từ code) nên chạy lượt thứ hai trên thread mới; số token của thread mới vẫn đúng |

## Ảnh hưởng

- Nơi nhận callback đã kiểm đều bỏ qua trường lạ: `trade-bot-mcrs` và `ai-agent-mcrs` (Jackson, `core-starter` tắt `FAIL_ON_UNKNOWN_PROPERTIES`), `novel-translate-service` (`z.object` không `strict`). Bản được kiểm là bản clone trong phiên làm việc (commit ngày 2026-12-25). Không service nào phải sửa.
- `inputTokens` đổi nghĩa: Claude **tăng** (gồm cache); Codex, agy nối tiếp phiên **giảm** (hết cộng dồn).
- Số đã lưu trong `ai_task_runs` giữ nguyên, không migrate. **Không dùng số cũ của các lượt nối tiếp Codex và agy để tính chi phí**, và bản ghi cũ không có `cacheWriteInputTokens`.

## Không làm

Quy token ra tiền, tổng hợp theo ngày/agent, màn hình trên portal, sửa service nhận callback.

## Kiểm và triển khai

- Đã chạy trên nhánh: typecheck, test (541 đạt, 0 lỗi, 5 bỏ qua), build, `verify:openapi`.
- `lint` và `arch:check` đang lỗi độ dài ở `aiTaskService.ts` và `aiTaskResultMapper.ts`, có sẵn trên `master`; spec này không sửa.
- Sau khi triển khai: chạy hai task nối tiếp cùng thread cho mỗi provider, kiểm callback và API trạng thái; lượt thứ hai không được bằng tổng hai lượt.
