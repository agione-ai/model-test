import {defineConfig, loadEnv} from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig(({ mode }) => {
    const env = loadEnv(mode, process.cwd(), 'VITE_')
    const target = env.VITE_API_TARGET || 'http://localhost:8080'

    return {
        plugins: [vue()],
        build: {
            outDir: '../src/main/resources/static',
            emptyOutDir: true
        },
        server: {
            port: 5173,
            proxy: {
                '/api': {
                    target,
                    changeOrigin: true
                }
            }
        }
    }
})
