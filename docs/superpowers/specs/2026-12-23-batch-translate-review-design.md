# Dịch hàng loạt, soát lại ngữ cảnh, duyệt theo lô

## Mục đích

Dịch truyện dài mà không phải bấm từng chương, và duyệt những gì AI đề xuất theo lô thay vì từng mục.

## Mục tiêu

1. Chọn nhiều chương (hoặc "N chương chưa dịch tiếp theo") rồi để hệ thống tự dịch.
2. Chọn nhiều chương để AI soát lại ngữ cảnh: thuật ngữ, xưng hô, quan hệ, ghi nhớ, thể loại, văn phong. AI đề xuất, người duyệt.
3. Duyệt hoặc xoá thuật ngữ và đề xuất theo lô.
4. Xem lịch sử thay đổi của từng thuật ngữ: đổi gì, khi nào, ai đổi, vì sao.
5. Không quá 5 việc AI của service dịch chạy cùng lúc, trên mọi truyện.

## Ngoài phạm vi

- Dịch song song nhiều chương của cùng một truyện.
- Tự duyệt chương dịch, tự đăng truyện.
- Tự sửa ngữ cảnh khi chưa được duyệt, tự sửa lại chương đã dịch.
- Chạy nhiều bản (replica) của service dịch.

## Điều coi là thất bại

- Hơn 5 lượt AI chạy cùng lúc.
- Hai chương của một truyện được dịch cùng lúc, hoặc dịch lộn thứ tự.
- Khởi động lại service làm mất hàng đợi hoặc kẹt hàng.
- Một chương lỗi làm cả loạt dừng.
- Loạt dịch ghi đè chương người dùng đã duyệt.

## Các cách đã cân nhắc

| Cách | Được | Mất |
|---|---|---|
| **1. Service dịch giữ hàng đợi (đã chọn)** | Đóng trình duyệt vẫn chạy, chạy tiếp sau khởi động lại, một chỗ giữ giới hạn | Phải viết hàng đợi |
| 2. Trang web tự bấm lần lượt | Làm nhanh | Đóng tab là dừng, hai máy mở có thể vượt giới hạn |
| 3. Đẩy hết sang AI SDK | Ít code | SDK từ chối khi hàng chờ quá 20, không biết chương nào đi trước |

## Đã chốt với người dùng

- Trong một truyện, dịch lần lượt từng chương.
- Chương không đạt: đánh dấu "cần xem" rồi dịch tiếp chương sau.
- Service dịch giữ hàng đợi.

## Thiết kế

### 1. Hàng đợi (module mới `work-queue` trong novel-translate-service)

Mỗi **việc** là một thứ có gọi AI, lưu ở collection `workItems`:

| Trường | Ý nghĩa |
|---|---|
| `kind` | `TRANSLATE`, `RESEND` (gửi ghi chú), `MEMORY` (ghi nhớ), `REVIEW` (soát ngữ cảnh), `STYLE` (gợi ý văn phong) |
| `novelId`, `chapterId`, `position` | chương (STYLE không có chương) |
| `batchId` | có khi thuộc một loạt |
| `status` | `WAITING`, `RUNNING`, `DONE`, `NEEDS_LOOK`, `CANCELLED` |
| `priority` | việc người bấm lẻ đi trước việc trong loạt |
| `pipelineId`, `reason` | liên kết tới job đang chạy, lý do cần xem |

Một việc dịch chạy các bước nối tiếp (dịch, chấm, sửa, ghi nhớ), mỗi lúc chỉ một lượt AI, nên **đếm việc `RUNNING` chính là đếm lượt AI**.

Thứ tự trong một truyện theo **số chương**, trên mọi loạt và cả nút bấm lẻ: chương nhỏ nhất đang chờ chạy trước. Ưu tiên chỉ quyết định truyện nào được chỗ trống trước. Bấm lẻ chương 50 khi loạt đang ở chương 10 thì chương 50 chờ tới lượt.

Bộ phát việc chạy khi: có việc mới, một việc kết thúc, service khởi động, và định kỳ (cùng nhịp quét job quá hạn). Nó nhận việc `WAITING` theo (`priority`, thời điểm tạo, `position`) khi:

- số việc `RUNNING` < `NOVEL_TRANSLATE_MAX_RUNNING` (mặc định 5, không nhận giá trị lớn hơn 5);
- với `TRANSLATE`, `RESEND`, `MEMORY`: truyện đó chưa có việc nào trong ba loại này đang chạy, và đây là chương nhỏ nhất đang chờ của truyện;
- `REVIEW` và `STYLE` chỉ đọc nên được chạy cùng lúc trong một truyện.

Mọi lối vào có gọi AI đều đi qua hàng đợi: nút dịch một chương, gửi ghi chú, duyệt chương (ghi nhớ), chạy lại ghi nhớ, gợi ý văn phong. Người bấm mà còn chỗ thì chạy ngay; hết chỗ thì giao diện báo "đang chờ".

Kết thúc một việc dịch:
- Chấm đạt và ghi nhớ xong: `DONE`.
- Chấm không đạt sau các vòng sửa, bị chặn, lỗi hoặc quá hạn: `NEEDS_LOOK` kèm lý do, chương sau chạy tiếp.
- Bước ghi nhớ hỏng: thử lại một lần; vẫn hỏng thì `NEEDS_LOOK`.

Luật hiện có "chương trước phải ghi nhớ xong" vẫn áp dụng cho nút dịch một chương. Trong một loạt, chương trước đã `NEEDS_LOOK` thì không chặn chương sau (đúng lựa chọn "đi tiếp").

Điều kiện được kiểm tra lúc bấm và kiểm tra lại lúc việc bắt đầu. Các tác động (bỏ duyệt khi dịch lại, gắn ghi chú) chỉ xảy ra lúc bắt đầu. Người dùng duyệt hoặc gửi ghi chú cho một chương đang chờ dịch thì việc đang chờ đó bị huỷ. Nút dịch và gửi ghi chú trả về mã việc; có `pipelineId` khi việc đã bắt đầu, giao diện theo dõi từ lúc đó.

Trong một loạt, nếu chương ngay trước đã được chấp nhận nhưng chưa ghi nhớ xong (kể cả chương ngoài loạt), hàng đợi chạy bù ghi nhớ cho chương đó trước.

Một lượt AI quá hạn: gọi lệnh huỷ của AI SDK (`/runs/:taskId/cancel`) rồi mới trả chỗ. Lượt bị mất (AI SDK khởi động lại, không gọi callback) cũng đi đường này. Sau đó thử lại một lần, vẫn hỏng thì `NEEDS_LOOK`.

Gọi AI SDK bị từ chối vì đầy hoặc không tới được: việc trở lại `WAITING`, thử lại ở nhịp sau, tối đa 5 lần rồi `NEEDS_LOOK`.

Khởi động lại: việc `RUNNING` có job đang chạy thì chờ callback như cũ; không còn job nào thì trở lại `WAITING`.

### 2. Dịch hàng loạt

API (quyền `NOVEL_TRANSLATE_EXECUTE`, xem cần `READ`):

- `POST /v1/novels/:novelId/batches` `{kind: "TRANSLATE"|"REVIEW", chapterIds?: [], next?: N}`. `next` chỉ cho `TRANSLATE`. Tối đa 500 chương một loạt.
- `GET /v1/novels/:novelId/batches` : loạt đang chạy và gần đây, số đếm theo trạng thái, danh sách "cần xem" kèm lý do.
- `POST /v1/novels/:novelId/batches/:batchId/cancel` : bỏ việc đang chờ; việc đang chạy chạy nốt.

Loạt dịch mặc định chỉ dịch chương **chưa có bản dịch**, trả về số đã bỏ qua. Người dùng tick "dịch lại cả chương đã có bản dịch" thì chương đã chấm đạt hoặc đang cần xem được dịch lại (ghi chú chưa gửi trên bản cũ sẽ không còn áp vào bản mới, giao diện nói rõ); chương đã duyệt thì không bao giờ. Chương đang chờ hoặc đang chạy không thêm lần nữa.

Thông báo: một thông báo khi cả loạt xong, không báo từng chương.

Trên trang truyện: ô chọn ở bảng chương, "chọn N chương chưa dịch tiếp theo", nút **Dịch** và **Soát ngữ cảnh**; khung tiến độ (đã xong / đang chạy / đang chờ / cần xem) và nút Dừng. Bảng chương hiện trạng thái "đang chờ".

### 3. Soát lại ngữ cảnh

**Cả danh sách chương đã chọn được soát trong một lần**, để AI nhìn các chương cạnh nhau và chỉ đưa ra một danh sách đề xuất nhất quán, thay vì mỗi chương một kiểu.

Một lần soát là một việc `REVIEW` (chiếm một chỗ trong 5), tối đa 50 chương. Nếu chữ của cả danh sách vượt giới hạn một lượt AI (`NOVEL_TRANSLATE_REVIEW_MAX_CHARS`, mặc định 120.000), service chia thành các phần liền nhau và chạy **lần lượt**; phần sau được đưa kèm đề xuất của các phần trước để sửa hoặc bổ sung chứ không nói ngược. Đề xuất chỉ hiện khi cả lần soát xong. Một phần hỏng sau khi thử lại thì cả lần soát `NEEDS_LOOK`, không hiện danh sách dở dang.

Prompt gồm nguồn và bản dịch của các chương (đánh số), thuật ngữ xuất hiện trong đó, xưng hô và quan hệ có hiệu lực trong các chương đó, ghi nhớ của chúng, thể loại, văn phong. Agent có thêm workflow `REVIEW_CONTEXT`, trả danh sách đề xuất, mỗi đề xuất:

`{type: TERM|ADDRESS|RELATION|FACT|GENRE|STYLE, action: ADD|UPDATE|DELETE, targetId?, fromChapter?, value, reason, evidence}`

Xưng hô, quan hệ và ghi nhớ có hiệu lực theo chương, nên AI phải phân biệt, và giao diện hiện rõ:

- **Sửa lỗi** (`UPDATE`): dòng đang có ghi sai từ đầu, sửa ngay dòng đó.
- **Đổi từ chương N** (`ADD` kèm `fromChapter`): câu chuyện đổi từ chương đó, thêm dòng mới, dòng cũ giữ cho các chương trước. Gộp từ nhiều chương thì lấy chương sớm nhất.
- **Xoá** (`DELETE`): chỉ xoá đúng dòng đó, không xoá cả lịch sử của cặp nhân vật.

Lưu ở collection `contextProposals` (module `context-review`), trạng thái `PENDING`, `APPLIED`, `REJECTED`, `STALE`.

- Mỗi thay đổi một dòng, ghi các chương làm căn cứ; trùng nhau giữa các lần soát thì gộp.
- Thay đổi người dùng đã từ chối thì không đề xuất lại.
- Mục bị sửa sau khi đề xuất được tạo, hoặc đã bị xoá: đề xuất thành `STALE`, không áp dụng.
- Áp dụng được coi là người làm (`by: PERSON`), AI không ghi đè về sau.
- Kết quả không đọc được: thử lại một lần, vẫn hỏng thì `NEEDS_LOOK`.

API: `GET /v1/novels/:novelId/proposals?type=&status=`, `POST /v1/novels/:novelId/proposals/decide` `{ids, decision: "APPLY"|"REJECT"}` (quyền `CONFIG_WRITE`), trả số đã làm và số bỏ qua kèm lý do.

Giao diện: tab **Đề xuất** trên trang truyện, lọc theo loại, mỗi dòng hiện "đang có → đề xuất", lý do, chương; tick nhiều, **Áp dụng** hoặc **Bỏ**.

### 4. Duyệt thuật ngữ theo lô

`POST /v1/novels/:novelId/glossary/bulk` `{ids, action: "APPROVE"|"DELETE"}` (tối đa 500), trả số đã làm và số bỏ qua.

Tab thuật ngữ: ô chọn từng dòng, "chọn tất cả đang lọc" (cả các trang khác), lọc theo trạng thái, nút **Duyệt N mục** và **Xoá N mục** (hỏi lại trước khi xoá). Dùng bảng dùng chung; thiếu "chọn tất cả" thì bổ sung vào bảng dùng chung.

### 5. Lịch sử thuật ngữ

Mọi thay đổi của một thuật ngữ được ghi vào collection `glossaryHistory`, ngay tại chỗ dữ liệu bị đổi nên không sót đường nào:

| Trường | Ý nghĩa |
|---|---|
| `at` | thời điểm |
| `actor` | `AI` hoặc tên người |
| `action` | tạo, sửa, duyệt, xoá, khôi phục |
| `before`, `after` | chỉ các trường đã đổi (bản dịch, tên gọi khác, loại, trạng thái) |
| `source` | ghi nhớ chương N, sửa tay, duyệt theo lô, hoặc đề xuất soát ngữ cảnh (kèm các chương) |
| `reason` | lý do |

Lý do: đề xuất của AI mang lý do AI nêu (và ai đã áp dụng); AI thêm khi ghi nhớ thì ghi chương và câu làm căn cứ; người sửa tay có ô **Lý do** không bắt buộc.

`GET /v1/novels/:novelId/glossary/:id/history` (quyền `READ`), mới nhất trước. Giao diện: nút **Lịch sử** trên mỗi dòng, mở ngăn bên phải, mỗi mốc một khối "cũ → mới, vì sao, ai, khi nào".

Thuật ngữ đã có từ trước không dựng lại được quá khứ: hiện "chưa có lịch sử trước ngày bật tính năng".

### 6. Thread AI

Các lượt nối tiếp nhau trong một lô phải nằm trên cùng một thread, để AI giữ được mạch giữa các chương.

| Việc | Thread |
|---|---|
| Dịch mọi chương của một lô | **một thread cho mỗi lô**; lô khác mở thread khác; bấm dịch lẻ một chương là một lô riêng |
| Sửa bản dịch của một chương (sửa sau QA, gửi ghi chú) | nối lại thread đã dịch chương đó |
| Một lần soát ngữ cảnh, dù chia bao nhiêu phần, kể cả khi thử lại | một thread riêng cho lần soát đó |
| Chấm QA, rút ghi nhớ, gợi ý văn phong | thread mới như hiện nay, để người chấm không bị ảnh hưởng bởi lập luận của người dịch |

- Hàng đợi chỉ chạy một việc dịch mỗi truyện, nên một thread không bao giờ bị hai lượt dùng cùng lúc, kể cả khi hai lô của một truyện xen kẽ nhau theo số chương.
- Mỗi lượt vẫn gửi đủ thuật ngữ, quy tắc và ghi chú hiện hành; chúng được ưu tiên hơn những gì AI nhớ từ lượt trước. Phần soát sau vẫn gửi kèm đề xuất của phần trước.
- **Mất thread không bao giờ làm chặn hàng.** Không nối lại được thì lượt đó chạy ngay trên thread mới, không báo lỗi, không tính là một lần thử hỏng, không chờ người. Áp dụng cho dịch, sửa và soát, với cả Codex lẫn Claude.
- Phiên AI nằm trên đĩa tạm của AI SDK: SDK khởi động lại hoặc deploy thì thread cũ mất. Khi đó lượt kế tiếp mở thread mới, service ghi nhận mã mới và các lượt sau nối vào thread mới. AI SDK hiện trả lại **mã cũ** trong trường hợp này, phải sửa.
- Đánh đổi: thread càng dài thì mỗi lượt càng tốn token và lâu hơn, và khi quá dài công cụ AI tự tóm lược phần đầu.

## Giao diện (đã duyệt)

Mockup máy tính và điện thoại: [mockups/2026-12-23-batch-translate-review](mockups/2026-12-23-batch-translate-review/README.md). Chốt thêm so với các mục trên:

- Chọn chương xong, nút thao tác nằm ở **thanh dính dưới màn hình**: số đã chọn, đã dịch / chưa dịch, **Dịch N chương**, **Soát ngữ cảnh N chương**. N là số chương thao tác đó thật sự làm. Chọn quá 50 chương đã dịch thì khoá nút soát và ghi rõ lý do.
- **Chọn theo khoảng**: ô "Từ chương … đến …" và nút **Chọn**, chọn được cả chương ở trang khác. Không cần API mới (`chapter-status` nhận `size` tối đa 200).
- **Soát lại** trên khung soát lỗi: tạo lần soát mới với đúng danh sách cũ. Vì vậy `GET batches` trả thêm `chapterIds` cho loạt `REVIEW`.
- Tab **Đề xuất** đứng ngay sau tab **Chương**, có số đề xuất đang chờ.

## Giới hạn và vận hành

- AI SDK hiện chạy 2 việc cùng lúc, chờ tối đa 20. Đặt `AI_SDK_TASK_MAX_ACTIVE=5`. SDK còn phục vụ service khác, nên lúc đông việc dịch có thể phải chờ trong SDK; thời hạn job phải tính cả lúc chờ.
- Pod AI SDK: lúc rỗi dùng khoảng 120Mi, trần 4Gi, máy chủ 8Gi đã cam kết nhiều. **Phải đo RAM với 2, rồi 5 lượt trước khi giữ mức 5**; không đủ thì đặt mức thấp hơn ở cả hai nơi và báo người dùng.
- Service dịch chạy một bản, như hiện nay.

## Thứ tự làm

Mỗi phần deploy và dùng được riêng:

1. Lịch sử thuật ngữ và duyệt theo lô.
2. Hàng đợi và dịch hàng loạt.
3. Soát ngữ cảnh và tab Đề xuất.

Nhánh: `feature/20261223_batch_translate`, tách từ `feature/20261223_style_suggestion` (đang chạy trên server, chưa merge).

## Người làm tự quyết

Tên lớp và file, bố cục chi tiết, cách làm mới tiến độ (sự kiện sẵn có hoặc hỏi định kỳ), câu chữ i18n.
