#!/bin/sh
set -eu
ttl=${3:-300}
case "$ttl" in ''|*[!0-9]*|0*) exit 2;; esac
[ "$ttl" -le 1800 ] || exit 2
case "${2:-}" in
  slow) field='"delay_ms":1500';;
  timeout) field='"delay_ms":8000';;
  intermittent) field='"error_rate":0.4';;
  500|503) field="\"forced_status\":$2";;
  db-slow) field='"dependency":"slow"';;
  db-down) field='"dependency":"down"';;
  unready) field='"ready":false';;
  *) echo '用法: inject-fault.sh backend-01 slow|timeout|intermittent|500|503|db-slow|db-down|unready [1-1800]'; exit 2;;
esac
exec sh "$(dirname "$0")/control.sh" "$1" state "{${field},\"ttl\":$ttl}"
