# Luồng dịch: chấm hai vòng (nghĩa, rồi văn)

Ngày: 29/12/2026. Trạng thái: đã duyệt ngày 30/12/2026. Dựng trên màn thiết kế trong `2026-12-29-ai-task-designer-design.md`.

## Mục tiêu

Tách "đúng nghĩa" khỏi "đọc hay", để mỗi lượt chấm chỉ soi một việc. Bản dịch cuối không còn câu dịch từng chữ, thuật ngữ và xưng hô hợp hoàn cảnh.

## Cách làm đã cân nhắc

| Cách | Được | Mất |
|---|---|---|
| **A. Hai vòng nối tiếp, vòng văn tự soát nghĩa câu vừa sửa (đã chọn)** | Sơ đồ đi thẳng, mỗi vòng đếm riêng | Bước chấm văn phải làm thêm một việc |
| B. Sửa văn xong quay lại chấm nghĩa | Chắc nghĩa nhất | Tốn lượt gọi AI, vòng lồng nhau |
| C. Một vòng chấm cả hai | Ít lượt gọi nhất | Không tách hai giai đoạn như yêu cầu |

## Luồng

```
Dịch chương
→ Chấm sát nghĩa ──chưa đạt──► còn lượt (<3)? ─► Sửa nghĩa ─► Chấm sát nghĩa
→ Chấm văn ───────chưa đạt──► còn lượt (<3)? ─► Sửa văn ───► Chấm văn
→ Thuật ngữ và tóm tắt → Xong
```

- **Đã chốt:** mỗi vòng sửa tối đa 3 lần. Lần chấm thứ tư vẫn chưa đạt thì **dừng, báo người**.
- Một trong hai bước chấm trả `blocked` thì dừng, báo người.
- Mỗi AI Task có sự kiện "AI Quota Refresh" của riêng nó (mục cuối).

## Bước chấm sát nghĩa (khối mới `meaning`, prompt `translation.meaning`)

So từng câu với câu gốc. Bắt: thiếu hoặc thừa ý, sai người, việc, số, đơn vị, đảo nghĩa, nhầm người nói người nghe, trái fact `CONFIRMED`, không theo ghi chú của người duyệt. **Không** bắt lỗi văn.

## Bước chấm văn (khối mới `style`, prompt `translation.style`)

Được xem cả câu gốc, bản dịch, thuật ngữ, quan hệ, văn phong, quy tắc truyện. Bắt:

- Không dùng thuật ngữ `APPROVED`; trái quy tắc truyện hoặc mục văn phong do người đặt.
- Xưng hô không hợp cảnh hoặc quan hệ, sai giới tính, đổi cách xưng khi cảnh không đổi. **Không** ép theo bảng `addressRules`.
- Câu còn dịch từng chữ: giữ trật tự câu gốc, từ không đi được với nhau, thành ngữ dịch từng chữ, từ đệm thừa.
- Câu có cách viết tốt hơn: `note` trích chỗ gượng và viết lại trọn câu.
- Với câu vừa sửa (`changedSegmentIds`): còn đúng nghĩa câu gốc không.

AI tự sửa theo góp ý, không chờ người.

**Đạt hay chưa:** giữ quy tắc hiện có. Có lỗi `BLOCKER` hoặc `MAJOR` thì chưa đạt; chỉ có `MINOR` (sắc thái) thì đạt và không sửa. *(Claude đề xuất, để vòng văn không sửa mãi vì gợi ý nhỏ.)*

## Sửa

Dùng lại khối `fix` và prompt `translation.fix`, đặt hai lần trong flow. Sửa theo góp ý của bước chấm gần nhất. Bổ sung vào prompt: sửa văn không được đổi nghĩa.

## Thuật ngữ và tóm tắt (khối mới `terms`, prompt `translation.terms`)

**Đã chốt:** bước cuối gợi ý bổ sung thuật ngữ mới, cập nhật thuật ngữ cũ và tóm tắt chương, trong một lượt gọi AI.

- Thuật ngữ mới ở trạng thái chờ duyệt.
- Đề nghị cập nhật áp cho cả thuật ngữ đã duyệt và chưa duyệt, vào hàng chờ; người duyệt mới đổi.
- Tóm tắt chương lưu như hiện nay. Tới mốc hồi thì viết thêm tóm tắt hồi trong cùng lượt đó. *(Claude đề xuất, để tóm tắt hồi không bị mất.)*

**Flow mới không còn ghi:** văn phong do AI gợi ý, thể loại, quan hệ nhân vật và xưng hô, sự kiện. Dữ liệu đã có và phần người nhập vẫn dùng khi dịch và chấm, nhưng sẽ không được AI bổ sung theo chương mới. Các khối cũ vẫn còn, đặt lại vào flow được nếu cần.

## Thay đổi theo service

| Service | Việc |
|---|---|
| `novel-translate-service` | Khối `meaning`, `style`, `terms` và workflow riêng cho mỗi khối; báo cáo chấm lưu riêng theo vòng để lượt chấm lại không đọc nhầm lỗi của vòng kia; nhãn dữ liệu `meaning-ok` (cho ra bởi `meaning`, cần cho `style`), `passed` chỉ do `style` cho ra; dịch lại thì mất cả hai; `fix` được đặt 2 lần (đang giới hạn 1); `terms` cần `passed`; cho đề xuất cập nhật thuật ngữ chưa duyệt |
| `ai-agent-mcrs` | Ba prompt mới; `round` đếm riêng theo từng gateway |
| `dev-tool-web` | Bỏ cột và tab "Ghi nhớ", bỏ menu ghi nhớ ở màn đọc (chỉ còn nút chạy lại bước cuối khi chưa xong); nhận tên bước mới |

Khối `qa` và prompt `translation.qa` **giữ nguyên** để flow bản cũ và lượt đang chạy không đổi hành vi. Flow mới được phát hành thành bản mới từ màn thiết kế.

## AI Quota Refresh

- Mỗi AI Task nối từ biên lỗi tới một sự kiện chờ ghi **model cần chờ** (tự điền theo AI Task, chọn khác thì cảnh báo), rồi dây quay lại đúng bước đó.
- `ai-agent-mcrs` hỏi SDK mỗi 1 phút. Model dùng được thì đánh thức mọi lượt đang chờ model đó. SDK chỉ trả lời, không tự đánh thức.
- Chờ quá 8 ngày thì lượt dừng, ghi lý do chờ quá hạn.
- Lỗi khác hết quota thử lại trong AI Task, không qua sự kiện này.
- Giới hạn: quota SDK đang lưu tính theo tài khoản, không theo model.

Mục này thay cho phần chờ model trong spec màn thiết kế.

**Cập nhật 30/12:** cơ chế job chờ (`2026-12-30-job-model-wake`) đã đáp ứng việc chờ quota và chạy tiếp đúng bước, dùng một sự kiện chờ chung. Đợt này không vẽ sự kiện riêng cho từng AI Task.

## Không làm

- Không tự duyệt thuật ngữ.
- Không đổi flow bản 1, 2 và các lượt đang chạy.

## Cần kiểm khi làm

- Nhãn hiển thị tiến trình ở translate service và web có nhận khối mới không.
- Khi đạt ngay, mỗi chương gọi AI 4 lần (dịch, hai lượt chấm, thuật ngữ và tóm tắt), ít hơn 6 lần hiện nay. Tối đa 8 lượt chấm và 6 lượt sửa.
