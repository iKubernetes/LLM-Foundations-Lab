#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
case "$1" in backend-01|backend-02) ;; *) echo '请选择 backend-01 或 backend-02'; exit 2;; esac
docker compose exec -T "$1" python - "$2" "${3:-}" <<'PY'
import sys, urllib.request as u
path,body=sys.argv[1:]
print(u.urlopen(u.Request('http://127.0.0.1:9000/admin/'+path,body.encode() if body else None,{'Content-Type':'application/json'}),timeout=4).read().decode())
PY
