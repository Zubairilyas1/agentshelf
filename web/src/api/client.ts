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

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(path, { headers: { 'Content-Type': 'application/json' }, ...init })
  if (!r.ok) {
    const body = await r.json().catch(() => ({}))
    throw new Error(body.detail ?? `${r.status} ${r.statusText}`)
  }
  return r.json() as Promise<T>
}
const post = <T>(path: string, body: unknown = {}) => req<T>(path, { method: 'POST', body: JSON.stringify(body) })

export const api = {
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
}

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
