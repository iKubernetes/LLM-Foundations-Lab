#!/bin/sh
set -eu
cd "$(dirname "$0")"
ip=$(sed -n 's/^LOKI_BIND_IP=//p' .env)
for i in $(seq 1 45); do
  if curl -fs --max-time 2 "${LOKI_BASE:-http://${ip}:3100}/ready"; then exit 0; fi
  sleep 2
done
echo 'Loki 未就绪，请检查 docker compose logs init loki' >&2
exit 1
