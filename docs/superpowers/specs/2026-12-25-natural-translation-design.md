# Bản dịch bớt cứng: xưng hô theo cảnh, văn phong tự do

## Mục đích

Truyện dịch đọc tự nhiên. Hiện hướng dẫn khoá xưng hô vào một từ, đẩy AI dịch bám chữ, và đóng khung văn phong
trong sáu mục giống nhau cho mọi truyện.

## Đạt là gì

- Xưng hô đổi theo người nói, người nghe, cảm xúc và số ít hay số nhiều của gốc; lời kể không lặp một từ gọi.
- AI tự thêm và gợi ý những điều văn phong mà từng truyện cần.
- Người quản lý vẫn khoá được điều mình muốn giữ; sau mỗi lần dịch AI vẫn được đề xuất sửa để người duyệt.
- Văn phong đổi được theo diễn biến truyện, ví dụ từ chương 500 thông báo trò chơi đổi cách xưng hô.
- Ghi chú đã xử lý không còn chất đống trên câu.

## Không làm

- Đổi cách lưu bảng xưng hô (mỗi cặp một cách gọi). Bảng chỉ để tham khảo nên chưa cần.
- Đổi quan hệ, trang đọc truyện. Thuật ngữ chỉ thêm phần đề xuất sửa ở mục 3.
- Tự dịch lại chương đã dịch.
- Đưa ví dụ theo thể loại vào hướng dẫn chung (test hiện có đang cấm). Chuyện như "刷新" nằm ở mục văn phong của truyện.

## Các cách đã cân nhắc cho văn phong

| Cách | Được | Mất |
|---|---|---|
| **A. Danh sách tự do (đã chọn)** | Không còn khung cố định; sửa, xoá từng mục | Sửa cả agent, service, web |
| B. Sáu ô cộng danh sách mục thêm | Ít đụng dữ liệu cũ | Vẫn còn khung |
| C. AI viết thêm vào một đoạn hướng dẫn chung | Ít việc nhất | AI viết lại làm mất ý sửa tay; không xoá hay khoá từng mục |

## 1. Hướng dẫn agent (`ai-agent-sdk-service`)

Nhánh `feature/20261225_relax_address_rules` đã làm: `addressRules` chỉ để tham khảo, được lược đại từ, QA không bắt
lỗi lệch bảng. Sửa tiếp:

| Đang bảo | Đổi thành |
|---|---|
| Một thông báo hay lời thoại chỉ dùng một cách xưng hô | Theo gốc và theo cảnh; gốc đổi số ít, số nhiều hay đổi giọng thì bản dịch đổi theo |
| Hai cách xưng "bạn" hoặc "tôi" trong cùng một giọng là lỗi | Chỉ lỗi khi đổi vô cớ làm người đọc tưởng là người khác hoặc quan hệ khác. Lặp từ xưng gọi ở nhiều câu vẫn là lỗi |
| Giữ kính ngữ theo tóm tắt và dữ kiện | Giữ đúng quan hệ và vai vế; từ xưng được đổi theo cảm xúc |
| Câu mơ hồ thì dịch sát chữ | Dịch theo nghĩa hợp mạch nhất, không thêm ý |
| Ghi văn phong: một lựa chọn dứt khoát, một từ cho mỗi người | Ghi cách thường dùng và khi nào đổi |
| Gợi ý văn phong: nêu lựa chọn, không nêu phương án | Tả giọng và cách chọn từ theo tình huống |
| `addressRules` khi ghi: một cặp một cách gọi | Ghi cách gọi thường dùng nhất, không ghi lại vì một lần đổi theo cảm xúc |

## 2. Văn phong tự do

### Một mục gồm

`name` (tối đa 80 ký tự), `content` (tối đa 2000), `by` (`AI` hoặc `PERSON`). Tên không trùng trong một truyện, so
không phân biệt hoa thường và khoảng trắng thừa. Tối đa 15 mục đang dùng mỗi truyện.

`guide` (đoạn hướng dẫn chung) và `samples` giữ nguyên. `guide` không nên ghi điều sẽ đổi theo chương; điều đó để ở mục.

### Mục đổi theo chương

Một mục có thể có nhiều lần đổi, mỗi lần gồm `content`, `fromChapter`, `by`, giống bảng xưng hô hiện nay.

- Dịch chương N dùng lần đổi có `fromChapter` lớn nhất không vượt N. Dịch lại chương cũ vẫn theo cách cũ.
- **Mục AI:** khi chương cho thấy một thay đổi lâu dài, bước ghi ngữ cảnh thêm lần đổi từ chương đó. Đổi trong một cảnh
  thì không ghi.
- **Mục người:** AI không tự đổi, chỉ đề xuất (mục 3), người duyệt mới có hiệu lực.
- **Người đổi tay:** "Sửa" là sửa lần đổi đang hiện; "Đổi từ chương…" thêm một lần đổi mới.
- "Xoá" mục là xoá cả các lần đổi; trong lịch sử xoá được riêng từng lần.
- Giới hạn 15 tính theo mục, không theo lần đổi.

### AI thêm và gợi ý

- **Khi dịch hàng loạt** (bước ghi ngữ cảnh): AI nhận các mục đang có và tên các mục đã xoá, trả về mục mới cho điều sẽ
  lặp lại ở chương sau, hoặc thay đổi của mục đang có. Service thêm tên chưa từng có (đủ 15 mục thì không thêm) và thêm
  lần đổi cho mục AI; không đụng mục người.
- **Mục AI thêm có hiệu lực ngay**, ở mức tham khảo: lệch thì QA ghi `MINOR`, không làm trượt.
- **Mục người nhập hoặc sửa** là bắt buộc: lệch là `BLOCKER`, AI không đổi.
- **Mục đã xoá** thì bước ghi ngữ cảnh không tạo lại. Người vẫn thêm lại được bằng tay.
- **Nút gợi ý văn phong** trả về `guide`, mẫu câu và danh sách mục. Người bấm áp dụng thì các mục trong đó thành mục của
  người (như hiện nay). Mục trùng tên được ghi đè; mục không có trong gợi ý giữ nguyên. Gợi ý được phép đề xuất lại tên
  đã xoá, vì người duyệt quyết.
- **Soát ngữ cảnh** đề xuất thêm, sửa, xoá mục theo tên và nội dung thay vì theo sáu ô.

### Màn hình

```
Văn phong                                                  [+ Thêm mục]
┌──────────────────────────────────────────────────────────────────────┐
│ [Thông báo trò chơi    ]  (AI)                          [Lưu] [Xoá]  │
│ [Số ít gọi "bạn", số nhiều "các vị"                                ] │
│ Từ chương 500                       [Đổi từ chương…]  ▸ 1 lần trước │
├──────────────────────────────────────────────────────────────────────┤
│ [Thuật ngữ game        ]  (Bạn)                         [Lưu] [Xoá]  │
│ [Dùng từ game thủ Việt quen dùng                                   ] │
└──────────────────────────────────────────────────────────────────────┘
```

Người chỉ có quyền xem thì thấy chữ, không có ô nhập và nút. Màn gợi ý dùng cùng kiểu danh sách. Theo quy tắc FE:
component dùng chung, i18n, dùng được trên điện thoại, có test.

### API (`novel-translate-service`)

- `GET  /novels/:novelId/style-guide` → `{ items, guide?, samples? }`
- `POST /novels/:novelId/style-guide/items` `{ name, content }`
- `PUT  /novels/:novelId/style-guide/items/:id` `{ name, content }`
- `POST /novels/:novelId/style-guide/items/:id/changes` `{ fromChapter, content }`, và `DELETE` cho từng lần đổi
- `DELETE /novels/:novelId/style-guide/items/:id`
- Bỏ `PUT /:field`. Quyền giữ nguyên: xem cần quyền đọc, sửa cần quyền cấu hình.

Trùng tên hoặc quá 15 mục: trả lỗi nói rõ lý do.

Prompt `TRANSLATE`, `EDIT`, `QA` mang `styleItems: [{name, content, by}]` thay cho `styleGuide`.

### Dữ liệu cũ

Sáu giá trị đang có được đọc thành mục, giữ `by`, với tên: Mức Hán Việt, Người kể gọi nhân vật chính, Độc thoại nội
tâm, Thông báo hệ thống, Đơn vị đo, Giọng văn. Danh sách mới ghi vào trường riêng ở lần sửa đầu tiên; trường cũ giữ
nguyên để quay lại được. Đề xuất soát ngữ cảnh và bản gợi ý còn treo theo kiểu cũ được đổi sang tên tương ứng khi đọc.

## 3. Đề xuất sau mỗi lần dịch

Bước ghi ngữ cảnh chạy sau mỗi lần dịch (kể cả dịch lại) trả thêm đề xuất cho **thuật ngữ** và **văn phong**, không
chạy thêm agent.

| Trường hợp | Xử lý |
|---|---|
| Thuật ngữ mới, mục văn phong AI mới hoặc đổi | Như hiện nay: ghi ngay ở mức AI |
| Sửa thuật ngữ đã duyệt, sửa hoặc bỏ mục của người | Thành đề xuất chờ duyệt |

- Mỗi đề xuất có: đang là gì, đề xuất gì, từ chương, lý do, câu làm bằng chứng. Nút **Nhận**, **Sửa rồi nhận**, **Bỏ**.
- Chưa duyệt thì không có tác dụng và không chặn hàng đợi dịch. Nhận xong không tự dịch lại chương cũ.
- Một đích chỉ có một đề xuất đang chờ; đề xuất mới thay đề xuất cũ.
- Đã bấm Bỏ thì không đề xuất lại đúng giá trị đó. Mục đã xoá không được đề xuất tạo lại.
- Hiện thành một danh sách "Đề xuất (n)" của truyện, dùng lại cách hiển thị của "Soát ngữ cảnh"; màn đọc có lối tắt tới
  đề xuất của chương đang xem.

## 4. Ghi chú ở màn đọc

Hiện ghi chú AI đã làm theo nằm mãi trên câu, không sửa hay xoá được.

- Màn đọc chỉ hiện ghi chú còn phải xử lý: chưa gửi, đang gửi, AI chưa làm theo.
- Ghi chú đã làm theo gấp vào dòng "N ghi chú đã xong". Câu chỉ còn loại này thì không tô là có ghi chú.
- Trong phần gấp có nút **Bỏ**: ghi chú không còn gửi cho AI nữa (xoá mềm).
- *Đề xuất, chưa chốt:* ghi chú đã xong chưa bấm Bỏ vẫn được gửi khi dịch lại, để không mất chỗ đã sửa.

## Triển khai

1. Phần 1 (chỉ hướng dẫn agent): deploy riêng được ngay.
2. Phần 2: agent (hiểu cả `styleGuide` lẫn `styleItems`) → service → web. Giữa lúc service đã lên mà web chưa, tab Văn
   phong lỗi vài phút; dịch không bị ảnh hưởng.

Nhánh cho phần 2: `feature/20261225_free_style_items` ở service và web. Mỗi lần merge và deploy cần được duyệt.

## Rủi ro và cách kiểm

AI tự do hơn thì xưng hô có thể lệch qua nhiều chương và QA khó bắt hơn. Sau phần 1, dịch vài chương nhiều đối thoại và
đọc trước khi chạy hàng loạt.

Các trường hợp test phải phủ: tên trùng khác hoa thường; mục đã xoá rồi AI trả lại; đủ 15 mục; truyện chỉ có sáu ô cũ;
lần đổi ở chương sau không ảnh hưởng chương trước; AI trả lần đổi cho mục người (thành đề xuất); đề xuất đã bỏ không quay lại; thuật ngữ đã duyệt không bị đổi khi chưa nhận; AI trả tên rỗng hoặc quá dài (bỏ mục đó, không làm hỏng cả bước); sửa đồng thời khi bước ghi ngữ cảnh đang chạy.

## Người làm tự quyết

Tên trường lưu, cách tổ chức code, chi tiết bố cục theo component có sẵn.
