/**
 * 무엇: 화면이 시작되는 곳
 * 이력: 2026-12-24 처음 만듦
 */
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { App } from './app/App'
import './styles.css'

createRoot(document.getElementById('root')!).render(<StrictMode><App /></StrictMode>)
