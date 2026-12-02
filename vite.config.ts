import {defineConfig} from 'vite'
export default defineConfig({server:{host:'127.0.0.1',proxy:{'/api':'http://127.0.0.1:8174'},fs:{deny:['**/fixtures/**','**/.replay/**','.env','.env.*','**/.git/**']}}})
