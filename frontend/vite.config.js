import { defineConfig } from 'vite'
import { readFileSync } from 'node:fs'

const proxy = { '/api': 'http://127.0.0.1:8001' }
const notices = new URL('../THIRD_PARTY_NOTICES.md', import.meta.url)
const fileName = 'assets/third-party-notices.txt'

export default defineConfig({
  plugins: [{
    name: 'third-party-notices',
    configureServer(server) {
      server.middlewares.use('/' + fileName, (_req, res) => {
        res.setHeader('Content-Type', 'text/plain; charset=utf-8')
        res.end(readFileSync(notices))
      })
    },
    generateBundle() {
      this.emitFile({ type: 'asset', fileName, source: readFileSync(notices) })
    },
  }],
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
