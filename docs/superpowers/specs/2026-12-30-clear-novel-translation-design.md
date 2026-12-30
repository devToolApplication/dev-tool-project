# Clear bản dịch của một truyện để dịch lại — Thiết kế

Trạng thái: chờ duyệt.

## Ý định

Một thao tác đưa truyện về như chưa từng dịch, để dịch lại từ đầu bằng flow và prompt hiện tại.
(Lý do "dịch lại cho đồng đều chất lượng" là suy đoán của người viết, chưa được xác nhận.)

## Mục tiêu / không làm

Mục tiêu:
- Một nút trên màn truyện, xoá sạch mọi thứ sinh ra từ việc dịch truyện đó.
- Sau khi xoá, mọi chương ở trạng thái "chưa dịch" và chương 1 dịch lại được ngay.
- Truyện bị gỡ khỏi trang đọc.

Không làm:
- Không xoá theo khoảng chương; chỉ cả truyện.
- Không khôi phục được (chỉ còn bản backup MongoDB của cả database).
- Không tự xếp hàng dịch lại; người dùng tự bấm dịch.
- Không xoá lịch sử tiến trình Flowable trong ai-agent-mcrs và file audio đã lưu trong file-mcrs.

Coi là hỏng nếu: xoá nhầm truyện khác hoặc dữ liệu dùng chung; xoá dở mà không chạy lại được;
kết quả AI về muộn ghi lại dữ liệu vừa xoá.

## Đã chọn

| Cách | Đánh đổi |
|---|---|
| **1. Xoá thẳng trong novel-translate-service** (đã chọn) | Ít code; không hoàn tác được |
| 2. Chuyển sang kho lưu trữ, có nút khôi phục | Thêm code khôi phục, kho phình dần |
| 3. Tạo truyện mới từ bản gốc | Không mất gì, nhưng trùng truyện và phải nối lại trang đọc, audio |

## Dữ liệu (MongoDB của novel-translate-service)

Xoá, chỉ của truyện đang chọn:

- Theo `novelId`: `translations`, `translationJobs`, `workflowRuns`, `workItems`, `chapterApprovals`,
  `reviewNotes`, `qualityReports`, `progress`, `glossaryEntries`, `memoryFacts`, `summaries`, `relations`,
  `addressRules`, `contextProposals`, `styleGuides`, `styleDrafts`, `novelRules`, `chapterAudios`,
  `publishedChapters`.
- Theo khoá gián tiếp (lấy danh sách id trước khi xoá bản ghi cha):
  `glossaryHistory` theo `entryId`, `voiceCastings` theo `translationJobId`.

Gồm cả những gì người dùng tự viết: style guide, luật riêng, thuật ngữ và ghi nhớ đã sửa tay.

Giữ: `novels` (thông tin truyện, thể loại, thông tin đăng, nguồn), `chapters` (bản gốc), `genres`,
`audioSettings`, và mọi dữ liệu của truyện khác.

## Hành vi

1. **Xem trước:** trả số lượng sẽ xoá (bản dịch, thuật ngữ, ghi nhớ, chương audio, chương đã đăng)
   và danh sách việc đang chạy, nếu có.
2. **Xác nhận:** người dùng gõ đúng tên truyện. Server kiểm lại tên.
3. **Từ chối khi đang bận** (409, nêu rõ đang bận việc gì): còn `workItems` đang chờ hoặc chạy,
   `workflowRuns` đang khởi động hoặc chạy, `translationJobs` đang chờ hoặc chạy, audio đang xếp hàng
   hoặc đang phân vai, style guide / rà ngữ cảnh / quét tên đang chạy. Không tự huỷ hộ.
4. **Trong lúc xoá** không bắt đầu được việc mới cho truyện đó.
5. **Thứ tự:** kiểm bận → gỡ khỏi trang đọc → xoá dữ liệu. Gỡ thất bại thì dừng, chưa xoá gì.
   Xoá dở (lỗi giữa chừng) thì bấm lại sẽ xoá nốt.
6. **Kết quả về muộn** của một job đã xoá bị bỏ qua, không tạo lại dữ liệu.
7. Ghi log: ai xoá, truyện nào, số bản ghi từng loại.

Quyền: `NOVEL_TRANSLATE_CONFIG_WRITE` (cùng quyền với đăng và gỡ truyện).

## Màn hình (dev-tool-web, novel-translate)

```
┌ Clear bản dịch: <tên truyện> ──────────────┐
│ Sẽ xoá: N bản dịch · N thuật ngữ           │
│         N ghi nhớ · style guide · audio    │
│ Sẽ gỡ N chương khỏi trang đọc              │
│ Không hoàn tác được.                       │
│ Gõ tên truyện để xác nhận: [___________]   │
│                       [Huỷ]  [Xoá sạch]    │
└────────────────────────────────────────────┘
```

Nút "Xoá sạch" khoá khi chưa gõ đúng tên hoặc truyện đang bận (hiện lý do). Dùng shared component
`app-dialog`, `app-button`; chữ qua i18n; chạy được trên điện thoại.

## Để người làm tự quyết

Đường dẫn API, cách chặn việc mới trong lúc xoá, vị trí nút trên màn truyện, cách chia module.

## Kiểm thử

Unit và integration cho: xoá đúng và đủ từng collection, không đụng truyện khác; từng trường hợp bận;
gỡ trang đọc thất bại; chạy lại sau khi xoá dở; callback về muộn; 401/403/2xx; dialog trên web.
