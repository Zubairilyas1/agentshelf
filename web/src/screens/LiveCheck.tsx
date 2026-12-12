import { useState } from 'react'
import { Loader2 } from 'lucide-react'
import { api, type LiveCheckResult } from '../api/client'
import { Badge, Button, Card, PageHeader, type Tone } from '../components/ui'

const TONE: Record<string, Tone> = { pass: 'good', warn: 'warn', fail: 'critical', info: 'neutral' }

export default function LiveCheck() {
  const [url, setUrl] = useState('https://zellbury.com/collections/women-bags?page=1')
  const [res, setRes] = useState<LiveCheckResult | null>(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)

  const run = async () => {
    setBusy(true); setErr(null); setRes(null)
    try { setRes(await api.liveCheck(url)) } catch (e) { setErr(String(e)) } finally { setBusy(false) }
  }

  return (
    <div className="space-y-6">
      <PageHeader title="Live site check">
        Passive check of any public page: robots.txt, one honest fetch, structured data and the Firewall-Safe scan.
        It never bypasses bot protection and never clicks, submits or buys.
      </PageHeader>
      <Card>
        <div className="flex flex-col gap-3 sm:flex-row">
          <input className="flex-1 rounded-lg border border-line bg-transparent px-3 py-2 font-mono text-sm" value={url}
            onChange={(e) => setUrl(e.target.value)} aria-label="Website URL" placeholder="https://example.com/products" />
          <Button onClick={run} disabled={busy || !url.trim()}>
            {busy ? <><Loader2 size={16} className="animate-spin" aria-hidden /> Checking…</> : 'Check site'}
          </Button>
        </div>
        {err && <p className="mt-3 text-sm text-critical">{err}</p>}
      </Card>
      {res && (
        <Card>
          <div className="flex flex-wrap items-baseline justify-between gap-3">
            <div>
              <p className="font-mono text-xs text-faint">{res.url}</p>
              <p className="mt-1 text-3xl font-bold">{res.score}<span className="text-base font-normal text-faint"> / 100 agent-readiness (indicative)</span></p>
            </div>
            {res.agent_blocked
              ? <Badge tone="critical">AI agents blocked (HTTP {res.http_status})</Badge>
              : <Badge tone={res.http_status === 200 ? 'good' : 'warn'}>HTTP {res.http_status} · {res.total_ms} ms</Badge>}
          </div>
          <ul className="mt-5 divide-y divide-line">
            {res.checks.map((c, i) => (
              <li key={i} className="flex flex-col gap-1 py-3 sm:flex-row sm:items-start sm:gap-4">
                <Badge tone={TONE[c.status]} className="w-14 justify-center">{c.status}</Badge>
                <div className="flex-1">
                  <p className="font-semibold">{c.name} <span className="font-mono text-xs text-faint">{c.stage}</span></p>
                  <p className="text-sm text-muted">{c.detail}</p>
                  {c.fix && <p className="mt-1 text-sm">Fix: {c.fix}</p>}
                </div>
              </li>
            ))}
          </ul>
          <p className="mt-4 text-xs text-faint">{res.note}</p>
        </Card>
      )}
    </div>
  )
}
