/**
 * 무엇: RAG 하나로 질문하는 화면
 * 하는 일: 고른 RAG에 질문하고 답변, 거친 단계, 근거를 보여 준다
 * 근거: docs/04-screens.md "RAG 탭"
 * 이력: 2026-12-24 처음 만듦
 */
import { useEffect, useRef } from 'react'
import { api, ApiError, messageOf } from '../../api/client'
import type { AskResult, Rag } from '../../api/types'
import { useApp } from '../../app/context'
import { blockedReason } from '../../app/format'
import { IndexButton } from '../../components/IndexButton'
import { QuestionBar } from '../../components/QuestionBar'
import { EvidenceView, LimitNotice, Meta, StepList } from '../../components/Result'

export interface AskState { busy: boolean; result?: AskResult; error?: string; logId?: number | null }

interface Props {
  rag: Rag
  question: string
  setQuestion: (text: string) => void
  state: AskState
  setState: (ragId: string, state: AskState) => void
}

export function AskPage({ rag, question, setQuestion, state, setState }: Props) {
  const { status } = useApp()
  const out = useRef<HTMLDivElement>(null)
  const running = useRef(new Set<string>())
  const blocked = blockedReason(rag, status)

  const run = async () => {
    // 화면이 바뀌기 전에 연달아 눌러도 한 번만 보낸다
    if (running.current.has(rag.id)) return
    running.current.add(rag.id)
    setState(rag.id, { busy: true })
    try {
      setState(rag.id, { busy: false, result: await api.ask(rag.id, question.trim()) })
    } catch (e) {
      setState(rag.id, { busy: false, error: messageOf(e), logId: e instanceof ApiError ? e.logId : null })
    } finally {
      running.current.delete(rag.id)
    }
  }

  // 좁은 화면에서는 결과가 아래에 있어, 새 결과가 나오면 보이게 옮긴다
  const wasBusy = useRef({ id: rag.id, busy: state.busy })
  useEffect(() => {
    const before = wasBusy.current
    wasBusy.current = { id: rag.id, busy: state.busy }
    if (before.id === rag.id && before.busy && !state.busy && window.innerWidth <= 980) out.current?.scrollIntoView({ block: 'start' })
  }, [rag.id, state.busy])

  return (
    <>
      <section className="ask">
        <p className="meta" style={{ fontSize: 14, color: 'var(--tx2)' }}>{rag.summary}</p>
        <QuestionBar question={question} setQuestion={setQuestion} label="질문하기" busy={state.busy} blocked={blocked}
          minCalls={rag.min_llm_calls} maxCalls={rag.max_llm_calls} onRun={run}>
          <IndexButton rags={[rag]} />
        </QuestionBar>
      </section>
      <div ref={out} aria-live="polite">
        <Outcome key={rag.id} state={state} blocked={blocked} name={rag.name} question={question} />
      </div>
    </>
  )
}

function Outcome({ state, blocked, name, question }: { state: AskState; blocked: string; name: string; question: string }) {
  const { result: r } = state
  if (state.busy) return <section className="card empty"><span className="wait">근거를 찾고 답을 쓰는 중이에요</span></section>
  if (state.error) {
    return (
      <section className="card empty">
        <p className="err" role="alert">{state.error}</p>
        {state.logId && <p className="meta">로그 {state.logId}번에 남겼어요.</p>}
      </section>
    )
  }
  if (!r) {
    return (
      <section className="card empty">
        <p>{blocked ? `${name}: 지금은 쓸 수 없어요. ${blocked}.` : '아직 결과가 없어요. 질문하면 답변, 거친 단계, 찾은 근거가 여기에 나와요.'}</p>
      </section>
    )
  }
  return (
    <div className="cols">
      <div className="stack">
        <section className="card">
          <div className="head"><h2>답변</h2><Meta ms={r.elapsed_ms} calls={r.llm_calls} input={r.tokens.input} output={r.tokens.output} /></div>
          {r.question !== question.trim() && <p className="asked">이 답변의 질문: {r.question}</p>}
          <div className="answer">{r.answer}</div>
          {r.status === 'no_evidence' && <p className="meta">질문에 필요한 근거를 찾지 못해 LLM을 부르지 않았어요. 오류가 아니에요.</p>}
          {r.limit_reached && <LimitNotice />}
          {r.log_id === null && <p className="warn">이 결과는 로그에 저장하지 못했어요.</p>}
        </section>
        <section className="card"><div className="head"><h2>거친 단계</h2></div><StepList steps={r.steps} /></section>
      </div>
      <div className="stack"><EvidenceView key={r.log_id} evidence={r.evidence} candidates={r.candidates} /></div>
    </div>
  )
}
