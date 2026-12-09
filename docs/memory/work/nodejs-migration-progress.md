---
title: Node.js migration progress
type: work
permalink: code/work/nodejs-migration-progress
updated: 2026-12-09
---

# Node.js migration progress

## Decisions to preserve

- Callback URLs use HTTP only; no hostname allowlist or `workspaceId`. Keycloak service-account identity owns runs. Keep callback URL timeout at 10 seconds and reject redirects.
- Preserve the user-owned GCM patch/tests in the core submodule.
- Error responses use the agreed envelope.
- Do not edit Java `ai-agent-mcrs`, publish packages, deploy, or remove the SDK legacy route. Legacy removal still needs seven days of zero usage and explicit confirmation.
- Do not stage or revert pre-existing dirty changes, including user-owned diffs under core-common.

## Completed core packages

- `core-common`: envelope, errors, JSON codec, publishable package, Java-compatible null/serialization behavior; commits `6fb1734`, `fb9eb16`, `3a8c7c3`.
- `core-logging`: structured logs, context, redaction, bounded Elasticsearch transport; commits `ef98d1d`, `3f959c0`, `9ee8bd9`.
- `core-web`: HTTP middleware, envelopes, JSON media guard; commits `bb1a518`, `e424525`, `4499d0c`.
- `core-security`: Keycloak JWT/permissions and context-path matching; commits `9889679`, `751c6e3`.
- `core-starter`: committed as `43ff8c1`. Includes strict Zod config, context/auth middleware, JSON parsing before auth, lifecycle/readiness/shutdown, probes/Prometheus metrics, OpenAPI route generation, and nested-router tracking. Reviewed PASS; 14/14 tests, both typechecks, build, pack dry-run, audit 0 vulnerabilities, diff-check pass. Nested Swagger routers must come from `Application.createRouter()`; unknown nested mounts fail startup when Swagger is enabled.

## Remaining work and gates

- Implement/review `core-mongo` and `core-client`, then complete the remaining SDK migration phases.
- MCRS internal API work and Java contract fixture are external gates; Java remains out of scope.
- Do not publish without registry permission approval. Do not remove legacy SDK routes before the 7-day usage gate and explicit confirmation.
