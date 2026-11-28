#!/usr/bin/env bash
# WSL development bootstrap: uv, PostgreSQL 16 server, Node.js 22 LTS.
# Idempotent: safe to re-run. Requires sudo without password or typed once.
set -euo pipefail

export DEBIAN_FRONTEND=noninteractive

if ! command -v uv >/dev/null 2>&1; then
  echo "Installing uv..."
  curl -LsSf https://astral.sh/uv/install.sh | sh
fi
export PATH="$HOME/.local/bin:$PATH"

echo "Updating apt..."
sudo apt-get update -y

if ! dpkg -s postgresql-16 >/dev/null 2>&1; then
  echo "Installing PostgreSQL 16 server..."
  sudo apt-get install -y postgresql-16
fi

if ! command -v node >/dev/null 2>&1 || [[ "$(node -v | cut -c2-3)" -lt 22 ]]; then
  echo "Installing Node.js 22 LTS..."
  curl -fsSL https://deb.nodesource.com/setup_22.x | sudo bash -
  sudo apt-get install -y nodejs
fi

echo "Starting PostgreSQL..."
sudo service postgresql start

sudo -u postgres psql -tc "SELECT 1 FROM pg_roles WHERE rolname = 'authguard'" | grep -q 1 \
  || sudo -u postgres psql -c "CREATE ROLE authguard LOGIN PASSWORD 'authguard' CREATEDB"
sudo -u postgres psql -c "ALTER ROLE authguard PASSWORD 'authguard';" >/dev/null

for db in authguard authguard_a authguard_b authguard_c authguard_d authguard_e authguard_test; do
  sudo -u postgres psql -tc "SELECT 1 FROM pg_database WHERE datname = '${db}'" | grep -q 1 \
    || sudo -u postgres psql -c "CREATE DATABASE ${db} OWNER authguard"
done

echo "WSL bootstrap complete."
uv --version
node -v
psql --version

# Playwright (E2E) needs system Chromium libraries; install once.
if command -v npx >/dev/null 2>&1 && ! dpkg -s libnspr4 >/dev/null 2>&1; then
  repo_root="$(cd "$(dirname "$0")/.." && pwd)"
  if [ -f "$repo_root/e2e/package.json" ]; then
    echo "Installing Playwright chromium system dependencies..."
    (cd "$repo_root/e2e" \
      && sudo -n env DEBIAN_FRONTEND=noninteractive npx playwright install-deps chromium >/dev/null 2>&1) \
      || echo "warn: chromium deps not installed; run 'cd e2e && sudo npx playwright install-deps chromium'"
  fi
fi
