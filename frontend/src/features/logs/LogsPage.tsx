/**
 * 무엇: 로그 목록 화면
 * 하는 일: 실행 기록을 거르고, 자세히 보고, 확인받은 뒤 지운다
 * 근거: docs/04-screens.md "로그 목록"
 * 이력: 2026-12-24 처음 만듦
 */
import { useCallback, useEffect, useState } from 'react'
import { api, messageOf } from '../../api/client'
import type { LogDetail, LogPage } from '../../api/types'
import { useApp } from '../../app/context'
import { logTime, seconds, versionName } from '../../app/format'
import { Dialog } from '../../components/Dialog'
import { EvidenceView, LimitNotice, Meta, STATUS, StepList, WebTag } from '../../components/Result'

export function LogsPage() {
  const { rags, dataset } = useApp()
  const [ragId, setRagId] = useState('')
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const [data, setData] = useState<LogPage | null>(null)
  const [error, setError] = useState('')
  const [picked, setPicked] = useState<Set<number>>(new Set())
  const [detail, setDetail] = useState<number | null>(null)
  const [deleting, setDeleting] = useState(false)
  const [version, setVersion] = useState(0)

  useEffect(() => {
    let alive = true
    api.logs({ dataset_id: dataset.id, rag_id: ragId, status, page }).then((d) => {
      if (!alive) return
      const last = Math.max(1, Math.ceil(d.total / d.page_size))
      if (page > last) setPage(last)   // 마지막 쪽을 다 지웠을 때
      else { setData(d); setError('') }
    }, (e) => { if (alive) setError(messageOf(e)) })
    return () => { alive = false }
  }, [dataset.id, ragId, status, page, version])

  const reset = () => { setPicked(new Set()); setPage(1) }
  const remove = async () => {
    try {
      await api.deleteLogs([...picked])
      setPicked(new Set())
    } catch (e) {
      setError(messageOf(e))
      return
    }
    setVersion((v) => v + 1)
  }
  const toggle = (id: number) => setPicked((s) => { const n = new Set(s); if (!n.delete(id)) n.add(id); return n })
  const move = (to: number) => { setPicked(new Set()); setPage(to) }
  const last = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1

  return (
    <>
      <div className="sub">
        <select aria-label="RAG" value={ragId} onChange={(e) => { setRagId(e.target.value); reset() }}>
          <option value="">모든 RAG</option>
          {rags.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
        </select>
        <select aria-label="상태" value={status} onChange={(e) => { setStatus(e.target.value); reset() }}>
          <option value="">모든 상태</option>
          {Object.entries(STATUS).map(([id, [label]]) => <option key={id} value={id}>{label}</option>)}
        </select>
        {data && <span className="num">{data.total.toLocaleString()}건</span>}
        <button className="btn sm" style={{ marginLeft: 'auto' }} disabled={!picked.size} onClick={() => setDeleting(true)}>
          {picked.size ? `${picked.size}건 삭제` : '삭제할 로그를 골라 주세요'}
        </button>
      </div>
      {error && <p className="err" role="alert">{error}</p>}
      <section className="card tw">
        {!data && !error && <div className="empty"><span className="wait">로그를 가져오는 중이에요</span></div>}
        {data?.total === 0 && (
          <div className="empty">
            {ragId || status ? <p>맞는 로그가 없어요. 조건을 바꿔 보세요.</p> : (
              <><p>아직 실행한 질문이 없어요.</p><a className="btn main" href="#rag">질문하러 가기</a></>
            )}
          </div>
        )}
        {data && data.total > 0 && (
          <table>
            <thead><tr><th /><th>시각</th><th>RAG</th><th className="w">질문</th><th>상태</th><th className="num hide">시간</th></tr></thead>
            <tbody>
              {data.items.map((l) => (
                <tr key={l.id} className={l.compare_id ? 'hit cmp' : 'hit'} onClick={() => setDetail(l.id)}>
                  <td onClick={(e) => e.stopPropagation()}>
                    <input type="checkbox" aria-label={`${l.id}번 고르기`} checked={picked.has(l.id)} onChange={() => toggle(l.id)} />
                  </td>
                  <td className="num" style={{ textAlign: 'left' }}>{logTime(l.created_at)}</td>
                  <td className="who">{rags.find((r) => r.id === l.rag_id)?.name ?? l.rag_id}{l.prompt_version && <span className="tag" style={{ marginLeft: 6 }}>{versionName(rags.find((r) => r.id === l.rag_id), l.prompt_version) || l.prompt_version}</span>}<WebTag count={l.web_searches} />{l.compare_id && <span className="tag ac" style={{ marginLeft: 6 }}>비교</span>}</td>
                  <td><button className="link">{l.question}</button></td>
                  <td><span className={`tag ${STATUS[l.status][1]}`}>{STATUS[l.status][0]}</span></td>
                  <td className="num hide">{seconds(l.elapsed_ms)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
      {last > 1 && (
        <div className="pager">
          <button className="btn sm" disabled={page <= 1} onClick={() => move(page - 1)}>이전</button>
          <span className="num">{page} / {last}</span>
          <button className="btn sm" disabled={page >= last} onClick={() => move(page + 1)}>다음</button>
        </div>
      )}
      {detail !== null && <LogDialog id={detail} onClose={() => setDetail(null)} />}
      {deleting && (
        <Dialog title={`로그 ${picked.size}건을 지울까요?`} onClose={() => setDeleting(false)} confirm={{ label: '삭제', danger: true, run: remove }}>
          <p>지운 로그는 되돌릴 수 없어요.</p>
        </Dialog>
      )}
    </>
  )
}

function LogDialog({ id, onClose }: { id: number; onClose: () => void }) {
  const { rags } = useApp()
  const [log, setLog] = useState<LogDetail | null>(null)
  const [error, setError] = useState('')
  const load = useCallback(() => {
    let alive = true
    api.log(id).then((d) => { if (alive) setLog(d) }, (e) => { if (alive) setError(messageOf(e)) })
    return () => { alive = false }
  }, [id])
  useEffect(load, [load])
  return (
    <Dialog title={`${id}번 로그`} wide onClose={onClose}>
      {error && <p className="err" role="alert">{error}</p>}
      {!log && !error && <p className="wait">로그를 가져오는 중이에요</p>}
      {log && (
        <>
          <div className="sub">
            <span className={`tag ${STATUS[log.status][1]}`}>{STATUS[log.status][0]}</span>
            <span>{rags.find((r) => r.id === log.rag_id)?.name ?? log.rag_id}</span>
            {log.prompt_version && <span className="tag">지시문 {versionName(rags.find((r) => r.id === log.rag_id), log.prompt_version) || log.prompt_version}</span>}
            <WebTag count={log.web_searches} />
            <span className="num">{logTime(log.created_at)}</span>
            <Meta ms={log.elapsed_ms} calls={log.llm_calls} input={log.input_tokens} output={log.output_tokens} />
          </div>
          <b>{log.question}</b>
          {log.status === 'error' ? <p className="err">{log.error_message ?? '실패한 이유를 알 수 없어요.'}</p>
            : <div className="answer">{log.answer}</div>}
          {log.status === 'no_evidence' && <p className="meta">질문에 필요한 근거를 찾지 못해 LLM을 부르지 않았어요. 오류가 아니에요.</p>}
          {log.limit_reached && <LimitNotice />}
          {log.steps.length > 0 && <StepList steps={log.steps} />}
          {log.status !== 'error' && <EvidenceView evidence={log.evidence} candidates={log.candidates} />}
          <p className="meta">저장된 기록이라 다시 봐도 비용이 들지 않아요.</p>
        </>
      )}
    </Dialog>
  )
}
