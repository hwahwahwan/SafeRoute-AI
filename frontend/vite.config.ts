import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import tailwindcss from '@tailwindcss/vite'
export default defineConfig({ plugins: [vue(), tailwindcss()], server: { proxy: { '/route': 'http://localhost:8000', '/places': 'http://localhost:8000', '/accidents': 'http://localhost:8000', '/service-area': 'http://localhost:8000', '/network': 'http://localhost:8000' } } })
