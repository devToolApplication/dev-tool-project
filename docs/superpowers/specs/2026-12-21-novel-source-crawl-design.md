# novel-translate-service — Tải nguồn truyện tự động (Source Crawl) — Design

## 1. Intent và why

`novel-translate-service` (xem `2026-12-21-novel-translate-service-design.md`) hiện chỉ nhận chương qua `POST /v1/novels/:id/chapters` với `rawText` do operator tự copy-paste tay. Doc đó ghi rõ non-goal "Không tự crawl/tải nguồn truyện từ web" — **quyết định này bị đảo ngược ở đây**: giờ cần tự động lấy nguồn truyện Trung từ một trang web, theo dõi chương mới định kỳ, và tự tạo chapter raw, để operator không phải tay chép từng chương.

## 2. Goals

- Operator tìm/duyệt truyện có sẵn trên nguồn (piaotia.com) ngay trong admin `dev-tool-web`, không cần biết tiếng Trung để chọn.
- Operator bấm "Theo dõi" 1 truyện → hệ thống tự tạo `novel` tương ứng (nếu chưa có) và bắt đầu theo dõi.
- Hệ thống tự động, định kỳ (cron) kiểm tra truyện đang theo dõi có chương mới không; nếu có thì tự tải, tự tạo `chapter` (raw, đã qua segmenter sẵn có) — **không** tự kích hoạt pipeline dịch.
- Admin filter khi tìm/duyệt truyện mirror đúng filter piaotia có: thể loại (9 loại), trạng thái (đang ra/hoàn thành), sắp xếp (mới cập nhật/số chữ), tìm theo tên hoặc tác giả.

## 3. Non-goals (giai đoạn này)

- Không crawl fanqienovel.com (đã thử — nội dung chương phụ thuộc proxy bên thứ 3 không chính chủ, cả 2 proxy tìm được đều chết tại thời điểm brainstorm; xem mục 6).
- Không crawl 69shuba.com (trả 403 kể cả giả header đầy đủ — khả năng chặn bot cấp Cloudflare, không đáng công sức giai đoạn này).
- Không tự động dịch khi phát hiện chương mới — chỉ tạo chapter raw, operator vẫn tự bấm "Dịch" như luồng hiện có.
- Không xây hàng chờ duyệt (discovery queue) — không có danh sách "truyện mới hệ thống tự đề xuất" để admin duyệt từng cái; chỉ có tìm kiếm/duyệt theo yêu cầu (search-on-demand).
- Không dịch đầy đủ/chất lượng cao tên truyện khi hiển thị danh sách tìm kiếm — chỉ dịch nhanh, đủ hiểu, không cần mượt.

## 4. Anti-goals

- Không để 1 nguồn (proxy lạ, API không chính chủ) chết mà làm sập toàn bộ tính năng — nguồn phải tự scrape được bằng HTTP request thường, không phụ thuộc bên thứ 3 giải mã hộ.
- Không chặn luồng tạo chapter thủ công hiện có — tải tự động là thêm lựa chọn, không thay thế `POST .../chapters` thủ công.
- Không giả lập/bịa dữ liệu truyện khi crawl lỗi (mất mạng, site đổi cấu trúc) — phải báo lỗi rõ ràng, không âm thầm bỏ qua.

## 5. Constraints

- `novel-translate-service` là Node/TS/Express/Mongo (theo doc gốc) — module mới cũng theo cấu trúc `modules/<domain>/{domain,infrastructure,api}` đã dùng.
- `dev-tool-web` chỉ dùng shared UI `app-*`, filter/table theo pattern `fe-code-structure-rules.md` đã áp dụng ở `features/novel-translate/` (đã có sẵn từ trước).
- Nguồn piaotia.com encoding **GBK**, không phải UTF-8 — mọi request HTML từ nguồn này phải convert encoding trước khi parse.
- Dịch tên truyện hiển thị dùng MyMemory Translation API (free, không cần key) — có giới hạn quota (~5000 từ/ngày không đăng ký); không dùng cho nội dung chương (chỉ dùng cho tên truyện ngắn khi hiển thị danh sách tìm kiếm).

## 6. Approaches đã chốt qua trao đổi (tóm tắt quyết định)

| Quyết định | Lựa chọn | Lý do |
|---|---|---|
| Cách kích hoạt tải | (c) Cron tự động theo dõi, không phải (a) tải tay từng chương hay (b) tải hàng loạt 1 lần | Operator chỉ cần theo dõi 1 lần, hệ thống tự lo về sau |
| Nguồn | **piaotia.com** (tên cũ `ptwxz.com`, đã redirect) | Spike xác nhận: HTML tĩnh, không chặn bot, tải được cả mục lục lẫn nội dung chương ngay lúc test; nhiều truyện, cập nhật liên tục trong ngày |
| Nguồn bị loại | fanqienovel.com | Hợp pháp hơn (ByteDance vận hành) nhưng nội dung chương trong mọi tool mở đều phải gọi qua proxy bên thứ 3 không chính chủ để giải mã; spike xác nhận cả 2 proxy tìm được (`101.35.133.34:5000`, `yuefanqie.jingluo.love`) đều chết ngay tại thời điểm test (connection refused / timeout) |
| Nguồn bị loại | 69shuba.com | 403 Forbidden kể cả với header đầy đủ (UA, Referer, Accept-Language) — nghi chặn bot cấp Cloudflare |
| Cách lấy dữ liệu | Tự viết scraper TS (HTTP GET + cheerio/regex), không dùng Python subprocess, không dùng thư viện `novels-raw-scraper` có sẵn | Ban đầu định dùng tool Python có sẵn (`ying-ck/fanqienovel-downloader`) nhưng bỏ sau khi loại fanqienovel; `novels-raw-scraper` (npm) trỏ domain cũ đã đổi, kéo theo 3 dependency không cần cho việc chỉ cần GET+parse |
| Cách chọn truyện để theo dõi | (A) Tìm kiếm/duyệt theo yêu cầu, không phải (B) hàng chờ duyệt | Operator tự tìm khi cần, không cần hệ thống tự đề xuất |
| Hiển thị kết quả tìm kiếm cho người không biết tiếng Trung | Dịch nhanh tên truyện bằng MyMemory API (free, không key), giữ tên gốc tiếng Trung song song để khớp khi crawl; thể loại dịch cứng (9 loại cố định, không cần gọi API) | Chọn dịch nhanh (không dùng AI agent dịch chương đang có — quá nặng cho việc chỉ hiển thị danh sách) |
| Khi phát hiện chương mới | Chỉ tạo chapter raw, không tự trigger dịch | Operator vẫn kiểm soát khi nào dịch, giữ nguyên luồng hiện có |

## 7. Nguồn piaotia.com — chi tiết đã xác nhận qua spike

- **Mục lục truyện**: `GET https://www.piaotia.com/html/{a}/{bookId}/` → HTML (GBK), link chương dạng `{chapterFileId}.html` (tương đối), tiêu đề truyện trong `<h1>`/breadcrumb.
- **Nội dung 1 chương**: `GET https://www.piaotia.com/html/{a}/{bookId}/{chapterFileId}.html` → HTML (GBK), nội dung nằm trong text thường ngăn bằng `<br>` sau thẻ tiêu đề `<H1>`, trước vùng quảng cáo/bình luận cuối trang — cần quy tắc trích xuất bằng regex/cheerio (ví dụ: lấy mọi text node giữa `<br>` đầu tiên sau `<H1>` và div `#Commenddiv`).
- **Danh mục/thể loại**: `GET https://www.piaotia.com/booksort{N}/0/{page}.html`, N=1..9 (9 thể loại cố định), hoặc `booksort/0/{page}.html` (tất cả). Bảng kết quả có cột: tên truyện, chương mới nhất, tác giả, số chữ, ngày cập nhật, trạng thái (`连载中`=đang ra).
- **Sắp xếp**: `booktoplastupdate` (mới cập nhật), `booktopauthorupdate` (truyện gốc), `booktopmasterupdate` (truyện sưu tầm), `booktopsize` (xếp theo số chữ).
- **Truyện hoàn thành**: `GET https://www.piaotia.com/quanben/index.html`.
- **Tìm kiếm**: `POST https://www.piaotia.com/modules/article/search.php`, field `searchtype` (`articlename`|`author`), `searchkey` (từ khoá, hỗ trợ tìm mờ + phồn thể).
- **9 thể loại** (dịch cứng trong code, không gọi API dịch): 玄幻魔法 Huyền huyễn, 武侠修真 Võ hiệp tu chân, 都市言情 Đô thị tình cảm, 历史军事 Lịch sử quân sự, 网游竞技 Game online, 科幻小说 Khoa huyễn, 恐怖灵异 Kinh dị linh dị, 同人漫画 Đồng nhân, 其他类型 Khác.

## 8. Kiến trúc

```
dev-tool-web (Angular)
  features/novel-translate/
    pages/source-search/   — MỚI: tìm/duyệt truyện piaotia theo filter, nút "Theo dõi"
         |
         v  NOVEL_TRANSLATE_EXECUTE (giống trigger dịch — theo dõi cũng là 1 hành động "execute")
novel-translate-service
  modules/source-discovery  — MỚI: tìm kiếm/duyệt piaotia (proxy qua service, không gọi piaotia thẳng từ FE),
                               dịch nhanh tên truyện qua MyMemory trước khi trả về FE
  modules/source-crawl      — MỚI: scraper piaotia (mục lục + nội dung chương), cron định kỳ theo từng
                               novel đang theo dõi, diff chương mới, gọi logic tạo chapter có sẵn
                               (chapter.domain.segmenter) để tạo chapter raw
  modules/novel             — SỬA: Novel thêm field `source` (optional) — nguồn + id bên ngoài + con trỏ
                               chương đã đồng bộ gần nhất
```

- `source-discovery` và `source-crawl` đều có thể nằm chung 1 module `modules/source-piaotia` nếu builder thấy tách 2 module là thừa — để builder tự quyết, miễn giữ ranh giới domain/infrastructure/api như các module khác.
- Việc gọi piaotia (search, TOC, chapter, category) đi qua `novel-translate-service` (BE), **không** gọi thẳng từ `dev-tool-web` — vì: (1) piaotia trả GBK, convert encoding ở BE hợp lý hơn FE; (2) tránh lộ chi tiết nguồn/scrape logic ra trình duyệt; (3) cron tải chương mới dù sao cũng phải chạy ở BE, dùng chung code scrape.

## 9. Data model — thay đổi

- `novels.title` (field chính, hiển thị khắp app): khi hệ thống tự tạo novel từ nguồn theo dõi, điền bằng **tên đã dịch nhanh** (MyMemory) — đọc hiểu được ngay ở mọi nơi trong app, không chỉ ở trang tìm kiếm. Operator có thể sửa tay sau nếu bản dịch máy chưa ổn (dùng `PUT`/sửa novel hiện có, không phải việc mới).
- `novels` — thêm field optional:
  ```
  source?: {
    provider: "piaotia",
    bookPath: string,       // ví dụ "10/10527" — khớp URL https://www.piaotia.com/html/10/10527/
    originalTitle: string,  // tên gốc tiếng Trung — để khớp lại khi crawl/đối chiếu, không dùng hiển thị
    lastSyncedChapterPosition?: number,  // VỊ TRÍ (thứ tự, 1-based) trong mục lục đã đồng bộ, KHÔNG dùng
                                          // chapterFileId để so sánh "mới hay không": fileId trên piaotia
                                          // không đảm bảo tăng dần/liên tục theo thứ tự xuất bản — lấy sai
                                          // sẽ bỏ sót hoặc báo nhầm chương mới. Builder's call, xem mục 12.
    lastCheckedAt?: Date,
    lastCheckError?: string  // lỗi lần check gần nhất, nếu có — để admin thấy khi crawl gặp vấn đề
  }
  ```
- Không cần collection mới — "theo dõi hay không" chính là `novel.source` có giá trị hay không (không cần hàng chờ duyệt theo mục 3 Non-goals).

## 10. API — thêm vào `novel-translate-service`

- `GET /v1/source/piaotia/search?type=title|author&keyword=...` — proxy tìm kiếm, trả `[{ originalTitle, translatedTitle, author, bookPath, latestChapterTitle, wordCount, status, updatedAt }]` (dịch `translatedTitle` qua MyMemory ngay trong response). **Builder's call — hết quota/lỗi MyMemory**: `translatedTitle` fallback về `originalTitle` (tên Trung) cho đúng bản ghi đó, không để lỗi dịch làm hỏng cả response tìm kiếm/duyệt.
- `GET /v1/source/piaotia/browse?genre=1..9&status=ongoing|completed&sort=lastUpdate|wordCount&page=N` — tương tự, phục vụ duyệt theo filter.
- `POST /v1/novels/:id/source` — gắn/đổi nguồn piaotia cho 1 novel đã có (`{ bookPath, originalTitle }`), hoặc tạo novel mới kèm gắn nguồn luôn (builder quyết định có gộp vào `POST /v1/novels` hay để endpoint riêng).
  **Builder's call — khởi tạo `lastSyncedChapterPosition` khi gắn nguồn**: mặc định lấy bằng `novel.chapterCount` hiện có của novel đó (coi các chapter đã nhập tay/đã có từ trước tương ứng 1:1, đúng thứ tự, với các vị trí đầu tiên trong mục lục nguồn) — cron sẽ chỉ tải từ vị trí `chapterCount + 1` trở đi, tránh tạo trùng chapter. Nếu gắn nguồn cho novel mới tạo (chưa có chapter nào) thì mặc định `0`, tải từ chương 1. Không cần hỏi lại operator ở MVP.
- `DELETE /v1/novels/:id/source` — ngừng theo dõi (xoá `source`, cron bỏ qua novel này).
- Không có endpoint "crawl ngay" bắt buộc ở bản đầu — cron tự chạy định kỳ là đủ theo yêu cầu; có thể thêm `POST /v1/novels/:id/source/sync-now` sau nếu cần, để builder tự quyết có làm luôn không (không bắt buộc cho MVP).
- Internal: không có callback — cron tự đứng trong chính `novel-translate-service` (không qua `ai-agent-sdk-service`), nên không cần thêm cơ chế callback nào.

## 11. Phân quyền

Dùng lại đúng permission đã có (không thêm permission mới):
- Tìm/duyệt (`GET /v1/source/piaotia/**`): `NOVEL_TRANSLATE_READ`.
- Gắn/ngừng theo dõi nguồn (`POST`/`DELETE /v1/novels/:id/source`): `NOVEL_TRANSLATE_EXECUTE` — coi "theo dõi truyện" là một hành động vận hành giống "trigger dịch", không phải thay đổi cấu hình (`CONFIG_WRITE`).

## 12. Cron / scheduler

- Chạy trong tiến trình `novel-translate-service` (không cần service riêng) — `setInterval`/`node-cron`, khoảng cách cấu hình qua env (`SOURCE_CRAWL_INTERVAL_MS`, mặc định đề xuất 30-60 phút/lần — builder tự chọn con số hợp lý theo tải piaotia, tránh gọi quá dày gây chặn IP).
- Mỗi lượt chạy: lấy tất cả `novels` có `source` set → với mỗi novel, fetch mục lục đầy đủ (danh sách chương theo đúng thứ tự xuất hiện trong mục lục) → so **vị trí** (`lastSyncedChapterPosition`) với **độ dài mục lục hiện tại**, không so sánh `chapterFileId` (fileId trên piaotia không đảm bảo tăng dần/liên tục theo thứ tự xuất bản — so bằng fileId có thể bỏ sót hoặc báo nhầm chương mới) → nếu mục lục dài hơn vị trí đã đồng bộ, coi các chương từ vị trí `lastSyncedChapterPosition + 1` trở đi là mới, tải theo đúng thứ tự, tạo `chapter` qua logic segmenter có sẵn, cập nhật `lastSyncedChapterPosition`/`lastCheckedAt`; lỗi (mất mạng, cấu trúc đổi) thì ghi `lastCheckError`, **không** làm crash cron, tiếp tục novel kế tiếp.

## 13. Những việc cần làm (builder tự quyết phần chi tiết)

1. Viết `modules/source-crawl` (hoặc gộp `source-piaotia`): scraper mục lục + nội dung chương piaotia (GBK→UTF-8, trích xuất text), unit test với HTML mẫu đã lưu lại từ spike (xem phụ lục 14).
2. Viết `modules/source-discovery`: search/browse proxy, gọi MyMemory dịch tên truyện (có cache tên đã dịch để tránh gọi API lại cho cùng 1 truyện).
3. Thêm field `source` vào `Novel`, 2 endpoint gắn/ngừng theo dõi.
4. Cron định kỳ, tái dùng logic tạo chapter raw hiện có (không tự trigger dịch).
5. FE `dev-tool-web`: trang `source-search` trong `features/novel-translate/` — filter (thể loại/trạng thái/sắp xếp), ô tìm kiếm (tên/tác giả), bảng kết quả (tên dịch + tên gốc + tác giả + chương mới nhất + ngày cập nhật), nút "Theo dõi" (ẩn nếu thiếu `NOVEL_TRANSLATE_EXECUTE`, theo đúng pattern đã áp dụng ở trang chi tiết truyện).

## 14. Phụ lục — bằng chứng spike (không phải việc cần làm, chỉ để builder đối chiếu)

- TOC piaotia tải được: `https://www.piaotia.com/html/7/7811/` (redirect từ `ptwxz.com`), HTTP 200.
- 1 chương tải được: `https://www.piaotia.com/html/7/7811/4678763.html`, HTTP 200, đọc được sau convert GBK→UTF-8.
- fanqienovel.com mục lục tải được (`https://fanqienovel.com/page/{id}`, HTTP 200) nhưng nội dung chương không tải được qua 2 proxy tìm thấy trong code mở (cả 2 đều chết tại thời điểm test).
- 69shuba.com: 403 dù đã thêm header đầy đủ.
- MyMemory API test: `GET https://api.mymemory.translated.net/get?q=万古第一神&langpair=zh|vi` → trả về bản dịch ngay, không cần key.
