import { defineConfig } from 'vite'

const proxy = { '/api': 'http://127.0.0.1:8001' }

export default defineConfig({
  server: { host: '127.0.0.1', port: 5173, strictPort: true, proxy },
  preview: { proxy },
  build: {
    rolldownOptions: {
      onwarn(warning, warn) {
        // MUI marks client components for React Server Components. This SPA is client-only.
        if (warning.code === 'MODULE_LEVEL_DIRECTIVE' &&
            warning.message.includes('use client') && warning.message.includes('@mui/')) return
        warn(warning)
      },
      output: {
        manualChunks(id) {
          if (id.includes('node_modules/leaflet/')) return 'leaflet'
          if (id.includes('node_modules/react-dom/')) return 'react-dom'
        },
      },
    },
  },
})
