# Backend Clean Architecture Coding Standard

## Status

Approved architecture and coding rules for all backend services in `services/`.

## Scope and Explicit Exclusion

This standard applies to Java/Spring Boot, Node/TypeScript, Python/FastAPI, and MCP services.

The team deliberately does not standardize automatic formatting. There is no mandated formatter, indentation, line length, quote style, import ordering rule, or CI failure based only on formatter output. Preserve the established formatting of the file being changed.

## Target Architecture

Every service uses the same dependency direction:

```text
api / transport -> application / use cases -> domain / rules and ports
                                         ^
                         infrastructure / DB, HTTP, queue, secrets
```

`api` contains REST controllers/routes, MCP tools, and message consumers. `application` coordinates use cases and transaction boundaries. `domain` contains business models, policies, and port contracts. `infrastructure` implements persistence, HTTP clients, queues, and secret providers. `shared` contains only genuine cross-cutting primitives such as error contracts, correlation, authentication primitives, and observability.

No business rule belongs in `shared`, an API controller/route/tool, a repository, a worker/consumer, or an HTTP client.

## Naming and File Rules

- One public Java type per file; its filename matches the type.
- Java uses `PascalCase` types, `camelCase` methods and fields, `UPPER_SNAKE_CASE` constants, and lowercase packages.
- TypeScript file names use `kebab-case.ts`; Python file names use `snake_case.py`; both use `PascalCase` types/classes.
- `ctx`, `req`, `res`, and `dto` are allowed only at a transport boundary. Domain and application code uses an explicit business name.
- Do not introduce vague `Util`, `Helper`, `Manager`, `Common`, or `Base` types without a narrow and stated responsibility.
- A method over 40 lines or a class over 300 lines must be split by responsibility, except a clear mapper or query implementation.

## Boundaries and Types

- A feature owns its API, application, domain, and infrastructure code. Do not import another feature's implementation.
- A transport adapter validates input, obtains principal/correlation context, invokes a use case, and maps the response. It does not contain business flow.
- A repository only persists or queries data. An HTTP client only performs transport. Application code owns business orchestration.
- Do not use `any`, `Object`, `Map<String, Object>`, or `dict[str, Any]` in an API or business flow. Use a DTO, value object, schema, or typed error payload.
- Optional or nullable values are permitted only when business behavior permits their absence. Validate untrusted input at the boundary.
- Do not swallow errors with `catch (Exception ignored)`, `catch {}`, or `except Exception: pass`. A non-critical cleanup failure must be logged with a correlation ID; otherwise map and propagate it.
- Do not hardcode URLs, ports, credentials, roles, retry values, timeout values, or status strings. Use configuration, an enum, or a named constant.

## API, Failure, and Data Rules

- REST resources use `/v1/<plural-resources>`. A side-effect action uses `POST /v1/<resource>/{id}/actions/<action>`.
- Public REST errors contain `errorCode`, `message`, `correlationId`, and optional `fieldErrors`. MCP continues to use JSON-RPC errors.
- A business failure is never returned as HTTP 200. Dependency, database, secret, and validation failures are explicit; do not return a fake or default success result.
- A command that changes state or calls a downstream service uses an `Idempotency-Key`.
- Exactly one component owns retry for a downstream operation. It defines timeout, retryable status codes, and an error mapping.
- New filtering, sorting, or pagination queries live in a repository/storage adapter and require an index or a documented reason why one is unnecessary.

## Security and Observability

- Never log tokens, passwords, cookies, API keys, `Authorization` headers, sensitive request bodies, or unnecessary PII.
- A service-to-service request obtains its service-account configuration from the service's secret store and obtains a Keycloak client-credentials token. Credentials are never hardcoded or defaulted in source code.
- Every outbound HTTP request has a timeout, correlation ID propagation, and typed error mapping.
- Every inbound request records completion or failure with its correlation ID. Services emit latency, error-count, and dependency-failure metrics.

## Stack Rules

### Java and Spring Boot

Use `modules/<feature>/api`, `application`, `domain`, and `infrastructure/{entity,repository,storage,client}`.

- Controller -> `Service extends BaseService` -> `Storage` -> Repository/MongoTemplate.
- The service must not inject a repository directly. `Storage` is the infrastructure adapter and encloses persistence queries.
- Request and response DTOs are separate from entities. Use `mapperUtil`; use `BusinessException` with `BusinessErrorCode` for business failure.
- Synchronous REST service calls use Feign. Streaming uses WebClient. A Feign interceptor obtains the service-account token from `SecretStorage`.
- Flowable delegates report failure through BPMN state or `BpmnError`; business workflows invoke AI through an AI call activity, not a direct executor delegate.

### Node and TypeScript

Use `api`, `application`, `domain`, and `infrastructure` within a feature or service root.

- Routes/controllers belong to `api`; use cases to `application`; Mongo/Mongoose, Axios, Keycloak, and queue clients to `infrastructure`.
- Validate HTTP input and configuration with Zod. Use inferred types instead of `any`.
- Middleware order is security, body limit, correlation, authentication, router, then error handler.
- Do not call Axios from a route or application use case. An integration adapter owns the HTTP call and its timeout/error mapping.

### Python and FastAPI

Use `api`, `application`, `domain`, and `infrastructure`, following `quant-backtest` as the reference.

- API modules perform dependency injection and request/response mapping only.
- Application code depends on typed `Protocol` ports; Mongo and HTTP implementations are in infrastructure.
- Use Pydantic settings and DTOs. An `httpx.AsyncClient` has explicit lifecycle ownership.
- Dependency failure becomes `AppException`; it must not be converted into a safe-looking domain result.

### MCP

- An MCP tool is an API adapter: validate Zod input, authorize, invoke an application service, and map a protocol result.
- Facebook/session/HTTP/concurrency implementation belongs in infrastructure.
- Stdio and Streamable HTTP must provide the same tool semantics. Invalid JSON-RPC input returns a protocol error rather than being silently ignored.
- Each external tool call has a timeout, concurrency/rate limit, and safe audit log.

## Tests, CI, Git, and Review

- Each use case has tests for happy path, validation, not-found, and dependency failure. Each important adapter has a contract test.
- Every bug fix has a regression test.
- CI runs static type checking, unit/contract tests, build, and secret scanning. Java builds must not use `-DskipTests`.
- A PR must not add a warning, untyped boundary, swallowed exception, skipped test, or fallback success path.
- A PR has one purpose; do not combine a feature, behavior refactor, and broad formatting change.
- Commit messages follow Conventional Commits. Do not commit `.env`, logs, build output, virtual environments, or dependency directories.
- PR description records architecture boundary impact, API/DB impact, secret/auth impact, test evidence, and rollback notes.

## Migration Order

1. Preserve `quant-backtest` as the Python reference and remove its dependency fallbacks.
2. Move `ai-agent-mcrs` feature by feature while retaining mandatory Spring `Storage` boundaries; remove hardcoded service credentials.
3. Move `ai-agent-sdk-service` and `job-service` feature by feature to explicit API/application/domain/infrastructure boundaries.
4. Convert `file-mcrs` from legacy `app/domain` layout to the target layout.
5. Build `develop-tool-consumer` and `trade-bot-mcrs` directly in the target layout rather than migrating empty scaffolding.
6. Split MCP tools from their infrastructure integrations where the boundary is still mixed.

New code follows this standard immediately. A touched legacy feature migrates only the boundary it touches; do not perform an unrelated big-bang rewrite.
