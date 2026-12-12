import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { EyeOff, Monitor, Bot } from 'lucide-react'
import clsx from 'clsx'
import { api, type Extraction } from '../api/client'
import { useLab } from '../lib/store'
import { Badge, Card, Empty, PageHeader, Status } from '../components/ui'

const norm = (s: string) => s.toLowerCase().replace(/,(\d{3})/g, '$1').replace(/\s+/g, ' ')

function highlight(text: string, needles: string[]): ReactNode[] {
  const valid = needles.filter((n) => n.length >= 3)
  if (!valid.length) return [text]
  const esc = valid.map((n) => n.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))
  const re = new RegExp(`(${esc.join('|')})`, 'gi')
  return text.split(re).map((part, i) => (i % 2 === 1 ? <mark key={i} className="fact-hit">{part}</mark> : part))
}

export default function AgentEye() {
  const { state, auditId, source, lab } = useLab()
  const sites = (lab?.sites ?? state?.audit_before?.sites ?? []).filter((s, i, arr) => arr.findIndex((x) => x.id === s.id) === i)
  const [site, setSite] = useState('customer')
  const [rows, setRows] = useState<Extraction[]>([])
  const [mode, setMode] = useState<string>('raw')
  const [url, setUrl] = useState<string>('')
  const [err, setErr] = useState<string | null>(null)

  useEffect(() => {
    if (!auditId || source === 'mock') return
    setErr(null)
    api.extractions(auditId, site).then((r) => {
      setRows(r)
      setUrl(r[0]?.url ?? '')
    }).catch((e) => { setRows([]); setErr(String(e)) })
  }, [auditId, site, source])

  const facts = useMemo(() => (state?.fact_sheet?.facts ?? []).filter((f) => f.status === 'confirmed'), [state])
  const pages = [...new Set(rows.map((r) => r.url))]
  const modes = [...new Set(rows.map((r) => r.mode))]
  const cur = rows.find((r) => r.url === url && r.mode === mode) ?? rows.find((r) => r.url === url)
  const allText = norm(rows.filter((r) => r.mode === (cur?.mode ?? mode)).map((r) => r.text).join(' '))
  const factStatus = facts.map((f) => ({ f, seen: allText.includes(norm(f.value)) }))
  const base = sites.find((s) => s.id === site)?.base_url
  const iframeSrc = url || base

  return (
    <div className="grid gap-6">
      <PageHeader eyebrow="UI-6" title="Agent-eye view">
        Left: what a person sees. Right: what an AI agent actually extracts. Facts the agent can read are highlighted; facts it can't are listed underneath.
      </PageHeader>

      <div className="flex flex-wrap items-center gap-2">
        {sites.map((s) => (
          <button key={s.id} type="button" onClick={() => setSite(s.id)}
            className={clsx('rounded-xl border px-3 py-1.5 text-sm', site === s.id ? 'border-signal bg-signal/10 text-paper' : 'border-line text-muted hover:text-paper')}>
            {s.name}
          </button>
        ))}
      </div>

      {source === 'mock' || !auditId ? <Empty title="Needs a real audit">Extractions are saved per audit; switch Mock off and run (or load) a real audit.</Empty> : err ? (
        <Empty title="No extractions for this site">{err}</Empty>
      ) : (
        <>
          <div className="flex flex-wrap items-center gap-2">
            <select value={url} onChange={(e) => setUrl(e.target.value)} aria-label="Page"
              className="max-w-full rounded-xl border border-line bg-raised px-3 py-1.5 font-mono text-xs text-paper">
              {pages.map((p) => <option key={p} value={p}>{p}</option>)}
            </select>
            <div className="inline-flex rounded-xl border border-line bg-raised p-0.5" role="group" aria-label="Extraction mode">
              {modes.map((m) => (
                <button key={m} type="button" aria-pressed={mode === m} onClick={() => setMode(m)}
                  className={clsx('rounded-lg px-3 py-1 font-mono text-xs', mode === m ? 'bg-panel text-paper' : 'text-faint')}>{m}</button>
              ))}
            </div>
          </div>

          <div className="grid gap-4 xl:grid-cols-2">
            <Card className="p-0">
              <p className="flex items-center gap-2 border-b border-line px-4 py-2.5 text-xs text-muted"><Monitor size={14} aria-hidden /> Human view</p>
              <p className="px-4 pt-2 text-[11px] text-faint">Blank? Start the Lab sites: <code className="font-mono">python -m lab.server</code></p>
              {iframeSrc ? <iframe title="Human view of the Lab page" src={iframeSrc} className="mt-2 h-[540px] w-full rounded-b-2xl bg-white" sandbox="allow-same-origin allow-scripts" /> : null}
            </Card>
            <Card className="p-0">
              <p className="flex items-center gap-2 border-b border-line px-4 py-2.5 text-xs text-muted"><Bot size={14} aria-hidden /> Agent view · {cur?.mode ?? mode}</p>
              <pre className="scroll-thin h-[560px] overflow-auto px-4 py-3 font-mono text-[12px] leading-relaxed whitespace-pre-wrap text-paper/90">
                {cur ? highlight(cur.text, facts.map((f) => f.value)) : 'No extraction for this page in this mode.'}
              </pre>
            </Card>
          </div>

          <Card>
            <h2 className="mb-3 font-display text-lg font-semibold text-paper">Confirmed facts across all {cur?.mode ?? mode} pages</h2>
            <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
              {factStatus.map(({ f, seen }) => (
                <div key={f.id} className={clsx('rounded-xl border p-3', seen ? 'border-line' : 'border-critical/40 bg-critical/5')}>
                  <p className="flex items-center justify-between gap-2">
                    <span className="text-sm text-paper">{f.attribute.replace(/_/g, ' ')}</span>
                    {seen ? <Status ok label="visible" /> : <Badge tone="critical"><EyeOff size={11} aria-hidden /> invisible</Badge>}
                  </p>
                  <p className="mt-1 text-xs text-muted">{f.value}</p>
                </div>
              ))}
            </div>
          </Card>
        </>
      )}
    </div>
  )
}
