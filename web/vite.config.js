import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Using './' allows deploying to any GitHub Pages subpath (/<repo-name>/) without changing config
export default defineConfig({
  plugins: [react()],
  base: './',
})
