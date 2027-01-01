# Chapter-check E2E

- Mode: default
- API base: https://api.169.58.153.62.nip.io/novel-translate-service
- Novel: 81edfaf5-de53-485d-8c5a-26670ded7e70
- Chapters: 9034951.html, 9034952.html
- Primary flow: FAIL — Poll quá 45 phút cho batch af7abb8a-044e-484b-a124-a166fa360e05

## E2E-01..10

| ID | Trạng thái | Lý do |
|---|---|---|
| E2E-01 | FAIL | Poll quá 45 phút cho batch af7abb8a-044e-484b-a124-a166fa360e05 |
| E2E-02 | KHÔNG CHẠY | API public không expose timeline read→judge→fix→verify→report. |
| E2E-03 | KHÔNG CHẠY | Không có failpoint; trạng thái bản dịch (job) kiểm riêng bằng DB, không qua API. |
| E2E-04 | KHÔNG CHẠY | Cần tạo bản dịch người dùng đồng thời; fixture/dọn dẹp không có trong API public. |
| E2E-05 | KHÔNG CHẠY | Cần fault injection cho audit/CHECK và kiểm cancel khi chạy/chờ quota. |
| E2E-06 | KHÔNG CHẠY | Cần proposal/case lệch liên chương và CHECK_FIX có dữ liệu deterministic. |
| E2E-07 | KHÔNG CHẠY | Không có model/account thử quota hoặc fault injection được cấp. |
| E2E-08 | KHÔNG CHẠY | Cần pipeline QA/MEANING/STYLE với dữ liệu MINOR chuyên biệt. |
| E2E-09 | KHÔNG CHẠY | Đã kiểm 401 không token cho GET/POST và 404; thiếu viewer/403 và audience sai để hoàn tất ma trận quyền. |
| E2E-10 | KHÔNG CHẠY | Callback cũ=404 và REVIEW=400 đã kiểm; TRANSLATE/SCAN smoke không chạy để tránh tạo job không dọn được. |

## Ghi chú

- Không áp dụng hoặc bỏ đề xuất nào.
- Các request/response JSON trong thư mục này không ghi header `Authorization`.
- trạng thái bản dịch (job) kiểm riêng bằng DB, không qua API. API chỉ đối chiếu `reading.state` là trạng thái chương trước/sau review.
- Partial assertions: E2E-01 kiểm 51/REVIEW; E2E-09 kiểm no-token/404; E2E-10 kiểm callback cũ/REVIEW. Job status không có trong API reading và cần đối chiếu DB riêng.
- E2E-03, E2E-04, E2E-05, E2E-07 cần fault injection/quota/DB cleanup nên không chạy trên môi trường deploy này.
- E2E-06 và E2E-08 cần dữ liệu deterministic hoặc endpoint seed không có trong API public.
- E2E-10 chỉ kiểm callback cũ và `kind: REVIEW`; smoke TRANSLATE/SCAN không chạy để tránh tạo dữ liệu không dọn được.

## Lỗi dọn dẹp

- Poll quá 45 phút cho batch af7abb8a-044e-484b-a124-a166fa360e05

## Nguyên nhân (Claude kiểm bằng DB)

- Hàng đợi đầy 20/20: 19 chương TRANSLATE chờ MODEL_UNAVAILABLE từ 2026-12-31 (trước deploy) và 1 MEMORY. CHECK chưa hề bắt đầu, bản dịch không đổi.
- Không rollback: chưa thấy lỗi do bản mới làm kẹt. Luồng soát chưa chạy được trên môi trường thật.
- Lỗi lộ ra: huỷ đợt để check ở RUNNING (đã sửa ở local, UT-37).
- Image lúc chạy: novel-translate-service 03285ef-44, dev-tool-web f490301-157, ai-agent-mcrs fec52cf-211. Hai luồng translation.check/audit được publish tay.
