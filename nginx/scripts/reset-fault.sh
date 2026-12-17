#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
docker compose up -d --wait backend-01 backend-02 nginx nginx-exporter
for b in backend-01 backend-02; do
  sh scripts/control.sh "$b" reset '{}'
done
