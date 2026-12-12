import type { Rate } from '../api/client'

export const STAGES = ['search', 'fetch', 'read', 'choose', 'act'] as const
export type StageName = (typeof STAGES)[number]

export const STAGE_LABEL: Record<StageName, string> = {
  search: 'Search',
  fetch: 'Fetch',
  read: 'Read',
  choose: 'Choose',
  act: 'Act',
}

export const STAGE_QUESTION: Record<StageName, string> = {
  search: 'Is the site in the results agents get?',
  fetch: 'Can agents open it?',
  read: 'Do agents see the key facts?',
  choose: 'Do agents pick it over competitors?',
  act: 'Can agents book, buy or contact?',
}

export const STAGE_METRIC: Record<StageName, string> = {
  search: 'Found Rate',
  fetch: 'Fetch Rate',
  read: 'Read Coverage',
  choose: 'Agent Win Rate (held-out tasks)',
  act: 'Completion Rate',
}

export const pct = (x: number | null | undefined, digits = 0) =>
  x === null || x === undefined || Number.isNaN(x) ? '–' : `${(x * 100).toFixed(digits)}%`

export const ci = (r: Rate | null | undefined) =>
  r ? `95% CI ${pct(r.ci_low)}–${pct(r.ci_high)} · n=${r.denominator}${r.preliminary ? ' · preliminary' : ''}` : 'not measured'

export const scoreColor = (s: number | null | undefined) =>
  s === null || s === undefined ? 'text-slate-400' : s >= 70 ? 'text-emerald-600' : s >= 40 ? 'text-amber-600' : 'text-rose-600'

export const pval = (p: number) => (p < 0.001 ? 'p < 0.001' : `p = ${p.toFixed(3)}`)
