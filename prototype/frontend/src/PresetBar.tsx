import type { Any } from './api'
import { wiringLabel } from './api'

// Keys a preset must never override from the current run, unless the preset itself sets them.
const KEEP = ['policy', 'battery_kwh', 'solar_kwp', 'solar_source']

/** Preset params, falling back to the old top-level evening_cap_kw. */
function presetParams(p: Any): Record<string, Any> {
  if (p?.params && typeof p.params === 'object') return p.params
  return p?.evening_cap_kw != null ? { evening_cap_kw: p.evening_cap_kw } : {}
}

function same(a: Any, b: Any): boolean {
  if (typeof a === 'number' || typeof b === 'number') {
    if (a == null || b == null) return false
    return Math.abs(Number(a) - Number(b)) < 1e-9
  }
  return a === b
}

/** The preset matching the current params; the most specific one wins when several match. */
function matchPreset(presets: Any[], params: Any): Any | null {
  let best: Any = null
  let bestN = -1
  for (const p of presets) {
    const pp = presetParams(p)
    const keys = Object.keys(pp)
    if (keys.length === 0) continue
    if (keys.every((k) => same(pp[k], params?.[k])) && keys.length > bestN) { best = p; bestN = keys.length }
  }
  return best
}

function describe(meta: Any, pp: Record<string, Any>): string {
  const bits: string[] = []
  if (pp.evening_cap_kw != null) bits.push(`evening limit ${pp.evening_cap_kw} kW`)
  if (pp.ev_vehicles != null) bits.push(pp.ev_vehicles > 0 ? `${pp.ev_vehicles} e-rickshaws at the hub` : 'no EV hub')
  if (pp.swap_kwh_day > 0) bits.push(`swap rack ${pp.swap_kwh_day} kWh a day`)
  if (pp.wiring != null) bits.push(wiringLabel(meta, pp.wiring).toLowerCase())
  if (pp.forecast_noise > 0) bits.push(`${Math.round(pp.forecast_noise * 100)}% forecast error`)
  return bits.join(', ')
}

export default function PresetBar({ sim, onApplied }: { sim: Any; onApplied?: () => void }) {
  const { meta, st, start } = sim
  const presets: Any[] = meta?.presets ?? []
  if (!st || presets.length === 0) return null
  const params = st.params ?? {}
  const cur = matchPreset(presets, params)
  const apply = (p: Any) => {
    const pp = presetParams(p)
    const body: Record<string, Any> = { ...params }
    delete body.days
    // Drop scenario keys that other presets set but this one does not, so the backend default applies
    // (e.g. leaving the EV hub preset removes the e-rickshaws again).
    for (const o of presets) for (const k of Object.keys(presetParams(o))) {
      if (!(k in pp) && !KEEP.includes(k)) delete body[k]
    }
    start({ ...body, ...pp, days: 7 })
    onApplied?.()
  }
  const line = cur ? describe(meta, presetParams(cur)) : ''
  return (
    <div className="card presetbar">
      <div className="row">
        <span className="lbl">Scenario</span>
        {presets.map((p) => (
          <button key={p.id} className={`btn chip ${cur?.id === p.id ? 'on' : ''}`} onClick={() => apply(p)}
            aria-pressed={cur?.id === p.id}>{p.label ?? p.id}</button>
        ))}
      </div>
      <div className="note" style={{ marginTop: 6 }}>
        {cur ? <><strong>{cur.label ?? cur.id}</strong>{line ? `: ${line}.` : '.'}</> : 'Custom settings (set in the operator view). Pick a scenario to reset.'}
        {' '}Restarts the 7-day run with the same policy, battery and solar.
      </div>
    </div>
  )
}
