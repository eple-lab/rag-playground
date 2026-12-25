/**
 * 무엇: 화면 테스트
 * 하는 일: 서버를 흉내 내고 실제로 누르듯이 확인한다
 * 근거: docs/08-test-plan.md T-13~T-16
 * 이력: 2026-12-24 처음 만듦
 */
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { StrictMode } from 'react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { App } from './App'

const VERSIONS = [{ id: 'v1', name: '1판 기존', note: '처음', texts: { decide: '첫 줄\n옛 줄' }, based_on: null }, { id: 'v2', name: '2판 다듬음', note: '짧게 하려고', texts: { decide: '첫 줄\n새 줄' }, based_on: 'v1' }]
const RAGS = [['naive', 'Naive', '기준', 1, 1, true], ['hybrid', '하이브리드', '검색 품질', 1, 1, true], ['new_one', '새 방식', '새 묶음', 2, 6, false],
  ['graph', 'GraphRAG', '관계', 0, 1, false], ['fifth', '다섯째', '관계', 1, 1, false]].map(
  ([id, name, group, min_llm_calls, max_llm_calls, needs_vectors]) => ({ id, name, group, min_llm_calls, max_llm_calls, needs_vectors: needs_vectors ? ['chunk'] : [], summary: `${name} 설명`, prompt_versions: id === 'new_one' ? VERSIONS : [], default_version: id === 'new_one' ? 'v1' : null, max_web_searches: id === 'new_one' ? 2 : 0 }))
const DOCS = [{ id: 1, title: '기생충 (영화)', type: 'Film', chars: 1200, intro: '첫 부분' }, { id: 2, title: '송강호', type: 'Person', chars: 900, intro: '배우' }]
const EVIL = '<img src=x onerror="window.hacked=1"><script>window.hacked=1</script>'

type Handler = (body: any) => { status?: number; body: unknown } | Promise<{ status?: number; body: unknown }>
const vectors = (ready: boolean) => [{ name: 'chunk', label: '청크', count: 700, ready, to_send: ready ? 0 : 12 }, { name: 'child', label: '작은 조각', count: 2000, ready: true, to_send: 0 }]
let calls: { path: string; body: any; url: string }[]
let status: Record<string, unknown>
let webAllowed = true
let handlers: Record<string, Handler>

const answer = (rag_id: string, question: string, text = `${rag_id}의 답`) => ({
  log_id: 7, rag_id, question, status: 'ok', answer: text, elapsed_ms: 1234, llm_calls: 1, tokens: { input: 10, output: 5 }, candidates: [], web_searches: 0, findings: [],
  evidence: [1, 2, 3, 4].map((rank) => ({ kind: 'chunk', title: '송강호', text: `근거 ${rank}`, rank, note: '유사도 0.50' })),
  steps: [{ name: 'x', title: '뜻으로 찾기', detail: '6개' }],
})
const asks = () => calls.filter((c) => c.path === '/ask')

beforeEach(() => {
  calls = []
  webAllowed = true
  status = { api_key_ready: true, index_building: false, findings: [], skipped: [], vectors: vectors(true) }
  handlers = {
    '/datasets': () => ({ body: [{ id: 'movies', name: '한국 영화', document_count: 80, source_note: '출처: 영화 자료', placeholder: '영화에 대해 물어보세요', type_labels: { Film: '영화', Person: '인물' }, relation_labels: { ACTED_IN: '출연' }, prompt_labels: { decide: '도구 고르기' }, web_allowed: webAllowed }] }),
    '/rags': () => ({ body: RAGS }),
    '/samples': () => ({ body: [{ id: 's1', kind: '단순', text: '예시 질문이에요?' }] }),
    '/documents': () => ({ body: DOCS }),
    '/documents/1': () => ({ body: { ...DOCS[0], text: `원문 ${EVIL}` } }),
    '/status': () => ({ body: status }),
    '/ask': (b) => ({ body: answer(b.rag_id, b.question) }),
    '/index': () => { status = { ...status, vectors: vectors(true) }; return { body: { created: ['chunk'] } } },
    '/logs': () => ({ body: { total: 0, page: 1, page_size: 20, items: [] } }),
  }
  vi.stubGlobal('fetch', async (url: string, init?: RequestInit) => {
    const path = url.replace('/api', '').split('?')[0]!
    const body = init?.body ? JSON.parse(String(init.body)) : undefined
    calls.push({ path, body, url })
    const r = await handlers[path]!(body)
    return new Response(JSON.stringify(r.body), { status: r.status ?? 200 })
  })
})

async function open(hash = '') {
  window.location.hash = hash
  const user = userEvent.setup()
  render(<StrictMode><App /></StrictMode>)
  await screen.findByText(/^(준비됨|색인 (일부 )?없음|API 키 없음)$/)
  calls = []
  return user
}
const type = (user: ReturnType<typeof userEvent.setup>, text: string) => user.type(screen.getByLabelText('질문'), text)
const button = (name: string | RegExp) => screen.getByRole('button', { name })

describe('비교', () => {
  it('T-13 하나가 실패해도 나머지 답은 나오고, 먼저 끝난 것부터 보인다', async () => {
    let finish = () => {}
    handlers['/ask'] = (b) => {
      if (b.rag_id === 'hybrid') return { status: 502, body: { code: 'llm_failed', message: 'OpenAI 호출에 실패했어요.', log_id: 9 } }
      if (b.rag_id === 'graph') return new Promise((r) => { finish = () => r({ body: answer('graph', b.question) }) })
      return { body: answer(b.rag_id, b.question) }
    }
    const user = await open('compare')
    await type(user, '질문')
    await user.click(screen.getByLabelText('하이브리드'))
    await user.click(button('비교하기'))
    await user.click(button('비교 실행'))
    expect(await screen.findByText('naive의 답')).toBeTruthy()
    expect(screen.getByText(/OpenAI 호출에 실패했어요. 로그 9번/)).toBeTruthy()
    expect(within(screen.getByRole('region', { name: 'GraphRAG' })).getByText('찾는 중')).toBeTruthy()
    expect((button('찾는 중…') as HTMLButtonElement).disabled).toBe(true)
    finish()
    expect(await screen.findByText('graph의 답')).toBeTruthy()
    const ids = asks().map((c) => c.body.compare_id)
    expect(ids).toHaveLength(3)
    expect(new Set(ids).size).toBe(1)
    expect(ids[0]).toMatch(/^[0-9a-f-]{36}$/)
  })

  it('T-14 확인 팝업에서 취소하면 보내지 않고, 호출 수를 더해서 보여 준다', async () => {
    const user = await open('compare')
    await type(user, '질문')
    await user.click(screen.getByLabelText('전체 선택'))
    await user.click(button('비교하기'))
    const dialog = screen.getByRole('dialog')
    expect(within(dialog).getByText('5~10번')).toBeTruthy()
    expect(document.activeElement).toBe(within(dialog).getByRole('button', { name: '취소' }))
    await user.click(within(dialog).getByRole('button', { name: '취소' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(asks()).toHaveLength(0)
  })

  it('2개보다 적게 고르면 막고 이유를 보여 준다', async () => {
    const user = await open('compare')
    await user.click(screen.getByLabelText('Naive'))
    expect((button('비교하기') as HTMLButtonElement).disabled).toBe(true)
    expect(screen.getByText('2개 이상 골라 주세요')).toBeTruthy()
  })

  it('5개부터는 표로 보여 주고 펼칠 수 있다', async () => {
    const user = await open('compare')
    await type(user, '질문')
    await user.click(screen.getByLabelText('전체 선택'))
    await user.click(button('비교하기'))
    await user.click(button('비교 실행'))
    await screen.findByText('fifth의 답')
    expect(screen.getAllByText('끝남')).toHaveLength(5)
    await user.click(button(/▸ Naive/))
    expect(screen.getAllByText('naive의 답')).toHaveLength(2)
  })
})

describe('RAG 하나씩', () => {
  it('T-15 연달아 눌러도 한 번만 보낸다', async () => {
    let finish = () => {}
    handlers['/ask'] = (b) => new Promise((r) => { finish = () => r({ body: answer(b.rag_id, b.question) }) })
    const user = await open()
    await type(user, '질문')
    const run = button('질문하기')
    // 화면이 다시 그려지기 전에 이어서 누른 것을 흉내 낸다
    const { act } = await import('@testing-library/react')
    act(() => { run.click(); run.click(); run.click() })
    await type(user, '{Enter}')
    expect(asks()).toHaveLength(1)
    // 다른 화면에 다녀와도 다시 보낼 수 없다
    await user.click(screen.getByRole('link', { name: '데이터' }))
    await user.click(await screen.findByRole('link', { name: 'RAG 하나씩' }))
    expect((await screen.findByRole('button', { name: '찾는 중…' }) as HTMLButtonElement).disabled).toBe(true)
    finish()
    expect(await screen.findByText('naive의 답')).toBeTruthy()
    expect(asks()).toHaveLength(1)
  })

  it('T-16 답변과 원문의 태그는 글자로만 보인다', async () => {
    handlers['/ask'] = (b) => ({ body: { ...answer(b.rag_id, b.question, EVIL), evidence: [{ kind: 'chunk', title: '기생충 (영화)', text: EVIL, rank: 1, note: '' }] } })
    const user = await open()
    await type(user, '질문')
    await user.click(button('질문하기'))
    await user.click(await screen.findByRole('button', { name: /기생충 \(영화\)/ }))
    expect(await screen.findByText(`원문 ${EVIL}`)).toBeTruthy()
    expect(document.querySelector('main img, main script')).toBeNull()
    expect((window as any).hacked).toBeUndefined()
  })

  it('횟수 상한에 걸린 답은 그렇다고 알린다', async () => {
    handlers['/ask'] = (b) => ({ body: { ...answer(b.rag_id, b.question), limit_reached: b.question === '어려운 질문' } })
    const user = await open()
    await type(user, '쉬운 질문')
    await user.click(button('질문하기'))
    await screen.findByText('naive의 답')
    expect(screen.queryByText(/정해 둔 횟수/)).toBeNull()
    await user.clear(screen.getByLabelText('질문'))
    await type(user, '어려운 질문')
    await user.click(button('질문하기'))
    expect(await screen.findByText(/정해 둔 횟수/)).toBeTruthy()
  })

  it('빈 질문과 긴 질문은 보내지 않는다', async () => {
    const user = await open()
    await user.click(button('질문하기'))
    expect(screen.getByText('질문을 써 주세요.')).toBeTruthy()
    await user.click(screen.getByLabelText('질문'))
    await user.paste('가'.repeat(501))
    await user.click(button('질문하기'))
    expect(screen.getByText(/지금 501자예요/)).toBeTruthy()
    expect(asks()).toHaveLength(0)
  })

  it('색인이 없으면 막고, 확인받은 뒤에만 만든다', async () => {
    status = { ...status, vectors: vectors(false) }
    const user = await open()
    expect((button('질문하기') as HTMLButtonElement).disabled).toBe(true)
    await user.click(button('색인 만들기'))
    expect(calls.filter((c) => c.path === '/index')).toHaveLength(0)
    expect(screen.getByRole('dialog').textContent).toContain('새로 보낼 것은 12개')
    await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: '색인 만들기' }))
    await waitFor(() => expect((button('질문하기') as HTMLButtonElement).disabled).toBe(false))
    expect(calls.filter((c) => c.path === '/index').map((c) => c.body)).toEqual([{ dataset_id: 'movies', names: ['chunk'] }])
  })

  it('키가 없으면 모든 실행을 막는다', async () => {
    status = { ...status, api_key_ready: false, vectors: vectors(false) }
    await open('rag/graph')
    expect((button('질문하기') as HTMLButtonElement).disabled).toBe(true)
    expect(screen.getByText('API 키가 없어요')).toBeTruthy()
    expect(screen.queryByRole('button', { name: '색인 만들기' })).toBeNull()
  })

  it('모르는 RAG도 서버가 준 이름으로 탭과 결과가 나온다 (R-12)', async () => {
    const user = await open()
    await user.click(screen.getByRole('link', { name: '새 방식' }))
    await screen.findByText('새 방식 설명')
    await type(user, '질문')
    await user.click(button('질문하기'))
    expect(await screen.findByText('new_one의 답')).toBeTruthy()
    expect(screen.getByText('뜻으로 찾기')).toBeTruthy()
    await user.click(button(/1개 더 보기/))
    expect(screen.getByText('근거 4')).toBeTruthy()
  })
})

describe('지시문의 판', () => {
  it('고른 판으로 묻고, 판마다 결과를 따로 둔다', async () => {
    handlers['/ask'] = (b) => ({ body: answer(b.rag_id, b.question, `${b.prompt_version}의 답`) })
    const user = await open('rag/new_one')
    await type(user, '질문')
    await user.click(button('질문하기'))
    await screen.findByText('v1의 답')
    await user.click(button('2판 다듬음'))
    expect(screen.queryByText('v1의 답')).toBeNull()
    await user.click(button('질문하기'))
    await screen.findByText('v2의 답')
    await user.click(button('1판 기존 (기본)'))
    expect(screen.getByText('v1의 답')).toBeTruthy()
    expect(asks().map((c) => c.body.prompt_version)).toEqual(['v1', 'v2'])
  })

  it('지시문 전문과 새로 생긴 줄을 보여 준다', async () => {
    const user = await open('rag/new_one')
    await user.click(button('2판 다듬음'))
    await user.click(button('지시문 보기'))
    const dialog = screen.getByRole('dialog')
    expect(within(dialog).getByText('바꾼 이유: 짧게 하려고')).toBeTruthy()
    expect(within(dialog).getByText('새 줄').className).toBe('new')
    expect(within(dialog).getByText('첫 줄').className).toBe('')
  })

  it('판이 하나뿐인 RAG에는 고르기가 없다', async () => {
    const user = await open('rag/naive')
    expect(screen.queryByText('지시문 보기')).toBeNull()
    await type(user, '질문')
    await user.click(button('질문하기'))
    await screen.findByText('naive의 답')
    expect(asks()[0]!.body.prompt_version).toBeNull()
  })

  it('같은 RAG의 두 판을 나란히 비교한다', async () => {
    handlers['/ask'] = (b) => ({ body: answer(b.rag_id, b.question, `${b.prompt_version}의 답`) })
    const user = await open('compare')
    await type(user, '질문')
    for (const name of ['Naive', 'GraphRAG', '새 방식 · 1판 기존', '새 방식 · 2판 다듬음']) await user.click(screen.getByLabelText(name))
    await user.click(button('비교하기'))
    expect(within(screen.getByRole('dialog')).getByText('4~12번')).toBeTruthy()
    await user.click(button('비교 실행'))
    expect(within(await screen.findByRole('region', { name: '새 방식 · 1판 기존' })).getByText('v1의 답')).toBeTruthy()
    expect(within(screen.getByRole('region', { name: '새 방식 · 2판 다듬음' })).getByText('v2의 답')).toBeTruthy()
    // 전체 선택은 RAG마다 기본 판 하나씩이라 5개다
    await user.click(screen.getByLabelText('전체 선택'))
    expect(screen.getAllByRole('checkbox').filter((c) => (c as HTMLInputElement).checked)).toHaveLength(1 + 6)
  })
})

describe('웹 검색 스위치', () => {
  const found = (b: any) => ({ body: { ...answer(b.rag_id, b.question), web_searches: b.web ? 1 : 0,
    evidence: b.web ? [{ kind: 'web', query: '검색어', text: EVIL, sources: [{ title: '신문', url: 'https://a.example' }, { title: '나쁜 링크', url: 'javascript:alert(1)' }] }] : [] } })

  it('처음에는 꺼져 있고, 켠 뒤에만 웹을 쓴다', async () => {
    handlers['/ask'] = found
    const user = await open('rag/new_one')
    const box = screen.getByRole('switch', { name: '웹 검색' }) as HTMLInputElement
    expect(box.checked).toBe(false)
    expect(screen.getByText('예상 LLM 호출 2~6번')).toBeTruthy()
    await type(user, '질문')
    await user.click(button('질문하기'))
    await screen.findByText('new_one의 답')
    expect(screen.queryByText('웹 1번 사용')).toBeNull()
    await user.click(box)
    expect(screen.getByText('예상 LLM 호출 2~8번')).toBeTruthy()
    await user.click(button('질문하기'))
    expect(await screen.findByText('웹 1번 사용')).toBeTruthy()
    expect(asks().map((c) => c.body.web)).toEqual([false, true])
    expect(screen.getByText(EVIL)).toBeTruthy()
    expect(screen.getByRole('link', { name: '신문 ↗' }).getAttribute('rel')).toBe('noopener noreferrer')
    expect(screen.queryByText(/나쁜 링크/)).toBeNull()
  })

  it('비교에서는 웹을 쓸 수 있는 RAG에만 켜진다', async () => {
    const user = await open('compare')
    await type(user, '질문')
    expect(screen.queryByRole('switch')).toBeNull()
    await user.click(screen.getByLabelText('새 방식 · 1판 기존'))
    await user.click(screen.getByRole('switch', { name: '웹 검색' }))
    await user.click(button('비교하기'))
    expect(screen.getByRole('dialog').textContent).toContain('3~10번 불러요. 이 가운데 웹 검색이 최대 2번')
    await user.click(button('비교 실행'))
    await screen.findByText('new_one의 답')
    expect(Object.fromEntries(asks().map((c) => [c.body.rag_id, c.body.web]))).toEqual({ naive: false, graph: false, new_one: true })
  })

  it('허용하지 않은 자료에는 스위치가 없다', async () => {
    webAllowed = false
    const user = await open('rag/new_one')
    expect(screen.queryByRole('switch')).toBeNull()
    await type(user, '질문')
    await user.click(button('질문하기'))
    await screen.findByText('new_one의 답')
    expect(asks()[0]!.body.web).toBe(false)
  })
})

describe('자료 고르기', () => {
  const two = () => ({ body: ['movies', 'docs'].map((id) => ({ id, name: id === 'docs' ? '프로젝트 문서' : '한국 영화', document_count: id === 'docs' ? 34 : 80,
    source_note: `출처: ${id}`, placeholder: `${id}에 대해 물어보세요`, type_labels: {}, relation_labels: {}, prompt_labels: {}, web_allowed: false })) })

  it('자료를 바꾸면 모든 요청이 그 자료로 가고, 앞의 답은 남지 않는다', async () => {
    handlers['/datasets'] = two
    const user = await open()
    await type(user, '영화 질문')
    await user.click(button('질문하기'))
    await screen.findByText('naive의 답')
    await user.selectOptions(screen.getByLabelText('자료'), 'docs')
    const box = await screen.findByPlaceholderText('docs에 대해 물어보세요') as HTMLTextAreaElement
    expect(box.value).toBe('')
    expect(screen.queryByText('naive의 답')).toBeNull()
    calls = []
    await type(user, '문서 질문')
    await user.click(button('질문하기'))
    await screen.findByText('naive의 답')
    await user.click(screen.getByRole('link', { name: '로그' }))
    await waitFor(() => expect(calls.some((c) => c.path === '/logs')).toBe(true))
    expect(calls.map((c) => c.body?.dataset_id ?? new URL(c.url, 'http://x').searchParams.get('dataset_id'))).toEqual(calls.map(() => 'docs'))
  })

  it('앞 자료의 늦은 답이 새 자료에 나타나지 않는다', async () => {
    handlers['/datasets'] = two
    let finish = () => {}
    handlers['/ask'] = (b) => new Promise((r) => { finish = () => r({ body: answer(b.rag_id, b.question) }) })
    const user = await open()
    await type(user, '영화 질문')
    await user.click(button('질문하기'))
    await user.selectOptions(screen.getByLabelText('자료'), 'docs')
    await screen.findByPlaceholderText('docs에 대해 물어보세요')
    finish()
    await new Promise((r) => setTimeout(r, 30))
    expect(screen.queryByText('naive의 답')).toBeNull()
  })

  it('관계 그래프가 없는 자료에서도 비교가 2개로 시작하고, 뺀 문서를 알린다', async () => {
    handlers['/datasets'] = two
    handlers['/rags'] = () => ({ body: RAGS.filter((r) => r.id !== 'graph') })
    status = { ...status, skipped: [{ file: 'docs/key.md', kinds: ['키'] }] }
    await open('compare')
    expect(screen.getAllByRole('checkbox').filter((c) => (c as HTMLInputElement).checked)).toHaveLength(2)
    expect(screen.getByText(/문서 1건을 뺐어요: docs\/key.md \(키\)/)).toBeTruthy()
  })
})

describe('목록', () => {
  it('문서를 종류와 제목으로 찾는다', async () => {
    const user = await open('data')
    await user.click(button('인물 1'))
    expect(screen.queryByText('기생충 (영화)')).toBeNull()
    await user.type(screen.getByLabelText('제목으로 찾기'), '없는 제목')
    expect(screen.getByText(/맞는 문서가 없어요/)).toBeTruthy()
  })

  it('로그는 확인받은 뒤에만 지운다', async () => {
    let rows = [3, 2, 1].map((id) => ({ id, created_at: '2026-12-24T15:30:00+00:00', compare_id: null, rag_id: 'naive', question: `질문 ${id}`, status: 'ok', elapsed_ms: 100 }))
    handlers['/logs'] = () => ({ body: { total: rows.length, page: 1, page_size: 20, items: rows } })
    handlers['/logs/delete'] = (b) => { rows = rows.filter((r) => !b.ids.includes(r.id)); return { body: { deleted: b.ids.length } } }
    const user = await open('logs')
    expect((await screen.findAllByText(/12\. 25\. 00:30/))).toHaveLength(3)
    await user.click(screen.getByLabelText('2번 고르기'))
    await user.click(button('1건 삭제'))
    await user.click(button('취소'))
    expect(calls.some((c) => c.path === '/logs/delete')).toBe(false)
    await user.click(button('1건 삭제'))
    await user.click(button('삭제'))
    await waitFor(() => expect(screen.queryByText('질문 2')).toBeNull())
    expect(calls.find((c) => c.path === '/logs/delete')?.body).toEqual({ ids: [2] })
  })

  it('서버가 꺼져 있으면 알리고 다시 연결할 수 있다', async () => {
    const real = globalThis.fetch
    vi.stubGlobal('fetch', async () => { throw new TypeError('failed') })
    const user = userEvent.setup()
    render(<App />)
    expect(await screen.findByText(/서버에 연결하지 못했어요/)).toBeTruthy()
    vi.stubGlobal('fetch', real)
    await user.click(button('다시 연결'))
    expect(await screen.findByLabelText('질문')).toBeTruthy()
  })
})
