import { useState } from 'react'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api, followJob, type FixPack, type Job, type VerifyResult } from '../api/client'
import { Badge, Button, Card, Empty, ProgressBar, Tip } from '../components/ui'
import { pct, pval, scoreColor, STAGE_LABEL } from '../lib/format'

export default function Verify({ auditId, pack, verify, mock, onDone }: {
  auditId: string | undefined; pack: FixPack | null | undefined; verify: VerifyResult | null | undefined; mock: boolean
  onDone: () => void
}) {
  const [job, setJob] = useState<Job | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const allApproved = !!pack?.fixes.length && pack.fixes.every((f) => f.approved)

  const start = async () => {
    if (!auditId) return
    setErr(null)
    try {
      const j = await api.startVerify(auditId)
      setJob(j)
      followJob(j.job_id, (u) => { setJob(u); if (u.status === 'done') onDone(); if (u.status === 'failed') setErr(u.error ?? 'failed') })
    } catch (e) { setErr(String(e)) }
  }

  const data = (verify?.comparisons ?? []).map((c) => ({
    stage: STAGE_LABEL[c.stage], before: Math.round(c.before.rate * 100), after: Math.round(c.after.rate * 100),
  }))
  const running = job?.status === 'running' || job?.status === 'queued'

  return (
    <div className="space-y-6">
      <Card title="Apply fixes & verify" subtitle="Re-runs the identical audit on the fixed site. Choose is measured on held-out tasks the fix never saw.">
        <div className="flex flex-wrap items-center gap-4">
          <Button onClick={start} disabled={mock || running || !allApproved}
            title={allApproved ? '' : 'Approve every fix first (FR-11.9)'}>{running ? 'Verifying…' : 'Apply fixes & verify'}</Button>
          {!allApproved && <span className="text-sm text-slate-500">Approve every fix in the Fix pack first.</span>}
        </div>
        {job && (
          <div className="mt-4 space-y-1 text-sm">
            <ProgressBar value={job.progress?.total ? job.progress.done / job.progress.total : job.status === 'done' ? 1 : 0} />
            <p className="text-xs text-slate-500">{job.progress?.stage} {job.progress?.done}/{job.progress?.total} · {job.status}</p>
          </div>
        )}
        {err && <p className="mt-2 text-sm text-rose-600">{err}</p>}
      </Card>

      {verify ? (
        <>
          <div className="grid gap-6 lg:grid-cols-3">
            <Card title="AgentRank Score">
              <p className="text-center text-4xl font-bold">
                <span className={scoreColor(verify.score_before)}>{verify.score_before.toFixed(0)}</span>
                <span className="mx-3 text-slate-400">→</span>
                <span className={scoreColor(verify.score_after)}>{verify.score_after.toFixed(0)}</span>
              </p>
              <p className="mt-2 text-center text-sm text-slate-500">Funnel Yield {pct(verify.yield_before, 1)} → {pct(verify.yield_after, 1)}</p>
            </Card>
            <Card title="Held-out Choose check" subtitle="Per-task sign test (runs within a task are correlated)">
              <p className="text-3xl font-bold">{verify.choose_tasks_improved}/{verify.choose_tasks_total}</p>
              <p className="text-sm text-slate-600">held-out tasks improved, {verify.choose_tasks_worse} worse · sign test {pval(verify.choose_sign_test_p)}</p>
            </Card>
            <Card title="Resolved reasons">
              <div className="flex flex-wrap gap-1.5">
                {verify.resolved_codes?.length ? verify.resolved_codes.map((c) => <Badge key={c} tone="green">✓ {c}</Badge>) : <span className="text-sm text-slate-500">none yet</span>}
              </div>
            </Card>
          </div>
          <Card title="Before vs after, per stage" subtitle="Bars: rate before and after the approved fixes">
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data} margin={{ top: 10, right: 10, left: -10, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="stage" /><YAxis domain={[0, 100]} unit="%" /><Tooltip formatter={(v) => `${v}%`} /><Legend />
                  <Bar dataKey="before" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="after" fill="#4f46e5" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <table className="mt-4 w-full text-left text-sm">
              <thead className="text-xs uppercase text-slate-500"><tr><th className="py-1">Stage</th><th>Before</th><th>After</th><th>Δ</th><th>Fisher p <Tip text="Fisher's exact test, two-sided. 'Significant' only when p < 0.05." /></th><th>Result</th></tr></thead>
              <tbody className="divide-y divide-slate-100">
                {verify.comparisons.map((c) => (
                  <tr key={c.stage}>
                    <td className="py-1.5 font-medium">{STAGE_LABEL[c.stage]} {c.held_out && <Badge tone="blue">held-out</Badge>}</td>
                    <td>{pct(c.before.rate)} <span className="text-xs text-slate-400">n={c.before.denominator}</span></td>
                    <td>{pct(c.after.rate)} <span className="text-xs text-slate-400">n={c.after.denominator}</span></td>
                    <td className={c.delta_pp >= 0 ? 'text-emerald-700' : 'text-rose-700'}>{c.delta_pp >= 0 ? '+' : ''}{c.delta_pp.toFixed(1)} pp</td>
                    <td>{pval(c.p_value)}</td>
                    <td>{c.significant ? <Badge tone="green">significant</Badge>
                      : <Badge tone="amber" title={c.suggested_runs ? `≈${c.suggested_runs} runs per arm needed` : ''}>not yet conclusive</Badge>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        </>
      ) : <Empty>No verification yet.</Empty>}
    </div>
  )
}
