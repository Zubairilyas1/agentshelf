import { lazy, Suspense, useState } from 'react'
import { ArrowRight, FlaskConical, Layers } from 'lucide-react'
import { useLab } from '../lib/store'
import { STAGES, STAGE_META, ciText, pct, siteLabel } from '../lib/format'
import { Badge, Button, Card, Empty, Eyebrow, Table, Tip, ViewToggle } from '../components/ui'
import { ScoreGauge, WinsChart, type WinRow } from '../components/charts'
import type { ScreenId } from '../App'

const Funnel3D = lazy(() => import('../components/Funnel3D'))

export default function Overview({ go }: { go: (s: ScreenId) => void }) {
  const { state, loading, load, lab } = useLab()
  const [table, setTable] = useState(false)
  const a = state?.audit_before
  const after = state?.audit_after

  if (!a) {
    return (
      <div className="grid gap-6">
        <Hero />
        <Empty title={loading ? 'Loading saved results…' : 'No audit yet'}>
          {!loading && (
            <>
              <p>Run a before-audit against the Lab clinic, or explore the interface with clearly labelled mock data.</p>
              <div className="mt-4 flex justify-center gap-2">
                <Button onClick={() => go('run')}><FlaskConical size={15} aria-hidden /> Run an audit</Button>
                <Button variant="ghost" onClick={() => void load('mock')}>Load mock data</Button>
              </div>
            </>
          )}
        </Empty>
      </div>
    )
  }

  const rates = a.score?.stage_rates ?? {}
  const tiers = STAGES.map((s) => ({ stage: s, rate: rates[s]?.rate ?? null }))
  const choose = a.choose_verification ?? a.choose_diagnosis
  const names = new Map((lab?.sites ?? a.sites).map((s) => [s.id, s.name]))
  const wins: WinRow[] = choose
    ? Object.entries(choose.wins_by_site).map(([site, n]) => ({
      site, wins: n, customer: site === 'customer', label: site === 'customer' ? 'You' : siteLabel(site).replace('Competitor ', 'Comp '),
    })).sort((x, y) => Number(y.customer) - Number(x.customer) || y.wins - x.wins)
    : []
  const customerName = names.get('customer') ?? 'your site'
  const top = (state?.reasons ?? []).slice(0, 3)

  return (
    <div className="grid gap-6">
      <Card className="overflow-hidden p-0">
        <div className="grid gap-2 p-6 lg:grid-cols-[1fr_1.15fr] lg:p-8">
          <div className="flex flex-col justify-between gap-6">
            <div>
              <Eyebrow>Audit {a.audit_id} · {a.status.toLowerCase()}</Eyebrow>
              <h1 className="mt-2 font-display text-4xl leading-[1.05] font-semibold tracking-tight text-paper sm:text-5xl">
                Can AI agents find, read, choose <span className="text-signal">and book</span> {customerName}?
              </h1>
              <p className="mt-3 max-w-lg text-[15px] leading-relaxed text-muted">
                Five stages, measured with real models against a closed Lab of fictional clinics. Each number carries its
                sample size and confidence interval; stages we could not measure say so.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-6">
              <ScoreGauge score={a.score?.score ?? null} label={after ? 'score before' : 'AgentRank score'} tone={after ? 'before' : 'signal'} />
              {after?.score && <ArrowRight className="text-faint" aria-hidden />}
              {after?.score && <ScoreGauge score={after.score.score} label="score after" tone="after" />}
              <div className="space-y-1">
                <p className="flex items-center gap-1.5 font-mono text-[10px] tracking-[0.16em] text-faint uppercase">
                  Funnel yield <Tip text="Product of the measured stage rates: the share of agent journeys that survive every stage." />
                </p>
                <p className="font-display text-3xl font-semibold tabular text-paper">{pct(a.score?.funnel_yield ?? null, 1)}</p>
                {after?.score && <p className="font-mono text-xs text-muted">after: <span className="text-after">{pct(after.score.funnel_yield, 1)}</span></p>}
              </div>
            </div>
          </div>
          <Suspense fallback={<div className="h-80 animate-pulse rounded-2xl bg-raised/40" />}>
            <Funnel3D tiers={tiers} />
          </Suspense>
        </div>
      </Card>

      {/* stage strip */}
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
        {STAGES.map((s) => {
          const r = rates[s]
          const m = STAGE_META[s]
          return (
            <Card key={s} tilt className="flex flex-col gap-2 p-4">
              <div className="flex items-center justify-between">
                <span className="font-mono text-[11px] text-faint">0{m.n} · {m.label.toUpperCase()}</span>
                <Tip text={m.tip} />
              </div>
              <p className="font-display text-3xl font-semibold tabular text-paper">
                {r ? pct(r.rate) : <span className="text-lg text-faint">not measured</span>}
              </p>
              <p className="text-xs text-muted">{m.metric}</p>
              {r && (
                <p className="font-mono text-[11px] text-faint">
                  {r.numerator}/{r.denominator} · {ciText(r)}
                </p>
              )}
              {r?.preliminary && <Badge tone="warn" className="w-fit">preliminary · n &lt; 30</Badge>}
            </Card>
          )
        })}
      </div>

      <div className="grid gap-6 xl:grid-cols-[1.3fr_1fr]">
        <Card>
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div>
              <Eyebrow>Stage 4 · competitor comparison</Eyebrow>
              <h2 className="font-display text-xl font-semibold text-paper">Who the agents picked</h2>
            </div>
            <ViewToggle table={table} onChange={setTable} />
          </div>
          {!choose ? <p className="text-sm text-faint">Choose was not measured in this audit.</p> : table ? (
            <Table head={['Site', 'Name', 'Times chosen']} caption="Choose wins by site">
              {wins.map((w) => (
                <tr key={w.site}><td className="font-mono">{w.site}{w.customer && ' (you)'}</td><td>{names.get(w.site) ?? '—'}</td><td className="font-mono">{w.wins}</td></tr>
              ))}
            </Table>
          ) : <WinsChart rows={wins} />}
          {choose && (
            <p className="mt-2 font-mono text-[11px] text-faint">
              {choose.split} split · {choose.n_options} options on the shelf · fair share {pct(choose.fair_share)} · position bias {choose.position_bias_index.toFixed(2)}
            </p>
          )}
        </Card>

        <Card>
          <Eyebrow>Diagnosis</Eyebrow>
          <h2 className="font-display text-xl font-semibold text-paper">Biggest leaks</h2>
          <ol className="mt-3 space-y-2">
            {top.length === 0 && <li className="text-sm text-faint">No reasons computed yet.</li>}
            {top.map((r, i) => (
              <li key={r.code} className="flex items-start gap-3 rounded-xl border border-line bg-raised/50 p-3">
                <span className="font-display text-2xl leading-none font-semibold text-faint">{i + 1}</span>
                <div className="min-w-0 flex-1">
                  <p className="text-sm text-paper"><Badge tone="signal">{r.code}</Badge> <span className="ml-1">{r.label}</span></p>
                  <p className="mt-1 font-mono text-[11px] text-faint">{r.stage} · impact {r.impact.toFixed(2)} · share {pct(r.share)}</p>
                </div>
              </li>
            ))}
          </ol>
          <div className="mt-4 flex gap-2">
            <Button variant="ghost" onClick={() => go('whynot')}>Why-not board <ArrowRight size={14} aria-hidden /></Button>
            <Button variant="quiet" onClick={() => go('stages')}><Layers size={14} aria-hidden /> Stage detail</Button>
          </div>
        </Card>
      </div>

      {(a.notes ?? []).length > 0 && (
        <Card>
          <Eyebrow>Run notes</Eyebrow>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-muted">{(a.notes ?? []).map((n, i) => <li key={i}>{n}</li>)}</ul>
        </Card>
      )}
    </div>
  )
}

function Hero() {
  return (
    <Card className="p-8">
      <Eyebrow>AgentRank Lab</Eyebrow>
      <h1 className="mt-2 max-w-3xl font-display text-4xl leading-[1.05] font-semibold tracking-tight text-paper sm:text-5xl">
        Crash-test your website <span className="text-signal">for AI agents</span>.
      </h1>
      <p className="mt-3 max-w-2xl text-[15px] leading-relaxed text-muted">
        Search → Fetch → Read → Choose → Act. Find where agents drop you, fix it with owner-confirmed facts only, and prove the uplift on held-out tasks.
      </p>
    </Card>
  )
}
