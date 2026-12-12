// Minimal shell proving the wiring (API health + state). Abdullah owns web/ and builds the real screens.
import { useEffect, useState } from 'react'
import { api, type Health, type State } from './api/client'

export default function App() {
  const [health, setHealth] = useState<Health | null>(null)
  const [state, setState] = useState<State | null>(null)
  const [mock, setMock] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.health().then(setHealth).catch((e) => setError(String(e)))
  }, [])

  const load = (useMock: boolean) => {
    setMock(useMock)
    ;(useMock ? api.mockState() : api.state()).then(setState).catch((e) => setError(String(e)))
  }

  const before = state?.audit_before?.score?.score
  const after = state?.audit_after?.score?.score

  return (
    <main className="min-h-screen bg-slate-50 text-slate-900">
      {mock && <div className="bg-amber-400 px-4 py-1 text-center text-sm font-semibold">MOCK DATA, not real results</div>}
      <div className="mx-auto max-w-5xl p-8">
        <h1 className="text-3xl font-bold">AgentRank Lab</h1>
        <p className="text-slate-600">Can AI agents find, read, choose and use your website?</p>
        <p className="mt-4 text-sm">
          API: {health ? `ok · models: ${health.slots.join(', ') || 'none'}` : error ?? 'connecting…'}
        </p>
        <div className="mt-6 flex gap-3">
          <button className="rounded bg-slate-900 px-4 py-2 text-white" onClick={() => load(false)}>Load latest results</button>
          <button className="rounded border px-4 py-2" onClick={() => load(true)}>Load mock data</button>
        </div>
        {state && (
          <div className="mt-6 rounded-lg bg-white p-6 shadow">
            <p>AgentRank Score: <b>{before ?? '-'}</b> → <b>{after ?? '-'}</b></p>
            <p className="text-sm text-slate-500">Simulation-based estimates over fictional Lab sites. No ranking is guaranteed.</p>
          </div>
        )}
      </div>
    </main>
  )
}
