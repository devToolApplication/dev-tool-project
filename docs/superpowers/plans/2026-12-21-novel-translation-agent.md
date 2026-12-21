# novel-translation-agent Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Register a new agent `novel-translation-agent` in `ai-agent-sdk-service`'s catalog so `novel-translate-service` can call `/v1/internal/ai/tasks/**` with `agentCode: "novel-translation-agent"` and get a Codex/Claude run that pulls context from `novel-translate-service`'s MCP server instead of needing it all in the prompt, plus wire the callback credential so `novel-translate-service` can receive completion callbacks.

**Architecture:** Follow the existing `agent-home/source/agents/<code>/` + `agent-home/source/skills/<name>/` pattern used by `facebook-agent`/`playwright-agent`. No application code changes are needed for the MCP connector (the native `http` transport already exists in `mcpConfigResolver.ts`) or for callbacks (`AI_TASK_CALLBACK_TARGETS` + the Mongo `ai_agent_secret` collection are already generic) — this plan is almost entirely new config/content files plus the tests that pin their shape.

**Tech Stack:** Same as the existing repo (Node 24, TypeScript); AgentSync-compiled agent templates; MCP native-http config.

**Spec:** `/tmp/claude-0/s/402708566073/scratchpad/novel-translate-service-design.md` §§6, 9.

## Global Constraints

- Agent files are committed to git under `agent-home/source/agents/novel-translation-agent/` and `agent-home/source/skills/novel-translation/`; nothing here edits `agent-home/generated/` by hand (that's AgentSync's output).
- The skill must *not* instruct the agent to read/write files for novel content — it reads context exclusively through the MCP tools, and returns results via `outputSchema`, per the §6 decision to drop the file-based workspace.
- The MCP connector entry uses `transport: "http"` with `urlEnv`/`tokenEnv`, matching the exact shape `FacebookMcp.json`/`GoogleMcp.json` already use.
- The callback target entry's `secretCode` must resolve through the existing `ai_agent_secret` Mongo collection (`createMongoAiTaskCallbackSecretStore`) — no new secret-store code.

## Review Focus

- **Malformed `AI_TASK_CALLBACK_TARGETS` entry for the new client silently breaks ALL callbacks, not just the new novel service's.** `parseCallbackTargets` throws on any malformed entry in the whole JSON blob, so a bad novel-translate-service entry would take down `trade-bot-mcrs`'s callbacks too. Covered in Task 4.
- **Agent catalog entry referencing a skill name that doesn't exist** would only fail at AgentSync-build time or runtime, not at review time — Task 1's test checks `agent.json`'s `skills` array matches real directories under `agent-home/source/skills/`.
- **MCP entry present in `agent.json`'s `mcp` list but no corresponding `NovelTranslateMcp.json`** would leave the connector silently unconfigured (`configured: false` per `mcpConfigResolver.ts`'s `toResolvedServer`) — Task 3's test asserts the resolver reports `configured: true` once both the JSON file and the env vars are present.

---

## Task 1: Agent skeleton (`novel-translation-agent`)

**Files:**
- Create: `agent-home/source/agents/novel-translation-agent/AGENTS.md`
- Create: `agent-home/source/agents/novel-translation-agent/agent.json`
- Create: `agent-home/source/agents/novel-translation-agent/agent.toml`
- Create: `agent-home/source/agents/novel-translation-agent/agent_sync.yaml`
- Create: `agent-home/source/agents/novel-translation-agent/settings/` (empty placeholder matching `facebook-agent/settings/`)
- Create: `agent-home/source/agents/novel-translation-agent/runtime/` (empty placeholder matching `facebook-agent/runtime/`)
- Create: `agent-home/source/agents/novel-translation-agent/tools/` (empty placeholder matching `facebook-agent/tools/`)
- Test: `src/modules/agent-catalog/novelTranslationAgent.test.ts`

**Interfaces:**
- Produces: the catalog entry `{ code: "novel-translation-agent", name: "Novel Translation Agent", default_provider: "codex", providers: ["codex", "claude"], skills: ["novel-translation"], mcp: ["NovelTranslateMcp"] }` in `agent.json`.

- [ ] **Step 1: Write the failing test**

```ts
import { readFileSync, existsSync } from "node:fs";
import { test } from "node:test";
import assert from "node:assert/strict";

test("novel-translation-agent's agent.json references only skills that exist on disk", () => {
  const agent = JSON.parse(readFileSync("agent-home/source/agents/novel-translation-agent/agent.json", "utf8"));
  assert.equal(agent.code, "novel-translation-agent");
  for (const skill of agent.skills) {
    assert.ok(existsSync(`agent-home/source/skills/${skill}/SKILL.md`), `missing skill ${skill}`);
  }
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `npm test -- --test-name-pattern "novel-translation-agent"`
Expected: FAIL — files don't exist yet.

- [ ] **Step 3: Create the agent files**

Copy the shape of `agent-home/source/agents/facebook-agent/{AGENTS.md,agent.toml,agent_sync.yaml}` verbatim-structurally, renaming references to `novel-translation-agent` and writing `AGENTS.md` to describe the agent's one job: translate/QA/edit/extract-memory for one novel chapter per task, using only the MCP tools and the prompt's instructions — never touching any filesystem outside its throwaway CLI working directory. `agent.json` as specified in Interfaces above (this makes Task 1's test pass even before Task 2 creates the skill directory — so create at minimum `agent-home/source/skills/novel-translation/SKILL.md` as an empty stub in this task, fully filled in Task 2).

- [ ] **Step 4: Run test to verify it passes**

Run: `npm test -- --test-name-pattern "novel-translation-agent"`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add agent-home/source/agents/novel-translation-agent agent-home/source/skills/novel-translation/SKILL.md src/modules/agent-catalog/novelTranslationAgent.test.ts
git commit -m "add novel-translation-agent skeleton"
```

---

## Task 2: Port the novel-translation skill (MCP-based context, outputSchema results)

**Files:**
- Modify: `agent-home/source/skills/novel-translation/SKILL.md` (replace the Task 1 stub)
- Create: `agent-home/source/skills/novel-translation/references/workflows.md`
- Create: `agent-home/source/skills/novel-translation/references/translation.md`
- Create: `agent-home/source/skills/novel-translation/references/quality.md`
- Create: `agent-home/source/skills/novel-translation/references/memory.md`
- Create: `agent-home/source/skills/novel-translation/references/glossary.md`
- Test: `src/modules/agent-catalog/novelTranslationSkill.test.ts`

**Interfaces:**
- Consumes: the MCP tool names from the main plan's Task 6 (`get_chapter_source`, `search_glossary`, `get_memory_facts`, `get_recent_summaries`) — the skill text must name these exactly so the agent calls the right tools.
- Produces: a `SKILL.md` with YAML front matter `name: novel-translation`, a `description`, and a `metadata.version`.

- [ ] **Step 1: Write the failing test**

```ts
test("novel-translation SKILL.md has required front matter fields", () => {
  const text = readFileSync("agent-home/source/skills/novel-translation/SKILL.md", "utf8");
  const frontMatter = text.match(/^---\n([\s\S]*?)\n---/)?.[1] ?? "";
  assert.match(frontMatter, /name:\s*novel-translation/);
  assert.match(frontMatter, /description:/);
});

test("SKILL.md instructs calling the four MCP tools by exact name and never instructs reading/writing novel files", () => {
  const text = readFileSync("agent-home/source/skills/novel-translation/SKILL.md", "utf8");
  for (const tool of ["get_chapter_source", "search_glossary", "get_memory_facts", "get_recent_summaries"]) {
    assert.ok(text.includes(tool), `missing reference to ${tool}`);
  }
  assert.ok(!/đọc.*file|ghi.*file/i.test(text.replace(/MCP|outputSchema/gi, "")));
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `npm test -- --test-name-pattern "novel-translation SKILL"`
Expected: FAIL

- [ ] **Step 3: Write `SKILL.md` and references**

Port the content and rules from the original `novel-translation-project` skill design (translation fidelity rules, QA severity/gate, memory evidence/cutoff rules, glossary conventions — same substance as the file-based version's `references/translation.md`, `quality.md`, `memory.md`, `glossary.md`), replacing every "read/write file at path X" instruction with "call MCP tool X with `jobId`", and replacing "write final/report to file" with "return the result via the response schema (`outputSchema`): `{ segments: [{id,text}], issues: [...], memoryDelta: [...] }` shaped per the active workflow (`TRANSLATE`/`QA`/`EDIT`/`MEMORY_EXTRACT`)."

- [ ] **Step 4: Run test to verify it passes**

Run: `npm test -- --test-name-pattern "novel-translation SKILL"`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add agent-home/source/skills/novel-translation src/modules/agent-catalog/novelTranslationSkill.test.ts
git commit -m "port novel-translation skill to MCP-based context retrieval"
```

---

## Task 3: MCP connector entry (`NovelTranslateMcp`)

**Files:**
- Create: `agent-home/source/mcp/NovelTranslateMcp.json`
- Modify: `.env.example` (add `NOVEL_TRANSLATE_MCP_URL`, `NOVEL_TRANSLATE_MCP_TOKEN`)
- Modify: `cicd/k8s/secret.keys` (add `NOVEL_TRANSLATE_MCP_TOKEN`)
- Test: extend an existing `mcpConfigResolver`-adjacent test, or create `src/modules/mcp/mcpConfigResolver.novelTranslate.test.ts`

**Interfaces:**
- Produces: `agent-home/source/mcp/NovelTranslateMcp.json` = `{ "name": "NovelTranslateMcp", "type": "http", "urlEnv": "NOVEL_TRANSLATE_MCP_URL", "tokenEnv": "NOVEL_TRANSLATE_MCP_TOKEN" }`.

- [ ] **Step 1: Write the failing test**

```ts
test("McpConfigResolver resolves NovelTranslateMcp as configured:true when the native config has a url+header for it", async () => {
  // build a resolver the same way agentPreflightService.test.ts does, with an
  // environments map providing NOVEL_TRANSLATE_MCP_URL / NOVEL_TRANSLATE_MCP_TOKEN,
  // and a native config (config.toml/settings.json fixture) listing NovelTranslateMcp
  // with url "${NOVEL_TRANSLATE_MCP_URL}" and header Authorization "Bearer ${NOVEL_TRANSLATE_MCP_TOKEN}"
  const resolved = await resolver.resolve(context);
  const entry = resolved.find((r) => r.name === "NovelTranslateMcp");
  assert.equal(entry?.configured, true);
  assert.equal(entry?.transport, "http");
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `npm test -- --test-name-pattern "NovelTranslateMcp"`
Expected: FAIL

- [ ] **Step 3: Create `NovelTranslateMcp.json` and the env var entries**

Follow `FacebookMcp.json` exactly for shape. Add the agent's generated native config entry wiring (same mechanism `facebook-agent`'s generated template uses for `FacebookMcp`) so `novel-translation-agent`'s `config.toml`/`settings.json` includes a `NovelTranslateMcp` block with `url = "${NOVEL_TRANSLATE_MCP_URL}"` and an `Authorization: Bearer ${NOVEL_TRANSLATE_MCP_TOKEN}` header.

- [ ] **Step 4: Run test to verify it passes**

Run: `npm test -- --test-name-pattern "NovelTranslateMcp"`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add agent-home/source/mcp/NovelTranslateMcp.json .env.example cicd/k8s/secret.keys src/modules/mcp
git commit -m "add NovelTranslateMcp connector for novel-translation-agent"
```

---

## Task 4: Callback target for `novel-translate-service`

**Files:**
- Modify: deployment config documentation only — no `src/` code changes (per Global Constraints); document the required `AI_TASK_CALLBACK_TARGETS` entry and `ai_agent_secret` document in `README.md`'s callback section.
- Test: `src/config/properties/callbackProperties.novelTranslate.test.ts`

**Interfaces:**
- Consumes: `parseCallbackTargets` from `src/config/properties/callbackProperties.ts` (existing, unmodified).

- [ ] **Step 1: Write the failing test**

```ts
test("parseCallbackTargets accepts a novel-translate-service entry alongside an existing trade-bot-mcrs entry without throwing", () => {
  const raw = JSON.stringify({
    "trade-bot-mcrs": { url: "http://trade-bot-mcrs.dev-tool-application.svc:8080/callback", secretCode: "trade-bot-callback" },
    "novel-translate-service": { url: "http://novel-translate-service.dev-tool-application.svc:8080/v1/internal/translation-jobs/callback", secretCode: "novel-translate-callback" },
  });
  const targets = parseCallbackTargets(raw);
  assert.equal(targets["novel-translate-service"].secretCode, "novel-translate-callback");
});

test("a malformed novel-translate-service entry (missing secretCode) throws and names the offending key", () => {
  const raw = JSON.stringify({ "novel-translate-service": { url: "http://x" } });
  assert.throws(() => parseCallbackTargets(raw), /novel-translate-service/);
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `npm test -- --test-name-pattern "novel-translate-service.*callback"`
Expected: Likely PASSES already since `parseCallbackTargets` is generic — if so, this step's "failure" is the absence of the test file itself; proceed to step 3 to confirm intent, then step 4.

- [ ] **Step 3: No production code to write** — `parseCallbackTargets` already handles this generically (Global Constraints). Document in `README.md`: the ops entry to add to `AI_TASK_CALLBACK_TARGETS` for `novel-translate-service`, and the matching document to insert into the `ai_agent_secret` Mongo collection (`{ code: "novel-translate-callback", secret_value: "<shared secret>", enabled: true }`).

- [ ] **Step 4: Run test to verify it passes**

Run: `npm test -- --test-name-pattern "novel-translate-service.*callback"`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/config/properties/callbackProperties.novelTranslate.test.ts README.md
git commit -m "document and test novel-translate-service callback target"
```
