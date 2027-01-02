# Thiết kế: flow render video chương truyện bằng máy GPU thuê

Ngày: 2027-01-02. Trạng thái: **đã duyệt**. Sơ đồ: `2027-01-02-gpu-video-flow.png` (bản nháp; nhánh máy đầy và gửi lỗi giống flow audio, không vẽ). Nối tiếp `2026-12-30-gpu-job-flow-design.md` (flow audio, thuê và huỷ máy).

## Mục đích
Bấm một hoặc nhiều chương trên web, hệ thống tự chia cảnh, vẽ, dựng thành video cho từng chương trên máy GPU thuê, lưu lại để xem và tải.

## Người dùng đã quyết
- Hai kiểu video, chọn bằng cấu hình: **chuyển động** (mọi cảnh là clip chuyển động thật) và **tranh** (tranh vẽ có lia, zoom).
- Không giới hạn chi phí.
- Flow có bước lưu ảnh mẫu; khi render thì gửi ảnh mẫu kèm cảnh cần nó.
- Ảnh mẫu cho **nhân vật, địa điểm, vật phẩm, sinh vật** trong bảng thuật ngữ của truyện, không chỉ nhân vật.
- AI chia cảnh.
- Khổ hình, độ phân giải, phụ đề, nhạc nền, ghép audio: cấu hình trên flow.
- Bấm từng chương, chọn nhiều chương được, giống audio.
- Một flow cho mỗi lô (cách A).

## Cách đã cân nhắc
| Cách | Đánh đổi |
|---|---|
| **A. Một flow mỗi lô (đã chọn)** | Giống audio, dùng lại thuê và huỷ máy. Thêm bước duyệt sau này phải sửa flow. |
| B. Flow chuẩn bị và flow render tách riêng | Dễ chèn duyệt, render lại không chia cảnh lại. Thêm trạng thái giữa hai flow. |

## Flow `gpu-video`
```
kiểm tra tham số
 → chia cảnh (AI, từng chương)
 → thuê máy (sub process gpu-rent có sẵn)
 → vẽ ảnh mẫu cho nhân vật chưa có
 → render từng chương (ảnh hoặc clip, ghép tiếng, phụ đề, nhạc)
 → lưu video, báo lại
 → huỷ máy (sub process gpu-release có sẵn)
```
- Chia cảnh chạy trước khi thuê máy. Vẽ ảnh mẫu cần GPU nên nằm sau.
- Một job = một lô: các chương đang chờ **của cùng một truyện**, để dùng chung ảnh mẫu.
- Kết quả chia cảnh lưu ở Mongo. Chạy lại không chia lại, trừ khi nội dung chương đổi.
- Máy mất giữa chừng: xin máy khác như audio (tối đa 2 máy). Chương đã lưu không chạy lại; chương đang dở render lại từ đầu.
- Chương lỗi không làm dừng cả lô.

## Chia cảnh
- AI nhận chữ của chương và các thuật ngữ (bốn loại trên) có mặt trong chương. Trả về: danh sách cảnh (đoạn chữ tương ứng, mô tả hình, thuật ngữ có mặt) và mô tả ngoại hình cho thuật ngữ chưa có.
- Các đoạn chữ của cảnh ghép lại phải đúng bằng cả chương; sai thì chạy lại bước, quá số lần thì chương FAILED.
- Gọi qua `agenttask` sang sdk, gửi `usageContext` để màn "Token đã dùng" tính được.

## Ảnh mẫu thuật ngữ
Đã chọn cách giữ hình giống nhau:

| Cách | Đánh đổi |
|---|---|
| **A. Mô tả chữ cho mọi thuật ngữ, ảnh mẫu chỉ cho đối tượng chính (đã chọn)** | Chạy trên máy 12 GB. Vật phẩm, địa điểm đi kèm chỉ giống tương đối. |
| B. Model nhận nhiều ảnh mẫu (FLUX.2 klein) | Có thể giống hơn; phải thử máy, khoảng 13 GB, vượt trần giá. |
| C. Huấn luyện riêng từng nhân vật | Giống nhất; tốn công và tiền. |

- Thuật ngữ trong `novel-translate-service` có thêm `appearance` (thẻ tả ngoại hình, tiếng Anh) và `sampleFileId`. Đây là nơi lưu duy nhất.
- Loại được vẽ: `person`, `place`, `item`, `creature`. Không vẽ `organization`, `skill`, `term`, thuật ngữ đã xoá hoặc `DEPRECATED`.
- Lần đầu xuất hiện trong video: AI viết mô tả, máy vẽ ảnh mẫu, ghi lại vào thuật ngữ, **không dừng chờ duyệt**. Giá trị người dùng đã nhập không bị ghi đè.
- Mỗi cảnh: lời tả gồm mô tả của mọi thuật ngữ có mặt. Ảnh mẫu tối đa một: đúng một người/sinh vật thì dùng của nó; không có người thì dùng của địa điểm hoặc vật phẩm chính; từ hai người/sinh vật thì không dùng và vẽ khung xa.
- Nhân vật AI thấy nhưng không có trong bảng thuật ngữ: chỉ tả bằng chữ, không lưu.
- Web, tab thuật ngữ: xem ảnh, sửa mô tả, tải ảnh của mình lên, "Vẽ lại" (xoá ảnh; ảnh mới được vẽ ở **lần tạo video kế tiếp**, không thuê máy ngay).

## Khớp hình với tiếng
- `ghép audio = có`: dùng file audio của chương do flow audio tạo. Chưa có thì chương FAILED `AUDIO_MISSING` (không tự tạo audio).
- Flow audio lưu thêm **mốc thời gian từng đoạn văn**. Worker đọc tạo tiếng từng đoạn rồi nối với khoảng nghỉ cố định, nên mốc là số đo thật: `tts-worker` trả `[{start, end}]` theo đoạn, `ai-agent-mcrs` lưu vào bản ghi audio.
- Cảnh gồm trọn một hoặc nhiều đoạn văn thì khớp đúng mốc. Một đoạn dài chia làm nhiều cảnh thì thời lượng đoạn chia đều cho các cảnh, lệch không quá độ dài đoạn.
- Phụ đề dùng cùng mốc này.
- Audio tạo trước khi có mốc: vẫn render, chia theo tỉ lệ số chữ cả chương (có thể lệch vài giây). Muốn khớp thì tạo lại audio chương đó.
- `ghép audio = không`: mỗi cảnh dài `sceneSeconds`.

## Tham số trên flow
Khai bằng `flowable:field` trong file BPMN như flow audio. **Đổi giá trị là sửa file và deploy**, chưa sửa được trên web.
| Tham số | Ý nghĩa | Mặc định đề xuất |
|---|---|---|
| `videoMode` | `motion` hoặc `still` | `still` |
| `orientation` / `resolution` | ngang, dọc; độ phân giải | ngang, 1280x720 |
| `withAudio`, `subtitles`, `bgmFileId` | ghép tiếng, phụ đề, nhạc nền | có, có, trống |
| `sceneSeconds` | độ dài cảnh khi không có tiếng | 5 |
| `style` | câu mô tả phong cách vẽ | hoạt hình |
| `machineProfile` | cấu hình máy ở `tool-mcrs`, một cho mỗi kiểu | `video-still`, `video-motion` |
| `installLimit`, `workLimit`, `machineWaitLimit`, `maxAttempts` | như audio | đo khi chạy thử |

## Hợp đồng
Giống audio, đổi tên: `POST /v1/internal/video/records`, `GET .../{id}`, `POST .../{id}/cancel`, `POST /v1/internal/video/dispatch` (job `video-dispatch` của `job-service` gọi theo lịch). Callback `{recordId, novelId, chapterId, status, fileId?, error?}`. Chỉ service account; test 401/403/2xx.

## Phải sửa ở đâu
| Nơi | Việc |
|---|---|
| `tools/tts-worker` và flow audio | trả và lưu mốc thời gian từng đoạn |
| `ai-agent-mcrs` | module video trong `gpujob`, flow `gpu-video`; `gpu_job` thêm loại việc để `gpu-rent`/`gpu-release` dùng chung |
| `tool-mcrs` | cấu hình máy đang bắt buộc có giọng đọc: thêm loại `video` không cần giọng |
| `tools/video-worker` (mới) | worker HTTP kiểu `tts-worker`: vẽ ảnh mẫu, render cảnh, ghép bằng ffmpeg |
| `novel-translate-service` | gửi yêu cầu, nhận callback, giữ trạng thái video của chương |
| `dev-tool-web` | nút "Tạo video"/"Huỷ" ở danh sách chương, trạng thái, xem và tải |
| `job-service`, Keycloak, Pinata | job mới, quyền service account (hỏi trước khi đổi); group `novel-video-<tên truyện>` |

## Chia đợt
1. **Kiểu tranh** chạy trọn từ nút bấm tới video.
2. **Kiểu chuyển động**: thêm model video và cấu hình máy.

## Rủi ro phải đo trước (thuê máy thử, hỏi trước khi thuê)
- Model nào vẽ được, giữ được mặt nhân vật theo ảnh mẫu, cần card bao nhiêu GB.
- Kiểu chuyển động: một chương dài nhiều phút gồm rất nhiều clip ngắn; thời gian và tiền thuê có thể rất lớn, và mặt nhân vật khó giữ.
- File video lớn: giới hạn tải lên của `file-mcrs` và dung lượng gói Pinata.

## Không làm trong đợt này
Duyệt cảnh hoặc duyệt ảnh mẫu, vẽ ảnh mẫu ngay ngoài luồng video, sửa tham số flow trên web, tự tạo audio, đăng video lên mạng.

## Tiêu chí nghiệm thu
| Mã | Điều kiện |
|---|---|
| AC-01 | Chọn nhiều chương của một truyện, bấm tạo: mỗi chương có trạng thái; bấm lại không tạo trùng. |
| AC-02 | Chương chưa gửi lên máy huỷ được; đang render thì 409. |
| AC-03 | Cảnh AI chia phủ hết chữ của chương, theo đúng thứ tự. |
| AC-04 | Thuật ngữ thuộc bốn loại xuất hiện lần đầu có mô tả và ảnh mẫu lưu theo truyện; lần sau dùng lại, không vẽ lại. |
| AC-05 | Video ra đúng khổ, độ phân giải, có/không tiếng, phụ đề, nhạc theo tham số. |
| AC-06 | Máy được huỷ khi không còn việc; máy hỏng thì đổi máy; chương đã xong không render lại. |
| AC-07 | API video: 401, 403, 2xx. |
| AC-08 | Web xem được trạng thái, xem và tải video, dùng được trên điện thoại. |
| AC-10 | Trên tab thuật ngữ xem được ảnh mẫu, sửa mô tả, tải ảnh lên, đặt vẽ lại; giá trị người dùng nhập không bị máy ghi đè. |
| AC-09 | Với audio có mốc, cảnh bắt đầu đúng đoạn văn của nó, lệch không quá 0,5 giây. |

## Người làm tự quyết
Tên lớp, khuôn request/response, prompt chia cảnh, model và thư viện trong worker (chốt sau khi đo).

## Nhiều ảnh mẫu theo trạng thái (cách B, người dùng chọn)

Mục này thay cho mọi chỗ ở trên nói "một ảnh mẫu" (`sampleFileId`). Tính năng chưa deploy nên không cần giữ dữ liệu cũ.

**Cách đã cân nhắc:** A, nhiều ảnh nhưng chỉ bám ảnh chính (ít việc hơn); B, mỗi ảnh một trạng thái, AI chọn theo cảnh (chọn B: nhân vật đổi trang phục, bị thương... vẽ đúng hơn; AI có thể chọn nhầm).

- Thuật ngữ bốn loại có `images: [{id, label, note?, fileId?, primary}]`, tối đa 8. `label` là tên trạng thái (tiếng Việt, ví dụ "Mặc giáp"); `note` là thẻ tiếng Anh tả phần khác so với `appearance`. Đúng một ảnh `primary` khi danh sách không rỗng.
- Thuật ngữ chưa có ảnh: lần tạo video kế tiếp vẽ một ảnh `primary` nhãn "Mặc định".
- Ảnh chưa có `fileId` là ảnh chờ vẽ: lần tạo video kế tiếp vẽ bằng `appearance` + `note`, tham chiếu ảnh `primary` để giữ khuôn mặt (độ giống chưa đo). Chỉ điền `fileId` còn trống, không đè ảnh người dùng.
- AI không tự thêm trạng thái mới; người dùng thêm trạng thái trên web (tải ảnh lên, hoặc đặt tên + mô tả rồi chờ vẽ).
- Chia cảnh: AI nhận `images: [{id, label, note}]` của từng thuật ngữ; cảnh có thể ghi `focusImageId`, phải thuộc `focusTermId`. Sai hoặc thiếu thì dùng ảnh `primary`, không làm hỏng chương.
- Render: vẫn tối đa một ảnh tham chiếu mỗi cảnh; `note` của trạng thái được chọn nối vào lời tả cảnh.
- AC-11: cảnh được AI gắn trạng thái "Mặc giáp" gửi sang worker đúng ảnh của trạng thái đó; id lạ thì gửi ảnh `primary`.
