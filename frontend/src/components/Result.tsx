/**
 * 무엇: 질문 결과를 보여 주는 조각들
 * 하는 일: 거친 단계, 찾은 근거, 추천 후보를 그린다. RAG 종류가 아니라 자료 모양만 보고 그린다(R-12)
 * 근거: docs/04-screens.md "RAG 탭"
 * 이력: 2026-12-24 처음 만듦
 */
import { useState } from 'react'
import type { AskStatus, Candidate, ChunkEvidence, Evidence, Finding, Step, TripleEvidence, WebEvidence } from '../api/types'
import { useApp } from '../app/context'
import { findDocument, pathText, seconds } from '../app/format'

const FIRST = 3
const FIRST_FACTS = 6

export const STATUS: Record<AskStatus, [string, string]> = {
  ok: ['답변함', 'ok'], no_evidence: ['근거 부족', 'warn'], error: ['실패', 'bad'],
}

export function Meta({ ms, calls, input, output }: { ms: number; calls: number | null; input: number | null; output: number | null }) {
  const parts = [seconds(ms)]
  if (calls !== null) parts.push(`LLM ${calls}번`)
  if (input !== null || output !== null) parts.push(`토큰 ${((input ?? 0) + (output ?? 0)).toLocaleString()}`)
  return <small className="num">{parts.join(' · ')}</small>
}

export function LimitNotice() {
  return <p className="warn">정해 둔 횟수 안에 충분한 근거를 찾거나 확인하지 못했어요. 그때까지 모은 근거로 쓴 답이에요.</p>
}

/** 웹을 쓴 답은 자료만 본 답과 바로 비교할 수 없어서 늘 표시한다 */
export function WebTag({ count }: { count: number | null }) {
  return count ? <span className="tag warn">웹 {count}번 사용</span> : null
}

export function FindingNotice({ findings }: { findings: Finding[] }) {
  if (!findings.length) return null
  return <p className="banner" role="alert">웹 검색 결과에서 숨은 지시문으로 보이는 글을 찾아 버렸어요: {[...new Set(findings.map((f) => f.source))].join(', ')}</p>
}

export function StepList({ steps }: { steps: Step[] }) {
  return (
    <ol className="steps">
      {steps.map((s, i) => (
        <li key={i}>
          <span className="n num">{i + 1}</span>
          <div><b>{s.title || s.name}</b><span className="d">{s.detail}</span></div>
        </li>
      ))}
    </ol>
  )
}

function More({ hidden, open, toggle }: { hidden: number; open: boolean; toggle: () => void }) {
  if (hidden <= 0) return null
  return <button className="btn sm more" aria-expanded={open} onClick={toggle}>{open ? '접기' : `＋ ${hidden}개 더 보기`}</button>
}

function Chunks({ items }: { items: ChunkEvidence[] }) {
  const { openDocument, documents, dataset } = useApp()
  const [open, setOpen] = useState(false)
  return (
    <section className="card">
      <div className="head"><h2>찾은 근거</h2><small className="num">청크 {items.length}개</small></div>
      <div className="ev">
        {items.slice(0, open ? undefined : FIRST).map((e) => {
          const type = findDocument(documents, e.title)?.type
          return (
            <button key={e.rank} className="item" onClick={() => openDocument(e.title)}>
              <span className="r">{e.rank}</span>
              <span>
                <span className="t"><b>{e.title}</b>
                  {type && <span className="tag">{dataset.type_labels[type] ?? type}</span>}
                  {e.note && <span className="tag num">{e.note}</span>}
                </span>
                <span className="x">{e.highlight ? <><mark>맞은 조각</mark> {e.highlight}</> : e.text}</span>
              </span>
            </button>
          )
        })}
      </div>
      <More hidden={items.length - FIRST} open={open} toggle={() => setOpen(!open)} />
    </section>
  )
}

function Candidates({ items }: { items: Candidate[] }) {
  const { openDocument, dataset } = useApp()
  const [open, setOpen] = useState(false)
  return (
    <section className="card">
      <div className="head"><h2>추천 후보</h2><small>관계로 계산한 점수 순서</small></div>
      <div className="ev">
        {items.slice(0, open ? undefined : FIRST).map((c, i) => (
          <button key={c.title} className="item" onClick={() => openDocument(c.title)}>
            <span className="r">{i + 1}</span>
            <span>
              <span className="t"><b>{c.title}</b><span className="tag num">{c.score.toFixed(3)}</span></span>
              <span className="x">{pathText(c.paths[0] ?? '', dataset.relation_labels)}</span>
            </span>
          </button>
        ))}
      </div>
      <More hidden={items.length - FIRST} open={open} toggle={() => setOpen(!open)} />
    </section>
  )
}

function Facts({ items }: { items: TripleEvidence[] }) {
  const { openDocument, dataset } = useApp()
  const [open, setOpen] = useState(false)
  return (
    <section className="card">
      <div className="head"><h2>따라간 관계</h2><small className="num">{items.length}개 · 오른쪽은 출처 문서</small></div>
      <div className={open ? 'facts open' : 'facts'}>
        {items.slice(0, open ? undefined : FIRST_FACTS).map((f, i) => (
          <div className="fact" key={i}>
            <b>{f.head}</b><em>{dataset.relation_labels[f.relation] ?? f.relation}</em><b>{f.tail}</b>
            {f.sources[0] && (
              <button className="tag src" style={{ marginLeft: 'auto' }} aria-label={`출처 ${f.sources[0]}`}
                onClick={() => openDocument(f.sources[0]!)}>{f.sources[0]}</button>
            )}
          </div>
        ))}
      </div>
      <More hidden={items.length - FIRST_FACTS} open={open} toggle={() => setOpen(!open)} />
    </section>
  )
}

function WebPages({ items }: { items: WebEvidence[] }) {
  return (
    <section className="card">
      <div className="head"><h2>웹에서 찾은 것</h2><small>자료 밖의 내용이에요</small></div>
      {items.map((w, i) => (
        <div className="web" key={i}>
          <b>“{w.query}”{w.searched_on && <span className="meta"> {w.searched_on}에 찾음</span>}</b>
          <p className="doc">{w.text}</p>
          <div className="srcs">
            {w.sources.length === 0 && <span className="meta">출처 주소를 받지 못했어요.</span>}
            {/* 서버가 http와 https만 보내지만, 링크로 만들기 전에 한 번 더 본다 */}
            {w.sources.filter((s) => /^https?:\/\//.test(s.url)).map((s) => (
              <a key={s.url} className="tag src" href={s.url} target="_blank" rel="noopener noreferrer">{s.title} ↗</a>
            ))}
          </div>
        </div>
      ))}
    </section>
  )
}

export function EvidenceView({ evidence, candidates }: { evidence: Evidence[]; candidates: Candidate[] }) {
  const chunks = evidence.filter((e) => e.kind === 'chunk')
  const facts = evidence.filter((e) => e.kind === 'triple')
  const web = evidence.filter((e) => e.kind === 'web')
  if (!evidence.length && !candidates.length) {
    return <section className="card empty"><p>찾은 근거가 없어요.</p></section>
  }
  return (
    <>
      {candidates.length > 0 && <Candidates items={candidates} />}
      {facts.length > 0 && <Facts items={facts} />}
      {chunks.length > 0 && <Chunks items={chunks} />}
      {web.length > 0 && <WebPages items={web} />}
    </>
  )
}

/** 근거로 쓴 문서 이름. 비교 화면처럼 자리가 좁은 곳에서 쓴다 */
export function SourceTags({ evidence }: { evidence: Evidence[] }) {
  const { openDocument } = useApp()
  const names = [...new Set(evidence.flatMap((e) => (e.kind === 'chunk' ? [e.title] : e.kind === 'triple' ? e.sources.slice(0, 1) : [])))]
  if (!names.length) return null
  return (
    <div className="srcs">
      {names.slice(0, 4).map((n) => <button key={n} className="tag src" onClick={() => openDocument(n)}>{n}</button>)}
      {names.length > 4 && <span className="meta">외 {names.length - 4}건</span>}
    </div>
  )
}
