# Teacher AI Explainer — developer tasks
# Works on macOS, Linux, and Windows (PowerShell). Run `just` to list recipes.

set windows-shell := ["powershell", "-NoProfile", "-Command"]
set dotenv-load := true

frontend_dir := "whiteboard-dashboard"

# List available recipes
default:
    @just --list

# Verify the local toolchain is present, then sync dependencies
bootstrap:
    #!/usr/bin/env bash
    set -euo pipefail
    missing=0
    command -v uv   > /dev/null || { echo "Missing uv   — https://docs.astral.sh/uv/getting-started/installation/"; missing=1; }
    command -v node > /dev/null || { echo "Missing Node 22+ — https://nodejs.org/"; missing=1; }
    if [ "$missing" -ne 0 ]; then
        echo ""
        echo "Install the tools above, or use the dev container: devcontainer up --workspace-folder ."
        exit 1
    fi
    echo "Toolchain OK: uv $(uv --version | cut -d' ' -f2), node $(node -v)"
    just install

# Sync Python (uv) and Node (npm) dependencies from the lock files
install:
    uv sync --locked
    cd {{frontend_dir}} && npm ci

# Run both servers (backend :8000, frontend :5173)
[parallel]
dev: dev-backend dev-frontend

# Backend only on :8000
dev-backend:
    uv run python teacher_ai.py

# Frontend only on :5173 (FE_HOST/FE_PORT come from .env; Vite never reads PORT)
dev-frontend:
    cd {{frontend_dir}} && npm run dev

# Lint, type check, and test everything the same way CI does
test: lint-backend test-backend lint-frontend test-frontend

# pytest on the backend test suite
test-backend:
    uv run pytest tests/ -v

# ruff lint for the backend
lint-backend:
    uv run ruff check .

# ruff autoformat for the backend
format-backend:
    uv run ruff format .

# eslint + tsc --noEmit for the frontend
lint-frontend:
    cd {{frontend_dir}} && npm run lint && npm run typecheck

# vitest for the frontend
test-frontend:
    cd {{frontend_dir}} && npm run test

# production build of the frontend
build-frontend:
    cd {{frontend_dir}} && npm run build

# Re-lock dependencies and refresh the explicit top-level pins in requirements.txt
lock:
    uv lock
    uv run --no-project python scripts/sync_requirements.py

# Security: bandit SAST (non-fatal) then pip-audit, which decides the exit code
audit:
    -uvx bandit -r . -x tests/,./.venv
    uvx pip-audit -r requirements.txt

# Remove generated environments and build output (cross-platform via Python)
clean:
    uv run --no-project python -c "import shutil; [shutil.rmtree(p, ignore_errors=True) for p in ['.venv', '{{frontend_dir}}/node_modules', '{{frontend_dir}}/dist']]; print('cleaned')"
