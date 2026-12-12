import { useEffect, useState, type ComponentType } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import {
  Activity, Eye, FileCheck2, FlaskConical, Gauge, Layers, Menu, PanelLeftClose, PanelLeftOpen, ScanSearch, ShieldAlert,
  Sparkles, Wrench, X,
} from 'lucide-react'
import clsx from 'clsx'
import { useLab } from './lib/store'
import Overview from './screens/Overview'
import Run from './screens/Run'
import Stages from './screens/Stages'
import AgentEye from './screens/AgentEye'
import WhyNot from './screens/WhyNot'
import Firewall from './screens/Firewall'
import Facts from './screens/Facts'
import Fixes from './screens/Fixes'
import Verify from './screens/Verify'
import Landing from './screens/Landing'
import LiveCheck from './screens/LiveCheck'

export type ScreenId = 'home' | 'overview' | 'run' | 'stages' | 'eye' | 'whynot' | 'firewall' | 'facts' | 'fixes' | 'verify' | 'live'

const NAV: { id: ScreenId; label: string; icon: ComponentType<{ size?: number; 'aria-hidden'?: boolean }>; group: string }[] = [
  { id: 'overview', label: 'Funnel', icon: Gauge, group: 'Results' },
  { id: 'stages', label: 'Stage detail', icon: Layers, group: 'Results' },
  { id: 'eye', label: 'Agent-eye view', icon: Eye, group: 'Results' },
  { id: 'whynot', label: 'Why-not board', icon: ScanSearch, group: 'Diagnose' },
  { id: 'firewall', label: 'Firewall-Safe', icon: ShieldAlert, group: 'Diagnose' },
  { id: 'facts', label: 'Fact Sheet', icon: FileCheck2, group: 'Fix' },
  { id: 'fixes', label: 'Fix pack', icon: Wrench, group: 'Fix' },
  { id: 'verify', label: 'Verify', icon: Sparkles, group: 'Fix' },
  { id: 'run', label: 'Run an audit', icon: FlaskConical, group: 'Lab' },
  { id: 'live', label: 'Live site check', icon: Activity, group: 'Lab' },
]

const SCREENS: Record<ScreenId, ComponentType<{ go: (s: ScreenId) => void }>> = {
  home: Landing, overview: Overview, run: Run, stages: Stages, eye: AgentEye, whynot: WhyNot,
  firewall: Firewall, facts: Facts, fixes: Fixes, verify: Verify, live: LiveCheck,
}

function readHash(): ScreenId {
  const h = window.location.hash.replace('#/', '') as ScreenId
  return h in SCREENS ? h : 'home'
}

function Switch({ on, onChange, label, hint }: { on: boolean; onChange: (v: boolean) => void; label: string; hint: string }) {
  return (
    <label className="flex cursor-pointer items-center gap-2 text-xs text-muted" title={hint}>
      <button type="button" role="switch" aria-checked={on} onClick={() => onChange(!on)}
        className={clsx('relative h-5 w-9 rounded-full border transition-colors', on ? 'border-signal bg-signal/25' : 'border-line bg-raised')}>
        <motion.span layout className={clsx('absolute top-0.5 h-3.5 w-3.5 rounded-full', on ? 'right-0.5 bg-signal' : 'left-0.5 bg-faint')} />
      </button>
      {label}
    </label>
  )
}

function Brand() {
  return (
    <a href="#/" className="flex items-center gap-2.5" aria-label="AgentRank Lab home">
      <svg viewBox="0 0 32 32" width="28" height="28" aria-hidden>
        <circle cx="16" cy="16" r="15" fill="#0e1726" stroke="#f7c948" strokeWidth="2" />
        <path d="M16 1a15 15 0 0 1 15 15H16zM16 31A15 15 0 0 1 1 16h15z" fill="#f7c948" />
      </svg>
      <span className="font-display text-lg font-semibold tracking-tight text-paper">AgentRank Lab</span>
    </a>
  )
}

export default function App() {
  const lab = useLab()
  const [screen, setScreen] = useState<ScreenId>(readHash)
  const [navOpen, setNavOpen] = useState(false)
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem('nav-collapsed') === '1')

  useEffect(() => { localStorage.setItem('nav-collapsed', collapsed ? '1' : '0') }, [collapsed])

  useEffect(() => {
    // "[" toggles the sidebar (ignored while typing)
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement | null
      if (e.key !== '[' || e.metaKey || e.ctrlKey || e.altKey) return
      if (t && (t.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(t.tagName))) return
      setCollapsed((c) => !c)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  useEffect(() => {
    const on = () => setScreen(readHash())
    window.addEventListener('hashchange', on)
    return () => window.removeEventListener('hashchange', on)
  }, [])

  const go = (s: ScreenId) => {
    window.location.hash = `/${s}`
    setNavOpen(false)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  const Screen = SCREENS[screen]
  if (screen === 'home') return <Landing go={go} />
  const h = lab.health
  const providers = h ? Object.entries(h.provider_status) : []
  const models = lab.state?.audit_before?.models ?? h?.slots ?? []
  const groups = [...new Set(NAV.map((n) => n.group))]

  return (
    <div className="lab-grid min-h-screen">
      {lab.source === 'mock' && (
        <div className="hazard">
          <p className="mx-auto w-fit bg-ink px-3 py-1 text-center text-xs font-semibold text-warn">
            Mock data, not real results
          </p>
        </div>
      )}

      {/* ---------- header bar ---------- */}
      <header className="sticky top-0 z-40 border-b border-line bg-ink/80 backdrop-blur-md">
        <div className="mx-auto flex max-w-[1400px] flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3 sm:px-6">
          <button type="button" className="text-muted lg:hidden" aria-label="Open navigation" onClick={() => setNavOpen(true)}>
            <Menu size={20} aria-hidden />
          </button>
          <button type="button" onClick={() => setCollapsed((c) => !c)}
            aria-label={collapsed ? 'Show sidebar' : 'Hide sidebar'} aria-expanded={!collapsed} aria-controls="side-nav"
            title={`${collapsed ? 'Show' : 'Hide'} sidebar ( [ )`}
            className="hidden h-9 w-9 place-items-center rounded-full border border-line text-muted transition-colors hover:border-muted hover:text-paper lg:grid">
            {collapsed ? <PanelLeftOpen size={17} aria-hidden /> : <PanelLeftClose size={17} aria-hidden />}
          </button>
          <Brand />
          <div className="ml-auto flex flex-wrap items-center gap-x-5 gap-y-2">
            <div className="flex items-center gap-2" aria-label="Provider status">
              <Activity size={14} className={h ? 'text-good' : 'text-critical'} aria-hidden />
              {h ? providers.map(([slot, st]) => (
                <span key={slot} title={`${slot}: ${st}`}
                  className={clsx('rounded-md border px-1.5 py-0.5 font-mono text-[10px]',
                    st === 'ok' ? 'border-good/30 text-good' : st === 'no key' ? 'border-line text-faint line-through' : 'border-warn/40 text-warn')}>
                  {slot}{st !== 'ok' && st !== 'no key' ? ` · ${st}` : ''}
                </span>
              )) : <span className="font-mono text-[11px] text-critical">API offline</span>}
            </div>
            {lab.estimate && (
              <span className="hidden font-mono text-[11px] text-faint md:inline" title="Estimated LLM calls and cost for one before-audit (NFR-C2)">
                est. {lab.estimate.llm_calls} calls · ${lab.estimate.usd.toFixed(2)}
              </span>
            )}
            <Switch on={Boolean(h?.cache_only)} onChange={(v) => void lab.setDemoMode(v)} label="Demo Mode"
              hint="Demo Mode: answer only from the cache and load the latest saved results instantly (CACHE_ONLY)." />
            <Switch on={lab.source === 'mock'} onChange={(v) => void lab.load(v ? 'mock' : 'live')} label="Mock"
              hint="Fake data for UI development. A MOCK DATA banner is shown while on." />
          </div>
        </div>
      </header>

      <div className="mx-auto flex max-w-[1400px] gap-8 px-4 sm:px-6">
        {/* ---------- left nav ---------- */}
        <AnimatePresence>
          {navOpen && (
            <motion.div className="fixed inset-0 z-50 bg-black/60 lg:hidden" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={() => setNavOpen(false)} />
          )}
        </AnimatePresence>
        <nav
          id="side-nav"
          aria-label="Screens"
          className={clsx(
            'fixed inset-y-0 left-0 z-50 w-64 shrink-0 overflow-y-auto border-r border-line bg-ink p-5 transition-[transform,width] duration-300 lg:sticky lg:top-[61px] lg:z-0 lg:h-[calc(100vh-61px)] lg:translate-x-0 lg:border-0 lg:bg-transparent lg:px-0 lg:py-8',
            navOpen ? 'translate-x-0' : '-translate-x-full',
            collapsed ? 'lg:w-12' : 'lg:w-60',
          )}
        >
          <button type="button" className="mb-4 text-muted lg:hidden" aria-label="Close navigation" onClick={() => setNavOpen(false)}>
            <X size={20} aria-hidden />
          </button>
          {groups.map((g) => (
            <div key={g} className={clsx('mb-5', collapsed && 'lg:mb-3 lg:border-b lg:border-line lg:pb-3 lg:last:border-0')}>
              <p className={clsx('mb-1.5 px-3 text-xs text-faint', collapsed && 'lg:hidden')}>{g}</p>
              <ul className="space-y-0.5">
                {NAV.filter((n) => n.group === g).map((n) => {
                  const active = n.id === screen
                  return (
                    <li key={n.id}>
                      <a href={`#/${n.id}`} onClick={() => setNavOpen(false)} aria-current={active ? 'page' : undefined}
                        title={collapsed ? n.label : undefined}
                        className={clsx('relative flex items-center gap-2.5 rounded-full px-3.5 py-2 text-sm transition-colors',
                          collapsed && 'lg:h-10 lg:w-10 lg:justify-center lg:px-0',
                          active ? 'text-paper' : 'text-muted hover:text-paper')}>
                        {active && <motion.span layoutId="nav-pill" className="absolute inset-0 rounded-full bg-panel" transition={{ type: 'spring', stiffness: 400, damping: 32 }} />}
                        <span className="relative"><n.icon size={16} aria-hidden /></span>
                        <span className={clsx('relative', collapsed && 'lg:sr-only')}>{n.label}</span>
                        {active && <span className={clsx('relative ml-auto h-1.5 w-1.5 rounded-full bg-signal', collapsed && 'lg:hidden')} aria-hidden />}
                      </a>
                    </li>
                  )
                })}
              </ul>
            </div>
          ))}
        </nav>

        {/* ---------- main ---------- */}
        <main className="min-w-0 flex-1 py-8">
          {lab.error && (
            <div role="alert" className="mb-4 rounded-xl border border-critical/40 bg-critical/10 px-4 py-2.5 text-sm text-paper">
              {lab.error}
            </div>
          )}
          <AnimatePresence mode="wait">
            <motion.div key={screen} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }} transition={{ duration: 0.2 }}>
              <Screen go={go} />
            </motion.div>
          </AnimatePresence>

          <footer className="mt-16 border-t border-line pt-5 pb-10 text-xs leading-relaxed text-faint">
            Simulation-based estimates over fictional Lab sites. Models: {models.length ? models.join(', ') : 'none configured'}.
            {' '}Date: {(lab.state?.audit_before?.finished_at ?? lab.state?.audit_before?.started_at ?? new Date().toISOString()).slice(0, 10)}.
            {' '}No ranking position is guaranteed.
          </footer>
        </main>
      </div>
    </div>
  )
}
