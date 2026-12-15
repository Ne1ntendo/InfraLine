import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  // The backend's CORS settings only allow this port.
  server: { port: 5173, strictPort: true },
})
