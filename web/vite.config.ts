import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// base './' keeps the built site working from any folder of a static host
export default defineConfig({ base: './', plugins: [react()] });
