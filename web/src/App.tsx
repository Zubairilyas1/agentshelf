import { useEffect, useRef, useState, type ComponentType } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import {
  Activity, ChevronDown, Eye, FileCheck2, FlaskConical, Gauge, Layers, Menu, PanelLeftClose, PanelLeftOpen, ScanSearch,
  ShieldAlert, Sparkles, Wrench, X,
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

const SECTIONS = ['Results', 'Diagnose', 'Fix'] as const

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
    <label className={clsx('flex cursor-pointer items-center gap-2 rounded-full px-2.5 py-1.5 text-xs font-medium transition-colors',
      on ? 'text-paper' : 'text-muted hover:text-paper')} title={hint}>
      <button type="button" role="switch" aria-checked={on} onClick={() => onChange(!on)}
        className={clsx('relative h-[18px] w-8 rounded-full border transition-colors', on ? 'border-signal bg-signal/25' : 'border-line bg-raised')}>
        <motion.span layout className={clsx('absolute top-[2px] h-3 w-3 rounded-full', on ? 'right-[2px] bg-signal' : 'left-[2px] bg-faint')} />
      </button>
      {label}
    </label>
  )
}

function StatusMenu() {
  const lab = useLab()
  const h = lab.health
  const providers = h ? Object.entries(h.provider_status) : []
  const live = providers.filter(([, st]) => st === 'ok').length
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!open) return
    const out = (e: MouseEvent) => { if (box.current && !box.current.contains(e.target as Node)) setOpen(false) }
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false) }
    document.addEventListener('mousedown', out)
    document.addEventListener('keydown', esc)
    return () => { document.removeEventListener('mousedown', out); document.removeEventListener('keydown', esc) }
  }, [open])

  return (
    <div ref={box} className="relative">
      <button type="button" onClick={() => setOpen((o) => !o)} aria-expanded={open} aria-haspopup="true"
        className={clsx('flex h-10 items-center gap-2 rounded-full px-3 text-xs font-medium transition-colors',
          open ? 'bg-raised text-paper' : 'text-muted hover:bg-raised/70 hover:text-paper')}>
        <span className="relative flex h-2 w-2" aria-hidden>
          {h && live > 0 && <span className="absolute inset-0 animate-ping rounded-full bg-good/60 motion-reduce:hidden" />}
          <span className={clsx('relative h-2 w-2 rounded-full', !h ? 'bg-critical' : live ? 'bg-good' : 'bg-warn')} />
        </span>
        <span className="hidden sm:inline">{h ? `${live} of ${providers.length} models live` : 'API offline'}</span>
        <ChevronDown size={14} className={clsx('transition-transform', open && 'rotate-180')} aria-hidden />
      </button>
      <AnimatePresence>
        {open && (
          <motion.div initial={{ opacity: 0, y: -6, scale: 0.98 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, y: -4, scale: 0.98 }}
            transition={{ duration: 0.14 }}
            className="absolute right-0 top-12 w-64 origin-top-right rounded-2xl border border-line bg-panel p-2 shadow-[0_24px_48px_-16px_rgba(0,0,0,0.7)]">
            <p className="px-2.5 pt-1.5 pb-2 text-xs text-faint">Model providers</p>
            {h ? (
              <ul>
                {providers.map(([slot, st]) => (
                  <li key={slot} className="flex items-center justify-between rounded-xl px-2.5 py-2 text-sm hover:bg-raised/60">
                    <span className="flex items-center gap-2.5">
                      <span className={clsx('h-1.5 w-1.5 rounded-full', st === 'ok' ? 'bg-good' : st === 'no key' ? 'bg-faint' : 'bg-warn')} aria-hidden />
                      <span className="font-mono text-[13px] text-paper">{slot}</span>
                    </span>
                    <span className={clsx('text-xs', st === 'ok' ? 'text-good' : st === 'no key' ? 'text-faint' : 'text-warn')}>
                      {st === 'ok' ? 'live' : st}
                    </span>
                  </li>
                ))}
              </ul>
            ) : <p className="px-2.5 pb-2 text-sm text-critical">The API is not reachable. Start it with uvicorn.</p>}
            {lab.estimate && (
              <p className="mt-1 border-t border-line px-2.5 pt-2.5 pb-1.5 text-xs text-muted">
                One audit costs about <span className="font-mono text-paper">{lab.estimate.llm_calls}</span> calls,
                {' '}<span className="font-mono text-paper">${lab.estimate.usd.toFixed(2)}</span>
              </p>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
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
  const [scrolled, setScrolled] = useState(false)

  useEffect(() => {
    const on = () => setScrolled(window.scrollY > 8)
    on()
    window.addEventListener('scroll', on, { passive: true })
    return () => window.removeEventListener('scroll', on)
  }, [])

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
  const models = lab.state?.audit_before?.models ?? h?.slots ?? []
  const groups = [...new Set(NAV.map((n) => n.group))]
  const currentGroup = NAV.find((n) => n.id === screen)?.group

  return (
    <div className="lab-grid min-h-screen">
      {lab.source === 'mock' && (
        <div className="hazard">
          <p className="mx-auto w-fit bg-ink px-3 py-1 text-center text-xs font-semibold text-warn">
            Mock data, not real results
          </p>
        </div>
      )}

      {/* ---------- header: a floating bar with section tabs ---------- */}
      <header className="sticky top-0 z-40 bg-gradient-to-b from-ink via-ink/70 to-transparent px-3 pt-3 pb-1 sm:px-5">
        <div className={clsx('mx-auto flex h-14 max-w-[1400px] items-center gap-1.5 rounded-full border pr-2 pl-2 backdrop-blur-xl transition-[background-color,border-color,box-shadow] duration-300',
          scrolled
            ? 'border-line bg-panel/85 shadow-[0_18px_40px_-18px_rgba(0,0,0,0.8),inset_0_1px_0_rgba(255,255,255,0.05)]'
            : 'border-line/70 bg-panel/55 shadow-[inset_0_1px_0_rgba(255,255,255,0.04)]')}>
          <button type="button" className="grid h-10 w-10 place-items-center rounded-full text-muted hover:bg-raised hover:text-paper lg:hidden" aria-label="Open navigation" onClick={() => setNavOpen(true)}>
            <Menu size={18} aria-hidden />
          </button>
          <button type="button" onClick={() => setCollapsed((c) => !c)}
            aria-label={collapsed ? 'Show sidebar' : 'Hide sidebar'} aria-expanded={!collapsed} aria-controls="side-nav"
            title={`${collapsed ? 'Show' : 'Hide'} sidebar ( [ )`}
            className="hidden h-10 w-10 place-items-center rounded-full text-muted transition-colors hover:bg-raised hover:text-paper lg:grid">
            {collapsed ? <PanelLeftOpen size={17} aria-hidden /> : <PanelLeftClose size={17} aria-hidden />}
          </button>
          <div className="pr-3 pl-1"><Brand /></div>

          {/* section tabs: Results / Diagnose / Fix, each opens its first screen */}
          <nav aria-label="Sections" className="mx-auto hidden items-center gap-0.5 rounded-full border border-line/70 bg-ink/60 p-1 md:flex">
            {SECTIONS.map((g) => {
              const first = NAV.find((n) => n.group === g)!
              const active = currentGroup === g
              return (
                <a key={g} href={`#/${first.id}`} aria-current={active ? 'true' : undefined}
                  className={clsx('relative flex items-center gap-2 rounded-full px-4 py-1.5 text-sm font-medium transition-colors',
                    active ? 'text-ink' : 'text-muted hover:text-paper')}>
                  {active && <motion.span layoutId="section-pill" className="absolute inset-0 rounded-full bg-signal shadow-[0_6px_18px_-6px_rgba(247,201,72,0.55)]"
                    transition={{ type: 'spring', stiffness: 420, damping: 34 }} />}
                  <span className="relative">{g}</span>
                  <span className={clsx('relative font-mono text-[10px] tabular-nums', active ? 'text-ink/60' : 'text-faint')}>
                    {NAV.filter((n) => n.group === g).length}
                  </span>
                </a>
              )
            })}
          </nav>

          <div className="ml-auto flex items-center gap-1 md:ml-0">
            <StatusMenu />
            <div className="hidden items-center rounded-full border border-line/70 bg-ink/60 p-0.5 sm:flex">
              <Switch on={Boolean(h?.cache_only)} onChange={(v) => void lab.setDemoMode(v)} label="Demo"
                hint="Demo Mode: answer only from the cache and load the latest saved results instantly (CACHE_ONLY)." />
              <span className="h-4 w-px bg-line" aria-hidden />
              <Switch on={lab.source === 'mock'} onChange={(v) => void lab.load(v ? 'mock' : 'live')} label="Mock"
                hint="Fake data for UI development. A MOCK DATA banner is shown while on." />
            </div>
            <a href="#/run" aria-current={screen === 'run' ? 'page' : undefined}
              className="ml-1 flex h-10 items-center gap-2 rounded-full bg-paper px-4 text-sm font-semibold text-ink transition-[background-color,transform] hover:bg-signal active:scale-[0.97]">
              <FlaskConical size={15} aria-hidden /><span className="hidden lg:inline">Run audit</span>
            </a>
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
            'fixed inset-y-0 left-0 z-50 w-64 shrink-0 overflow-y-auto border-r border-line bg-ink p-5 transition-[transform,width] duration-300 lg:sticky lg:top-[72px] lg:z-0 lg:h-[calc(100vh-72px)] lg:translate-x-0 lg:border-0 lg:bg-transparent lg:px-0 lg:py-8',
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
