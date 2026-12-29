/// <reference types="vitest/config" />
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// FE_HOST/FE_PORT come from the environment so the same config works for local dev
// (localhost) and inside a dev container (0.0.0.0) without CLI flags. The FE_ prefix
// keeps these distinct from the backend's BE_* variables (see teacher_ai.py).
// Raw PORT is deliberately NOT read here: only the backend needs it (Cloud Run).
const port = Number(process.env.FE_PORT) || 5173

export default defineConfig({
  plugins: [react()],
  server: {
    host: process.env.FE_HOST || 'localhost',
    port,
    // Vite only auto-allows localhost and IPs. A comma-separated list lets a developer
    // serve behind a custom DNS name without disabling host checking entirely.
    allowedHosts: process.env.FE_ALLOWED_HOSTS
      ? process.env.FE_ALLOWED_HOSTS.split(',').map((h) => h.trim()).filter(Boolean)
      : undefined,
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/__tests__/setup.ts'],
    css: true,
  },
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes("@xyflow/react")) return "vendor-reactflow";
          if (id.includes("katex") || id.includes("react-markdown") || id.includes("remark-math") || id.includes("rehype-katex")) return "vendor-math";
        },
      },
    },
  },
})
