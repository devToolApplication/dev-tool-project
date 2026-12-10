# Review T02 marketdata: trạng thái sau khi sửa (2026-12-05)

Phạm vi: `10-marketdata.md` (55 case, MD-001..MD-055), `02-test-data.md`, `99-traceability.md`, `01-local-environment.md`, đối chiếu spec `marketdata.md` và plan P0.
File này thay các danh sách rời trong `REVIEW-test-cases-2026-12-04.md` (vòng 2, 3, blocker) và `REVIEW-spec-mismatch-2026-12-05.md`; hai file đó giữ làm lịch sử.

## 1. Kết luận

- **Nội dung test đã khớp spec.** Mọi lệch đã nêu ở các vòng trước đều được sửa trong test, trừ các bước cần sửa theo D1, D2, D4 (mục 3).
- **Chưa chạy được.** Code marketdata chưa có tầng `application`, `api` và `integrations`. Đây là blocker chính, không nằm ở tài liệu test.
- Test chia 25 case `repo` và 30 case `local`.

## 2. Đã xử lý (đã kiểm trong file hiện tại)

| Việc | Kết quả |
|---|---|
| R1 here-string seed thiếu `'@` | Đã sửa |
| R2 `curl.exe` mất dấu nháy kép trên PowerShell 5.1 | `01-local-environment.md` yêu cầu PowerShell 7.3+ và có bước kiểm `{"a":1}` |
| R3 T0 | Có `00-README.md`, `01-local-environment.md`, `RUN-LOG-TEMPLATE.md`, `scripts/` |
| A1 `src=IMPORT` | Spec §7.2 đã thêm; MD-013 có bước `MIXED` |
| A2 chuẩn hoá symbol (MD-004) | Bỏ assert chuẩn hoá, chỉ còn 409 |
| A3 validate (MD-005) | Chốt trong spec 2026-12-05 và test khớp |
| A4 `limit` (MD-017) | Đổi thành `limit<100` |
| A5 `historyStart` (MD-024) | Thêm ngày `2026-12-01` trước `historyStart` |
| A6 H1 (MD-031) | Có `h1WithOneConfirmedGapIsIncomplete` |
| B1 MD-022 | Assert `EXTERNAL_SERVICE_FAILED` và `BACKFILL_FAILED` |
| B3 `syncState.lastError` (MD-019/020/021) | Đổi thành "ghi giá trị thực tế vào run log" |
| R4–R12 | MD-030 có 3 bước, MD-015 một lệnh `mvn`, MD-014 chuyển `repo`, MD-033 tách và có MD-055, MD-034 có script so sánh, MD-044 có tên test, MD-016 sửa vai trò |
| C1–C4 | Có MD-051 (dòng archive sai), 052 (header, micro giây), 053 (max pages), 054 (weight 80%) |
| Quyết định 1–7 | Đã ghi vào spec §10.2, §10.3, §10.6 và plan Task 6–8 (nhật ký dòng 8, 9) |
| Mã thành công | MD-006, 007, 029 dùng 200; MD-001, 002, 010 dùng 201; resync 202 |
| Traceability | `99-traceability.md` có MD-051..MD-055 |

## 3. Quyết định đã chốt 2026-12-05 (spec, plan và nhật ký đã ghi; test chưa sửa)

| # | Quyết định | Test phải sửa (chi tiết ở nhật ký dòng 10–12) |
|---|---|---|
| D1 | `ids` rỗng → 400 field `ids`; ID lạ → 404 `INSTRUMENT_NOT_FOUND`; coin chưa có live → `stale=true` | MD-030 bước 2, 3, thêm một bước |
| D2 | Audit action resync = `INSTRUMENT_RESYNC` | MD-012 bước 5, MD-047 bước 6 |
| D3 | Không assert mã con `data.errors[].code` | giữ nguyên MD-005 |
| D4 | Sync lẻ lỗi ghi `syncState.lastError` và `lastSyncAt`; thành công đặt `lastError=null` | MD-019, 020, 021, 022; thêm assert `lastError=null` |

Còn lại về tài liệu: giao agent sửa các test nêu trên, rồi cập nhật "Câu hỏi mở" 4 và 5 của `10-marketdata.md`.

## 4. Còn lại về code và môi trường (chặn chạy)

| # | Blocker | Chặn | Cách gỡ |
|---|---|---|---|
| B1 | Marketdata mới có `domain/` và `infrastructure/persistence/`; chưa có `application/`, `api/`, `integrations/binance` | Mọi case | Làm plan P0 Task 1 → 13 |
| B2 | `application.yml` còn `one-indexed-parameters: true` | MD-008 | Đổi `false` (đã ghi trong plan Task 6) |
| B3 | `pom.xml` pin core `0.0.41`; `0.0.44` đã có trong `~/.m2` | MD-005, 008, 047, 050 | Nâng tạm lên `0.0.44`; plan yêu cầu `1.0.0` |
| B4 | Chưa có property ghi đè URL archive/S3 và WebSocket, chưa có `application-e2e.yml` | Case `local` dùng archive hoặc WS | Thêm property ở plan Task 5, 10 rồi tạo profile |
| B5 | Keycloak dev chưa có client `develop_tool_web`, group, user test | Case `local` cần token | Provision theo plan realm |

Không chặn T02: `tradebot-mcp`, `environment.tradeBotMock`, README Secret.

## 5. Câu hỏi mở trong `10-marketdata.md` cần cập nhật

- Câu 1 (stack chưa đủ) và câu 6 (core 0.0.41) sẽ hết hiệu lực khi B3, B4, B5 xong; xoá hoặc đổi trạng thái khi đó.
- Câu 4 và 5 đóng khi D1, D2 được chốt.

## 6. Thứ tự đề xuất

1. Giao agent sửa test theo D1, D2, D4 (nhật ký dòng 10–12).
2. B3 → B2 → B1 (plan P0 Task 1–13). Sau mỗi task chạy các case `repo` tương ứng.
3. B4 rồi B5.
4. Chạy 30 case `local` theo `00-README.md`, ghi vào bản sao `RUN-LOG-TEMPLATE.md`.
5. MD-034 (Binance thật) chạy cuối, chỉ khi `MD_RUN_REAL_BINANCE=true`.
