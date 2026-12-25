/**
 * 무엇: 화면의 틀
 * 하는 일: 처음에 필요한 자료를 받고, 주소 끝(#)에 따라 화면을 바꾼다. 화면을 옮겨도 결과는 남는다
 * 근거: docs/04-screens.md "화면 지도"
 * 이력: 2026-12-24 처음 만듦
 */
import { useCallback, useEffect, useMemo, useState, type CSSProperties } from 'react'
import { api, messageOf } from '../api/client'
import { AskPage, type AskState } from '../features/ask/AskPage'
import { ComparePage, type CompareState } from '../features/compare/ComparePage'
import { DocumentDialog } from '../features/documents/DocumentDialog'
import { DocumentsPage } from '../features/documents/DocumentsPage'
import { LogsPage } from '../features/logs/LogsPage'
import { AppContext, type AppData } from './context'
import { variantKey } from './format'

const PAGES = [['rag', 'RAG 하나씩'], ['compare', '비교'], ['data', '데이터'], ['logs', '로그']] as const
type Loaded = Omit<AppData, 'refreshStatus' | 'openDocument'>

function useHash() {
  const [hash, setHash] = useState(window.location.hash)
  useEffect(() => {
    const on = () => setHash(window.location.hash)
    window.addEventListener('hashchange', on)
    return () => window.removeEventListener('hashchange', on)
  }, [])
  const [page = '', sub = ''] = hash.slice(1).split('/')
  return { page: PAGES.find(([id]) => id === page)?.[0] ?? 'rag', sub }
}

function useTheme() {
  const [theme, setTheme] = useState(() => (localStorage.getItem('theme') === 'light' ? 'light' : 'dark'))
  useEffect(() => {
    document.documentElement.dataset.theme = theme
    localStorage.setItem('theme', theme)
  }, [theme])
  return [theme, () => setTheme(theme === 'light' ? 'dark' : 'light')] as const
}

export function App() {
  const { page, sub } = useHash()
  const [theme, flipTheme] = useTheme()
  const [data, setData] = useState<Loaded | null>(null)
  const [error, setError] = useState('')
  const [question, setQuestion] = useState('')
  const [answers, setAnswers] = useState<Record<string, AskState>>({})
  const [picks, setPicks] = useState<Set<string>>(new Set(['naive', 'graph']))
  const [web, setWeb] = useState(false)
  const [versions, setVersions] = useState<Record<string, string>>({})
  const [compare, setCompare] = useState<CompareState | null>(null)
  const [docTitle, setDocTitle] = useState<string | null>(null)
  const [lastRag, setLastRag] = useState('')

  const load = useCallback(async () => {
    setError('')
    try {
      const [datasets, rags, samples, documents, status] = await Promise.all(
        [api.datasets(), api.rags(), api.samples(), api.documents(), api.status()])
      if (!datasets[0] || !rags[0]) throw new Error('자료가 비어 있음')
      setData({ dataset: datasets[0], rags, samples, documents, status })
    } catch (e) {
      setError(messageOf(e))
    }
  }, [])
  useEffect(() => { void load() }, [load])

  const refreshStatus = useCallback(async () => {
    const status = await api.status()
    setData((d) => d && { ...d, status })
  }, [])
  const setAnswer = useCallback((id: string, state: AskState) => setAnswers((a) => ({ ...a, [id]: state })), [])
  const context = useMemo<AppData | null>(() => data && { ...data, refreshStatus, openDocument: setDocTitle }, [data, refreshStatus])

  const rag = data && (data.rags.find((r) => r.id === sub) ?? data.rags.find((r) => r.id === lastRag) ?? data.rags[0]!)
  const version = rag ? versions[rag.id] ?? rag.default_version : null
  useEffect(() => { if (page === 'rag' && rag) setLastRag(rag.id) }, [page, rag])

  const light = !data ? ['연결 전', '--tx3'] : !data.status.api_key_ready ? ['API 키 없음', '--bad']
    : data.status.vectors.every((v) => v.ready) ? ['준비됨', '--ok']
      : [data.status.vectors.some((v) => v.ready) ? '색인 일부 없음' : '색인 없음', '--warn']
  return (
    <>
      <header>
        <div className="logo">rag<i>·</i>playground</div>
        <nav aria-label="화면">
          {PAGES.map(([id, label]) => (
            <a key={id} href={`#${id}`} aria-current={page === id ? 'page' : undefined}>{label}</a>
          ))}
        </nav>
        <div className="right">
          {data && <span className="ds">자료: {data.dataset.name} {data.dataset.document_count}건</span>}
          <span className="dot" style={{ '--c': `var(${light[1]})` } as CSSProperties}>{light[0]}</span>
          <button className="btn sm" onClick={flipTheme}>{theme === 'light' ? '어둡게' : '밝게'}</button>
        </div>
      </header>
      {data && page === 'rag' && (
        <div className="tabs">
          {[...new Set(data.rags.map((r) => r.group))].map((g) => (
            <div key={g} className="grp">
              <span>{g}</span>
              {data.rags.filter((r) => r.group === g).map((r) => (
                <a key={r.id} className="tab" href={`#rag/${r.id}`} aria-current={r.id === rag?.id ? 'true' : undefined}>{r.name}</a>
              ))}
            </div>
          ))}
        </div>
      )}
      <main>
        {!context && (
          <section className="card empty">
            {error ? <><p className="err" role="alert">{error} 서버를 켰는지 확인해 주세요.</p><button className="btn main" onClick={load}>다시 연결</button></>
              : <span className="wait">자료를 가져오는 중이에요</span>}
          </section>
        )}
        {context && (
          <AppContext.Provider value={context}>
            {context.status.findings.length > 0 && (
              <p className="banner" role="alert">
                문서에서 숨은 지시문으로 보이는 글 {context.status.findings.length}건을 찾았어요: {[...new Set(context.status.findings.map((f) => f.source))].slice(0, 3).join(', ')}
              </p>
            )}
            {page === 'rag' && rag && <AskPage rag={rag} question={question} setQuestion={setQuestion} state={answers[variantKey(rag.id, version)] ?? { busy: false }}
              setState={setAnswer} version={version} setVersion={(v) => setVersions((s) => ({ ...s, [rag.id]: v }))} web={web} setWeb={setWeb} />}
            {page === 'compare' && <ComparePage question={question} setQuestion={setQuestion} picks={picks} setPicks={setPicks} state={compare} setState={setCompare} web={web} setWeb={setWeb} />}
            {page === 'data' && <DocumentsPage />}
            {page === 'logs' && <LogsPage />}
            {docTitle !== null && <DocumentDialog key={docTitle} title={docTitle} onClose={() => setDocTitle(null)} />}
          </AppContext.Provider>
        )}
      </main>
    </>
  )
}
