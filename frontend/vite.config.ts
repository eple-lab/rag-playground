/**
 * 무엇: 개발용 화면 서버와 테스트 설정
 * 하는 일: 이 PC에서만 화면을 열고, /api 요청을 파이썬 서버로 넘긴다
 * 근거: docs/07-security.md
 * 이력: 2026-12-24 처음 만듦
 */
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [react()],
  server: { host: '127.0.0.1', port: 5173, strictPort: true, proxy: { '/api': 'http://127.0.0.1:8000' } },
  test: { environment: 'jsdom', setupFiles: './src/test-setup.ts' },
})
