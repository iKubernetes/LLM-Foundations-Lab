#!/bin/sh
set -eu
cd "$(dirname "$0")"
exec python3 verify.py "${1:-normal}"
