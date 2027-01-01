#!/usr/bin/env bash
# Chạy dev-tool-web (đã npm ci) trỏ vào stack local: ./run-web.sh <thư-mục-repo> [port]
# Service không có ở local (tool-mcrs, job-service...) trỏ về cổng trống để không gọi ra môi trường thật.
# Chép source sang .runtime/web rồi đổi environment.ts ở bản chép; repo web không bị sửa.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(cd "$1" && pwd)"
port="${2:-4200}"
web="$here/.runtime/web"

rm -rf "$web"
mkdir -p "$web"
(cd "$repo" && git ls-files -z | xargs -0 -I{} cp --parents {} "$web/")
ln -s "$repo/node_modules" "$web/node_modules"

env_file="$web/src/enviroment/environment.ts"
sed -i \
  -e "s#tradeBotMock: true#tradeBotMock: false#" \
  -e "s#dangerouslySkipPermissions: true#dangerouslySkipPermissions: false#" \
  -e "s#url: 'https://keycloak\.[^']*'#url: 'http://localhost:8180'#" \
  -e "s#localhost:31002/trade-bot-mcrs#localhost:8080/trade-bot-mcrs#g" \
  -e "s#https://api\.[0-9.]*\.nip\.io#http://localhost:8099#g" \
  -e "s#wss://api\.[0-9.]*\.nip\.io#ws://localhost:8099#g" \
  "$env_file"

cd "$web"
exec npx ng serve --configuration development --port "$port"
