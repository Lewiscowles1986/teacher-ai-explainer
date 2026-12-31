# Teacher AI Explainer

A **nodal graph interface** for STEM tutoring powered by Google Gemini. Instead of a regular chatbot that dumps a wall of text, Gemini explains concepts by building a **visual reasoning tree** — each step of the solution is a node on an interactive graph, showing exactly how the AI got from point A to point B.

## How it works

1. A student asks a STEM question (e.g., "solve this integral")
2. Gemini receives the question with a function-calling tool that lets it add nodes to a graph
3. As Gemini reasons through the problem, it builds a tree of nodes: **Given** → **Principle** → **Derivation** → **Self-Correction** → **Final Answer**
4. The student sees the reasoning unfold in real-time on an interactive whiteboard
5. Each node is clickable — zoom in, see the LaTeX math, understand the step

## Getting started

### Option A — Dev Container (recommended, any OS)

Install [Docker](https://docs.docker.com/get-docker/) and either VS Code with the
[Dev Containers extension](https://marketplace.visualstudio.com/items?itemName=ms-vscode-remote.remote-containers)
or the [devcontainer CLI](https://github.com/devcontainers/cli). Then:

```sh
devcontainer up --workspace-folder .   # build, or use "Reopen in Container" in VS Code
```

The container ships Python 3.11, Node 22, `uv`, and `just`, and runs `just install`
so dependencies are ready on first boot. Ports 8000 and 5173 are forwarded.

### Option B — Local toolchain

Requires [uv](https://docs.astral.sh/uv/getting-started/installation/),
[Node 22+](https://nodejs.org/), and [just](https://github.com/casey/just#installation).

```sh
just install   # uv sync + npm ci
just           # list all recipes
```

### Everyday commands

```sh
just dev             # backend (:8000) + frontend (:5173) together
just dev-backend     # backend only — python teacher_ai.py
just dev-frontend    # frontend only — vite --host
just test            # everything CI runs: backend lint+tests, frontend lint+typecheck+tests
just audit           # pip-audit + bandit
just lock            # regenerate uv.lock and requirements.txt after editing pyproject.toml
```

Python dependencies live in [pyproject.toml](pyproject.toml) and are pinned in `uv.lock`.
`requirements.txt` mirrors the four explicit top-level pins in `pyproject.toml` — do not edit it
by hand; run `just lock` to refresh it. `uv.lock` remains the full resolved lock.

Set `LLM_PROVIDER` / `LLM_API_KEY` (see `.env.example`) before starting the backend.

### Ports and hostnames

The two servers use separate prefixes so changing one never affects the other:

| Variable | Default | Purpose |
|---|---|---|
| `BE_PORT` | `8000` | Backend port. On Cloud Run, `PORT` takes precedence (the platform assigns it) |
| `BE_HOST` | `0.0.0.0` | Backend bind address |
| `FE_PORT` | `5173` | Vite dev server port. Vite never reads `PORT` |
| `FE_HOST` | `localhost` | Vite bind address. Unset means `localhost`; `.env.example` ships `127.0.0.1`. The dev container sets `0.0.0.0` |
| `FE_ALLOWED_HOSTS` | unset | Extra Host headers Vite accepts, for custom DNS names |
| `CORS_ORIGINS` | unset | Extra origins the backend accepts, for custom ports or domains |

Defaults work for both local dev and the dev container. See `.env.example` for details.

Resolution order, so the precedence is predictable:

- **Backend:** on Cloud Run (`K_SERVICE` set) → `PORT`, then `BE_PORT`, then `8000`.
  Locally → `BE_PORT`, then `PORT`, then `8000`. Empty values are skipped, never parsed.
- **Frontend:** `FE_PORT`, then `5173`. `PORT` is ignored so the backend's Cloud Run
  variable can never move Vite.

## Stack

| Layer | Technology |
|-------|-----------|
| Backend | FastAPI + WebSocket + Google Gemini (Vertex AI) |
| Frontend | React + ReactFlow (node graph) + d3-force (physics layout) |
| Math rendering | KaTeX via remark-math + rehype-katex |
| Deployment | Firebase (frontend), Google Cloud Run (backend) |

## Why it's different

Most AI tutors just dump text. This one shows *how* the AI is thinking — it's like watching someone work through a problem on a whiteboard instead of just reading the final answer. The graph makes the reasoning process visible, auditable, and interactive.

## Project status

Built for CS598 (Human Computer Interaction and AI Agents) at Boston University. Works as a prototype. Future improvements could include:
- Bring-your-own-key mode
- Generalization beyond demo subjects
- Smoother visualization and animations
- Persistent knowledge maps across sessions
