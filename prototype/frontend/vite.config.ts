import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  base: './', // relative paths, so the build also works in a subfolder (the online demo)
  plugins: [react()],
  server: { proxy: { '/api': 'http://localhost:8000' } },
})
