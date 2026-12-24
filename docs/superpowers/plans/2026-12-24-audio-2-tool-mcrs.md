# Audio 2: tool-mcrs — cấu hình máy, thuê, huỷ, kiểm mỗi phút

**Goal:** Một máy mỗi `llmType`, tự huỷ khi không dùng.
**Spec:** §5.1. Hợp đồng: `2026-12-24-audio-0-overview.md`.
**Chạy:** `npm run typecheck && npm test && npm run build`. Repo giữ port ở `domain/port` (quy ước sẵn có).

Package: `src/modules/tts-rental/{api,application,domain/{model,policy,port},infrastructure/persistence}`,
`src/common/port/`, `src/integrations/{vast,tts-worker,tls}`.

### Task 1: Đưa cipher ra dùng chung
**Files:** chuyển `modules/credential/domain/{port/FieldCipher.ts,type/EncryptedField.ts}` → `common/port/`; sửa import.
- [ ] Test hiện có vẫn xanh. Commit.

### Task 2: Cấu hình máy (`TtsProfile`)
**Files:** `modules/tts-rental/{domain/model/TtsProfile.ts, domain/port/TtsProfileRepository.ts,
application/{TtsProfileCommandService,TtsProfileQueryService}.ts, infrastructure/persistence/{TtsProfileEntity,MongoTtsProfileRepository}.ts,
api/{TtsProfileRoutes,TtsProfileController}.ts, api/request/TtsProfileRequest.ts, api/response/TtsProfileResponse.ts}`,
`testing/InMemoryTtsProfileRepository.ts`, `common/security/Permissions.ts`, `common/error/ToolErrorCode.ts`, `app.ts`, `main.ts`.
**Produces:**
```ts
type TtsProfile = { llmType: string; name: string; image: string; installScript: string; env: Record<string,string>;
  diskGb: number; gpuNames: string[]; maxPricePerHour: number; port: number; installMinutes: number;
  idleMinutes: number; maxLifetimeMinutes: number; voices: string[]; batchSize: number; gpuBatch: number; enabled: boolean };
```
Mặc định: port 8443, installMinutes 15, idleMinutes 2, maxLifetimeMinutes 240, batchSize 8, gpuBatch 32.
Giới hạn: `llmType` `^[a-z0-9-]{2,40}$` duy nhất; script ≤ 8000 ký tự (body service tối đa 16kb); batchSize 1..50;
env không nhận tên khớp `/KEY|TOKEN|SECRET|PASSWORD/`; `voices` ≥ 1.
Route: `/v1/admin/tts-profiles[/:llmType]` (xem `TOOL_VIEWER|ADMIN`, ghi `TOOL_ADMIN`, có audit);
`GET /v1/internal/tts-profiles` (`TOOL_SERVICE`).
Lỗi mới: `TOOL_16 TTS_PROFILE_NOT_FOUND 404`, `TOOL_17 TTS_PROFILE_CONFLICT 409`.
- [ ] Test đỏ: CRUD + 401/403/2xx từng route; từng giới hạn → 400; trùng → 409. → cài đặt → xanh → commit.

### Task 3: Vast — tìm offer, thuê, liệt kê có ip/cổng
**Files:** `common/port/GpuMarket.ts`, `integrations/vast/VastMachineProvider.ts` (+test)
**Produces:**
```ts
interface GpuMarket {
  findOffers(q: { gpuNames: string[]; maxPricePerHour: number; diskGb: number }): Promise<{ id: number; gpuName: string; pricePerHour: number }[]>;
  rent(offerId: number, spec: { image: string; installScript: string; env: Record<string,string>; port: number; diskGb: number; label: string }): Promise<{ instanceId: number } | 'TAKEN'>;
  instances(): Promise<{ id: number; label: string | null; status: MachineStatus; endpoint: { host: string; port: number } | null }[]>;
  destroy(id: number): Promise<void>;   // 404 coi như đã huỷ
}
```
- Offer: `POST /api/v0/bundles/` `{verified:{eq:true}, rentable:{eq:true}, num_gpus:{eq:1}, gpu_name:{in}, dph_total:{lte}, direct_port_count:{gte:1}, order:[["dph_total","asc"]], type:"on-demand", allocated_storage, limit:10}`.
- Thuê: `PUT /api/v0/asks/{id}/` `{client_id:"me", image, env:{...env,"-p <port>:<port>":"1"}, price:null, disk, label, runtype:"args", args:["bash","-lc",installScript], cancel_unavail:true}` → `new_contract`.
- Endpoint: `public_ipaddr.trim()` và `ports["<port>/tcp"][0].HostPort`; thiếu một trong hai → `null`.
- [ ] Test đỏ (server giả): body đúng như trên; `success:false` hoặc 400/404 khi thuê → `'TAKEN'`; không retry lệnh thuê;
  lỗi không chứa khoá hay env; destroy 404 không ném. → xanh → commit.

### Task 4: Lượt thuê
**Files:** `modules/tts-rental/{domain/model/Rental.ts, domain/port/{RentalRepository,CertificateIssuer}.ts,
application/RentalService.ts, infrastructure/persistence/{RentalEntity,MongoRentalRepository}.ts}`,
`integrations/tls/SelfSignedCertificateIssuer.ts` (gói `selfsigned`), `testing/{InMemoryRentalRepository,FakeGpuMarket}.ts`
**Produces:** `RentalService.acquire(llmType)`, `get(id)`, `release(id, reason)`; `issue(): Promise<{certPem, keyPem}>`.
`Rental = { id, llmType, status, instanceId|null, label, endpoint|null, certPem, encryptedKey, encryptedApiKey, idleSince|null, failedProbes, acceptedJobs, createdAt, readyAt|null, reason|null }`.
- Index unique một phần trên `llmType` khi `status ∈ {RENTING, INSTALLING, READY, DESTROYING}`.
- `acquire`: có lượt sống → trả nó; không thì **ghi trước** (`RENTING`, nhãn `<RENTAL_LABEL_PREFIX><id>`), sinh khoá 32 byte và chứng chỉ, thử tối đa 3 offer; được → `INSTALLING`; không → `FAILED`.
- Env đưa vào máy: env của profile + `TTS_API_KEY, TTS_CERT_PEM_B64, TTS_KEY_PEM_B64, TTS_GPU_BATCH, PORT`.
- `release`: đặt `DESTROYING`, gọi destroy; được → `RELEASED` (hoặc `FAILED` nếu lý do là lỗi); lỗi → để nguyên.
- [ ] Test đỏ: hai `acquire` song song → một lần thuê; `'TAKEN'` hai lần rồi được; hết offer → `FAILED`; profile tắt → 409;
  repo không chứa khoá dạng rõ; release hai lần an toàn; destroy lỗi → `DESTROYING`. → xanh → commit.

### Task 5: API lượt thuê
**Files:** `modules/tts-rental/api/{RentalRoutes,RentalController}.ts`, `api/request/RentalRequest.ts`, `api/response/RentalResponse.ts`
- `apiKey`, `certPem`, `endpoint` chỉ trả khi `READY`. Lỗi mới `TOOL_18 RENTAL_NOT_FOUND 404`.
- [ ] Test đỏ 401/403/2xx; `INSTALLING` không lộ khoá; `GET /v1/admin/...` không bao giờ có khoá. → xanh → commit.

### Task 6: Kiểm mỗi phút
**Files:** `modules/tts-rental/{domain/policy/RentalPolicy.ts, domain/port/{WorkerProbe,Lease,OperatorAlert}.ts, application/RentalReaper.ts,
infrastructure/persistence/MongoLease.ts, infrastructure/config/RentalProperties.ts}`, `integrations/tts-worker/HttpsWorkerProbe.ts`, `main.ts`, `cicd/k8s/config.env`
**Produces:** `decide(rental, profile, probe: Probe|null, now): {kind:'KEEP', patch} | {kind:'READY'} | {kind:'DESTROY', reason}`;
`Probe = {busy, pending, acceptedJobs}`; lý do: `INSTALL_TIMEOUT|IDLE|UNREACHABLE|MAX_LIFETIME|ORPHAN`.
- Rảnh: `!busy && pending==0` và `acceptedJobs` không đổi, tính từ `idleSince` (giờ của tool-mcrs, không tin giờ máy thuê).
- `UNREACHABLE`: `READY` và 3 lần liền không trả lời.
- Probe dùng `node:https` với `ca: certPem`, bỏ kiểm tên máy (đã ghim chứng chỉ), timeout 10 s. Ngoại lệ với
  `createApiClient` vì cần CA riêng — ghi trong PR.
- Orphan: instance có nhãn bắt đầu bằng tiền tố mà không có lượt sống → huỷ. `RENTAL_LABEL_PREFIX` mặc định `tm-`,
  dev đặt `tmdev-`. Lượt `RENTING` chưa có `instanceId` quá 5 phút: tìm theo nhãn, không thấy → `FAILED`.
- Huỷ lỗi → `OperatorAlert.notify(...)`; adapter ở `app.ts` gọi service thông báo sẵn có.
- [ ] Test đỏ: bảng ca cho `decide` (đủ 5 lý do + giữ); reaper với đồng hồ giả: máy tự thuê (nhãn khác) không bị đụng;
  không giữ được lease thì không làm gì. → xanh → commit, push.

### Task 7: Thử thật (HỎI TRƯỚC)
- [ ] Chạy service trên máy phiên (MongoDB tạm), tiền tố `tmdev-`, profile GPU rẻ, script:
  `git clone https://github.com/devToolApplication/dev-tool-project /w && git -C /w checkout <commit file 1> && cd /w/tools/tts-worker && sh install.sh`.
- [ ] Thuê → `READY` → gửi 2 chương → tải MP3 → để rảnh → Expected: tự huỷ, danh sách Vast trống.
- [ ] Ghi: thời gian cài, thời gian đọc so với CPU, `batchSize`/`gpuBatch` vừa VRAM. Sửa mặc định nếu cần.
