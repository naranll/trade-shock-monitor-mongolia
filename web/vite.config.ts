import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Node provides `process` here; its type package is not installed, so only the part used is declared
declare const process: { env: Record<string, string | undefined> };

// './', the default, keeps the built site working from any folder of a static host.
// A host that needs an absolute path sets BASE_PATH, e.g. /trade-shock-monitor-mongolia/ (docs/notes/deployment.md)
const base = process.env.BASE_PATH || './';

export default defineConfig({ base: base.endsWith('/') ? base : `${base}/`, plugins: [react()] });
