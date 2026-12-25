# TTS Key Pool Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `ai-agent-mcrs` trả MP3 từ chữ qua pool key Gemini xoay vòng, và web có màn quản lý secret.

**Architecture:** Khôi phục `modules/secret` trên collection `ai_agent_secret` sẵn có; `modules/tts` chọn key và đếm lượt trong `tts_key_usage`; `integrations/googletts` và `integrations/audio` giữ phần bên ngoài. Web thêm feature `ai-agent` dùng `app-list-page` và `app-drawer`.

**Tech Stack:** Java 21, Spring Boot 4.2, core lib `1.3.0`, MongoDB, `de.sciss:jump3r:1.0.5`; Angular (standalone: false), vitest.

**Spec:** `docs/superpowers/specs/2026-12-25-tts-key-pool-design.md` · mockup `docs/superpowers/mockups/secret-screen.html`

## Global Constraints

- Đọc `docs/standards/rules/be-code-structure-rules.md`, `be-keycloak-authorization-rules.md`, `fe-code-structure-rules.md`, `deployment-k8s-rules.md` trước task đầu. `CLAUDE.md` của service ghi phiên bản cũ; `pom.xml` là đúng.
- Nhánh `feature/20261225_tts_key_pool` ở `ai-agent-mcrs`, `dev-tool-web`, `server-install`. Không push `master`, không deploy, không đổi Keycloak hay cluster khi người dùng chưa đồng ý.
- Giá trị key không bao giờ nằm trong log, response, thông báo lỗi, test fixture thật hay repo. Test dùng chuỗi giả `test-key-1`.
- Không test nào gọi Google thật.
- Java: mapping tay `from`, DTO là `record`, trạng thái là `enum`, thời điểm `Instant`, `@ConfigurationProperties` (không `@Value`), method ≤ 40 dòng, ≤ 4 tham số.
- Lỗi: `NotFoundException`, `ConflictException`, `ValidationException`, `ExternalServiceException` của core với mã trong enum của module; HTTP status lấy từ `ErrorCode.status()`.
- Web: chỉ shared `app-*`, `TableConfig<T>`, `OnPush`, i18n vi và en, vùng bấm ≥ 44px trên điện thoại, chữ lỗi lấy qua `extractErrorMessage` hoặc helper tương đương của feature.
- Commit kèm hai dòng `Co-Authored-By` và `Claude-Session` của phiên.

## Review Focus

- Sai hoặc đổi khoá mã hoá: dòng cũ không giải mã được → request TTS bỏ qua key đó, đánh dấu `INVALID`, không 500 cả pool (test ở Task 4).
- Hai request cùng lúc khi key chỉ còn 1 lượt → đúng một request lấy được (Task 3).
- Sửa secret mà để trống giá trị → giữ giá trị cũ và giữ `rotation_version`, `scope_type`, `status` (Task 1).
- `keyword` có ký tự regex như `a(b` → tìm theo chữ thường, không 500 (Task 1).
- Đóng ngăn hoặc đổi dòng đang sửa → giá trị vừa gõ không còn trong form (Task 7).

---

## Repo `ai-agent-mcrs` (gốc package `com.lamld.aiAgent`)

Chuẩn bị: `git switch -c feature/20261225_tts_key_pool`; build core một lần `cd ../develop-tool-core-lib && mvn -q -DskipTests install`; `mvn -q test` phải xanh trước khi sửa.

### Task 1: Secret, mã hoá và lưu trữ

**Files:** (package `modules.secret`)
- Create: `domain/SecretErrorCode.java`, `infrastructure/{SecretCipher,SecretProperties,SecretDocument,SecretRepository}.java`, `application/{SecretService,SecretCommand,SecretView,SecretRef,SecretFilter,SecretChangedEvent}.java`
- Modify: `src/main/resources/application.yml` (`ai-agent.security.secret-key: ${AI_AGENT_SECURITY_SECRET_KEY}`)
- Test: `modules/secret/infrastructure/SecretCipherTest.java`, `modules/secret/application/SecretServiceTest.java`
- Modify: mọi `@WebMvcTest`/`@SpringBootTest` có nạp cấu hình, nếu context đòi thuộc tính mới

**Interfaces — Produces:**
- `SecretCipher.encrypt(String) : String`, `decrypt(String) : String`
- `record SecretCommand(String category, String code, String name, String secretValue, boolean enabled, String description)`
- `record SecretFilter(String category, String keyword, Boolean enabled)`
- `record SecretView(String id, String category, String code, String name, boolean enabled, String description, int rotationVersion, Instant updatedAt)` (không có giá trị)
- `record SecretRef(String id, String code, String name, boolean enabled)`
- `record SecretChangedEvent(String secretId, boolean valueChanged, boolean deleted)`
- `SecretService`: `search(SecretFilter, Pageable) : Page<SecretView>`, `categories() : List<String>`, `create(SecretCommand) : SecretView`, `update(String id, SecretCommand) : SecretView`, `delete(String id)`, `findByCategory(String) : List<SecretRef>`, `reveal(String id) : String`
- Mã lỗi: `AI_AGENT_SECRET_NOT_FOUND` 404, `AI_AGENT_SECRET_DUPLICATE` 409, `AI_AGENT_SECRET_VALUE_REQUIRED` 400, `AI_AGENT_SECRET_UNREADABLE` 500

Định dạng phải khớp `ai-agent-sdk-service/src/modules/ai-task/callbackSecretCrypto.ts`: `v1.<base64 IV 12 byte>.<base64 ciphertext+tag 16 byte>`, AES-256-GCM; khoá là base64 chuẩn của đúng 32 byte thì dùng thẳng, ngược lại lấy SHA-256 của chuỗi.

`SecretDocument` kế thừa `AuditableEntity` của `core-mongo`, `@Document("ai_agent_secret")`, field Mongo giữ nguyên: `name, category, code, secret_value, scope_type, enabled, rotation_version, description, status`; index khai đúng tên cũ `ux_ai_agent_secret_category_code` (unique), `idx_ai_agent_secret_category_name`, `idx_ai_agent_secret_code`. `scope_type`, `status` khai là `String` để không làm mất dữ liệu cũ.

- [ ] **Step 1: Viết test hỏng**

```java
// SecretCipherTest
@Test void roundTripsAndUsesV1Format()      // matches("v1\\.[A-Za-z0-9+/=]+\\.[A-Za-z0-9+/=]+"), decrypt == "test-key-1"
@Test void decryptsValueWrittenByNodeService() // fixture: tạo bằng node từ callbackSecretCrypto với khoá "unit-test-key" và chữ "test-key-1"
@Test void rejectsPlaintextAndTamperedValue()  // cả hai ném ExternalServiceException AI_AGENT_SECRET_UNREADABLE
@Test void blankKeyFailsAtStartup()            // new SecretCipher(new SecretProperties(" ")) ném IllegalStateException
// SecretServiceTest
@Test void createEncryptsAndViewHasNoValue()
@Test void createRejectsDuplicateCategoryAndCode()       // ConflictException
@Test void createRequiresValue()                         // ValidationException
@Test void updateWithBlankValueKeepsValueAndRotation()   // rotation_version, scope_type, status không đổi
@Test void updateWithValueBumpsRotationAndPublishesValueChanged()
@Test void updateIgnoresCategoryAndCode()
@Test void searchQuotesRegexInKeyword()                  // keyword "a(b" không ném lỗi
@Test void deletePublishesDeletedEvent()
```

Fixture Node: chạy `npx tsx -e` trong `ai-agent-sdk-service` gọi `encryptV1Secret("test-key-1","unit-test-key")`, dán kết quả vào test.

- [ ] **Step 2:** `mvn -q test -Dtest='Secret*Test'` → FAIL (chưa có lớp).
- [ ] **Step 3:** Viết các lớp theo Interfaces. `search` dùng `MongoTemplate` với `Pattern.quote(keyword)`, không phân biệt hoa thường, trên `code` và `name`.
- [ ] **Step 4:** `mvn -q test` → PASS toàn bộ.
- [ ] **Step 5:** Commit `feat(secret): restore encrypted secret store`.

### Task 2: API quản lý secret

**Files:**
- Create: `modules/secret/api/AiAgentSecretAdminController.java`, `modules/secret/api/request/{CreateSecretRequest,UpdateSecretRequest}.java`, `modules/secret/api/response/SecretResponse.java`
- Modify: `common/security/Permissions.java` (`ADMIN = "hasRole('AI_AGENT_ADMIN')"`, `SERVICE_OR_ADMIN = "hasAnyRole('AI_AGENT_SERVICE','AI_AGENT_ADMIN')"`)
- Test: `modules/secret/api/AiAgentSecretAdminControllerTest.java` (theo mẫu `AgentTaskInternalControllerTest`)

**Interfaces — Consumes:** `SecretService` (Task 1). **Produces:** `/v1/admin/ai-agent-secrets`:
`GET ?page&size&category&keyword&enabled` → `ApiResponse<PageResponse<SecretResponse>>`; `GET /categories` → `ApiResponse<List<String>>`; `POST`, `PUT /{id}` → `ApiResponse<SecretResponse>`; `DELETE /{id}` → `ApiResponse<Void>`.
Field giá trị tên đúng là `secretValue` (core che log theo tên field). `category`, `code`, `name` `@NotBlank` khi tạo; `name` `@NotBlank` khi sửa.
`GET /categories` là tôi thêm ngoài spec, để ô Loại có danh sách chọn.

- [ ] **Step 1: Test hỏng**

```java
@Test void requiresAuthenticationAndAdminRole()   // 401; AI_AGENT_SERVICE → 403; cho cả 5 method
@Test void listReturnsPageWithoutSecretValue()    // jsonPath("$.data.data[0].secretValue").doesNotExist()
@Test void createReturnsSavedSecretWithoutValue()
@Test void createRejectsBlankName()               // 400
```

- [ ] **Step 2:** `mvn -q test -Dtest=AiAgentSecretAdminControllerTest` → FAIL.
- [ ] **Step 3:** Viết controller, `@PreAuthorize(Permissions.ADMIN)`, `@PageableDefault` sort `category,code`.
- [ ] **Step 4:** `mvn -q test` → PASS.
- [ ] **Step 5:** Commit `feat(secret): admin API`.

### Task 3: Lượt trong ngày và chọn key

**Files:** (package `modules.tts`)
- Create: `domain/{QuotaDay,TtsKeyStatus,KeyUsage,TtsErrorCode}.java`, `infrastructure/TtsKeyUsageRepository.java`, `config/TtsProperties.java`
- Test: `modules/tts/domain/{QuotaDayTest,KeyUsageTest}.java`, `modules/tts/infrastructure/TtsKeyUsageRepositoryTest.java`

**Interfaces — Produces:**
- `QuotaDay.of(Instant) : String` (ngày theo `America/Los_Angeles`), `QuotaDay.nextReset(Instant) : Instant`
- `enum TtsKeyStatus { READY, EXHAUSTED, INVALID, DISABLED }`
- `record KeyUsage(String day, int used, boolean exhausted, boolean invalid, Instant lastUsedAt)` với `int usedOn(String today)`, `TtsKeyStatus status(boolean enabled, String today, int limit)` (thứ tự ưu tiên: DISABLED, INVALID, EXHAUSTED, READY)
- `TtsKeyUsageRepository`: `claim(Collection<String> ids, String today, int limit, Instant now) : Optional<String>`, `markExhausted(String id, String today)`, `markInvalid(String id)`, `delete(String id)`, `findAll(Collection<String> ids) : Map<String, KeyUsage>`
- `TtsProperties(int dailyLimit /*10*/, String model /*gemini-3.8-flash-tts*/, String baseUrl /*https://generativelanguage.googleapis.com*/, Duration timeout /*120s*/)` prefix `tts`

`claim`: (1) upsert bản ghi còn thiếu; (2) `updateMulti` các bản ghi `day != today` về `used=0, exhausted=false, day=today`; (3) một `findAndModify` duy nhất: `_id in ids, invalid != true, exhausted != true, used < limit`, sort `lastUsedAt` tăng, `$inc used`, `$set lastUsedAt`. Collection `tts_key_usage`, `_id` là id secret.

- [ ] **Step 1: Test hỏng**

```java
@Test void dayFollowsPacificMidnight()   // 2026-12-25T07:59Z → "2026-12-24"; 08:00Z → "2026-12-25"; nextReset(2026-12-25T07:59Z) == 08:00Z
@Test void newDayResetsUsedAndExhaustedButNotInvalid()
@Test void claimPicksLeastRecentlyUsed()
@Test void claimSkipsExhaustedInvalidAndFullKeys()
@Test void concurrentClaimsOfLastSlotGiveOneWinner()  // 20 luồng, limit 1, 1 key → đúng 1 Optional có giá trị
```

Test repository chạy trên mongod thật, `@EnabledIfEnvironmentVariable(named = "TEST_MONGODB_URI", matches = ".+")`. Máy này chưa có mongod: lấy binary bằng `npm i mongodb-memory-server` trong thư mục tạm. Không tải được thì ghi rõ trong báo cáo, không coi là đã qua.

- [ ] **Step 2:** `TEST_MONGODB_URI=mongodb://127.0.0.1:27017/tts-test mvn -q test -Dtest='QuotaDayTest,KeyUsageTest,TtsKeyUsageRepositoryTest'` → FAIL.
- [ ] **Step 3:** Viết các lớp.
- [ ] **Step 4:** Chạy lại lệnh trên → PASS, không test nào bị skip.
- [ ] **Step 5:** Commit `feat(tts): daily quota and key claim`.

### Task 4: Tạo giọng nói với xử lý lỗi

**Files:**
- Create: `modules/tts/domain/{SpeechProvider,AudioEncoder,SpeechInput,SpeechFailure,SpeechFailureKind}.java`, `modules/tts/application/{SpeechService,SpeechCommand,TtsKeyQueryService,TtsKeyView,SecretChangedListener}.java`, `modules/tts/api/{TtsSpeechController,TtsKeyAdminController}.java`, `modules/tts/api/request/SpeechRequest.java`, `modules/tts/api/response/TtsKeyResponse.java`
- Test: `modules/tts/application/{SpeechServiceTest,TtsKeyQueryServiceTest}.java`, `modules/tts/api/{TtsSpeechControllerTest,TtsKeyAdminControllerTest}.java`

**Interfaces — Consumes:** Task 1, Task 3, `Permissions`.
**Produces:**
- `record SpeechInput(String text, String voice, String style)`
- `interface SpeechProvider { String type(); byte[] synthesize(String apiKey, SpeechInput input); }` trả WAV, ném `SpeechFailure(SpeechFailureKind)`
- `enum SpeechFailureKind { DAILY_QUOTA, RATE_LIMITED, INVALID_KEY, BAD_REQUEST, UNAVAILABLE }`
- `interface AudioEncoder { byte[] toMp3(byte[] wav); }`
- `SpeechService.synthesize(SpeechCommand(String text, String voice, String style, String type)) : byte[]`
- `POST /v1/tts/speech` (`SERVICE_OR_ADMIN`) → `audio/mpeg`; `text` 1–5000, `voice` mặc định `Kore`, `style` ≤ 300, `type` mặc định `GOOGLE_TTS`
- `GET /v1/admin/tts-keys?type=GOOGLE_TTS` (`ADMIN`) → `ApiResponse<List<TtsKeyResponse>>`, `record TtsKeyResponse(String id, String code, String name, int used, int limit, TtsKeyStatus status, Instant resetAt)`
- Mã lỗi: `TTS_QUOTA_EXHAUSTED` 429 (message có thời điểm đặt lại ISO-8601), `TTS_RATE_LIMITED` 429, `TTS_NO_USABLE_KEY` 503, `TTS_PROVIDER_ERROR` 502, `TTS_BAD_REQUEST` 400, `TTS_TYPE_UNSUPPORTED` 400

Mỗi key thử tối đa một lần: id đã thử bị loại khỏi lần `claim` sau.

Test case đã duyệt: `docs/superpowers/testcases/2026-12-25-tts-key-pool-testcases.md`. Quy tắc lỗi cuối, lỗi MP3 và key bị xoá giữa chừng làm theo mục "Đã chốt" ở đó.

- [ ] **Step 1: Test hỏng** (`SpeechServiceTest`, provider và encoder giả)

```java
@Test void returnsMp3FromFirstClaimedKey()
@Test void dailyQuotaMarksExhaustedAndTriesNext()
@Test void rateLimitedTriesNextWithoutMarking()       // mọi key → TTS_RATE_LIMITED
@Test void invalidKeyIsMarkedAndTriesNext()           // mọi key → TTS_NO_USABLE_KEY
@Test void badRequestFailsWithoutTryingAnotherKey()
@Test void unavailableTriesExactlyOneMoreKey()        // 3 key → provider được gọi đúng 2 lần, TTS_PROVIDER_ERROR
@Test void unreadableSecretIsMarkedInvalidAndSkipped()
@Test void allExhaustedReportsResetTime()             // TTS_QUOTA_EXHAUSTED
@Test void noEnabledKeyGivesNoUsableKey()
@Test void unknownTypeIsRejected()
@Test void valueChangeOrDeleteClearsUsage()           // SecretChangedListener
```

Controller: 401; `TRADE_BOT_AI` → 403; `AI_AGENT_SERVICE` và `AI_AGENT_ADMIN` → 200 `audio/mpeg`; `text` rỗng, 5001 ký tự, `style` 301 ký tự → 400; `tts-keys` chỉ admin, không có giá trị key trong body.

Khi giá trị secret đổi, listener xoá bản ghi lượt, nên trạng thái `INVALID` và số lượt cùng mất. Google vẫn tính lượt của dự án; đếm lại từ 0 chỉ khiến gặp 429 rồi chuyển `EXHAUSTED`.

- [ ] **Step 2:** `mvn -q test -Dtest='SpeechServiceTest,Tts*Test'` → FAIL.
- [ ] **Step 3:** Viết service và controller.
- [ ] **Step 4:** `mvn -q test` → PASS (chưa có bean provider/encoder thì test dùng `@MockitoBean`).
- [ ] **Step 5:** Commit `feat(tts): speech API with key rotation`.

### Task 5: Adapter Google và MP3, cấu hình triển khai

**Files:**
- Create: `integrations/googletts/{GoogleTtsAdapter,GoogleTtsConfiguration}.java`, `integrations/audio/Mp3AudioEncoder.java`
- Modify: `pom.xml` (`de.sciss:jump3r:1.0.5`), `cicd/k8s/config.env` (thêm `CORS_ALLOWED_ORIGINS=https://devtool.169.58.153.62.nip.io`; dòng `CORS_ALLOW_URL` cũ không được `application.yml` đọc, bỏ), `cicd/k8s/` file mẫu secret nếu có (chỉ tên `AI_AGENT_SECURITY_SECRET_KEY`), `AGENTS.md`
- Test: `integrations/googletts/GoogleTtsAdapterTest.java` (`MockRestServiceServer`), `integrations/audio/Mp3AudioEncoderTest.java`, một test ArchUnit nếu service chưa có: `de.sciss..` chỉ được import trong `integrations`

**Interfaces — Consumes:** `SpeechProvider`, `AudioEncoder`, `TtsProperties`.

Request (đã chạy thật ngày 2026-12-25): `POST {baseUrl}/v1beta/interactions`, header `x-goog-api-key`,

```json
{"model":"gemini-3.8-flash-tts",
 "input":[{"type":"user_input","content":[{"type":"text","text":"...","annotations":[{"type":"speech_metadata","style":"..."}]}]}],
 "response_format":{"type":"audio"},
 "generation_config":{"speech_config":[{"voice":"Kore"}]}}
```

Không có `style` thì bỏ `annotations`. Audio: `steps[].content[].data` đầu tiên, base64 WAV. Dùng `RestClient.Builder` được inject.

- [ ] **Step 1: Test hỏng**

```java
@Test void sendsKeyHeaderStyleAnnotationAndReturnsWavBytes()
@Test void omitsAnnotationsWithoutStyle()
@Test void mapsErrors()  // 429 body chứa "PerDay" hoặc "per day" → DAILY_QUOTA; 429 khác → RATE_LIMITED;
                         // 401, 403, 400 chứa "API_KEY_INVALID" hoặc "API key not valid" → INVALID_KEY;
                         // 400 khác → BAD_REQUEST; 500, 503, IOException, 200 không có audio → UNAVAILABLE
@Test void failureMessageNeverContainsKey()
@Test void encodesWavTo128kbpsMonoMp3()  // WAV 1s 24kHz tạo trong test; byte đầu là frame sync hoặc "ID3"; độ dài 14–20 KB
```

- [ ] **Step 2:** `mvn -q test -Dtest='GoogleTtsAdapterTest,Mp3AudioEncoderTest'` → FAIL.
- [ ] **Step 3:** Viết adapter; encoder đọc WAV bằng `javax.sound.sampled`, mã hoá bằng `de.sciss.jump3r.lowlevel.LameEncoder`.
- [ ] **Step 4:** `mvn -q test` → PASS; khởi động service với mongod local và `AI_AGENT_SECURITY_SECRET_KEY=local-only`, gọi `/v1/tts/speech` không token → 401.
- [ ] **Step 5:** Commit `feat(tts): google tts adapter and mp3 encoder`.

## Repo `dev-tool-web` (feature `src/app/features/ai-agent`, selector `ai-`)

Mẫu để theo: `features/file` (api → store kế thừa kiểu `paged-list.store.ts` → page dùng `app-list-page` → `panels/*-form-drawer`). `apiUrl.adminAiGenerator` đã trỏ `/ai-agent-mcrs/v1/admin`, không thêm biến môi trường.

### Task 6: Model, API và store

**Files:** Create `models/secret.model.ts`, `api/secret-api.service.ts`, `stores/secrets.store.ts` và `.spec.ts` cho API, store.

**Interfaces — Produces:**
- `interface Secret { id; category; code; name; enabled: boolean; description?: string }`, `interface TtsKey { id; used: number; limit: number; status: 'READY'|'EXHAUSTED'|'INVALID'|'DISABLED'; resetAt: string }`, `type SecretRow = Secret & { tts?: TtsKey }`, `interface SecretRequest { category; code; name; secretValue?; enabled; description }`
- `SecretApiService`: `search({page,size,category?,keyword?,enabled?})`, `categories()`, `ttsKeys()`, `create(req)`, `update(id, req)`, `remove(id)`
- `SecretsStore`: `rows()` là `SecretRow[]`, `load(criteria)`, `remove(id)`, `setEnabled(row, enabled)` (PUT không gửi `secretValue`)

- [ ] **Step 1: Test hỏng:** `search gửi page,size và bộ lọc khác rỗng`; `trang có GOOGLE_TTS gọi tts-keys đúng một lần và ghép theo id`; `trang không có GOOGLE_TTS không gọi tts-keys`; `tts-keys lỗi vẫn hiện danh sách`; `setEnabled không gửi secretValue`; `phản hồi cũ về sau không đè trang mới`.
- [ ] **Step 2:** `npm run test -- --include='**/ai-agent/**'` → FAIL.
- [ ] **Step 3:** Viết theo Interfaces.
- [ ] **Step 4:** Chạy lại → PASS.
- [ ] **Step 5:** Commit `feat(ai-agent): secret api and store`.

### Task 7: Trang danh sách và ngăn form

**Files:** Create `pages/secrets/{secrets.page.ts,.html,.css,secret.form.ts}`, `pages/secrets/panels/secret-form-drawer.component.{ts,html,css}`, `.spec.ts` cho form, page, drawer.

**Interfaces — Consumes:** Task 6. **Produces:** `SecretsPage`, `SecretFormDrawerComponent` (`secret: Secret|null|undefined`, `categories: string[]`, `saved`, `closed`), `buildSecretForm(initial)`, `toSecretRequest(form)`.

Cột theo mockup: Secret (tên trên, mã dưới bằng `app-copyable-text`), Loại, Bật/tắt, Lượt hôm nay (số và thanh), Trạng thái key, Thao tác (`Tắt|Bật · Sửa · Xóa`). `mobileLayout: 'cards'`. Bộ lọc inline: ô tìm, Loại, Bật/tắt. `EXHAUSTED` hiện "Hết lượt đến HH:mm" theo giờ trình duyệt từ `resetAt`. Drawer: Loại là chọn từ `categories` cộng `GOOGLE_TTS`, có mục "Loại khác" mở ô nhập; khoá Loại và Mã khi sửa; ô giá trị có nút hiện/ẩn; `app-alert` về hạn mức theo dự án chỉ với `GOOGLE_TTS`.

- [ ] **Step 1: Test hỏng:** `tạo mới bắt buộc giá trị, sửa thì không`; `toSecretRequest bỏ secretValue khi trống`; `đóng ngăn hoặc đổi secret dựng lại form, giá trị vừa gõ mất`; `409 hiện lỗi dưới ô Mã`; `tắt và xoá gọi hộp xác nhận, từ chối thì không gọi API`; `xoá loại khác GOOGLE_TTS dùng câu cảnh báo service khác đang dùng`; `dòng không phải TTS hiện "—"`.
- [ ] **Step 2:** `npm run test -- --include='**/ai-agent/**'` → FAIL.
- [ ] **Step 3:** Viết component; kiểm `app-list-page`, `app-filter-panel`, `app-form-input` có sẵn input cần dùng trước khi thêm input mới vào shared.
- [ ] **Step 4:** Chạy lại → PASS.
- [ ] **Step 5:** Commit `feat(ai-agent): secret screen`.

### Task 8: Route, menu, i18n

**Files:** Create `ai-agent.module.ts`, `ai-agent.routes.ts`, `src/app/core/i18n/features/ai-agent.i18n.json`, `ai-agent.routes.spec.ts`, `ai-agent.i18n.spec.ts`. Modify `features/app-feature.module.ts` (`path: 'ai-agent'`), `app-shell/navigation/config/app-modules.config.ts` (module `aiAgent`, item `aiAgent.secrets`, route `/ai-agent/secrets`), `core/i18n/i18n.service.ts` (nạp file mới như `file.i18n.json`).

Route và menu dùng quyền `AI_AGENT_SECRET_WRITE`.

- [ ] **Step 1: Test hỏng:** `/ai-agent/secrets đòi AI_AGENT_SECRET_WRITE`; `mọi key trong file i18n có đủ vi và en`; `menu có mục Secret`.
- [ ] **Step 2:** `npm run test` → FAIL ở ba test mới.
- [ ] **Step 3:** Khai báo.
- [ ] **Step 4:** `npm run test` và `npm run build` → PASS.
- [ ] **Step 5:** Chụp màn bằng Playwright ở 1440 và 390 với API giả, so với mockup; không cuộn ngang ở 390.
- [ ] **Step 6:** Commit `feat(ai-agent): secret menu and route`.

## Repo `server-install`

### Task 9: Audience và khai báo secret

**Files:** Modify `platform/110-keycloak/realm/clients/dev-tool-web.yaml` (mapper `ai-agent-mcrs-audience`, `included.client.audience: ai-agent-mcrs`, cùng dạng mapper bên cạnh), `k8s-deployment/manifests/secrets/ai-agent-mcrs-secret.yaml` (thêm tên `AI_AGENT_SECURITY_SECRET_KEY`, giá trị giữ chỗ).

Role `AI_AGENT_ADMIN` đã có trong `roles/ai-agent-web.yaml`, không thêm.

- [ ] **Step 1:** `bash platform/110-keycloak/realm/merge.sh > <scratchpad>/realm.json && jq '[.clients[] | select(.clientId=="develop_tool_web") | .protocolMappers[].name]' <scratchpad>/realm.json` → có `ai-agent-mcrs-audience`.
- [ ] **Step 2:** Commit `feat(keycloak): ai-agent audience for web`.

## Lên môi trường thật (hỏi người dùng trước từng bước)

1. Thêm `AI_AGENT_SECURITY_SECRET_KEY` vào `ai-agent-mcrs-secret` trên cluster, **cùng giá trị** với `ai-agent-sdk-service`. Làm trước khi deploy: thiếu khoá thì pod mới không khởi động. Người dùng tự nhập giá trị; không đọc secret ra màn hình.
2. Thêm mapper audience trên Keycloak; gán `AI_AGENT_ADMIN` cho tài khoản quản trị.
3. Merge và build `ai-agent-mcrs`, chờ `rollout status`; hỏng thì `rollout undo`.
4. Kiểm: `https://api.169.58.153.62.nip.io/ai-agent-mcrs/v1/admin/ai-agent-secrets` không token → 401; preflight từ origin web có `Access-Control-Allow-Origin`.
5. Merge và build `dev-tool-web`; thêm key trên màn mới.
6. Gọi thử `/v1/tts/speech` **một lần** (tốn một lượt), gửi MP3 cho người dùng. Pod không ra được `generativelanguage.googleapis.com` thì báo, không tự đổi network policy.

## Đối chiếu checklist mục 12

| Nhóm | Cách plan đáp ứng |
|---|---|
| Core lib | Không thêm dependency core; `ApiResponse`/`PageResponse`, exception và mã lỗi enum theo module (Task 1–4) |
| Cấu trúc | `modules/{secret,tts}/{api,application,domain,infrastructure}`, `integrations/{googletts,audio}`; tts chỉ gọi `SecretService`, không dùng repository của secret; không lớp `…Storage` |
| Đặt tên, kích thước | Theo Global Constraints; soát ở review cuối |
| Danh sách có phân trang | `ai-agent-secrets` phân trang. `tts-keys` và `categories` trả toàn bộ: vài chục phần tử, là trạng thái pool, không phải danh sách tài nguyên |
| An toàn | Khoá qua `@ConfigurationProperties`; không log key; field `secretValue` được core che |
| Thư viện ngoài | jump3r chỉ trong `integrations/audio`, test ArchUnit; HTTP qua `RestClient.Builder` |
| Spring | Constructor injection, `Instant`, không `@Transactional` vì mỗi ghi một document |
