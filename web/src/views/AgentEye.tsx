import { useEffect, useState } from 'react'
import { api, type AuditResult, type Extraction } from '../api/client'
import { Badge, Card, Empty } from '../components/ui'

export default function AgentEye({ audit, mock }: { audit: AuditResult | null | undefined; mock: boolean }) {
  const [ex, setEx] = useState<Extraction[]>([])
  const [mode, setMode] = useState<'raw' | 'a11y' | 'rendered'>('raw')
  const [url, setUrl] = useState<string>('')

  useEffect(() => {
    if (!audit || mock) return
    api.extractions(audit.audit_id, 'customer').then((x) => { setEx(x); setUrl(x[0]?.url ?? audit.customer_url) }).catch(() => setEx([]))
  }, [audit, mock])

  if (!audit) return <Empty>No audit yet.</Empty>
  const urls = [...new Set(ex.map((e) => e.url))]
  const current = ex.find((e) => e.url === url && e.mode === mode)
  const flagged = audit.read?.flagged ?? []
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3 text-sm">
        <select className="rounded-lg border border-slate-300 px-2 py-1.5" value={url} onChange={(e) => setUrl(e.target.value)} aria-label="Page">
          {(urls.length ? urls : [audit.customer_url]).map((u) => <option key={u}>{u}</option>)}
        </select>
        {(['raw', 'a11y', 'rendered'] as const).map((m) => (
          <button key={m} type="button" onClick={() => setMode(m)}
            className={`rounded-lg px-3 py-1.5 font-medium ${mode === m ? 'bg-indigo-600 text-white' : 'bg-white ring-1 ring-slate-300'}`}>
            {m === 'raw' ? 'Raw HTML text' : m === 'a11y' ? 'Accessibility tree' : 'Rendered text'}
          </button>
        ))}
      </div>
      {flagged.length > 0 && (
        <div className="flex flex-wrap gap-2">{flagged.map((f) => <Badge key={f.fact_id + f.reason} tone="red" title={f.evidence}>{f.fact_id}: {f.reason.replace('_', ' ')}</Badge>)}</div>
      )}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="What a human sees">
          <iframe title="Human view" src={url || audit.customer_url} className="h-[480px] w-full rounded-lg border border-slate-200" />
        </Card>
        <Card title="What an agent reads" subtitle={mock ? 'Mock mode: run a real audit to see extractions' : `${mode} extraction`}>
          <pre className="h-[480px] overflow-auto whitespace-pre-wrap rounded-lg bg-slate-900 p-3 text-xs text-slate-100">{current?.text ?? 'No extraction for this page/mode.'}</pre>
        </Card>
      </div>
    </div>
  )
}
