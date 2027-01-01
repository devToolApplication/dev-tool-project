#!/usr/bin/env bash
# Chạy ai-agent-sdk-service đã build (npm ci && npm run build): ./run-sdk.sh <thư-mục-repo>
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
repo="$1"
set -a
. "$here/.env"
. "$here/env/ai-agent-sdk-service.env"
set +a

# Khai agent trong danh mục của SDK (bước này trên môi trường thật làm qua màn hình quản trị).
(cd "$here" && docker compose exec -T mongo mongosh --quiet ai-agent-mcrs --eval '
  db.ai_agents.updateOne({code: "trade-bot-flow-agent"},
    {$set: {name: "Trade Bot Flow Agent", provider: "codex", enabled: true}}, {upsert: true})' >/dev/null)

runtime="$here/.runtime"
mkdir -p "$runtime/workspaces/trade-bot" "$runtime/agent-runtime"
export AGENT_HOME_TEMPLATE_ROOT="$here/agents"
export AI_AGENT_HOME_ROOT="$runtime/agent-runtime"
export CODEX_WORKSPACE_ROOT="$runtime/workspaces"
cd "$repo"
exec node dist/main.js
