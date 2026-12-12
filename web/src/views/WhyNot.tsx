import type { Reason } from '../api/client'
import { Badge, Card, Empty } from '../components/ui'
import { pct } from '../lib/format'

export default function WhyNot({ reasons, onFix }: { reasons: Reason[]; onFix: () => void }) {
  if (!reasons.length) return <Empty>No reasons yet. Generate the Fix pack (or run an audit) to diagnose losses.</Empty>
  const sorted = [...reasons].sort((a, b) => b.impact - a.impact)
  return (
    <div className="grid gap-4 md:grid-cols-2">
      {sorted.map((r) => (
        <Card key={r.code + r.label}
          title={r.label}
          subtitle={`${r.stage === 'all' ? 'All stages' : r.stage[0].toUpperCase() + r.stage.slice(1)} · seen in ${pct(r.share)} of ${r.count} checks/runs`}
          right={<div className="flex flex-col items-end gap-1"><Badge tone="red">{r.code}</Badge><span className="text-xs text-slate-500">impact {r.impact.toFixed(2)}</span></div>}>
          {r.examples && r.examples.length > 0 && (
            <div className="space-y-2">
              {r.examples.map((e) => (
                <blockquote key={e} className="border-l-4 border-indigo-200 pl-3 text-sm italic text-slate-700">“{e}”</blockquote>
              ))}
            </div>
          )}
          <div className="mt-3 flex flex-wrap items-center gap-2 text-xs">
            {r.models?.map((m) => <Badge key={m}>{m}</Badge>)}
            {r.missing_attributes?.map((a) => <Badge key={a} tone="amber">missing: {a}</Badge>)}
          </div>
          <div className="mt-3">
            {r.auto_fixable
              ? <button type="button" className="text-sm font-semibold text-indigo-700 hover:underline" onClick={onFix}>Fix this →</button>
              : <span className="text-sm text-slate-500">Business decision: reported, never auto-fixed (FR-9.4).</span>}
          </div>
        </Card>
      ))}
    </div>
  )
}
