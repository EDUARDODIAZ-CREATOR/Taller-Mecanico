import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import vuetify from 'vite-plugin-vuetify'

const csp = "default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval'; style-src 'self' 'nonce-taller-mecanico-csp'; style-src-elem 'self' 'nonce-taller-mecanico-csp'; style-src-attr 'unsafe-inline'; img-src 'self' data: blob: http://127.0.0.1:8000 http://localhost:8000 https://taller-mecanico-backend-eijv.onrender.com; font-src 'self' data:; connect-src 'self' http://127.0.0.1:8000 http://localhost:8000 https://taller-mecanico-backend-eijv.onrender.com ws://localhost:5173 ws://127.0.0.1:5173; frame-ancestors 'self'; object-src 'none'; base-uri 'self'"

const securityHeaders: Record<string, string> = {
  'Content-Security-Policy': csp,
  'X-Frame-Options': 'SAMEORIGIN',
  'X-Content-Type-Options': 'nosniff',
  'Strict-Transport-Security': 'max-age=31536000; includeSubDomains',
  'Referrer-Policy': 'strict-origin-when-cross-origin',
  'Permissions-Policy': 'camera=(), microphone=(), geolocation=()',
  'Cache-Control': 'no-store',
}

export default defineConfig({
  plugins: [vue(), vuetify({ autoImport: true })],
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          vue: ['vue'],
          vuetify: ['vuetify'],
          vendor: ['axios'],
        },
      },
    },
  },
  server: {
    headers: securityHeaders,
  },
  preview: {
    headers: securityHeaders,
  },
})
