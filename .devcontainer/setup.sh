#!/usr/bin/env bash
# Devcontainer setup: install the pinned toolchain, then project dependencies.
# Idempotent — safe to re-run after a rebuild.
set -euo pipefail

JUST_VERSION="1.59.0"

install_uv() {
  command -v uv > /dev/null 2>&1 && return
  # Install to /usr/local/bin so uv is on PATH for non-interactive shells too.
  curl -LsSf https://astral.sh/uv/install.sh | sudo env UV_INSTALL_DIR=/usr/local/bin sh
}

install_just() {
  command -v just > /dev/null 2>&1 && return
  case "$(uname -m)" in
    x86_64) arch="x86_64-unknown-linux-musl" ;;
    aarch64|arm64) arch="aarch64-unknown-linux-musl" ;;
    *) echo "Unsupported architecture: $(uname -m)" >&2; exit 1 ;;
  esac
  curl -fsSL "https://github.com/casey/just/releases/download/${JUST_VERSION}/just-${JUST_VERSION}-${arch}.tar.gz" \
    | sudo tar -xz -C /usr/local/bin just
}

install_uv
install_just

# `just install` syncs every unit from its own lock file: one uv environment per Python
# unit (libs/teacher_ai_core, projects/backend, utils) plus npm ci for projects/frontend.
just install
