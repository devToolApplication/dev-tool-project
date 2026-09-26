# Backend Architecture Hardening Big-Bang Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (- [ ]) syntax for tracking.

**Goal:** Deliver one coordinated release that encrypts service secrets, enforces Keycloak at REST and MCP boundaries, and replaces every /v1 error contract with RFC 7807 Problem Details.

**Architecture:** Each service owns its encrypted secret store and obtains M2M credentials from it. Public routes authorize user JWTs, internal routes authorize service JWTs, and MCP authorizes either principal before parsing a protocol body or allocating a session. Workstreams are implemented independently but deployed only after all contract and data migration gates pass.

**Tech Stack:** Java 21/Spring Boot/Feign/MongoDB, Node.js/Express/TypeScript/Mongoose/jose, Python/FastAPI/httpx/MongoDB, Keycloak, Kubernetes, OpenAPI 3.1, JUnit, node:test/Vitest, pytest.

---

## Delivery Rules

- This is a breaking /v1 release. Do not add /v2 or a compatibility response mode.
- Do not deploy the new secret runtime until the offline migration reports zero plaintext secret values.
- Job target URL allowlisting and a service catalog are explicitly excluded. Preserve the existing role restriction and audit log for JobConfig writes.
- Commit each task independently. Run its focused test before committing.

## File Map

| Workstream | Files | Responsibility |
|---|---|---|
| API profile | docs/api-contracts/v1-common-profile.yaml; docs/api-contracts/v1-breaking-change-matrix.md | Canonical success, Problem Details, auth and endpoint inventory. |
| AI Agent | services/ai-agent-mcrs modules secret and codexsdk; application.yml | AES-GCM persistence and M2M Feign authorization. |
| Job Service | src/shared/utils/errors.ts; src/app.ts; src/modules/secrets; src/modules/outbound-auth; src/modules/job-config | Problem Details, encrypted secrets, SECRET_REF only and OpenAPI. |
| Quant Backtest | app/core/errors.py; app/main.py; app/config/settings.py; app/infrastructure/secrets | Problem Details and ciphertext-backed M2M. |
| AI SDK | src/shared/errors.ts; src/shared/auth; src/app.ts; src/modules/openapi | Node error and OpenAPI parity. |
| Facebook MCP | src/server.ts; src/common/config.ts; tests/unit/mcp-server.test.ts; facebook.yaml | JWT before body/session, fixed route and size limits. |
| Platform | affected deployment.yaml, k8s-configmap.yaml and Jenkinsfile | Kubernetes key mount, Keycloak config, test and contract gates. |

### Task 1: Freeze the V1 contract

**Files:**
- Create: docs/api-contracts/v1-common-profile.yaml
- Create: docs/api-contracts/v1-breaking-change-matrix.md
- Test: docs/api-contracts/v1-common-profile.yaml

- [ ] **Step 1: Write the canonical OpenAPI components.**

~~~
openapi: 3.1.0
info: { title: DevTool V1 Common Profile, version: 1.0.0 }
components:
  schemas:
    Problem:
      type: object
      required: [type, title, status, detail, instance, errorCode, correlationId]
      properties:
        type: { type: string, format: uri }
        title: { type: string }
        status: { type: integer }
        detail: { type: string }
        instance: { type: string }
        errorCode: { type: string }
        correlationId: { type: string }
        fieldErrors:
          type: array
          items:
            type: object
            required: [field, code, message]
            properties:
              field: { type: string }
              code: { type: string }
              message: { type: string }
~~~

- [ ] **Step 2: Inventory every existing /v1 route and consumer.**

The matrix maps Job Service PATCH enable, PATCH disable, and POST run-now routes to POST action routes named enable, disable, and run. It records old and new request/response schemas, caller and contract-test owner.

- [ ] **Step 3: Lint and commit.**

Run: npx @redocly/cli lint docs/api-contracts/v1-common-profile.yaml

Expected: exit code 0.

~~~
git add docs/api-contracts
git commit -m "docs: freeze v1 API migration contract"
~~~

### Task 2: Encrypt AI Agent secrets and remove static SDK credentials

**Files:**
- Modify: services/ai-agent-mcrs/src/main/java/com/lamld/aiAgent/modules/secret/application/AiAgentSecretService.java
- Modify: services/ai-agent-mcrs/src/main/java/com/lamld/aiAgent/modules/codexsdk/infrastructure/client/CodexSdkFeignConfig.java
- Modify: services/ai-agent-mcrs/src/main/resources/application.yml
- Create: services/ai-agent-mcrs/src/test/java/com/lamld/aiAgent/modules/secret/application/AiAgentSecretServiceTest.java

- [ ] **Step 1: Write failing secret lifecycle tests.**

~~~
@Test
void createPersistsVersionedCiphertext() {
  AiAgentSecretResponse response = service.create(createDto("client-secret"));
  AiAgentSecretEntity persisted = storage.findById(response.getId()).orElseThrow();
  assertTrue(persisted.getSecretValue().startsWith("v1."));
  assertNotEquals("client-secret", persisted.getSecretValue());
}

@Test
void resolveRejectsPlaintextAfterCutover() {
  assertThrows(BusinessException.class, () -> service.resolveSecretValueById("plain-id"));
}
~~~

- [ ] **Step 2: Verify the tests fail.**

Run: cd services/ai-agent-mcrs; .\mvnw.cmd -Dtest=AiAgentSecretServiceTest test

Expected: FAIL because the current service persists plaintext.

- [ ] **Step 3: Implement one AES-256-GCM v1 codec and call it from create, update and resolve.**

~~~
private String encryptV1(String plaintext) {
  byte[] nonce = new byte[12];
  secureRandom.nextBytes(nonce);
  Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
  cipher.init(Cipher.ENCRYPT_MODE, key(), new GCMParameterSpec(128, nonce));
  return "v1." + b64(nonce) + "." + b64(cipher.doFinal(plaintext.getBytes(UTF_8)));
}
~~~

Read AI_AGENT_SECRET_ENCRYPTION_KEY without a default; require a base64-decoded 32-byte key. Remove raw plaintext and legacy crypto returns. Missing, malformed and disabled M2M secrets throw BusinessException.

- [ ] **Step 4: Make Feign resolve a Keycloak token through AiAgentSecretService.**

Delete the fallback token in CodexSdkFeignConfig and the CODEX_SDK_API_TOKEN default in application.yml. The interceptor fails the request when secret resolution or token issuance fails.

- [ ] **Step 5: Run focused tests and commit.**

Run: cd services/ai-agent-mcrs; .\mvnw.cmd -Dtest=AiAgentSecretServiceTest,CodexSdkServiceTest,CodexSdkIntegrationTest test

Expected: PASS.

~~~
git add services/ai-agent-mcrs
git commit -m "feat(ai-agent): encrypt service secrets and require m2m"
~~~

### Task 3: Restrict Job Service outbound auth to encrypted SECRET_REF

**Files:**
- Modify: services/job-service/src/modules/secrets/secret.ts
- Modify: services/job-service/src/modules/secrets/secretRepository.ts
- Modify: services/job-service/src/modules/secrets/secretService.ts
- Modify: services/job-service/src/modules/outbound-auth/authHeaderResolverService.ts
- Modify: services/job-service/src/modules/job-config/jobScheduler.schemas.ts
- Modify: services/job-service/src/modules/job-config/mongooseJobSchedulerRepository.ts
- Modify: services/job-service/src/shared/openapi/swagger.routes.ts
- Test: services/job-service/src/modules/job-config/jobScheduler.schemas.test.ts
- Test: services/job-service/src/modules/job-execution/jobExecutionService.test.ts

- [ ] **Step 1: Write failing schema and resolver tests.**

~~~
assert.throws(() => upsertJobConfigSchema.parse({
  ...base,
  auth: { type: "API_KEY", apiKey: { headerName: "x-api-key", value: "secret" } }
}));
assert.deepEqual(upsertJobConfigSchema.parse({
  ...base,
  auth: { type: "SECRET_REF", secretCode: "quant-service-account" }
}).auth, { type: "SECRET_REF", secretCode: "quant-service-account" });
~~~

Unknown, disabled and malformed ciphertext secret references reject with HttpError 503 and DEPENDENCY_UNAVAILABLE. No returned header contains a secretCode.

- [ ] **Step 2: Verify the schema test fails.**

Run: cd services/job-service; npm test -- jobScheduler.schemas.test.ts jobExecutionService.test.ts

Expected: FAIL because inline credential variants are accepted.

- [ ] **Step 3: Delete Basic, API key and inline Keycloak auth variants from JobConfig.**

The allowed union is NONE or SECRET_REF. Update Zod, Mongoose schema, response masking and generated OpenAPI. Existing inline credentials are converted by Task 9 before deployment.

- [ ] **Step 4: Encrypt SecretRepository data with a Node AES-256-GCM component.**

~~~
export function encryptSecret(plaintext: string, key: Buffer): string {
  const iv = randomBytes(12);
  const cipher = createCipheriv("aes-256-gcm", key, iv);
  const body = Buffer.concat([cipher.update(plaintext, "utf8"), cipher.final()]);
  return "v1." + iv.toString("base64url") + "." +
    Buffer.concat([body, cipher.getAuthTag()]).toString("base64url");
}
~~~

AuthHeaderResolverService resolves and validates a secret record. Delete its raw-token fallback.

- [ ] **Step 5: Run tests and commit.**

Run: cd services/job-service; npm test -- jobScheduler.schemas.test.ts jobExecutionService.test.ts

Expected: PASS.

~~~
git add services/job-service
git commit -m "feat(job): require encrypted secret references for outbound auth"
~~~

### Task 4: Migrate Node errors, action routes and OpenAPI

**Files:**
- Modify: services/job-service/src/shared/utils/errors.ts
- Modify: services/job-service/src/app.ts
- Modify: services/job-service/src/modules/job-config/jobConfig.routes.ts
- Modify: services/job-service/src/shared/openapi/swagger.routes.ts
- Modify: services/ai-agent-sdk-service/src/shared/errors.ts
- Modify: services/ai-agent-sdk-service/src/app.ts
- Modify: services/ai-agent-sdk-service/src/modules/openapi/openapiDocument.ts
- Create: services/job-service/src/shared/utils/problem.test.ts
- Create: services/ai-agent-sdk-service/src/shared/problem.test.ts

- [ ] **Step 1: Write failing RFC 7807 tests.**

~~~
assert.equal(response.headers.get("content-type"), "application/problem+json; charset=utf-8");
assert.equal((await response.json()).errorCode, "NOT_FOUND");
assert.equal((await response.json()).correlationId, "test-correlation");
~~~

- [ ] **Step 2: Implement a pure toProblem mapper and use it in both Express error handlers.**

~~~
export function toProblem(error: unknown, request: Request): Problem {
  const mapped = mapError(error);
  return {
    type: PROBLEM_BASE + "/" + mapped.errorCode.toLowerCase().replaceAll("_", "-"),
    title: mapped.title, status: mapped.status, detail: mapped.detail,
    instance: request.originalUrl, errorCode: mapped.errorCode,
    correlationId: request.logContext?.correlationId ?? ""
  };
}
~~~

Set application/problem+json; add field errors for Zod failures. Successes use data and correlationId; collections use data, page and correlationId.

- [ ] **Step 3: Update Job action paths and require Idempotency-Key.**

Require the key for create and all action routes. Store request fingerprint plus final response; same key with different fingerprint returns 409.

- [ ] **Step 4: Regenerate OpenAPI, run checks and commit.**

Run: cd services/job-service; npm test -- problem.test.ts jobScheduler.schemas.test.ts; npm run typecheck; npm run build

Run: cd services/ai-agent-sdk-service; npm test -- problem.test.ts openapi.test.ts; npm run typecheck; npm run build

Expected: PASS.

~~~
git add services/job-service services/ai-agent-sdk-service
git commit -m "feat(api): migrate node v1 errors to problem details"
~~~

### Task 5: Migrate Quant Backtest errors and secret handling

**Files:**
- Modify: services/quant-backtest/app/core/errors.py
- Modify: services/quant-backtest/app/main.py
- Modify: services/quant-backtest/app/config/settings.py
- Modify: services/quant-backtest/app/infrastructure/secrets/service_secret_repository.py
- Modify: services/quant-backtest/app/infrastructure/job_service/job_reference_client.py
- Modify: services/quant-backtest/tests/contract/test_error_envelope.py
- Modify: services/quant-backtest/tests/contract/test_authentication.py
- Create: services/quant-backtest/tests/unit/infrastructure/secrets/test_secret_cipher.py

- [ ] **Step 1: Write failing error and cipher tests.**

~~~
assert response.headers["content-type"].startswith("application/problem+json")
assert response.json()["errorCode"] == "UNAUTHENTICATED"
with pytest.raises(AppException, match="ciphertext"):
    cipher.decrypt("plaintext")
~~~

- [ ] **Step 2: Implement ProblemDetails for every FastAPI exception handler.**

~~~
return JSONResponse(
    status_code=exc.status_code,
    content=ProblemDetails.from_exception(request, exc).model_dump(exclude_none=True),
    media_type="application/problem+json",
)
~~~

- [ ] **Step 3: Add a typed AES-256-GCM cipher using a Kubernetes-mounted 32-byte setting.**

Startup rejects a missing key. Token lookup rejects non-v1 records. JobReferenceClient maps token, transport and non-success dependency failures to DEPENDENCY_UNAVAILABLE.

- [ ] **Step 4: Run tests and commit.**

Run: cd services/quant-backtest; uv run pytest tests/contract/test_error_envelope.py tests/contract/test_authentication.py tests/unit/infrastructure/secrets/test_secret_cipher.py -q

Expected: PASS.

~~~
git add services/quant-backtest
git commit -m "feat(quant): enforce encrypted secrets and problem details"
~~~

### Task 6: Harden Facebook MCP HTTP

**Files:**
- Modify: services/mcp-platform/facebookmcp/src/common/config.ts
- Modify: services/mcp-platform/facebookmcp/src/server.ts
- Modify: services/mcp-platform/facebookmcp/tests/unit/mcp-server.test.ts
- Modify: services/mcp-platform/facebook.yaml

- [ ] **Step 1: Write failing MCP transport tests.**

Test missing token (401), invalid audience (401), missing role/scope (403), body over configured limit (413), no created transport for rejected requests, root route (404), and legacy SSE route (404).

- [ ] **Step 2: Add Keycloak and body-limit configuration.**

Add MCP_JWKS_URI, MCP_ISSUER_URI, MCP_USER_AUDIENCE, MCP_SERVICE_AUDIENCE, MCP_USER_ROLE, MCP_SERVICE_SCOPE, and MCP_MAX_BODY_BYTES.

- [ ] **Step 3: Verify Bearer JWT before parsing JSON or allocating a transport.**

~~~
const principal = await verifier.verify(readBearerToken(req));
authorizeMcp(principal, config);
const body = await readJsonBody(req, config.maxBodyBytes);
~~~

Accept user JWT only with the MCP role and service JWT only with configured audience and scope. Serve protocol only on /mcp; retain /health and /healthz for probes.

- [ ] **Step 4: Run tests and commit.**

Run: cd services/mcp-platform/facebookmcp; npm test -- mcp-server.test.ts

Expected: PASS.

~~~
git add services/mcp-platform/facebookmcp services/mcp-platform/facebook.yaml
git commit -m "feat(mcp): authorize HTTP sessions with keycloak"
~~~

### Task 7: Apply the Java API and M2M baseline

**Files:**
- Create: services/ai-agent-mcrs/src/main/java/com/lamld/aiAgent/shared/api/ProblemDetails.java
- Create: services/ai-agent-mcrs/src/main/java/com/lamld/aiAgent/shared/api/ProblemDetailsAdvice.java
- Create: services/ai-agent-mcrs/src/test/java/com/lamld/aiAgent/shared/api/ProblemDetailsAdviceTest.java
- Modify: services/ai-agent-mcrs API controllers
- Modify: services/file-mcrs API controllers
- Modify: services/ai-agent-mcrs/pom.xml
- Modify: services/file-mcrs/pom.xml
- Modify: services/develop-tool-consumer/pom.xml
- Modify: services/trade-bot-mcrs/pom.xml

- [ ] **Step 1: Write MockMvc Problem Details tests.**

~~~
mockMvc.perform(get("/v1/admin/unknown").header("X-Correlation-Id", "test-correlation"))
  .andExpect(status().isNotFound())
  .andExpect(content().contentTypeCompatibleWith("application/problem+json"))
  .andExpect(jsonPath("$.errorCode").value("NOT_FOUND"))
  .andExpect(jsonPath("$.correlationId").value("test-correlation"));
~~~

- [ ] **Step 2: Implement a RestControllerAdvice for BusinessException, validation, Spring Security and unknown failures.**

The advice produces the Task 1 schema. Convert state actions to the frozen action URI form and validate Idempotency-Key for state-changing calls.

- [ ] **Step 3: Configure Keycloak resource-server rules.**

Public /v1 routes require a user JWT role; /internal/v1 routes require service audience and scope. Java synchronous REST stays Feign-backed and its interceptor gets M2M configuration through SecretStorage.

- [ ] **Step 4: Apply the baseline to file-mcrs and the two Java skeletons.**

Only baseline configuration, tests and CI are introduced in skeleton services; no new business feature is added.

- [ ] **Step 5: Run tests and commit.**

Run: cd services/ai-agent-mcrs; .\mvnw.cmd test

Run: cd services/file-mcrs; .\mvnw.cmd test

Run: cd services/develop-tool-consumer; .\mvnw.cmd test

Run: cd services/trade-bot-mcrs; .\mvnw.cmd test

Expected: PASS without -DskipTests.

~~~
git add services/ai-agent-mcrs services/file-mcrs services/develop-tool-consumer services/trade-bot-mcrs
git commit -m "feat(api): enforce java problem details and m2m security"
~~~

### Task 8: Mount keys, define Keycloak clients and make CI enforce the release

**Files:**
- Modify: affected deployment.yaml and k8s-configmap.yaml files under each service
- Modify: Jenkinsfile in every service
- Create: docs/operations/keycloak-backend-hardening.md

- [ ] **Step 1: Mount the encryption key from a Kubernetes Secret.**

~~~
- name: SECRET_ENCRYPTION_KEY
  valueFrom:
    secretKeyRef:
      name: service-secret
      key: SECRET_ENCRYPTION_KEY
~~~

No ConfigMap contains an encryption key, client secret or static service token.

- [ ] **Step 2: Document exact Keycloak clients, audiences, roles, service scopes and token mapper claims.**

Document one client/service account per calling service and the MCP user role/service scope. Include issuer, JWKS and audience environment variables for every deployment.

- [ ] **Step 3: Replace skipped and incomplete CI gates.**

Java runs mvn test then package. Node runs npm test, typecheck and build. Python runs pytest, Ruff and mypy. Add secret scan and Redocly lint after tests and before image build.

- [ ] **Step 4: Commit.**

~~~
git add services docs/operations
git commit -m "ci: enforce backend security and contract gates"
~~~

### Task 9: Rehearse and execute the offline secret migration

**Files:**
- Create: tools/backend-hardening/migrate_secrets.py
- Create: tools/backend-hardening/verify_secrets.py
- Create: tools/backend-hardening/tests/test_migrate_secrets.py
- Create: docs/operations/backend-hardening-cutover-runbook.md

- [ ] **Step 1: Write migration tests.**

Cover plaintext input, existing v1 ciphertext, invalid encryption key, duplicate JobConfig mapping, unmapped inline JobConfig auth and count mismatch.

~~~
def test_migration_fails_when_inline_job_auth_has_no_secret_mapping() -> None:
    result = migrate_job_config(inline_auth_config, secret_index={})
    assert result.error_code == "SECRET_MAPPING_REQUIRED"
~~~

- [ ] **Step 2: Implement dry-run first and explicit apply mode.**

Dry-run prints counts by service and exits non-zero if it cannot encrypt every plaintext value. Apply mode requires a backup manifest path and expected record counts. The verifier prints plaintext, ciphertext, invalid-ciphertext and unmapped-job-config counts.

- [ ] **Step 3: Run restored-data rehearsal and commit.**

Run: uv run pytest tools/backend-hardening/tests/test_migrate_secrets.py -q

Expected: PASS. Run dry-run and verifier against a restored production backup; accept only plaintext=0, invalidCiphertext=0 and unmappedJobConfig=0 after apply.

~~~
git add tools/backend-hardening docs/operations
git commit -m "ops: add encrypted secret migration rehearsal"
~~~

### Task 10: Verify clients and perform the coordinated cutover

**Files:**
- Modify: web/dev-tool-web/src/app API clients and error consumers
- Create: web/dev-tool-web/e2e/backend-contracts.spec.ts
- Create: docs/operations/backend-hardening-release-checklist.md

- [ ] **Step 1: Update frontend clients for success envelopes and Problem Details.**

~~~
const problem = error.response?.data as ProblemDetails;
showError(problem.detail, problem.correlationId);
~~~

No UI parses the former errorMessage envelope after this release.

- [ ] **Step 2: Add end-to-end coverage.**

Cover user JWT authorization, M2M internal command authorization, unauthenticated MCP rejection, Job SECRET_REF creation, idempotency collision and every changed action route.

- [ ] **Step 3: Run the full verification suite.**

Run: cd services/ai-agent-mcrs; .\mvnw.cmd test

Run: cd services/job-service; npm test; npm run typecheck; npm run build

Run: cd services/ai-agent-sdk-service; npm test; npm run typecheck; npm run build

Run: cd services/quant-backtest; uv run pytest tests/unit tests/contract -q; uv run ruff check .; uv run mypy app tests

Run: cd services/mcp-platform/facebookmcp; npm test

Run: cd web/dev-tool-web; npm test; npx playwright test e2e/backend-contracts.spec.ts

Expected: every command exits 0.

- [ ] **Step 4: Execute maintenance-window cutover.**

1. Enable maintenance mode for Secret and JobConfig writes.
2. Back up each secret collection and record immutable manifest checksums.
3. Run migration apply and verifier; stop if any plaintext, invalid ciphertext or unmapped JobConfig remains.
4. Deploy Keycloak configuration, Kubernetes Secrets, backend images, then web client.
5. Run user JWT, M2M JWT and MCP smoke tests.
6. Disable maintenance mode only after every smoke test passes.

- [ ] **Step 5: Commit release assets.**

~~~
git add web/dev-tool-web docs/operations
git commit -m "feat(web): consume backend hardening v1 contract"
~~~

## Plan Self-Review

- Tasks 2-3 implement secret encryption and service-account credentials; Tasks 4-7 implement REST and MCP authorization and the V1 contract; Task 8 applies platform gates; Task 9 proves data safety; Task 10 verifies clients and cutover.
- Job arbitrary target URLs remain unchanged as the accepted risk from ADR-004.
- Missing encryption keys, malformed ciphertext, missing secrets, token failures and unauthorized MCP calls fail closed with documented Problem Details.
- No runtime task starts before Task 1 contract freeze and Task 9 rehearsal acceptance.
