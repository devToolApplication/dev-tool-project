# Tradebot E2E — Marketdata local run

## Thông tin lần chạy

| Trường | Giá trị |
|---|---|
| Ngày, múi giờ | 2026-12-06, Asia/Bangkok |
| Người chạy | lamld (test account) |
| Máy/OS và PowerShell | Windows; Windows PowerShell 5.1.19041.6456; Java 21.0.9 |
| Môi trường | Service local; MongoDB trên K8s qua port-forward; WireMock local; MD-034 gọi Binance thật |
| Database E2E | `trade-bot-mcrs-e2e-marketdata` |
| Profile / mock đang dùng | `mvnw spring-boot:run`; WireMock `127.0.0.1:8089` cho case giả; Binance thật chỉ MD-034 |
| `MD_RUN_REAL_BINANCE` | `true` chỉ trong MD-034; các case khác dùng mock |
| Browser và version (nếu UI) | N/A |

### Commit

| Repo | Branch | Commit SHA |
|---|---|---|
| `services/trade-bot-mcrs` | `feature/20261202_tradebot_service` | `2adbd0f0fb5b57167689d2a612135666cab84095` |
| Các repo khác | N/A | Không chạy trong lượt T02 này |

### Token claim đã kiểm tra

Không lưu JWT hoặc credential. Token test phát từ client tạm `tradebot-e2e-test`, audience có `trade-bot-mcrs`; client, group và role tạm đã được gỡ sau khi chạy.

| Vai trò | `azp` | `aud` | Role liên quan |
|---|---|---|---|
| VIEWER | `tradebot-e2e-test` | `trade-bot-mcrs` | `TRADE_BOT_VIEWER` |
| OPERATOR | `tradebot-e2e-test` | `trade-bot-mcrs` | `TRADE_BOT_OPERATOR`, VIEWER |
| ADMIN | `tradebot-e2e-test` | `trade-bot-mcrs` | `TRADE_BOT_ADMIN`, OPERATOR, VIEWER |
| AI | `tradebot-e2e-test` | `trade-bot-mcrs` | `TRADE_BOT_AI` |
| SERVICE | `tradebot-e2e-test` | `trade-bot-mcrs` | `TRADE_BOT_SERVICE` |
| JOB | N/A | N/A | Không dùng trong T02 local |

## Kết quả từng test case

| TC | Kết quả | Bằng chứng (lệnh + response rút gọn / ảnh / log) | Bug / ghi chú |
|---|---|---|---|
| MD-001 | PASS | Tạo listed BTCUSDT: HTTP 201, exchange `TRADING`. | |
| MD-002 | PASS | Tạo archive-only OLDUSDT: HTTP 201, exchange `NOT_LISTED`, historyStart lấy từ archive. | |
| MD-003 | PASS | XYZUSDT không có trong exchangeInfo/archive: HTTP 404. | |
| MD-004 | PASS | Tạo symbol trùng: HTTP 409. | |
| MD-005 | PASS | Các request thiếu/blank symbol, source hoặc active: HTTP 400; field lần lượt đúng `symbol`, `symbol`, `source`, `active`. | |
| MD-006 | PASS | PATCH phí/trượt giá/tag: HTTP 200; dữ liệu cập nhật, state READY giữ nguyên. | |
| MD-007 | PASS | Deactivate/reactivate READY và reactivate NEW: HTTP 200; READY/data được giữ, NEW vẫn NEW. | |
| MD-008 | PASS | Trang bắt đầu từ 0, trang tiếp theo rỗng; size lớn được chặn; status/active/source sai trả 400 với field đúng. | |
| MD-009 | PASS | Đọc instrument đã có HTTP 200; ID lạ HTTP 404 `INSTRUMENT_NOT_FOUND`. | |
| MD-010 | FAIL | Admin tạo 201 và PATCH 200; VIEWER/AI/OPERATOR/SERVICE bị chặn, gồm SERVICE PATCH 403 `COMMON_403`. Request không token trả 401 nhưng body rỗng, thiếu `COMMON_401`. | Resource server trả 401 trước error envelope. |
| MD-011 | FAIL | VIEWER/AI/OPERATOR/ADMIN đọc list/detail 200; SERVICE 403. Không token đọc list và detail trả 401 body rỗng, thiếu `COMMON_401`. | Cùng lỗi envelope 401. |
| MD-012 | BLOCKED | Resync OPERATOR/ADMIN trả 202; archive slot close 100 được ghi đè thành 101, `n=96`, `rev` tăng 0→1. Backfill API tail chưa được xác nhận đến READY trước khi dừng service. | Phần enqueue/overwrite đạt; trạng thái hoàn tất chưa xác minh. |
| MD-013 | FAIL | CSV hợp lệ và MIXED trả 200; CSV lỗi bị từ chối. Import cho instrument ID không tồn tại lại trả 200 và ghi candle. | Cần trả 404 `INSTRUMENT_NOT_FOUND` và không ghi dữ liệu. |
| MD-016 | PASS | Lỗi checksum lần 5 chuyển state sang ERROR, attempts=5; resync OPERATOR trả 202 và reset attempts. | |
| MD-018 | PASS | Sync lặp trả 200; candle không nhân đôi, `n=2`, `rev=0`; lastError được xử lý. | |
| MD-019 | PASS | Batch sync trả 5 kết quả; timeout được ghi riêng, WireMock ghi nhận 2 lần thử cho RETRYUSDT và SLOWUSDT. | |
| MD-020 | PASS | 429 trả 503; retry ngay không gửi request mới; sau Retry-After, sync thành công và tổng request là 2. | |
| MD-022 | PASS | Tỷ lệ lỗi 1/5 trả 200 với lỗi coin riêng; 2/5 trả 503 `TRADE_BOT_DEPENDENCY_UNAVAILABLE`. | |
| MD-025 | FAIL | `instruments:[]` trả 400 field `instruments`; ID lạ 404; source không hỗ trợ 400 field `source`. Source mismatch trả 400 `COMMON_400`, field `instruments[0]`. | Mong đợi `INSTRUMENT_SOURCE_MISMATCH`. |
| MD-030 | PASS | Live single/batch phân biệt stale/fresh; ID lạ 404; ids rỗng/thiếu bị validate; chưa có live trả stale=true. | |
| MD-032 | FAIL | SERVICE gọi tick 2 lần trả 200; sync BTC OK, inserted=0, `scan=null`; VIEWER/AI/OPERATOR/ADMIN 403, không token 401. Response không có `idempotencyKey`/`jobRunId` như testcase yêu cầu. | Testcase yêu cầu field trong response nhưng plan chỉ yêu cầu ghi header vào MDC; cần đồng bộ contract/test. |
| MD-033 | FAIL | `/actuator/health` và `/actuator/prometheus` trên cổng 8081 đều trả 401 body rỗng khi không token. | Mong đợi HTTP 200 không cần token. |
| MD-034 | PASS | Guard `MD_RUN_REAL_BINANCE=true`, DB riêng. Tạo BTCUSDT 201, active PATCH 200; backfill READY, 2.880 slot/31 bucket, lastError=null. Đối chiếu 3 trang Binance: 2.880 nến khớp OHLCV với tolerance `1e-8`, không thiếu/thừa/sai. Service sync 200; 24 mẫu live cách 5 giây có 24 `updatedAt` khác nhau, stale=false; last candle đóng được ghi. | Máy không có `pwsh`; chạy cùng comparator logic bằng Windows PowerShell 5.1 tương thích, không sửa script trong repo. |
| MD-035 | FAIL | VIEWER/AI/OPERATOR/ADMIN đọc single và batch 200, stale=false; SERVICE 403. Không token trả 401 body rỗng, thiếu `COMMON_401`. | |
| MD-036 | FAIL | SERVICE và ADMIN sync 200; VIEWER/AI/OPERATOR 403. Không token trả 401 body rỗng, thiếu `COMMON_401`. | |
| MD-037 | PASS | Omitted/null `instruments` chọn coin active của source; với fixture chỉ có một coin active, sync trả đúng một kết quả. | |
| MD-042 | PASS | PATCH/resync instrument không tồn tại đều trả 404 `INSTRUMENT_NOT_FOUND`. | |
| MD-046 | PASS | CSV ISO-8601 trả 200; timestamp off-grid và duplicate trả 400 `CSV_INVALID`, field `row[3]`; bucket không đổi. | |
| MD-047 | PASS | `from` thiếu/sai/tương lai trả 400; inactive/BACKFILLING trả 409; READY/ERROR/NEW trả 202; ngày trước historyStart được clamp đúng. | |
| MD-050 | PASS | Thiếu file 400 `COMMON_400` field `file`; file rỗng 400 `CSV_INVALID` field `file`; plain text 400 `CSV_INVALID` field `row[1]`. | |

## Tổng kết theo ưu tiên

| Ưu tiên | Tổng case | PASS | FAIL | BLOCKED | SKIPPED |
|---|---:|---:|---:|---:|---:|
| P0 | 10 | 4 | 5 | 1 | 0 |
| P1 | 18 | 16 | 2 | 0 | 0 |
| P2 | 2 | 1 | 1 | 0 | 0 |
| **Tổng** | **30** | **21** | **8** | **1** | **0** |

## Lỗi cần theo dõi

| Mã bug / ticket | TC liên quan | Mức độ | Mô tả ngắn | Trạng thái |
|---|---|---|---|---|
| TBD | MD-010, MD-011, MD-032, MD-035, MD-036 | P0/P1 | Request không token trả HTTP 401 body rỗng, thiếu error envelope `COMMON_401`. | Cần sửa/đánh giá |
| TBD | MD-013 | P0 | CSV import cho instrument không tồn tại vẫn ghi dữ liệu. | Đã sửa: trả `INSTRUMENT_NOT_FOUND` trước khi parse/upsert; B1 unit test xác nhận. |
| TBD | MD-025 | P1 | Source mismatch trả sai mã lỗi/field. | Cần sửa |
| TBD | MD-032 | P1 | Response thiếu `idempotencyKey`/`jobRunId`; testcase và plan chưa thống nhất. | Cần chốt contract |
| TBD | MD-033 | P2 | Actuator management port yêu cầu token, trái testcase probe nội bộ. | Cần sửa/đánh giá |
| TBD | MD-012 | P0 | Chưa xác nhận backfill resync hoàn tất đến READY. | Chạy lại sau khi giới hạn fixture phù hợp |

## Xác minh sau sửa

> Phần trên giữ nguyên kết quả lần chạy 30 case ban đầu. Các kết quả dưới đây là kiểm tra lại sau khi sửa code.

| Hạng mục | Kết quả |
|---|---|
| Core starter | `mvnw -pl core-starter -am test`: 35 test PASS, 0 lỗi. Actuator được cho phép không token chỉ trên management port khác API port. |
| Trade bot service | `mvnw test`: 266 test, 0 failure, 0 error, 1 skip (`BinanceKlineProviderLiveTest`, cần bật live profile); lần chạy sau thay đổi B1. |
| E2E service | `MarketDataE2ETest`: PASS trên Mongo K8s, DB tạm riêng `trade-bot-mcrs-e2e-d3d4`; backfill đạt `READY`, management health/prometheus không cần token, actuator trên API port trả 404. |
| 401 envelope | Request API thiếu token hiện trả `COMMON_401`; `ControllerSecurityTest` và `PipelineInternalControllerTest` xác nhận envelope. |
| Nguyên nhân 401 body rỗng lần đầu | Khả năng cao service lúc chạy T02 nạp `core-starter:1.0.0` cũ từ `~/.m2`: artifact đó được ghi ngày 2026-12-05. Source `ApiAuthenticationEntryPoint` vốn đã ghi envelope; core được build/cài lại lúc 14:57 ngày 2026-12-06, sau đó test mới xác nhận `COMMON_401`. Lần chạy đầu không lưu dependency tree hoặc class origin, nên đây là nguyên nhân có xác suất cao chứ chưa chứng minh tuyệt đối. Trước lần E2E sau, build/cài core và restart service. |
| D3 | Bỏ nhánh xử lý list rỗng; HTTP validation dùng `Size`, các lỗi parse/source mismatch dùng `typeMismatch`. `CandleSyncRequestTest` + `ControllerSecurityTest`: 16 test PASS; full suite phía trên chạy sau sửa: 264 PASS, 0 lỗi, 1 skip. |
| L1 | Core validator chỉ nhận `PUBLIC_ROUTES` bắt đầu bằng `/v1/public/`; từ chối `/v1/internal/pipeline/tick`, `/v1/*/tick`, `/actuator/**`, `/**`, path traversal dạng thường/mã hóa, matrix path và dấu gạch chéo ngược. Sau khi thêm ca encoded traversal và matrix path, `core-common` + `core-starter`: 53 test PASS; service `ControllerSecurityTest` + `PipelineInternalControllerTest`: 12 test PASS. |
| A1–A3 | Coverage tính theo toàn khoảng; `syncState` update field riêng, thời gian dùng `$max`; refresher đổi DELISTED có điều kiện và backfill kết thúc theo `deliveryDate`. Nhóm targeted `SeriesQualityCheckerTest`, `InstrumentRepositoryImplTest`, `ExchangeInfoRefresherTest`, `BackfillProcessorTest`, `CandleSyncCommandServiceTest`: 32 test PASS. |
| B1 | CSV import kiểm instrument trước khi parse; mặc định `FILL_MISSING_ONLY`, chỉ `force=true` dùng `OVERWRITE`; audit `CANDLE_IMPORT_CSV` lưu metadata/count sau khi ghi thành công. Chế độ fill-only invalidate series cache. Targeted `DayBucketTest`, `CandleCommandServiceTest`, `CandleImportCommandServiceTest`, `InstrumentAdminControllerTest`: 36 test PASS; full service suite: 266 PASS, 0 failure/error, 1 skip. E2E chưa chạy lại sau thay đổi B1. |
| MD-013 | Unit test xác nhận instrument không tồn tại ném `INSTRUMENT_NOT_FOUND` trước khi parse/ghi CSV; không gọi upsert. |
| MD-025 | Unit test xác nhận `OKX:BTCUSDT` trả `INSTRUMENT_SOURCE_MISMATCH`, field `instruments[0]`. |
| MD-032 | Response có `jobRunId`; `Idempotency-Key` không nằm trong response theo signal spec. Testcase đã được đồng bộ. |
| MD-012 resync | Chưa chạy lại bước resync tail của case thủ công. E2E xác nhận backfill ban đầu tới `READY`, không thay cho xác minh resync. |

## Dọn dẹp và trạng thái cuối

- Đã xoá BTC instrument/candles/live của MD-034 khỏi DB E2E và đặt các instrument còn lại inactive.
- Đã gỡ client, group, realm role và membership Keycloak tạm tạo cho lần chạy này.
- Local service đang chạy lại với WireMock tại `127.0.0.1:8089`; Mongo port-forward tại `127.0.0.1:27018`.
- Không lưu password, token, client secret hoặc URI có credential trong file này.
