#!/usr/bin/env bash
# Chạy một service Java từ jar đã build: ./run-service.sh <trade-bot-mcrs|ai-agent-mcrs> <đường-dẫn-jar>
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
name="$1"; jar="$2"
set -a
. "$here/.env"
. "$here/env/$name.env"
set +a
exec java -jar "$jar"
