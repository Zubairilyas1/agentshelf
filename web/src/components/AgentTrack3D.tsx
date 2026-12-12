import { useEffect, useMemo, useRef } from 'react'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { Color, InstancedMesh, Object3D } from 'three'

/** Gate x-positions for Search, Fetch, Read, Choose, Act. */
export const GATES = [-4.4, -2.2, 0, 2.2, 4.4]
const START = -7.2
const END = 7.2
const N = 220

const CHALK = new Color('#eef1f6')
const DROP = new Color('#ff6b5b')
const PASS = new Color('#f7c948')
const FLOOR = -1.05   // agent centre when resting on the track floor
const REST = 1.6      // seconds a dropped agent stays visible on the floor

interface P { x: number; y: number; z: number; vy: number; vz: number; speed: number; fail: number; falling: boolean; rest: number }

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

function Agents({ rates }: { rates: number[] }) {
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
    // new rates (before/after switch): re-sample who fails where, keep positions
    for (const p of ps.current) { p.fail = sampleFail(rates, rnd); p.falling = false; p.vy = 0; p.vz = 0; p.rest = 0 }
  }, [rates, rnd])

  useFrame((_, dtRaw) => {
    const m = mesh.current
    if (!m) return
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
        p.x += p.speed * dt
        if (p.fail < GATES.length && p.x >= GATES[p.fail]) { p.falling = true; p.vy = 0.8; p.vz = (rnd() - 0.5) * 1.6; p.rest = 0 }
      }
      if (p.rest > REST || p.x > END) {
        p.x = START - rnd() * 1.5; p.y = (rnd() - 0.5) * 0.9; p.z = (rnd() - 0.5) * 1.4; p.vy = 0; p.vz = 0
        p.falling = false; p.rest = 0
        p.fail = sampleFail(ratesRef.current, rnd)
      }
      dummy.position.set(p.x, p.y, p.z)
      const fade = p.rest > 0 ? Math.max(0, 1 - p.rest / REST) : 1
      const s = (p.falling ? 0.06 : 0.07) * (0.35 + 0.65 * fade)
      dummy.scale.set(s, s, s)
      dummy.updateMatrix()
      m.setMatrixAt(i, dummy.matrix)
      m.setColorAt(i, p.falling ? DROP : p.x > GATES[GATES.length - 1] ? PASS : CHALK)
    })
    m.instanceMatrix.needsUpdate = true
    if (m.instanceColor) m.instanceColor.needsUpdate = true
  })

  return (
    <instancedMesh ref={mesh} args={[undefined, undefined, N]}>
      <sphereGeometry args={[1, 14, 14]} />
      <meshStandardMaterial roughness={0.45} metalness={0.05} toneMapped={false} />
    </instancedMesh>
  )
}

function Gate({ x }: { x: number }) {
  return (
    <group position={[x, 0, 0]}>
      {/* yellow/black test-gate frame */}
      <mesh position={[0, 1.05, 0]}><boxGeometry args={[0.14, 0.14, 1.9]} /><meshStandardMaterial color="#f7c948" /></mesh>
      <mesh position={[0, -1.05, 0]}><boxGeometry args={[0.14, 0.14, 1.9]} /><meshStandardMaterial color="#f7c948" /></mesh>
      {[0.9, -0.9].map((z) => (
        <group key={z} position={[0, 0, z]}>
          <mesh><boxGeometry args={[0.14, 2.24, 0.14]} /><meshStandardMaterial color="#c99a1c" roughness={0.5} /></mesh>
          <mesh position={[0, -1.09, 0]}><boxGeometry args={[0.36, 0.06, 0.36]} /><meshStandardMaterial color="#3a4b70" /></mesh>
        </group>
      ))}
      <mesh rotation={[0, Math.PI / 2, 0]}>
        <planeGeometry args={[1.8, 2.1]} />
        <meshBasicMaterial color="#f7c948" transparent opacity={0.07} depthWrite={false} />
      </mesh>
    </group>
  )
}

function Aim() {
  const { camera } = useThree()
  useEffect(() => { camera.lookAt(0.3, -0.35, 0) }, [camera])
  return null
}

export default function AgentTrack3D({ rates, paused }: { rates: number[]; paused: boolean }) {
  return (
    <Canvas frameloop={paused ? 'demand' : 'always'} camera={{ position: [-2.4, 2.9, 9.6], fov: 40 }} dpr={[1, 2]}>
      <Aim />
      <fog attach="fog" args={['#0e1726', 12, 24]} />
      <hemisphereLight args={['#dfe7ff', '#0e1726', 0.9]} />
      <ambientLight intensity={0.35} />
      <directionalLight position={[3, 6, 4]} intensity={1.2} />
      <gridHelper args={[30, 30, '#22335a', '#17233d']} position={[0, -1.12, 0]} />
      <group>
        {/* track floor lines */}
        {[-0.95, 0.95].map((z) => (
          <mesh key={z} position={[0, -1.1, z]}><boxGeometry args={[END - START, 0.01, 0.015]} /><meshBasicMaterial color="#2c3c5e" /></mesh>
        ))}
        {GATES.map((x) => <Gate key={x} x={x} />)}
        <Agents rates={rates} />
      </group>
    </Canvas>
  )
}
