# V1 Breaking Change Matrix and Route Inventory

## Overview

This matrix documents the breaking contract changes across all backend services in the V1 migration release. All `/v1` endpoints migrate to RFC 7807 Problem Details for errors and standardized envelopes for success responses. Inline credentials are removed in favor of encrypted secret references and Keycloak M2M tokens.

## Route Inventory & Migration Mapping

### 1. Job Service (`job-service`)

| Old Method & Path | New Method & Path | Auth Requirement | Headers | Request Schema Change | Response Envelope Change | Callers | Contract Test Owner |
|---|---|---|---|---|---|---|---|
| `PATCH /v1/admin/job-configs/:code/enable` | `POST /v1/admin/job-configs/:code/actions/enable` | `UserBearerAuth` (`JOB_OPERATOR`) | `X-Correlation-Id`, `Idempotency-Key` (opt) | None | `{ data: JobConfig, correlationId }` | Web UI | `jobConfig.routes.test.ts` |
| `PATCH /v1/admin/job-configs/:code/disable` | `POST /v1/admin/job-configs/:code/actions/disable` | `UserBearerAuth` (`JOB_OPERATOR`) | `X-Correlation-Id`, `Idempotency-Key` (opt) | None | `{ data: JobConfig, correlationId }` | Web UI | `jobConfig.routes.test.ts` |
| `POST /v1/admin/job-configs/:code/run-now` | `POST /v1/admin/job-configs/:code/actions/run` | `UserBearerAuth` (`JOB_OPERATOR`) | `X-Correlation-Id`, `Idempotency-Key` (req) | None | `{ data: JobRunNowResponse, correlationId }` | Web UI, Cron trigger | `jobConfig.routes.test.ts` |
| `POST /v1/admin/job-configs` | `POST /v1/admin/job-configs` | `UserBearerAuth` (`JOB_ADMIN`) | `X-Correlation-Id`, `Idempotency-Key` (req) | Auth variant restricted to `NONE` or `SECRET_REF` only (no `BASIC`, `API_KEY`, inline `KEYCLOAK`) | `{ data: JobConfig, correlationId }` (201 Created + Location) | Web UI, Admin API | `jobScheduler.schemas.test.ts` |
| `PUT /v1/admin/job-configs/:code` | `PUT /v1/admin/job-configs/:code` | `UserBearerAuth` (`JOB_ADMIN`) | `X-Correlation-Id` | Auth variant restricted to `NONE` or `SECRET_REF` only | `{ data: JobConfig, correlationId }` | Web UI, Admin API | `jobScheduler.schemas.test.ts` |
| `GET /v1/admin/job-configs` | `GET /v1/admin/job-configs` | `UserBearerAuth` (`JOB_VIEWER`) | `X-Correlation-Id` | Query params: `page`, `size`, `keyword`, `enabled`, `lastStatus`, `authType` (NONE, SECRET_REF) | `{ data: JobConfig[], page: PageMeta, correlationId }` | Web UI | `jobConfig.routes.test.ts` |
| `GET /v1/admin/job-configs/:code` | `GET /v1/admin/job-configs/:code` | `UserBearerAuth` (`JOB_VIEWER`) | `X-Correlation-Id` | None | `{ data: JobConfig, correlationId }` | Web UI | `jobConfig.routes.test.ts` |
| `GET /v1/admin/job-configs/auth-types` | `GET /v1/admin/job-configs/auth-types` | `UserBearerAuth` | `X-Correlation-Id` | None | `{ data: ["NONE", "SECRET_REF"], correlationId }` | Web UI | `jobConfig.routes.test.ts` |
| `GET /v1/admin/job-configs/:code/runs` | `GET /v1/admin/job-configs/:code/runs` | `UserBearerAuth` | `X-Correlation-Id` | Query params: `page`, `size`, `status`, `triggerType` | `{ data: JobRun[], page: PageMeta, correlationId }` | Web UI | `jobConfig.routes.test.ts` |
| `DELETE /v1/admin/job-configs/:code` | `DELETE /v1/admin/job-configs/:code` | `UserBearerAuth` (`JOB_ADMIN`) | `X-Correlation-Id` | None | HTTP 204 No Content | Web UI | `jobConfig.routes.test.ts` |
| _(new)_ `GET /v1/admin/service-targets` | `GET /v1/admin/service-targets` | `UserBearerAuth` (`JOB_VIEWER`) | `X-Correlation-Id` | Query params: `page`, `size`, `keyword`, `enabled` | `{ data: ServiceTarget[], metadata }` | Web UI | `authorization.http.test.ts`, `serviceTarget.routes.test.ts` |
| _(new)_ `GET /v1/admin/service-targets/options`, `GET /:code` | same | `UserBearerAuth` (`JOB_VIEWER`) | `X-Correlation-Id` | None | `{ data: { options } }` / `{ data: { serviceTarget } }` | Web UI | `serviceTarget.routes.test.ts` |
| _(new)_ `POST /v1/admin/service-targets`, `PUT /:code`, `DELETE /:code` | same | `UserBearerAuth` (`JOB_ADMIN`) | `X-Correlation-Id` | `baseUrl` rejects loopback, link-local and userinfo; `code` immutable; delete returns 409 while jobs use the service | 201 / 200 / 204 | Web UI | `serviceTargetService.test.ts` |
| _(new)_ `POST /v1/admin/service-targets/:code/actions/check` | same | `UserBearerAuth` (`JOB_OPERATOR`) | `X-Correlation-Id` | None | `{ data: { ok, status?, latencyMs, error? } }` (no body of the target) | Web UI | `serviceCheck.test.ts` |

Role change: `scheduler_job_viewer|operator|admin` are replaced, not aliased, by realm roles `JOB_VIEWER ⊂ JOB_OPERATOR ⊂ JOB_ADMIN`; roles are read from `realm_access` only. Job `target.kind` is `URL` (default, unchanged) or `SERVICE` (`serviceCode` + `path`).
| `ANY /internal/v1/**` | `ANY /internal/v1/**` | `ServiceBearerAuth` (`quant-service-account`) | `X-Correlation-Id` | Unchanged | Problem Details on failure | `quant-backtest` | `quantBacktest.routes.test.ts` |

### 2. AI Agent Microservice (`ai-agent-mcrs`)

| Service Surface | Method & Path Pattern | Auth Requirement | Headers | Old Error Response | New Error Response |
|---|---|---|---|---|---|
| Admin Workflows | `/v1/admin/workflows/**` | `UserBearerAuth` (`ROLE_ADMIN`) | `X-Correlation-Id` | `{ status, error, message }` | `application/problem+json` (RFC 7807) |
| Admin Configs | `/v1/admin/configs/**` | `UserBearerAuth` (`ROLE_ADMIN`) | `X-Correlation-Id` | `{ status, error, message }` | `application/problem+json` (RFC 7807) |
| Codex SDK Tasks | `/v1/admin/codex-sdk/tasks/**` | `UserBearerAuth` (`ROLE_ADMIN`) | `X-Correlation-Id` | `{ status, error, message }` | `application/problem+json` (RFC 7807) |
| Codex SDK Proxy | `/v1/codex-sdk/**` | `UserBearerAuth` (`ROLE_USER`, `ROLE_ADMIN`) | `X-Correlation-Id` | `{ status, error, message }` | `application/problem+json` (RFC 7807) |
| AI Catalog | `/v1/catalog/**` | `UserBearerAuth` | `X-Correlation-Id` | `{ status, error, message }` | `application/problem+json` (RFC 7807) |
| Secrets API | `/v1/admin/secrets/**` | `UserBearerAuth` (`ROLE_ADMIN`) | `X-Correlation-Id` | Plaintext secret values | Secret values stored and resolved via AES-256-GCM `v1.<nonce>.<ciphertext>` |
| User Tasks | `/v1/user-tasks/**` | `UserBearerAuth` (`ROLE_USER`) | `X-Correlation-Id` | `{ status, error, message }` | `application/problem+json` (RFC 7807) |
| Outbound Feign | Feign -> Downstream | `ServiceBearerAuth` | `X-Correlation-Id`, `traceparent` | Hardcoded token / basic auth | Keycloak client credentials resolved from encrypted DB secret |

### 3. Quant Backtest (`quant-backtest`)

| Method & Path | Auth Requirement | Headers | Old Error Response | New Error Response | Callers |
|---|---|---|---|---|---|
| `GET /v1/strategies/**` | `UserBearerAuth` | `X-Correlation-Id` | `{ detail: "..." }` | `application/problem+json` (RFC 7807) | Web UI, Job Service |
| `POST /v1/commands/**` | `UserBearerAuth` | `X-Correlation-Id`, `Idempotency-Key` | `{ detail: "..." }` | `application/problem+json` (RFC 7807) | Web UI |
| `GET /v1/datasets/**` | `UserBearerAuth` | `X-Correlation-Id` | `{ detail: "..." }` | `application/problem+json` (RFC 7807) | Web UI |
| `DELETE /internal/v1/datasets/:id` | `ServiceBearerAuth` | `X-Correlation-Id` | `{ detail: "..." }` | `application/problem+json` (RFC 7807) | `job-service` |

### 4. AI Agent SDK Service (`ai-agent-sdk-service`)

| Method & Path | Auth Requirement | Headers | Old Error Response | New Error Response | Callers |
|---|---|---|---|---|---|
| `POST /v1/ai-task/**` | `UserBearerAuth` / `ServiceBearerAuth` | `X-Correlation-Id`, `Idempotency-Key` | `{ errorMessage, errorCode }` | `application/problem+json` (RFC 7807) | `ai-agent-mcrs`, Web UI |
| `GET /v1/health` | None | `X-Correlation-Id` | `{ status: "ok" }` | `{ data: { status: "UP" }, correlationId }` | K8s Probes |

### 5. Facebook MCP (`mcp-platform/facebookmcp`)

| Method & Path | Auth Requirement | Validation Behavior | Rejection Status | Callers |
|---|---|---|---|---|
| `POST /mcp` | `UserBearerAuth` (role `mcp_user`) OR `ServiceBearerAuth` (scope `mcp:invoke`) | Pre-parse token verification before JSON body parse or session allocation; Body limit check (`MCP_MAX_BODY_BYTES`) | 401 Unauthorized, 403 Forbidden, 413 Payload Too Large | AI Agent, External Clients |
| `GET /mcp` | `UserBearerAuth` OR `ServiceBearerAuth` | SSE session initiation with pre-auth | 401 Unauthorized, 403 Forbidden | Streaming clients |
| `GET /health`, `GET /healthz` | None | Network-local Kubernetes probe | 503 if unready | K8s Probes |
| `ALL /`, `ALL /sse` (legacy) | Disallowed | Unmounted / removed | 404 Not Found | None |

### 6. File Microservice (`file-mcrs`)

| Surface | Method & Path Pattern | Auth Requirement | Headers | Error Contract |
|---|---|---|---|---|
| Storage Secrets | `/v1/admin/storage-secrets/**` | `UserBearerAuth` (`ROLE_ADMIN`) | `X-Correlation-Id` | `application/problem+json` (AES-256-GCM ciphertext in DB) |
| File Upload / Download | `/v1/files/**` | `UserBearerAuth` | `X-Correlation-Id` | `application/problem+json` (RFC 7807) |

---

## Migration and Compatibility Rules

1. **No `/v2` Compatibility Layer:** All `/v1` endpoints adopt the unified envelope and RFC 7807 error model simultaneously.
2. **Error Code Standard:** Error codes are fixed strings (e.g. `BAD_REQUEST`, `VALIDATION_ERROR`, `UNAUTHENTICATED`, `FORBIDDEN`, `NOT_FOUND`, `CONFLICT`, `PAYLOAD_TOO_LARGE`, `RATE_LIMITED`, `DEPENDENCY_UNAVAILABLE`, `INTERNAL_SERVER_ERROR`).
3. **Idempotency Enforcement:** All mutating commands requiring idempotency must pass `Idempotency-Key`. Re-requests with the same payload return cached responses; payload mismatches return `409 CONFLICT`.
4. **Secret Storage Ciphertext:** Plaintext secrets in DB must be migrated offline to `v1.<nonce>.<ciphertext>` before application deployment. Plaintext fallback is forbidden.