import { defineConfig } from 'vite';
import vue from '@vitejs/plugin-vue';

export default defineConfig({
    plugins: [vue()],
    server: {
        // Forward API calls to the FastAPI backend during development
        proxy: {
            // API_TARGET lets a test copy of the app talk to a test backend
            '/api': process.env.API_TARGET || 'http://127.0.0.1:8000',
        },
    },
});
