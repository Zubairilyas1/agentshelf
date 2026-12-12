import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, type Health, type LabInfo, type State } from '../api/client'
import type { S } from './format'

export type Source = 'live' | 'mock'

interface LabCtx {
  state: State | null
  source: Source
  loading: boolean
  error: string | null
  health: Health | null
  lab: LabInfo | null
  estimate: S['Estimate'] | null
  /** id of the "before" audit everything else hangs off */
  auditId: string | null
  /** real backend actions are disabled on mock data */
  canAct: boolean
  load: (source: Source) => Promise<void>
  refreshHealth: () => Promise<void>
  setDemoMode: (on: boolean) => Promise<void>
  patch: (p: Partial<State>) => void
}

const Ctx = createContext<LabCtx | null>(null)

export function LabProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<State | null>(null)
  const [source, setSource] = useState<Source>('live')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [health, setHealth] = useState<Health | null>(null)
  const [lab, setLab] = useState<LabInfo | null>(null)
  const [estimate, setEstimate] = useState<S['Estimate'] | null>(null)

  const refreshHealth = useCallback(async () => {
    try {
      setHealth(await api.health())
    } catch (e) {
      setHealth(null)
      setError(`API unreachable: ${String(e)}. Start it with "uvicorn src.api:app --port 8000".`)
    }
  }, [])

  const load = useCallback(async (src: Source) => {
    setLoading(true)
    setError(null)
    try {
      const s = src === 'mock' ? await api.mockState() : await api.state()
      setState(s)
      setSource(src)
    } catch (e) {
      setError(String(e))
    } finally {
      setLoading(false)
    }
  }, [])

  const setDemoMode = useCallback(async (on: boolean) => {
    try {
      setHealth(await api.setDemoMode(on))
      if (on) await load('live')
    } catch (e) {
      setError(String(e))
    }
  }, [load])

  useEffect(() => {
    void refreshHealth()
    void load('live')
    api.lab().then(setLab).catch(() => setLab(null))
    api.estimate().then(setEstimate).catch(() => setEstimate(null))
  }, [refreshHealth, load])

  const patch = useCallback((p: Partial<State>) => setState((s) => ({ ...(s ?? {}), ...p })), [])

  const value = useMemo<LabCtx>(() => {
    const auditId = state?.audit_before?.audit_id ?? null
    return {
      state, source, loading, error, health, lab, estimate, auditId,
      canAct: source === 'live' && health !== null,
      load, refreshHealth, setDemoMode, patch,
    }
  }, [state, source, loading, error, health, lab, estimate, load, refreshHealth, setDemoMode, patch])

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}

export function useLab(): LabCtx {
  const c = useContext(Ctx)
  if (!c) throw new Error('useLab must be used inside <LabProvider>')
  return c
}
