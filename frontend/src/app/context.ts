/**
 * 무엇: 모든 화면이 함께 쓰는 자료
 * 하는 일: RAG 목록, 문서 목록, 서버 상태를 한 번 받아 나눠 준다
 * 이력: 2026-12-24 처음 만듦
 */
import { createContext, useContext } from 'react'
import type { Dataset, DocumentRow, Rag, Sample, ServerStatus } from '../api/types'

export interface AppData {
  dataset: Dataset
  rags: Rag[]
  samples: Sample[]
  documents: DocumentRow[]
  status: ServerStatus
  refreshStatus: () => Promise<void>
  openDocument: (title: string) => void
}

export const AppContext = createContext<AppData | null>(null)

export function useApp(): AppData {
  const value = useContext(AppContext)
  if (!value) throw new Error('AppContext 밖에서 불렀습니다')
  return value
}
