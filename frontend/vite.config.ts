import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/devices': {
        target: 'http://127.0.0.1:8001',
        changeOrigin: true,
      },
      '/analytics': {
        target: 'http://127.0.0.1:8001',
        changeOrigin: true,
      },
      '/auth': {
        target: 'http://127.0.0.1:8001',
        changeOrigin: true,
      },
    },
  },
})
