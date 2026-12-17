#!/usr/bin/env bash
set -euo pipefail
name=${1:?Usage: vllm-log.sh llm vllm serve MODEL ...}
shift
[[ "$name" =~ ^[a-zA-Z0-9_-]+$ && $# -gt 0 ]] || exit 2
dir=${VLLM_LOG_DIR:-/var/log/vllm}
umask 027
mkdir -p "$dir"
export PYTHONUNBUFFERED=1
"$@" 2>&1 | tee -a "$dir/$name.log"
