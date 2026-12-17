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
