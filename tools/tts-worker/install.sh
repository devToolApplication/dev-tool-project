#!/bin/sh
# Cài trên máy trống (Debian/Ubuntu có sẵn Python và pip) rồi chạy worker.
set -eu
cd "$(dirname "$0")"
apt-get update
apt-get install -y --no-install-recommends ffmpeg openssl
REQUIREMENTS=requirements.txt
if nvidia-smi >/dev/null 2>&1; then REQUIREMENTS=requirements-gpu.txt; fi
pip install --no-cache-dir -r "$REQUIREMENTS"
exec sh start.sh
