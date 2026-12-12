import { useState } from 'react'
import { BadgeCheck, CircleDashed, Plus } from 'lucide-react'
import { api } from '../api/client'
import { useLab } from '../lib/store'
import { Badge, Button, Card, Empty, Eyebrow, PageHeader } from '../components/ui'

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
      <PageHeader eyebrow="UI-8 · truth lock" title="Fact Sheet">
        The only source a fix may cite. Scraped facts stay unconfirmed until the owner confirms them; nothing is ever inferred.
      </PageHeader>
      {err && <p role="alert" className="rounded-xl border border-critical/40 bg-critical/10 px-4 py-2 text-sm">{err}</p>}

      {!fs ? <Empty title="No Fact Sheet yet">It is created when an audit runs (owner spec sheet: lab/facts/customer_true_facts.json).</Empty> : (
        <Card>
          <div className="mb-4 flex flex-wrap items-end justify-between gap-2">
            <div>
              <Eyebrow>{fs.site_id} · version {fs.version}</Eyebrow>
              <h2 className="font-display text-xl font-semibold text-paper">
                {(fs.facts ?? []).filter((f) => f.status === 'confirmed').length} of {(fs.facts ?? []).length} facts confirmed
              </h2>
            </div>
          </div>
          <div className="grid gap-2 md:grid-cols-2">
            {(fs.facts ?? []).map((f) => {
              const ok = f.status === 'confirmed'
              return (
                <div key={f.id} className="flex items-start gap-3 rounded-xl border border-line bg-raised/40 p-3.5">
                  <span className="mt-0.5 font-mono text-[11px] text-faint">{f.id}</span>
                  <div className="min-w-0 flex-1">
                    <p className="text-sm text-paper">{f.attribute.replace(/_/g, ' ')}</p>
                    <p className="mt-0.5 text-sm text-muted">{f.value}{f.unit ? ` ${f.unit}` : ''}</p>
                    {f.source_note && <p className="mt-1 text-[11px] text-faint">source: {f.source_note}</p>}
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      <Badge>{f.source}</Badge>
                      {ok ? <Badge tone="good"><BadgeCheck size={11} aria-hidden /> confirmed</Badge> : <Badge tone="warn"><CircleDashed size={11} aria-hidden /> unconfirmed</Badge>}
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

      <Card>
        <Eyebrow>Fact requests</Eyebrow>
        <h2 className="font-display text-xl font-semibold text-paper">What the owner still needs to tell us</h2>
        <p className="mt-1 text-sm text-muted">Each request comes from a diagnosed gap. Adding a fact here marks it owner-confirmed.</p>
        {requests.length === 0 ? <p className="mt-4 text-sm text-faint">No open requests.</p> : (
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
      </Card>
    </div>
  )
}
