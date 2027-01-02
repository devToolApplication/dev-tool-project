#!/bin/sh
set -eu
cd "$(dirname "$0")"
PORT="${PORT:-8443}"
CERT_DIR="${CERT_DIR:-/tmp/video-cert}"
mkdir -p "$CERT_DIR"
if [ -n "${VIDEO_CERT_PEM_B64:-}" ] && [ -n "${VIDEO_KEY_PEM_B64:-}" ]; then
  (
    umask 077
    rm -f "$CERT_DIR/cert.pem" "$CERT_DIR/key.pem"
    printf %s "$VIDEO_CERT_PEM_B64" | base64 -d >"$CERT_DIR/cert.pem"
    printf %s "$VIDEO_KEY_PEM_B64" | base64 -d >"$CERT_DIR/key.pem"
  )
  unset VIDEO_CERT_PEM_B64 VIDEO_KEY_PEM_B64
fi
SAN="DNS:localhost,IP:127.0.0.1${PUBLIC_IPADDR:+,IP:$PUBLIC_IPADDR}"
[ -f "$CERT_DIR/cert.pem" ] || openssl req -x509 -newkey rsa:2048 -nodes -days 30 -subj /CN=video-worker \
  -addext "subjectAltName=$SAN" \
  -keyout "$CERT_DIR/key.pem" -out "$CERT_DIR/cert.pem" 2>/dev/null
openssl x509 -in "$CERT_DIR/cert.pem" -noout -fingerprint -sha256
exec uvicorn app.main:app_from_env --factory --host 0.0.0.0 --port "$PORT" \
  --ssl-certfile "$CERT_DIR/cert.pem" --ssl-keyfile "$CERT_DIR/key.pem"
