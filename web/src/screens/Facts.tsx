import { useState } from 'react'
import { BadgeCheck, CircleDashed, Plus } from 'lucide-react'
import { api } from '../api/client'
import { useLab } from '../lib/store'
import { Badge, Button, Card, Empty, PageHeader } from '../components/ui'
import { ScoreGauge } from '../components/charts'

export default function Facts() {
  const { state, lab, auditId, canAct, patch } = useLab()
  const fs = state?.fact_sheet
  const [err, setErr] = useState<string | null>(null)
  const [draft, setDraft] = useState<Record<string, string>>({})
  const [busy, setBusy] = useState<string | null>(null)

  const run = async (key: string, fn: () => Promise<void>) => {
    setBusy(key); setErr(null)
    try { await fn() } catch (e) { setErr(String(e)) } finally { setBusy(null) }
  }

  const have = new Set((fs?.facts ?? []).map((f) => f.attribute))
  const fromReasons = (state?.reasons ?? []).flatMap((r) => (r.missing_attributes ?? []).map((a) => ({ attribute: a, code: r.code })))
  const requests = (lab?.template.fact_schema ?? [])
    .filter((q) => !have.has(q.attribute) || fromReasons.some((r) => r.attribute === q.attribute && !(fs?.facts ?? []).some((f) => f.attribute === q.attribute && f.status === 'confirmed')))
    .map((q) => ({ ...q, code: fromReasons.find((r) => r.attribute === q.attribute)?.code }))

  return (
    <div className="grid gap-6">
      <PageHeader title="Fact Sheet">
        The only source a fix is allowed to cite.
      </PageHeader>
      {err && <p role="alert" className="rounded-xl border border-critical/40 bg-critical/10 px-4 py-2 text-sm">{err}</p>}

      {!fs ? <Empty title="No Fact Sheet yet">It is created when an audit runs (owner spec sheet: lab/facts/customer_true_facts.json).</Empty> : (
        <Card>
          {(() => {
            const all = fs.facts ?? []
            const ok = all.filter((f) => f.status === 'confirmed').length
            return (
              <div className="mb-6 flex flex-wrap items-center gap-6">
                <ScoreGauge score={all.length ? (100 * ok) / all.length : 0} label="confirmed" tone="after" size={120} />
                <div>
                  <p className="font-display text-3xl font-semibold text-paper">{ok} of {all.length} facts confirmed</p>
                  <p className="mt-1 text-sm text-muted">Version {fs.version}. {requests.length === 0 ? 'Nothing left to ask the owner.' : `${requests.length} questions for the owner below.`}</p>
                </div>
              </div>
            )
          })()}
          <div className="grid gap-2 md:grid-cols-2">
            {(fs.facts ?? []).map((f) => {
              const ok = f.status === 'confirmed'
              return (
                <div key={f.id} title={f.source_note ? `Source: ${f.source_note}` : undefined}
                  className="flex items-start gap-3 rounded-2xl border border-line bg-raised/30 p-4 transition-colors hover:border-muted/50">
                  <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-signal/15 text-xs font-semibold text-signal">{f.id}</span>
                  <div className="min-w-0 flex-1">
                    <p className="text-xs text-muted first-letter:uppercase">{f.attribute.replace(/_/g, ' ')}</p>
                    <p className="mt-0.5 text-[15px] text-paper">{f.value}{f.unit ? ` ${f.unit}` : ''}</p>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {ok ? <Badge tone="good"><BadgeCheck size={11} aria-hidden /> Confirmed by {f.source}</Badge> : <Badge tone="warn"><CircleDashed size={11} aria-hidden /> Unconfirmed, {f.source}</Badge>}
                    </div>
                  </div>
                  {!ok && (
                    <Button variant="ghost" disabled={!canAct || !auditId || busy !== null}
                      onClick={() => void run(f.id, async () => patch({ fact_sheet: await api.confirmFact(auditId!, f.id) }))}>
                      Confirm
                    </Button>
                  )}
                </div>
              )
            })}
          </div>
        </Card>
      )}

      {requests.length > 0 && <Card>
        <h2 className="font-display text-xl font-semibold text-paper">What the owner still needs to tell us</h2>
        <p className="mt-1 text-sm text-muted">Each request comes from a diagnosed gap. Adding a fact here marks it owner-confirmed.</p>
        {(
          <div className="mt-4 grid gap-3 md:grid-cols-2">
            {requests.map((q) => (
              <form key={q.attribute} className="rounded-xl border border-line p-3.5"
                onSubmit={(e) => {
                  e.preventDefault()
                  const v = (draft[q.attribute] ?? '').trim()
                  if (!v || !auditId) return
                  void run(q.attribute, async () => {
                    patch({ fact_sheet: await api.addFact(auditId, { attribute: q.attribute, value: v, unit: q.unit ?? undefined, note: 'entered by owner in the website' }) })
                    setDraft((d) => ({ ...d, [q.attribute]: '' }))
                  })
                }}>
                <label htmlFor={`req-${q.attribute}`} className="flex items-center justify-between gap-2 text-sm text-paper">
                  {q.question}
                  {q.code && <Badge tone="signal">{q.code}</Badge>}
                </label>
                <div className="mt-2 flex gap-2">
                  <input id={`req-${q.attribute}`} value={draft[q.attribute] ?? ''} placeholder={q.unit ? `value (${q.unit})` : 'value'}
                    onChange={(e) => setDraft((d) => ({ ...d, [q.attribute]: e.target.value }))}
                    className="min-w-0 flex-1 rounded-lg border border-line bg-raised px-3 py-1.5 text-sm text-paper placeholder:text-faint focus:border-signal focus:outline-none" />
                  <Button type="submit" variant="ghost" disabled={!canAct || !auditId || busy !== null}><Plus size={14} aria-hidden /> Add</Button>
                </div>
              </form>
            ))}
          </div>
        )}
      </Card>}
    </div>
  )
}
