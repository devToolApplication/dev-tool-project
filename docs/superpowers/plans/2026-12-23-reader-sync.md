# Plan: đồng bộ dữ liệu người đọc theo tài khoản

**Spec:** `novel-convert-web/docs/superpowers/specs/2026-12-23-reader-sync-design.md` (đã duyệt).

**Mục tiêu:** người đọc đăng nhập thì tủ truyện, lịch sử đọc, số chương đã thấy, màu nền và phông đi theo tài khoản.

**Nhánh ở cả ba repo:** `feature/20261223_reader_sync`. Thứ tự: Keycloak → service → web.

## Ràng buộc

- Một API: `PUT /novel-reader-service/v1/public/me/state`, token realm `novel-reader`, `aud` = `novel-reader-service`.
- Trả `200` + `Cache-Control: no-store`; `400` vượt giới hạn; `401` thiếu/sai token; `409` sau 3 lần ghi chen.
- Giới hạn: lịch sử 50, số chương đã thấy 200, tủ 500 đã lưu + 500 đã bỏ, slug 200 ký tự, tên 300, `position` 0..1.
- Không sửa thư viện lõi. `LOG_HTTP_BODY=false`. Ingress không đổi.
- Người chưa đăng nhập không thấy gì khác.

## Trạng thái lúc viết plan

Plan này viết **sau** khi một phần code đã làm.

| Task | Trạng thái |
|---|---|
| 1. Keycloak | Đã commit, đã push (`40d4e84`), chưa áp realm |
| 2. Service | Đã commit, đã push (`effca5b`), 50/50 test pass, chưa deploy. Còn task 3 |
| 3. Chỉnh service theo checklist | Chưa làm |
| 4. Web | Code dở, **chưa commit**: 179/181 test pass, 2 lỗi lint |
| 5. Deploy và thử | Chưa làm |

## Task 1: Keycloak (`server-install`)

**Chỗ sửa:** `platform/110-keycloak/reader-realm/`.

- [x] Thêm audience mapper cho client `novel-web` trong `novel-reader.json`.
- [x] Ghi vào `README.md`.

## Task 2: Service (`novel-reader-service`)

| Package | File | Việc |
|---|---|---|
| `modules/reader/domain/model` | `ReaderState.ts` | Kiểu dữ liệu và giới hạn |
| `modules/reader/domain/policy` | `ReaderStateMergePolicy.ts` | Luật gộp, hàm thuần |
| `modules/reader/application` | `ReaderSyncService.ts` | Đọc, gộp, ghi; khoá lạc quan 3 lần |
| `modules/reader/infrastructure/persistence` | `ReaderAccount{Entity,Repository,RepositoryImpl}.ts`, `ReaderIndexes.ts` | Collection `readerAccounts`, unique `userId` |
| `modules/reader/api` | `ReaderState{Routes,Controller}.ts`, `request/ReaderStateRequest.ts` | Kiểm token, validate Zod |
| `common/config` | `ReaderAuthProperties.ts` | `READER_ISSUER_URI`, `READER_AUDIENCE`, thiếu thì không khởi động |

- [x] Test luật gộp và test HTTP (401, 400, gộp, hai máy ghi cùng lúc).
- [x] Code, `config.env`, `.env.example`, README.

## Task 3: Chỉnh service theo checklist (rule Node.js mục 14.3)

- [ ] `infrastructure/persistence`: thêm `created_at`, `updated_at`, `created_by`, `updated_by` bằng `AuditFields` (hiện chỉ có `updatedAt`).
- [ ] `api/response`: thêm `ReaderStateResponse.from`, không trả thẳng domain.
- [ ] `application`: thêm unit test cho `ReaderSyncService` với repository giả, gồm trường hợp 409.
- [ ] Chạy lại `test`, `typecheck`, `lint`, `build`, `arch:check`.

## Task 4: Web (`novel-convert-web`)

| Package | Việc |
|---|---|
| `core/sync` | `reader-state.ts` (luật gộp), `sync.service.ts` (lúc nào gửi, đăng xuất, đổi tài khoản) |
| `core/storage` | Store có `marks()`, `replace()`, báo khi người đọc đổi; khoá `nr.shelf-log.v1`, `nr.prefs-at.v1` |
| `core/auth` | `id`, `accessToken()`, `currentToken()`, `beforeSignOut` |
| `shared/layout`, `features/shelf`, `core/i18n` | Câu cảnh báo đăng xuất, mô tả trang Tủ truyện |
| `server.ts` | Proxy `PUT` kèm `Authorization` |

- [x] Viết test và code bản đầu.
- [ ] Sửa 2 test hỏng. Nguyên nhân nghi ngờ (chưa xác nhận): `SyncService` không gỡ listener `pagehide`, `visibilitychange` khi bị huỷ, nên service của test trước vẫn chạy. Gỡ bằng `DestroyRef`.
- [ ] Sửa 2 lỗi lint trong `sync.service.spec.ts`.
- [ ] Thêm test cho `server.ts`: chỉ đúng đường `me/state` nhận `PUT`.
- [ ] Chạy `ng test`, `typecheck`, `lint`, `build`, e2e; commit và push.

## Task 5: Deploy và thử (chỉ làm khi bạn bảo)

- [ ] Áp realm (`apply.sh`), kiểm tra token có `aud`.
- [ ] Deploy service, rồi web.
- [ ] Hai trình duyệt cùng tài khoản: lưu và bỏ truyện, đọc dở một chương rồi mở ở bên kia.

## Đối chiếu checklist review

| Mục | Kết quả |
|---|---|
| Chia theo nghiệp vụ, `domain` thuần | Đạt (`arch:check` pass) |
| Dùng lại core lib | Đạt: `JwtValidator`, lỗi, envelope của core |
| Field audit Mongo, `XxxResponse.from` | Chưa đạt, task 3 |
| Test application | Chưa đạt, task 3 |
| Router tạo bằng `secureRoutes` | **Ngoại lệ:** người đọc ở realm khác, route tự kiểm token |
| Test 401/403/2xx | Chỉ có 401 và 2xx: người đọc không có role nên không có 403 |
| `npm run test` 100% (CLAUDE.md) | Service đạt; web chưa, task 4 |

## Chỗ tự quyết

- Client bằng thời điểm thì giữ bản ở máy; server bằng thời điểm thì lấy bản gửi lên.
- Máy đã có cài đặt đọc nhưng chưa từng ghi thời điểm: coi như `at` = 0.
- Rời trang chỉ bắt `pagehide`.
