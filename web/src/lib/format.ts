import type { components } from '../api/schema'

export type S = components['schemas']
export type Rate = S['Rate']

export const STAGES = ['search', 'fetch', 'read', 'choose', 'act'] as const
export type StageId = (typeof STAGES)[number]

export const STAGE_META: Record<StageId, { n: number; label: string; question: string; metric: string; tip: string }> = {
  search: {
    n: 1, label: 'Search', question: 'Can agents find you?', metric: 'Found rate',
    tip: 'Share of tasks where the customer appears in the top 3 of the Lab search index for at least one agent query.',
  },
  fetch: {
    n: 2, label: 'Fetch', question: 'Can agents load you?', metric: 'Fetch success',
    tip: 'Share of customer pages that return 2xx to an AI-agent user agent, without a challenge, in under 10 s.',
  },
  read: {
    n: 3, label: 'Read', question: 'Can agents understand you?', metric: 'Read coverage',
    tip: 'Share of owner-confirmed facts an LLM reader answers correctly from what the agent actually sees (raw + rendered).',
  },
  choose: {
    n: 4, label: 'Choose', question: 'Do agents pick you?', metric: 'Agent win rate',
    tip: 'How often models choose the customer from a shuffled, anonymised shelf, scored against fair share on held-out tasks.',
  },
  act: {
    n: 5, label: 'Act', question: 'Can agents finish the job?', metric: 'Completion',
    tip: 'Share of browser-agent runs that reach the booking review step without ever pressing the final, irreversible button.',
  },
}

export const pct = (x?: number | null, digits = 0): string =>
  x === null || x === undefined || Number.isNaN(x) ? '—' : `${(x * 100).toFixed(digits)}%`

export const ciText = (r?: Rate | null): string => (r ? `95% CI ${pct(r.ci_low)}–${pct(r.ci_high)}` : '')

export const signedPp = (x: number): string => `${x > 0 ? '+' : x < 0 ? '−' : '±'}${Math.abs(x).toFixed(1)} pp`

export const pValue = (p: number): string => (p < 0.001 ? 'p < 0.001' : `p = ${p.toFixed(3)}`)

export const siteLabel = (id: string): string =>
  id === 'customer' ? 'Your site' : id.replace(/^comp-/, 'Competitor ').toUpperCase().replace('COMPETITOR', 'Competitor')

export function download(filename: string, text: string): void {
  const url = URL.createObjectURL(new Blob([text], { type: 'text/plain;charset=utf-8' }))
  const a = Object.assign(document.createElement('a'), { href: url, download: filename })
  a.click()
  URL.revokeObjectURL(url)
}
