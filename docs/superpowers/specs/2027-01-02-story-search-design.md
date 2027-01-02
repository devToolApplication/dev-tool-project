# Tìm thông tin trong truyện (RAG, không dùng mongot)

Ngày: 2027-01-02. Service: `novel-translate-service`. Trạng thái: chờ duyệt.

## 1. Mục tiêu

Hỏi bằng tiếng Việt hoặc tiếng Trung, nhận lại các đoạn truyện liên quan kèm số chương để kiểm lại.

**Không làm:**
- Không đổi luồng dịch: không sửa flow BPMN, prompt, workflow hay cách lưu chương và bản dịch.
- Không thêm `mongot`, pod mới hay kho dữ liệu mới; không khởi động lại MongoDB.
- Chưa làm màn hình cho người đọc. Chưa sinh câu trả lời; chỉ trả đoạn trích.

## 2. Cách đã cân nhắc

| Cách | Được | Mất | Kết luận |
|---|---|---|---|
| `$text` của MongoDB + service tự so vector nén | Không thêm RAM đáng kể, không đụng hạ tầng | Xếp hạng từ khóa yếu hơn; chậm dần theo số đoạn | **Chọn** |
| MongoDB + `mongot` | Nhanh, xếp hạng tốt | Thêm khoảng 590–720 MB RAM (đã đo), phải khởi động lại MongoDB | Để sau |
| pgvector / Elasticsearch | Có sẵn pod | Thêm kho, phải đồng bộ dữ liệu | Loại |

## 3. Thiết kế

### 3.1. Cấu trúc

```text
src/modules/story-search/{api, application, domain, infrastructure}
src/integrations/embedding/        # adapter gọi model embedding
```

- `domain`: cắt đoạn, tách từ khóa, so vector, trộn thứ hạng. Hàm thuần.
- `application`: lập chỉ mục và tìm. Đọc chương, bản dịch, thuật ngữ qua interface; nối với repository của module khác ở composition root.
- Phần nối dây đặt trong một hàm riêng, không nhồi thêm vào `createApp`.

### 3.2. Dữ liệu

Collection mới `storyChunks`, không sửa collection cũ:

| Trường | Ý nghĩa |
|---|---|
| `novelId`, `chapterId`, `chapter` | `chapter` là `position` của chương |
| `index` | Thứ tự đoạn trong chương |
| `language` | `vi` hoặc `zh` |
| `segmentIds`, `text` | Đoạn trích |
| `terms` | Từ khóa đã tách, để đánh text index |
| `vector` | BinData, 512 chiều, int8 |
| `sourceHash`, `model` | Biết khi nào phải lập lại |

Index: `{novelId, chapter}`, `{novelId, chapterId, index}` (unique), text index `{novelId: 1, terms: "text"}` với `default_language: "none"`.

- Dùng bản dịch `PASSED` mới nhất; chưa có thì dùng bản gốc.
- Đoạn gồm các segment liền nhau, khoảng 500–800 từ tiếng Việt hoặc 1.200–1.600 chữ Trung, không cắt giữa segment.
- Chương không có `position` thì bỏ qua và ghi log, vì không chặn lộ trước được.

### 3.3. Lập chỉ mục

Job nền chạy định kỳ trong service, giống job `reconciler` hiện có. Nó so `sourceHash` của chương và bản dịch với `storyChunks`, chỉ lập lại chương thay đổi, mỗi lượt một số chương giới hạn. Không móc vào luồng dịch. Chương bị xoá thì đoạn của nó cũng bị xoá.

Cờ `STORY_SEARCH_ENABLED`, mặc định tắt.

### 3.4. Tìm

1. Lọc theo `novelId` và `chapter <= cutoff`.
2. Từ khóa: mở rộng câu hỏi bằng bảng thuật ngữ (Việt ↔ Trung), tách giống `terms`, chạy `$text`.
3. Theo nghĩa: tạo vector cho câu hỏi, so với từng đoạn đã lọc (đọc theo dòng, không giữ cache).
4. Trộn hai danh sách bằng reciprocal rank fusion, trả tối đa 10 đoạn.

API embedding lỗi thì vẫn trả kết quả từ khóa, đánh dấu `semantic: false`.

Truyện vượt 30.000 đoạn thì ghi cảnh báo: đã đến lúc chuyển sang `mongot`.

### 3.5. Giao diện

- `POST /v1/novels/{novelId}/search` cho người dùng đã đăng nhập, cùng quyền đọc truyện hiện có. Dùng `secureRoutes`, có test 401/403/2xx.
- Công cụ `search_story` trong MCP `novel-context`, phạm vi lấy từ job đang chạy như các công cụ khác. Có cờ riêng `STORY_SEARCH_MCP_ENABLED`, **mặc định tắt**, để AI dịch không đổi hành vi khi chưa muốn.

## 4. Việc phải xác minh trước khi code

1. Nhà cung cấp embedding: 9router có hỗ trợ không, model nào đọc được cả Việt và Trung, có rút được còn 512 chiều không. Không đạt thì dừng và hỏi lại.
2. `job.chapter` (cutoff) cùng hệ số với `chapter.position`.
3. Cách chọn bản dịch hiệu lực khi một chương có nhiều bản `PASSED`.

## 5. Tiêu chí nghiệm thu

- **AC-01:** Chương mới hoặc bản dịch mới được lập chỉ mục mà không sửa luồng dịch.
- **AC-02:** Chương không đổi thì không gọi lại API embedding.
- **AC-03:** Không trả đoạn có `chapter` lớn hơn cutoff, hoặc thuộc truyện khác.
- **AC-04:** Hỏi tên tiếng Việt ra được đoạn trong chương chưa dịch, nhờ bảng thuật ngữ.
- **AC-05:** API embedding lỗi thì vẫn có kết quả từ khóa.
- **AC-06:** Tắt cờ thì service chạy như hiện tại.
- **AC-07:** Với 30 câu hỏi do người dùng chấm, đoạn đúng nằm trong 5 kết quả đầu ở ít nhất 24 câu.
- **AC-08:** Với 20.000 đoạn, phần tìm (không tính gọi API) dưới 300 ms ở p95.

## 6. Số đo làm cơ sở

So 512 chiều int8 trong Node trên máy cloud: 5.000 đoạn 5 ms, 20.000 đoạn 20 ms, 60.000 đoạn 62 ms (chưa gồm đọc từ MongoDB). `$text` với chữ Trung tách cặp và chất lượng tìm **chưa** thử.

## 7. Tôi tự quyết, cần bạn kiểm lại

- Người dùng đầu tiên là API thử tìm; AI dịch chỉ dùng khi bạn bật cờ MCP.
- Ngưỡng của AC-07 và AC-08.
- Để lại cho người làm: kích thước lô, chu kỳ job, hằng số trộn thứ hạng.
