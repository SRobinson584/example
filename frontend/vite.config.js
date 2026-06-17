import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  // Expose the project's existing REACT_APP_* vars (from .env) to app code via
  // import.meta.env, alongside Vite's default VITE_* prefix.
  envPrefix: ['VITE_', 'REACT_APP_'],
  server: {
    port: 3000
  }
})
