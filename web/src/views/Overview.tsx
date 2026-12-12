import { Bar, BarChart, CartesianGrid, Cell, ErrorBar, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { AuditResult } from '../api/client'
import { Badge, Card, Empty, Tip } from '../components/ui'
import { ci, pct, scoreColor, STAGES, STAGE_LABEL, STAGE_METRIC, STAGE_QUESTION } from '../lib/format'

export function ScoreDial({ score, label }: { score: number | null | undefined; label: string }) {
  const s = score ?? 0
  const r = 52
  const c = 2 * Math.PI * r
  return (
    <div className="flex flex-col items-center">
      <svg viewBox="0 0 120 120" className="h-36 w-36" role="img" aria-label={`${label}: ${score ?? 'not measured'} out of 100`}>
        <circle cx="60" cy="60" r={r} fill="none" stroke="#e2e8f0" strokeWidth="10" />
        <circle cx="60" cy="60" r={r} fill="none" stroke="currentColor" strokeWidth="10" strokeLinecap="round"
          className={scoreColor(score)} strokeDasharray={`${(c * s) / 100} ${c}`} transform="rotate(-90 60 60)" />
        <text x="60" y="66" textAnchor="middle" className="fill-slate-900 text-[28px] font-bold">{score ?? '–'}</text>
      </svg>
      <span className="text-sm font-medium text-slate-600">{label}</span>
    </div>
  )
}

export function Funnel({ audit }: { audit: AuditResult }) {
  const rates = audit.score?.stage_rates ?? {}
  const data = STAGES.map((s) => {
    const r = rates[s]
    return {
      stage: STAGE_LABEL[s],
      rate: r ? Math.round(r.rate * 100) : 0,
      err: r ? [Math.round((r.rate - r.ci_low) * 100), Math.round((r.ci_high - r.rate) * 100)] : [0, 0],
      measured: !!r,
    }
  })
  return (
    <div className="h-64">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 10, right: 10, left: -10, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey="stage" />
          <YAxis domain={[0, 100]} unit="%" />
          <Tooltip formatter={(v) => `${v}%`} />
          <Bar dataKey="rate" radius={[6, 6, 0, 0]}>
            {data.map((d) => <Cell key={d.stage} fill={d.measured ? '#4f46e5' : '#cbd5e1'} />)}
            <ErrorBar dataKey="err" width={6} strokeWidth={1.5} stroke="#334155" />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

export default function Overview({ audit }: { audit: AuditResult | null | undefined }) {
  if (!audit) return <Empty>No audit yet. Go to <b>Run audit</b>, or turn on Demo Mode to load the latest saved results.</Empty>
  const sc = audit.score
  const cv = audit.choose_verification
  const wins = cv ? Object.entries(cv.wins_by_site).sort((a, b) => b[1] - a[1]) : []
  const total = wins.reduce((t, [, w]) => t + w, 0)
  const names = Object.fromEntries(audit.sites.map((s) => [s.id, s.name]))
  return (
    <div className="space-y-6">
      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="AgentRank Score" subtitle="Weighted score over the measured stages (0–100)">
          <div className="flex items-center justify-around">
            <ScoreDial score={sc?.score} label="AgentRank Score" />
            <div className="space-y-2 text-sm">
              <p>
                Funnel Yield <Tip text="Probability an agent goes all the way from search to a completed action: Found × Fetched × Read × Chosen × Completed." />
                <br /><span className="text-2xl font-bold">{pct(sc?.funnel_yield, 1)}</span>
              </p>
              <Badge tone={audit.status === 'COMPLETED' ? 'green' : 'amber'}>{audit.status}</Badge>
              <p className="text-xs text-slate-500">{audit.llm_calls} LLM calls · {audit.cache_hits} cached · ${audit.cost_actual_usd.toFixed(2)}</p>
            </div>
          </div>
        </Card>
        <Card title="5-stage agent funnel" subtitle="Rate per stage with 95% Wilson confidence interval" >
          <Funnel audit={audit} />
        </Card>
        <Card title="Who agents choose" subtitle={cv ? `Held-out tasks · fair share ${pct(cv.fair_share)}` : 'Choose not measured'}>
          {cv ? (
            <ul className="space-y-2 text-sm">
              {wins.map(([id, w]) => (
                <li key={id}>
                  <div className="flex justify-between">
                    <span className={id === 'customer' ? 'font-semibold text-indigo-700' : ''}>{names[id] ?? id}{id === 'customer' ? ' (you)' : ''}</span>
                    <span>{pct(total ? w / total : 0)}</span>
                  </div>
                  <div className="mt-1 h-1.5 rounded bg-slate-100"><div className={`h-1.5 rounded ${id === 'customer' ? 'bg-indigo-600' : 'bg-slate-400'}`} style={{ width: `${total ? (100 * w) / total : 0}%` }} /></div>
                </li>
              ))}
              <li className="pt-2 text-xs text-slate-500">Position Bias Index {cv.position_bias_index.toFixed(2)} <Tip text="P(chosen at slot 1) − P(chosen at last slot). Rotation cancels it out of the AWR." /></li>
            </ul>
          ) : <Empty>Not measured</Empty>}
        </Card>
      </div>

      <Card title="Stage by stage" subtitle="Table alternative for the funnel chart">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-xs uppercase text-slate-500">
              <tr><th className="py-2">Stage</th><th>Question</th><th>Metric</th><th>Rate</th><th>Uncertainty</th><th>Stage score</th></tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {STAGES.map((s) => {
                const r = sc?.stage_rates?.[s]
                const v = sc?.stage_scores?.[s]
                return (
                  <tr key={s}>
                    <td className="py-2 font-medium">{STAGE_LABEL[s]}</td>
                    <td className="text-slate-600">{STAGE_QUESTION[s]}</td>
                    <td className="text-slate-600">{STAGE_METRIC[s]}</td>
                    <td className="font-semibold">{r ? pct(r.rate) : <Badge>not measured</Badge>}</td>
                    <td className="text-xs text-slate-500">{ci(r)}</td>
                    <td className={`font-semibold ${scoreColor(v)}`}>{v === null || v === undefined ? '–' : v.toFixed(0)}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
        {audit.notes.length > 0 && (
          <ul className="mt-4 list-disc space-y-1 pl-5 text-xs text-slate-500">{audit.notes.map((n) => <li key={n}>{n}</li>)}</ul>
        )}
      </Card>
    </div>
  )
}
