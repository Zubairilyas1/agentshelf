import { useState, type ReactNode } from 'react'
import { ChevronDown, ShieldCheck } from 'lucide-react'
import { AnimatePresence, motion } from 'motion/react'
import clsx from 'clsx'
import { useLab } from '../lib/store'
import { STAGES, STAGE_META, ciText, pct, type S, type StageId } from '../lib/format'
import { Badge, Card, Empty, PageHeader, Status, Table, ViewToggle } from '../components/ui'
import { ModelAwrChart, type ModelRow } from '../components/charts'

function Section({ id, open, onToggle, rate, children }: {
  id: StageId; open: boolean; onToggle: () => void; rate: S['Rate'] | null | undefined; children: ReactNode
}) {
  const m = STAGE_META[id]
  return (
    <Card className="p-0">
      <button type="button" onClick={onToggle} aria-expanded={open}
        className="flex w-full items-center gap-4 px-5 py-4 text-left">
        <span className="font-display text-3xl font-semibold text-faint">0{m.n}</span>
        <span className="flex-1">
          <span className="block font-display text-lg font-semibold text-paper">{m.label}</span>
          <span className="text-xs text-muted">{m.question}</span>
        </span>
        <span className="text-right">
          <span className="block font-mono text-lg tabular text-paper">{rate ? pct(rate.rate) : <span className="text-sm text-faint">not measured</span>}</span>
          {rate && <span className="font-mono text-[10px] text-faint">{rate.numerator}/{rate.denominator} · {ciText(rate)}</span>}
        </span>
        <ChevronDown size={18} className={clsx('text-faint transition-transform', open && 'rotate-180')} aria-hidden />
      </button>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden">
            <div className="border-t border-line px-5 py-5">{children}</div>
          </motion.div>
        )}
      </AnimatePresence>
    </Card>
  )
}

export default function Stages() {
  const { state } = useLab()
  const [open, setOpen] = useState<Set<StageId>>(new Set(['search']))
  const a = state?.audit_before
  if (!a) return <><PageHeader eyebrow="UI-5" title="Stage detail" /><Empty title="No audit loaded" /></>
  const rates = a.score?.stage_rates ?? {}
  const toggle = (s: StageId) => setOpen((p) => { const n = new Set(p); if (n.has(s)) n.delete(s); else n.add(s); return n })
  const body: Record<StageId, ReactNode> = {
    search: <SearchDetail r={a.search} />,
    fetch: <FetchDetail r={a.fetch} />,
    read: <ReadDetail r={a.read} />,
    choose: <ChooseDetail r={a.choose_verification ?? a.choose_diagnosis} />,
    act: <ActDetail r={a.act} />,
  }
  return (
    <div className="grid gap-4">
      <PageHeader eyebrow="UI-5 · evidence" title="Stage detail">
        Every number on the funnel, opened up: the queries, probes, fact checks, choices and browser steps behind it.
      </PageHeader>
      {STAGES.map((s) => (
        <Section key={s} id={s} open={open.has(s)} onToggle={() => toggle(s)} rate={rates[s]}>{body[s]}</Section>
      ))}
    </div>
  )
}

const NotMeasured = () => <p className="text-sm text-faint">Not measured in this audit.</p>

function SearchDetail({ r }: { r?: S['SearchStageResult'] | null }) {
  if (!r) return <NotMeasured />
  const crawlers = Object.keys(r.crawl[0]?.allowed_home ?? {})
  return (
    <div className="grid gap-6">
      <div>
        <h3 className="mb-2 text-sm font-semibold text-paper">Agent queries and top-{r.k} hits</h3>
        <div className="grid gap-2 md:grid-cols-2">
          {r.queries.map((q, i) => (
            <div key={i} className="rounded-xl border border-line bg-raised/40 p-3">
              <p className="font-mono text-[11px] text-faint">{q.task_id} · {r.per_task_found[q.task_id] ? 'found' : 'not found'}</p>
              <p className="mt-0.5 text-sm text-paper">“{q.query}”</p>
              <ol className="mt-2 space-y-0.5">
                {q.hits.map((h) => (
                  <li key={h.url} className={clsx('flex gap-2 font-mono text-xs', h.site_id === 'customer' ? 'text-signal' : 'text-muted')}>
                    <span className="text-faint">#{h.rank}</span><span className="truncate">{h.url}</span>
                    {h.site_id === 'customer' && <span className="ml-auto shrink-0">← you</span>}
                  </li>
                ))}
              </ol>
            </div>
          ))}
        </div>
      </div>
      <div>
        <h3 className="mb-2 text-sm font-semibold text-paper">robots.txt and sitemap, per AI crawler</h3>
        <Table head={['Site', ...crawlers, 'Sitemap']} caption="Crawl access">
          {r.crawl.map((c) => (
            <tr key={c.site_id}>
              <td className="font-mono text-xs">{c.site_id}</td>
              {crawlers.map((cr) => {
                const blocked = c.blocked_paths[cr] ?? []
                const ok = c.allowed_home[cr] && blocked.length === 0
                return <td key={cr}><Status ok={ok} warn={c.allowed_home[cr]} label={ok ? 'allowed' : c.allowed_home[cr] ? `${blocked.length} blocked` : 'blocked'} /></td>
              })}
              <td><Status ok={c.sitemap_valid} label={c.sitemap_present ? (c.sitemap_valid ? `${c.sitemap_url_count} urls` : 'invalid') : 'none'} /></td>
            </tr>
          ))}
        </Table>
      </div>
    </div>
  )
}

function FetchDetail({ r }: { r?: S['FetchStageResult'] | null }) {
  if (!r) return <NotMeasured />
  return (
    <div className="grid gap-4">
      {r.ua_diff_urls && r.ua_diff_urls.length > 0 && (
        <div className="rounded-xl border border-critical/40 bg-critical/10 p-3 text-sm">
          <p className="font-semibold text-paper">Different content for AI agents (possible cloaking)</p>
          <ul className="mt-1 font-mono text-xs text-muted">{r.ua_diff_urls.map((u) => <li key={u}>{u}</li>)}</ul>
        </div>
      )}
      <Table head={['Site', 'URL', 'UA', 'Status', 'TTFB', 'Total', 'Challenge']} caption="Fetch probes">
        {r.probes.map((p, i) => (
          <tr key={i}>
            <td className="font-mono text-xs">{p.site_id}</td>
            <td className="max-w-[260px] truncate font-mono text-xs text-muted">{p.url}</td>
            <td><Badge>{p.ua_label}</Badge></td>
            <td><Status ok={p.status >= 200 && p.status < 300} label={String(p.status || 'error')} /></td>
            <td className="font-mono text-xs tabular">{p.ttfb_ms} ms</td>
            <td className="font-mono text-xs tabular">{p.total_ms} ms</td>
            <td>{p.challenge ? <Status ok={false} label="challenge" /> : <span className="text-faint">—</span>}</td>
          </tr>
        ))}
      </Table>
    </div>
  )
}

function ReadDetail({ r }: { r?: S['ReadStageResult'] | null }) {
  const { state } = useLab()
  if (!r) return <NotMeasured />
  const facts = new Map((state?.fact_sheet?.facts ?? []).map((f) => [f.id, f]))
  const modes = Object.keys(r.coverage_by_mode)
  const ids = [...new Set(r.checks.map((c) => c.fact_id))]
  const cell = (fid: string, mode: string) => r.checks.find((c) => c.fact_id === fid && c.mode === mode)
  return (
    <div className="grid gap-6">
      <div className="flex flex-wrap gap-2">
        {modes.map((m) => <Badge key={m}>{m}: {pct(r.coverage_by_mode[m].rate)}</Badge>)}
      </div>
      <Table head={['Fact', 'Value', ...modes]} caption="Fact by mode grid">
        {ids.map((fid) => {
          const f = facts.get(fid)
          return (
            <tr key={fid}>
              <td><span className="font-mono text-xs text-faint">{fid}</span> <span className="text-paper">{f?.attribute.replace(/_/g, ' ') ?? ''}</span></td>
              <td className="max-w-[220px] text-xs text-muted">{f?.value ?? ''}</td>
              {modes.map((m) => {
                const c = cell(fid, m)
                return <td key={m} title={c?.answer}>{c ? <Status ok={c.answered_correctly} label={c.answered_correctly ? 'read' : 'missed'} /> : <span className="text-faint">—</span>}</td>
              })}
            </tr>
          )
        })}
      </Table>
      <div className="grid gap-4 md:grid-cols-2">
        <div>
          <h3 className="mb-2 text-sm font-semibold text-paper">Flagged facts</h3>
          {r.flagged.length === 0 ? <p className="text-sm text-faint">None.</p> : (
            <ul className="space-y-1.5">
              {r.flagged.map((f, i) => (
                <li key={i} className="rounded-lg border border-line p-2.5 text-sm">
                  <Badge tone="warn">{f.reason.replace('_', '-')}</Badge> <span className="font-mono text-xs text-faint">{f.fact_id}</span>
                  <p className="mt-1 text-xs text-muted">{f.evidence}</p>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div>
          <h3 className="mb-2 flex items-center gap-2 text-sm font-semibold text-paper"><ShieldCheck size={14} aria-hidden /> JSON-LD</h3>
          <div className="space-y-2 rounded-lg border border-line p-3 text-sm">
            <p className="flex gap-2"><Status ok={r.jsonld.present} label={r.jsonld.present ? 'present' : 'missing'} /> <Status ok={r.jsonld.valid} label={r.jsonld.valid ? 'valid' : 'invalid'} /></p>
            {r.jsonld.types && r.jsonld.types.length > 0 && <p className="text-xs text-muted">Types: {r.jsonld.types.join(', ')}</p>}
            {r.jsonld.missing_props && r.jsonld.missing_props.length > 0 && <p className="text-xs text-muted">Missing: {r.jsonld.missing_props.join(', ')}</p>}
            {r.jsonld.conflicts?.map((c, i) => <p key={i} className="text-xs text-critical">Conflict: {c}</p>)}
          </div>
        </div>
      </div>
    </div>
  )
}

function ChooseDetail({ r }: { r?: S['ChooseStageResult'] | null }) {
  const [table, setTable] = useState(false)
  if (!r) return <NotMeasured />
  const rows: ModelRow[] = r.per_model.map((m) => ({
    model: m.model, awr: m.rate.rate, n: m.rate.denominator,
    err: [Math.max(0, m.rate.rate - m.rate.ci_low), Math.max(0, m.rate.ci_high - m.rate.rate)],
  }))
  const sample = r.runs.find((x) => x.decision)
  return (
    <div className="grid gap-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap gap-2">
          <Badge tone="signal">AWR {pct(r.awr, 1)}</Badge>
          <Badge>fair share {pct(r.fair_share)}</Badge>
          <Badge tone={Math.abs(r.position_bias_index) > 0.2 ? 'warn' : 'neutral'}>position bias {r.position_bias_index.toFixed(2)}</Badge>
          <Badge>{r.split} split · {r.phase}</Badge>
        </div>
        <ViewToggle table={table} onChange={setTable} />
      </div>
      {table ? (
        <Table head={['Model', 'Win rate', '95% CI', 'Valid runs', 'Invalid']} caption="Per-model win rate">
          {r.per_model.map((m) => (
            <tr key={m.model}><td className="font-mono text-xs">{m.model} <span className="text-faint">{m.model_id}</span></td>
              <td className="font-mono">{pct(m.rate.rate, 1)}</td><td className="font-mono text-xs">{pct(m.rate.ci_low)}–{pct(m.rate.ci_high)}</td>
              <td className="font-mono">{m.rate.denominator}</td><td className="font-mono">{m.n_invalid ?? 0}</td></tr>
          ))}
        </Table>
      ) : <ModelAwrChart rows={rows} fairShare={r.fair_share} />}
      {sample?.decision && (
        <div className="rounded-xl border border-line bg-raised/40 p-4 text-sm">
          <p className="font-mono text-[11px] text-faint">Sample decision · {sample.model} · task {sample.task_id} · shelf order is shuffled and anonymised</p>
          <p className="mt-1 text-paper">Chose <b>{sample.chosen_site_id ?? sample.decision.chosen_id}</b> · confidence {pct(sample.decision.confidence)}</p>
          {sample.decision.decisive_factors && sample.decision.decisive_factors.length > 0 && (
            <ul className="mt-2 list-disc pl-5 text-xs text-muted">{sample.decision.decisive_factors.map((d, i) => <li key={i}>{d}</li>)}</ul>
          )}
        </div>
      )}
    </div>
  )
}

function ActDetail({ r }: { r?: S['ActStageResult'] | null }) {
  const [run, setRun] = useState(0)
  if (!r) return <NotMeasured />
  const cur = r.runs[run]
  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap gap-2">
        {Object.entries(r.failures).map(([k, v]) => <Badge key={k} tone="warn">{k.replace(/_/g, ' ')} × {v}</Badge>)}
      </div>
      <div className="flex flex-wrap gap-1.5">
        {r.runs.map((x, i) => (
          <button key={x.id} type="button" onClick={() => setRun(i)}
            className={clsx('rounded-lg border px-2.5 py-1 font-mono text-[11px]', i === run ? 'border-signal text-paper' : 'border-line text-faint')}>
            {x.model} #{x.trial} {x.success ? '✓' : x.safety_stopped ? '■' : '✗'}
          </button>
        ))}
      </div>
      {cur && (
        <div className="rounded-xl border border-line p-4">
          <p className="mb-3 flex flex-wrap gap-2 text-sm">
            <Status ok={cur.success} label={cur.success ? 'reached review step' : 'did not finish'} />
            {cur.safety_stopped && <Badge tone="good">safety stop before irreversible action</Badge>}
            {cur.failure_class && <Badge tone="warn">{cur.failure_class.replace(/_/g, ' ')}</Badge>}
          </p>
          <ol className="relative space-y-3 border-l border-line pl-5">
            {cur.steps.map((s) => (
              <li key={s.n} className="relative">
                <span className="absolute top-1 -left-[25px] h-2.5 w-2.5 rounded-full border-2 border-panel bg-signal" aria-hidden />
                <p className="font-mono text-xs text-paper">{s.n}. {s.action} <span className="text-muted">{s.target}</span>{s.value ? <span className="text-faint"> = “{s.value}”</span> : null}</p>
                {s.rationale && <p className="text-xs text-muted">{s.rationale}</p>}
                {s.error && <p className="text-xs text-critical">{s.error}</p>}
              </li>
            ))}
          </ol>
        </div>
      )}
    </div>
  )
}
