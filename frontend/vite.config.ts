import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import path from 'path'

// 云服务器部署使用子路径；GitHub Pages 构建时由 VITE_BASE_PATH 覆盖（如 /repo-name/）
const BASE_PATH = process.env.VITE_BASE_PATH || '/ontologyagent/'

export default defineConfig({
  base: BASE_PATH,
  define: {
    'import.meta.env.VITE_DEMO_MODE': JSON.stringify(process.env.VITE_DEMO_MODE || ''),
  },
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: { '@': path.resolve(__dirname, './src') },
  },
  server: {
    port: 5173,
    proxy: {
      // 本地演示：mock 后端 3001；用 Docker 时改为 8000
      '/ontologyagent/api':    { target: 'http://localhost:3001', changeOrigin: true, rewrite: (p) => p.replace(/^\/ontologyagent/, '') },
      '/ontologyagent/health': { target: 'http://localhost:3001', changeOrigin: true, rewrite: (p) => p.replace(/^\/ontologyagent/, '') },
      '/api':    { target: 'http://localhost:3001', changeOrigin: true },
      '/health': { target: 'http://localhost:3001', changeOrigin: true },
    },
  },
})
