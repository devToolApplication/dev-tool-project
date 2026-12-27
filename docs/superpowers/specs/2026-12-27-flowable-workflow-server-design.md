# Chạy luồng dịch bằng Flowable ở ai-agent-mcrs: thiết kế chặng máy chủ

Trạng thái: đã duyệt 2026-12-27. Chặng giao diện: `2026-12-26-workflow-editor-ui-design.md` (đã làm xong, đang chạy bản thử trên web).

## 1. Mục đích

Đổi luồng dịch một chương (thứ tự bước, số lượt sửa, đường đi khi không đạt, lời dặn cho AI) mà không sửa code. Hiện thứ tự bước viết cứng ở `nextWorkflow`, số lượt sửa là hằng `MAX_EDIT_ROUNDS = 5`, lời dặn nằm trong file skill của `ai-agent-sdk-service`.

## 2. Mục tiêu

- Luồng vẽ trên web, bấm Phát hành là chạy thật.
- Sửa lời dặn cho AI trên web, lần gọi AI kế tiếp dùng ngay.
- Thêm, bớt, đổi thứ tự các khối đã có mà không sửa code service nào.
- Màn đọc và danh sách chương vẫn biết chương đang ở bước nào, gọi đúng tên khối trên sơ đồ.

## 3. Ngoài phạm vi

- Gợi ý văn phong, chọn giọng đọc, soát ngữ cảnh: vẫn chạy như hiện nay.
- Khối "chờ người duyệt" nằm trong luồng. Duyệt chương vẫn là nút ở màn đọc.
- Tạo luồng mới, lịch sử và quay lại phiên bản luồng, màn theo dõi lượt chạy, khối chạy song song.
- Viết logic cho khối mới: khối làm việc gì vẫn là code ở service khai báo nó.

## 4. Điều không được xảy ra

- Một chương đang chạy kẹt mãi ở "đang dịch" vì một lời báo bị mất.
- Đổi luồng làm chương sau không dịch được vì hệ thống còn đợi một bước đã bị bỏ.
- Lời dặn trên web và file skill cũ cùng được AI đọc, nên sửa trên web không có tác dụng rõ.
- Người sửa lời dặn tưởng phải Phát hành mới có hiệu lực.
- Chạy lại sau lỗi làm ghi trùng bản dịch, báo cáo chấm hoặc trí nhớ.
- Không quay lại được cách chạy cũ khi cách mới hỏng.

## 5. Các cách đã cân nhắc

| Cách | Đổi lại |
|---|---|
| A. Flowable điều khiển, translate service tự gọi AI | ít việc nhất; lời dặn vẫn nằm ngoài web |
| B. ai-agent-mcrs gọi AI, translate service giữ lời dặn | AI đi qua một cổng; sửa lời dặn vẫn phải deploy |
| **C. ai-agent-mcrs gọi AI và giữ lời dặn; translate service gửi nội dung + context (đã chọn)** | sửa được cả luồng lẫn lời dặn trên web; nhiều việc nhất |

Lời dặn: lưu cùng luồng (phát hành chung) hoặc lưu riêng. **Đã chọn: lưu riêng, sửa là dùng ngay.** Đổi lại, một chương đang chạy có thể dịch theo bản cũ và chấm theo bản mới.

## 6. Ai giữ gì

| | ai-agent-mcrs | novel-translate-service |
|---|---|---|
| Luồng, phiên bản, rẽ nhánh, đếm lượt sửa | giữ | |
| Lời dặn cho AI, chọn model, gọi AI, hết giờ, thử lại | giữ | |
| Nội dung chương, bản dịch, context, ghi chú | | giữ |
| Mẫu kết quả AI phải trả, kiểm và lưu kết quả, đạt hay chưa | | giữ |
| Phiên AI nào cần nối tiếp | chuyển tiếp | quyết định (như hiện nay) |
| Hàng đợi chương, thông báo, trạng thái hiển thị | | giữ |

## 7. Một lượt chạy

Mỗi lượt chạy có `runId` riêng do translate service sinh. `pipelineId` vẫn như hiện nay: nối bản dịch với các job sửa, chấm, ghi nhớ của nó, nên một `pipelineId` có thể có nhiều `runId` (dịch, rồi ghi nhớ lại sau).

```
translate → mcrs : bắt đầu lượt (luồng, runId, bắt đầu từ khối nào)
mỗi khối AI:
  mcrs → translate : chuẩn bị khối (runId, khối, tên trên sơ đồ, lượt, lần thử)
  translate → mcrs : CHẠY {jobId, dữ liệu, mẫu kết quả, phiên cần nối} | BỎ QUA {kết quả} | DỪNG {lý do}
  mcrs : ghép lời dặn + dữ liệu, gọi AI
  mcrs → translate : kết quả AI (hoặc lỗi)
  translate → mcrs : đạt | chưa đạt | bị chặn | xong | kết quả không dùng được
  mcrs : rẽ nhánh
mcrs → translate : lượt đã kết thúc (XONG | DỪNG | LỖI, khối cuối, lý do gồm cả hết giờ)
```

### Bắt đầu từ giữa luồng

Một sơ đồ phục vụ cả ba việc đang có. Translate service nói bắt đầu từ đâu:

| Việc | Bắt đầu từ |
|---|---|
| Dịch chương | điểm Bắt đầu |
| Gửi ghi chú để sửa | khối "Sửa theo góp ý" |
| Ghi nhớ (sau khi duyệt, hoặc chạy lại) | khối ghi nhớ đầu tiên trên sơ đồ; còn khối dở thì khối đã xong trả BỎ QUA, đã xong hết mà người bấm chạy lại thì chạy lại hết |

Luồng có hai khối đó thì không phát hành được. Không có khối đó vẫn phát hành được; nút gửi ghi chú khi đó báo "luồng hiện không có bước sửa". Lượt sửa do người yêu cầu không đi qua ô "Còn lượt sửa?" nên không tính vào số lượt tự động, như hiện nay.

### Lỗi

- AI lỗi, hết giờ, hoặc trả kết quả không dùng được: thử lại theo số lần của khối (0, 1, 3), mỗi lần là một job mới. Hết lần thì lượt kết thúc LỖI.
- Gọi translate service không được (đang deploy, lỗi mạng): Flowable tự gọi lại mỗi phút trong 30 phút, không tính vào số lần thử của khối.
- Gọi lặp lại phải ra cùng kết quả: "chuẩn bị" khoá theo (runId, khối, lượt, lần thử); "kết quả" khoá theo jobId.
- Translate service không nghe tin một lượt quá lâu thì hỏi mcrs trạng thái lượt đó và tự đóng nếu lượt đã kết thúc hoặc không còn.
- Huỷ mẻ: như hiện nay, chỉ bỏ các chương đang chờ; chương đang chạy đi tới hết.
- Hết giờ lần gọi AI do mcrs tính; translate service không tự đóng job của lượt theo luồng vì quá giờ.
- Hàng đợi vẫn chạy lại cả chương một lần khi lỗi kỹ thuật, hết giờ hoặc ghi nhớ hỏng, như hiện nay. Số lần thử của khối là bên trong một lượt. XONG, DỪNG, LỖI đổi ra kết quả hàng đợi đang dùng (xong, chấm không đạt, bị chặn, lỗi, hết giờ).

### Chương nào được coi là đạt

**Đã chọn: sơ đồ không có bước chấm vẫn phát hành được.** Bản dịch chỉ "đạt" khi bước chấm cho qua hoặc người duyệt ở màn đọc. Lượt báo XONG mà bản dịch chưa đạt thì chương hiện "Cần xem": "chưa chấm" (lý do mới) hoặc "chấm không đạt" nếu đã chấm mà sơ đồ vẫn đi tới Xong.

- Khối ghi nhớ gặp bản dịch chưa đạt thì trả BỎ QUA. Duyệt xong mới ghi nhớ, như đường duyệt hiện nay; sơ đồ không có khối ghi nhớ thì duyệt xong là xong.
- Trong mẻ, chương đó được đánh dấu cần xem, các chương sau vẫn dịch tiếp. Chúng không có trí nhớ của chương chưa duyệt.
- Sơ đồ không có bước chấm thì không chứa được khối sửa (khối sửa cần góp ý của bước chấm), nên không gửi ghi chú để sửa được; chỉ duyệt hoặc dịch lại.

## 8. API

Service gọi service bằng service account theo `be-keycloak-authorization-rules.md`.

**ai-agent-mcrs cho translate service** (`/v1/internal/workflow-runs`):

| API | Nội dung |
|---|---|
| `POST /` | `workflowKey`, `runId`, `businessKey`, `startAt` (danh sách khối được phép bắt đầu; trống là từ đầu). Trả phiên bản luồng và danh sách khối của phiên bản đó (khoá, tên) |
| `GET /{runId}` | trạng thái, khối đang chạy |

**Translate service cho ai-agent-mcrs** (`/v1/internal`):

| API | Nội dung |
|---|---|
| `GET /workflow-blocks` | danh sách khối như mục 7 của thiết kế giao diện, thêm `prompts` (khoá và tên các đoạn lời dặn khối dùng) và `live` (service đang chạy theo luồng hay theo cách cũ) |
| `POST /workflow-runs/{runId}/blocks/{blockKey}/prepare` | mục 7 |
| `POST /workflow-runs/{runId}/jobs/{jobId}/result` | trạng thái, kết quả, id phiên AI, phiên bản lời dặn đã dùng |
| `POST /workflow-runs/{runId}/end` | mục 7 |

**Cho web** (`/v1/admin`): các API ở mục 9 của thiết kế giao diện, thêm:

| API | Nội dung |
|---|---|
| `GET /workflow-prompts/{key}` | lời dặn đang dùng, số phiên bản, các bản cũ |
| `PUT /workflow-prompts/{key}` | nhận `text`, `baseVersion`; 409 nếu người khác đã lưu trước |

## 9. Lời dặn cho AI

- Lưu theo **đoạn**, không theo ô trên sơ đồ. Khối khai báo nó dùng những đoạn nào. Luồng dịch: "Viết chung" (dịch và sửa cùng dùng), "Dịch", "Sửa", "Chấm", bốn đoạn ghi nhớ.
- Bản đầu lấy từ `.agents/skills/novel-translation` và `novel-translation-qa` (đúng các file đang được đóng vào image).
- Lượt chạy theo luồng dùng một agent mới, file hướng dẫn chỉ nói cách dùng MCP. File skill cũ còn lại cho các việc ngoài luồng.
- Prompt gửi đi = lời dặn + yêu cầu trả đúng mẫu + dữ liệu JSON translate service gửi.
- Sửa lưu thành phiên bản mới, dùng cho lần gọi AI kế tiếp ở mọi chương. Quay lại bản cũ là lưu lại nội dung bản đó thành bản mới. Mỗi job ghi phiên bản đã dùng.
- Khi `live` là không (cờ còn `legacy`, hoặc đã quay về), web hiện dải báo "service dịch đang chạy cách cũ: phát hành và sửa lời dặn chưa có tác dụng", hộp xác nhận cũng nói vậy.
- Trên web: ô thông tin khối có mục "Lời dặn cho AI", mở ngăn kéo để sửa, nút "Lưu, dùng ngay", ghi rõ không cần Phát hành và ảnh hưởng mọi chương. Quyền sửa: `AI_AGENT_WORKFLOW_WRITE`.
- Gọi AI cần thêm vào API giao việc nội bộ: model, phiên cần nối, thư mục làm việc; trả về id phiên.
- Vai trò model đổi ra tên model bằng cấu hình của mcrs (ban đầu: `translate-model`, `review-translate-model`).

## 10. Flowable

- Dùng `core-flowable`, theo `be-flowable-rules.md`. Thư viện đang khoá Flowable 7.2.0, bản này không chạy trên Spring Boot 4; phải nâng lên Flowable 8 trước ([Flowable forum](https://forum.flowable.org/t/spring-boot-4-compatible-flowable-8-release-date-existing-flowable-7-2-0-not-working-with-spring-boot-4/12478)). Hiện chưa service nào dùng `core-flowable`; `be-flowable-rules.md` sửa theo.
- DB PostgreSQL riêng, tạo mới (`ai_agent_flowable`). DB `flowable` còn lại từ code cũ để nguyên; các biến `FLOWABLE_*` cũ trong `config.env` thay theo cấu hình mới.
- Khi phát hành, mcrs kiểm lại mọi quy tắc ở mục 8 của thiết kế giao diện (thêm: không quá một khối "Sửa theo góp ý"), rồi đổi sơ đồ thành bản chạy được. Một khối AI trên web thành chuỗi bước ẩn: chuẩn bị, gọi AI, chờ, giao kết quả. Người dùng chỉ thấy một khối.
- Phiên bản đã phát hành không đổi. Lượt đang chạy giữ bản của nó, lượt mới dùng bản mới.
- Biến của process chỉ giữ id và kết quả. Nội dung truyện không nằm trong đó.
- Bản nháp và XML đã phát hành lưu Mongo. Khởi đầu nạp sẵn luồng `translation.chapter` giống luồng đang chạy.

## 11. Thay đổi ở translate service

- Phần dựng context và phần kiểm, lưu kết quả giữ nguyên, chuyển ra sau hai API chuẩn bị và kết quả.
- Lưu thêm bản ghi lượt chạy (runId, pipelineId, phiên bản luồng, trạng thái, khối đang chạy). Job ghi khoá khối và tên khối.
- Trạng thái chương tính từ lượt chạy: đang mở thì "đang dịch" kèm tên khối (bản dịch đã đạt thì "đã đạt, đang ghi nhớ"); đã kết thúc thì theo cách kết thúc và kết quả khối cuối.
- Việc chốt cuối chương (xác nhận trí nhớ, đẩy tiến độ) chuyển từ "sau bước EVENTS" sang "lượt báo XONG và bản dịch đã đạt hoặc đã duyệt". "Chương trước đã ghi nhớ" nghĩa là lượt đó XONG, không đếm đủ bốn bước.
- Chương cũ chưa có bản ghi lượt chạy vẫn tính theo quy tắc cũ.

Web: bảng chương, tiến độ mẻ và thanh công cụ màn đọc hiện tên khối do API trả, không tra theo tên bước cố định.

## 12. Chuyển sang

Cờ `NOVEL_TRANSLATE_ENGINE=legacy|flow` ở translate service, mặc định `legacy`. Lượt đã bắt đầu theo cách nào thì kết thúc theo cách đó. Hỏng thì đổi cờ về `legacy`. Code cũ xoá ở một thay đổi riêng, sau khi cách mới đã chạy ổn.

Thứ tự làm, mỗi phần kiểm được riêng:

0. develop-tool-core-lib: nâng `core-flowable` lên Flowable 8, chạy thử trên Spring Boot 4.
1. ai-agent-mcrs: luồng, lời dặn, máy chạy, mở rộng gọi AI. Thử với bên cấp khối giả. ai-agent-sdk-service: thêm agent mới của mục 9.
2. novel-translate-service: bốn API, lượt chạy, trạng thái, sau cờ. Web: hiện tên khối.
3. Web: tắt bản thử, lưu và phát hành thật, sửa lời dặn.
4. Bật `flow` trên môi trường thật.

Việc trên cụm cần được duyệt lúc deploy: tạo database và Secret cho Flowable, thêm role Keycloak cho hai service account, thêm cấu hình.

## 13. Kiểm thử

- mcrs: test engine in-memory cho bộ đổi sơ đồ (luồng nạp sẵn đi đủ các nhánh: đạt, chưa đạt rồi sửa, quá lượt, bị chặn, AI lỗi, hết giờ, bắt đầu từ giữa), test 401/403/2xx cho mỗi controller.
- translate service: test bốn API, gồm gọi lặp và đến sai thứ tự; test trạng thái chương cho cả lượt mới và job cũ.
- Cả hai bên dùng chung ví dụ request/response của API.
- Trước khi bật trên môi trường thật: dịch cùng vài chương bằng cả hai cách và so.

## 14. Tôi tự chọn, cần xem lại

1. Khối "chờ người duyệt" để chặng sau; phát hành luồng có khối đó bị chặn.
2. Lời dặn theo đoạn, không theo từng ô trên sơ đồ, nên hai ô cùng loại dùng chung lời dặn.
3. Một sơ đồ cho cả dịch, sửa theo ghi chú và ghi nhớ, không tách ba.
4. Mẫu kết quả ở translate service, không sửa được trên web.
5. Giữ cách cũ sau cờ cho tới khi cách mới ổn.
6. Huỷ mẻ và chạy lại cả chương một lần giữ đúng như hiện nay.
7. Lúc còn chạy cách cũ, web chỉ báo chứ không khoá nút Phát hành, để chuẩn bị luồng trước khi bật.

## 15. Để người làm tự quyết

Cấu trúc package (theo `be-code-structure-rules.md`), tên collection, hình dạng JSON chi tiết, cách mcrs nghe lần gọi AI kết thúc trong cùng service, cách lưu cache danh sách khối, bố cục ngăn kéo lời dặn.
