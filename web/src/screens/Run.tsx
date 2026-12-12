import { useEffect, useRef, useState } from 'react'
import { CheckCircle2, Loader2, Lock, Play, XCircle } from 'lucide-react'
import clsx from 'clsx'
import { api, followJob, type Job, type Progress } from '../api/client'
import { useLab } from '../lib/store'
import { STAGES, STAGE_META, type StageId } from '../lib/format'
import { Badge, Button, Card, Eyebrow, Meter, PageHeader, Table } from '../components/ui'
import type { ScreenId } from '../App'

export default function Run({ go }: { go: (s: ScreenId) => void }) {
  const { lab, canAct, load, source, health } = useLab()
  const [stages, setStages] = useState<Set<StageId>>(new Set(STAGES))
  const [job, setJob] = useState<Job | null>(null)
  const [prog, setProg] = useState<Record<string, Progress>>({})
  const [err, setErr] = useState<string | null>(null)
  const stop = useRef<(() => void) | null>(null)

  useEffect(() => () => stop.current?.(), [])

  const start = async () => {
    setErr(null)
    setProg({})
    try {
      const j = await api.startAudit(STAGES.filter((s) => stages.has(s)))
      setJob(j)
      stop.current = followJob(j.job_id, (u) => {
        setJob(u)
        if (u.progress) setProg((p) => ({ ...p, [u.progress!.stage]: u.progress! }))
        if (u.status === 'done') void load('live')
      })
    } catch (e) {
      setErr(String(e))
    }
  }

  const running = job?.status === 'queued' || job?.status === 'running'
  const customer = lab?.sites.find((s) => s.role === 'customer')
  const goal = customer?.goals?.[0] ?? lab?.template.goal_presets?.[0]
  const totals = Object.values(prog)
  const cache = totals.reduce((n, p) => n + (p.cache_hits ?? 0), 0)
  const invalid = totals.reduce((n, p) => n + (p.invalid ?? 0), 0)
  const latest = job?.progress

  return (
    <div className="grid gap-6">
      <PageHeader eyebrow="Setup · UI-1 / UI-2" title="Run an audit"
        actions={
          <Button onClick={() => void start()} disabled={!canAct || running || stages.size === 0}
            title={source === 'mock' ? 'Switch off Mock to run against the real backend' : undefined}>
            {running ? <Loader2 size={15} className="animate-spin" aria-hidden /> : <Play size={15} aria-hidden />}
            {running ? 'Audit running…' : 'Start audit'}
          </Button>
        }>
        One customer, four competitors, one goal, twelve neutral tasks. Diagnosis tasks are visible; the verification half stays sealed until Verify so the fix can't be tuned to it.
      </PageHeader>

      {!canAct && (
        <p className="rounded-xl border border-warn/40 bg-warn/10 px-4 py-2 text-sm text-paper">
          {source === 'mock' ? 'Mock data is on: switch it off to run a real audit.' : 'The API is offline: start uvicorn src.api:app --port 8000.'}
        </p>
      )}
      {health?.cache_only && <p className="text-sm text-muted">Demo Mode is on: the audit answers only from the cache (no live model calls).</p>}
      {err && <p role="alert" className="rounded-xl border border-critical/40 bg-critical/10 px-4 py-2 text-sm">{err}</p>}

      {(job || totals.length > 0) && (
        <Card>
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div>
              <Eyebrow>Live progress · UI-3</Eyebrow>
              <h2 className="font-display text-xl font-semibold text-paper">
                {job?.status === 'done' ? 'Audit complete' : job?.status === 'failed' ? 'Audit failed' : `Running ${latest?.stage ?? '…'}`}
              </h2>
              {latest?.current && <p className="mt-1 truncate font-mono text-xs text-faint">{latest.current}</p>}
            </div>
            <div className="flex gap-2">
              <Badge>cache hits {cache}</Badge>
              <Badge tone={invalid ? 'warn' : 'neutral'}>invalid runs {invalid}</Badge>
              {job?.status === 'done' && <Button variant="ghost" onClick={() => go('overview')}>See funnel</Button>}
            </div>
          </div>
          {job?.error && <p className="mb-3 text-sm text-critical">{job.error}</p>}
          <div className="grid gap-3">
            {Object.entries(prog).map(([stage, p]) => {
              const done = p.total > 0 && p.done >= p.total
              return (
                <div key={stage} className="grid grid-cols-[110px_1fr_90px] items-center gap-3">
                  <span className="flex items-center gap-1.5 font-mono text-xs text-muted">
                    {done ? <CheckCircle2 size={13} className="text-good" aria-hidden /> : <Loader2 size={13} className="animate-spin text-signal" aria-hidden />}
                    {stage}
                  </span>
                  <Meter value={p.total ? p.done / p.total : 0} />
                  <span className="text-right font-mono text-xs tabular text-faint">{p.done}/{p.total}</span>
                </div>
              )
            })}
            {job?.status === 'failed' && <p className="flex items-center gap-1.5 text-sm text-critical"><XCircle size={14} aria-hidden /> Stopped.</p>}
          </div>
        </Card>
      )}

      <div className="grid gap-6 xl:grid-cols-[1.4fr_1fr]">
        <Card>
          <Eyebrow>The shelf</Eyebrow>
          <h2 className="mb-3 font-display text-xl font-semibold text-paper">Customer and competitors</h2>
          <Table head={['Role', 'Site', 'Lab URL']} caption="Sites in this audit">
            {(lab?.sites ?? []).map((s) => (
              <tr key={`${s.id}-${s.base_url}`}>
                <td><Badge tone={s.role === 'customer' ? 'signal' : 'neutral'}>{s.role}</Badge></td>
                <td className="text-paper">{s.name}<span className="ml-2 font-mono text-[11px] text-faint">{s.id}</span></td>
                <td><a className="font-mono text-xs text-before hover:underline" href={s.base_url} target="_blank" rel="noreferrer">{s.base_url}</a></td>
              </tr>
            ))}
          </Table>
          {goal && (
            <p className="mt-4 text-sm text-muted">
              Goal: <span className="text-paper">{goal.name}</span> starting at <code className="font-mono text-xs">{goal.start_path}</code>.
              The agent must stop before any of: {goal.forbidden_text?.map((f) => <Badge key={f} tone="critical" className="mx-0.5">{f}</Badge>)}
            </p>
          )}
        </Card>

        <Card>
          <Eyebrow>Stages</Eyebrow>
          <h2 className="mb-3 font-display text-xl font-semibold text-paper">What to measure</h2>
          <div className="grid gap-2">
            {STAGES.map((s) => {
              const on = stages.has(s)
              return (
                <label key={s} className={clsx('flex cursor-pointer items-center gap-3 rounded-xl border px-3 py-2.5 transition-colors',
                  on ? 'border-signal/50 bg-signal/5' : 'border-line hover:border-faint')}>
                  <input type="checkbox" className="accent-[#ff7a3d]" checked={on} onChange={() => setStages((prev) => {
                    const n = new Set(prev)
                    if (n.has(s)) n.delete(s); else n.add(s)
                    return n
                  })} />
                  <span className="font-mono text-xs text-faint">0{STAGE_META[s].n}</span>
                  <span className="text-sm text-paper">{STAGE_META[s].label}</span>
                  <span className="ml-auto text-xs text-faint">{STAGE_META[s].question}</span>
                </label>
              )
            })}
          </div>
        </Card>
      </div>

      <Card>
        <div className="mb-3 flex flex-wrap items-end justify-between gap-2">
          <div>
            <Eyebrow>Tasks</Eyebrow>
            <h2 className="font-display text-xl font-semibold text-paper">Diagnosis tasks</h2>
          </div>
          <Badge><Lock size={11} aria-hidden /> {lab?.verification_task_count ?? 6} held-out tasks, hidden until Verify</Badge>
        </div>
        <div className="grid gap-3 md:grid-cols-2">
          {(lab?.diagnosis_tasks ?? []).map((t) => (
            <article key={t.id} className="rounded-xl border border-line bg-raised/40 p-3.5">
              <p className="flex items-center gap-2 font-mono text-[11px] text-faint">{t.id} · {t.need.replace(/_/g, ' ')}</p>
              <p className="mt-1 text-sm text-paper">{t.persona}</p>
              <div className="mt-2 flex flex-wrap gap-1">
                {t.constraints.map((c) => <Badge key={c}>{c}</Badge>)}
                {t.budget ? <Badge tone="signal">≤ {t.currency} {t.budget.toLocaleString()}</Badge> : null}
              </div>
            </article>
          ))}
        </div>
      </Card>
    </div>
  )
}
