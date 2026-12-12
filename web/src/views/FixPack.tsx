import { useState } from 'react'
import { api, type FactSheet, type Fix, type FixPack as Pack } from '../api/client'
import { Badge, Button, Card, Empty } from '../components/ui'

function FixCard({ fix, factIds, onApprove, busy }: { fix: Fix; factIds: Set<string>; onApprove?: (id: string, v: boolean) => void; busy: boolean }) {
  const ok = fix.verifier_passed && fix.guard_passed
  const [copied, setCopied] = useState(false)
  return (
    <Card title={fix.title} subtitle={`${fix.stage} stage · ${fix.kind}${fix.filename ? ` · ${fix.filename}` : ''}`}
      right={<div className="flex flex-col items-end gap-1">
        <Badge tone={fix.verifier_passed ? 'green' : 'red'}>{fix.verifier_passed ? '✓ truth-locked' : '✗ verifier'}</Badge>
        <Badge tone={fix.guard_passed ? 'green' : 'red'}>{fix.guard_passed ? '✓ guard clean' : '✗ guard'}</Badge>
      </div>}>
      <p className="text-sm text-slate-600">{fix.explanation}</p>
      {fix.resolves && fix.resolves.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-1">{fix.resolves.map((c) => <Badge key={c} tone="blue">resolves {c}</Badge>)}</div>
      )}
      {fix.claims && fix.claims.length > 0 ? (
        <ul className="mt-3 space-y-1.5 text-sm">
          {fix.claims.map((c, i) => (
            <li key={i} className="flex flex-wrap items-baseline gap-1.5">
              <span>{c.text}</span>
              {(c.fact_ids ?? []).map((f) => <Badge key={f} tone={factIds.has(f) ? 'green' : 'red'} title="Cited fact from the Fact Sheet">{f}</Badge>)}
            </li>
          ))}
        </ul>
      ) : (
        <pre className="mt-3 max-h-48 overflow-auto rounded-lg bg-slate-900 p-3 text-xs text-slate-100">{fix.content}</pre>
      )}
      {fix.removed_claims && fix.removed_claims.length > 0 && (
        <div className="mt-3 rounded-lg bg-rose-50 p-3 text-xs">
          <p className="font-semibold text-rose-700">Removed by the Claim Verifier</p>
          {fix.removed_claims.map((u, i) => <p key={i}><s>{u.claim.text}</s> — {u.reason}</p>)}
        </div>
      )}
      {fix.guard_findings && fix.guard_findings.length > 0 && (
        <div className="mt-3 rounded-lg bg-rose-50 p-3 text-xs text-rose-700">{fix.guard_findings.map((g) => <p key={g.id}>{g.rule}: {g.evidence}</p>)}</div>
      )}
      <div className="mt-4 flex items-center gap-2">
        {onApprove && (fix.approved
          ? <Button variant="secondary" disabled={busy} onClick={() => onApprove(fix.id, false)}>✓ Approved (undo)</Button>
          : <Button disabled={!ok || busy} title={ok ? '' : 'Only fixes that pass the Verifier and Guard can be approved'} onClick={() => onApprove(fix.id, true)}>Approve</Button>)}
        <Button variant="ghost" onClick={() => { void navigator.clipboard.writeText(fix.content); setCopied(true) }}>{copied ? 'Copied' : 'Copy'}</Button>
      </div>
    </Card>
  )
}

export default function FixPackView({ auditId, factSheet, pack, mock, onChange }: {
  auditId: string | undefined; factSheet: FactSheet | null | undefined; pack: Pack | null | undefined; mock: boolean
  onChange: () => void
}) {
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const facts = factSheet?.facts ?? []
  const confirmed = new Set(facts.filter((f) => f.status === 'confirmed').map((f) => f.id))

  const run = async (fn: () => Promise<unknown>) => {
    setBusy(true); setErr(null)
    try { await fn(); onChange() } catch (e) { setErr(String(e)) } finally { setBusy(false) }
  }

  return (
    <div className="space-y-6">
      <Card title="Fact Sheet" subtitle="Owner-confirmed facts: the only source generated copy may use (truth-lock)"
        right={auditId && !mock ? <Button disabled={busy} onClick={() => run(() => api.generateFixes(auditId))}>{pack ? 'Regenerate Fix pack' : 'Generate Fix pack'}</Button> : undefined}>
        {facts.length ? (
          <table className="w-full text-left text-sm">
            <thead className="text-xs uppercase text-slate-500"><tr><th className="py-1">ID</th><th>Attribute</th><th>Value</th><th>Source</th><th>Status</th></tr></thead>
            <tbody className="divide-y divide-slate-100">
              {facts.map((f) => (
                <tr key={f.id}>
                  <td className="py-1.5 font-mono text-xs">{f.id}</td>
                  <td>{f.attribute.replaceAll('_', ' ')}</td>
                  <td className="font-medium">{f.value}{f.unit ? ` ${f.unit}` : ''}</td>
                  <td><Badge title={f.source_note}>{f.source}</Badge></td>
                  <td>{f.status === 'confirmed' ? <Badge tone="green">confirmed</Badge>
                    : <button type="button" className="text-xs font-semibold text-indigo-700 hover:underline" disabled={busy || mock || !auditId}
                      onClick={() => auditId && run(() => api.confirmFact(auditId, f.id))}>Confirm</button>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : <Empty>No facts yet.</Empty>}
        {err && <p className="mt-3 text-sm text-rose-600">{err}</p>}
      </Card>

      {pack?.fixes.length ? (
        <div className="grid gap-4 lg:grid-cols-2">
          {pack.fixes.map((f) => (
            <FixCard key={f.id} fix={f} factIds={confirmed} busy={busy}
              onApprove={!mock && auditId ? (id, v) => run(() => api.approveFix(auditId, id, v)) : undefined} />
          ))}
        </div>
      ) : <Empty>No Fix pack yet. Generate it from the diagnosed reasons.</Empty>}
    </div>
  )
}
