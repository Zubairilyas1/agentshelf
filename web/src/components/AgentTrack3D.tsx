import { useEffect, useMemo, useRef, useState, type RefObject } from 'react'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { AdditiveBlending, Color, InstancedMesh, Object3D, Vector3, type Mesh } from 'three'

/** Gate x-positions for Search, Fetch, Read, Choose, Act. */
export const GATES = [-4.4, -2.2, 0, 2.2, 4.4]
const START = -7.4
const END = 6.6           // the goal pad: agents that get here reached the business
const N = 240
const FLOOR = -1.05       // agent centre when resting on the track floor
const REST = 1.6          // seconds a dropped agent stays visible on the floor

const CHALK = new Color('#dfe5ef')
const DROP = new Color('#ff6b5b')
const PASS = new Color('#f7c948')

interface P { x: number; y: number; z: number; vy: number; vz: number; speed: number; fail: number; falling: boolean; rest: number }

/** Live tallies from the simulation, read by the HTML overlay. */
export interface Tally { sent: number; reached: number; dropped: number[] }

/** Each agent fails at the first gate whose pass-check it loses (independent per stage). */
function sampleFail(rates: number[], rnd: () => number): number {
  for (let i = 0; i < rates.length; i++) if (rnd() > rates[i]) return i
  return rates.length
}

function mulberry(seed: number) {
  let a = seed
  return () => {
    a |= 0; a = (a + 0x6d2b79f5) | 0
    let t = Math.imul(a ^ (a >>> 15), 1 | a)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

function Agents({ rates, tally }: { rates: number[]; tally: RefObject<Tally> }) {
  const mesh = useRef<InstancedMesh>(null)
  const rnd = useMemo(() => mulberry(42), [])
  const dummy = useMemo(() => new Object3D(), [])
  const ps = useRef<P[]>([])
  const ratesRef = useRef(rates)
  ratesRef.current = rates

  if (ps.current.length === 0) {
    ps.current = Array.from({ length: N }, () => ({
      x: START + rnd() * (END - START), y: (rnd() - 0.5) * 0.9, z: (rnd() - 0.5) * 1.4, vy: 0, vz: 0,
      speed: 0.9 + rnd() * 0.7, fail: sampleFail(rates, rnd), falling: false, rest: 0,
    }))
  }

  useEffect(() => {
    // new rates (before/after switch): re-sample who fails where, keep positions, restart the counters
    for (const p of ps.current) { p.fail = sampleFail(rates, rnd); p.falling = false; p.vy = 0; p.vz = 0; p.rest = 0 }
    if (tally.current) { tally.current.sent = 0; tally.current.reached = 0; tally.current.dropped = GATES.map(() => 0) }
  }, [rates, rnd, tally])

  useFrame((_, dtRaw) => {
    const m = mesh.current
    const t = tally.current
    if (!m || !t) return
    const dt = Math.min(dtRaw, 0.05)
    ps.current.forEach((p, i) => {
      if (p.falling) {
        // bounce back off the gate and drop onto the track floor, then lie there briefly
        if (p.y > FLOOR) {
          p.vy -= 9 * dt
          p.y = Math.max(FLOOR, p.y + p.vy * dt)
          p.x -= p.speed * 0.35 * dt
          p.z = Math.max(-0.85, Math.min(0.85, p.z + p.vz * dt))
        } else {
          p.rest += dt
        }
      } else {
        const was = p.x
        p.x += p.speed * dt
        if (was < START + 0.2 && p.x >= START + 0.2) t.sent += 1
        if (p.fail < GATES.length && p.x >= GATES[p.fail]) {
          p.falling = true; p.vy = 0.8; p.vz = (rnd() - 0.5) * 1.6; p.rest = 0
          t.dropped[p.fail] += 1
        }
      }
      if (!p.falling && p.x > END) t.reached += 1
      if (p.rest > REST || p.x > END) {
        p.x = START - rnd() * 1.5; p.y = (rnd() - 0.5) * 0.9; p.z = (rnd() - 0.5) * 1.4; p.vy = 0; p.vz = 0
        p.falling = false; p.rest = 0
        p.fail = sampleFail(ratesRef.current, rnd)
      }
      dummy.position.set(p.x, p.y, p.z)
      const fade = p.rest > 0 ? Math.max(0, 1 - p.rest / REST) : 1
      const passed = !p.falling && p.x > GATES[GATES.length - 1]
      const s = (p.falling ? 0.06 : passed ? 0.085 : 0.07) * (0.35 + 0.65 * fade)
      dummy.scale.set(s, s, s)
      dummy.updateMatrix()
      m.setMatrixAt(i, dummy.matrix)
      m.setColorAt(i, p.falling ? DROP : passed ? PASS : CHALK)
    })
    m.instanceMatrix.needsUpdate = true
    if (m.instanceColor) m.instanceColor.needsUpdate = true
  })

  return (
    <instancedMesh ref={mesh} args={[undefined, undefined, N]}>
      <sphereGeometry args={[1, 14, 14]} />
      <meshStandardMaterial roughness={0.4} metalness={0.05} toneMapped={false} />
    </instancedMesh>
  )
}

/** Test gate. Its scan field brightens with the pass rate; unmeasured gates are ghosted, 0% gates turn red. */
function Gate({ x, rate }: { x: number; rate: number | null }) {
  const ghost = rate === null
  const post = ghost ? '#3a4b70' : '#c99a1c'
  const beam = ghost ? '#4a5d85' : rate === 0 ? '#ff6b5b' : '#f7c948'
  return (
    <group position={[x, 0, 0]}>
      <mesh position={[0, 1.05, 0]}><boxGeometry args={[0.14, 0.14, 1.9]} /><meshStandardMaterial color={beam} emissive={beam} emissiveIntensity={ghost ? 0 : 0.35} /></mesh>
      <mesh position={[0, -1.05, 0]}><boxGeometry args={[0.14, 0.14, 1.9]} /><meshStandardMaterial color={beam} /></mesh>
      {[0.9, -0.9].map((z) => (
        <group key={z} position={[0, 0, z]}>
          <mesh><boxGeometry args={[0.14, 2.24, 0.14]} /><meshStandardMaterial color={post} roughness={0.5} /></mesh>
          <mesh position={[0, -1.09, 0]}><boxGeometry args={[0.36, 0.06, 0.36]} /><meshStandardMaterial color="#3a4b70" /></mesh>
        </group>
      ))}
      <mesh rotation={[0, Math.PI / 2, 0]}>
        <planeGeometry args={[1.8, 2.1]} />
        <meshBasicMaterial color={rate === 0 ? '#ff6b5b' : '#f7c948'} transparent opacity={ghost ? 0.02 : 0.04 + 0.1 * (rate ?? 0)}
          depthWrite={false} blending={AdditiveBlending} />
      </mesh>
    </group>
  )
}

/** The business at the end of the track: a glowing pad that pulses. */
function Goal() {
  const ring = useRef<Mesh>(null)
  useFrame(({ clock }) => {
    if (!ring.current) return
    const k = 1 + 0.08 * Math.sin(clock.elapsedTime * 2.4)
    ring.current.scale.set(k, k, 1)
  })
  return (
    <group position={[END + 0.35, -1.08, 0]}>
      <mesh rotation={[-Math.PI / 2, 0, 0]}>
        <circleGeometry args={[0.95, 40]} />
        <meshBasicMaterial color="#f7c948" transparent opacity={0.16} depthWrite={false} blending={AdditiveBlending} />
      </mesh>
      <mesh ref={ring} rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.01, 0]}>
        <ringGeometry args={[0.82, 0.95, 48]} />
        <meshBasicMaterial color="#f7c948" transparent opacity={0.8} depthWrite={false} />
      </mesh>
      <pointLight position={[0, 0.8, 0]} intensity={5} distance={4} color="#f7c948" />
    </group>
  )
}

/** Projects the gate tops and the goal to screen space and moves the HTML labels there. */
function LabelSync({ anchors }: { anchors: RefObject<(HTMLElement | null)[]> }) {
  const { camera, size } = useThree()
  const v = useMemo(() => new Vector3(), [])
  const points = useMemo(() => [...GATES.map((x) => [x, 1.32, 0] as const), [END + 0.35, -0.55, 0] as const], [])
  useFrame(() => {
    points.forEach(([x, y, z], i) => {
      const el = anchors.current?.[i]
      if (!el) return
      v.set(x, y, z).project(camera)
      el.style.transform = `translate(${((v.x + 1) / 2) * size.width}px, ${((1 - v.y) / 2) * size.height}px) translate(-50%, -100%)`
      el.style.opacity = '1'
    })
  })
  return null
}

function Aim() {
  const { camera } = useThree()
  useEffect(() => { camera.lookAt(0.4, 0.15, 0) }, [camera])
  return null
}

const pctText = (r: number | null) => (r === null ? 'not measured' : `${Math.round(r * 100)}% pass`)

export default function AgentTrack3D({ rates, labels, paused }: { rates: (number | null)[]; labels: string[]; paused: boolean }) {
  // unmeasured stages let everyone through in the simulation (we do not invent a drop)
  const simRates = useMemo(() => rates.map((r) => r ?? 1), [rates])
  const tally = useRef<Tally>({ sent: 0, reached: 0, dropped: GATES.map(() => 0) })
  const anchors = useRef<(HTMLElement | null)[]>([])
  const [hud, setHud] = useState<Tally>({ sent: 0, reached: 0, dropped: GATES.map(() => 0) })
  const expected = simRates.reduce((a, b) => a * b, 1)

  useEffect(() => {
    if (paused) return
    const id = window.setInterval(() => setHud({ ...tally.current, dropped: [...tally.current.dropped] }), 400)
    return () => window.clearInterval(id)
  }, [paused])

  return (
    <div className="relative h-full w-full">
      <Canvas frameloop={paused ? 'demand' : 'always'} camera={{ position: [-2, 3.2, 9.4], fov: 40 }} dpr={[1, 2]}>
        <Aim />
        <fog attach="fog" args={['#0e1726', 12, 24]} />
        <hemisphereLight args={['#dfe7ff', '#0e1726', 0.9]} />
        <ambientLight intensity={0.35} />
        <directionalLight position={[3, 6, 4]} intensity={1.2} />
        <gridHelper args={[30, 30, '#22335a', '#17233d']} position={[0, -1.12, 0]} />
        {/* track: a lane surface and two rails */}
        <mesh position={[(START + END) / 2, -1.115, 0]} rotation={[-Math.PI / 2, 0, 0]}>
          <planeGeometry args={[END - START + 1, 1.9]} />
          <meshBasicMaterial color="#16223b" transparent opacity={0.85} />
        </mesh>
        {[-0.95, 0.95].map((z) => (
          <mesh key={z} position={[(START + END) / 2, -1.1, z]}><boxGeometry args={[END - START + 1, 0.012, 0.02]} /><meshBasicMaterial color="#33456b" /></mesh>
        ))}
        {GATES.map((x, i) => <Gate key={x} x={x} rate={rates[i] ?? null} />)}
        <Goal />
        <Agents rates={simRates} tally={tally} />
        <LabelSync anchors={anchors} />
      </Canvas>

      {/* gate labels, positioned over the 3D gates */}
      <div className="pointer-events-none absolute inset-0 overflow-hidden" aria-hidden>
        {GATES.map((_, i) => {
          const r = rates[i] ?? null
          return (
            <div key={i} ref={(el) => { anchors.current[i] = el }} className="absolute top-0 left-0 opacity-0 transition-opacity">
              <div className={`mb-2 rounded-xl border px-2.5 py-1.5 text-center backdrop-blur-sm ${r === null ? 'border-[#243352] bg-[#0e1726]/70' : r === 0 ? 'border-[#ff6b5b]/50 bg-[#2a1520]/80' : 'border-[#f7c948]/35 bg-[#0e1726]/75'}`}>
                <p className="text-[11px] leading-none whitespace-nowrap text-[#a3aec2]">{labels[i]}</p>
                <p className={`mt-1 font-mono text-xs leading-none font-semibold whitespace-nowrap tabular-nums ${r === null ? 'text-[#7d8aa3]' : r === 0 ? 'text-[#ff6b5b]' : 'text-[#f7c948]'}`}>{pctText(r)}</p>
                {r !== null && r < 1 && <p className="mt-1 font-mono text-[10px] leading-none whitespace-nowrap text-[#ff8d80] tabular-nums">{hud.dropped[i]} dropped</p>}
              </div>
            </div>
          )
        })}
        <div ref={(el) => { anchors.current[GATES.length] = el }} className="absolute top-0 left-0 opacity-0 transition-opacity">
          <p className="mb-1 rounded-full bg-[#f7c948] px-2.5 py-1 text-[11px] font-semibold whitespace-nowrap text-[#0e1726]">Your business</p>
        </div>
      </div>

      {/* live read-out */}
      <div className="pointer-events-none absolute bottom-3 left-3 flex gap-2 sm:bottom-4 sm:left-4" aria-hidden>
        {[
          { k: 'Agents sent', v: hud.sent.toLocaleString(), tone: 'text-[#eef1f6]' },
          { k: 'Reached you', v: hud.reached.toLocaleString(), tone: 'text-[#f7c948]' },
          { k: 'Expected to reach', v: `${(expected * 100).toFixed(expected > 0 && expected < 0.1 ? 1 : 0)}%`, tone: expected === 0 ? 'text-[#ff6b5b]' : 'text-[#eef1f6]' },
        ].map((s) => (
          <div key={s.k} className="rounded-xl border border-[#243352] bg-[#0e1726]/75 px-3 py-2 backdrop-blur-sm">
            <p className="text-[10.5px] whitespace-nowrap text-[#a3aec2]">{s.k}</p>
            <p className={`font-mono text-sm font-semibold tabular-nums ${s.tone}`}>{s.v}</p>
          </div>
        ))}
      </div>
    </div>
  )
}
