/**
 * 무엇: 화면에 보여 줄 글자를 만드는 함수
 * 이력: 2026-12-24 처음 만듦
 */
import type { DocumentRow, Rag, ServerStatus, VectorSet } from '../api/types'

export const MAX_QUESTION = 500

export const seconds = (ms: number) => `${(ms / 1000).toFixed(1)}초`
export const times = (min: number, max: number) => (min === max ? `${min}번` : `${min}~${max}번`)

export function questionError(text: string): string {
  // 이모지도 한 글자로 센다. 서버가 세는 방법과 같다
  const n = [...text.trim()].length
  if (n === 0) return '질문을 써 주세요.'
  return n > MAX_QUESTION ? `질문은 ${MAX_QUESTION}자까지예요. 지금 ${n}자예요.` : ''
}

/** RAG 하나와 그 지시문의 판. 비교할 때는 같은 RAG의 두 판도 서로 다른 것으로 본다 */
export interface Variant { key: string; rag: Rag; version: string | null; label: string; isDefault: boolean }

export const variantKey = (ragId: string, version: string | null) => (version ? `${ragId}:${version}` : ragId)

export const versionName = (rag: Rag | undefined, version: string | null) =>
  rag?.prompt_versions.find((v) => v.id === version)?.name ?? ''

export function variants(rags: Rag[]): Variant[] {
  return rags.flatMap((rag): Variant[] => (rag.prompt_versions.length === 0
    ? [{ key: rag.id, rag, version: null, label: rag.name, isDefault: true }]
    : rag.prompt_versions.map((v) => ({
      key: variantKey(rag.id, v.id), rag, version: v.id, label: `${rag.name} · ${v.name}`, isDefault: v.id === rag.default_version,
    }))))
}

/** 이 RAG들에 필요한데 아직 없는 벡터 묶음 */
export function missingVectors(rags: Rag[], status: ServerStatus): VectorSet[] {
  return status.vectors.filter((v) => !v.ready && rags.some((r) => r.needs_vectors.includes(v.name)))
}

export function blockedReason(rag: Rag, status: ServerStatus): string {
  if (!status.api_key_ready) return 'API 키가 없어요'
  return missingVectors([rag], status).length ? '색인이 필요해요' : ''
}

/** "ACTED_IN:송강호 → ACTED_IN:괴물"을 "출연 송강호 → 출연 괴물"로 바꾼다 */
export const pathText = (path: string, labels: Record<string, string>) =>
  path.split(' → ').map((part) => {
    const at = part.indexOf(':')
    return `${labels[part.slice(0, at)] ?? part.slice(0, at)} ${part.slice(at + 1)}`
  }).join(' → ')

/** 그래프의 이름은 괄호가 빠져 있을 때가 있어, 하나로 정해질 때만 괄호를 떼고 찾는다 */
export function findDocument(documents: DocumentRow[], title: string): DocumentRow | undefined {
  const exact = documents.find((d) => d.title === title)
  if (exact) return exact
  const close = documents.filter((d) => d.title.replace(/\s*\([^)]*\)$/, '') === title)
  return close.length === 1 ? close[0] : undefined
}

export const logTime = (utc: string) =>
  new Intl.DateTimeFormat('ko-KR', { month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit', hourCycle: 'h23', timeZone: 'Asia/Seoul' })
    .format(new Date(utc))
