import seed from '../data/seed.json'

const env = import.meta.env as Record<string, string | undefined>

export const API_URL: string = (env.VITE_API_URL || 'http://localhost:8000').replace(/\/$/, '')
const FARM_ID: string = (seed as { farm: { id: string } }).farm.id

export type DeskAction = 'start' | 'wait' | 'ask'

export interface DeskResult {
  run_id: string
  trace_id: string
  trace_url: string | null
  action: DeskAction
  start_date: string | null
  ask_id: string | null
  outbox_id: string | null
  reason: string
  hinge_factor: string
  title: string
  message: string
  rule_action: DeskAction
  table_action: DeskAction
  farm_chance: number | null
  cost_loss_ratio: number | null
  cost_usd: number | null
  seconds: number | null
  steps?: DeskStep[]
  scores?: Record<string, DeskScore>
}

export interface DeskStep {
  name: string
  kind: string
  model: string | null
  status: 'running' | 'done'
  output: unknown
  error: string | null
  seconds: number | null
}

export interface DeskScore {
  value: number
  comment: string
}

export interface DeskProgress {
  steps: DeskStep[]
  scores: Record<string, DeskScore>
  finished: boolean
}

async function post<T>(path: string, body: unknown): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${API_URL}${path}`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) })
  } catch {
    throw new Error(`Le service ne répond pas (${API_URL}). Lancez « uv run uvicorn farmanach.api:app --port 8000 » à la racine du dépôt.`)
  }
  const data = await response.json().catch(() => ({}))
  if (!response.ok) {
    throw new Error(typeof data.detail === 'string' ? data.detail : `La demande a échoué (${response.status}).`)
  }
  return data as T
}

export const runDesk = (cutoff: string, progressId?: string) => post<DeskResult>('/api/runs', { farm_id: FARM_ID, cutoff, language: 'fr', progress_id: progressId })

export const answerAsk = (askId: string, value: number, progressId?: string) =>
  post<DeskResult>(`/api/asks/${encodeURIComponent(askId)}/answer`, { value, language: 'fr', progress_id: progressId })

export async function fetchProgress(progressId: string): Promise<DeskProgress> {
  const response = await fetch(`${API_URL}/api/progress/${encodeURIComponent(progressId)}`)
  return (await response.json()) as DeskProgress
}

export const decideOrder = (itemId: string, status: 'approved' | 'rejected') =>
  post<{ item_id: string; status: string }>(`/api/outbox/${encodeURIComponent(itemId)}`, { status, decided_by: 'exploitant' })
