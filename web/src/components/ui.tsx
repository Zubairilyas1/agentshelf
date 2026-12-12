import { useRef, useState, type ButtonHTMLAttributes, type ReactNode } from 'react'
import { motion, useMotionValue, useSpring, useTransform } from 'motion/react'
import { AlertTriangle, CheckCircle2, CircleSlash, Info, OctagonX, Table2, BarChart3 } from 'lucide-react'
import clsx from 'clsx'

/** Panel with a subtle 3D tilt that follows the pointer (disabled for reduced motion by CSS). */
export function Card({ children, className, tilt = false }: {
  children: ReactNode; className?: string; tilt?: boolean
}) {
  const ref = useRef<HTMLDivElement>(null)
  const mx = useMotionValue(0)
  const my = useMotionValue(0)
  const rx = useSpring(useTransform(my, [-0.5, 0.5], [4, -4]), { stiffness: 200, damping: 20 })
  const ry = useSpring(useTransform(mx, [-0.5, 0.5], [-5, 5]), { stiffness: 200, damping: 20 })
  return (
    <motion.div
      ref={ref}
      style={tilt ? { rotateX: rx, rotateY: ry, transformPerspective: 900 } : undefined}
      onPointerMove={tilt ? (e) => {
        const r = ref.current?.getBoundingClientRect()
        if (!r) return
        mx.set((e.clientX - r.left) / r.width - 0.5)
        my.set((e.clientY - r.top) / r.height - 0.5)
      } : undefined}
      onPointerLeave={tilt ? () => { mx.set(0); my.set(0) } : undefined}
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, ease: [0.2, 0.7, 0.2, 1] }}
      className={clsx(
        'relative rounded-2xl border border-line bg-panel/90 p-5 shadow-[0_1px_0_0_rgb(255_255_255/0.04)_inset,0_20px_40px_-24px_rgb(0_0_0/0.8)]',
        className,
      )}
    >
      {children}
    </motion.div>
  )
}

export function Eyebrow({ children }: { children: ReactNode }) {
  return <p className="font-mono text-[11px] tracking-[0.18em] text-faint uppercase">{children}</p>
}

export function PageHeader({ eyebrow, title, children, actions }: {
  eyebrow: string; title: string; children?: ReactNode; actions?: ReactNode
}) {
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div className="max-w-2xl">
        <Eyebrow>{eyebrow}</Eyebrow>
        <h1 className="mt-1 font-display text-3xl font-semibold tracking-tight text-paper sm:text-4xl">{title}</h1>
        {children && <p className="mt-2 text-[15px] leading-relaxed text-muted">{children}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </header>
  )
}

export function Button({ variant = 'primary', className, children, ...rest }: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: 'primary' | 'ghost' | 'quiet'
}) {
  return (
    <button
      {...rest}
      className={clsx(
        'inline-flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-medium transition-all active:translate-y-px disabled:cursor-not-allowed disabled:opacity-40',
        variant === 'primary' && 'bg-signal text-ink shadow-[0_6px_0_0_var(--color-signal-deep)] hover:brightness-110 active:shadow-[0_2px_0_0_var(--color-signal-deep)] active:translate-y-1',
        variant === 'ghost' && 'border border-line bg-raised text-paper hover:border-faint',
        variant === 'quiet' && 'text-muted hover:text-paper',
        className,
      )}
    >
      {children}
    </button>
  )
}

export type Tone = 'good' | 'warn' | 'serious' | 'critical' | 'neutral' | 'signal'

const TONE: Record<Tone, string> = {
  good: 'text-good border-good/35 bg-good/10',
  warn: 'text-warn border-warn/35 bg-warn/10',
  serious: 'text-serious border-serious/35 bg-serious/10',
  critical: 'text-critical border-critical/40 bg-critical/10',
  neutral: 'text-muted border-line bg-raised',
  signal: 'text-signal border-signal/35 bg-signal/10',
}

export function Badge({ tone = 'neutral', children, className }: { tone?: Tone; children: ReactNode; className?: string }) {
  return (
    <span className={clsx('inline-flex items-center gap-1 rounded-md border px-1.5 py-0.5 font-mono text-[11px] font-semibold', TONE[tone], className)}>
      {children}
    </span>
  )
}

/** Status never relies on colour alone: icon + text label always. */
export function Status({ ok, label, warn = false }: { ok: boolean | null; label: string; warn?: boolean }) {
  if (ok === null) return <Badge><CircleSlash size={12} aria-hidden /> {label}</Badge>
  if (ok) return <Badge tone="good"><CheckCircle2 size={12} aria-hidden /> {label}</Badge>
  if (warn) return <Badge tone="warn"><AlertTriangle size={12} aria-hidden /> {label}</Badge>
  return <Badge tone="critical"><OctagonX size={12} aria-hidden /> {label}</Badge>
}

export function Tip({ text }: { text: string }) {
  const [open, setOpen] = useState(false)
  return (
    <span className="relative inline-flex align-middle">
      <button
        type="button" aria-label={text}
        className="text-faint hover:text-paper"
        onMouseEnter={() => setOpen(true)} onMouseLeave={() => setOpen(false)}
        onFocus={() => setOpen(true)} onBlur={() => setOpen(false)}
      >
        <Info size={13} aria-hidden />
      </button>
      {open && (
        <span role="tooltip" className="absolute top-5 left-1/2 z-50 w-64 -translate-x-1/2 rounded-lg border border-line bg-raised p-2.5 text-xs leading-relaxed text-paper shadow-xl">
          {text}
        </span>
      )}
    </span>
  )
}

/** Chart / table switch: every chart has a table alternative (NFR-U). */
export function ViewToggle({ table, onChange }: { table: boolean; onChange: (t: boolean) => void }) {
  return (
    <div className="inline-flex rounded-lg border border-line bg-raised p-0.5 text-xs" role="group" aria-label="View">
      <button type="button" aria-pressed={!table} onClick={() => onChange(false)}
        className={clsx('flex items-center gap-1 rounded-md px-2 py-1', !table ? 'bg-panel text-paper' : 'text-faint')}>
        <BarChart3 size={12} aria-hidden /> Chart
      </button>
      <button type="button" aria-pressed={table} onClick={() => onChange(true)}
        className={clsx('flex items-center gap-1 rounded-md px-2 py-1', table ? 'bg-panel text-paper' : 'text-faint')}>
        <Table2 size={12} aria-hidden /> Table
      </button>
    </div>
  )
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="rounded-2xl border border-dashed border-line px-6 py-12 text-center">
      <p className="font-display text-lg text-paper">{title}</p>
      {children && <div className="mx-auto mt-2 max-w-md text-sm text-muted">{children}</div>}
    </div>
  )
}

export function Table({ head, children, caption }: { head: ReactNode[]; children: ReactNode; caption?: string }) {
  return (
    <div className="scroll-thin overflow-x-auto">
      <table className="w-full text-left text-sm">
        {caption && <caption className="sr-only">{caption}</caption>}
        <thead>
          <tr className="border-b border-line font-mono text-[11px] tracking-wider text-faint uppercase">
            {head.map((h, i) => <th key={i} scope="col" className="px-3 py-2 font-medium">{h}</th>)}
          </tr>
        </thead>
        <tbody className="divide-y divide-line/70 [&_td]:px-3 [&_td]:py-2.5 [&_td]:align-top">{children}</tbody>
      </table>
    </div>
  )
}

export function Meter({ value, tone = 'signal' }: { value: number; tone?: 'signal' | 'before' | 'after' }) {
  const bg = tone === 'signal' ? 'bg-signal' : tone === 'before' ? 'bg-before' : 'bg-after'
  return (
    <div className="h-1.5 w-full overflow-hidden rounded-full bg-raised">
      <motion.div className={clsx('h-full rounded-full', bg)} initial={{ width: 0 }}
        animate={{ width: `${Math.max(0, Math.min(1, value)) * 100}%` }} transition={{ duration: 0.8, ease: 'easeOut' }} />
    </div>
  )
}
