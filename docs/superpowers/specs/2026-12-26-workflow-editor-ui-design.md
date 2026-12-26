# Màn chỉnh luồng bằng sơ đồ BPMN ở dev-tool-web: thiết kế

Trạng thái: đã duyệt 2026-12-26. Bản vẽ tham chiếu: `mockups/2026-12-26-workflow-editor/` (đã được xem và chọn làm mẫu).

## 1. Mục đích

Luồng dịch một chương đang viết cứng trong `novel-translate-service`. Muốn đổi thứ tự bước, số lượt sửa hay đường đi khi không đạt thì phải sửa code. Đích cuối: `ai-agent-mcrs` chạy luồng bằng Flowable, người dùng tự đổi luồng trên web, người mới vào cũng làm được.

Việc này chia chặng. **Tài liệu này chỉ cho chặng giao diện**, làm trước theo yêu cầu. Máy chạy luồng và API phía máy chủ là chặng sau, có thiết kế riêng.

## 2. Mục tiêu

- Xem và sửa luồng bằng sơ đồ chuẩn BPMN (bpmn.js): thấy rõ mỗi kết quả đi tới bước nào, kể cả khi quá số lượt sửa.
- Cấu hình từng khối bằng câu hỏi tiếng Việt, không phải thuộc tính BPMN.
- Thêm khối mới ở một service thì web tự hiện, không sửa code web.
- Luồng sai thì không phát hành được, lỗi nói bằng câu dễ hiểu và đánh dấu đúng khối.
- Nhiều khối, nhiều model vẫn dễ tìm.

## 3. Ngoài phạm vi

- Flowable, API phía `ai-agent-mcrs`, đổi `novel-translate-service`.
- Màn theo dõi lượt chạy.
- Tạo luồng mới, nhân bản, xoá, đổi tên luồng.
- Lịch sử phiên bản và quay lại bản cũ.
- Cấu hình model thật cho từng vai trò.

## 4. Điều không được xảy ra

- Người dùng tưởng đã phát hành trong khi chưa có gì chạy theo luồng đó.
- Phát hành được một luồng mà máy chạy không hiểu (phần tử BPMN chưa hỗ trợ, đường không có điều kiện, vòng lặp vô hạn).
- Mất chỉnh sửa vì rời trang hoặc vì người khác lưu đè.

## 5. Các cách đã cân nhắc

| Cách | Đổi lại |
|---|---|
| A. File BPMN nằm trong repo, đổi thì deploy | ít việc nhất; đổi luồng vẫn phải qua code |
| B. A + tải file BPMN lên để phát hành | không deploy; vẫn phải vẽ bằng công cụ ngoài, người mới khó làm |
| **C. Sửa ngay trên web (đã chọn)** | tự đổi được, người mới làm được; nhiều việc nhất |

## 6. Màn hình

Module menu mới **Quy trình** (`/workflow`), feature `features/workflow`.

**Danh sách luồng** (`/workflow/flows`): tên, bản đang chạy, có nháp chưa phát hành hay không, lần sửa cuối.

**Chỉnh một luồng** (`/workflow/flows/:key`):

```
┌ Tên luồng · trạng thái      [Hoàn tác] [Bỏ nháp] [Lưu nháp] [Xem file BPMN] [Phát hành] ┐
│ KHỐI CÓ SẴN   │  Sơ đồ bpmn.js                          │ Thông tin khối đang chọn     │
│ [tìm khối]    │  thanh công cụ và bảng nút chuẩn        │  làm gì · cần gì · tạo ra gì │
│ ▸ Dịch        │  (chú thích tiếng Việt)                 │  tên, model, lỗi thì sao     │
│ ▸ Ghi nhớ     │                                         │  xong bước này thì sao       │
├───────────────┴─────────────────────────────────────────┴──────────────────────────────┤
│ ✓ Sơ đồ chạy được   /   Chưa phát hành được: <các lỗi>                                  │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

- **Khối có sẵn:** chia nhóm, tìm gõ không dấu cũng ra. Kéo vào sơ đồ, thả đè lên dây thì chèn vào giữa.
- **Thanh công cụ chuẩn:** giữ nguyên. Khối kéo từ đây chưa có việc thì ô bên phải hỏi "Khối này làm việc gì?".
- **Ô bên phải:**
  - Khối việc: mô tả, Cần có, Tạo ra, tên trên sơ đồ.
  - Khối dùng AI: "AI nào làm bước này?" (vai trò model, có ô tìm, mặc định đứng đầu) và "Gọi AI bị lỗi thì sao?" (thử lại 0, 1, 3 lần rồi dừng và báo).
  - Khối có một đường ra: "Bước tiếp theo → Chạy xong thì chuyển sang".
  - Khối dẫn vào ô rẽ nhánh: "Xong bước này thì sao?", mỗi trường hợp một dòng "Nếu “…” → chuyển sang", kể cả trường hợp quá lượt; dưới là số lượt sửa (1 tới 10).
- **Phát hành:** hộp xác nhận, ghi rõ "Chương đang chạy giữ bản cũ, chương mới dùng bản này".
- **Màn hẹp:** từ 1280px ba cột. Từ 768px tới 1279px danh sách khối và ô thông tin mở dạng ngăn kéo. Dưới 768px chỉ xem (chạm khối để đọc thông tin), không sửa. Không cuộn ngang toàn trang.

## 7. Khai báo khối

Web không biết gì riêng về việc dịch. Mọi thứ về một khối việc đến từ danh sách khối:

| Trường | Ý nghĩa |
|---|---|
| `key`, `service`, `group` | định danh và nhóm |
| `name`, `description` | chữ hiển thị, có `vi` và `en` |
| `kind` | việc máy làm (service task) hoặc chờ người (user task) |
| `needs` | những thứ phải có trước, ví dụ "bản dịch đã đạt" |
| `gives` | những thứ khối tạo ra |
| `revokes` | những thứ khối làm mất hiệu lực. "Dịch chương" và "Sửa theo góp ý" làm mất "bản dịch đã đạt", nên phải chấm hoặc duyệt lại |
| `outcomes` | các kết quả rẽ nhánh, mỗi kết quả có nhãn và có thể tạo ra thêm thứ riêng. Trống nghĩa là chỉ có một đường ra |
| `usesAi`, `defaultModelRole` | có hỏi model và cách xử lý lỗi hay không |

`needs`, `gives` cũng là dòng "Cần có", "Tạo ra" trên màn hình. Kết quả "Bị chặn" (AI từ chối) có ở mọi khối dùng AI. Không nối nó thì mặc định là dừng và báo người, như hiện nay. Khối không có `outcomes` mà muốn tự xử lý "Bị chặn" thì đặt ô rẽ nhánh sau nó với hai đường "Xong" và "Bị chặn". Khối có `outcomes` thì bắt buộc có ô rẽ nhánh ngay sau.

Khối điều khiển có sẵn trong web: Bắt đầu, Rẽ nhánh, Còn lượt sửa?, Dừng và báo người, Xong.

## 8. Kiểm tra trước khi phát hành

Là hàm thuần trên mô hình đồ thị của dự án (không dính kiểu của bpmn.js). Máy chủ kiểm lại khi phát hành.

1. Đúng một điểm bắt đầu.
2. Khối nào cũng có đường đi tới; trừ điểm kết thúc, khối nào cũng có đường đi ra.
3. Chỉ ô rẽ nhánh có nhiều đường ra. Mỗi đường có một điều kiện, không trùng, đủ mọi `outcomes` của khối việc đứng trước ("Bị chặn" được bỏ trống). Khối có `outcomes` mà không nối vào ô rẽ nhánh là lỗi.
4. Vòng lặp nào cũng đi qua ô "Còn lượt sửa?".
5. Mọi thứ trong `needs` của một khối đã được tạo ra, và chưa bị `revokes`, trên **mọi** đường dẫn tới nó. Luồng có `endNeeds` (luồng dịch: "bản dịch"), kiểm ở mọi điểm "Xong".
6. Không còn khối trống chưa chọn việc.
7. Chỉ dùng phần tử được hỗ trợ: start event, end event, service task, user task, exclusive gateway, sequence flow, text annotation. Thứ khác kéo vào được (thanh công cụ chuẩn) nhưng chặn phát hành, báo "máy chạy luồng chưa hỗ trợ".
8. Khối hoặc vai trò model mà luồng đang dùng không còn trong danh sách thì chặn phát hành.

## 9. Dữ liệu

Luồng lưu dạng BPMN 2.0 XML. Cấu hình nằm ở thuộc tính mở rộng `dt:` (khối: `block`, `modelRole`, `retry`, `maxRounds`; dây: `when`). Web không ghi gì riêng của Flowable; máy chủ đổi sang dạng chạy được lúc phát hành.

API phía web cần (`ai-agent-mcrs`, `/v1/admin`, bọc `BaseResponse`), chặng máy chủ sẽ làm theo:

| API | Trả về / nhận |
|---|---|
| `GET /workflow-blocks` | danh sách khối (mục 7) |
| `GET /workflow-model-roles` | `key`, `name`, `hint` |
| `GET /workflows` | `key`, `name`, `publishedVersion`, `hasDraft`, `updatedAt` |
| `GET /workflows/{key}` | `xml` (nháp nếu có, không thì bản đang chạy), `publishedVersion`, `hasDraft`, `revision`, `startGives` (thứ có sẵn lúc bắt đầu, ví dụ "câu gốc"), `endNeeds` |
| `PUT /workflows/{key}/draft` | nhận `xml`, `revision`; 409 nếu người khác đã lưu trước |
| `DELETE /workflows/{key}/draft` | bỏ nháp |
| `POST /workflows/{key}/publish` | nhận `revision`; trả `version`, hoặc 422 kèm danh sách `elementId`, `message` |

### Bản thử khi chưa có máy chủ

Cờ `workflowMock` trong environment (cùng kiểu `tradeBotMock` đang có) chọn nguồn dữ liệu thử: các khối dịch, luồng dịch hiện tại, nháp lưu trong trình duyệt. Có dải báo "Bản thử, chưa chạy thật"; nút Phát hành khoá và nói lý do. Bản thử không bao giờ dùng để thay khi API thật lỗi.

## 10. Ràng buộc

- Theo `docs/standards/rules/fe-code-structure-rules.md`: chỉ `app-*`, token màu cả sáng và tối (kể cả màu sơ đồ), i18n `vi` + `en`, mobile-first, có spec và E2E ở 375px và 1440px.
- bpmn.js chỉ được import trong `shared/ui/patterns/bpmn-editor/`; input, output dùng kiểu của dự án.
- Giữ logo bpmn.io trên sơ đồ (điều kiện giấy phép).
- Quyền dùng loại đã có: xem cần `AI_AGENT_READ`, sửa và phát hành cần `AI_AGENT_WORKFLOW_WRITE`.

## 11. Để người làm tự quyết

Tên và cách chia component, giao diện cụ thể giữa store và component sơ đồ, phiên bản bpmn.js (bản vẽ dùng 18.33.1), cách dựng ngăn kéo.

Code "Workflow Studio" cũ (trước commit `86cba5c7` của dev-tool-web) chỉ để tham khảo, không khôi phục.

## 12. Tôi tự chọn, cần xem lại

1. Luồng chọn **vai trò** model, không chọn tên model.
2. Bản thử bật cả trên web thật cho tới khi có máy chạy luồng.
3. Điện thoại chỉ xem, không sửa.
4. Chặng này chưa có tạo luồng mới và quay lại bản cũ.
5. Lưu nháp bằng nút bấm, có cảnh báo khi rời trang.
