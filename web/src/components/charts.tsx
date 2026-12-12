import { motion } from 'motion/react'
import {
  Bar, BarChart, CartesianGrid, Cell, ErrorBar, LabelList, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { pct } from '../lib/format'

const AXIS = { stroke: '#3a404c', tick: { fill: '#9a9ea8', fontSize: 11, fontFamily: 'IBM Plex Mono' } }
const TOOLTIP = {
  contentStyle: { background: '#1a1e26', border: '1px solid #262b35', borderRadius: 10, fontSize: 12, color: '#eceae4' },
  labelStyle: { color: '#eceae4', fontWeight: 600 },
  itemStyle: { color: '#eceae4' },
  cursor: { fill: 'rgb(255 255 255 / 0.04)' },
}

/** 0-100 score as a 3/4 arc. The number is the hero; the arc is context. */
export function ScoreGauge({ score, label, tone = 'signal', size = 180 }: {
  score: number | null; label: string; tone?: 'signal' | 'before' | 'after'; size?: number
}) {
  const r = 70
  const C = 2 * Math.PI * r
  const arc = C * 0.75
  const v = score === null ? 0 : Math.max(0, Math.min(100, score)) / 100
  const color = tone === 'signal' ? '#ff7a3d' : tone === 'before' ? '#338ced' : '#e76624'
  return (
    <figure className="relative flex flex-col items-center" style={{ width: size }}>
      <svg viewBox="0 0 180 180" width={size} height={size} role="img" aria-label={`${label}: ${score === null ? 'not available' : score.toFixed(1)} out of 100`}>
        <g transform="rotate(135 90 90)">
          <circle cx="90" cy="90" r={r} fill="none" stroke="#262b35" strokeWidth="12" strokeDasharray={`${arc} ${C}`} strokeLinecap="round" />
          <motion.circle cx="90" cy="90" r={r} fill="none" stroke={color} strokeWidth="12" strokeLinecap="round"
            strokeDasharray={`${arc} ${C}`} initial={{ strokeDashoffset: arc }} animate={{ strokeDashoffset: arc * (1 - v) }}
            transition={{ duration: 1.1, ease: [0.2, 0.7, 0.2, 1] }} />
        </g>
        {[0, 25, 50, 75, 100].map((t) => {
          const a = ((135 + 270 * (t / 100)) * Math.PI) / 180
          return <line key={t} x1={90 + 82 * Math.cos(a)} y1={90 + 82 * Math.sin(a)} x2={90 + 87 * Math.cos(a)} y2={90 + 87 * Math.sin(a)} stroke="#4a5160" strokeWidth="1.5" />
        })}
      </svg>
      <figcaption className="absolute inset-0 flex flex-col items-center justify-center pt-2">
        <span className="font-display text-5xl font-semibold tracking-tight tabular text-paper">{score === null ? '—' : Math.round(score)}</span>
        <span className="mt-0.5 font-mono text-[10px] tracking-[0.16em] text-faint uppercase">{label}</span>
      </figcaption>
    </figure>
  )
}

export interface WinRow { site: string; label: string; wins: number; customer: boolean }

/** Choose wins by site: one hue; the customer bar uses the accent AND carries a "you" label. */
export function WinsChart({ rows }: { rows: WinRow[] }) {
  return (
    <ResponsiveContainer width="100%" height={220}>
      <BarChart data={rows} margin={{ top: 18, right: 8, left: -18, bottom: 0 }} barCategoryGap="28%">
        <CartesianGrid vertical={false} stroke="#1f242d" />
        <XAxis dataKey="label" {...AXIS} tickLine={false} />
        <YAxis {...AXIS} allowDecimals={false} tickLine={false} axisLine={false} />
        <Tooltip {...TOOLTIP} formatter={(v) => [String(v), 'Times chosen']} />
        <Bar dataKey="wins" radius={[4, 4, 0, 0]} isAnimationActive>
          {rows.map((r) => <Cell key={r.site} fill={r.customer ? '#ff7a3d' : '#338ced'} stroke="#12151b" strokeWidth={2} />)}
          <LabelList dataKey="wins" position="top" fill="#eceae4" fontSize={11} fontFamily="IBM Plex Mono" />
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}

export interface ModelRow { model: string; awr: number; err: [number, number]; n: number; awrLabel?: string }

/** Per-model agent win rate with Wilson 95% error bars and the fair-share line. */
export function ModelAwrChart({ rows, fairShare }: { rows: ModelRow[]; fairShare: number }) {
  return (
    <ResponsiveContainer width="100%" height={230}>
      <BarChart data={rows.map((r) => ({ ...r, awrLabel: pct(r.awr) }))} margin={{ top: 18, right: 40, left: -10, bottom: 0 }} barCategoryGap="35%">
        <CartesianGrid vertical={false} stroke="#1f242d" />
        <XAxis dataKey="model" {...AXIS} tickLine={false} />
        <YAxis {...AXIS} domain={[0, 1]} tickFormatter={(v: number) => pct(v)} tickLine={false} axisLine={false} />
        <Tooltip {...TOOLTIP} formatter={(v) => [pct(Number(v), 1), 'Win rate']} />
        <ReferenceLine y={fairShare} stroke="#fbb315" strokeDasharray="5 4"
          label={{ value: `fair share ${pct(fairShare)}`, position: 'right', fill: '#fbb315', fontSize: 10, fontFamily: 'IBM Plex Mono' }} />
        <Bar dataKey="awr" fill="#338ced" radius={[4, 4, 0, 0]} maxBarSize={72}>
          <ErrorBar dataKey="err" width={6} stroke="#eceae4" strokeWidth={1.5} />
          <LabelList dataKey="awrLabel" position="insideTop" fill="#0b0d11" fontSize={11} fontFamily="IBM Plex Mono" />
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}

export interface CompareRow { stage: string; before: number | null; after: number | null }

/** Before vs after per stage: two series, legend + direct labels (identity never colour-alone). */
export function BeforeAfterChart({ rows }: { rows: CompareRow[] }) {
  const data = rows.map((r) => ({
    ...r,
    beforeLabel: r.before === null ? '' : pct(r.before),
    afterLabel: r.after === null ? '' : pct(r.after),
  }))
  return (
    <div>
    <ul className="mb-2 flex justify-center gap-5 text-xs text-muted" aria-label="Legend">
      <li className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-[3px] bg-before" aria-hidden />Before (weak site)</li>
      <li className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-[3px] bg-after" aria-hidden />After (fixes applied)</li>
    </ul>
    <ResponsiveContainer width="100%" height={250}>
      <BarChart data={data} margin={{ top: 20, right: 8, left: -10, bottom: 0 }} barGap={2} barCategoryGap="26%">
        <CartesianGrid vertical={false} stroke="#1f242d" />
        <XAxis dataKey="stage" {...AXIS} tickLine={false} />
        <YAxis {...AXIS} domain={[0, 1]} tickFormatter={(v: number) => pct(v)} tickLine={false} axisLine={false} />
        <Tooltip {...TOOLTIP} formatter={(v, name) => [pct(Number(v), 1), name === 'before' ? 'Before' : 'After']} />
        <Bar dataKey="before" fill="#338ced" radius={[4, 4, 0, 0]} stroke="#12151b" strokeWidth={2}>
          <LabelList dataKey="beforeLabel" position="top" fill="#9a9ea8" fontSize={10} fontFamily="IBM Plex Mono" />
        </Bar>
        <Bar dataKey="after" fill="#e76624" radius={[4, 4, 0, 0]} stroke="#12151b" strokeWidth={2}>
          <LabelList dataKey="afterLabel" position="top" fill="#eceae4" fontSize={10} fontFamily="IBM Plex Mono" />
        </Bar>
      </BarChart>
    </ResponsiveContainer>
    </div>
  )
}
