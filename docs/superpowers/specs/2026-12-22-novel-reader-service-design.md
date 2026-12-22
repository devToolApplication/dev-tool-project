# novel-reader-service: backend cho web đọc truyện

## 1. Mục đích

`novel-convert-web` đang chạy bằng dữ liệu mẫu. Cần backend để truyện dịch ở `novel-translate-service`
lên được web mà không phải sửa code và build lại.

**Mục tiêu**
- Người vận hành bấm "Đăng" để đưa truyện và chương đã duyệt lên web; gỡ được.
- Web đọc dữ liệu thật qua API, vẫn render từ server.
- Bảng xếp hạng tính theo lượt đọc thật.

**Ngoài đợt này:** đăng nhập, bình luận, chấm điểm, đề cử, tải ảnh bìa, tìm kiếm toàn văn nội dung chương, Redis.

**Không được xảy ra:** nội dung chưa duyệt lên web; người ngoài gọi được API đăng; service đọc chọc vào database của service dịch.

## 2. Cách tiếp cận

| Cách | Được | Mất |
|---|---|---|
| **A. Service dịch đẩy sang khi bấm "Đăng" (đã chọn)** | Chỉ đăng thứ người đã quyết; lỗi thấy ngay; không cần cron | Thêm nút và form ở `dev-tool-web` |
| B. Service đọc tự kéo định kỳ | Không phải bấm | Trễ theo chu kỳ; phải theo dõi đồng bộ; khó phát hiện chương bị gỡ |
| C. API công khai ngay trong service dịch | Nhanh nhất | Tải người đọc ảnh hưởng việc dịch; công khai chung chỗ với quản trị |

Ngôn ngữ: Node.js/TypeScript, Express 5, Zod, MongoDB, theo `docs/standards/rules/backend-nodejs-coding-rules.md`
(chọn vì cùng stack với nguồn truyện và cùng ngôn ngữ với web).

## 3. Kiến trúc

```
dev-tool-web --Đăng/Gỡ--> novel-translate-service --client-credentials--> novel-reader-service (Mongo riêng)
                                                                               ^
người đọc --> novel.<domain>  /            -> novel-convert-web (SSR) --nội bộ--+
                              /novel-reader-service/v1/public -> novel-reader-service
```

- Trình duyệt gọi `/novel-reader-service/v1/public/...` cùng domain với web, nên không cần CORS.
- SSR gọi thẳng service trong cluster (biến `READER_API_URL`).
- Ingress chỉ mở `/novel-reader-service/v1/public`. API đăng (`/v1/internal`) chỉ gọi được trong cluster.

Module: `catalog` (đọc công khai), `publishing` (đăng, gỡ), `views` (lượt đọc, xếp hạng).

## 4. Dữ liệu

| Collection | Trường chính | Index |
|---|---|---|
| `stories` | sourceId (novelId bên dịch, duy nhất), slug (duy nhất), title, titleNormalized, author, authorNormalized, summary, genres[{slug,name}], status `ONGOING`/`COMPLETED`, coverColor, chapterCount, views{ngay,tuan,thang,tong}, updatedAt | slug, sourceId, genres.slug + updatedAt, updatedAt |
| `chapters` | storyId, number, title, paragraphs[], publishedAt | (storyId, number) duy nhất |
| `storyViews` | storyId, day, count | (storyId, day) duy nhất; tự xoá sau 40 ngày |

Quy tắc:
- **Slug** sinh từ tên tiếng Việt ở lần đăng đầu, sau đó không đổi (giữ URL cho SEO). Trùng thì thêm hậu tố số.
- **Số chương** liên tục từ 1. Đăng chương tạo lỗ hổng bị từ chối (409). Đăng lại cùng số thì ghi đè.
- **Gỡ:** gỡ cả truyện, hoặc gỡ từ chương N trở đi. Không gỡ lẻ ở giữa.

## 5. API

Envelope, phân trang (`page` từ 0, `PageResponse`) và đường dẫn theo chuẩn BE Node.js, context path `/novel-reader-service`.

**Công khai** (`/v1/public`, không token), khớp với `StoryRepository` của web:
- `GET /genres`
- `GET /stories?q&genre&status&minChapters&sort&page` (sort: `moi-cap-nhat`, `luot-doc`, `so-chuong`)
- `GET /stories?slugs=a,b` (giữ đúng thứ tự, bỏ slug không còn)
- `GET /stories/:slug`, `GET /stories/:slug/similar`
- `GET /stories/:slug/chapters?page` , `GET /stories/:slug/chapters/latest`
- `GET /stories/:slug/chapters/:number`
- `GET /rankings?period=ngay|tuan|thang`
- `GET /recommended?slugs=a,b`
- `GET /sitemap` (slug, số chương, updatedAt)
- `POST /stories/:slug/chapters/:number/views`

**Nội bộ** (`/v1/internal`, service account của service dịch, realm role `NOVEL_READER_SERVICE`,
theo `be-keycloak-authorization-rules.md`):
- `GET /stories/:sourceId` (đang đăng tới đâu)
- `PUT /stories/:sourceId` (thông tin truyện)
- `PUT /stories/:sourceId/chapters/:number`
- `DELETE /stories/:sourceId`, `DELETE /stories/:sourceId/chapters?from=N`

Các `PUT` chạy lại bao nhiêu lần cũng ra cùng kết quả, nên đăng lỗi chỉ cần bấm lại.

**Lượt đọc:** web gọi khi người đọc ở lại trang chương. Cùng IP và cùng chương chỉ tính một lần mỗi giờ
(nhớ trong RAM, không lưu IP). Số ngày/tuần/tháng cộng từ `storyViews`, cập nhật vào `stories` mỗi vài phút.
Đây là chống đếm trùng, không chống được người cố tình bơm lượt.

**Cache:** `Cache-Control` cho GET công khai; chương cache lâu hơn danh sách. Gỡ truyện có thể mất vài phút mới hết
ở trình duyệt đã cache.

## 6. Thay đổi ở các repo khác

**novel-translate-service**
- Thêm thông tin công bố cho truyện: tên tiếng Việt, tác giả, tóm tắt, trạng thái, màu bìa.
- Thêm tên chương tiếng Việt (người vận hành sửa được; để trống thì web hiện "Chương n").
- API `publish` và `unpublish`. Chỉ gửi chương ở trạng thái `APPROVED`, đúng bản nháp đã duyệt.
- Chỉ đăng khi `rights.status = CLEARED`. Người vận hành đặt giá trị này, hệ thống không tự kiểm chứng bản quyền.
- Số chương lấy theo `position`; chương cũ thiếu `position` thì theo thứ tự.

**dev-tool-web:** form thông tin công bố; nút "Đăng", "Đăng các chương đã duyệt", "Gỡ"; hiện chương nào đã lên web.
Quyền `NOVEL_TRANSLATE_CONFIG_WRITE`.

**novel-convert-web**
- `HttpStoryRepository` thay bản mock (bản mock giữ cho test và chạy local).
- Sitemap lấy từ `GET /sitemap`.
- Ẩn bảng "đề cử", "đánh giá", số sao và sắp xếp theo đánh giá, vì chưa có dữ liệu thật.
- API lỗi thì hiện trạng thái lỗi có nút thử lại, không trả 404 (tránh Google gỡ trang).

**Hạ tầng:** repo mới `devToolApplication/novel-reader-service`; job Jenkins; thêm một dòng vào
`deployRole.services` (`server-install`); client Keycloak và Secret; database Mongo riêng.

## 7. Kiểm thử

- Unit cho domain và application: slug, số chương liên tục, chống đếm trùng, lọc và sắp xếp.
- Integration với Mongo trong bộ nhớ cho từng route; route nội bộ có test 401, 403, 2xx.
- Web: test `HttpStoryRepository`, e2e chạy với API giả.
- Kiểm tra sau deploy: đăng một truyện thử, đọc trên web, gỡ đi.

## 8. Thứ tự làm

1. `novel-reader-service` (đọc + đăng), deploy.
2. `novel-convert-web` chuyển sang gọi API.
3. Nút đăng ở `novel-translate-service` và `dev-tool-web`.
4. Lượt đọc và xếp hạng.

Mỗi bước có plan riêng. Sau bước 2, web hiện đúng những gì đã đăng (trống cho tới khi có truyện).
Vì vậy chỉ bật `READER_API_URL` trên bản đang chạy khi đã đăng được ít nhất một truyện.

## 9. Để người làm tự quyết

Kích thước trang, thời gian cache, chu kỳ cộng lượt đọc, bố cục form ở `dev-tool-web`.
