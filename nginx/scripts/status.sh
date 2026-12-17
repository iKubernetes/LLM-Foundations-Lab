#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
docker compose ps -a
for b in backend-01 backend-02; do
  sh scripts/control.sh "$b" state || echo "$b 管理接口不可用"
done
