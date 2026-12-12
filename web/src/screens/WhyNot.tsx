import { ArrowRight, Lightbulb, Quote } from 'lucide-react'
import { motion } from 'motion/react'
import { useLab } from '../lib/store'
import { pct } from '../lib/format'
import { Badge, Button, Card, Empty, PageHeader } from '../components/ui'
import type { ScreenId } from '../App'

const STAGE_TONE: Record<string, string> = {
  search: '#84b9f3', fetch: '#6aabf1', read: '#338ced', choose: '#ff7a3d', act: '#e2601f', all: '#dc3c3d',
}

export default function WhyNot({ go }: { go: (s: ScreenId) => void }) {
  const { state } = useLab()
  const reasons = [...(state?.reasons ?? [])].sort((a, b) => b.impact - a.impact)
  const max = Math.max(0.0001, ...reasons.map((r) => r.impact))

  return (
    <div className="grid gap-6">
      <PageHeader eyebrow="UI-7 · diagnosis" title="Why agents drop you">
        Every reason is a code from a fixed taxonomy, backed by evidence quoted from the run, and ranked by impact (stage drop × share of affected runs).
      </PageHeader>
      {reasons.length === 0 ? <Empty title="No reasons yet">Run an audit first; diagnosis happens when the fix pack is built.</Empty> : (
        <div className="grid gap-4 lg:grid-cols-2">
          {reasons.map((r, i) => (
            <Card key={r.code} tilt className="flex flex-col gap-3">
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-3">
                  <span className="font-display text-4xl leading-none font-semibold text-line">{String(i + 1).padStart(2, '0')}</span>
                  <div>
                    <p className="flex items-center gap-2">
                      <span className="font-mono text-sm font-semibold text-paper">{r.code}</span>
                      <span className="rounded-md px-1.5 py-0.5 font-mono text-[10px] text-ink" style={{ background: STAGE_TONE[r.stage] ?? '#9a9ea8' }}>{r.stage}</span>
                    </p>
                    <h2 className="mt-0.5 text-[15px] leading-snug text-paper">{r.label}</h2>
                  </div>
                </div>
              </div>

              <div>
                <div className="flex justify-between font-mono text-[11px] text-faint">
                  <span>impact {r.impact.toFixed(3)}</span><span>{r.count} affected · {pct(r.share)} of stage</span>
                </div>
                <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-raised">
                  <motion.div className="h-full rounded-full bg-signal" initial={{ width: 0 }} animate={{ width: `${(r.impact / max) * 100}%` }} transition={{ duration: 0.7, delay: i * 0.04 }} />
                </div>
              </div>

              {r.examples && r.examples.length > 0 && (
                <ul className="space-y-1.5">
                  {r.examples.map((e, k) => (
                    <li key={k} className="flex gap-2 rounded-lg bg-raised/60 px-3 py-2 text-xs leading-relaxed text-muted">
                      <Quote size={12} className="mt-0.5 shrink-0 text-faint" aria-hidden />
                      <span className="break-words">{e}</span>
                    </li>
                  ))}
                </ul>
              )}

              <div className="mt-auto flex flex-wrap items-center gap-2">
                {r.models?.map((m) => <Badge key={m}>{m}</Badge>)}
                {r.missing_attributes?.map((m) => <Badge key={m} tone="warn">needs: {m.replace(/_/g, ' ')}</Badge>)}
                {r.auto_fixable === false ? (
                  <span className="ml-auto flex items-center gap-1.5 text-xs text-warn"><Lightbulb size={13} aria-hidden /> Business insight, not auto-fixed</span>
                ) : (
                  <Button variant="ghost" className="ml-auto" onClick={() => go(r.missing_attributes?.length ? 'facts' : 'fixes')}>
                    Fix this <ArrowRight size={14} aria-hidden />
                  </Button>
                )}
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  )
}
