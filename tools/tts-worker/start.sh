#!/bin/sh
# Chạy server HTTPS. Chứng chỉ tự ký được tạo lần đầu; bên gọi ghim dấu vân tay in ra ở dưới.
set -eu
cd "$(dirname "$0")"
PORT="${PORT:-8443}"
CERT_DIR="${CERT_DIR:-/tmp/tts-cert}"
mkdir -p "$CERT_DIR"
# Chứng chỉ ghi IP công khai (Vast đặt PUBLIC_IPADDR) để bên gọi kiểm được theo IP.
SAN="DNS:localhost,IP:127.0.0.1${PUBLIC_IPADDR:+,IP:$PUBLIC_IPADDR}"
[ -f "$CERT_DIR/cert.pem" ] || openssl req -x509 -newkey rsa:2048 -nodes -days 30 -subj /CN=tts-worker \
  -addext "subjectAltName=$SAN" \
  -keyout "$CERT_DIR/key.pem" -out "$CERT_DIR/cert.pem" 2>/dev/null
openssl x509 -in "$CERT_DIR/cert.pem" -noout -fingerprint -sha256
exec uvicorn app.main:app_from_env --factory --host 0.0.0.0 --port "$PORT" \
  --ssl-certfile "$CERT_DIR/cert.pem" --ssl-keyfile "$CERT_DIR/key.pem"
