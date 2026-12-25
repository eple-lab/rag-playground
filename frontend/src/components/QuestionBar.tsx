/**
 * 무엇: 질문 입력 줄
 * 하는 일: 질문을 받고, 예시를 고르게 하고, 실행할 수 없으면 이유를 옆에 보여 준다
 * 근거: docs/04-screens.md "RAG 탭", "빈 상태와 오류 상태"
 * 이력: 2026-12-24 처음 만듦
 */
import { useState, type ReactNode } from 'react'
import { useApp } from '../app/context'
import { questionError, times } from '../app/format'

interface Props {
  question: string
  setQuestion: (text: string) => void
  label: string
  busy: boolean
  /** 비어 있지 않으면 실행을 막고 이유를 보여 준다 */
  blocked: string
  minCalls: number
  maxCalls: number
  onRun: () => void
  children?: ReactNode
}

export function QuestionBar({ question, setQuestion, label, busy, blocked, minCalls, maxCalls, onRun, children }: Props) {
  const { samples, status, dataset } = useApp()
  const [touched, setTouched] = useState(false)
  const error = questionError(question)
  const stopped = busy || blocked !== ''

  const run = () => {
    setTouched(true)
    if (!stopped && !error) onRun()
  }
  return (
    <>
      <div className="row">
        <textarea aria-label="질문" placeholder={dataset.placeholder} value={question}
          onChange={(e) => { setQuestion(e.target.value); setTouched(true) }}
          onKeyDown={(e) => {
            // 한글을 조합하는 중의 Enter는 글자를 마치는 것이라 보내지 않는다
            if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); run() }
          }} />
        <button className="btn main" disabled={stopped} onClick={run}>{busy ? '찾는 중…' : label}</button>
      </div>
      <div className="sub">
        <select aria-label="예시 질문" style={{ width: 'min(420px, 100%)' }}
          value={samples.find((s) => s.text === question)?.id ?? ''}
          onChange={(e) => { const s = samples.find((x) => x.id === e.target.value); if (s) setQuestion(s.text) }}>
          <option value="">예시 질문 고르기</option>
          {samples.map((s) => <option key={s.id} value={s.id}>예시: {s.text}</option>)}
        </select>
        <span className="num">예상 LLM 호출 {times(minCalls, maxCalls)}</span>
        {blocked && <span className="warn">{blocked}</span>}
        {children}
        {!status.api_key_ready && <span>.env에 키를 넣고 서버를 다시 켜 주세요.</span>}
        <span className="err" role="status">{touched ? error : ''}</span>
      </div>
    </>
  )
}
