#!/usr/bin/env bash
# Run only in a disposable checkout. Unique project names isolate concurrent CI jobs.
set -euo pipefail
cd "$(dirname "$0")/.."
export COMPOSE_PROJECT_NAME="strata-ci-$(openssl rand -hex 6)"
export STRATA_TAG="$COMPOSE_PROJECT_NAME"
export PG_PASSWORD="$(openssl rand -hex 18)"
export TENANTS
TENANTS=$(python3 - <<'PY'
import json, secrets
print(json.dumps({secrets.token_hex(24):{"name":name,"quota":quota} for name,quota in [
    ("rpm",{"rpm":1}),("tokens",{"tpm":64}),("budget",{"daily_tokens":692})
]}))
PY
)
stack=(docker compose -f deploy/staging.yml)
cleanup() {
  if [[ $? != 0 ]]; then "${stack[@]}" logs --tail 80 primary secondary; fi
  "${stack[@]}" down --volumes
}
trap cleanup EXIT
docker build -t "strata-gateway:$STRATA_TAG" -f backend/Dockerfile .
"${stack[@]}" up -d --wait --wait-timeout 120
python3 deploy/check.py
"${stack[@]}" stop redis
python3 deploy/check.py --outage
"${stack[@]}" start redis
"${stack[@]}" up -d --wait --wait-timeout 90
curl -fsS http://127.0.0.1:18002/ready

