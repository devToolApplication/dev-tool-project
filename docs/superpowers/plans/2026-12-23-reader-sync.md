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

## Trạng thái

Plan này viết sau khi một phần code đã làm. Task 1–4 đã xong. Task 5 đã deploy, còn phần thử đăng nhập thật.

| Task | Commit | Kiểm tra |
|---|---|---|
| 1. Keycloak | `server-install` `40d4e84` | đã thêm mapper vào realm đang chạy |
| 2–3. Service | `novel-reader-service` `2374974`, image `2374974-3` | 54/54 test, typecheck, lint, build, arch:check |
| 4. Web | `novel-convert-web` `6ad73ac`, image `6ad73ac-8` | 182/182 test, typecheck, lint, build, e2e 69 pass / 7 bỏ qua |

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

- [x] `infrastructure/persistence`: thêm `created_at`, `updated_at`, `created_by`, `updated_by` bằng `AuditFields` (hiện chỉ có `updatedAt`).
- [x] `api/response`: thêm `ReaderStateResponse.from`, không trả thẳng domain.
- [x] `application`: thêm unit test cho `ReaderSyncService` với repository giả, gồm trường hợp 409.
- [x] Chạy lại `test`, `typecheck`, `lint`, `build`, `arch:check`.

## Task 4: Web (`novel-convert-web`)

| Package | Việc |
|---|---|
| `core/sync` | `reader-state.ts` (luật gộp), `sync.service.ts` (lúc nào gửi, đăng xuất, đổi tài khoản) |
| `core/storage` | Store có `marks()`, `replace()`, báo khi người đọc đổi; khoá `nr.shelf-log.v1`, `nr.prefs-at.v1` |
| `core/auth` | `id`, `accessToken()`, `currentToken()`, `beforeSignOut` |
| `shared/layout`, `features/shelf`, `core/i18n` | Câu cảnh báo đăng xuất, mô tả trang Tủ truyện |
| `server.ts` | Proxy `PUT` kèm `Authorization` |

- [x] Viết test và code bản đầu.
- [x] Sửa 2 test hỏng. Nguyên nhân: `SyncService` không gỡ listener `pagehide`, `visibilitychange` khi bị huỷ, nên service của test trước vẫn chạy. Gỡ bằng `DestroyRef`.
- [x] Sửa 2 lỗi lint trong `sync.service.spec.ts`.
- [x] Kiểm `server.ts` bằng cách chạy web thật nối service thật (200, 401, đường khác 404). Không có unit test vì `server.ts` không nạp riêng được.
- [x] Không ghi lại dữ liệu khi tab khác đăng xuất trong lúc chờ (có test).
- [x] Chạy `ng test`, `typecheck`, `lint`, `build`, e2e; commit và push.

## Task 5: Deploy và thử

- [x] Thêm audience mapper cho `novel-web`.
- [x] Deploy service, rồi web. Request RAM của service hạ từ 512Mi xuống 256Mi vì node không đủ chỗ cho rollout.
- [ ] Hai trình duyệt cùng tài khoản: lưu và bỏ truyện, đọc dở một chương rồi mở ở bên kia.

Rollback: service `954d9cf-1`, web `5fe9b6f-7`. Job `novel-reader-service` đang trỏ nhánh tính năng, merge xong thì trả về `main`.
Job web đã trả về `main`, nên build `main` trước khi merge sẽ làm mất phần đồng bộ.

## Đối chiếu checklist review

| Mục | Kết quả |
|---|---|
| Chia theo nghiệp vụ, `domain` thuần | Đạt (`arch:check` pass) |
| Dùng lại core lib | Đạt: `JwtValidator`, lỗi, envelope của core |
| Field audit Mongo, `XxxResponse.from` | Đạt |
| Test application | Đạt |
| Router tạo bằng `secureRoutes` | **Ngoại lệ:** người đọc ở realm khác, route tự kiểm token |
| Test 401/403/2xx | Chỉ có 401 và 2xx: người đọc không có role nên không có 403 |
| `npm run test` 100% (CLAUDE.md) | Đạt ở cả service và web |

## Chỗ tự quyết

- Client bằng thời điểm thì giữ bản ở máy; server bằng thời điểm thì lấy bản gửi lên.
- Máy đã có cài đặt đọc nhưng chưa từng ghi thời điểm: coi như `at` = 0.
- Rời trang chỉ bắt `pagehide`.
