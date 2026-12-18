import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  build: { outDir: '../../packages/core/privacyfidelity/web', emptyOutDir: true },
  plugins: [vue()],
  server: { proxy: { '/v1': 'http://127.0.0.1:8766' } },
})
