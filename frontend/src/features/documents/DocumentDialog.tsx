/**
 * 무엇: 문서 원문 팝업
 * 하는 일: 제목으로 문서를 찾아 원문을 보여 준다. 글자로만 그려 태그가 실행되지 않는다
 * 근거: docs/07-security.md "XSS"
 * 이력: 2026-12-24 처음 만듦
 */
import { useEffect, useState } from 'react'
import { api, messageOf } from '../../api/client'
import type { DocumentDetail } from '../../api/types'
import { useApp } from '../../app/context'
import { findDocument } from '../../app/format'
import { Dialog } from '../../components/Dialog'

export function DocumentDialog({ title, onClose }: { title: string; onClose: () => void }) {
  const { documents, dataset } = useApp()
  const row = findDocument(documents, title)
  const id = row?.id
  const [doc, setDoc] = useState<DocumentDetail | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    if (id === undefined) return
    let alive = true
    api.document(dataset.id, id).then((d) => { if (alive) setDoc(d) }, (e) => { if (alive) setError(messageOf(e)) })
    return () => { alive = false }
  }, [dataset.id, id])

  return (
    <Dialog title={row?.title ?? title} wide onClose={onClose}>
      {!row && <p>이 이름의 문서는 자료 {dataset.document_count}건 안에 없어요. 다른 문서에 이름만 나와요.</p>}
      {row && (
        <div className="sub">
          <span className="tag">{dataset.type_labels[row.type] ?? row.type}</span>
          <span className="num">{row.chars.toLocaleString()}자</span>
          <span>{dataset.source_note}</span>
        </div>
      )}
      {error && <p className="err" role="alert">{error}</p>}
      {row && !doc && !error && <p className="wait">원문을 가져오는 중이에요</p>}
      {doc && <div className="doc">{doc.text}</div>}
    </Dialog>
  )
}
