#!/usr/bin/env bash
# Playwright E2E: starts the API (fake extractor) and the web app, runs the
# suite against them, then takes both servers down. No fixed sleeps anywhere
# in the tests (PLAN.md, Testing).
set -euo pipefail
cd "$(dirname "$0")/.."

# uv installs to ~/.local/bin, which is missing from non-login bash.
command -v uv >/dev/null 2>&1 || export PATH="$HOME/.local/bin:$PATH"

export DATABASE_URL="postgresql+asyncpg://authguard:authguard@127.0.0.1:5432/authguard_test"
export APP_ENV=local
export EXTRACTOR=fake
export APP_URL="http://localhost:3000"
export API_URL="http://localhost:8000"

echo "==> database"
log_dir=".e2e-logs"
mkdir -p "$log_dir"
(
  cd api
  uv sync --frozen
  uv run alembic upgrade head
  uv run python -m scripts.seed_payer_config
) >"$log_dir/setup.log" 2>&1

echo "==> starting api (8000) and web (3000)"
(cd web && npm ci) >"$log_dir/web-install.log" 2>&1
(cd api && uv run uvicorn app.main:app --port 8000) >"$log_dir/api.log" 2>&1 & API_PID=$!
(cd web && npm run dev -- --port 3000) >"$log_dir/web.log" 2>&1 & WEB_PID=$!
trap 'kill "$API_PID" "$WEB_PID" 2>/dev/null || true' EXIT

echo "==> waiting for the stack"
for _ in $(seq 1 90); do
  if curl -sf http://localhost:8000/healthz >/dev/null 2>&1; then break; fi
  sleep 1
done
for _ in $(seq 1 120); do
  if curl -sf http://localhost:3000 >/dev/null 2>&1; then break; fi
  sleep 1
done
curl -sf http://localhost:8000/healthz >/dev/null
curl -sf http://localhost:3000 >/dev/null

echo "==> playwright"
(
  cd e2e
  npm ci
  npx playwright install chromium
  npx playwright test --project=chromium "$@"
)
