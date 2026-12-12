import { useEffect, useRef, useState } from 'react'
import { ArrowRight, CheckCircle2, Circle, FileJson, Loader2, Lock, Rocket } from 'lucide-react'
import { api, followJob, type Job } from '../api/client'
import { useLab } from '../lib/store'
import { STAGE_META, pValue, pct, signedPp, type StageId } from '../lib/format'
import { Badge, Button, Card, Empty, Eyebrow, Meter, PageHeader, Table, ViewToggle } from '../components/ui'
import { BeforeAfterChart, ScoreGauge } from '../components/charts'

export default function Verify() {
  const { state, auditId, canAct, load } = useLab()
  const v = state?.verify
  const [job, setJob] = useState<Job | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [table, setTable] = useState(false)
  const stop = useRef<(() => void) | null>(null)
  useEffect(() => () => stop.current?.(), [])

  const approved = state?.fix_pack?.fixes.filter((f) => f.approved).length ?? 0
  const running = job?.status === 'queued' || job?.status === 'running'

  const start = async () => {
    if (!auditId) return
    setErr(null)
    try {
      const j = await api.startVerify(auditId)
      setJob(j)
      stop.current = followJob(j.job_id, (u) => { setJob(u); if (u.status === 'done') void load('live') })
    } catch (e) { setErr(String(e)) }
  }

  const rows = (v?.comparisons ?? []).map((c) => ({ stage: STAGE_META[c.stage as StageId]?.label ?? c.stage, before: c.before.rate, after: c.after.rate }))
  const before = state?.reasons ?? []
  const resolved = new Set(v?.resolved_codes ?? [])

  return (
    <div className="grid gap-6">
      <PageHeader eyebrow="UI-10 · proof" title="Apply fixes & verify"
        actions={<>
          <Button onClick={() => void start()} disabled={!canAct || !auditId || approved === 0 || running}
            title={approved === 0 ? 'Approve at least one fix first' : undefined}>
            {running ? <Loader2 size={15} className="animate-spin" aria-hidden /> : <Rocket size={15} aria-hidden />}
            {running ? 'Verifying…' : `Apply ${approved} fixes & verify`}
          </Button>
          {auditId && <a href={api.exportUrl(auditId)} className="inline-flex items-center gap-2 rounded-xl border border-line bg-raised px-4 py-2 text-sm text-paper hover:border-faint"><FileJson size={15} aria-hidden /> Export JSON</a>}
        </>}>
        Re-runs the same stages on the fixed site. Choose is scored only on the six held-out tasks that the diagnosis and the fixes never saw.
      </PageHeader>
      {err && <p role="alert" className="rounded-xl border border-critical/40 bg-critical/10 px-4 py-2 text-sm">{err}</p>}
      {running && job?.progress && (
        <Card>
          <p className="mb-2 font-mono text-xs text-muted">{job.progress.stage} · {job.progress.done}/{job.progress.total}</p>
          <Meter value={job.progress.total ? job.progress.done / job.progress.total : 0} tone="after" />
        </Card>
      )}

      {!v ? <Empty title="Not verified yet">Approve fixes in the Fix pack, then apply and verify.</Empty> : (
        <>
          <Card className="overflow-hidden">
            <div className="flex flex-wrap items-center justify-around gap-8 py-2">
              <ScoreGauge score={v.score_before} label="before" tone="before" size={170} />
              <div className="text-center">
                <ArrowRight className="mx-auto text-faint" aria-hidden />
                <p className="mt-2 font-display text-3xl font-semibold tabular text-paper">{v.score_after - v.score_before >= 0 ? '+' : ''}{(v.score_after - v.score_before).toFixed(1)}</p>
                <p className="font-mono text-[10px] tracking-widest text-faint uppercase">AgentRank points</p>
                <p className="mt-2 font-mono text-xs text-muted">yield {pct(v.yield_before, 1)} → <span className="text-after">{pct(v.yield_after, 1)}</span></p>
              </div>
              <ScoreGauge score={v.score_after} label="after" tone="after" size={170} />
              <div className="max-w-[240px] rounded-xl border border-signal/30 bg-signal/5 p-4">
                <p className="flex items-center gap-1.5 font-mono text-[10px] tracking-widest text-signal uppercase"><Lock size={11} aria-hidden /> held-out</p>
                <p className="mt-1 text-sm text-paper">Choose improved on <b>{v.choose_tasks_improved ?? 0}/{v.choose_tasks_total ?? 0}</b> held-out tasks</p>
                <p className="mt-1 font-mono text-xs text-muted">sign test {pValue(v.choose_sign_test_p ?? 1)} · worse on {v.choose_tasks_worse ?? 0}</p>
              </div>
            </div>
          </Card>

          <Card>
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <div>
                <Eyebrow>Per stage</Eyebrow>
                <h2 className="font-display text-xl font-semibold text-paper">Before → after</h2>
              </div>
              <ViewToggle table={table} onChange={setTable} />
            </div>
            {table ? null : <BeforeAfterChart rows={rows} />}
            <div className={table ? '' : 'mt-4'}>
              <Table head={['Stage', 'Before', 'After', 'Δ', 'p', 'Result']} caption="Before and after per stage">
                {v.comparisons.map((c) => (
                  <tr key={c.stage}>
                    <td className="text-paper">{STAGE_META[c.stage as StageId]?.label ?? c.stage}{c.held_out && <Badge tone="signal" className="ml-2"><Lock size={10} aria-hidden /> held-out</Badge>}</td>
                    <td className="font-mono text-xs">{pct(c.before.rate, 1)} <span className="text-faint">({c.before.numerator}/{c.before.denominator})</span></td>
                    <td className="font-mono text-xs">{pct(c.after.rate, 1)} <span className="text-faint">({c.after.numerator}/{c.after.denominator})</span></td>
                    <td className={`font-mono text-xs ${c.delta_pp > 0 ? 'text-good' : c.delta_pp < 0 ? 'text-critical' : 'text-faint'}`}>{signedPp(c.delta_pp)}</td>
                    <td className="font-mono text-xs">{pValue(c.p_value)}</td>
                    <td>{c.significant ? <Badge tone="good"><CheckCircle2 size={11} aria-hidden /> significant</Badge> : <Badge tone="warn">not yet conclusive{c.suggested_runs ? ` · ~${c.suggested_runs} runs` : ''}</Badge>}</td>
                  </tr>
                ))}
              </Table>
            </div>
          </Card>

          <Card>
            <Eyebrow>Reasons checklist</Eyebrow>
            <h2 className="mb-3 font-display text-xl font-semibold text-paper">{resolved.size} of {before.length} reasons resolved</h2>
            <ul className="grid gap-2 sm:grid-cols-2">
              {before.map((r) => {
                const done = resolved.has(r.code)
                return (
                  <li key={r.code} className="flex items-center gap-2.5 text-sm">
                    {done ? <CheckCircle2 size={16} className="shrink-0 text-good" aria-hidden /> : <Circle size={16} className="shrink-0 text-faint" aria-hidden />}
                    <span className="font-mono text-xs text-faint">{r.code}</span>
                    <span className={done ? 'text-paper' : 'text-muted'}>{r.label}</span>
                    <span className="sr-only">{done ? 'resolved' : 'still open'}</span>
                  </li>
                )
              })}
            </ul>
          </Card>
        </>
      )}
    </div>
  )
}
