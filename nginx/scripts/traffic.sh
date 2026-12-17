#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
case "${1:-start}" in
 start) docker compose --profile traffic up -d traffic;;
 stop) docker compose --profile traffic stop traffic;;
 logs) docker compose --profile traffic logs --tail 20 -f traffic;;
 *) exit 2;;
esac
