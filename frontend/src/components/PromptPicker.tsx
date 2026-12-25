/**
 * 무엇: 지시문의 판 고르기와 지시문 보기 팝업
 * 하는 일: 판이 여러 개인 RAG에서 판을 고르고, 전문과 바탕이 된 판에서 새로 생긴 줄을 보여 준다
 * 근거: docs/decisions/0018-prompt-versions.md
 * 이력: 2026-12-25 처음 만듦
 */
import { useState } from 'react'
import type { Rag } from '../api/types'
import { useApp } from '../app/context'
import { Dialog } from './Dialog'

interface Props { rag: Rag; version: string; onPick: (version: string) => void }

export function PromptPicker({ rag, version, onPick }: Props) {
  const [reading, setReading] = useState(false)
  return (
    <div className="sub" role="group" aria-label="지시문 판">
      <span>지시문</span>
      <div className="picks">
        {rag.prompt_versions.map((v) => (
          <button key={v.id} className="tab" aria-pressed={v.id === version} onClick={() => onPick(v.id)}>
            {v.name}{v.id === rag.default_version && ' (기본)'}
          </button>
        ))}
      </div>
      <button className="btn sm" onClick={() => setReading(true)}>지시문 보기</button>
      {reading && <PromptDialog rag={rag} version={version} onClose={() => setReading(false)} />}
    </div>
  )
}

function PromptDialog({ rag, version, onClose }: { rag: Rag; version: string; onClose: () => void }) {
  const { dataset } = useApp()
  const now = rag.prompt_versions.find((v) => v.id === version)
  const before = rag.prompt_versions.find((v) => v.id === now?.based_on)
  if (!now) return null
  return (
    <Dialog title={`${rag.name} 지시문 · ${now.name}`} wide onClose={onClose}>
      <p>{before ? `바꾼 이유: ${now.note}` : now.note}</p>
      {before && <p className="meta">색이 있는 줄은 바탕이 된 “{before.name}”에 없던 줄이에요. 빠진 줄은 그 판을 골라서 볼 수 있어요.</p>}
      {Object.entries(now.texts).map(([role, text]) => {
        const old = before && new Set((before.texts[role] ?? '').split('\n'))
        return (
          <section key={role}>
            <h2>{dataset.prompt_labels[role] ?? role}{old && text === before.texts[role] && <span className="meta"> ({before!.name}과 같음)</span>}</h2>
            <div className="prompt">
              {text.split('\n').map((line, i) => <div key={i} className={old && line && !old.has(line) ? 'new' : ''}>{line || '\u00a0'}</div>)}
            </div>
          </section>
        )
      })}
      {Object.values(now.texts).some((t) => t.includes('{도구}')) && <p className="meta">{'{도구}'} 자리에는 서버가 도구 이름과 설명을 넣어요.</p>}
      <p className="meta">자료 속 지시를 따르지 않게 하는 안전 규칙은 어느 판이든 서버가 따로 붙여요.</p>
    </Dialog>
  )
}
