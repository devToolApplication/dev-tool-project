# Soát chương trước khi người xem

Ngày: 2026-12-31. Trạng thái: đã duyệt.

## Mục đích

Nút "Soát ngữ cảnh" thành một vòng AI đọc lại các chương đã dịch trước khi người dùng xem: xét từng lỗi nhẹ
có thật và có đáng sửa không, tự sửa lỗi đáng sửa, soát dữ liệu ghi nhớ và chỗ gọi lệch nhau giữa các
chương. Người dùng chỉ phải đọc những chỗ cần xem. Việc điều khiển AI nằm trên `ai-agent-mcrs` dưới dạng luồng.

## Hiện tại

- Nút gửi một việc `REVIEW` cho cả đợt. `novel-translate-service` tự ghép prompt, gọi thẳng SDK bằng Codex,
  nhận callback. Lỗi thì thử lại một lần, không chờ quota, không lưu lý do.
- Chỉ đề xuất sửa dữ liệu ghi nhớ; không đụng bản dịch.
- Lỗi `MINOR` lúc chấm được cho qua.
- `quality` chỉ giữ **một** báo cáo mỗi chương, bước chấm sau ghi đè bước trước, nên lỗi nhẹ của bước chấm
  nghĩa mất khi chấm văn xong.

## Mục tiêu và ngoài phạm vi

Mục tiêu: đủ 5 phần (ngữ cảnh, thẩm định lỗi nhẹ, nhất quán giữa chương, đọc như độc giả, tổng kết chương);
chờ quota rồi chạy tiếp; lỗi giữ nguyên văn; xem được AI trả gì ở từng bước.

Ngoài phạm vi: luồng dịch giữ nguyên; quét tên riêng giữ nguyên; không chuyển dữ liệu truyện sang
`ai-agent-mcrs`; không tự chạy soát sau khi dịch.

## Tiêu chí nghiệm thu

| Mã | Tiêu chí |
|---|---|
| AC-01 | Bấm "Soát" với 1–50 chương có bản dịch: mỗi chương chưa duyệt có một lượt `translation.check`; chương đã duyệt không rà, không sửa. Đợt cần hơn 9 cụm bị từ chối ngay lúc bấm. |
| AC-02 | Luồng A đi `read → judge → report` khi không có gì đáng sửa, và `read → judge → fix → verify → report` khi có; không có lỗi nhẹ và không có `findings` thì `judge` không gọi AI. |
| AC-03 | Câu chỉ đổi khi `verify` trả `keep = NEW`; bản chưa qua `verify` không được đọc, xuất bản hay làm bản nền, kể cả khi luồng hỏng giữa chừng. Trạng thái đạt/chưa đạt giữ như bản nền. |
| AC-04 | Người dùng sửa hoặc dịch lại chương trong lúc soát thì kết quả soát của chương đó bị bỏ. |
| AC-05 | Luồng B tự chạy khi lượt A cuối cùng kết thúc (chờ theo lượt đang chờ quota; vẫn chạy khi có lượt hỏng và ghi chương chưa rà; không chạy khi đợt bị huỷ). Đề xuất dữ liệu được lưu sau mỗi cụm. |
| AC-06 | Câu lệch giữa chương được sửa bằng luồng A bắt đầu từ `fix`, và cũng qua `verify`, `report`. |
| AC-07 | Bước AI gặp `ACCOUNT_UNAVAILABLE` thì chờ model rồi chạy lại đúng bước đó; lỗi AI được thử lại, lưu và hiện nguyên văn như luồng dịch. |
| AC-08 | Lỗi `MINOR` của cả ba bước chấm (`QA`, `MEANING`, `STYLE`) được giữ; chấm sau không làm mất chấm trước. |
| AC-09 | Xem được trạng thái từng chương, 5 chỗ nên xem, trước/sau và lý do từng câu; hoàn lại được từng câu hoặc cả chương; quyền chạy, huỷ, hoàn lại dùng quyền của nút Soát hiện tại (401/403/2xx). |
| AC-10 | Lời gọi SDK trực tiếp, việc `REVIEW` cũ và endpoint `/v1/public/context-reviews/...` không còn; luồng dịch và quét tên riêng không đổi hành vi. |

## Cách đã cân nhắc

1. Một luồng gộp cả đợt: ít lượt AI nhất, nhưng một AI làm quá nhiều việc trên quá nhiều chương.
2. **Hai luồng (đã chọn):** theo chương và cả đợt. Kỹ hơn, chạy song song được, tốn lượt AI hơn.
3. Gắn vào luồng dịch: mở ra là đã rà, nhưng chương nào cũng tốn quota và dịch chậm hơn.

## Thiết kế

### Bấm "Soát"

- Chọn 1–50 chương đã có bản dịch. Chương đã duyệt: không rà, không sửa; luồng cả đợt vẫn đọc để so.
- Mỗi chương một lượt của luồng A, dùng chung hàng đợi và giới hạn chạy cùng lúc với dịch.
- Luồng B tự chạy khi lượt A cuối cùng của đợt kết thúc. Chương A đang chờ quota thì B chờ theo. Chương A
  hỏng thì B vẫn chạy và ghi rõ chương nào chưa rà. Huỷ đợt thì B không chạy.

### Luồng A `translation.check` (mỗi chương)

`read` → `judge` → (có lỗi đáng sửa) `fix` → `verify` → `report`; không có gì đáng sửa thì `judge` → `report`.

| Bước | Model role | AI trả về |
|---|---|---|
| `read` | review | `findings[]` |
| `judge` | review | `verdicts[]`; kết quả `fix` khi có ít nhất một `worthFixing`, còn lại `none` |
| `fix` (dùng lại) | translate | `segments[]` |
| `verify` | review | `checks[]` |
| `report` | cheap | `status`, `highlights[]`, `summary` |

`judge` không có gì để xét (không lỗi nhẹ, không `findings`) thì bỏ qua AI, đi thẳng `report`.

### Luồng B `translation.audit` (cả đợt)

`audit` lặp theo cụm chương (cụm chia theo số ký tự như hiện tại), tối đa 9 cụm. Đợt cần hơn 9 cụm thì
từ chối ngay lúc bấm và bảo chọn ít chương hơn.

Câu lệch mà `audit` chỉ ra **không sửa trong luồng B**: mỗi lượt chạy của `ai-agent-mcrs` gắn với một chương.
Khi B xong, `novel-translate-service` mở luồng A từ bước `fix` (`startAt`) cho từng chương có câu lệch, nên
câu đó cũng đi qua `fix` → `verify` → `report`. Đây là khác biệt so với sơ đồ đã xem (bước "Sửa câu lệch").

### Chờ model và lỗi

Mọi bước AI ở cả hai luồng có nhánh `ACCOUNT_UNAVAILABLE` → "Chờ model" (tối đa 11520 phút), model có lại thì
chạy lại đúng bước đó. Thử lại lỗi AI, lưu và hiện lỗi gốc theo đúng cơ chế luồng dịch.

### Bản dịch

- Câu chỉ đổi khi `verify` trả `keep = NEW`. Bản sửa chưa qua `verify` không được dùng để đọc, xuất bản hay
  làm bản nền cho việc khác, kể cả khi luồng hỏng giữa chừng.
- Bản sau khi soát giữ nguyên trạng thái của bản nền (đạt vẫn đạt, chưa đạt vẫn chưa đạt).
- Bản nền được giữ. Người dùng hoàn lại được từng câu hoặc cả chương.
- Người dùng sửa hoặc dịch lại chương trong lúc đang soát: kết quả soát của chương đó bị bỏ.

### Dữ liệu ghi nhớ

Thuật ngữ, xưng hô, quan hệ, sự kiện, thể loại, văn phong: vẫn là đề xuất chờ người duyệt, dùng màn đề xuất
hiện có. Khác hiện tại: lưu sau **mỗi** cụm, để cụm sau hỏng không mất kết quả cụm trước.

### Lỗi nhẹ từ lúc chấm

Lưu lỗi `MINOR` theo từng bước chấm (`QA`, `MEANING`, `STYLE`) thay vì chỉ giữ báo cáo cuối. Chương dịch
trước khi có thay đổi này có thể thiếu lỗi nhẹ; khi đó `judge` chỉ xét `findings` và lỗi còn trong báo cáo.

### Chia việc giữa các service

- `ai-agent-mcrs`: hai file BPMN, seed và publish; prompt mới; model role theo bảng trên.
- `novel-translate-service`: khai 5 block mới (`read`, `judge`, `verify`, `report`, `audit`); đưa dữ liệu và
  lưu kết quả cho từng bước; hàng đợi nối A → B → sửa câu lệch; hoàn lại. **Bỏ** lời gọi SDK trực tiếp, việc
  `REVIEW` cũ và endpoint callback `/v1/public/context-reviews/...`.
- `dev-tool-web`: màn xem lại (trạng thái từng chương, 5 chỗ nên xem, trước/sau từng câu, lý do, hoàn lại).
  Cần mockup được duyệt trước khi code.
- `ai-agent-sdk-service`: không đổi.

Quyền: dùng lại quyền của nút Soát hiện tại cho chạy, huỷ, hoàn lại.

## Chỗ tao tự quyết (xem kỹ)

1. Sửa câu lệch chạy bằng luồng A từ bước `fix`, không nằm trong luồng B.
2. Đề xuất dữ liệu lưu sau mỗi cụm.
3. Soát không nâng trạng thái chương.
4. Hoàn lại theo từng câu và cả chương.
5. Đợt quá 9 cụm thì từ chối.

## Để người làm quyết

Cách hàng đợi giữ B lại tới khi A xong; nơi lưu lỗi nhẹ theo bước; tên loại việc mới trong hàng đợi.

## Phụ lục: prompt đã duyệt

Mẫu JSON trả lời và dữ liệu do hệ thống tự ghép vào cuối mỗi prompt.

### A1. Đọc như độc giả (`translation.read`)

Model: chấm. Được đưa: `translation`, `guide`, `samples`, `previousSummaries`. **Không đưa câu gốc.**

```markdown
# Đọc như độc giả

Bạn là người đọc truyện bằng tiếng Việt, không biết bản gốc. Đọc `translation` từ đầu đến cuối như đọc
một chương truyện. `previousSummaries` cho biết chuyện trước đó.

Chỉ ghi những chỗ khiến người đọc khựng lại:

- đọc xong không hiểu ai làm gì, nói với ai;
- câu phải đọc lại mới hiểu;
- từ hoặc cách nói người Việt không dùng;
- chuyện nhảy cóc, câu sau không ăn với câu trước;
- còn sót chữ nước ngoài, câu dở dang, câu lặp.

Không chấm sở thích: hai cách nói đều tự nhiên thì bỏ qua. Không có chỗ nào thì trả danh sách rỗng.
Mỗi chỗ có `segmentId`, `quote` (trích đúng chữ trong câu) và `problem` (một câu, tiếng Việt).

Không viết lại câu ở bước này.
```

Trả: `{ "findings": [{ "segmentId", "quote", "problem" }] }`

---

### A2. Xét lỗi nhẹ (`translation.judge`)

Model: chấm, khác model dịch. Được đưa: `segments`, `translation`, `minorIssues` (lỗi `MINOR` từ lúc chấm),
`findings` (kết quả A1), thuật ngữ, quan hệ, `guide`, `novelRules`, `styleItems`.

```markdown
# Xét lỗi nhẹ

`minorIssues` là lỗi nhẹ lúc chấm đã cho qua. `findings` là chỗ một người đọc không biết bản gốc thấy vướng.
Cả hai đều có thể sai. Đối chiếu từng mục với câu gốc trong `segments` rồi trả lời hai câu hỏi.

1. Lỗi có thật không (`valid`)? Không thật khi: bản gốc vốn viết như vậy, câu đang đúng nghĩa và tự nhiên,
   hoặc đề xuất chỉ là một cách nói khác.
2. Có đáng sửa không (`worthFixing`)? Đáng sửa khi người đọc sẽ hiểu sai, khựng lại, nhận ra đây là văn
   dịch, hoặc thấy một thứ bị gọi hai kiểu. Không đáng sửa khi khác biệt chỉ là sắc thái, hoặc sửa thì dễ
   làm câu khác đi mà không hay hơn.

Trái `styleItems` do người đặt, `novelRules` hay thuật ngữ `APPROVED` thì luôn đáng sửa.

Mỗi mục đầu vào có đúng một dòng trả lời, gộp các mục trùng câu. `reason` một câu tiếng Việt. Khi
`worthFixing` là true thì `instruction` nói rõ cần đổi gì; không viết lại cả đoạn.

`valid` false thì `worthFixing` cũng phải false. Không tự thêm lỗi mới.
```

Trả: `{ "verdicts": [{ "segmentId", "source": "MINOR|READER", "problem", "valid", "worthFixing", "reason", "instruction" }] }`

---

### A3. Tự sửa (`translation.common` + `translation.fix`)

Dùng lại prompt sửa hiện có, không viết mới. `issues` = các mục `worthFixing`, `editableSegmentIds` = đúng
các câu đó.

---

### A4. Kiểm câu đã sửa (`translation.verify`)

Model: chấm. Được đưa: `segments`, `translation` (mới), `previousTranslation`, `changedSegmentIds`, `issues`.

```markdown
# Kiểm câu đã sửa

Chỉ xét các câu trong `changedSegmentIds`. Với mỗi câu, so câu mới với câu gốc và với câu cũ trong
`previousTranslation`.

`keep` = `NEW` chỉ khi đủ cả ba:

- giữ đủ ý câu gốc: không thiếu, không thêm, không đảo nghĩa, không đổi người nói hay người nghe;
- đã xử lý đúng lỗi nêu trong `issues`;
- đọc không tệ hơn câu cũ.

Còn lại `keep` = `OLD`. Phân vân thì chọn `OLD`. `reason` một câu tiếng Việt. Không viết câu thứ ba.
```

Trả: `{ "checks": [{ "segmentId", "keep": "NEW|OLD", "reason" }] }`

---

### A5. Tổng kết chương (`translation.report`)

Model: rẻ. Được đưa: `verdicts`, `checks`.

```markdown
# Tổng kết chương

Viết cho người duyệt đang không có thời gian đọc cả chương.

- `status`: `NEEDS_LOOK` khi còn lỗi đáng sửa chưa sửa được (câu sửa bị giữ bản cũ), hoặc có chỗ sửa làm
  đổi cách hiểu sự việc; còn lại là `READY`.
- `highlights`: nhiều nhất 5 chỗ nên xem, chỗ quan trọng nhất trước; mỗi chỗ có `segmentId` và `why`.
- `summary`: một hai câu: đã sửa mấy câu, còn gì phải xem.

Chỉ dựa vào `verdicts` và `checks`, không tự đánh giá thêm.
```

Trả: `{ "status": "READY|NEEDS_LOOK", "highlights": [{ "segmentId", "why" }], "summary" }`

---

### B1. Soát một cụm (`translation.audit`)

Model: chấm. Được đưa: `chapters` (câu gốc + bản dịch), `terms`, `addressRules`, `relations`, `facts`,
`genres`, `styleItems`, `earlierProposals`, `editableChapters`.

```markdown
# Soát ngữ cảnh và nhất quán

Đọc mọi chương trong `chapters`. Làm hai việc, tách riêng.

## 1. Dữ liệu ghi nhớ (`proposals`)

Đề xuất thêm, sửa, xoá thuật ngữ, xưng hô, quan hệ, sự kiện, thể loại, văn phong khi các chương cho thấy
dữ liệu đang thiếu hoặc sai. Mỗi đề xuất có `reason` và `evidence` trích từ chương. Không đề xuất lại thứ
đã có hoặc đã nằm trong `earlierProposals`. Người duyệt quyết định, chưa áp dụng.

## 2. Chỗ lệch giữa các chương (`fixes`)

Chỉ báo khi cùng một người, vật, nơi, chiêu thức bị gọi khác nhau giữa các câu; hoặc cách xưng giữa hai
người đổi mà quan hệ và cảnh không đổi.

Chọn cách gọi chuẩn theo thứ tự: thuật ngữ `APPROVED`, rồi cách người đặt trong `styleItems`/`novelRules`,
rồi cách xuất hiện ở chương sớm nhất. `instruction` ghi rõ "đổi X thành Y".

Chỉ chỉ tới câu thuộc `editableChapters`. Không báo lỗi văn, lỗi nghĩa: đã rà ở bước theo chương.
```

Trả: `{ "proposals": [ ...dạng hiện có... ], "fixes": [{ "chapter", "segmentId", "instruction", "reason" }] }`

---

### B2. Sửa câu lệch

Chạy luồng A từ bước `fix` cho từng chương có câu lệch (`translation.common` + `translation.fix`).
