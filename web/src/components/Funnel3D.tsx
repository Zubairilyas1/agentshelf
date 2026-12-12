import { useMemo, useRef, useState } from 'react'
import { Canvas, useFrame } from '@react-three/fiber'
import { DoubleSide, type Group } from 'three'
import { STAGES, STAGE_META, pct, type StageId } from '../lib/format'

/** Ordinal ramp of the accent hue: top stage lightest, deepest stage darkest (all clear 3:1 on the panel). */
const RAMP = ['#fbe3a0', '#f9d474', '#f7c948', '#d9a92a', '#b5861a']

export interface TierDatum { stage: StageId; rate: number | null }

function webglAvailable(): boolean {
  try {
    const c = document.createElement('canvas')
    return Boolean(c.getContext('webgl2') ?? c.getContext('webgl'))
  } catch {
    return false
  }
}

function Stack({ tiers, hover }: { tiers: TierDatum[]; hover: number | null }) {
  const g = useRef<Group>(null)
  useFrame((state, dt) => {
    if (!g.current) return
    g.current.rotation.y += dt * 0.25
    // gentle parallax toward the pointer
    g.current.rotation.x += ((state.pointer.y * 0.15) - g.current.rotation.x) * 0.05
  })
  const H = 0.55
  const GAP = 0.22
  const top = ((tiers.length - 1) * (H + GAP)) / 2
  return (
    <group ref={g} rotation={[0.12, 0, 0]}>
      {tiers.map((t, i) => {
        const y = top - i * (H + GAP)
        const measured = t.rate !== null
        const rate = Math.max(0, Math.min(1, t.rate ?? 0))
        const empty = measured && rate === 0
        const lift = hover === i ? 0.12 : 0
        // not measured: a flat ghost outline, so it never reads as a big tier
        if (!measured) {
          return (
            <group key={t.stage} position={[0, y + lift, 0]}>
              <mesh rotation={[-Math.PI / 2, 0, 0]}>
                <ringGeometry args={[0.78, 0.84, 10]} />
                <meshBasicMaterial color="#7d8aa3" transparent opacity={0.45} side={DoubleSide} />
              </mesh>
            </group>
          )
        }
        const r = 0.55 + 1.15 * rate
        const h = empty ? H * 0.45 : H
        return (
          <group key={t.stage} position={[hover === i ? 0.12 : 0, y + lift, 0]}>
            <mesh>
              <cylinderGeometry args={[r, r * 0.86, h, 10, 1]} />
              {empty
                ? <meshStandardMaterial color="#4a5d85" roughness={0.7} flatShading />
                : <meshStandardMaterial color={RAMP[i]} roughness={0.42} metalness={0.25} flatShading />}
            </mesh>
            <mesh position={[0, h / 2 + 0.005, 0]} rotation={[-Math.PI / 2, 0, 0]}>
              <ringGeometry args={[r * 0.82, r, 10]} />
              <meshBasicMaterial color={empty ? '#a3aec2' : '#fff7dc'} transparent opacity={empty ? 0.12 : 0.18} />
            </mesh>
          </group>
        )
      })}
    </group>
  )
}

/** Legend + numbers live in HTML next to the canvas (text stays crisp and accessible). */
export default function Funnel3D({ tiers, compact = false }: { tiers: TierDatum[]; compact?: boolean }) {
  const [hover, setHover] = useState<number | null>(null)
  const gl = useMemo(() => webglAvailable(), [])
  const ordered = STAGES.map((s) => tiers.find((t) => t.stage === s) ?? { stage: s, rate: null })

  return (
    <div className={compact ? 'grid gap-4' : 'grid items-center gap-4 md:grid-cols-[1.3fr_1fr]'}>
      <div className="relative h-72 sm:h-80" aria-hidden>
        {gl ? (
          <Canvas camera={{ position: [0, 1.4, 8.2], fov: 36 }} dpr={[1, 2]}>
            <hemisphereLight args={['#fff4d6', '#0e1726', 0.6]} />
            <ambientLight intensity={0.3} />
            <directionalLight position={[4, 6, 5]} intensity={1.6} />
            <pointLight position={[-4, -2, 3]} intensity={14} color="#5b8def" />
            <Stack tiers={ordered} hover={hover} />
          </Canvas>
        ) : (
          <div className="flex h-full flex-col items-center justify-center gap-1.5">
            {ordered.map((t, i) => (
              <div key={t.stage} className="h-8 rounded-md" style={{
                width: `${t.rate === null ? 60 : 25 + 70 * t.rate}%`,
                background: t.rate === null ? 'transparent' : t.rate === 0 ? '#3a4b70' : RAMP[i],
                border: t.rate === null ? '1px dashed #3a4b70' : 'none',
              }} />
            ))}
          </div>
        )}
        <div className="pointer-events-none absolute inset-x-0 bottom-0 h-10 bg-gradient-to-t from-panel to-transparent" />
      </div>

      <ol className="space-y-1.5" onMouseLeave={() => setHover(null)}>
        {ordered.map((t, i) => (
          <li key={t.stage}>
            <button
              type="button"
              onMouseEnter={() => setHover(i)} onFocus={() => setHover(i)}
              className="group flex w-full items-center gap-3 rounded-xl border border-transparent px-3 py-2 text-left hover:border-line hover:bg-raised"
            >
              <span className="h-3 w-3 shrink-0 rounded-[3px]" aria-hidden
                style={{ background: t.rate === null ? 'transparent' : t.rate === 0 ? '#3a4b70' : RAMP[i], border: t.rate === null ? '1px dashed #7d8aa3' : 'none' }} />
              <span className="flex-1 text-sm text-paper">{STAGE_META[t.stage].label}</span>
              <span className="font-mono text-sm tabular text-paper">
                {t.rate === null ? <span className="text-faint">not measured</span> : pct(t.rate)}
              </span>
            </button>
          </li>
        ))}
      </ol>
    </div>
  )
}
