import { useState } from 'react'
import { Check, Copy, Download, Loader2, Wand2 } from 'lucide-react'
import { api, type Fix } from '../api/client'
import { useLab } from '../lib/store'
import { download } from '../lib/format'
import { Badge, Button, Card, Empty, Eyebrow, PageHeader, Status } from '../components/ui'
import type { ScreenId } from '../App'

export default function Fixes({ go }: { go: (s: ScreenId) => void }) {
  const { state, auditId, canAct, patch } = useLab()
  const pack = state?.fix_pack
  const [busy, setBusy] = useState<string | null>(null)
  const [err, setErr] = useState<string | null>(null)

  const generate = async () => {
    if (!auditId) return
    setBusy('gen'); setErr(null)
    try {
      const r = await api.generateFixes(auditId)
      patch({ fix_pack: r.fix_pack, reasons: r.reasons })
    } catch (e) { setErr(String(e)) } finally { setBusy(null) }
  }

  const approve = async (f: Fix, on: boolean) => {
    if (!auditId) return
    setBusy(f.id); setErr(null)
    try { patch({ fix_pack: await api.approveFix(auditId, f.id, on) }) } catch (e) { setErr(String(e)) } finally { setBusy(null) }
  }

  const approved = pack?.fixes.filter((f) => f.approved).length ?? 0
  return (
    <div className="grid gap-6">
      <PageHeader eyebrow="UI-9 · truth-locked" title="Fix pack"
        actions={<>
          <Button variant="ghost" onClick={() => void generate()} disabled={!canAct || !auditId || busy !== null}>
            {busy === 'gen' ? <Loader2 size={15} className="animate-spin" aria-hidden /> : <Wand2 size={15} aria-hidden />} {pack ? 'Regenerate' : 'Generate fixes'}
          </Button>
          {pack && <Button onClick={() => go('verify')} disabled={approved === 0}>Verify {approved} approved →</Button>}
        </>}>
        Every claim cites a confirmed fact (F#). The Claim Verifier strikes anything unsupported, and the Integrity Guard blocks manipulation. A fix can only be approved when both pass.
      </PageHeader>
      {err && <p role="alert" className="rounded-xl border border-critical/40 bg-critical/10 px-4 py-2 text-sm">{err}</p>}
      {!pack ? <Empty title="No fix pack yet">Generate one from the diagnosed reasons.</Empty> : (
        <div className="grid gap-5">
          <p className="font-mono text-xs text-faint">{pack.fixes.length} fixes · built from Fact Sheet v{pack.fact_sheet_version} · {approved} approved</p>
          {pack.fixes.map((f) => <FixCard key={f.id} f={f} busy={busy === f.id} canAct={canAct} onApprove={(on) => void approve(f, on)} />)}
        </div>
      )}
    </div>
  )
}

function FixCard({ f, busy, canAct, onApprove }: { f: Fix; busy: boolean; canAct: boolean; onApprove: (on: boolean) => void }) {
  const [copied, setCopied] = useState(false)
  const ok = Boolean(f.verifier_passed && f.guard_passed)
  const copy = async () => {
    await navigator.clipboard.writeText(f.content)
    setCopied(true)
    setTimeout(() => setCopied(false), 1500)
  }
  return (
    <Card className="p-0">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-line px-5 py-4">
        <div className="min-w-0">
          <Eyebrow>{f.id} · {f.kind.replace('_', ' ')} · stage {f.stage}</Eyebrow>
          <h2 className="mt-0.5 font-display text-lg font-semibold text-paper">{f.title}</h2>
          <p className="mt-1 max-w-2xl text-sm text-muted">{f.explanation}</p>
          <div className="mt-2 flex flex-wrap gap-1.5">
            {f.resolves?.map((c) => <Badge key={c} tone="signal">resolves {c}</Badge>)}
          </div>
        </div>
        <div className="flex flex-col items-end gap-2">
          <div className="flex gap-1.5">
            <Status ok={Boolean(f.verifier_passed)} label={f.verifier_passed ? 'Verifier passed' : 'Verifier failed'} />
            <Status ok={Boolean(f.guard_passed)} label={f.guard_passed ? 'Guard passed' : 'Guard blocked'} />
          </div>
          <Button variant={f.approved ? 'ghost' : 'primary'} disabled={!ok || !canAct || busy}
            title={ok ? undefined : 'Both the Claim Verifier and the Integrity Guard must pass before approval'}
            onClick={() => onApprove(!f.approved)}>
            {busy ? <Loader2 size={14} className="animate-spin" aria-hidden /> : f.approved ? <Check size={14} aria-hidden /> : null}
            {f.approved ? 'Approved' : 'Approve'}
          </Button>
        </div>
      </div>

      <div className="grid gap-0 lg:grid-cols-[1.4fr_1fr]">
        <div className="relative min-w-0 border-b border-line lg:border-r lg:border-b-0">
          <div className="flex items-center justify-between px-5 pt-3">
            <span className="font-mono text-[11px] text-faint">{f.filename ?? 'snippet'}</span>
            <span className="flex gap-1">
              <button type="button" onClick={() => void copy()} className="rounded-md p-1.5 text-faint hover:bg-raised hover:text-paper" aria-label="Copy">
                {copied ? <Check size={14} aria-hidden /> : <Copy size={14} aria-hidden />}
              </button>
              <button type="button" onClick={() => download(f.filename ?? `${f.id}.txt`, f.content)} className="rounded-md p-1.5 text-faint hover:bg-raised hover:text-paper" aria-label="Download">
                <Download size={14} aria-hidden />
              </button>
            </span>
          </div>
          <pre className="scroll-thin max-h-80 overflow-auto px-5 pt-2 pb-4 font-mono text-[12px] leading-relaxed whitespace-pre-wrap text-paper/90">{f.content}</pre>
        </div>
        <div className="px-5 py-4">
          <p className="mb-2 font-mono text-[11px] tracking-wider text-faint uppercase">Claims → facts</p>
          {(f.claims ?? []).length === 0 && <p className="text-xs text-faint">Deterministic fix: no prose claims.</p>}
          <ul className="space-y-2">
            {(f.claims ?? []).map((c, i) => (
              <li key={i} className="text-sm text-paper">
                {c.text}{' '}
                {(c.fact_ids ?? []).map((id) => <Badge key={id} tone="good" className="ml-0.5">{id}</Badge>)}
              </li>
            ))}
            {(f.removed_claims ?? []).map((u, i) => (
              <li key={`r${i}`} className="text-sm">
                <span className="text-faint line-through decoration-critical">{u.claim.text}</span>
                <span className="ml-1.5 text-[11px] text-critical">removed: {u.reason}</span>
              </li>
            ))}
          </ul>
          {(f.guard_findings ?? []).length > 0 && (
            <div className="mt-3 space-y-1">
              {(f.guard_findings ?? []).map((g) => <p key={g.id} className="text-xs text-critical">Guard: {g.rule} · {g.evidence}</p>)}
            </div>
          )}
        </div>
      </div>
    </Card>
  )
}
