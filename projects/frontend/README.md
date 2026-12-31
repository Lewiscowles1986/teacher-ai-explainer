# Teacher AI Explainer — frontend

The whiteboard UI: React 19 + Vite + ReactFlow (graph) + d3-force (layout), with KaTeX math
rendered through `react-markdown` / `remark-math` / `rehype-katex`.

Part of the `projects/` shelf — this is a deployable unit, not a library. It talks to
`projects/backend` over a WebSocket at `/ws/reason`.

## Commands

```sh
npm ci           # install from package-lock.json
npm run dev      # dev server on :5173 (FE_HOST / FE_PORT from .env)
npm run build    # production build → dist/
npm run lint     # eslint
npm run typecheck # tsc --noEmit for both tsconfig projects
npm run test     # vitest
```

From the repo root, `just dev-frontend` / `just test-frontend` / `just build-frontend` do the
same thing with the environment wiring already applied.

## Notes

- `src/types.ts` holds the shared node/message types; `src/MathNode.tsx` is the KaTeX node.
- `vite.config.ts` is type-checked by `tsconfig.node.json` (Node globals), while `src` is
  checked by `tsconfig.json`.
- The backend WebSocket URL is currently hardcoded in `src/App.tsx`; point it at
  `ws://localhost:8000/ws/reason` for local development.
- `package.json` overrides `katex` to the direct dependency's version (`"katex": "$katex"`).
  `rehype-katex`, `remark-math`/`micromark-extension-math` and `react-katex` all ask for
  `katex@^0.16`, and npm resolves that to a nested 0.16.x copy that predates the fix for
  GHSA-238p-pmpm-9mq7 (prototype pollution bypassing `trust`). The override hoists them all onto
  the patched 0.19.x, so `npm audit` stays clean instead of reporting five low-severity findings.
