#!/usr/bin/env bash
# Quality gate: every edit must pass before anything ships.
# Runs the API gate (lint, types, tests) and the web gate when it exists.
set -euo pipefail

# uv installs to ~/.local/bin, which is missing from non-login bash (plugin/CI).
command -v uv >/dev/null 2>&1 || export PATH="$HOME/.local/bin:$PATH"

cd "$(dirname "$0")"
cd ../api

uv sync --frozen

uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run pytest

repo_root="$(pwd)/.."
if [ -d "$repo_root/web" ] && [ -f "$repo_root/web/package.json" ]; then
  cd "$repo_root/web"
  npm run lint
  npm run typecheck
fi

echo "check.sh: all gates green."
