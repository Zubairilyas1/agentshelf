// Typed client for src/api.py. Types come from `npm run gen:types` (backend must be running on :8000).
// NEVER hand-edit schema.d.ts; regenerate it when src/schemas.py or src/api.py changes.
import type { components } from './schema'

type S = components['schemas']
export type AuditResult = S['AuditResult']
export type VerifyResult = S['VerifyResult']
export type FixPack = S['FixPack']
export type Fix = S['Fix']
export type Reason = S['Reason']
export type FactSheet = S['FactSheet']
export type Finding = S['Finding']
export type GuardReport = S['GuardReport']
export type Progress = S['Progress']
export type Job = S['Job']
export type State = S['State']
export type Health = S['Health']
export type LabInfo = S['LabInfo']
export type Extraction = S['Extraction']
export type Rate = S['Rate']
export type LiveCheckItem = {
  stage: 'search' | 'fetch' | 'read' | 'firewall'; name: string; status: 'pass' | 'warn' | 'fail' | 'info'; detail: string; fix: string
}
export type LiveCheckResult = {
  url: string; final_url: string; http_status: number; total_ms: number; title: string; robots_status: number
  agent_blocked: boolean; jsonld_types: string[]; products_in_jsonld: number; prices_in_text: number
  js_dependency: number | null; findings: Finding[]; checks: LiveCheckItem[]; score: number; note: string
}

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(path, { headers: { 'Content-Type': 'application/json' }, ...init })
  if (!r.ok) {
    const body = await r.json().catch(() => ({}))
    throw new Error(body.detail ?? `${r.status} ${r.statusText}`)
  }
  return r.json() as Promise<T>
}
const post = <T>(path: string, body: unknown = {}) => req<T>(path, { method: 'POST', body: JSON.stringify(body) })

// Vercel build (VITE_STATIC=1): read-only snapshot of REAL results exported from data/results/.
// The engine (Playwright, local models, Lab sites) cannot run on Vercel; live audits run locally.
export const STATIC = import.meta.env.VITE_STATIC === '1'
const snap = <T>(file: string) => req<T>(`/snapshot/${file}`)
const readOnly = () => Promise.reject(new Error('Live demo is read-only (snapshot of a real run). Run locally for live audits.'))

const liveApi = {
  health: () => req<Health>('/api/health'),
  setDemoMode: (cache_only: boolean) => post<Health>('/api/settings', { cache_only }),
  lab: () => req<LabInfo>('/api/lab'),
  estimate: () => req<S['Estimate']>('/api/estimate'),
  state: () => req<State>('/api/state'),
  mockState: () => req<State>('/api/mock/state'), // FAKE data: show a "MOCK DATA" banner
  startAudit: (stages?: string[]) => post<Job>('/api/audits', stages ? { stages } : {}),
  job: (id: string) => req<Job>(`/api/jobs/${id}`),
  audit: (id: string) => req<AuditResult>(`/api/audits/${id}`),
  extractions: (id: string, siteId = 'customer') =>
    req<Extraction[]>(`/api/audits/${id}/extractions?site_id=${encodeURIComponent(siteId)}`),
  reasons: (id: string) => req<Reason[]>(`/api/audits/${id}/reasons`),
  factSheet: (id: string) => req<FactSheet>(`/api/audits/${id}/factsheet`),
  addFact: (id: string, f: { attribute: string; value: string; unit?: string; note?: string }) =>
    post<FactSheet>(`/api/audits/${id}/factsheet/facts`, f),
  confirmFact: (id: string, factId: string) => post<FactSheet>(`/api/audits/${id}/factsheet/${factId}/confirm`),
  generateFixes: (id: string) => post<S['FixPackResponse']>(`/api/audits/${id}/fixes`),
  approveFix: (id: string, fixId: string, approved = true) =>
    post<FixPack>(`/api/audits/${id}/fixes/${fixId}/approve`, { approved }),
  startVerify: (id: string) => post<Job>(`/api/audits/${id}/verify`),
  verify: (id: string) => req<VerifyResult | null>(`/api/audits/${id}/verify`),
  guardScan: (text: string) => post<GuardReport>('/api/guard/scan', { text, context: 'generated' }),
  exportUrl: (id: string) => `/api/audits/${id}/export`,
  liveCheck: (url: string) => post<LiveCheckResult>('/api/live/check', { url }),
}

const staticApi: typeof liveApi = {
  ...liveApi,
  health: () => Promise.resolve({ ok: true, slots: ['snapshot'], provider_status: {}, cache_only: true, llm_calls: 0, cache_hits: 0 }),
  setDemoMode: () => staticApi.health(),
  lab: () => snap<LabInfo>('lab.json'),
  estimate: () => Promise.resolve({ llm_calls: 0, usd: 0, slots: [] }),
  state: () => snap<State>('state.json'),
  extractions: (_id: string, siteId = 'customer') => snap<Extraction[]>(`extractions-${siteId}.json`).catch(() => []),
  startAudit: readOnly, startVerify: readOnly, generateFixes: readOnly, approveFix: readOnly,
  addFact: readOnly, confirmFact: readOnly, guardScan: readOnly, liveCheck: readOnly,
  exportUrl: () => '/snapshot/state.json',
}

export const api = STATIC ? staticApi : liveApi

/** Follow a background job (audit/verify) via Server-Sent Events. Returns a stop function. */
export function followJob(jobId: string, onUpdate: (job: Job) => void): () => void {
  const es = new EventSource(`/api/jobs/${jobId}/events`)
  es.onmessage = (e) => {
    const job = JSON.parse(e.data) as Job
    onUpdate(job)
    if (job.status === 'done' || job.status === 'failed') es.close()
  }
  es.onerror = () => es.close()
  return () => es.close()
}
