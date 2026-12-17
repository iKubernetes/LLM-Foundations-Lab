#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
. ./.env
docker compose config -q
docker compose exec -T nginx nginx -t
base="http://127.0.0.1:$HTTP_PORT"
for path in / /healthz /readyz; do
  curl -fsS --max-time 5 "$base$path" >/dev/null
  echo "OK $path"
done
docker compose exec -T nginx wget -qO- http://127.0.0.1:8080/stub_status
metrics=$(curl -fsS --max-time 6 "http://$EXPORTER_BIND_IP:$EXPORTER_PORT/metrics")
printf '%s\n' "$metrics" | grep -E '^nginx_up(\{[^}]*\})? 1(\.0+)?$' || {
  echo '采集异常，请执行 docker compose logs nginx-exporter' >&2
  exit 1
}
for port in "$METRICS_01" "$METRICS_02"; do
  out=$(curl -fsS --max-time 4 "http://$EXPORTER_BIND_IP:$port/metrics")
  printf '%s\n' "$out" | grep -E '^mock_backend_ready 1(\.0+)?$'
done
seen=""
for i in 1 2 3 4 5 6 7 8; do
  result=$(curl -fsS --max-time 7 "$base/api/users")
  echo "$result"
  seen="$seen $result"
  case "$seen" in *backend-01*backend-02*|*backend-02*backend-01*) exit 0;; esac
done
echo "未观察到两个实例，请暂停流量后重试" >&2
exit 1
