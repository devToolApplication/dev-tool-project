#!/usr/bin/env bash
# Dựng Mongo (replica set rs0), Postgres, Redis, Keycloak local. Chạy lại được nhiều lần.
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -f .env ]; then
  (
    umask 077
    for name in FLOWABLE_DB_PASSWORD KEYCLOAK_ADMIN_PASSWORD TRADE_BOT_MCRS_CLIENT_SECRET \
      AI_AGENT_MCRS_CLIENT_SECRET AI_AGENT_SDK_CLIENT_SECRET JOB_SERVICE_CLIENT_SECRET \
      TRADE_BOT_AI_CLIENT_SECRET E2E_USER_PASSWORD; do
      echo "$name=$(openssl rand -hex 24)"
    done
    echo "SECRET_ENCRYPTION_KEY=$(openssl rand -base64 32)"
  ) > .env
fi

docker compose up -d --wait mongo postgres redis
docker compose up -d keycloak

docker compose exec -T mongo mongosh --quiet --eval '
  try { rs.status() } catch (e) { rs.initiate({_id: "rs0", members: [{_id: 0, host: "localhost:27017"}]}) }' >/dev/null
for _ in $(seq 60); do
  docker compose exec -T mongo mongosh --quiet --eval 'db.hello().isWritablePrimary' | grep -q true && break
  sleep 1
done

for _ in $(seq 120); do
  curl -sf --noproxy '*' http://localhost:8180/realms/develop_tool_realm/.well-known/openid-configuration >/dev/null && { echo "Sẵn sàng."; exit 0; }
  sleep 2
done
echo "Keycloak không lên sau 4 phút, xem: docker compose logs keycloak" >&2
exit 1
