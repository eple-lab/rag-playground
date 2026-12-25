/**
 * 무엇: 색인 만들기 버튼과 확인 팝업
 * 하는 일: OpenAI로 무엇을 보내는지 알리고, 확인받은 뒤에만 만든다
 * 근거: docs/decisions/0005-confirm-popups.md
 * 이력: 2026-12-24 처음 만듦
 */
import { useState } from 'react'
import { api, messageOf } from '../api/client'
import type { Rag } from '../api/types'
import { useApp } from '../app/context'
import { missingVectors } from '../app/format'
import { Dialog } from './Dialog'

/** rags에 필요한 색인만 만든다 */
export function IndexButton({ rags }: { rags: Rag[] }) {
  const { status, dataset, refreshStatus } = useApp()
  const [asking, setAsking] = useState(false)
  const [building, setBuilding] = useState(false)
  const [error, setError] = useState('')
  const missing = missingVectors(rags, status)
  if (!status.api_key_ready || !missing.length) return null

  const build = async () => {
    setBuilding(true)
    setError('')
    try {
      await api.buildIndex(dataset.id, missing.map((v) => v.name))
    } catch (e) {
      setError(messageOf(e))
    }
    try { await refreshStatus() } catch (e) { setError(messageOf(e)) }
    setBuilding(false)
  }
  const busy = building || status.index_building
  return (
    <>
      <button className="btn sm" disabled={busy} onClick={() => setAsking(true)}>{busy ? '색인 만드는 중…' : '색인 만들기'}</button>
      {error && <span className="err" role="alert">{error}</span>}
      {asking && (
        <Dialog title="색인을 만들까요?" onClose={() => setAsking(false)} confirm={{ label: '색인 만들기', run: build }}>
          <p>“{dataset.name}” 문서 {dataset.document_count}건을 나눈 {missing.map((v) => `${v.label} ${v.count.toLocaleString()}개`).join(', ')} 중 <b className="num">새로 보낼 것은 {missing.reduce((n, v) => n + v.to_send, 0).toLocaleString()}개</b>예요. OpenAI로 보내 벡터로 바꾸고, 나머지는 전에 만든 것을 다시 써요.</p>
          <p className="meta">비용은 영화 자료의 청크 700개가 노트북 설명으로 1센트 안팎이었어요. 문서가 바뀌면 바뀐 글만 다시 보내면 돼요.</p>
        </Dialog>
      )}
    </>
  )
}
