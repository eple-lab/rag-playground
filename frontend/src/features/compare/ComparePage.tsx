/**
 * 무엇: 비교 화면
 * 하는 일: 고른 RAG에 같은 질문을 따로 보내, 먼저 끝난 결과부터 보여 준다. 하나가 실패해도 나머지는 나온다
 * 근거: docs/decisions/0010-choose-what-to-compare.md
 * 이력: 2026-12-24 처음 만듦
 */
import { Fragment, useRef, useState, type CSSProperties, type Dispatch, type SetStateAction } from 'react'
import { api, ApiError, messageOf } from '../../api/client'
import type { AskResult } from '../../api/types'
import { useApp } from '../../app/context'
import { blockedReason, seconds, times, variants, type Variant } from '../../app/format'
import { Dialog } from '../../components/Dialog'
import { IndexButton } from '../../components/IndexButton'
import { QuestionBar } from '../../components/QuestionBar'
import { WebSwitch } from '../../components/WebSwitch'
import { FindingNotice, LimitNotice, Meta, SourceTags, WebTag } from '../../components/Result'

const SIDE_BY_SIDE = 4

type Cell =
  | { key: string; state: 'wait' }
  | { key: string; state: 'ok'; result: AskResult }
  | { key: string; state: 'fail'; message: string; logId: number | null }

export interface CompareState { question: string; cells: Cell[] }

interface Props {
  question: string
  setQuestion: (text: string) => void
  picks: Set<string>
  setPicks: (ids: Set<string>) => void
  state: CompareState | null
  setState: Dispatch<SetStateAction<CompareState | null>>
  web: boolean
  setWeb: (on: boolean) => void
}

export function ComparePage({ question, setQuestion, picks, setPicks, state, setState, web, setWeb }: Props) {
  const { rags, status, dataset } = useApp()
  const [asking, setAsking] = useState(false)
  const out = useRef<HTMLDivElement>(null)
  const options = variants(rags)
  const chosen = options.filter((v) => picks.has(v.key))
  // 전체 선택은 RAG마다 기본 판 하나씩이다. 따로 고른 다른 판은 그대로 둔다
  const defaults = options.filter((v) => v.isDefault)
  const all = defaults.every((v) => picks.has(v.key))
  const busy = state?.cells.some((c) => c.state === 'wait') ?? false
  const min = chosen.reduce((n, r) => n + r.rag.min_llm_calls, 0)
  const max = chosen.reduce((n, r) => n + r.rag.max_llm_calls, 0)
  // 웹 검색은 쓸 수 있는 RAG에만 켜진다. 나머지는 그대로 자료만 본다
  const canWeb = dataset.web_allowed && chosen.some((r) => r.rag.max_web_searches > 0)
  const webOf = (r: Variant) => dataset.web_allowed && web && r.rag.max_web_searches > 0
  const maxWeb = chosen.reduce((n, r) => n + (webOf(r) ? r.rag.max_web_searches : 0), 0)
  const waiting = chosen.filter((r) => blockedReason(r.rag, status))
  const blocked = !status.api_key_ready ? 'API 키가 없어요'
    : chosen.length < 2 ? '2개 이상 골라 주세요'
      : waiting.length ? `색인이 필요한 RAG: ${[...new Set(waiting.map((r) => r.rag.name))].join(', ')}` : ''

  const start = () => {
    const text = question.trim()
    const compareId = crypto.randomUUID()
    setState({ question: text, cells: chosen.map((r) => ({ key: r.key, state: 'wait' })) })
    const put = (cell: Cell) => setState((s) => s && { ...s, cells: s.cells.map((c) => (c.key === cell.key ? cell : c)) })
    for (const r of chosen) {
      api.ask(dataset.id, r.rag.id, text, { version: r.version, compareId, web: webOf(r) }).then(
        (result) => put({ key: r.key, state: 'ok', result }),
        (e) => put({ key: r.key, state: 'fail', message: messageOf(e), logId: e instanceof ApiError ? e.logId : null }),
      )
    }
    if (window.innerWidth <= 980) out.current?.scrollIntoView({ block: 'start' })
  }
  const toggle = (id: string) => {
    const next = new Set(picks)
    if (!next.delete(id)) next.add(id)
    setPicks(next)
  }

  return (
    <>
      <section className="ask">
        <QuestionBar question={question} setQuestion={setQuestion} label="비교하기" busy={busy} blocked={blocked}
          minCalls={min} maxCalls={max + maxWeb} onRun={() => setAsking(true)}>
          <IndexButton rags={chosen.map((v) => v.rag)} />
        </QuestionBar>
        {canWeb && <WebSwitch on={web} setOn={setWeb} max={chosen.reduce((n, r) => n + r.rag.max_web_searches, 0)} note="Self/Corrective와 Agentic에만 적용돼요." />}
        <div className="picks" role="group" aria-label="비교할 RAG">
          <label className="pick"><input type="checkbox" checked={all}
            onChange={() => setPicks(new Set(all ? [] : [...picks, ...defaults.map((v) => v.key)]))} /><b>전체 선택</b></label>
          {options.map((v) => (
            <label key={v.key} className="pick"><input type="checkbox" checked={picks.has(v.key)} onChange={() => toggle(v.key)} />{v.label}</label>
          ))}
        </div>
      </section>
      <div ref={out} style={{ minWidth: 0 }}>
        {!state && <section className="card empty"><p>비교할 RAG를 고르고 질문해 보세요. 먼저 끝난 결과부터 나와요.</p></section>}
        {state && state.question !== question.trim() && <p className="asked">이 결과의 질문: {state.question}</p>}
        {state && (state.cells.length <= SIDE_BY_SIDE ? <Cards cells={state.cells} /> : <Summary cells={state.cells} />)}
      </div>
      {asking && (
        <Dialog title="이대로 비교할까요?" onClose={() => setAsking(false)} confirm={{ label: '비교 실행', run: start }}>
          <p>{question.trim()}</p>
          <div className="picks">{chosen.map((r) => <span key={r.key} className="tag ac">{r.label} {times(r.rag.min_llm_calls, r.rag.max_llm_calls)}</span>)}</div>
          <p>OpenAI LLM을 <span className="big num">{times(min, max + maxWeb)}</span> 불러요.{maxWeb > 0 && ` 이 가운데 웹 검색이 최대 ${maxWeb}번이고, 검색어가 밖으로 나가요.`}</p>
        </Dialog>
      )}
    </>
  )
}

const labelOf = (options: Variant[], key: string) => options.find((v) => v.key === key)?.label

function CellState({ cell }: { cell: Cell }) {
  if (cell.state === 'wait') return <span className="wait">찾는 중</span>
  return cell.state === 'fail' ? <span className="tag bad">실패</span> : <span className="tag ok">끝남</span>
}

function CellBody({ cell }: { cell: Cell }) {
  if (cell.state === 'wait') return <p className="meta">결과를 기다리고 있어요.</p>
  if (cell.state === 'fail') return <div className="answer">{cell.message}{cell.logId && ` 로그 ${cell.logId}번에 남겼어요.`}</div>
  return <><div className="answer">{cell.result.answer}</div><WebTag count={cell.result.web_searches} /><FindingNotice findings={cell.result.findings} />{cell.result.limit_reached && <LimitNotice />}<SourceTags evidence={cell.result.evidence} /></>
}

function Cards({ cells }: { cells: Cell[] }) {
  const options = variants(useApp().rags)
  return (
    <div className="grid" style={{ '--n': cells.length } as CSSProperties}>
      {cells.map((c) => (
        <section key={c.key} className="card" aria-label={labelOf(options, c.key)}>
          <div className="head">
            <h2>{labelOf(options, c.key)}</h2>
            {c.state === 'ok' ? <Meta ms={c.result.elapsed_ms} calls={c.result.llm_calls} input={c.result.tokens.input} output={c.result.tokens.output} />
              : <CellState cell={c} />}
          </div>
          <CellBody cell={c} />
        </section>
      ))}
    </div>
  )
}

function Summary({ cells }: { cells: Cell[] }) {
  const options = variants(useApp().rags)
  const [open, setOpen] = useState<Set<string>>(new Set())
  const toggle = (id: string) => setOpen((s) => { const n = new Set(s); if (!n.delete(id)) n.add(id); return n })
  return (
    <section className="card tw">
      <table>
        <thead><tr><th>RAG</th><th>상태</th><th className="w">답변</th><th className="num">시간</th><th className="num">LLM</th></tr></thead>
        <tbody>
          {cells.map((c) => (
            <Fragment key={c.key}>
              <tr className="hit" onClick={() => toggle(c.key)}>
                <td><button className="link" aria-expanded={open.has(c.key)}>{open.has(c.key) ? '▾' : '▸'} {labelOf(options, c.key)}</button></td>
                <td style={{ whiteSpace: 'nowrap' }}><CellState cell={c} /></td>
                <td>{c.state === 'ok' ? c.result.answer.split('\n')[0] : c.state === 'fail' && <span className="meta">{c.message}</span>}</td>
                <td className="num">{c.state === 'ok' && seconds(c.result.elapsed_ms)}</td>
                <td className="num">{c.state === 'ok' && `${c.result.llm_calls}번`}</td>
              </tr>
              {open.has(c.key) && <tr><td colSpan={5}><CellBody cell={c} /></td></tr>}
            </Fragment>
          ))}
        </tbody>
      </table>
    </section>
  )
}
