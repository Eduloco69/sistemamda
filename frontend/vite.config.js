import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    // En Docker sobre Windows el volumen montado no notifica cambios de archivos:
    // sin polling, Vite no detecta las ediciones y sigue sirviendo código antiguo.
    watch: {
      usePolling: true,
      interval: 300,
    },
  },
})
