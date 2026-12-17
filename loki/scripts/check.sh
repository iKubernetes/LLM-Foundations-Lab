#!/bin/sh
set -eu
addr=${LOKI_BASE:-http://172.29.0.165:3100}
curl -fsS --max-time 5 "$addr/ready"
status=0
for s in "$@"; do
  [ -n "$s" ] || continue
  case "$s" in
    backend-0[12]) query="{service_name=\"mock-backend\",backend=\"$s\"}";;
    *) query="{service_name=\"$s\"}";;
  esac
  printf '%s ' "$s"
  result=$(curl -fsSG --max-time 15 "$addr/loki/api/v1/query_range" --data-urlencode "query=$query" --data-urlencode 'since=15m' --data-urlencode 'limit=1')
  if ! printf '%s' "$result" | python3 -c 'import sys,json; r=json.load(sys.stdin)["data"]["result"]; print("OK" if r else "NO RECENT LOG");sys.exit(not r)'; then status=1; fi
done
exit "$status"
