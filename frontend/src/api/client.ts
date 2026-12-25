/**
 * 무엇: 서버를 부르는 유일한 곳
 * 하는 일: 요청을 보내고, 실패를 화면에 보여 줄 수 있는 ApiError로 바꾼다
 * 근거: docs/06-api.md
 * 이력: 2026-12-24 처음 만듦
 */
import type { AskResult, Dataset, DocumentDetail, DocumentRow, LogDetail, LogPage, Rag, Sample, ServerStatus } from './types'

export class ApiError extends Error {
  constructor(readonly code: string, message: string, readonly logId: number | null = null) {
    super(message)
  }
}

async function call<T>(path: string, body?: unknown): Promise<T> {
  let res: Response
  try {
    res = await fetch(`/api${path}`, body === undefined ? undefined : {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
    })
  } catch {
    throw new ApiError('offline', '서버에 연결하지 못했어요.')
  }
  const data: unknown = await res.json().catch(() => null)
  if (res.ok && data !== null) return data as T
  const e = (data ?? {}) as { code?: string; message?: string; log_id?: number | null }
  // 서버가 꺼져 있으면 개발용 화면 서버가 내용 없는 5xx를 준다
  if (!e.code) throw new ApiError('offline', '서버에 연결하지 못했어요.')
  throw new ApiError(e.code, e.message ?? '문제가 생겼어요.', e.log_id ?? null)
}

const query = (values: Record<string, string | number | undefined>) => {
  const used = Object.entries(values).filter(([, v]) => v !== undefined && v !== '')
  return used.length ? `?${new URLSearchParams(used.map(([k, v]) => [k, String(v)]))}` : ''
}

export const api = {
  datasets: () => call<Dataset[]>('/datasets'),
  // ds는 자료의 이름이다. 빠뜨리면 다른 자료를 부르게 되므로 늘 첫 값으로 받는다
  status: (ds: string) => call<ServerStatus>(`/status${query({ dataset_id: ds })}`),
  rags: (ds: string) => call<Rag[]>(`/rags${query({ dataset_id: ds })}`),
  samples: (ds: string) => call<Sample[]>(`/samples${query({ dataset_id: ds })}`),
  documents: (ds: string) => call<DocumentRow[]>(`/documents${query({ dataset_id: ds })}`),
  document: (ds: string, id: number) => call<DocumentDetail>(`/documents/${id}${query({ dataset_id: ds })}`),
  ask: (ds: string, ragId: string, question: string, o: { version?: string | null; compareId?: string | null; web?: boolean } = {}) =>
    call<AskResult>('/ask', { dataset_id: ds, rag_id: ragId, question, prompt_version: o.version ?? null, compare_id: o.compareId ?? null, web: o.web ?? false }),
  buildIndex: (ds: string, names: string[]) => call<{ created: string[] }>('/index', { dataset_id: ds, names }),
  logs: (f: { dataset_id: string; rag_id?: string; status?: string; page: number }) => call<LogPage>(`/logs${query(f)}`),
  log: (id: number) => call<LogDetail>(`/logs/${id}`),
  deleteLogs: (ids: number[]) => call<{ deleted: number }>('/logs/delete', { ids }),
}

export const messageOf = (e: unknown) => (e instanceof ApiError ? e.message : '화면에서 문제가 생겼어요.')
