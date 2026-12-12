import { useEffect, useState } from 'react'
import { api, followJob, type Job, type LabInfo } from '../api/client'
import { Badge, Button, Card, ProgressBar } from '../components/ui'

const ALL = ['search', 'fetch', 'read', 'choose', 'act'] as const

export default function RunAudit({ onDone }: { onDone: (auditId: string) => void }) {
  const [lab, setLab] = useState<LabInfo | null>(null)
  const [est, setEst] = useState<{ llm_calls: number; usd: number; slots: string[] } | null>(null)
  const [stages, setStages] = useState<string[]>([...ALL])
  const [job, setJob] = useState<Job | null>(null)
  const [err, setErr] = useState<string | null>(null)

  useEffect(() => {
    api.lab().then(setLab).catch((e) => setErr(String(e)))
    api.estimate().then(setEst).catch(() => undefined)
  }, [])

  const start = async () => {
    setErr(null)
    try {
      const j = await api.startAudit(stages)
      setJob(j)
      followJob(j.job_id, (u) => {
        setJob(u)
        if (u.status === 'done' && u.audit_id) onDone(u.audit_id)
        if (u.status === 'failed') setErr(u.error ?? 'audit failed')
      })
    } catch (e) {
      setErr(String(e))
    }
  }

  const running = job?.status === 'running' || job?.status === 'queued'
  const p = job?.progress
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <Card title="Audit setup" subtitle="Lab mode · fictional test sites served locally (pre-verified, FR-1.4)">
        {lab ? (
          <div className="space-y-4 text-sm">
            <table className="w-full text-left">
              <thead className="text-xs uppercase text-slate-500"><tr><th className="py-1">Site</th><th>Role</th><th>URL</th></tr></thead>
              <tbody className="divide-y divide-slate-100">
                {lab.sites.map((s) => (
                  <tr key={s.id}><td className="py-1.5 font-medium">{s.name}</td>
                    <td>{s.role === 'customer' ? <Badge tone="blue">your site</Badge> : <Badge>competitor</Badge>}</td>
                    <td><a className="text-indigo-600 hover:underline" href={s.base_url} target="_blank" rel="noreferrer">{s.base_url}</a></td></tr>
                ))}
              </tbody>
            </table>
            <div>
              <p className="font-medium">Tasks: {lab.diagnosis_tasks.length} diagnosis + {lab.verification_task_count} held-out</p>
              <ul className="mt-1 list-disc pl-5 text-slate-600">
                {lab.diagnosis_tasks.map((t) => <li key={t.id}>{t.persona}: {t.constraints.join('; ')}</li>)}
              </ul>
              <p className="mt-1 text-xs text-slate-500">The {lab.verification_task_count} held-out tasks stay hidden until Verify, so the fix can't be tuned to them.</p>
            </div>
            <div className="flex flex-wrap gap-3">
              {ALL.map((s) => (
                <label key={s} className="flex items-center gap-1.5 capitalize">
                  <input type="checkbox" checked={stages.includes(s)} disabled={running}
                    onChange={(e) => setStages(e.target.checked ? [...stages, s] : stages.filter((x) => x !== s))} />
                  {s}
                </label>
              ))}
            </div>
          </div>
        ) : <p className="text-sm text-slate-500">{err ?? 'Loading Lab…'}</p>}
      </Card>

      <Card title="Run" subtitle={est ? `Estimate: ${est.llm_calls} LLM calls on ${est.slots.join(', ') || 'no models'} · $${est.usd.toFixed(2)}` : undefined}>
        <div className="space-y-4">
          <Button onClick={start} disabled={running || !lab || stages.length === 0}>{running ? 'Running…' : 'Start audit'}</Button>
          {job && (
            <div className="space-y-2 text-sm">
              <div className="flex items-center justify-between">
                <span className="font-medium capitalize">{p?.stage ?? job.status}</span>
                <Badge tone={job.status === 'done' ? 'green' : job.status === 'failed' ? 'red' : 'blue'}>{job.status}</Badge>
              </div>
              <ProgressBar value={p && p.total ? p.done / p.total : job.status === 'done' ? 1 : 0} />
              {p && <p className="text-xs text-slate-500">{p.done}/{p.total} · cache hits {p.cache_hits} · invalid {p.invalid} · {p.current}</p>}
              {p && Object.keys(p.provider_status).length > 0 && (
                <div className="flex flex-wrap gap-2">
                  {Object.entries(p.provider_status).map(([k, v]) => <Badge key={k} tone={v === 'ok' ? 'green' : v === 'no key' ? 'slate' : 'amber'}>{k}: {v}</Badge>)}
                </div>
              )}
            </div>
          )}
          {err && <p className="text-sm text-rose-600">{err}</p>}
        </div>
      </Card>
    </div>
  )
}
