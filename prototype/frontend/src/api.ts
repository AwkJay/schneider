/* eslint-disable @typescript-eslint/no-explicit-any */
export type Any = any

async function j(r: Response) {
  if (!r.ok) throw new Error(`${r.status} ${await r.text()}`)
  return r.json()
}
export const api = {
  meta: () => fetch('/api/meta').then(j),
  state: () => fetch('/api/sim/state').then(j),
  start: (body: Any) =>
    fetch('/api/sim/start', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then(j),
  step: (n: number) => fetch(`/api/sim/step?n=${n}`, { method: 'POST' }).then(j),
  fault: (active: boolean) =>
    fetch('/api/sim/fault', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ active }) }).then(j),
  household: (id: number) => fetch(`/api/household/${id}`).then(j),
  compare: (q: string) => fetch(`/api/compare?${q}`).then(j),
  capsweep: (q: string) => fetch(`/api/capsweep?${q}`).then(j),
  feeder: (q: string) => fetch(`/api/feeder?${q}`).then(j),
}

export const TIERS = ['T1 poorest', 'T2 low', 'T3 middle', 'T4 upper']
export const POLICY_LABEL: Record<string, string> = {
  none: 'No battery',
  greedy: 'Greedy battery',
  profit: 'Profit-first',
  fair: 'Fair rule',
}
export const POLICY_COLOR: Record<string, string> = {
  none: '#5F6B7A',
  greedy: '#B7791F',
  profit: '#B42318',
  fair: '#1F7A4D',
}
export const C = { ink: '#1E2B3C', grey: '#5F6B7A', green: '#1F7A4D', red: '#B42318', amber: '#B7791F' }

export const WIRING_FALLBACK = [
  { id: 'meter_cap', label: 'Smart-meter cap per home' },
  { id: 'hub_only', label: 'Switches at hub and heavy appliances only' },
]
export function wiringLabel(meta: Any, id: string | undefined): string {
  const opts: Any[] = meta?.wiring_options ?? WIRING_FALLBACK
  const w = id ?? 'meter_cap'
  return opts.find((o) => o.id === w)?.label ?? WIRING_FALLBACK.find((o) => o.id === w)?.label ?? w
}

/** Scenario keys sent to /api/sim/start and /api/compare (besides policy and days). */
export const SCENARIO_KEYS = [
  'evening_cap_kw', 'battery_kwh', 'solar_kwp', 'solar_source',
  'wiring', 'ev_vehicles', 'ev_kwh_each', 'ev_charger_kw', 'swap_kwh_day', 'forecast_noise',
]

/** Format a number or return '-' when missing. */
export function fmt(v: unknown, digits = 0): string {
  return typeof v === 'number' && Number.isFinite(v) ? v.toFixed(digits) : '-'
}
