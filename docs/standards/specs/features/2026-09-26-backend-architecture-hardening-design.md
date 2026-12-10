# Backend Architecture Hardening and V1 API Migration

## Status

Approved for planning. This design is a coordinated breaking release across backend services, MCP, API clients, and the web application.

## Scope

Services in scope:

- `ai-agent-mcrs`
- `ai-agent-sdk-service`
- `develop-tool-consumer`
- `file-mcrs`
- `job-service`
- `mcp-platform/facebookmcp`
- `quant-backtest`
- `trade-bot-mcrs`

This release changes the following cross-cutting concerns together:

1. Secret persistence and service-to-service credentials.
2. Keycloak authorization for REST and MCP HTTP transport.
3. The complete `/v1` success, error, pagination, and idempotency contract.
4. OpenAPI 3.1, contract tests, and CI quality gates.
5. Clean Architecture boundaries for outbound HTTP and persistence adapters.

Out of scope by explicit decision: Job Service keeps arbitrary configured target URLs. No hostname allowlist, service catalog, or egress policy is introduced in this release. This retains the SSRF risk documented in ADR-004.

## Requirements

### Functional

- A secret value is never stored as plaintext after the migration cutover.
- A service gets its own client credentials from its own secret collection and obtains a Keycloak client-credentials token for each downstream audience.
- REST public endpoints accept user JWTs; internal endpoints accept only service-account JWTs.
- MCP HTTP accepts both user JWTs and service-account JWTs, with distinct role and scope checks before an MCP session is created.
- Every `/v1` error uses RFC 7807 Problem Details. No business failure returns HTTP 200.
- Every collection endpoint has documented filtering, sorting, and pagination.
- Every state-changing or downstream-triggering command has an `Idempotency-Key` policy.

### Non-functional

- Missing, malformed, expired, or undecryptable secrets fail closed.
- Authentication and authorization are checked before request body parsing that can allocate unbounded memory or create an MCP session.
- All inbound and outbound service calls propagate `X-Correlation-Id` and W3C `traceparent`.
- Each service emits request latency, error count, authorization failure, and dependency failure metrics.
- Every service exposes a valid OpenAPI 3.1 document and has contract tests for changed endpoints.
- CI must run tests, type checking, build, OpenAPI lint, and secret scanning. It must not skip tests.

## Target Architecture

```mermaid
flowchart LR
  User[Web or API Client] --> Gateway[API Gateway]
  Gateway -->|User JWT| PublicApi[Public /v1 APIs]
  Gateway -->|User JWT| Mcp[MCP HTTP /mcp]

  PublicApi -->|M2M JWT| InternalApi[Internal /internal/v1 APIs]
  PublicApi -->|M2M JWT| Mcp

  Keycloak[Keycloak] --> Gateway
  Keycloak --> PublicApi
  Keycloak --> InternalApi
  Keycloak --> Mcp

  K8sSecret[Kubernetes Secret\nservice encryption key] --> Crypto[Secret crypto provider]
  Crypto --> SecretStore[(Per-service secret collection)]
  PublicApi --> SecretStore
  InternalApi --> SecretStore
```

Each service retains its own database and secret collection. It must not read another service's collection. The service calling a dependency owns its token acquisition, timeout, retry policy, and typed error mapping.

## Secret and Credential Design

### Secret record

Secrets are stored only in the calling service's secret collection. The persisted value uses a versioned AEAD ciphertext format:

```text
v1.<base64-nonce>.<base64-ciphertext-and-tag>
```

- `v1` uses AES-256-GCM.
- `SECRET_ENCRYPTION_KEY` is a base64-encoded 256-bit key mounted from a Kubernetes Secret. It is not committed, defaulted, or printed.
- Secret records retain `keyVersion`, `rotationVersion`, `createdAt`, and `updatedAt` metadata.
- A dedicated offline migration encrypts all existing plaintext before the application deployment. The new runtime rejects plaintext values. There is no plaintext runtime fallback.
- Key rotation is a maintenance operation: write a new key version, re-encrypt all rows, verify every row, then retire the old key. Rolling back to a binary that expects plaintext is prohibited after cutover.

### Credential use

- Java synchronous inter-service REST uses Feign and a request interceptor backed by `SecretStorage`.
- Node and Python use a typed infrastructure HTTP adapter backed by their service secret repository.
- `job-service` accepts only `SECRET_REF` for outbound authentication. Basic credentials, API keys, and Keycloak client credentials cannot be embedded in a JobConfig.
- A missing secret, invalid secret type, token failure, or decryption failure is a typed dependency failure. It is never converted into an authorization header or default token.

## Authentication and Authorization

| Surface | Principal | Required validation | Authorization |
|---|---|---|---|
| Public `/v1/**` | User JWT | issuer, signature, expiry, audience | endpoint role or permission |
| Internal `/internal/v1/**` | Service-account JWT | issuer, signature, expiry, service audience | service scope |
| MCP `/mcp` | User or service-account JWT | validation before body parse/session allocation | MCP role for users; MCP scope and audience for services |
| Health probes | Kubernetes probe | network-local only | no application principal |

The MCP server exposes only `/mcp` and health endpoints. It does not accept protocol traffic on `/`, and legacy SSE endpoints are removed unless a named consumer proves it needs them. Requests larger than the configured MCP JSON-RPC body limit are rejected with `413`; malformed JSON-RPC returns a JSON-RPC protocol error; invalid tokens return `401`; insufficient roles or scopes return `403`.

## API Contract

### URL and method rules

- Public resources use `/v1/<plural-resource>`.
- Internal resources use `/internal/v1/<plural-resource>` and are never exposed through public API documentation for end users.
- A state action uses `POST /v1/<resources>/{id}/actions/<action>`.
- `POST` resource creation returns `201` and `Location`; accepted asynchronous work returns `202`; successful deletion returns `204`.
- A breaking release updates every existing `/v1` client in the same deployment. No `/v2` compatibility layer is created.

### Success envelopes

Single-resource success:

```json
{
  "data": {},
  "correlationId": "req-123"
}
```

Collection success:

```json
{
  "data": [],
  "page": {
    "number": 0,
    "size": 20,
    "totalElements": 0,
    "totalPages": 0
  },
  "correlationId": "req-123"
}
```

Cursor pagination may replace `page` only when offset pagination is not safe for the resource. The OpenAPI document must state the cursor ordering and consistency semantics.

### Error envelope

Every non-success REST response is `Content-Type: application/problem+json`:

```json
{
  "type": "https://api.devtool.local/problems/validation-error",
  "title": "Validation failed",
  "status": 422,
  "detail": "target.url must be an absolute URL",
  "instance": "/v1/job-configs",
  "errorCode": "VALIDATION_ERROR",
  "correlationId": "req-123",
  "fieldErrors": [
    { "field": "target.url", "code": "INVALID_FORMAT", "message": "Must be an absolute URL" }
  ]
}
```

Error mapping is fixed across stacks:

| Situation | Status | `errorCode` |
|---|---:|---|
| Invalid syntax or required field | 400 | `BAD_REQUEST` |
| Semantic validation failure | 422 | `VALIDATION_ERROR` |
| Missing or invalid token | 401 | `UNAUTHENTICATED` |
| Principal lacks access | 403 | `FORBIDDEN` |
| Resource missing | 404 | `NOT_FOUND` |
| Idempotency or state conflict | 409 | `CONFLICT` |
| Request body exceeds limit | 413 | `PAYLOAD_TOO_LARGE` |
| Rate limited | 429 | `RATE_LIMITED` |
| Downstream unavailable or secret failure | 503 | `DEPENDENCY_UNAVAILABLE` |

The `Idempotency-Key` is required for commands that create state or initiate downstream work. The service stores the request fingerprint and response. Same key plus different fingerprint returns `409`; a request in progress returns `409` or `503` only when a documented retry contract requires it.

### OpenAPI 3.1 profile

Every service owns its complete `openapi.yaml` or generated equivalent. The following common components are mandatory:

```yaml
openapi: 3.1.0
components:
  securitySchemes:
    UserBearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
    ServiceBearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    Problem:
      type: object
      required: [type, title, status, detail, instance, errorCode, correlationId]
      properties:
        type: {type: string, format: uri}
        title: {type: string}
        status: {type: integer}
        detail: {type: string}
        instance: {type: string}
        errorCode: {type: string}
        correlationId: {type: string}
        fieldErrors:
          type: array
          items:
            type: object
            required: [field, code, message]
            properties:
              field: {type: string}
              code: {type: string}
              message: {type: string}
```

OpenAPI operations document security requirements, request examples, response examples, idempotency requirements, rate limits, and every `4xx` or `5xx` problem response.

## Clean Architecture Rules Applied by This Release

- API controllers, Express routes, FastAPI routers, message consumers, and MCP tools validate and map only.
- Application use cases own orchestration, idempotency, and transaction boundaries.
- Domain owns business state and ports, never framework clients.
- Infrastructure owns Mongo/Mongoose, Feign, Axios, httpx, Keycloak, queue, secret crypto, and MCP transport implementations.
- Java keeps `Controller -> Service extends BaseService -> Storage -> Repository/MongoTemplate`; services use `mapperUtil` and `BusinessException`/`BusinessErrorCode`.
- Java business BPMN invokes AI through a call activity; delegates report a BPMN failure or explicit failed state and never manufacture success after an exception.
- Typed request/response DTOs replace `Map<String, Object>`, `any`, and `dict[str, Any]` at API and business boundaries.

## ADRs

### ADR-001: Coordinated breaking `/v1` release

**Status:** Accepted.

**Decision:** All `/v1` clients and services move to the common success and RFC 7807 error contract in one release.

**Alternatives:** Preserve the current envelope; introduce `/v2` with a compatibility period.

**Consequences:** API behavior is coherent immediately and only one contract is maintained. The release needs a complete client inventory, contract-test gate, and coordinated rollback before database migration cutover.

### ADR-002: Per-service encrypted secret store using Kubernetes Secret master keys

**Status:** Accepted.

**Decision:** Each service encrypts its own secret collection using AES-256-GCM and a versioned master key mounted from a Kubernetes Secret.

**Alternatives:** Plaintext Mongo secrets; a shared external secret manager; source-configured credentials.

**Consequences:** No new platform dependency is added and services keep data ownership. Kubernetes Secret access and rotation become high-sensitivity operational procedures. The initial migration requires downtime for secret writes.

### ADR-003: Keycloak user and service authentication at all HTTP boundaries

**Status:** Accepted.

**Decision:** Public APIs and MCP accept user JWTs; internal APIs and MCP accept service-account JWTs with distinct audiences and scopes.

**Alternatives:** Network-only trust; static API keys; user tokens for inter-service calls.

**Consequences:** Authorization is explicit and auditable. Every caller needs registered Keycloak clients, roles, scopes, and audience mappings.

### ADR-004: Retain arbitrary Job Service target URLs

**Status:** Accepted risk.

**Decision:** Do not add a service catalog, hostname allowlist, or egress restriction for Job Service targets in this release.

**Alternatives:** Internal service catalog; external HTTPS hostname allowlist; network policy enforcement.

**Consequences:** Operational flexibility remains, but SSRF and credential-exfiltration risk remains. Job configuration write access must stay tightly role-restricted and fully audited. This decision must be reviewed before exposing Job configuration to wider user roles.

## Delivery and Cutover Plan

Implementation happens in phases, but production deployment is one coordinated release.

1. Establish shared API problem profile, correlation/tracing middleware, OpenAPI lint, contract-test harness, CI test gates, and secret scanning.
2. Implement encrypted per-service secret adapters and offline secret migration tooling. Verify no plaintext remains before cutover.
3. Register Keycloak clients, user roles, service scopes, and token audiences. Apply shared authorization middleware/filters.
4. Migrate Java Feign clients, Node/Python typed HTTP adapters, and Job `SECRET_REF` authentication. Remove hardcoded/default credentials and fallback paths.
5. Harden MCP HTTP transport: bearer validation before session creation, route reduction, body limits, concurrency limits, and structured audit events.
6. Convert every `/v1` endpoint and client to the common contract. Generate and lint every OpenAPI 3.1 document; run cross-service contract tests.
7. Run data migration rehearsal, restore rehearsal, full integration tests, and a release readiness review. Cut over during the maintenance window.

## Verification Gates

- Secret migration reports the exact pre- and post-migration record count, with zero plaintext records after verification.
- A service without a valid encryption key fails startup; an invalid ciphertext returns a typed dependency failure without exposing data.
- Tests prove unauthenticated MCP requests cannot create a session; user JWT and M2M JWT authorization are independently tested.
- Tests cover all Problem Details mappings, pagination metadata, idempotency collisions, and Keycloak audience/scope failures.
- Java CI runs `mvn test` without `-DskipTests`; Node CI runs test, typecheck, and build; Python CI runs pytest, Ruff, and mypy.
- `npx @redocly/cli lint <service-openapi-file>` passes for every service contract.
- Deployment rollback is permitted only before secret cutover. After cutover, recovery uses a forward-fix release compatible with ciphertext.
