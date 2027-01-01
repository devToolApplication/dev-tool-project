# Chapter-check E2E

- Mode: default
- API base: http://127.0.0.1:3000/novel-translate-service
- Novel: e2e-local-novel
- Chapters: e2e-local-chapter-01, e2e-local-chapter-02
- Primary flow: PASS — CHECK hai chương và boundary đạt; full E2E coverage được phân loại riêng trong summary.

## E2E-01..10

| ID | Trạng thái | Lý do |
|---|---|---|
| E2E-01 | KHÔNG CHẠY | Sẽ chạy smoke 2 chương và boundary 51/REVIEW; full E2E-01 cần batch 1/50 và >9 parts. |
| E2E-02 | KHÔNG CHẠY | API public không expose timeline read→judge→fix→verify→report. |
| E2E-03 | KHÔNG CHẠY | Không có failpoint; trạng thái bản dịch (job) kiểm riêng bằng DB, không qua API. |
| E2E-04 | KHÔNG CHẠY | Cần tạo bản dịch người dùng đồng thời; fixture/dọn dẹp không có trong API public. |
| E2E-05 | KHÔNG CHẠY | Cần fault injection cho audit/CHECK và kiểm cancel khi chạy/chờ quota. |
| E2E-06 | KHÔNG CHẠY | Cần proposal/case lệch liên chương và CHECK_FIX có dữ liệu deterministic. |
| E2E-07 | KHÔNG CHẠY | Không có model/account thử quota hoặc fault injection được cấp. |
| E2E-08 | KHÔNG CHẠY | Cần pipeline QA/MEANING/STYLE với dữ liệu MINOR chuyên biệt. |
| E2E-09 | KHÔNG CHẠY | Partial: revert (single=false, whole=true), 403 viewer, 403 no-role, 401 no-audience; chưa chạy mọi role trên từng route. |
| E2E-10 | KHÔNG CHẠY | Callback cũ=404 và REVIEW=400 đã kiểm; TRANSLATE/SCAN smoke không chạy để tránh tạo job không dọn được. |

## Ghi chú

- Không áp dụng hoặc bỏ đề xuất nào.
- Các request/response JSON trong thư mục này không ghi header `Authorization`.
- Local mode dùng fake SDK deterministic và chỉ gọi loopback; không kiểm status job nội bộ qua API reading.
- E2E-01 chạy hai chương và boundary 51/REVIEW, chưa chạy batch 1/50 hoặc giới hạn parts.
- E2E-02 chạy nhánh clean và fix, nhưng chưa đối chiếu timeline MCRS.
- E2E-03/04/05/06/07 cần failpoint, race, audit proposal liên chương hoặc quota injection chưa có trong local fake.
- E2E-08 cần pipeline QA/MEANING/STYLE và fixture MINOR riêng; chưa có trong scenario này.
- E2E-09 kiểm representative 401/403/404 và revert; chưa chạy từng role trên mọi route.
- E2E-10 kiểm callback cũ và REVIEW; smoke TRANSLATE/SCAN chưa chạy.

## Lần chạy

- novel-translate-service 4e997fa, ai-agent-mcrs 89c5f47, AI giả lập (fake SDK), Mongo/Postgres/Keycloak local. Exit 0.
- npm test: 764/764 pass.
