# job-service cho tradebot: job `tradebot-tick` và gỡ `quant-backtest` — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Tạo job `tradebot-tick` gọi tradebot mỗi 15 phút, và gỡ hẳn module `quant-backtest` khỏi job-service.

**Architecture:** job-service đã có đủ tính năng cho job mới (`SECRET_REF`, `injectJobContext`, `retryOnStatusCodes`), nên phần tick là một file seed dữ liệu cấu hình kèm test schema. Phần gỡ `quant-backtest` xoá module, bỏ chỗ nối vào `app.ts`, `env.ts`, repository và các nhánh xử lý riêng cho mã `quant-backtest-run-*` trong `jobConfigService`.

**Tech Stack:** Node.js, TypeScript, Express, Agenda, Mongoose, Zod, `node:test` (`npm test`).

**Spec:** `docs/superpowers/specs/tradebot/job-service.md`. Toàn cảnh: `docs/superpowers/specs/tradebot/README.md`.

**Nhánh:** `feature/20261202_tradebot_service` trong `services/job-service` (tạo nếu chưa có). Không làm trên `main`/`master`.

## Global Constraints

- Tuân thủ `docs/standards/rules/backend-nodejs-coding-rules.md` và `services/job-service/CLAUDE.md`.
- URL job: `http://trade-bot-mcrs.<ns>.svc.cluster.local:8080/trade-bot-mcrs/v1/internal/pipeline/tick`, cron `*/15 * * * *`, timezone `UTC`.
- Tên trường retry là `retryOnStatusCodes`, đúng tên trong schema (spec đã sửa theo, 2026-12-04).
- File UTF-8 không BOM. `npm run typecheck` và `npm test` pass 100%.
- Task 2 (gỡ quant) chỉ merge khi giao diện đã gỡ `quant-backtest` (plan `2026-12-04-tradebot-web-p4.md`, Task 1), để không còn ai gọi `/v1/quant-backtest`.

## Review Focus

1. Seed chạy hai lần không tạo hai job (upsert theo `code`). Task 1.
2. Retry chỉ cho 503, không retry 500 (tradebot trả 500 khi lỗi code, retry vô ích). Task 1.
3. Sau khi gỡ quant, `runNow` của job thường vẫn tạo run độc lập (test "generic non-quant jobs" phải còn). Task 2.
4. Không còn biến môi trường `QUANT_*` trong `cicd/` và `.env.example`. Task 2.
5. `mongooseJobSchedulerRepository` không còn import kiểu từ module đã xoá (typecheck bắt). Task 2.

---

### Task 1: Seed job `tradebot-tick`

**Files:**
- Create: `scripts/seedTradebotTickJob.ts`
- Create: `src/modules/job-config/tradebotTickJob.ts` (hằng cấu hình, để test được)
- Test: `src/modules/job-config/tradebotTickJob.test.ts`
- Modify: `package.json` (script `seed:tradebot-tick`)

**Interfaces:**
- Produces: `buildTradebotTickJob(input: { namespace: string; secretCode: string; setups: string[] }): UpsertJobConfigInput`.

- [ ] **Step 1: Viết test thất bại**

```ts
// src/modules/job-config/tradebotTickJob.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { upsertJobConfigSchema } from "./jobScheduler.schemas.js";
import { buildTradebotTickJob } from "./tradebotTickJob.js";

test("tradebot tick job passes the job config schema with the spec values", () => {
  const job = upsertJobConfigSchema.parse(buildTradebotTickJob({
    namespace: "dev-tool-application",
    secretCode: "tradebot-job-keycloak",
    setups: ["SELL_RES_REJECT"]
  }));

  assert.equal(job.code, "tradebot-tick");
  assert.equal(job.cron, "*/15 * * * *");
  assert.equal(job.timezone, "UTC");
  assert.equal(job.target.method, "POST");
  assert.equal(job.target.url,
    "http://trade-bot-mcrs.dev-tool-application.svc.cluster.local:8080/trade-bot-mcrs/v1/internal/pipeline/tick");
  assert.deepEqual(job.target.body, { source: "BINANCE_UM", setups: ["SELL_RES_REJECT"] });
  assert.equal(job.target.timeoutMs, 90000);
  assert.equal(job.target.injectJobContext, true);
  assert.deepEqual(job.auth, { type: "SECRET_REF", secretCode: "tradebot-job-keycloak" });
  assert.equal(job.retry.enabled, true);
  assert.equal(job.retry.maxAttempts, 3);
  assert.equal(job.retry.backoffType, "EXPONENTIAL");
  assert.equal(job.retry.initialDelayMs, 5000);
  assert.deepEqual(job.retry.retryOnStatusCodes, [503]);
  assert.equal(job.timeout.totalTimeoutMs, 90000);
  assert.equal(job.timeout.requestTimeoutMs, 90000);
  assert.equal(job.concurrencyPolicy, "SKIP_IF_RUNNING");
});

test("tradebot tick job rejects an empty setup list", () => {
  assert.throws(() => buildTradebotTickJob({ namespace: "ns", secretCode: "s", setups: [] }), /setups/);
});
```

`SKIP_IF_RUNNING` (trong `JOB_CONCURRENCY_POLICIES`): tick trước chưa xong thì bỏ lượt, không chạy chồng.

- [ ] **Step 2: Chạy test, xác nhận lỗi**

Run: `npm test -- --test-name-pattern="tradebot tick"`
Expected: FAIL, không tìm thấy module `./tradebotTickJob.js`.

- [ ] **Step 3: Viết code**

```ts
// src/modules/job-config/tradebotTickJob.ts
import type { UpsertJobConfigInput } from "./jobScheduler.schemas.js";

const TICK_TIMEOUT_MS = 90_000;

export type TradebotTickJobInput = { namespace: string; secretCode: string; setups: string[] };

// Gộp sync + scan + tracker vào một request để sync luôn xong trước scan (spec 10.12).
export function buildTradebotTickJob(input: TradebotTickJobInput): UpsertJobConfigInput {
  if (input.setups.length === 0) {
    throw new Error("setups must contain at least one APPROVED setup code");
  }
  return {
    code: "tradebot-tick",
    name: "Tradebot tick (sync + scan + tracker)",
    description: "Gọi tradebot mỗi 15 phút theo UTC",
    cron: "*/15 * * * *",
    timezone: "UTC",
    enabled: true,
    target: {
      method: "POST",
      url: `http://trade-bot-mcrs.${input.namespace}.svc.cluster.local:8080/trade-bot-mcrs/v1/internal/pipeline/tick`,
      headers: {},
      body: { source: "BINANCE_UM", setups: input.setups },
      timeoutMs: TICK_TIMEOUT_MS,
      injectJobContext: true
    },
    auth: { type: "SECRET_REF", secretCode: input.secretCode },
    retry: {
      enabled: true,
      maxAttempts: 3,
      backoffType: "EXPONENTIAL",
      initialDelayMs: 5000,
      maxDelayMs: 60000,
      retryOnStatusCodes: [503]
    },
    timeout: { connectTimeoutMs: 10000, requestTimeoutMs: TICK_TIMEOUT_MS, totalTimeoutMs: TICK_TIMEOUT_MS },
    concurrencyPolicy: "SKIP_IF_RUNNING",
    misfirePolicy: "RUN_ONCE",
    maxRunningInstances: 1
  } as UpsertJobConfigInput;
}
```

```ts
// scripts/seedTradebotTickJob.ts
// Tạo hoặc cập nhật job qua API của chính job-service, để lịch Agenda được đăng ký đúng như khi tạo trên giao diện.
// Chạy: JOB_SERVICE_URL=https://.../job-service JOB_SERVICE_TOKEN=<token có quyền ghi job> //       TRADEBOT_NAMESPACE=dev-tool-application TRADEBOT_JOB_SECRET_CODE=... TRADEBOT_SETUPS=A,B npm run seed:tradebot-tick
import { upsertJobConfigSchema } from "../src/modules/job-config/jobScheduler.schemas.js";
import { buildTradebotTickJob } from "../src/modules/job-config/tradebotTickJob.js";

const job = upsertJobConfigSchema.parse(buildTradebotTickJob({
  namespace: requireEnv("TRADEBOT_NAMESPACE"),
  secretCode: requireEnv("TRADEBOT_JOB_SECRET_CODE"),
  setups: requireEnv("TRADEBOT_SETUPS").split(",").map((s) => s.trim()).filter(Boolean)
}));
const baseUrl = `${requireEnv("JOB_SERVICE_URL")}/v1/admin/job-configs`;
const headers = { "Content-Type": "application/json", Authorization: `Bearer ${requireEnv("JOB_SERVICE_TOKEN")}` };

const existing = await fetch(`${baseUrl}/${job.code}`, { headers });
const response = existing.ok
  ? await fetch(`${baseUrl}/${job.code}`, { method: "PUT", headers, body: JSON.stringify(job) })
  : await fetch(baseUrl, { method: "POST", headers, body: JSON.stringify(job) });
if (!response.ok) {
  throw new Error(`JOB_SEED_FAILED status=${response.status}`);
}
console.log(`JOB_SEEDED code=${job.code} mode=${existing.ok ? "update" : "create"}`);

function requireEnv(name: string): string {
  const value = process.env[name];
  if (!value) throw new Error(`Missing env ${name}`);
  return value;
}
```

Không in token ra log. Thêm vào `package.json`: `"seed:tradebot-tick": "tsx scripts/seedTradebotTickJob.ts"`.

- [ ] **Step 4: Chạy test**

Run: `npm test -- --test-name-pattern="tradebot tick"` rồi `npm run typecheck`
Expected: PASS, typecheck sạch.

- [ ] **Step 5: Commit**

```bash
git add src/modules/job-config/tradebotTickJob.ts src/modules/job-config/tradebotTickJob.test.ts scripts/seedTradebotTickJob.ts package.json
git commit -m "feat(job): add tradebot-tick job config and seed script"
```

### Task 2: Gỡ module `quant-backtest`

**Files:**
- Delete: `src/modules/quant-backtest/` (toàn bộ), các file tương ứng trong `dist/` nếu được commit
- Modify: `src/app.ts:19-25,32,44,61-79` (bỏ import, tham số, router `/v1/quant-backtest`)
- Modify: `src/config/env.ts` (bỏ `QuantConfig`, khoá `quant`, biến `QUANT_*`, `KEYCLOAK_QUANT_REFERENCE_CLIENT_ID`)
- Modify: `src/modules/job-config/mongooseJobSchedulerRepository.ts:1` và các method dùng `QuantRunListFilterOutput`
- Modify: `src/modules/job-config/jobConfigService.ts:190-310` (bỏ nhánh `quant-backtest-run-*`, `inFlightRunNow`, kiểm tra chủ sở hữu run quant)
- Modify: `src/modules/job-config/jobConfigService.test.ts` (xoá các test quant, giữ test "generic non-quant jobs")
- Modify: `src/modules/job-execution/jobExecutionService.test.ts:540-582` (bỏ kiểm tra `QUANT_SERVICE_URL`, `quant-backtest-secret`)
- Modify: `.env.example`, `cicd/k8s/**` (bỏ `QUANT_*`, mount `quant-backtest-secret`)

- [ ] **Step 1: Liệt kê mọi chỗ còn dính quant**

Run: `grep -rniE "quant" src scripts cicd .env.example --include=* -l`
Expected: danh sách khớp với mục Files ở trên. Có file ngoài danh sách thì thêm vào task này.

- [ ] **Step 2: Sửa test trước**

Xoá các test có `code: "quant-backtest-run-*"` trong `jobConfigService.test.ts`. Giữ và đổi tên test cuối thành:

```ts
test("runNow creates independent runs for every manual trigger", async () => { /* giữ nguyên thân test "generic non-quant jobs" */ });
```

Trong `jobExecutionService.test.ts`, đổi URL mẫu `http://localhost:8080/quant/task` thành `http://localhost:8080/sample/task` và xoá các assertion về `QUANT_SERVICE_URL`, `quant-backtest-secret`. Thêm:

```ts
test("deployment config no longer references quant-backtest", async () => {
  const files = await Promise.all([".env.example", "cicd/k8s/deployment.yaml"].map((f) => readFile(f, "utf8").catch(() => "")));
  for (const content of files) {
    assert.doesNotMatch(content, /QUANT_|quant-backtest/);
  }
});
```

(Dùng đúng đường dẫn manifest có trong `cicd/k8s/`.)

- [ ] **Step 3: Chạy test, xác nhận test mới lỗi**

Run: `npm test`
Expected: FAIL ở test "deployment config no longer references quant-backtest".

- [ ] **Step 4: Xoá module và chỗ nối**

```bash
git rm -r src/modules/quant-backtest
```

Trong `jobConfigService.ts`, `runNow` quay về một nhánh duy nhất: mỗi lần gọi tạo một run mới. Xoá `inFlightRunNow`, `isQuantRun`, `quantRunKey` và các kiểm tra payload/chủ sở hữu chỉ dành cho quant. Trong repository, xoá method nhận `QuantRunListFilterOutput`. Trong `app.ts`, xoá tham số `quantBacktestClient`, `deletionReservationService`, `datasetJobService` khỏi kiểu tuỳ chọn của `createApp` và xoá `app.use("/v1/quant-backtest", …)`. Sửa `.env.example` và manifest.

- [ ] **Step 5: Chạy toàn bộ**

Run: `npm run typecheck && npm test && npm run build`
Expected: tất cả PASS; `grep -rni quant src cicd .env.example` không còn kết quả.

- [ ] **Step 6: Commit**

```bash
git add -A
git commit -m "refactor(job): remove quant-backtest module"
```

### Task 3: Kiểm tra trên môi trường dev (sau khi tradebot Phase 0 đã deploy)

- [ ] **Step 1:** Tạo secret `KEYCLOAK_CLIENT_CREDENTIALS` cho client job-service qua API secrets của job-service (giá trị lấy từ `server-install`, plan `2026-12-04-tradebot-server-install-realm.md`).
- [ ] **Step 2:** Chạy `npm run seed:tradebot-tick` với `TRADEBOT_SETUPS` là danh sách setup đang APPROVED (Phase 0 chưa có setup: dùng một mã giả `NONE`; tradebot trả `NOT_APPROVED` cho mã đó và vẫn chạy sync).
- [ ] **Step 3:** Bấm "Run now" job `tradebot-tick`, kiểm tra trong log tradebot có `X-Job-Run-Id` và `X-Correlation-Id`, job run `SUCCESS`.
- [ ] **Step 4:** Dừng tradebot tạm thời (scale 0) rồi chạy lại: job retry đúng 3 lần với khoảng chờ tăng dần, run cuối `FAILED`. Scale lại 1.

## Self-Review

- Spec mục 1 (job tick, các trường cấu hình): Task 1. Mục "Kiểm tra trước khi tạo job": đã xác nhận trong code, không cần code mới. Mục 2 (gỡ quant): Task 2. Mục 3 (kiểm thử): Task 1, 2, 3.
- Spec đã đổi `retryOnStatus` thành `retryOnStatusCodes` cho khớp schema.
