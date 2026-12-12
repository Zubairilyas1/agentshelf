import { useCallback, useEffect, useState } from 'react'
import { api, type Health, type State } from './api/client'
import { Badge, FOOTER } from './components/ui'
import AgentEye from './views/AgentEye'
import Firewall from './views/Firewall'
import FixPackView from './views/FixPack'
import Overview from './views/Overview'
import RunAudit from './views/RunAudit'
import Verify from './views/Verify'
import WhyNot from './views/WhyNot'

const NAV = [
  ['run', 'Run audit'], ['overview', 'Funnel'], ['why', 'Why-not'], ['eye', 'Agent-eye view'],
  ['firewall', 'Firewall-Safe'], ['fix', 'Fact Sheet & Fixes'], ['verify', 'Verify'],
] as const
type Tab = (typeof NAV)[number][0]

export default function App() {
  const [tab, setTab] = useState<Tab>('overview')
  const [health, setHealth] = useState<Health | null>(null)
  const [state, setState] = useState<State | null>(null)
  const [mock, setMock] = useState(false)
  const [err, setErr] = useState<string | null>(null)

  const load = useCallback(async (useMock = mock) => {
    try {
      setState(await (useMock ? api.mockState() : api.state()))
      setErr(null)
    } catch (e) { setErr(String(e)) }
  }, [mock])

  useEffect(() => {
    api.health().then(setHealth).catch((e) => setErr(`API not reachable: ${e}`))
    void load(false)
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const toggleMock = () => { const m = !mock; setMock(m); void load(m) }
  const toggleDemo = async () => { if (health) { setHealth(await api.setDemoMode(!health.cache_only)); void load(false) } }

  const before = state?.audit_before
  const auditId = before?.audit_id

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      {mock && <div className="bg-amber-400 px-4 py-1 text-center text-sm font-semibold">MOCK DATA: illustrative only, not real results</div>}
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-6 py-4">
          <div>
            <h1 className="text-xl font-bold">AgentRank <span className="text-indigo-600">Lab</span></h1>
            <p className="text-sm text-slate-500">The crash-test for agent traffic: can AI agents find, read, choose and use your website?</p>
          </div>
          <div className="flex flex-wrap items-center gap-2 text-sm">
            {health && <Badge tone="blue">models: {health.slots.join(', ') || 'none'}</Badge>}
            <label className="flex items-center gap-1.5"><input type="checkbox" checked={!!health?.cache_only} onChange={toggleDemo} disabled={!health} />Demo Mode</label>
            <label className="flex items-center gap-1.5"><input type="checkbox" checked={mock} onChange={toggleMock} />Mock</label>
            <button type="button" className="rounded-lg border border-slate-300 px-3 py-1.5 hover:bg-slate-50" onClick={() => load()}>Refresh</button>
          </div>
        </div>
        <nav className="mx-auto flex max-w-7xl gap-1 overflow-x-auto px-6">
          {NAV.map(([id, label]) => (
            <button key={id} type="button" onClick={() => setTab(id)}
              className={`whitespace-nowrap border-b-2 px-3 py-2.5 text-sm font-medium ${tab === id ? 'border-indigo-600 text-indigo-700' : 'border-transparent text-slate-600 hover:text-slate-900'}`}>
              {label}
            </button>
          ))}
        </nav>
      </header>

      <main className="mx-auto max-w-7xl px-6 py-6">
        {err && <p className="mb-4 rounded-lg bg-rose-50 p-3 text-sm text-rose-700">{err}</p>}
        {tab === 'run' && <RunAudit onDone={() => { void load(false); setTab('overview') }} />}
        {tab === 'overview' && <Overview audit={before} />}
        {tab === 'why' && <WhyNot reasons={state?.reasons ?? []} onFix={() => setTab('fix')} />}
        {tab === 'eye' && <AgentEye audit={before} mock={mock} />}
        {tab === 'firewall' && <Firewall audit={before} />}
        {tab === 'fix' && <FixPackView auditId={auditId} factSheet={state?.fact_sheet} pack={state?.fix_pack} mock={mock} onChange={() => load()} />}
        {tab === 'verify' && <Verify auditId={auditId} pack={state?.fix_pack} verify={state?.verify} mock={mock} onDone={() => load()} />}
        <footer className="mt-10 border-t border-slate-200 pt-4 text-xs text-slate-500">
          {FOOTER}{before ? ` Models: ${before.models.join(', ')}. Audit ${before.audit_id}.` : ''}
        </footer>
      </main>
    </div>
  )
}
