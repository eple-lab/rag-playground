/**
 * 무엇: 서버가 주고받는 자료의 모양
 * 근거: docs/06-api.md
 * 이력: 2026-12-24 처음 만듦
 */
export type AskStatus = 'ok' | 'no_evidence' | 'error'

/** 지시문의 한 판. texts는 역할마다의 지시문이다 */
export interface PromptVersion { id: string; name: string; note: string; texts: Record<string, string>; based_on: string | null }

export interface Rag {
  id: string
  name: string
  group: string
  summary: string
  min_llm_calls: number
  max_llm_calls: number
  needs_vectors: string[]
  prompt_versions: PromptVersion[]
  default_version: string | null
  max_web_searches: number
}

export interface Dataset {
  id: string
  name: string
  document_count: number
  source_note: string
  placeholder: string
  type_labels: Record<string, string>
  relation_labels: Record<string, string>
  prompt_labels: Record<string, string>
  /** 이 자료에서 웹 검색을 켤 수 있는지 */
  web_allowed: boolean
}

/** 임베딩해 둔 글 묶음. chunk는 청크, child는 작은 조각이다 */
export interface VectorSet { name: string; label: string; count: number; ready: boolean; /** 새로 OpenAI로 보낼 글의 수. 나머지는 전에 만든 것을 다시 쓴다 */ to_send: number }

export interface Finding { source: string; kind: string; snippet: string }

export interface ServerStatus {
  api_key_ready: boolean
  index_building: boolean
  vectors: VectorSet[]
  findings: Finding[]
  /** 개인정보로 보이는 것이 있어 뺀 파일 */
  skipped: { file: string; kinds: string[] }[]
}

export interface Sample { id: string; kind: string; text: string }
export interface DocumentRow { id: number; title: string; type: string; chars: number; intro: string }
export interface DocumentDetail extends Omit<DocumentRow, 'intro'> { text: string }

export interface ChunkEvidence { kind: 'chunk'; title: string; text: string; rank: number; note: string; highlight: string }
export interface TripleEvidence { kind: 'triple'; head: string; relation: string; tail: string; sources: string[] }
export interface WebEvidence { kind: 'web'; query: string; text: string; sources: { title: string; url: string }[]; searched_on?: string }
export type Evidence = ChunkEvidence | TripleEvidence | WebEvidence
export interface Candidate { title: string; score: number; paths: string[] }
export interface Step { name: string; title: string; detail: string }

export interface AskResult {
  log_id: number | null
  rag_id: string
  prompt_version: string | null
  question: string
  status: AskStatus
  answer: string
  evidence: Evidence[]
  candidates: Candidate[]
  steps: Step[]
  elapsed_ms: number
  llm_calls: number
  tokens: { input: number | null; output: number | null }
  web_searches: number
  findings: Finding[]
  limit_reached: boolean
}

export interface LogRow {
  id: number
  created_at: string
  compare_id: string | null
  rag_id: string
  prompt_version: string | null
  web_searches: number | null
  question: string
  status: AskStatus
  elapsed_ms: number
}

export interface LogPage { total: number; page: number; page_size: number; items: LogRow[] }

export interface LogDetail extends LogRow {
  answer: string | null
  steps: Step[]
  evidence: Evidence[]
  candidates: Candidate[]
  llm_calls: number | null
  input_tokens: number | null
  output_tokens: number | null
  error_code: string | null
  error_message: string | null
  limit_reached: boolean
}
