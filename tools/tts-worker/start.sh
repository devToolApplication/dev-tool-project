#!/bin/sh
# Chạy server HTTPS. Chứng chỉ tự ký được tạo lần đầu; bên gọi ghim dấu vân tay in ra ở dưới.
set -eu
cd "$(dirname "$0")"
PORT="${PORT:-8443}"
CERT_DIR="${CERT_DIR:-/tmp/tts-cert}"
mkdir -p "$CERT_DIR"
# Bên thuê máy truyền sẵn chứng chỉ (để ghim trước); không có thì tự sinh.
if [ -n "${TTS_CERT_PEM_B64:-}" ] && [ -n "${TTS_KEY_PEM_B64:-}" ]; then
  (
    umask 077
    rm -f "$CERT_DIR/cert.pem" "$CERT_DIR/key.pem"
    printf %s "$TTS_CERT_PEM_B64" | base64 -d >"$CERT_DIR/cert.pem"
    printf %s "$TTS_KEY_PEM_B64" | base64 -d >"$CERT_DIR/key.pem"
  )
  unset TTS_CERT_PEM_B64 TTS_KEY_PEM_B64
fi
# Chứng chỉ ghi IP công khai (Vast đặt PUBLIC_IPADDR) để bên gọi kiểm được theo IP.
SAN="DNS:localhost,IP:127.0.0.1${PUBLIC_IPADDR:+,IP:$PUBLIC_IPADDR}"
[ -f "$CERT_DIR/cert.pem" ] || openssl req -x509 -newkey rsa:2048 -nodes -days 30 -subj /CN=tts-worker \
  -addext "subjectAltName=$SAN" \
  -keyout "$CERT_DIR/key.pem" -out "$CERT_DIR/cert.pem" 2>/dev/null
openssl x509 -in "$CERT_DIR/cert.pem" -noout -fingerprint -sha256
exec uvicorn app.main:app_from_env --factory --host 0.0.0.0 --port "$PORT" \
  --ssl-certfile "$CERT_DIR/cert.pem" --ssl-keyfile "$CERT_DIR/key.pem"
