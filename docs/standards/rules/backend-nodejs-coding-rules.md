# Quy tắc code Backend — Node.js / TypeScript

> **Mục tiêu duy nhất: người khác mở file ra là hiểu ngay, sửa không sợ vỡ chỗ khác.**
>
> **PHẢI** = bắt buộc, review sẽ chặn. **NÊN** = mặc định, được lệch nếu ghi lý do trong PR.
>
> Stack chuẩn: **Node.js 24 LTS, TypeScript 5.x (strict, ESM/NodeNext), Express 5, Zod 4, MongoDB Node.js Driver, npm, tsoa/OpenAPI**. Dùng `node:test`, `node:assert/strict` và `tsx` cho test theo cấu hình hiện tại.
>
> HTTP service dùng `@devtoolapplication/core-starter` và các package core cần thiết thuộc `develop-tool-nodejs-core-lib` từ dòng **1.x** sau khi được phát hành. Service không tự viết lại hạ tầng dùng chung (mục 2.5). Không bắt buộc đổi sang NestJS, ORM hay DI container.
>
> **Trạng thái:** bản 2, sửa theo `specs/reviews/2026-12-03-nodejs-core-docs-review.md`. Đây là chuẩn đích. Core 1.x chưa publish. Repo cũ áp dụng theo PR migration (mục 15), không đổi hợp đồng API hoặc dữ liệu đang chạy một cách âm thầm.
>
> **Tài liệu cùng bộ:** rule này là bản Node.js của `rules/be-code-structure-rules.md` (**Rule Java**). Phân quyền theo `rules/be-keycloak-authorization-rules.md` (**Rule Keycloak**), triển khai theo `rules/deployment-k8s-rules.md` (**Rule Deploy**). Hợp đồng HTTP, API core và thiết kế package theo `specs/nodejs-core-lib-java-parity-refactor.md` (**Parity**, phụ lục B là thiết kế từng package). Migrate `ai-agent-sdk-service`: `specs/ai-agent-sdk-service-migration.md`. Hợp đồng gốc nằm ở `specs/2026-12-03-core-lib-starters-design.md` (**Spec Java**) mục 5. Chỗ nào rule này khác Rule Java, mục 2.6 ghi rõ lý do; ngoài các chỗ đó, Rule Java áp dụng nguyên vẹn.

## Mục lục

1. [5 nguyên tắc cốt lõi](#1-5-nguyên-tắc-cốt-lõi)
2. [Cấu trúc thư mục và core lib](#2-cấu-trúc-thư-mục-và-core-lib)
3. [Mỗi loại file/class làm gì](#3-mỗi-loại-fileclass-làm-gì)
4. [Đặt tên](#4-đặt-tên)
5. [Đặt tên function/method và mapping](#5-đặt-tên-functionmethod-và-mapping)
6. [Util dùng chung](#6-util-dùng-chung)
7. [Khi nào tách function — khi nào không](#7-khi-nào-tách-function--khi-nào-không)
8. [Viết code dễ đọc](#8-viết-code-dễ-đọc)
9. [Express, API, MongoDB và cấu hình](#9-express-api-mongodb-và-cấu-hình)
10. [Thư viện bên thứ ba](#10-thư-viện-bên-thứ-ba)
11. [Async, job nền, CLI và streaming](#11-async-job-nền-cli-và-streaming)
12. [Bảo mật, logging và vận hành](#12-bảo-mật-logging-và-vận-hành)
13. [Ví dụ một module hoàn chỉnh](#13-ví-dụ-một-module-hoàn-chỉnh)
14. [Test, kiểm tra kiến trúc và checklist review](#14-test-kiểm-tra-kiến-trúc-và-checklist-review)
15. [Áp dụng cho repository hiện tại](#15-áp-dụng-cho-repository-hiện-tại)

---

## 1. 5 nguyên tắc cốt lõi

1. **Chia theo nghiệp vụ trước, theo tầng sau.** Mọi thứ của `ai-task` nằm trong `modules/ai-task/`, trừ adapter công nghệ và phần dùng chung thực sự.
2. **Mỗi file/class một lý do để sửa.** Controller nhận HTTP, service điều phối, domain tính toán, repository truy vấn, adapter giao tiếp bên ngoài. Dùng function thuần nếu không có state/dependency; không tạo class chỉ để chứa static method.
3. **Kiểu dữ liệu thay cho comment.** Trạng thái dùng literal union hoặc enum; dữ liệu có hình dạng dùng `type`/`interface` rõ ràng. Không `any`, không object tự do cho dữ liệu có hợp đồng cố định. TypeScript chỉ kiểm tra lúc compile; dữ liệu từ bên ngoài phải validate runtime.
4. **Lỗi phải lộ ra.** Không nuốt exception, không biến cấu hình sai thành mặc định, không trả thành công khi thao tác bắt buộc thất bại. Phân biệt không tìm thấy, lỗi nghiệp vụ và lỗi kỹ thuật.
5. **Tính toán tách khỏi I/O.** Domain không gọi Mongo, Redis, HTTP, filesystem, child process hoặc đồng hồ hệ thống trực tiếp. Truyền dữ liệu, thời gian hoặc năng lực cần thiết qua biên rõ ràng để test thuần.

---

## 2. Cấu trúc thư mục và core lib

### 2.1. Toàn service — cùng cấu trúc với Java (PHẢI)

```text
src/
├── main.ts                         # Composition root, start, shutdown
├── app.ts                          # Lắp Express qua core, không listen
├── modules/                        # Mỗi nghiệp vụ một module
│   ├── ai-task/
│   ├── agent-catalog/
│   └── agent-runtime/
├── integrations/                   # Adapter hệ thống ngoài, SDK
│   ├── codex/
│   ├── claude/
│   └── callback/
└── common/                         # Dùng ở ≥ 2 module, không thuộc nghiệp vụ nào
    ├── error/                      # <Service>ErrorCode
    ├── security/                   # Permissions
    ├── cache/                      # CacheNames
    ├── task/                       # TaskRunner, bounded queue
    ├── config/                     # Cấu hình riêng service, clock…
    ├── port/                       # Port dùng chung ≥ 2 module
    └── util/                       # Util riêng service
```

- **PHẢI** dùng cùng tên và vị trí các tầng như rule Java. `main.ts` / `app.ts` là phần bootstrap tương ứng với Application.java; không chứa nghiệp vụ.
- Không tạo `shared/`, `utils/`, `services/`, `controllers/`, `config/` hoặc `repositories/` ở root `src/`. Config chung vào `common/config`; config riêng module vào `infrastructure/config`.
- Không đưa `ApiResponse`, `PageResponse`, lỗi chuẩn, JWT validator, request context, logger, Mongo connection chung vào service nếu core đã cung cấp.
- CLI/worker không có HTTP chỉ dùng package core phù hợp; không tạo `api/` rỗng hoặc cài starter HTTP.

### 2.2. Một module — cùng vị trí với Java (PHẢI)

```text
modules/ai-task/
├── api/
│   ├── AiTaskController.ts
│   ├── AiTaskRoutes.ts              # Riêng Express: đăng ký route bằng secureRoutes
│   ├── anonymous/                   # Chỉ khi có route /v1/public/** (giống package api.anonymous của Java)
│   ├── request/
│   │   └── StartAiTaskRequest.ts    # Zod schema + request type
│   └── response/
│       └── AiTaskResponse.ts
├── application/
│   ├── AiTaskCommandService.ts
│   ├── AiTaskQueryService.ts
│   ├── AiTaskRunner.ts              # Nếu có job nền
│   └── command/
│       ├── StartAiTaskCommand.ts
│       └── AiTaskSearchCriteria.ts
├── domain/
│   ├── model/
│   │   ├── AiTask.ts
│   │   ├── AiTaskEvent.ts
│   │   └── TaskCallback.ts          # Port riêng module
│   ├── type/
│   │   └── TaskStatus.ts
│   └── policy/
│       └── TaskTransitionPolicy.ts
└── infrastructure/
    ├── persistence/
    │   ├── AiTaskEntity.ts           # BSON document type + mapping
    │   ├── AiTaskRepository.ts       # Interface truy vấn/ghi dữ liệu
    │   └── AiTaskRepositoryImpl.ts   # MongoDB driver, query
    └── config/
        └── AiTaskProperties.ts
```

| Thư mục | Chứa | Không được chứa |
|---|---|---|
| `api` | Controller, routes, kỹ thuật HTTP/NDJSON/SSE riêng module | Nghiệp vụ, DB, CLI |
| `api/request` | `…Request` và Zod schema tương ứng | Entity, logic nghiệp vụ |
| `api/response` | `…Response`, mapping thuần, metadata OpenAPI | I/O, entity |
| `application` | `…CommandService`, `…QueryService`, runner, use case, transaction boundary | Express Request/Response, query Mongo thủ công, thuật toán dài |
| `application/command` | `…Command` (ghi), `…Criteria` (lọc) | Express, DTO phụ thuộc transport |
| `domain/model` | Model, value object, port riêng module | Express, Mongo, kiểu SDK, I/O |
| `domain/type` | Literal union, enum, kiểu phân loại | I/O |
| `domain/<nhóm>` | Logic thuần theo chức năng: `simulation`, `metrics`, `policy`… | I/O, đọc config ngầm |
| `infrastructure/persistence` | `…Entity`, `…Repository`, `…RepositoryImpl`, `…RepositoryCustom` nếu thực sự cần | Nghiệp vụ |
| `infrastructure/config` | `…Properties`, `…Config` riêng module | Tự đọc env rải rác |

**Không tạo cấu trúc song song** `application/query`, `domain/port`, `infrastructure/streaming`, `common/http` cho các trách nhiệm đã có vị trí chuẩn ở trên. Port hệ thống ngoài riêng module đặt tại `domain/model`; port dùng ở ≥ 2 module đặt tại `common/port`. Logic replay/subscription nghiệp vụ đặt ở `application`; ghi response, heartbeat và cleanup kết nối HTTP đặt ở `api` (hoặc `core-web` nếu dùng chung). Hạ tầng kỹ thuật đặc thù chưa có vị trí chuẩn chỉ được thêm nhóm có tên rõ khi có nhu cầu thật và ghi lý do trong PR; không tạo tầng mới để đổi tên một tầng sẵn có.

Test đặt cạnh source (`*.test.ts`); integration/contract test cần hạ tầng có thể tách `test/integration/`, `test/contract/`. Không trộn test vào public exports hoặc production build output.

### 2.3. Hướng phụ thuộc (PHẢI)

```text
api ──► application ──► domain
             │             ▲
             ▼             │
      infrastructure ──────┘

integrations ──► domain/model hoặc common/port
main.ts / app.ts ──► lắp concrete implementation
```

- `domain` không import `application`, `api`, `infrastructure`, `integrations`, framework hoặc SDK công nghệ. Có thể dùng `core-common` thuần nếu phù hợp; port chỉ là hợp đồng, domain logic không tự gọi I/O.
- Giống Java, `application` gọi repository của chính module, khai báo tại `infrastructure/persistence`. Với TypeScript, inject interface `…Repository`, implementation `…RepositoryImpl` được lắp tại composition root. Application không import Mongo driver, concrete implementation, Entity lưu trữ hoặc SDK; repository trả model nội bộ. Không tạo DAO/Storage trung gian chỉ để gọi lại repository.
- `application` gọi hệ thống ngoài qua port ở `domain/model` hoặc `common/port`. Không đưa Express types vào use case.
- `api` không import persistence hay adapter. **Không bao giờ trả Entity Mongo nguyên bản ra HTTP.** Mapping domain/result sang API response ở biên API.
- Module A không import repository hoặc file nội bộ của module B. Cần dữ liệu của B → dùng QueryService/public contract của B. Cần ghi → gọi CommandService hoặc phát event theo hợp đồng.
- `common` không import `modules`; adapter dùng chung nhiều module dựa vào `common/port`. `integrations` chỉ triển khai port, không gọi ngược controller/service nghiệp vụ. Composition root được phép biết concrete implementation để lắp ghép.
- `import type` vẫn là dependency kiến trúc. Không dùng để lách luật. Không circular dependency; `index.ts` ở biên module chỉ export public API cần thiết.

**Bảng tra nhanh khi chuyển Java ↔ Node.js:**

| Tìm gì | Cùng đường dẫn ở cả hai |
|---|---|
| Khởi động ứng dụng | Java `<Service>Application.java` ↔ Node `main.ts` (composition root) + `app.ts` (đăng ký route) |
| Endpoint | `modules/<nghiệp-vụ>/api` |
| Endpoint công khai | `api/anonymous` |
| Request / Response | `api/request`, `api/response` |
| Use case đọc / ghi | `application` |
| Command / Criteria | `application/command` |
| Model / port / trạng thái | `domain/model`, `domain/type` |
| DB / query | `infrastructure/persistence` |
| Cấu hình module | `infrastructure/config` |
| Adapter SDK / API ngoài | `integrations/<provider>` |
| Quyền, mã lỗi, util dùng chung | `common/security`, `common/error`, `common/util` |

Tên thư mục module: Java dùng package viết liền (`modules.aitask`), Node dùng kebab-case (`modules/ai-task`). Khi một nghiệp vụ có ở cả hai stack, README của service ghi bảng ánh xạ tên module.

### 2.4. Khi nào tạo thư mục con

| Tình huống | Quy tắc |
|---|---|
| Hơn 10 file production cùng cấp | PHẢI tách theo nhóm trách nhiệm; không tính test/fixture đi kèm |
| Từ 3 file phục vụ cùng một chức năng con | NÊN gom nhóm |
| Một file duy nhất, không dự kiến thêm | Không tạo thêm thư mục chỉ để đủ tầng; vẫn giữ biên kiến trúc |
| File chứa nhiều class/nhóm export độc lập | Tách theo lý do thay đổi; type nhỏ đi cùng implementation được phép |
| Module có nghiệp vụ độc lập, lifecycle riêng | Cân nhắc module con, tránh tạo module chỉ để giảm số dòng |

### 2.5. Dùng core lib (PHẢI)

Core đích là một repository `develop-tool-nodejs-core-lib`, quản lý bằng npm Workspaces, publish từng package độc lập lên GitHub Packages. Scope npm viết thường `@devtoolapplication`.

```text
develop-tool-nodejs-core-lib/
├── package.json                  # private: true, workspaces: ["packages/*"]
├── package-lock.json
├── tsconfig.base.json
├── tsconfig.json                 # Project references/build order nếu sử dụng
├── eslint.config.js
└── packages/
    ├── core-common/
    ├── core-web/
    ├── core-security/
    ├── core-logging/
    ├── core-starter/
    ├── core-mongo/
    ├── core-client/
    ├── core-redis/               # Tương lai, khi có nhu cầu
    └── core-kafka/               # Tương lai, khi có nhu cầu
```

| Package | Khai báo khi | Cung cấp (hợp đồng đích) |
|---|---|---|
| `core-common` | Dùng qua starter hoặc khai báo trực tiếp ở non-HTTP | `ApiResponse`, `PageResponse`, `ErrorCode`, `CommonErrorCode`, `AppException`, lỗi chuẩn, `Ensure`, `TextUtils`, `JsonCodec` |
| `core-web` | Qua starter, hoặc HTTP app cần lắp riêng | `sendResponse`, `GlobalExceptionHandler`, pagination, CORS, not-found, trace filter |
| `core-security` | Qua starter, hoặc worker cần JWT | `JwtValidator`, `AuthenticationFilter`, `anyRole`, `secureRoutes`, `requirePermission`; test helper `jwtWithRoles` qua `@devtoolapplication/core-security/testing` |
| `core-logging` | Qua starter, hoặc non-HTTP | Logger, `RequestContext` (AsyncLocalStorage), trace ID, console/Elasticsearch transport |
| `core-starter` | **Mọi HTTP service** | `createApplication`, middleware chain, config chung, cổng management (probe, metrics), lifecycle/shutdown; re-export public API phổ biến từ bốn package trên |
| `core-mongo` | Dùng MongoDB | `connectMongo`, connection lifecycle, audit types/helpers |
| `core-client` | Gọi API ngoài/service khác | HTTP client timeout, dịch lỗi, Keycloak token service, token cache |
| `core-redis` | Cache thực sự cần | Cache contract, TTL, Redis implementation; chưa triển khai ở v1 đầu |
| `core-kafka` | Messaging thực sự cần | Event publisher, producer/consumer; chưa triển khai ở v1 đầu |

**Tên module core:** dùng cùng tên artifact với Java ở biên service: `core-starter`, `core-common`, `core-mongo`, `core-client`, `core-redis`, `core-kafka`; `core-jpa` là riêng Java (Node.js chỉ thêm module persistence khác khi có nhu cầu). `core-web`, `core-security`, `core-logging` là package cấu thành starter trong Node.js, không buộc HTTP service khai báo riêng nếu dùng qua public exports của starter.

**Dependency:** `core-common` không có dependency Express/Mongo/Redis/HTTP SDK; `core-starter` phụ thuộc common/web/security/logging, không kéo Mongo/Redis/Kafka/client vào mọi app. `core-web`/`core-security`/`core-logging` có thể phụ thuộc common và dependency hạ tầng cần thiết theo DAG rõ ràng; không phụ thuộc ngược starter. `core-mongo`/`core-client` chỉ phụ thuộc các package nền cần dùng. Không import gây kết nối hoặc side effect ngầm.

**Ví dụ dependency đích của một HTTP service dùng Mongo và gọi API:**

```json
{
  "name": "ai-agent-sdk-service",
  "private": true,
  "type": "module",
  "engines": { "node": "24.x" },
  "dependencies": {
    "@devtoolapplication/core-starter": "1.0.0",
    "@devtoolapplication/core-mongo": "1.0.0",
    "@devtoolapplication/core-client": "1.0.0",
    "express": "^5.2.1",
    "zod": "^4.2.1"
  }
}
```

Ví dụ chỉ minh họa một phần dependency; service vẫn khai báo SDK nghiệp vụ, Mongo driver nếu trực tiếp dùng kiểu/API của driver và devDependencies cần thiết. Package được import trực tiếp phải là dependency trực tiếp, hoặc import qua public re-export đã công bố của starter. Không dựa vào npm hoisting để import dependency bắc cầu. Framework dùng chung có thể dùng peer dependency với range tương thích để tránh nhiều bản không tương thích; khai báo và test rõ ở core.

**Quản lý version:** npm không có Maven Parent/BOM tương đương trực tiếp. Dùng fixed-version release cho các core package đã phát hành, đồng bộ version nội bộ, khai báo version core cùng dòng release trong service và commit lockfile. CI kiểm tra version lệch và nhiều bản `core-common` có thể làm hỏng `instanceof`. Không chạy `npm update` tùy ý trong deploy. Dùng `npm ci`; token registry lấy từ secret CI, không commit token vào `.npmrc`.

| Đặt trong core | Đặt trong service |
|---|---|
| Envelope, lỗi chuẩn, trace, auth, logging, lifecycle | Nghiệp vụ và orchestration riêng |
| Mongo connection, audit helper, HTTP client chuẩn | Mongo collection, index, repository, request schema nghiệp vụ |
| Cache interface, key namespace dùng chung đã được thống nhất | Tên cache, key, topic, permission riêng service |
| Utility thuần dùng giống hệt ở ≥ 2 service | Utility chưa có nhu cầu dùng chung |

Muốn đưa thứ gì mới vào core: chứng minh ít nhất hai service dùng hoặc là hợp đồng nền tảng bắt buộc của hệ thống, không mang nghiệp vụ. Không chắc → để tại service.

**Cấm:** tự dựng response/exception handler/JWT validator/logger khác khi core đã đáp ứng; kế thừa `BaseService` để lấy dependency; monkey patch core; deep import `.../dist/internal/...`; core chứa URL/IP/secret thật, collection/topic/mã lỗi nghiệp vụ; import package rồi tự connect DB hoặc đọc env ngầm. Không ép module domain kế thừa core class chỉ để lấy tiện ích.

### 2.6. Chỗ khác Rule Java có chủ đích

Ngoài bảng dưới, mọi quy tắc của Rule Java áp dụng nguyên vẹn cho Node.js.

| Chủ đề | Java | Node.js | Lý do |
|---|---|---|---|
| Không tìm thấy | `find` → `Optional<T>` | `find` → `T \| undefined` | TS không có Optional chuẩn |
| Tập giá trị cố định | `enum` | Mảng `as const` + literal union | Dùng chung giá trị runtime cho Zod |
| DTO, Command | `record` | `type` (+ Zod schema ở biên) | Không có record |
| Validate request | `@Valid` trên tham số controller | Controller gọi `XxxRequest.schema.parse(...)` | Không có annotation |
| Route | Annotation trên controller | Thêm file `api/<X>Routes.ts` dùng `secureRoutes` | Express cần nơi khai báo route |
| Quyền controller | `@PreAuthorize` mức class/method | `defaultPermission` / `permission` trong `secureRoutes` | Cùng ngữ nghĩa: quyền route thay thế quyền mặc định |
| Mapping | `XxxResponse.from(x)`, `request.toCommand()` | `XxxResponse.from(x)`, `XxxRequest.toCommand(request)` (mục 5) | Giữ cùng lời gọi; TS dùng const cùng tên với type |
| `…RepositoryImpl` | Chỉ chứa query phức tạp (fragment của `…RepositoryCustom`); query đơn giản do Spring Data sinh | Chứa **toàn bộ** query của repository | Node không có Spring Data; dev Java tìm query vẫn mở đúng file `…RepositoryImpl` |
| Tên thư mục module | `modules.aitask` | `modules/ai-task` | Quy ước npm/Node; ghi bảng ánh xạ (mục 2.3) |
| Util | `final class XxxUtils` + static | Named export function trong `XxxUtils.ts` | Không cần class tĩnh |
| `JsonCodec` | Bean inject, `fromJson(json, Class)` | Module export, `fromJson(json, schema)` với schema Zod | Không có reflection để biết kiểu đích; cùng tên method, cùng hành vi: sai thì ném `ValidationException` |
| Sort được phép | Theo property của Entity; field lạ → 400 | Allowlist khai báo ở request schema; field lạ → 400 | Không có metadata Entity để kiểm tra |
| Tên logger | FQCN do `@Slf4j` sinh | `<module>.<ClassName>` | Không có package; field `service` do core gắn ở cả hai stack nên lọc Kibana theo service vẫn giống nhau |

---

## 3. Mỗi loại file/class làm gì

| Loại | Việc của nó | Không được làm |
|---|---|---|
| Controller | Validate HTTP, gọi một use case, map response | DB, business branching, gọi nhiều service để điều phối |
| Router | Khai báo path, middleware, permission | Nghiệp vụ |
| CommandService | Use case ghi: kiểm tra → domain → lưu → phát event | Thuật toán dài, query DB thủ công |
| QueryService | Use case đọc, mapping view/domain | Ghi nghiệp vụ |
| Domain function / Policy / Calculator | Logic thuần, kiểm tra invariant | Inject DB, gọi mạng, đọc filesystem |
| Repository | Query/persist model, mapping document | Quyết định nghiệp vụ |
| Adapter | Implement port, đổi kiểu, gọi SDK, dịch lỗi | Lưu nghiệp vụ, phân quyền thay service |
| Runner | Lifecycle tác vụ, timeout, cancellation, kết quả | Thuật toán nghiệp vụ dài |
| Composition root | Tạo concrete dependency, inject, lifecycle | Nghiệp vụ, config rải rác |

**Class hay function?** Dùng class khi cần nhiều method chia sẻ dependency/state và lifecycle rõ ràng. Dùng function thuần cho tính toán, schema, mapping. Object literal implements interface cũng được. Không tạo `IWhatever` + `WhateverImpl` chỉ vì quen Java; interface phải có vai trò biên thật (DB, SDK, HTTP, queue, mockable port).

### Giới hạn kích thước

| Đối tượng | NÊN | PHẢI tách khi |
|---|---:|---:|
| File production | ≤ 250 dòng | > 400 dòng |
| Class | ≤ 250 dòng | > 400 dòng |
| Function/method | ≤ 25 dòng | > 40 dòng |
| Tham số | ≤ 3 | > 4 → gom thành object có kiểu |
| Dependency của một class/use case | ≤ 5 | > 7 → tách trách nhiệm |
| Endpoint trong controller | ≤ 8 | > 12 hoặc nhiều endpoint chỉ khác hằng số |
| Mức lồng if/for/try | ≤ 2 | > 3 |

Tính dependency thực tế, không lách bằng một object `dependencies` chứa 15 trường. File generated, lockfile, fixture, dữ liệu OpenAPI sinh tự động và test data không chịu giới hạn production; không dùng ngoại lệ generated cho code viết tay. CI thống nhất cách đếm dòng vật lý của file và span AST của function/class (gồm comment/blank trong span, không gồm dòng ngoài đối tượng). Tách theo trách nhiệm, không chia máy móc theo số dòng.

**Không tạo lớp chỉ chuyển tiếp.** Một lớp/method phải thêm ý nghĩa như validation, authorization, mapping, transaction, cache, orchestration hoặc là biên contract thực sự. Controller đơn giản gọi repository thông qua use case vẫn hợp lệ để bảo vệ biên HTTP; không thêm `Storage`, `Dao`, `Manager` bọc repository chỉ để chuyển lời gọi.

---

## 4. Đặt tên

### 4.1. File và class/type

Thư mục tầng viết thường, số ít, đúng tên ở mục 2.2; giữ tên module nghiệp vụ `kebab-case` đang dùng trong Node.js (ví dụ `ai-task`). **Tên file chứa class/type/interface hoặc nhóm chức năng dùng `PascalCase`, cùng hậu tố với Java**, chỉ khác `.ts` thay `.java`. Ví dụ `AiTaskController.ts`, không `aiTask.controller.ts`. Function/field vẫn dùng `camelCase`. Ngoại lệ: `main.ts`, `app.ts`, `index.ts`, file cấu hình công cụ và `.test.ts`. Không đổi hàng loạt trong PR nghiệp vụ; migrate có chủ đích.

| Loại | Class/type | File |
|---|---|---|
| Controller | `AiTaskController` | `AiTaskController.ts` |
| Router | `createAiTaskRouter` | `AiTaskRoutes.ts` |
| Use case ghi/đọc | `AiTaskCommandService`, `AiTaskQueryService` | `AiTaskCommandService.ts`, `AiTaskQueryService.ts` |
| Request/Response | Type + const cùng tên: `StartAiTaskRequest` (`.schema`, `.toCommand`), `AiTaskResponse` (`.from`) | `StartAiTaskRequest.ts`, `AiTaskResponse.ts` |
| Schema | `StartAiTaskRequest.schema` (không export schema rời tên khác) | Trong file request |
| Quyền | `Roles`, `Permissions` (`CAN_*`) | `common/security/Permissions.ts` |
| Logger | `createLogger('<module>.<ClassName>')`, ví dụ `ai-task.AiTaskRunner` | Khai báo đầu file dùng |
| Input nội bộ | `StartAiTaskCommand`, `AiTaskSearchCriteria` | `StartAiTaskCommand.ts`, `AiTaskSearchCriteria.ts` |
| Domain | `AiTask`, `TaskStatus`, `TaskTransitionPolicy` | `AiTask.ts`, `TaskStatus.ts`, `TaskTransitionPolicy.ts` |
| Mongo Entity | `AiTaskEntity` | `AiTaskEntity.ts` |
| Repository interface/implementation | `AiTaskRepository`, `AiTaskRepositoryImpl` | `AiTaskRepository.ts`, `AiTaskRepositoryImpl.ts` |
| Adapter provider | `CodexCliRuntime`, `ClaudeCliRuntime` | `CodexCliRuntime.ts`, `ClaudeCliRuntime.ts` |
| Port | `AgentRuntime`, `TaskCallback`, `FileStorage` | `AgentRuntime.ts`, `TaskCallback.ts`, `FileStorage.ts` |
| Runner | `AiTaskRunner` | `AiTaskRunner.ts` |
| Config | `AiTaskProperties`, `aiTaskPropertiesSchema` | `AiTaskProperties.ts` |
| Util | Named function, `TextUtils` namespace nếu core có | `TextUtils.ts` |
| Test | `describe`, `test` | `AiTaskCommandService.test.ts` |

Tên chung cho nhiều provider phải trung lập: `AgentExecutionResult`, không `CodexResult` nếu Claude cũng dùng. Class chỉ phục vụ một provider mang tên provider và nằm ở integration tương ứng. Không dùng `Helper`, `Manager`, `Processor`, `Common`, `V2`, `New`, `Old` cho tên không thể hiện trách nhiệm.

### 4.2. Biến, field, hằng

| Loại | Đúng | Sai |
|---|---|---|
| Danh từ đủ nghĩa | `taskRun`, `lastEventSequence` | `tmp`, `obj`, `data2` |
| Boolean | `isClosed`, `hasAccess`, `canRetry` | `flag`, `check` |
| Collection | `tasks`, `events` | `taskList`, `listTask` |
| Map | `eventsByTaskId` | `map`, `m` |
| Hằng | `MAX_PAGE_SIZE` | `max` cho hằng global |
| Đơn vị | `TIMEOUT_MS`, `MAX_OUTPUT_BYTES` | `TIMEOUT`, `MAX_SIZE` |
| Callback/handler | `onTaskCompleted`, `onStdout` | `cb`, `handler2` |

Dùng `const` mặc định, `let` khi cần thay đổi binding, không `var`. Tên `i` chỉ dùng làm index. Không dùng abbreviation nội bộ khó hiểu. Không đổi tên field đã phát hành nếu chưa có migration.

**Tên field JSON và Mongo (giống Java):**
- Field JSON của API: `camelCase`.
- Field nghiệp vụ trong Mongo: `camelCase` (như Spring Data mặc định).
- Field audit trong Mongo: `created_at`, `updated_at`, `created_by`, `updated_by`, đúng như `AuditableEntity` của Java. Dùng `AuditFields` của core-mongo, không tự đặt tên.
- Collection do service Java tạo hoặc dùng chung với Java: giữ đúng tên field đang có (ví dụ `secret_value`), không đổi để hợp quy ước Node.

### 4.3. Literal union, enum và runtime schema

```ts
export const TASK_STATUSES = ['QUEUED', 'RUNNING', 'COMPLETED', 'FAILED', 'CANCELLED'] as const;
export type TaskStatus = (typeof TASK_STATUSES)[number];

// Ở biên API: import TASK_STATUSES từ domain
export const taskStatusSchema = z.enum(TASK_STATUSES);
```

- PHẢI dùng union/enum cho trạng thái, loại, chế độ có tập giá trị cố định. Không cần tạo TypeScript enum chỉ để giống Java.
- Một nguồn sự thật cho runtime values + type nếu dùng chung. Zod schema ở biên, domain không import Zod chỉ vì cần type trạng thái.
- `switch` trên union nên exhaustive, dùng `assertNever` khi cần; không default ngầm sang trạng thái khác.
- Giá trị có tập mở (model AI, tên tool từ MCP, metadata tự do) không ép enum đóng; validate hình dạng/phạm vi phù hợp.

### 4.4. Endpoint REST

| Quy tắc | Đúng | Sai |
|---|---|---|
| Danh từ số nhiều, kebab-case, version | `/v1/ai/tasks` | `/getAiTask` |
| Action sau ID | `POST /v1/ai/tasks/{id}/cancel` | `/cancelTask?id=...` |
| Một endpoint list có phân trang | `GET /v1/ai/tasks?page=0&size=10` | `/list`, `/page`, `/all` song song |
| Biến thể qua body/query | `POST /v1/ai/tasks` với `provider` | `/execute-codex`, `/execute-claude` chỉ khác provider |
| Stream riêng khi có contract | `GET /v1/ai/tasks/{id}/events` | Trả JSON và NDJSON tùy ý cùng một contract |

Endpoint cũ như `/v1/ai/tasks/runs`, `/execute/stream` không tự đổi khi refactor. Nếu có lý do duy trì nhiều execution mode, khai báo rõ hợp đồng sync/async/stream và dùng chung lifecycle nội bộ.

---

## 5. Đặt tên function/method và mapping

**Tên = động từ + đối tượng (+ By/For/From).** Danh sách động từ và tên cấm giống Rule Java 5.1, 5.3. Cấm `process`, `handle`, `doWork`, `execute`, `run`. Ngoại lệ được liệt kê đích danh, không mở theo loại:
- `AgentRuntime.execute(request, signal)` và `ProcessRunner.run(command, signal)`: port bọc việc chạy CLI, đúng nghĩa đen.
- Tên do framework quy định (`onError` của event emitter).

Thêm ngoại lệ mới phải sửa danh sách này trong cùng PR.

| Động từ | Cam kết | Ví dụ |
|---|---|---|
| `get` | Lấy một; không có → `NotFoundException` | `getTask(taskId)` |
| `find` | Có thể không có → `T \| undefined` | `findTaskById(id)` |
| `find…s`, `list`, `search` | Nhiều; rỗng bình thường | `searchTasks(criteria, page)` |
| `exists`, `count` | boolean / number | `existsByCode(code)` |
| `create` | Tạo mới, trùng thì lỗi | `createAgent(command)` |
| `update` | Sửa bản ghi có sẵn | `updateAgent(id, command)` |
| `save`, `upsert` | Persistence; semantics rõ | `upsertAgent(document)` |
| `delete`, `archive` | Xóa cứng/mềm | `deleteTask(id)` |
| `start`, `cancel`, `pause`, `resume` | Điều khiển tác vụ | `startTask(command)` |
| `sync`, `import`, `export` | Trao đổi hệ thống | `syncAgentTemplates()` |
| `fetch` | I/O HTTP/SDK ở adapter/core client | `fetchAccessToken()` |
| `is`, `has`, `can`, `should` | Boolean, không side effect | `canCancel(task)` |
| `validate`, `assert` | Sai → ném lỗi | `validateTimeRange(range)` |
| `calculate`, `resolve`, `detect` | Tính/chọn/phát hiện; resolve port có thể I/O nếu rõ | `resolveExitStatus(result)` |
| `build` | Lắp object | `buildCliArgs(request)` |
| `normalize` | Chuẩn hóa, giữ kiểu | `normalizeAgentCode(code)` |
| `parse` | Sai → ném; không nuốt | `parseTaskStatus(raw)` |
| `tryParse` | Không hợp lệ → kết quả thất bại rõ ràng | `tryParseJsonLine(line)` |
| `format` | Giá trị → chuỗi trình bày | `formatDuration(ms)` |
| `to`, `from` | Chuyển kiểu rõ ràng | `AiTaskResponse.from(task)`, `StartAiTaskRequest.toCommand(request)`, `toDomain(entity)` |
| `with` | Bản sao bất biến | `withStatus(task, status)` |
| `apply` | Áp quy tắc, tạo state mới | `applyTaskTransition(task, event)` |
| `publish`, `on` | Phát / nhận event | `publishTaskEvent(event)` |

Tên bị cấm: `getData`, `getInfo`, `getDetail`, `check…` (mơ hồ giữa boolean/ném lỗi), `get…` trả undefined, `…2`, `…New`, `…V2`, `…Compat`, `…Old`, `processData`, `handleEverything`.

### Mapping (cùng lời gọi với Java)

| Chuyển đổi | Java | Node.js | Đặt ở |
|---|---|---|---|
| Request → Command | `request.toCommand()` | `StartAiTaskRequest.toCommand(request)` | `api/request/StartAiTaskRequest.ts` |
| Domain → Response | `AiTaskResponse.from(task)` | `AiTaskResponse.from(task)` | `api/response/AiTaskResponse.ts` |
| Domain ⇄ Mongo Entity | `entity.toDomain()`, `XxxEntity.from(domain)` | `AiTaskEntity.toDomain(entity)`, `AiTaskEntity.from(task)` | `infrastructure/persistence/AiTaskEntity.ts` |
| Dữ liệu SDK → model nội bộ | private `toX(row)` trong adapter | function không export trong adapter | `integrations/<provider>` |
| Chuỗi → kiểu | `parseX(raw)` | `parseX(raw)` | Biên |

TypeScript cho phép một type và một const cùng tên. Dùng điều đó để có cùng lời gọi như Java mà vẫn là hàm thuần:

```ts
// api/response/AiTaskResponse.ts
export type AiTaskResponse = {
  id: string;
  agentCode: string;
  status: TaskStatus;
  createdAt: string;
};

export const AiTaskResponse = {
  from(task: AiTask): AiTaskResponse {
    return {
      id: task.id,
      agentCode: task.agentCode,
      status: task.status,
      createdAt: formatInstant(task.createdAt),
    };
  },
};
```

Mapping viết tay, kiểu trả về tường minh; dùng `satisfies` khi phù hợp. Không dùng `as AiTaskResponse`, `...document` hoặc generic reflection. Không dùng spread để đưa field nội bộ/secret vào API. Thời điểm luôn qua `formatInstant` của core-common (giống Jackson), không dùng `toISOString()` trực tiếp trong response.

---

## 6. Util dùng chung

| Dùng ở | Đặt tại |
|---|---|
| Một file | Function không export trong file đó |
| Gắn với một khái niệm nghiệp vụ | Domain model hoặc function cạnh model |
| ≥ 2 file cùng module | `domain/<nhóm>` nếu thuần, tầng phù hợp nếu I/O |
| ≥ 2 module, không nghiệp vụ | `common/util/<nhóm>Utils.ts` |
| ≥ 2 service, không nghiệp vụ | Đề xuất đưa vào `core-common` |
| Cần dependency/I/O | Component/service/adapter, không gọi là util thuần |

**Luật lần thứ 3:** code giống nhau lần thứ ba PHẢI tách nếu cùng ý nghĩa và cùng lý do thay đổi. Có thể tách lần thứ hai nếu rõ cùng một contract (ví dụ parsing protocol provider). Không gom hai đoạn code tình cờ giống nhau nhưng nghiệp vụ khác nhau.

- Ưu tiên named export function thuần; không cần `class XxxUtils` có constructor private.
- Không I/O, không mutate input, không đọc env/clock ngầm. Không dùng `defaultValue` để che đầu vào sai.
- JSDoc ngắn, nói contract/đơn vị và ví dụ cho API util public; có `*.test.ts`.
- `TextUtils`, `Ensure`, `JsonCodec` dùng từ core nếu có. Dữ liệu tùy ý được phép là `unknown`/JSON type có lý do rõ ràng.

```ts
/** Chia danh sách thành lô; size phải là số nguyên dương. */
export function chunk<T>(items: readonly T[], size: number): T[][] {
  if (!Number.isSafeInteger(size) || size <= 0) {
    throw new RangeError('Chunk size must be a positive integer');
  }
  const chunks: T[][] = [];
  for (let start = 0; start < items.length; start += size) {
    chunks.push(items.slice(start, start + size));
  }
  return chunks;
}
```

Không viết lại helper JDK/Java trong Node nếu native API đã đáp ứng. Dùng `Map`, `Set`, `Array`, `URL`, `AbortSignal` và native `fetch` hợp lý.

---

## 7. Khi nào tách function — khi nào không

**PHẢI tách:** function > 40 dòng, lồng > 3 cấp, có block cần comment “đoạn này làm X”, cùng logic lần thứ ba, trộn I/O với tính toán, nhiều luồng task lặp `try/catch/finally` và lifecycle. Tách thành bước có tên nghiệp vụ.

**Không tách:** function mới chỉ chuyển lời gọi, 1–3 dòng đã dễ hiểu, đường cắt khiến function con cần > 4 tham số (gom object trước), overload chỉ để điền mặc định, các phần luôn phải sửa cùng nhau. Không tạo 6 helper để đọc hiểu một phép gán đơn giản.

```ts
async startTask(command: StartAiTaskCommand): Promise<AiTask> {
  await this.agentQueryService.getEnabledAgent(command.agentCode);
  const task = createQueuedTask(command, this.idFactory(), this.clock.now());
  await this.taskRepository.create(task);
  await this.taskQueue.enqueue(task.id);
  return task;
}
```

Đọc tên bước theo thứ tự phải hiểu use case. Ví dụ trên minh họa cách viết, không giải quyết tính nguyên tử giữa DB và queue; production phải có recovery/outbox hoặc queue bền vững theo mục 11.

---

## 8. Viết code dễ đọc

### 8.1. Comment, format và import

- Comment tiếng Việt có dấu, giải thích **tại sao**, invariant, đơn vị, múi giờ, lý do workaround. Log/error message tiếng Anh.
- JSDoc cho public port, domain/util có contract quan trọng. Không JSDoc lặp lại type.
- TODO: `// TODO(tên, 2026-12): nội dung — mã ticket`. Xóa code comment-out, không giữ đoạn code cũ.
- Dùng ESLint + Prettier chung, LF, UTF-8, 2 spaces, braces cho `if/for`, thống nhất quote/trailing comma; cấu hình formatter quyết định, không tranh luận style trong PR.
- Import theo nhóm: Node built-in (`node:`), package ngoài, internal; dùng `import type`; import relative ESM có đuôi `.js` trong source TypeScript NodeNext. Không đặt declaration/logger giữa nhóm import.
- `strict: true`; NÊN bật dần `noUncheckedIndexedAccess`, `exactOptionalPropertyTypes`, `noImplicitOverride`, `noFallthroughCasesInSwitch`; không tắt strict để build qua. Tách typecheck/test tsconfig khi cần loại test khỏi dist.

### 8.2. Ternary, switch, guard clause

`? :` chọn giá trị đơn giản; `if/else` để làm việc; `switch` cho nhiều nhánh theo trạng thái. Cấm ternary lồng. Điều kiện từ ba vế nên đặt tên boolean; ưu tiên return/throw sớm. Không dùng `condition && sideEffect()` thay if cho hành vi quan trọng.

```ts
if (task.status !== 'RUNNING') {
  throw new ConflictException('Only running tasks can be cancelled');
}
const isExpired = task.deadline.getTime() <= now.getTime();
if (isExpired) {
  return expireTask(task, now);
}
return cancelTask(task, now);
```

### 8.3. Null, undefined, mặc định

| Quy tắc | Yêu cầu |
|---|---|
| `find…` | `T \| undefined` ở contract mới; adapter đổi Mongo `null` sang `undefined` |
| `get…` | Có kết quả hoặc throw |
| Collection | Rỗng thay vì null |
| Optional field | Dùng `?` có ý nghĩa; `null` chỉ khi contract biểu thị explicit empty/clear |
| Default | Đặt ở một nơi: schema hoặc config/domain factory |
| `??` và `\|\|` | Dùng `??` khi chỉ fallback nullish; không làm mất `0`, `false`, chuỗi rỗng hợp lệ |
| `!`, `as` | Không dùng để bỏ qua validation; assertion phải có invariant chứng minh được |

Không ép tạo `Optional<T>` như Java. Không dùng `catch { return undefined; }` để giả vờ dữ liệu không tồn tại. Với `tryParse`, lỗi cú pháp dự kiến có thể trả discriminated union, không bắt lỗi hệ thống không liên quan.

```ts
type ParseResult<T> = { ok: true; value: T } | { ok: false; reason: string };
```

### 8.4. Kiểu dữ liệu và validation runtime

- **Cấm `any`** trong production code viết tay. Nhận dữ liệu không rõ kiểu bằng `unknown`, narrow bằng schema/type guard. Không ép `as unknown as X` để lách typecheck; ngoại lệ SDK/test phải giải thích và cô lập.
- Dùng `type` cho union, DTO, value model; `interface` cho port/object contract mở khi cần. `readonly` và `ReadonlyArray` cho dữ liệu bất biến; hiểu rằng readonly chỉ là compile-time và thường là shallow.
- Type cho request suy ra từ Zod (`z.input`/`z.output` khi transform làm khác kiểu). Không định nghĩa schema và DTO tay trùng nhau mà không kiểm tra contract.
- `Record<string, unknown>` chỉ cho metadata/context/JSON schema/payload thật sự mở; ghi comment ý nghĩa và kiểm tra size. Dữ liệu SDK vẫn validate/narrow runtime. `outputSchema` tùy ý không đồng nghĩa output đã được validate.
- Dùng discriminated union cho event, result, job state khi field phụ thuộc trạng thái; hạn chế một object có 20 field optional.
- Mongo lưu thời điểm bằng BSON Date (`Date` trong driver), domain dùng `Date` UTC, API ISO 8601 UTC qua `formatInstant` của core-common (giống Jackson). Không lưu thời điểm mới dưới dạng string tùy ý. Dữ liệu lịch cũ có string cần migration trước khi đổi query/index.
- Tiền/giá/khối lượng cần chính xác: dùng decimal library qua abstraction hợp lý hoặc integer minor units/Decimal128 ở biên persistence; quy định scale/rounding theo nghiệp vụ. Không dùng `number` float cho tiền chỉ vì tiện. JSON biểu diễn decimal bằng string khi cần giữ precision.

### 8.5. Tham số và mutation

Tối đa 3–4 tham số. Nhiều tham số liên quan → object có tên và type rõ (`TimeRange`, `SeriesKey`, `StartAiTaskCommand`). Không boolean đổi hành vi (`sync(input, true)`); dùng union mode hoặc function tên cụ thể. Không mutate input, không sort array input trực tiếp; `toSorted()` hoặc copy. Mutation state nội bộ được phép nếu ownership rõ, ví dụ counter trong queue.

### 8.6. Error và mã lỗi

Core cung cấp đúng cây exception của Java (Rule Java 8.7):

```text
AppException (ErrorCode + cause; HTTP status = ErrorCode.status)
├── NotFoundException          404  COMMON_404
├── ValidationException        400  COMMON_400
├── ConflictException          409  COMMON_409
├── UnauthorizedException      401  COMMON_401
├── ForbiddenException         403  COMMON_403
└── ExternalServiceException   502  COMMON_502
Unexpected error               500  COMMON_500
```

Không có exception 429/503/504 trong core 1.0.0. Muốn thêm thì đề xuất cho **cả hai** core trong cùng release (Parity mục 14). `ErrorCode` có `code`, `message`, `status`; service khai báo mã riêng tại `common/error/<Service>ErrorCode.ts`, truyền vào exception chuẩn. Vì status đi theo `ErrorCode` (giống Java, Spec Java 5.2), mã riêng có thể mang status khác bảng trên khi hợp đồng đã có (ví dụ 424), kèm comment lý do. Không dùng chuỗi code tự do rải trong service. Mã riêng chỉ khi client cần phân biệt.

```ts
// common/error/AiAgentSdkErrorCode.ts
export const AiAgentSdkErrorCode = {
  INVALID_TRANSITION: { code: 'AI_TASK_01', message: 'Invalid task transition', status: 409 },
  // 424 giữ nguyên hợp đồng đang chạy với ai-agent-mcrs (POST /execute khi cấu hình agent bị chặn)
  AGENT_CONFIG_BLOCKED: { code: 'AI_TASK_02', message: 'Agent configuration is blocked', status: 424 },
  // Core chưa có mã chung cho 503 (Parity mục 14)
  TASK_QUEUE_FULL: { code: 'AI_TASK_03', message: 'Task queue is full', status: 503 },
} as const satisfies Record<string, ErrorCode>;

throw new ConflictException(AiAgentSdkErrorCode.INVALID_TRANSITION, taskId);
```

- Ném lỗi đúng loại. `catch (error: unknown)`, narrow trước khi dùng. Dịch lỗi SDK ở adapter, giữ `cause`. Không log rồi ném lại cùng exception nếu global handler sẽ log.
- Chỉ catch khi xử lý được thật: retry có giới hạn, cleanup, chuyển task FAILED, map SDK error. `finally` cho cleanup.
- Global middleware không trả raw `error.message`, stack, URI DB, token hoặc stderr của lỗi bất ngờ cho client. Log chi tiết nội bộ đã redaction, response public là thông báo an toàn + trace ID.
- Không biến lỗi persistence bắt buộc thành warning rồi trả success. Log phụ trợ best-effort được phép nếu có chính sách, metric và không làm sai nghiệp vụ.
- Controller HTTP thông thường không `try/catch`; NDJSON/SSE sau khi gửi headers là ngoại lệ bắt buộc có terminal error frame và cleanup (mục 11).

### 8.7. Thứ tự trong file/class

Import → constants → public types nhỏ liên quan → public class/functions → private helpers. Trong class: fields/dependencies → constructor → public methods theo use case → private helpers theo nhóm. Không export helper chỉ để test implementation; test hành vi public. Public boundary khai báo return type tường minh; local function đơn giản được inference.

---
## 9. Express, API, MongoDB và cấu hình

### 9.1. Bootstrap và dependency injection

| Chủ đề | Quy tắc |
|---|---|
| DI | Constructor injection hoặc factory có dependency tường minh; không global service locator, không decorator DI container nếu không có nhu cầu |
| App | `createApplication` từ core-starter; route của service được register trước not-found/error middleware |
| Lifecycle | Validate config → mở dependency bắt buộc → register route → listen → readiness; đóng ngược thứ tự khi shutdown |
| Express | Dùng Express 5; async handler trả Promise để framework bắt rejection. Không tạo wrapper `asyncHandler` riêng nếu không thêm chức năng |
| Test | Tạo app không listen ở import time, inject dependency fake/in-memory một cách rõ ràng |

API bootstrap dưới đây là **hợp đồng đích minh họa**, không phải API core đã phát hành:

```ts
const config = loadConfig(process.env);
const app = createApplication(config.core);
const mongo = await connectMongo(config.mongo);
app.onShutdown(() => mongo.close());
app.registerReadinessCheck('mongo', () => mongo.ping());
registerModules(app, mongo, config);
await app.start();
```

Bản đầy đủ có rollback khi khởi động lỗi ở Parity 10.4.

`createApplication` không tự discover module hoặc tự import code nghiệp vụ. Composition root lắp dependency; core xử lý lifecycle hạ tầng. Khi bootstrap lỗi giữa chừng phải đóng các tài nguyên đã mở.

### 9.2. Request, response và OpenAPI

- Route khai báo bằng `secureRoutes` với quyền mặc định và quyền riêng (mục 12.1). Controller parse `params`, `query`, `body` bằng `XxxRequest.schema.parse(...)`, tương đương `@Valid` của Java. Không có middleware validate riêng. Không dùng `request.body as RequestDto`. Validate cả giới hạn kích thước/độ dài; quan hệ giữa field theo nghiệp vụ dùng `Ensure.isTrue` trong use case.
- Dùng `.strict()` cho body có hợp đồng đóng; dữ liệu mở được khai báo rõ. Query params số/boolean phải parse nghiêm ngặt, không `Boolean('false')`. ISO datetime validate timezone và khoảng hợp lệ.
- Controller gọi một use case; không tự gọi repository, provider SDK, hoặc điều phối nhiều module. Mapping response ở biên, không trả raw document, raw provider output hoặc field bí mật.
- tsoa/OpenAPI tiếp tục dùng theo stack hiện tại. Zod là validation runtime; nếu tsoa model mô tả riêng, contract test phải kiểm tra sự khớp giữa schema, status, response và route thật. Generated OpenAPI không chỉnh tay.
- PHẢI có limit body; chọn content type đúng, không mở CORS wildcard cho production có dữ liệu riêng tư. Không gửi stack trace/raw internal message.

**Envelope HTTP JSON chuẩn chung (đã chốt, giống Java):**

```json
{
  "traceId": "req-123",
  "path": "/ai-agent-sdk-service/v1/ai/tasks/runs/task-1",
  "status": 200,
  "data": { "id": "task-1", "status": "RUNNING" }
}
```

```json
{
  "traceId": "req-123",
  "path": "/ai-agent-sdk-service/v1/ai/tasks/runs/task-1",
  "status": 404,
  "errorCode": "COMMON_404",
  "errorMessage": "AI task run not found: task-1"
}
```

- `status` là HTTP status dạng số. `traceId` lấy từ header `traceId` hoặc sinh mới; `path` gồm context path, không có query. Field null/undefined bị bỏ.
- Controller trả JSON bằng `sendResponse(response, ApiResponse.ok(data))`. Không gọi `response.json(...)` trực tiếp cho JSON nghiệp vụ, không tự dựng wrapper.
- `ApiResponse.ok(data)` giống Java: HTTP 200. 201/202 chưa có trong hợp đồng Java, không dùng cho endpoint mới tới khi chốt (Parity mục 14). Endpoint cũ đang trả 202 giữ nguyên tới khi chuyển version.
- Không trả HTTP 200 cho lỗi. `204` không có body. Probe (cổng management), OpenAPI document, file/binary download, SSE/NDJSON có media type/hợp đồng riêng, không bọc envelope.

### 9.3. Phân trang và tìm kiếm

- Một endpoint list cho mỗi resource, không thêm `/page` và `/all` để lấy cùng tập dữ liệu. Endpoint lookup nhỏ có giới hạn và mục đích riêng được phép.
- Giống Java: `page=0` (0-based), `size` mặc định 10 (`PAGE_SIZE`), tối đa 100 (`MAX_PAGE_SIZE`), `sort=createdAt,desc` mặc định, cú pháp `sort=<field>,<asc|desc>`. Sort whitelist và thêm tie-breaker `_id`. Không nhận Mongo filter/sort thô từ client.
- Trả `ApiResponse.ok(PageResponse.from(items, pageRequest, totalElements))`. Dạng `PageResponse` giống Java và **không được đổi**: `{ "data": [...], "metadata": { "totalPages", "totalElements", "size", "currentPage" } }`.
- Offset lớn, event stream/history lớn → cursor pagination khi có nhu cầu, khai báo rõ contract; không tải toàn bộ event history vào RAM.
- Repo hiện tại `ai-agent-sdk-service` dùng page 1-based, alias `limit` và `{items, page, size, total}`: giữ ở đường dẫn cũ đến khi `ai-agent-mcrs` chuyển sang đường dẫn mới; không âm thầm đổi sang 0-based.

### 9.4. MongoDB

| Chủ đề | Quy tắc |
|---|---|
| Connection | Một MongoClient/pool cho mỗi config, tạo tại bootstrap; core-mongo quản lifecycle. Không connect mỗi request |
| Model | Domain tách khỏi Mongo document; `ObjectId`, `Decimal128`, `Collection`, `Filter` chỉ ở persistence/adapter |
| Query | Query đơn giản và phức tạp đều tại repository; dùng `Filter<Document>`, projection, index, sort rõ; service không gọi driver |
| Write | `create` dùng insert; update dùng filter đúng ID/version/status và kiểm tra `matchedCount` khi cần; không upsert âm thầm |
| Index | Khai báo/migrate theo nhu cầu query và unique constraint; index bắt buộc phải sẵn sàng trước readiness hoặc có migration CI xác nhận |
| Audit | Field Mongo `created_at`, `updated_at` (BSON Date), `created_by`, `updated_by` giống Java; giá trị người dùng lấy từ `RequestContext.requireUserId()`; job nền không có người dùng ghi `service-account-<APP_NAME>` (giống Java, Spec Java 4.4); ghi qua `AuditFields` của core-mongo, không tự audit bằng magic |
| Transaction | Khi cần atomic nhiều document, use case xác định boundary, repository nhận session qua cơ chế rõ. Mongo deployment phải hỗ trợ transaction; không gọi HTTP/CLI trong transaction |
| Batch | Dùng insertMany/bulkWrite theo lô giới hạn; kiểm tra partial failure, không bỏ qua lỗi lô |
| Fallback | Thiếu DB bắt buộc → fail startup/readiness. In-memory chỉ khi được cấu hình rõ cho test/dev |

Không đưa document raw từ Mongo ra HTTP; driver `null` được adapter normalize thành `undefined` cho `find`. Không dùng `Record<string, unknown>` thay `Filter<T>` chỉ vì tiện. Dữ liệu cũ có thể cần schema validation/migration trước khi đưa vào domain. Đảm bảo idempotency bằng unique index hoặc conditional update, không chỉ kiểm tra `exists()` rồi insert vì race condition. Với state transition cạnh tranh, dùng compare-and-set theo status/version; thất bại → conflict hoặc xử lý idempotent theo hợp đồng.

### 9.5. Cấu hình

- Tất cả `process.env` của service đọc tập trung tại composition/config layer. Adapter cần môi trường child process nhận env đã whitelist qua config; không tự đọc toàn bộ `process.env`.
- Zod validate config lúc khởi động. Thiếu field bắt buộc, boolean sai, số không hợp lệ, URL sai → fail với thông báo tên biến (không log giá trị secret). Mặc định đặt một chỗ, không trỏ URL/IP hạ tầng thật.
- Chia config theo nhóm: `AgentRuntimeProperties.ts`, `CallbackProperties.ts`… mỗi file một nhóm, không file config nào quá 400 dòng. Config core (HTTP, bảo mật, log, phân trang, Mongo, service client) do core schema sở hữu; service không copy lại.
- Biến môi trường của core dùng **đúng tên như Java**, theo bảng Rule Deploy 3.6: `APP_NAME`, `CONTEXT_PATH`, `SERVER_PORT`, `MANAGEMENT_PORT`, `OAUTH2_ISSUER_URI`, `OAUTH2_AUDIENCE`, `PUBLIC_ROUTES`, `CORS_ALLOWED_ORIGINS`, `PAGE_SIZE`, `MAX_PAGE_SIZE`, `SWAGGER_ENABLED`, `LOG_LEVEL`, `LOG_ELASTIC_ENABLED`, `LOG_ELASTIC_URL`, `MONGODB_URI`, `MONGODB_DB`, `SERVICE_CLIENT_ID`, `SERVICE_CLIENT_SECRET`. Biến riêng service có tiền tố theo service.
- Cấu hình K8s tách `config.env` (ConfigMap) và Secret riêng `<service>-secret` theo Rule Deploy 2–4.
- `.env.example` chỉ placeholder an toàn; không commit secret, key thật, token registry; deployment inject secret từ secret manager/Kubernetes Secret.
- Config per-agent/per-provider từ DB/TOML/JSON cũng validate schema runtime; file optional chỉ bỏ qua `ENOENT`, không bỏ qua lỗi permission/I/O/corruption.

```ts
const booleanEnvSchema = z.enum(['true', 'false', '1', '0'])
  .transform(value => value === 'true' || value === '1');

// Ví dụ cho biến RIÊNG của service. Biến của core (SERVER_PORT, OAUTH2_*…) do schema của core parse.
const positiveIntEnvSchema = z.string().regex(/^\d+$/)
  .transform(Number).pipe(z.number().int().positive());

const taskQueueConfigSchema = z.object({
  AI_SDK_TASK_MAX_ACTIVE: positiveIntEnvSchema.default(2),
  AI_SDK_TASK_MAX_PENDING: positiveIntEnvSchema.default(20),
  AI_SDK_CALLBACK_HTTPS_ONLY: booleanEnvSchema.default(true),
});
```

Không `parseInt('123abc')`, không biến `treu` thành false. Default ở ví dụ dùng output default của Zod 4; nếu muốn validate giá trị input mặc định thì dùng `prefault` phù hợp. Config đã parse là typed object; không đọc env lại trong use case.

### 9.6. Cache, API client và JSON

- Cache chỉ khi có hot read thực sự; không cache admin mặc định. Cache query có TTL rõ, key đầy đủ scope/tenant, command invalidation sau khi ghi thành công. Tên cache của service tại `common/cache/CacheNames.ts`; không cache secret hoặc auth decision quá hạn. Không tự tạo cache hai tầng nếu chưa có lý do.
- HTTP gọi ngoài qua `core-client` và adapter theo provider. Timeout bắt buộc (bao gồm đọc response nếu cần); retry chỉ với lỗi tạm thời và thao tác idempotent, có backoff/jitter và giới hạn. Không retry toàn bộ lỗi 4xx hoặc POST có side effect nếu không có idempotency.
- Giống Rule Java (cấm `ObjectMapper` trong `modules/`): trong `modules/`, đọc JSON từ chuỗi chỉ qua `JsonCodec` của core (cùng tên method với Java: `fromJson(json, schema)` sai thì ném `ValidationException`, `tryParse(json)` trả kết quả thất bại rõ, `convert(value, schema)` để đổi document/`unknown` sang kiểu có cấu trúc, `toJson(value)`). `JSON.parse` trực tiếp chỉ được dùng trong core và adapter ở `integrations/`, kèm schema validate. `JSON.stringify` native được phép cho NDJSON/transport. Không copy parser generic giữa nhiều module.

### 9.7. Gọi API: dùng `createApiClient` của `core-client` (PHẢI)

Core ≥ `1.1.0`. Mọi lời gọi HTTP đi ra, service nội bộ hay API ngoài, đều qua `createApiClient`. Service **chỉ truyền tham số**; token, retry, timeout, giải mã charset, dịch lỗi và log input/output do core làm.

```ts
// integrations/ai-agent-sdk/HttpAgentSdk.ts
const api = createApiClient({
  baseUrl: config.baseUrl,
  auth: { tokenUri: config.tokenUri, clientId: config.clientId, clientSecret: config.clientSecret }
});
const result = await api.request({ method: "POST", path: "/v1/internal/ai/tasks/runs", json: input });
const body = runResponseSchema.parse(result.json());
```

| Tham số | Dùng khi |
|---|---|
| `auth: "NONE"` | API ngoài không cần token của hệ thống |
| `json` / `form` / `body` | body của request, chỉ dùng một trong ba |
| `query` | tham số trên URL, không tự ghép chuỗi |
| `responseEncoding` | server không trả UTF-8, ví dụ `gbk` |
| `timeoutMs`, `maxResponseBytes`, `followRedirects` | đổi mặc định; `followRedirects` chỉ với `auth: "NONE"` |

**Không** làm: gọi `fetch`, `http.request`, `axios`; tự lấy token; tự viết vòng retry hoặc interceptor log. Test truyền `fetcher` giả vào `createApiClient`, không thay `fetch` toàn cục.

Log input/output mặc định bật, tắt bằng `LOG_HTTP_BODY=false`. SDK nhà cung cấp tự gọi HTTP thì nằm trong `integrations/<provider>` và **không** được core log: ghi rõ trong PR.

---

## 10. Thư viện bên thứ ba

**Một câu để nhớ:** chỉ adapter hoặc nhóm file adapter của cùng công nghệ biết thư viện đó tồn tại. Module giao tiếp qua port của mình, bằng kiểu dữ liệu của mình. Không cần ép đúng một file nếu mapper/config/test có trách nhiệm riêng.

### 10.1. Khi nào PHẢI bọc

| PHẢI bọc | Không cần bọc toàn bộ |
|---|---|
| Codex/Claude CLI hoặc SDK, MCP SDK | Node built-in thuần (`node:crypto` cho ID ở composition, `node:path` thuần khi phù hợp) |
| SDK gọi hệ thống ngoài: S3, payment, Telegram, email | Express/Zod/tsoa ở API boundary |
| Thư viện tính toán chuyên ngành, PDF/Excel, provider-specific protocol | Mongo driver ở persistence, Redis/Kafka ở adapter đúng tầng |
| Native fetch/HTTP client gọi API nghiệp vụ ngoài | ESLint, formatter, test libs chỉ trong tool/test |
| Filesystem/process/network/time thực trong logic nghiệp vụ | Standard utility thuần không gây coupling đáng kể |

Không bọc native API chỉ để đổi tên; bọc ở biên I/O khi cần test, kiểm soát policy và cô lập thay đổi. Không bê toàn bộ SDK vào interface.

### 10.2. Port và adapter

```text
modules/agent-runtime/domain/model/AgentRuntime.ts
modules/agent-runtime/domain/model/AgentExecution.ts
integrations/codex/CodexCliRuntime.ts
integrations/codex/CodexArgsBuilder.ts
integrations/codex/CodexOutputParser.ts
integrations/claude/ClaudeCliRuntime.ts
integrations/claude/ClaudeOutputParser.ts
```

```ts
export interface AgentRuntime {
  execute(request: AgentExecutionRequest, signal: AbortSignal): Promise<AgentExecutionResult>;
}

export interface TaskCallback {
  publishResult(request: TaskCallbackRequest, signal: AbortSignal): Promise<void>;
}
```

- Port tên theo năng lực (`AgentRuntime`, `FileStorage`, `TaskCallback`), không tên thư viện. Input/output là type của mình; không lộ `ChildProcess`, SDK event, `Collection`, raw HTTP Response.
- Adapter: đổi input → gọi SDK → đổi output → dịch lỗi chuẩn (giữ cause). Không quyết định nghiệp vụ, không tự kiểm tra quyền thay application, không log secret.
- Adapter Codex/Claude chịu trách nhiệm parse stdout/NDJSON, phân loại lỗi và chuẩn hóa structured output. Callback chỉ nhận `AgentExecutionResult` đã chuẩn hóa, không parse protocol provider lần nữa.
- Parser thuần có golden fixtures theo provider. `tryParse` chỉ bỏ qua dòng non-protocol thực sự được phép; nếu provider hứa structured output mà thiếu/invalid thì trả lỗi typed, không coi thành công âm thầm.
- SDK/CLI đổi version → adapter và test adapter là nơi sửa đầu tiên; vẫn chạy regression test các use case/contract liên quan, không giả định adapter pass là toàn hệ thống pass.

### 10.3. Kiểm tra cô lập

Xóa dependency SDK (về mặt phân tích import) thì chỉ adapter/config liên quan bị ảnh hưởng. Dùng ESLint restricted imports + dependency-cruiser ở CI; bổ sung SDK mới vào boundary rules trong cùng PR. Không dùng dynamic import/require để lách luật.

---

## 11. Async, job nền, CLI và streaming

### 11.1. Promise và concurrency

| Quy tắc | Yêu cầu |
|---|---|
| Promise | PHẢI await/return hoặc quản lý rejection có chủ đích; cấm floating promise vô chủ |
| `void promise` | Chỉ ở runner/event handler có terminal catch và lifecycle ownership rõ; `void` tự nó không bắt rejection |
| `Promise.all` | Chỉ chạy song song khi độc lập và số lượng được giới hạn; không dùng với list không giới hạn |
| `Promise.allSettled` | Phải kiểm tra từng rejection; không dùng để che lỗi bắt buộc |
| Loop | Không `forEach(async ...)`; dùng `for...of` tuần tự hoặc bounded concurrency |
| Timeout/cancel | Truyền `AbortSignal` qua các port hỗ trợ; timeout riêng cho DB/HTTP/CLI và deadline toàn task |
| Resource | Cleanup trong `finally`: listener, timer, file tạm, socket, process; không leak |
| CPU | Không block event loop bằng computation lớn/sync I/O trong request; dùng worker thread/process khi cần |

Không giả định async là multi-thread, hoặc semaphore là bounded queue. Queue phải có cả `maxActive` và `maxPending`, từ chối có kiểm soát khi đầy. Core 1.0.0 chưa có mã chung cho 429/503: service khai báo mã riêng có status tương ứng (`AI_TASK_03`, status 503) và ném qua exception chuẩn (mục 8.6), tới khi Parity mục 14 chốt mã chung. Giới hạn payload, output bytes và buffer. Config concurrency phải là số nguyên dương, không silent fallback khi input sai.

### 11.2. Job nền và persistence

- Server sinh `taskId`; nếu client retry create, nhận idempotency key riêng khi nghiệp vụ cần. Không dùng threadId làm taskId.
- Vòng đời task có state machine, ví dụ `QUEUED → RUNNING → COMPLETED | FAILED | CANCELLED | TIMEOUT`. Blocked status là trạng thái được định nghĩa rõ theo contract, không tự thêm rải rác.
- Một runner xử lý lifecycle cho các mode sync/async/stream nếu cùng nghiệp vụ. Không lặp `create/append/complete/fail` ở từng endpoint.
- Chỉ trả 202 sau khi task được tiếp nhận theo cam kết bền vững. Nếu lưu DB rồi enqueue ở RAM, phải có cơ chế recovery task QUEUED/RUNNING, lease/heartbeat và xử lý restart; với yêu cầu delivery mạnh dùng durable queue/outbox. Không tuyên bố exactly-once nếu hệ thống chỉ at-least-once.
- Runner update trạng thái bằng conditional write; cạnh tranh cancel/complete không được ghi đè terminal state. Ghi trạng thái và event terminal nhất quán theo thiết kế; retry idempotent với unique `(taskId, sequence)` hoặc key tương đương.
- Event sequence tăng theo từng task; không dùng `Number.MAX_SAFE_INTEGER` làm sequence đặc biệt. Callback delivery state riêng với execution state (callback fail không đổi task completed thành failed).
- Không tích lũy toàn bộ `pendingWrites`; dùng bounded buffer, batch và flush, có policy khi quá tải/persist lỗi. Tránh ghi DB mỗi stdout chunk nếu không cần; giới hạn storage, retention và truy vấn event.
- Callback gửi sau khi kết quả bền vững; retry giới hạn, có idempotency/delivery record nếu contract yêu cầu. Không bỏ qua lỗi terminal update.
- Queue trong một process chỉ giới hạn process đó. Nếu chạy nhiều replica, quy định distributed concurrency/lease hoặc tổng giới hạn phù hợp; không nhầm EventEmitter là event bus liên replica.

### 11.3. CLI và filesystem (áp dụng agent service)

- Child process chạy qua port `ProcessRunner` và adapter. Dùng `spawn(command, args, { shell: false, ... })`, không ghép input vào shell command. Executable, args có quyền lực, model/provider và mode phải được kiểm soát theo policy.
- Working directory do server chọn hoặc giới hạn trong workspace root được cấp quyền. Validate canonical path (`realpath`), chống symlink escape; filesystem/container isolation và quyền OS là lớp bảo vệ bổ sung, không chỉ check string prefix.
- Chỉ truyền env được phép; không spread toàn bộ `process.env` chứa credential. Không để agent CLI đọc secret/host mount ngoài phạm vi. Chế độ sandbox/approval mặc định tối thiểu quyền; full access phải có cấu hình/policy rõ.
- Deadline, terminate và escalation nếu process không thoát; quản lý child tree theo OS/container; thu dọn temp files, handles, timer. Không assume `kill()` là process đã dừng.
- Stream stdout/stderr với giới hạn byte, không nối string không giới hạn. Không đưa raw stderr/command/env vào client hoặc log info. Output schema phải được kiểm tra nếu contract yêu cầu structured result.
- Tách Codex và Claude args/parser; provider-specific config không lan vào application. Test timeout, nonzero exit, malformed output, process error và cancel.

### 11.4. SSE / NDJSON

- SSE (`text/event-stream`) hoặc NDJSON (`application/x-ndjson`) dùng event contract có type rõ, ví dụ `accepted`, `preflight`, `stdout`, `result`, `error`, `heartbeat`. Event có `taskId`, `sequence` khi cần replay/dedup; heartbeat không giả làm persistent event.
- Controller xác thực/quyền task, validate và kiểm tra resource trước gửi headers nếu có thể. Sau khi headers đã gửi không trả HTTP error envelope lần hai; gửi terminal error frame an toàn rồi đóng stream.
- `NdjsonStreamWriter`/`SseStreamWriter` quản lý headers, serialization, heartbeat, backpressure (`write()` false, đợi drain với timeout hoặc ngắt client chậm), disconnect, cleanup. Application stream service quản lý replay/subscription và sequence.
- Replay phải xử lý race giữa snapshot và subscribe; queue live trong lúc replay có giới hạn, dedup theo sequence, xử lý terminal event đến trong lúc replay để không treo kết nối.
- Không dùng `any[]` cho live event queue. Không leak listener/timer; cleanup idempotent khi close, error, terminal hoặc shutdown. Disconnect chỉ hủy execution nếu contract quy định; reconnectable background task không tự hủy vì client mất mạng.
- Nhiều replica cần durable event source/broker hoặc kiến trúc routing/replay được kiểm chứng, không dựa vào EventEmitter của một process duy nhất.

---

## 12. Bảo mật, logging và vận hành

### 12.1. Authentication / authorization

Toàn bộ Rule Keycloak áp dụng cho service Node. Phần dưới là cách làm bằng core Node.

- Production **fail-closed**: thiếu `OAUTH2_ISSUER_URI` hoặc `OAUTH2_AUDIENCE` → không khởi động. Chỉ dev/test được tắt auth qua cờ tường minh, bị từ chối khi `NODE_ENV=production`.
- Dùng `core-security`: verify chữ ký, issuer, audience, expiration, `RS256`; không tự decode JWT. Role chỉ lấy từ `realm_access.roles`. **Không** dùng static API token; service gọi service dùng client credentials Keycloak.
- Role theo mẫu `<PREFIX>_<MỨC>`, mỗi service một tiền tố riêng (Rule Keycloak 3.1). `ai-agent-sdk-service` dùng `AI_SDK`: `AI_SDK_VIEWER`, `AI_SDK_OPERATOR`, `AI_SDK_ADMIN`, `AI_SDK_SERVICE`. Không dùng `AI_AGENT_*` vì đó là role của `ai-agent-mcrs`. Role khai báo trong `server-install/platform/110-keycloak/realm/roles/`. Quyền là hằng `CAN_*` trong **một** file `common/security/Permissions.ts`, nơi duy nhất gọi `anyRole(...)`:

```ts
export const Roles = { VIEWER: 'AI_SDK_VIEWER', OPERATOR: 'AI_SDK_OPERATOR', ADMIN: 'AI_SDK_ADMIN', SERVICE: 'AI_SDK_SERVICE' } as const;

export const Permissions = {
  CAN_READ: anyRole(Roles.VIEWER),
  CAN_RUN_TASK: anyRole(Roles.OPERATOR, Roles.SERVICE),
  CAN_MANAGE_AGENT: anyRole(Roles.ADMIN),
} as const satisfies Record<string, Permission>;
```

- Mọi router trong `api/` tạo bằng `secureRoutes({ defaultPermission, routes })`, tương đương `@PreAuthorize` mức class. Route cần quyền cao hơn ghi `permission` riêng (thay thế quyền mặc định). Cấm `Router()` trần trong `api/` trừ `api/anonymous/`.
- Đường dẫn: `/v1/public/**` (khai báo trong `PUBLIC_ROUTES`, code ở `api/anonymous`), `/v1/admin/**` (quản trị), `/v1/**` (người dùng), `/v1/internal/**` (chỉ service khác, role `<PREFIX>_SERVICE`). Public route chỉ đến từ cấu hình `PUBLIC_ROUTES`, không mở bằng code.
- Danh tính lấy từ `RequestContext` (`userId()`, `requireUserId()`, `hasRole()`, `isServiceAccount()`), không tin `createdBy`, user ID, role trong body/header. Header `userId`/`username` chỉ được core nhận khi người gọi là service account; service không tự đọc header. Service nhận token của hơn một realm thì khai theo đường dẫn bằng `SECURITY_REALMS` (core ≥ 1.3.0, xem README của core); realm cho người dùng tự đăng ký đặt `*_FORWARDED_IDENTITY=false`.
- Quyền theo dữ liệu (chủ bản ghi, tenant) kiểm tra trong application service, lọc trong query. Bản ghi không được xem trả **404**, không trả 403.
- Cấm dùng tài khoản admin Keycloak (`KEYCLOAK_ADMIN`, `KEYCLOAK_ADMIN_PASSWORD`) trong service, kể cả cho MCP/tool. Cần quản lý user thì dùng service account riêng với đúng role `realm-management` cần thiết.
- Rate limit phù hợp cho task execution, callback, admin, streaming và token endpoints; giới hạn request body, timeouts và số kết nối.

### 12.2. HTTP ngoài, callback và secret

- Không nhận URL tùy ý rồi đính access token gửi đi. Callback destination nên là ID/registry cấu hình server-side; nếu cần URL từ request phải allowlist scheme/host/port/path phù hợp, ràng buộc secret với destination và kiểm tra quyền caller.
- Chống SSRF: kiểm soát DNS/IP đích, private/link-local/metadata endpoints theo policy, redirect, DNS rebinding và egress network. Chỉ chấp nhận HTTPS theo mặc định production, không tắt TLS verification. Internal endpoints cần allowlist riêng, không mở tất cả địa chỉ private.
- Core client hỗ trợ timeout, giới hạn response, auth mode rõ (service token/forward/none). Không forward token tới origin khác; kiểm soát redirect. Retry có idempotency và giới hạn.
- Secret chỉ lấy từ secret manager/DB có quyền, không log hoặc trả ra. Mã hóa dùng authenticated encryption và key quản lý/rotation rõ; legacy crypto chỉ migrate theo kế hoạch, không silently thử nhiều mode không xác thực.
- Không lưu toàn bộ prompt/request/response mặc định. Redaction theo schema và key pattern, giới hạn preview/retention, phân quyền log; secret có thể nằm trong text tự do nên key redaction không đủ. Không lưu token, credentials hoặc output nhạy cảm không cần thiết.

### 12.3. Logging và trace

- Dùng `core-logging`; `AsyncLocalStorage` giữ trace/request/user context, không lưu state request trong global variable. Task nền mang taskId/trace ID được truyền rõ để trace sau request kết thúc.
- Log tiếng Anh, structured event: `event=AI_TASK_STARTED taskId=... provider=...`; dùng metadata object khi logger hỗ trợ. `info` nghiệp vụ, `warn` lỗi có thể phục hồi, `error` lỗi cần xử lý.
- Error log có Error/cause/stack nội bộ đã redaction; không log rồi throw lại cùng lỗi ở nhiều tầng. Không `console.log` rải trong service production.
- Input/output của API (nhận vào và gọi ra) do core log, **mặc định bật** (core ≥ 1.1.0), đã che secret và cắt theo `LOG_HTTP_BODY_MAX_CHARS` (mặc định 4000); `LOG_HTTP_BODY=false` để tắt. Service không tự viết interceptor log. Không log secret/token, stdout/stderr đầy đủ, Authorization header. Elasticsearch transport mặc định tắt; khi bật thì giống Java: `_bulk`, data stream `logs-<APP_NAME>-default`, một biến `LOG_ELASTIC_URL`, không bỏ kiểm tra TLS. Queue log có giới hạn, drop metric rõ. Lỗi ghi log không tự biến thành nghiệp vụ thất bại, trừ audit bắt buộc theo policy.
- Tên logger `<module>.<ClassName>`; tên service là field riêng do core gắn.

### 12.4. Health, readiness, shutdown

- Giống Rule Deploy 5.1–5.2: cổng `http` 8080 cho API, cổng `management` 8081 (không ra Ingress) cho `/actuator/health/liveness`, `/actuator/health/readiness`, `/actuator/prometheus`. Core-starter cung cấp sẵn; service chỉ đăng ký readiness check.
- Liveness chỉ phản ánh process sống, không phụ thuộc Mongo. Readiness phản ánh service có thể nhận traffic (dependency bắt buộc, trạng thái shutdown). Probe chỉ trả `UP`/`DOWN`, không lộ cấu hình, đường dẫn hay model. Không gọi API ngoài nặng ở mỗi probe.
- Không mở endpoint health riêng trên cổng API. Thông tin vận hành chi tiết (trạng thái runtime, MCP) đặt ở endpoint `/v1/admin/**` có quyền.
- SIGTERM/SIGINT: ngừng nhận request/task mới, đánh not-ready, drain có deadline 30 giây, cancel/ghi lại task chưa hoàn thành theo contract, close HTTP/DB/client/log transports. Không gọi `process.exit(0)` ngay khi task còn chạy. Deployment đặt `terminationGracePeriodSeconds: 45`, `preStop` ngủ 5 giây.
- Unhandled rejection/uncaught exception là lỗi nghiêm trọng; log an toàn, shutdown có kiểm soát, exit nonzero để orchestrator restart. Không giả vờ tiếp tục chạy khi state không còn đáng tin.
- Metrics tối thiểu theo service: request latency/error, queue depth, active jobs, timeout, DB failure, callback failure, dropped events/logs. Không gắn taskId/userId tùy ý vào metric labels cardinality cao.

---

## 13. Ví dụ một module hoàn chỉnh

Ví dụ use case tạo cấu hình agent và truy vấn, dùng contract core **đích**. Các import core/factory dưới đây minh họa API cần triển khai, chưa cam kết compile với package hiện tại. Không dùng job nền trong ví dụ này để tập trung minh họa biên tầng.

### 13.1. Domain model và repository interface

```ts
// domain/type/AgentProvider.ts
export const AGENT_PROVIDERS = ['codex', 'claude'] as const;
export type AgentProvider = (typeof AGENT_PROVIDERS)[number];

// domain/model/Agent.ts
export type Agent = Readonly<{
  id: string;
  code: string;
  provider: AgentProvider;
  isEnabled: boolean;
  createdAt: Date;
}>;

// infrastructure/persistence/AgentRepository.ts
export interface AgentRepository {
  create(agent: Agent): Promise<void>;
  findById(id: string): Promise<Agent | undefined>;
}
```

### 13.2. Application

```ts
// application/command/CreateAgentCommand.ts
export type CreateAgentCommand = Readonly<{
  code: string;
  provider: AgentProvider;
}>;

// application/AgentCommandService.ts
export class AgentCommandService {
  constructor(
    private readonly repository: AgentRepository,
    private readonly createId: () => string,
    private readonly now: () => Date,
  ) {}

  async createAgent(command: CreateAgentCommand): Promise<Agent> {
    const agent: Agent = {
      id: this.createId(),
      code: command.code.trim().toUpperCase(),
      provider: command.provider,
      isEnabled: true,
      createdAt: this.now(),
    };
    if (!agent.code) {
      throw new ValidationException('Agent code must not be blank');
    }
    await this.repository.create(agent);
    return agent;
  }
}

// application/AgentQueryService.ts
export class AgentQueryService {
  constructor(private readonly repository: AgentRepository) {}

  async getAgent(id: string): Promise<Agent> {
    const agent = await this.repository.findById(id);
    if (!agent) {
      throw new NotFoundException('Agent', id);
    }
    return agent;
  }
}
```

`ValidationException`, `NotFoundException` lấy từ core-common hoặc public re-export starter. Quy tắc chuẩn hóa code cần dùng chung với mọi luồng tìm kiếm; nếu đã có `TextUtils.normalizeCode` phù hợp thì dùng core thay vì viết lại.

### 13.3. Persistence

```ts
// infrastructure/persistence/AgentEntity.ts
export type AgentEntity = {
  _id: string;
  code: string;
  provider: AgentProvider;
  isEnabled: boolean;
  created_at: Date;      // tên field audit giống AuditableEntity của Java
};

export const AgentEntity = {
  from(agent: Agent): AgentEntity {
    return {
      _id: agent.id, code: agent.code, provider: agent.provider,
      isEnabled: agent.isEnabled, created_at: agent.createdAt,
    };
  },
  toDomain(entity: AgentEntity): Agent {
    return {
      id: entity._id, code: entity.code, provider: entity.provider,
      isEnabled: entity.isEnabled, createdAt: entity.created_at,
    };
  },
};
```

Ví dụ rút gọn chỉ có `created_at`. Bản ghi thật dùng `AuditFields.forCreate(actor, now)` của core-mongo để có đủ bốn field audit.

```ts
// infrastructure/persistence/AgentRepositoryImpl.ts
export class AgentRepositoryImpl implements AgentRepository {
  constructor(private readonly collection: Collection<AgentEntity>) {}

  async create(agent: Agent): Promise<void> {
    try {
      await this.collection.insertOne(AgentEntity.from(agent));
    } catch (error: unknown) {
      if (error instanceof MongoServerError && error.code === 11000) {
        throw new ConflictException('Agent already exists', { cause: error });
      }
      throw error;
    }
  }

  async findById(id: string): Promise<Agent | undefined> {
    const document = await this.collection.findOne({ _id: id });
    return document ? AgentEntity.toDomain(document) : undefined;
  }
}
```

Khai báo unique index cho `code` theo quy tắc nghiệp vụ trước readiness/migration. `Collection`, `MongoServerError` chỉ import tại persistence. `AgentEntity` không export ra public API của module. Lỗi Mongo khác đi đến global handler; nếu cần contract kỹ thuật ổn định thì map lỗi driver tại biên persistence, giữ nguyên cause.

### 13.4. API

```ts
// api/request/CreateAgentRequest.ts
export const CreateAgentRequest = {
  schema: z.object({
    code: z.string().trim().min(1).max(100),
    provider: z.enum(AGENT_PROVIDERS),
  }).strict(),
  toCommand(request: CreateAgentRequest): CreateAgentCommand {
    return { code: request.code, provider: request.provider };
  },
};
export type CreateAgentRequest = z.infer<typeof CreateAgentRequest.schema>;

// api/request/AgentIdParam.ts
export const AgentIdParam = {
  schema: z.object({ id: z.string().min(1) }),
};

// api/response/AgentResponse.ts
export type AgentResponse = {
  id: string;
  code: string;
  provider: AgentProvider;
  isEnabled: boolean;
  createdAt: string;
};

export const AgentResponse = {
  from(agent: Agent): AgentResponse {
    return {
      id: agent.id, code: agent.code, provider: agent.provider,
      isEnabled: agent.isEnabled, createdAt: formatInstant(agent.createdAt),
    };
  },
};
```

```ts
// api/AgentController.ts
export class AgentController {
  constructor(
    private readonly commandService: AgentCommandService,
    private readonly queryService: AgentQueryService,
  ) {}

  createAgent = async (request: Request, response: Response): Promise<void> => {
    const body = CreateAgentRequest.schema.parse(request.body);
    const agent = await this.commandService.createAgent(CreateAgentRequest.toCommand(body));
    sendResponse(response, ApiResponse.ok(AgentResponse.from(agent)));
  };

  getAgent = async (request: Request, response: Response): Promise<void> => {
    const { id } = AgentIdParam.schema.parse(request.params);
    const agent = await this.queryService.getAgent(id);
    sendResponse(response, ApiResponse.ok(AgentResponse.from(agent)));
  };
}
```

```ts
// api/AgentRoutes.ts — mount tại /v1/admin/agents
export function createAgentRouter(controller: AgentController): Router {
  return secureRoutes({
    defaultPermission: Permissions.CAN_MANAGE_AGENT,   // như @PreAuthorize mức class
    routes: [
      { method: 'post', path: '/', handler: controller.createAgent },
      { method: 'get', path: '/:id', handler: controller.getAgent },
    ],
  });
}
```

Tạo mới trả HTTP 200 giống `ApiResponse.ok` của Java (201 chờ chốt ở Parity mục 14). Các snippet đã lược bỏ import. `toCommand` ở đây gần như copy vì cùng shape; vẫn giữ để có cùng vị trí như Java và để request/command đổi độc lập. Router giả định resource catalog chỉ có quyền toàn cục; nếu theo tenant thì thêm ownership check trong use case/repository và trả 404 khi không được xem.

---

## 14. Test, kiểm tra kiến trúc và checklist review

### 14.1. Test

| Loại | Công cụ / yêu cầu |
|---|---|
| Domain/util | `node:test`, `node:assert/strict`, input/output xác định, không DB/mạng |
| Application | Fake/mock port, test success/not-found/conflict/error/cancel, không mock private method |
| API | HTTP integration test với app test, schema, status, envelope |
| Phân quyền | Mỗi endpoint ba case bằng `jwtWithRoles` của `core-security/testing`: không token 401 `COMMON_401`, thiếu role 403 `COMMON_403`, đúng role thấp nhất 2xx (Rule Keycloak 11) |
| Mongo | Mongo test instance/Testcontainers nếu phù hợp, unique index, query, atomic transition, pagination |
| Adapter HTTP/MCP | Local mock server/fake client, timeout, retry, invalid response, error translation |
| Adapter CLI | Fake ProcessRunner + golden fixtures provider; integration smoke test có kiểm soát |
| Streaming | Replay/live race, terminal event, disconnect, backpressure, listener cleanup, auth |
| Background | Queue full, concurrency limit, rejection, DB fail, restart/recovery, cancel/complete race |
| Config | Missing/invalid env, production fail-closed, optional file ENOENT vs permission error |
| Contract | OpenAPI/runtime route, envelope Java/Node compatibility, callback schema |

Test có tên mô tả hành vi, không chỉ tên method. Inject clock/ID generator; không sleep tùy ý để chờ event. Không phụ thuộc credential production, API thật hoặc dữ liệu thật. Test phải độc lập, không phụ thuộc thứ tự. Mọi bug fix có regression test. Không sửa test để hợp thức hóa bug.

### 14.2. Kiểm tra tự động trong CI

- `npm ci` với lockfile; pin runtime Node 24 phù hợp cả build, test, container và publish core. Không đưa token registry vào log.
- `npm run lint`, `npm run typecheck`, `npm run test`, `npm run build` và `npm run arch:check` là gate đích. Repo chưa có script thì thêm trong migration, không coi đã pass khi chưa chạy.
- ESLint + typescript-eslint: `no-explicit-any`, `no-floating-promises`, `no-misused-promises`, `no-non-null-assertion` hoặc exception có lý do, consistent type imports, max-lines/max-lines-per-function/max-params/max-depth. Cấu hình generated/test exclusion rõ; rule size đo theo mục 3.
- dependency-cruiser: cấm circular dependency, kiểm tra đường phụ thuộc qua path; kiểm tra type-only import và dynamic import được phân tích. Rule phải nhận diện cả alias/relative import, không chỉ tên thư mục trên raw string.
- Cấm import SDK provider ngoài `integrations/<provider>`, Mongo driver ngoài persistence/connection hợp lệ, Express ngoài API/bootstrap/web adapters. Core repo có allowlist riêng theo trách nhiệm package.
- Cấm module A truy cập file nội bộ của module B, cấm common phụ thuộc modules, application phụ thuộc concrete adapter. Kiểm tra bằng dependency graph và quy tắc public boundary.
- Tương đương ArchUnit bảo mật của Java: cấm `Router()` của Express trong `modules/*/api/` trừ `api/anonymous/` (router phải tạo bằng `secureRoutes`); cấm gọi `anyRole` ngoài `common/security/Permissions.ts`; cấm `JSON.parse` trong `modules/` (mục 9.6); cấm `response.json(` trong controller.
- OpenAPI generated được kiểm tra không drift. CI không cho bypass `@ts-ignore`, eslint-disable tùy ý; `@ts-expect-error` chỉ cho test kiểu hoặc trường hợp được giải thích.
- Core release: build theo dependency order, test từng package và smoke test npm tarball/public exports; publish các package phụ thuộc sau package nền; kiểm tra version đồng bộ, không publish lại version đã tồn tại. Kiểm thử consumer cài từ registry trước rollout.

Ví dụ một phần cấu hình dependency-cruiser (cần tích hợp và xác nhận với phiên bản công cụ đã chọn):

```js
export default {
  forbidden: [
    {
      name: 'no-circular', severity: 'error',
      from: {}, to: { circular: true },
    },
    {
      name: 'domain-no-outer-layers', severity: 'error',
      from: { path: '^src/modules/.+/domain/' },
      to: { path: '^src/(integrations/|modules/.+/(api|application|infrastructure)/)' },
    },
    {
      name: 'common-no-modules', severity: 'error',
      from: { path: '^src/common/' }, to: { path: '^src/modules/' },
    },
  ],
};
```

Đây là phần khởi đầu, không đủ để chứng minh toàn bộ kiến trúc; cần thêm rule cấm SDK, cross-module internal imports, API/application boundaries và test cấu hình trên dependency graph thật.

### 14.3. Checklist review

**Core lib và dependency**
- [ ] HTTP service dùng core-starter, chỉ cài package tùy chọn thực sự cần; version core đồng bộ và lockfile commit.
- [ ] Không viết lại envelope, error handler, logger, JWT, Mongo connection nếu core đã cung cấp.
- [ ] Import public exports; không phụ thuộc hoisting/deep import; không core chứa nghiệp vụ service.
- [ ] Không import package gây connect hoặc start side effect ngầm.

**Cấu trúc và trách nhiệm**
- [ ] Chia theo nghiệp vụ; file đúng tầng; domain thuần, api không import persistence, application dùng repository interface cùng module và port hệ thống ngoài.
- [ ] Không dùng repository/concrete adapter của module khác, không circular, common không import module.
- [ ] Không file/lớp chỉ chuyển tiếp vô nghĩa; giữ vị trí tầng chuẩn, không tạo thư mục rỗng hoặc class/interface không cần.
- [ ] Một endpoint list có phân trang cho mỗi resource; không trả Mongo document ra ngoài.

**Đặt tên và kích thước**
- [ ] File PascalCase cùng tên class/type như Java; folder đúng bảng 2.2; tên provider trung lập khi dùng chung.
- [ ] `get` throw, `find` có thể undefined, tên verb rõ; không Helper/Manager chung chung.
- [ ] Boolean is/has/can/should, constant có đơn vị; file/class ≤ 400 dòng, method ≤ 40, ≤ 4 tham số, ≤ 7 dependency, nesting ≤ 3.
- [ ] Không quá 10 file production cùng cấp; không lặp cùng logic lần thứ ba; util thuần và có test.

**Dễ đọc, type và lỗi**
- [ ] strict, không any, không cast để thay validate; literal union/enum cho trạng thái; runtime data được validate.
- [ ] Không ternary lồng; guard clause; không mutate input; default một chỗ.
- [ ] Mapping tường minh; không spread document/secret ra API; timestamp có UTC.
- [ ] Không swallow lỗi bắt buộc, không log rồi throw trùng; giữ cause, global error an toàn.
- [ ] Comment giải thích tại sao, tiếng Việt có dấu; log tiếng Anh; TODO có tên/ngày/ticket.

**Express, Mongo và config**
- [ ] Controller parse mọi input bằng `XxxRequest.schema`, gọi một use case, trả qua `sendResponse`; router tạo bằng `secureRoutes`; OpenAPI khớp runtime.
- [ ] Envelope, `PageResponse` (`data` + `metadata`), page mặc định 10, mã lỗi đúng hợp đồng Java; streaming có media type và contract riêng.
- [ ] Mapping dùng `XxxResponse.from` / `XxxRequest.toCommand` / `XxxEntity.toDomain`; thời điểm qua `formatInstant`.
- [ ] Field audit Mongo `created_at`/`updated_at`/`created_by`/`updated_by`; collection dùng chung với Java giữ tên field cũ.
- [ ] Biến môi trường core đúng tên như Java; cổng 8080/8081, probe đúng Rule Deploy.
- [ ] Query ở repository, typed filter, index cần thiết; atomic transition/unique constraint khi có race.
- [ ] Config Zod fail-fast, không process.env rải rác, không URL/IP thật làm default; không fallback RAM âm thầm.
- [ ] Cache chỉ cho hot read; TTL/invalidation đúng; HTTP timeout và retry policy rõ.

**Async, job, CLI và streaming**
- [ ] Không floating promise, unbounded concurrency, queue/event/output buffer vô hạn.
- [ ] Lifecycle runner dùng chung; persistence bắt buộc không bị nuốt; 202/recovery/cancel đúng hợp đồng.
- [ ] Batch event hợp lý; sequence per task, callback state riêng; multi-replica được tính đến.
- [ ] CLI args an toàn, workspace/secret/env giới hạn, timeout/kill/cleanup; parser provider cô lập.
- [ ] Stream replay/live không mất event theo contract, xử lý backpressure, disconnect, terminal và cleanup.

**Bảo mật và vận hành**
- [ ] Auth production fail-closed, audience bắt buộc; quyền `CAN_*` trong `Permissions`; ownership/tenant trong use case, bản ghi không được xem trả 404; không tin actor từ body/header.
- [ ] Public route chỉ từ `PUBLIC_ROUTES`; endpoint cho service khác ở `/v1/internal/**`; không dùng tài khoản admin Keycloak.
- [ ] Mỗi endpoint có test 401/403/2xx.
- [ ] Callback/HTTP ngoài kiểm soát đích, SSRF, redirect, token, timeout; TLS đúng policy.
- [ ] Gọi API qua `createApiClient`, không `fetch`/`axios` trực tiếp (mục 9.7).
- [ ] Không log secret/token; body API chỉ log qua core (đã che, có giới hạn); trace ID và task ID; log/metrics có giới hạn.
- [ ] Readiness đúng dependency; graceful shutdown/drain; không chạy tiếp sau lỗi process nghiêm trọng.

**Test và CI**
- [ ] Domain/application mới hoặc sửa có unit test; adapter có test contract/fixture; bug có regression test.
- [ ] Có test lỗi DB/auth/queue/stream/restart khi thay đổi luồng liên quan.
- [ ] lint/typecheck/test/build/arch:check pass; OpenAPI không drift; mọi ngoại lệ NÊN có lý do trong PR.

---

## 15. Áp dụng cho repository hiện tại

Chuẩn này dựa trên source đã kiểm tra của `devToolApplication/ai-agent-sdk-service` (`master`, commit `54d87be5`) và `devToolApplication/develop-tool-nodejs-core-lib` (`main`, commit `2812c236`). Đây không phải kết quả chạy build/test. Việc riêng của `ai-agent-sdk-service` ở `specs/ai-agent-sdk-service-migration.md`.

### 15.1. Core lib — migration từ 0.1.0

| Nguồn hiện tại | Đích |
|---|---|
| `src/errors/`, `src/utils/` | `core-common` |
| `src/auth/jwtValidator.ts` | `core-security` |
| `src/auth/keycloakTokenService.ts` | `core-client` |
| `src/database/mongoClient.ts` | `core-mongo` |
| `src/logging/` | `core-logging` |
| Chưa có web/starter hoàn chỉnh | Xây `core-web`, `core-starter` |

Giữ một monorepo, publish 7 package đầu; `core-redis`/`core-kafka` chưa làm nếu chưa cần. Chuẩn hóa lowercase scope (`@devtoolapplication`), đồng bộ version release, Node 24 CI, exports/types/ESM. Package cũ có tên chữ hoa, coi như chưa phát hành được; `ai-agent-sdk-service` không dùng nó, nên không làm facade tương thích. Bỏ `md5`. Core 1.x chỉ được đánh dấu sẵn sàng sau khi publish và fixture Java pass.

### 15.2. AI Agent SDK Service

Thứ tự sửa, bảng chuyển file và quyết định cần chốt đã chuyển sang `specs/ai-agent-sdk-service-migration.md`.

**Nguyên tắc cuối:** không hy sinh độ rõ ràng để tạo kiến trúc đẹp trên giấy. Chỉ thêm abstraction khi nó bảo vệ một ranh giới thật, giảm lý do phải sửa nhiều chỗ hoặc giúp kiểm thử nghiệp vụ độc lập.
