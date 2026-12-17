# Trade Bot — tạo setup thủ công trên giao diện (thiết kế)

Ngày: 2026-12-15. Trạng thái: chờ duyệt. Phạm vi: `web/dev-tool-web` là chính; backend chỉ bổ sung nếu bước kiểm tra phát hiện thiếu.

## 1. Ý định

Hiện chỉ AI mới soạn được setup (nút "Explore idea" ở danh sách setup, "AI draft" ở danh sách rule). Chủ dự án muốn **tự cấu hình setup ngay trên giao diện**, gồm cả cây điều kiện vào lệnh (rule), để thử ý tưởng nhanh và kiểm soát từng tham số mà không phải chờ AI hay gõ JSON.

## 2. Hiện trạng đã kiểm

- Backend đã đủ API: `POST /v1/setups`, `POST /v1/setups/validate`, `POST /v1/setups/preview`, `POST /v1/rules`, `POST /v1/rules/validate`, `POST /v1/rules/preview`.
- Frontend đã có `setups-api.service.ts` (`createSetup`, `validateSetup`) và `rules-api.service.ts` (`createRule`, `validateRule`, preview) nhưng **không màn hình nào gọi `createSetup`/`createRule`**. Trang chi tiết setup có `json-config-editor` (tab json/tree/preview).
- `GET /v1/catalog/rule-types` trả JSON Schema tham số của 19 bộ đánh giá; `GET /v1/catalog/exit-types` trả khoảng min/max/step của SL, TP, thoát theo thời gian, guards.
- Rule là cây 5 loại nút: nút đơn (`evaluator` + `params` + `timeframe`), nhóm `AND/OR`, `NOT`, chuỗi (`steps` có `alias`, `withinBars`), tham chiếu (`ref` + `version` + `paramOverrides`). Setup nhận `rule` là map (cây inline) hoặc nút có `kind`.
- Quyền tạo: `Permissions.DRAFT_WRITE` = `TRADE_BOT_ADMIN` hoặc `TRADE_BOT_AI`.

## 3. Mục tiêu / không mục tiêu

Mục tiêu
- Trang "Tạo setup" dựng form đầy đủ: thông tin chung, cây điều kiện, entry, SL/TP, trailing, chốt lời từng phần, thoát theo thời gian, guards, hạn tín hiệu, `liveParams`.
- Form sinh từ catalog (schema), không hard-code tham số từng bộ đánh giá.
- Kiểm tra và xem trước trước khi lưu; lưu thành bản nháp rồi đi qua quy trình duyệt sẵn có.
- Tab JSON đồng bộ hai chiều với form.
- Nhân bản từ setup/rule có sẵn rồi sửa.
- Chạy tốt trên mobile.

Không mục tiêu
- Không sửa quy trình duyệt/kích hoạt, không đổi mô hình dữ liệu setup/rule.
- Không thêm bộ đánh giá hay loại thoát lệnh mới.
- Không cho tạo qua đường nào khác ngoài `POST /v1/setups` và `POST /v1/rules`.

Anti-goal: form cho phép lưu setup mà backend không chấp nhận, hoặc "sửa hộ" dữ liệu người dùng nhập (No-Fallback: lỗi phải hiện nguyên văn theo đường dẫn, không tự điền giá trị).

## 4. Ràng buộc

- Tuân `AGENTS.md`: chỉ dùng `app-*` trong `shared/ui` (không `<table>` thô, không import `primeng/*`, không `::ng-deep`), Signals + `@if/@for (track)`, token `var(--app-*)`, i18n đủ `vi` và `en`, mobile-first (`grid-cols-1 sm:grid-cols-2`, footer `flex-col-reverse sm:flex-row`).
- Unit test `npm test` 100% pass và có Playwright e2e (Chromium) cho luồng tạo.
- Không hard-code danh sách bộ đánh giá hay khoảng giá trị: lấy từ catalog; thiếu catalog thì báo lỗi, không dùng dữ liệu giả.
- Mỗi thành phần ≤ 400 dòng; chia component theo `docs/standards/rules/fe-code-structure-rules.md`.

## 5. Các hướng đã cân nhắc

1. **Form dựng từ catalog** (chọn). Nhiều việc nhất, nhưng không cần biết JSON và tự cập nhật khi backend thêm bộ đánh giá.
2. Trình sửa JSON có gợi ý theo schema. Nhanh nhất nhưng vẫn phải gõ tay cấu trúc cây, đúng điều đang gây bất tiện.
3. Chỉ nhân bản rồi sửa. Nhanh cho "giống cái cũ đổi vài số", không dựng được từ đầu. Được đưa vào làm bước cuối của hướng 1.

Chủ dự án chọn hướng 1.

## 6. Thiết kế

### 6.1 Màn hình
Route `setups/new` (và `setups/new?from=<code>@<version>` khi nhân bản). Nút "Tạo thủ công" cạnh "Explore idea" ở danh sách setup, chỉ hiện khi có quyền. Trang gồm các khối thu gọn được:
1. **Chung**: code, hướng (LONG/SHORT), khung kích hoạt, instrument (chọn từ danh sách instrument), hạn tín hiệu (`signalExpiryBars`).
2. **Điều kiện vào lệnh**: trình dựng cây (6.2).
3. **Vào và thoát lệnh**: entry; SL (SWING/FACT/ATR); TP (RR/SWING/ATR/FACT); trailing; chốt lời từng phần; thoát theo thời gian; guards. Trường và giới hạn lấy từ `exit-types`.
4. **Live params** (nếu catalog/spec cho phép).
Thanh dưới: Kiểm tra, Xem trước, Lưu nháp; tab "JSON".

### 6.2 Trình dựng cây điều kiện
**Cách hiển thị (chủ dự án yêu cầu thêm thư viện cho dễ nhìn):** cây điều kiện có hai chế độ xem, chung một đối tượng nháp.
- **Sơ đồ (mặc định)**: nút nối vẽ bằng thư viện đồ thị, đọc từ trái sang phải, nhóm tô màu (AND xanh, OR vàng, NOT đỏ), có thu phóng, tự sắp xếp, bản đồ thu nhỏ. Bấm nút để sửa tham số ở thanh dưới. Mockup: kiểu C.
- **Danh sách**: cây gọn kiểu A (mỗi điều kiện một câu, sửa ở bảng bên). Dùng trên mobile, vì sơ đồ kéo thả khó dùng trên màn nhỏ.
- Mỗi điều kiện luôn hiển thị thành một câu tiếng Việt, có ô "Đọc thành câu" tóm tắt cả cây.

- Cây hiển thị thụt lề, mỗi nút có thanh hành động: thêm con, đổi loại, xoá, nhân bản, lên/xuống.
- Nút đơn: chọn bộ đánh giá (lọc theo concept), khung thời gian, form tham số sinh từ JSON Schema (number có min/max, enum, boolean, string; trường bắt buộc đánh dấu rõ). Hỗ trợ `allOf/if/then` mà schema `PRICE_MA` dùng.
- Nhóm: AND/OR. NOT: một con. Chuỗi: danh sách bước có `alias`, `withinBars`. Tham chiếu: chọn rule đang active + version, chỉnh `paramOverrides` theo schema của rule được tham chiếu.
- Có thể lưu riêng cây thành rule (`POST /v1/rules`) hoặc để inline trong setup.

### 6.3 Mô hình trạng thái
Một store tín hiệu (`manual-setup.store.ts`) giữ **một đối tượng nháp** có kiểu (không phải chuỗi JSON). Form chỉnh đối tượng này; tab JSON hiển thị bản tuần tự hoá và, khi người dùng sửa JSON hợp lệ, thay đối tượng nháp. JSON lỗi cú pháp thì giữ nguyên nháp và báo vị trí lỗi (tái dùng `checkJsonSyntax`). Chuyển đổi nháp ↔ body gọi API nằm trong mapper viết tay, có test.

### 6.4 Kiểm tra, xem trước, lưu
- Kiểm tra tự động (debounce) và theo yêu cầu qua `validate`; lỗi theo đường dẫn được gắn vào đúng ô/nút của cây (đường dẫn như `rule.children[1].params.period`), lỗi không gắn được thì liệt kê ở đầu trang.
- Xem trước gọi `preview` hiện có (tái dùng `rule-preview.store`).
- Lưu nháp gọi `createSetup`; thành công thì chuyển tới trang chi tiết setup. Lưu không thành công: giữ nguyên nháp, hiện lỗi từ backend, không thử lại âm thầm.
- Rời trang khi nháp chưa lưu: dùng `unsaved-changes.guard` có sẵn.

### 6.5 Quyền
Giữ `TRADE_BOT_ADMIN` (và AI) tạo được, **không đổi backend**. Frontend ẩn nút và chặn route khi thiếu quyền, nhưng quyền thật vẫn do backend kiểm. *Lựa chọn của tôi, chủ dự án chưa trả lời; mở cho `OPERATOR` là thay đổi riêng ở `Permissions.DRAFT_WRITE` kèm test 401/403.*

### 6.6 Nhân bản
Từ trang chi tiết setup/rule: nút "Nhân bản" mở `setups/new?from=...`, nạp spec vào nháp, đổi `code` rỗng để người dùng đặt mới.

## 7. Thứ tự giao việc (mỗi bước chạy được, có test)
1. Khung trang + khối Chung + khối Vào/thoát lệnh + kiểm tra/lưu (chưa có cây: rule chọn từ rule active đã có bằng tham chiếu).
2. Spike thư viện sơ đồ (mục 8), rồi trình dựng cây điều kiện (nút đơn, nhóm, NOT) ở chế độ danh sách và sơ đồ, form sinh từ schema.
3. Chuỗi và tham chiếu + `paramOverrides`.
4. Tab JSON hai chiều + xem trước.
5. Nhân bản + lưu cây thành rule riêng.
Mỗi bước kèm unit test, e2e cho luồng chính, i18n vi/en.

## 8. Việc để người xây quyết (đã đặt mặc định)
- Thư viện vẽ sơ đồ (chủ dự án chọn thêm thư viện): đề xuất `ngx-vflow` 3.0.1 (Angular-native, dùng Signals; `peerDependencies` ghi rõ `@angular/core` `^20 || ^21 || ^22`, khớp Angular 22.3.3 của dự án; khoảng 2 MB giải nén). Phương án thay: `@foblex/flow` 19.5.0 (peer `>=17.3`, lớn hơn, khoảng 4 MB). **Kết quả spike (2026-12-15): ĐẠT, chốt `ngx-vflow` 3.0.1.** (1) cài và dựng 7 nút + 6 cạnh dưới Angular 22.3.3, test và `ng build` đều qua; (2) bundle: chunk lười riêng 141,89 kB thô / 35,56 kB gzip, bundle khởi động tăng khoảng 4,7 kB gzip (390,62 → 395,37 kB) vì adapter nạp bằng `import()`; (3) toạ độ do `layoutTree` tự viết cấp, thư viện chỉ vẽ; (4) nút dựng bằng `role=button` + `tabindex=0`, Enter/Space chọn nút, thư viện tự cho focus bằng bàn phím; (5) màu và viền lấy từ `var(--app-*)` ngay trong template nút/cạnh, `--v-focus` gán `var(--app-primary)`. Chưa đo bằng trình duyệt thật trong spike; e2e Task 10 kiểm ở 375px và 1440px. Theo mục 12 của `fe-code-structure-rules.md`: bọc thành `app-condition-diagram` trong `shared/ui/patterns/condition-diagram/` với adapter riêng (chỉ adapter import thư viện), input/output dùng kiểu của dự án, màu lấy từ token `var(--app-*)`, PR ghi lý do và kích thước bundle.
- Bộ render form tham số từ JSON Schema: tự viết nhỏ cho tập kiểu catalog dùng (number, integer, boolean, string, enum, `allOf/if/then`), không thêm thư viện cho phần này.
- Kéo-thả sắp xếp: mặc định chỉ nút lên/xuống (đủ dùng trên mobile, ít rủi ro a11y).
- Backend có chấp nhận mọi tổ hợp mà form cho nhập hay không: kiểm ở bước 1 bằng test hợp đồng với `validate`; khác biệt thì ghi lại và sửa form, không nới backend.

## 9. Rủi ro
- Schema `PRICE_MA` có `allOf/if/then` (tham số phụ thuộc `mode`): bộ render phải xử lý, nếu sót sẽ cho nhập tổ hợp bị backend từ chối. Có test cho từng bộ đánh giá trong catalog thật (đọc từ mock đúng hình dạng).
- Cây sâu trên mobile khó nhìn: mobile dùng chế độ danh sách (kiểu A), thu gọn nút, giới hạn thụt lề, cuộn ngang bị cấm.
- Thư viện sơ đồ: chưa xác nhận tự sắp xếp dạng cây, a11y bàn phím, theo token màu và chế độ tối; spike ở bước 2 của mục 7. Không đạt thì lùi về chỉ dùng chế độ danh sách.
- Hai nguồn sự thật (form và JSON): giải bằng một đối tượng nháp duy nhất (6.3).
