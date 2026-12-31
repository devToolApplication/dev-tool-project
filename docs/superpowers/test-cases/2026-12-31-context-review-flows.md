# Test cases — luồng soát chương (backend)

Phạm vi: 8 task trong `2026-12-31-context-review-flows-backend.md`; không kiểm UI. UT chạy bằng `node:test`/Mongo test server và test Flowable hiện có. E2E chạy trên `novel-translate-service` + `ai-agent-mcrs` + Keycloak thật, không thay AI/API bằng mock. Mỗi E2E tạo novel/chapter/proposal với tiền tố `e2e-context-review-`; trước test dọn dữ liệu sót cùng tiền tố, sau test huỷ run còn mở rồi dọn theo `novelId` trong tenant test.

Quyền E2E: token thiếu quyền → `401`; token hợp lệ nhưng thiếu quyền → `403`; role có quyền → `2xx`. Không ghi token/secret vào file.

## UT-xx — Unit / integration

| ID | AC · Task (phase) | Điều kiện đầu | Bước và dữ liệu | Kết quả mong đợi đo được |
|---|---|---|---|---|
| UT-01 | AC-08 · Task 1 | Chưa có `minorByStage` | Lưu MEANING có MINOR `s1`, STYLE có MINOR `s2`, rồi lưu MEANING rỗng | MEANING bị xoá riêng; STYLE vẫn có đúng `s2`; lưu lỗi không MINOR chỉ clear stage tương ứng |
| UT-02 | AC-02 · Task 2 | Schema output đã khai báo | Parse output rỗng hợp lệ; lần lượt gửi enum lạ, thiếu field bắt buộc, field thừa, kiểu sai | Output hợp lệ được nhận; mỗi payload sai bị từ chối, không lưu `ChapterCheck` |
| UT-03 | AC-02/03/06 · Task 2 | Có segments `s1,s2` | `issuesToFix`: verdict trùng `s1`, verdict invalid, id lạ; `keptSegments`: `NEW`, `OLD`, thiếu check, id lạ | Gộp verdict hợp lệ của `s1` thành một issue; chỉ `valid && worthFixing` thuộc chương được sửa; giữ câu cũ với OLD/thiếu check; không thêm id lạ |
| UT-04 | AC-09 · Task 2 | Có 3 câu đã đổi | Gọi `revertSegments` không truyền ids, rồi truyền `s2,s2,unknown` | Lần đầu hoàn cả 3; lần sau chỉ hoàn `s2` một lần, hai câu còn lại không đổi |
| UT-05 | AC-02/03/06 · Task 2 | Có check `(batch-1,ch-1)` với `changes` và `steps` | Gọi `open` hai lần cùng khoá; đồng thời gọi hai lần cùng khoá | Chỉ có một bản ghi theo cặp; `changes` giữ nguyên, `steps` bị xoá khi mở lại |
| UT-06 | AC-02 · Task 3 | Có chương đã dịch và chương đã duyệt | `read.prepare`; gọi `judge.prepare` khi findings/minorIssues đều rỗng; gọi run với approval | `read` có translation nhưng `data.segments` không tồn tại; judge trả `SKIP/pass` không gọi AI; chương duyệt trả `STOP` |
| UT-07 | AC-02 · Task 3 | Findings/minorIssues có mục hợp lệ | Gửi judge với mọi verdict không đáng sửa, rồi verdict hợp lệ/đáng sửa và verdict `valid:false, worthFixing:true` | Trường hợp đầu outcome `pass`; chỉ verdict `valid && worthFixing` làm outcome `fail`; verdict invalid không tạo issue |
| UT-08 | AC-02/07 · Task 3 | Một bước read đã chuẩn bị | Gọi lặp `prepare` cùng node/round/attempt và báo `result` hai lần cùng `jobId` | Hai lần trả cùng job/reply; chỉ một bước và một kết quả được lưu; report lỗi có outcome `unusable` |
| UT-09 | AC-03 · Task 4 | Bản nền có `s1,s2`; chỉ `s1` được phép sửa | Fix trả `s1` hợp lệ, `s2` trái phép và `ghost`; lưu fix rồi đọc translations | Check giữ proposal của `s1`; không có translation/job mới trước verify; `s2` và `ghost` bị loại |
| UT-10 | AC-03 · Task 4 | Có proposal `s1,s2`, bản nền lần lượt PASSED và REJECTED | Verify `s1=NEW,s2=OLD`; lần hai verify mọi câu OLD | Lần đầu đúng một draft mới, chỉ `s1` thay, status giữ nguyên theo từng bản nền; lần hai không tạo draft; `resultJobId/changes` khớp dữ liệu lưu |
| UT-11 | AC-03/04 · Task 4 | Run đang giữa fix và verify | (a) sửa/dịch chương tạo job nền mới trước verify; (b) làm verify lỗi sau fix | (a) check `STALE`, không ghi đè job mới; (b) không có translation draft/published mới, bản nền vẫn đọc/xuất bản được |
| UT-12 | AC-06 · Task 4/8 | Audit fix trỏ tới câu có thật ở chương B | Khởi chạy `CHECK_FIX` cho B; kiểm trace node và chạy tới cuối | `startAt=["fix"]`; không gọi read/judge; có verify rồi report; chỉ câu verify `NEW` xuất hiện trong draft mới |
| UT-13 | AC-05 · Task 5 | Audit có 2 parts; part 1 có proposal, part 2 lỗi | Gửi kết quả part 1, rồi lỗi part 2; gửi fixes chứa chapter không editable và segment lạ | Proposal part 1 tồn tại sau lỗi part 2; fixes chỉ ghi vào check đúng chapter editable và segment có thật |
| UT-14 | AC-01 · Task 6 | Có 50 chương dịch, trộn approved/unapproved | Start batch 1 rồi 50 chương; xác nhận approved, unapproved và một chương thiếu bản dịch | Mỗi chương chưa duyệt có đúng một CHECK; approved không có CHECK, tăng `skipped`, vẫn nằm trong chapterIds AUDIT; chương thiếu dịch không chạy CHECK |
| UT-15 | AC-01 · Task 6 | Có novel tồn tại và route batch được lắp | Gửi chapterIds rỗng, 1, 50, 51; gửi novelId không tồn tại | Rỗng/51 trả `400`, novel không tồn tại trả `404`; 1/50 hợp lệ qua validation; request lỗi không ghi work item |
| UT-16 | AC-01/05 · Task 5/6 | `NOVEL_TRANSLATE_REVIEW_MAX_CHARS=120000` | Test tổng 120000, 120001 tạo 2 parts, đúng 9 parts, 10 parts; gửi batch >9 parts | Biên được chia đúng; 9 parts được nhận; >9 trả `409`, không tạo work item/check/audit |
| UT-17 | AC-01/05 · Task 6 | Hai request start cùng novel/chapter đến đồng thời | Gửi hai request chứa cùng chapterId; sau đó gọi `pickNext` cho nhiều CHECK của một batch và CHECK trùng chapter ở batch khác | Chỉ một CHECK cho cặp batch/chapter; CHECK khác chương cùng batch chạy song song; cùng chapter không chạy đồng thời |
| UT-18 | AC-05 · Task 6 | Một batch có CHECK WAITING/RUNNING và AUDIT WAITING | Thử `pickNext`; chuyển CHECK lần lượt sang DONE, NEEDS_LOOK, FAILED; tạo CHECK đang chờ quota | AUDIT bị giữ khi còn CHECK active/chờ quota; được chạy sau khi mọi CHECK terminal kể cả FAILED/NEEDS_LOOK |
| UT-19 | AC-05 · Task 6 | Batch có audit fixes và run CHECK đang chạy + run đang chờ | Gọi audit completion hai lần; sau đó cancel batch | Mỗi chương có fix chỉ được enqueue CHECK_FIX một lần; cancel gửi cancel cho engine runs; AUDIT chưa bắt đầu/đang chờ không được chạy |
| UT-20 | AC-05 · Task 6 | Có CHECK run kết thúc theo từng trạng thái | Báo DONE, USER_CANCELLED, FAILED sau chờ; kiểm queue, check, progress và memory | DONE→work `finished`; USER_CANCELLED→`cancelled`; FAILED→`ai-failed`/check FAILED; chỉ queue item tương ứng đổi trạng thái; progress và memory không đổi |
| UT-21 | AC-09 · Task 6/7 | Có novel test và batch/check hợp lệ | Với `GET /v1/novels/:novelId/batches`, `POST .../batches`, `POST .../batches/:batchId/cancel`, `GET .../chapter-checks`, `POST .../chapter-checks/:checkId/revert`: gọi không token, token thiếu quyền, token đúng quyền | Từng route trả lần lượt `401`, `403`, `2xx`; request bị từ chối không tạo batch/run/draft hoặc đổi trạng thái |
| UT-22 | AC-09 · Task 7 | Có check với `steps`, 6 highlights, changes/reasons | GET chapter-checks theo batchId; thử batchId sai và check thuộc novel khác | Response không có `steps`; có status từng chương, tối đa 5 highlights, before/after và reason theo câu; dữ liệu sai phạm vi không lộ check truyện khác |
| UT-23 | AC-09 · Task 7 | Có check đã hoàn và resultJobId hiện hành | Revert một segment, revert toàn chương; thử segmentIds rỗng/trùng/id lạ; đổi published job trước revert; gửi checkId thuộc novel khác | Revert hợp lệ trả jobId và draft mới giữ status; revert toàn chương phục hồi mọi câu; mismatch→`409`; check khác novel→`404`; rỗng/trùng/id lạ có kết quả validation/no-op được chốt trước khi code |
| UT-24 | AC-07 · Task 8 | Test engine có thể phát `ACCOUNT_UNAVAILABLE` có kiểm soát | Phát lỗi ở từng task AI của check/audit; đánh thức model rồi chạy lại; kiểm một lỗi AI thường hết retry | Chờ tối đa `11520` phút rồi resume đúng node; không chạy lại node trước; lỗi cuối được lưu và trả nguyên chuỗi theo contract translation |
| UT-25 | AC-08 · Task 1 | Có QA, MEANING, STYLE verdict cho cùng chapter | Ghi MINOR khác nhau theo 3 stage, sau đó verdict không MINOR ở STYLE | Cả 3 stage cùng tồn tại trước lần clear; sau đó chỉ STYLE bị clear, QA/MEANING không đổi |
| UT-26 | AC-02/06/07 · Task 8 | Resource prompt và flow chưa được seed | Seed hai lần; validate `translation.check`/`translation.audit`; resolve startAt fix; thực thi nhánh pass, fail, 9 parts và boundary accountUnavailable | 5 prompt mới khớp nguyên văn spec và chỉ insert một lần; flow dùng đủ 6 block, validate không lỗi; fix resolve đúng node; 8 lần more + done thứ 9 không vào over; wait giới hạn 11520 phút |
| UT-27 | AC-10 · Task 6/8 | Source đã build với luồng mới | Kiểm route cũ, wiring SDK của review và record REVIEW lịch sử; gọi batch bằng kind cũ | `/v1/public/context-reviews/...` không còn route; ReviewService/call SDK trực tiếp cũ không còn; SDK của chức năng khác không bị gỡ; REVIEW lịch sử không bị xoá; API không tạo REVIEW mới |

## E2E-xx — Môi trường thật, API-only

| ID | AC · Task (phase) | Điều kiện đầu | Bước và dữ liệu | Kết quả mong đợi đo được |
|---|---|---|---|---|
| E2E-01 | AC-01 · Task 6/8 | Dịch vụ thật, Keycloak và workflow đã publish; chapter translations có sẵn | Start batch riêng 1 chương rồi batch 50 chương (mix approved); chờ run kết thúc; thử 51 chương và batch >9 parts | Batch hợp lệ tạo một CHECK cho mỗi chương chưa duyệt; approved không sửa nhưng được audit; 51/ >9 parts bị từ chối trước khi queue thay đổi |
| E2E-02 | AC-02 · Task 3/8 | Có một chapter không có lỗi và một chapter có lỗi nhẹ có thể sửa | Chạy check, đọc timeline engine và kết quả API | Chapter sạch đi `read→judge→report`, judge bị skip nếu không findings/minors; chapter có lỗi đáng sửa đi `read→judge→fix→verify→report` |
| E2E-03 | AC-03 · Task 4 | Có passage cho kết quả verify NEW và passage verify OLD; staging có failpoint giữa fix/verify | Chạy check; ngắt một run tại failpoint; gọi API đọc/publish và so bản nền/status | Chỉ câu NEW được ghi; OLD giữ nguyên; khi ngắt không có draft sửa mới; status PASSED/REJECTED không đổi |
| E2E-04 | AC-04 · Task 4 | Check đang RUNNING ở chapter test | Trong lúc AI chạy, tạo bản dịch/job người dùng mới rồi chờ check kết thúc | Check chuyển STALE; job người dùng vẫn newest/published theo policy; không có draft check ghi đè job người dùng |
| E2E-05 | AC-05 · Task 5/6/8 | Audit chia 2+ parts; có thể fault-inject một CHECK và cancel run | Hoàn thành part 1 có proposal, làm part sau/CHECK lỗi; thử huỷ batch khi CHECK chạy và khi chờ quota | Proposal part 1 đọc lại được sau lỗi; audit vẫn ghi chương chưa rà; khi huỷ không khởi chạy audit; không còn engine run active của batch |
| E2E-06 | AC-06 · Task 5/6/8 | Hai chapter dùng hai cách gọi lệch cho cùng đối tượng | Chạy audit rồi CHECK_FIX cho chapter editable; đọc API check và translation mới | Audit ghi fix đúng chapter/segment; CHECK_FIX bắt đầu tại fix, có verify/report; chỉ câu verify NEW đổi theo cách gọi chuẩn |
| E2E-07 | AC-07 · Task 8 | Môi trường có model/account chuyên thử quota hoặc fault injection, không dùng account production | Làm model unavailable ở một block rồi phục hồi; lần hai buộc lỗi AI hết retry | Run ở trạng thái chờ với node gốc; sau phục hồi node đó chạy lại; lỗi cuối lưu/hiện nguyên văn; không mất proposal/check trước đó |
| E2E-08 | AC-08 · Task 1 | Có chapter dịch thật đi qua QA, MEANING, STYLE với MINOR khác nhau | Chạy pipeline chấm đủ ba stage; GET quality report | `minorByStage` có đủ đúng 3 stage và segment tương ứng; chạy stage sau không xoá dữ liệu stage trước |
| E2E-09 | AC-09 · Task 6/7 | Dùng Keycloak thật: viewer, operator và token thiếu audience/không token | Gọi GET batches, POST batches, POST cancel, GET chapter-checks, POST revert với từng loại token; sau đó đọc check rồi revert một câu/toàn chương qua API | Mỗi route: thiếu token/audience→401; role thiếu quyền→403; đúng quyền→2xx; API trả tối đa 5 highlights, status, before/after/reason, không trả `steps`; revert tạo draft giữ status. Không gọi UI |
| E2E-10 | AC-10 · Task 6/8 | Bản deploy chứa thay đổi backend | Gọi endpoint callback cũ; thử tạo REVIEW mới; chạy smoke TRANSLATE và SCAN độc lập | Callback cũ trả 404; API không tạo việc REVIEW mới; TRANSLATE và SCAN kết thúc theo contract cũ, số job/proposal đầu ra khớp request |

## Đối chiếu AC → test

| AC | Unit/integration | E2E |
|---|---|---|
| AC-01 | UT-14, UT-15, UT-16, UT-17 | E2E-01 |
| AC-02 | UT-02, UT-06, UT-07, UT-08 | E2E-02 |
| AC-03 | UT-03, UT-05, UT-09, UT-10, UT-11 | E2E-03 |
| AC-04 | UT-11 | E2E-04 |
| AC-05 | UT-13, UT-16, UT-18, UT-19, UT-20 | E2E-05 |
| AC-06 | UT-03, UT-05, UT-12, UT-13 | E2E-06 |
| AC-07 | UT-08, UT-24, UT-26 | E2E-07 |
| AC-08 | UT-01, UT-25 | E2E-08 |
| AC-09 | UT-04, UT-21, UT-22, UT-23 | E2E-09 |
| AC-10 | UT-27 | E2E-10 |

## Điểm cần chốt trước khi chạy

- E2E-03/04/05/07 cần fault injection hoặc điều khiển thời điểm chạy; plan chưa nêu công cụ. E2E-07 còn phụ thuộc model/account test có thể chuyển trạng thái quota.
- AC-09 nói đủ 5 “chỗ nên xem”, nhưng plan chỉ khai `highlights[]` tối đa 5; chưa định nghĩa phải trả đúng 5 khi ít hơn 5 chỗ.
- Plan không ghi HTTP body/response cho lệnh bắt đầu soát và huỷ; UT/E2E-14/19/01 đang giả định kind mới là `CHECK` và route dùng batch hiện tại. Cần chốt contract trước khi đóng test.
- Plan giữ `REVIEW` cho dữ liệu cũ nhưng đồng thời bỏ `ReviewService`/starter/callback. Cần xác nhận worker bỏ qua an toàn record REVIEW đang WAITING/RUNNING khi deploy, không chỉ API từ chối tạo mới.
- AC-04 yêu cầu bỏ kết quả khi người dùng sửa/dịch lại. Plan chỉ mô tả so `baseJobId` với job hiện hành; chưa nói rõ khi người dùng chỉnh câu qua đường nào không tạo job mới.
- Spec giới hạn đợt ở 1–50 chương và plan bỏ qua chương approved; chưa chốt duplicate chapterIds là reject hay dedupe (UT-14 đề xuất không tạo CHECK trùng).
- Plan không chốt cách xử lý chapterId không tồn tại/không có translation, revert với `segmentIds: []` hoặc id lạ, và hai request start đồng thời; UT-14/15/17/23 ghi hành vi cần quyết định trước khi biến thành assertion cố định.
- Task 6 ghi AUDIT được mở khi CHECK đều `DONE`/`NEEDS_LOOK`, trong khi AC-05 yêu cầu vẫn mở nếu có CHECK hỏng. UT-18 theo AC và coi mọi trạng thái terminal kể cả FAILED là đủ điều kiện.
- E2E-10 chỉ xác nhận đường review cũ bị gỡ; SDK vẫn có thể được giữ cho các feature khác (voice/name scan), nên không được coi mọi phụ thuộc SDK trong service là lỗi.
