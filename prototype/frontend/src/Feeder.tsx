import { useEffect, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { Any } from './api'
import { api, fmt, TIERS } from './api'
import { Kpi } from './Discom'

const FPOL_COLOR: Record<string, string> = { none: '#5F6B7A', rotate: '#B42318', per_dt: '#B7791F', feeder: '#1F7A4D' }
const FPOL_SHORT: Record<string, string> = {
  none: 'No control', rotate: 'Rotating cuts (today)', per_dt: 'Caps, split per transformer', feeder: 'FeederFlex',
}
const AREAS = ['poorer area', 'mixed area', 'richer area']

type Opt = { budget: number; response: number; reconnect: number; cut: number }

function Chips({ label, value, opts, on }: { label: string; value: number; opts: [number, string][]; on: (v: number) => void }) {
  return (
    <div className="row">
      <span className="lbl">{label}</span>
      {opts.map(([v, l]) => (
        <button key={v} className={`btn chip ${value === v ? 'on' : ''}`} aria-pressed={value === v} onClick={() => on(v)}>{l}</button>
      ))}
    </div>
  )
}

function avg(o: Any, k: string): number {
  const v = TIERS.map((t) => o?.tiers?.[t]?.[k] ?? 0)
  const n = TIERS.map((t) => o?.tiers?.[t]?.homes ?? 0)
  const tot = n.reduce((a, b) => a + b, 0)
  return tot ? v.reduce((a, b, i) => a + b * n[i], 0) / tot : 0
}

export default function Feeder() {
  const [o, setO] = useState<Opt>({ budget: 60, response: 0.8, reconnect: 5, cut: 60 })
  const [got, setGot] = useState<{ q: string; r?: Any; err?: string } | null>(null)
  const q = new URLSearchParams({ budget_pct: String(o.budget), response: String(o.response), reconnect_min: String(o.reconnect), cut_minutes: String(o.cut) }).toString()
  useEffect(() => {
    let live = true
    api.feeder(q).then((x) => { if (live) setGot({ q, r: x }) }).catch((e) => { if (live) setGot({ q, err: String(e) }) })
    return () => { live = false }
  }, [q])
  const fresh = got?.q === q
  const r: Any = fresh ? got?.r : null
  const msg = !fresh ? 'Simulating 20 transformers and 3,100 homes over 14 evenings, a few seconds.' : (got?.err ?? '')
  const pols: string[] = r ? Object.keys(r.policies) : []
  const shortage = o.budget > 0
  const base = r?.policies?.[shortage ? 'rotate' : 'none']
  const ff = r?.policies?.feeder
  const w = r?.warning
  const tiles: Any[] = w?.last_day?.transformers ?? []
  const byTier = TIERS.map((t) => {
    const x: Any = { tier: t.split(' ')[0] }
    pols.forEach((p) => { x[p] = r.policies[p].tiers[t].total_dark_min })
    return x
  })
  const byArea = AREAS.map((a) => {
    const x: Any = { area: a }
    pols.forEach((p) => { x[p] = r.policies[p].areas[a].total_dark_min })
    return x
  })
  const sc = (k: string, name: string) => {
    const s = w?.[k]
    if (!s) return null
    return (
      <tr key={k}>
        <td>{name}</td>
        <td className="r">{s.caught} of {w.overloads}</td>
        <td className="r">{s.false_alarms}</td>
        <td className="r">{s.missed}</td>
        <td className="r">{s.precision == null ? '-' : `${Math.round(s.precision * 100)}%`}</td>
      </tr>
    )
  }
  return (
    <div className="grid">
      <div className="card">
        <h2>One feeder, 20 transformers: predict at noon, share fairly in the evening</h2>
        <div className="note" style={{ marginTop: 4 }}>
          1. At 12:00 FeederFlex forecasts each transformer's evening peak from yesterday's home smart-meter readings and
          the weather forecast, and warns which ones will go over their rating. 2. When the feeder gets less power than
          it needs, it does not switch whole transformers off in turn. It sets a power limit on every home's smart meter,
          so lights, fan and fridge stay on everywhere and heavy appliances wait. Warned transformers are kept under their
          rating the same way. All homes, loads and weather here are simulated.
        </div>
      </div>
      <div className="card presetbar grid" style={{ gap: 8 }}>
        <Chips label="Power the feeder gets in the evening" value={o.budget}
          opts={[[0, 'Enough (overloads only)'], [80, '80% of need'], [60, '60%'], [45, '45%']]} on={(v) => setO({ ...o, budget: v })} />
        <Chips label="Homes that keep under their limit after a trip" value={o.response}
          opts={[[0.8, '8 in 10'], [0.5, '5 in 10']]} on={(v) => setO({ ...o, response: v })} />
        <Chips label="Meter reconnects after a trip in" value={o.reconnect}
          opts={[[5, '5 min'], [15, '15 min']]} on={(v) => setO({ ...o, reconnect: v })} />
        {shortage && <Chips label="Rotating cut length" value={o.cut}
          opts={[[60, '1 hour'], [120, '2 hours']]} on={(v) => setO({ ...o, cut: v })} />}
      </div>
      {msg && <div className="note">{msg}</div>}
      {r && (
        <>
          <div className="grid g4">
            <Kpi label={shortage ? 'Dark per home, rotating cuts' : 'Transformers over rating, no control'}
              value={shortage ? `${fmt(avg(base, 'total_dark_min'))} min` : `${fmt(base.dt_overload_min)} min`}
              sub={shortage ? 'per evening, average over all homes' : 'transformer-minutes per evening, all 20'} cls="bad" />
            <Kpi label={shortage ? 'Dark per home, FeederFlex' : 'Transformers over rating, FeederFlex'}
              value={shortage ? `${fmt(avg(ff, 'total_dark_min'))} min` : `${fmt(ff.dt_overload_min)} min`}
              sub={shortage ? 'per evening; basic load first everywhere' : 'limits only on warned transformers'} cls="ok" />
            <Kpi label="Poorest homes, basic load lost" value={`${fmt(ff.tiers[TIERS[0]].dark_min)} min`}
              sub={shortage ? `rotating cuts: ${fmt(base.tiers[TIERS[0]].dark_min)} min per evening` : 'per evening, FeederFlex'} />
            <Kpi label="Meter trips per home" value={fmt(avg(ff, 'trips_per_evening'), 1)}
              sub="per evening, the cost of limits that guess loads" cls={avg(ff, 'trips_per_evening') > 3 ? 'warn' : ''} />
          </div>
          <div className="card">
            <h2>Noon warning for tonight, day {w.last_day.day} (forecast {w.last_day.temp_fc_c} °C, actual {w.last_day.temp_c} °C)</h2>
            <div className="note">Each box is one transformer: forecast evening peak as % of its rating. Red: warned. A cross marks the ones that did go over.</div>
            <div className="tiles" style={{ marginTop: 8 }}>
              {tiles.map((t) => {
                const pct = (t.forecast_peak_kw / t.rating_kw) * 100
                return (
                  <div key={t.idx} className={`tile ${t.warn ? 'tw' : ''}`} title={`${t.area}: rating ${t.rating_kw} kW, forecast ${t.forecast_peak_kw} kW, actual ${t.actual_peak_kw} kW`}>
                    <b>DT {t.idx + 1}</b>
                    <span>{fmt(pct)}%</span>
                    <small>{t.area.split(' ')[0]}{t.overloaded ? ' ✕' : ''}</small>
                  </div>
                )
              })}
            </div>
          </div>
          <div className="grid g2">
            <div className="card">
              <h2>Minutes fully dark per home per evening, by group</h2>
              <div style={{ height: 280 }}>
                <ResponsiveContainer>
                  <BarChart data={byTier}>
                    <CartesianGrid stroke="#e6e9ee" vertical={false} />
                    <XAxis dataKey="tier" /><YAxis unit=" min" width={60} />
                    <Tooltip formatter={(v: Any) => `${Number(v).toFixed(1)} min`} />
                    <Legend />
                    {pols.map((p) => <Bar key={p} dataKey={p} name={FPOL_SHORT[p]} fill={FPOL_COLOR[p]} isAnimationActive={false} />)}
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
            <div className="card">
              <h2>By area</h2>
              <div style={{ height: 280 }}>
                <ResponsiveContainer>
                  <BarChart data={byArea}>
                    <CartesianGrid stroke="#e6e9ee" vertical={false} />
                    <XAxis dataKey="area" tickFormatter={(a: string) => a.split(' ')[0]} /><YAxis unit=" min" width={60} />
                    <Tooltip formatter={(v: Any) => `${Number(v).toFixed(1)} min`} />
                    {pols.map((p) => <Bar key={p} dataKey={p} name={FPOL_SHORT[p]} fill={FPOL_COLOR[p]} isAnimationActive={false} />)}
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <div className="note">Splitting the budget per transformer leaves poorer areas darker, because their transformers have less room above basic load. Sharing across the feeder evens this out.</div>
            </div>
          </div>
          <div className="grid g2">
            <div className="card">
              <h2>How good is the noon warning? Tested on 14 days it was not fitted on</h2>
              <table>
                <thead><tr><th>Rule</th><th className="r">Overloads caught</th><th className="r">False alarms</th><th className="r">Missed</th><th className="r">Right when it warns</th></tr></thead>
                <tbody>
                  {sc('model', 'FeederFlex: meters + weather')}
                  {sc('yesterday', 'Yesterday was over')}
                  {sc('no_weather', 'Meters, no weather')}
                </tbody>
              </table>
              <div className="note" style={{ marginTop: 6 }}>
                {w.transformer_evenings} transformer-evenings, median overload {fmt(w.overload_size_pct_median, 1)}% above rating,
                median forecast error {fmt(w.peak_error_pct_median, 1)}%. Warning comes 6 hours ahead; a meter on the
                transformer itself would see every overload but only as it happens.
              </div>
            </div>
            <div className="card">
              <h2>All policies</h2>
              <table>
                <thead><tr><th>Policy</th><th className="r">Dark min</th><th className="r">Basic lost, poorest</th><th className="r">Trips</th><th className="r">Over rating</th></tr></thead>
                <tbody>
                  {pols.map((p) => (
                    <tr key={p}>
                      <td>{FPOL_SHORT[p]}</td>
                      <td className="r">{fmt(avg(r.policies[p], 'total_dark_min'), 1)}</td>
                      <td className="r">{fmt(r.policies[p].tiers[TIERS[0]].dark_min, 1)}</td>
                      <td className="r">{fmt(avg(r.policies[p], 'trips_per_evening'), 1)}</td>
                      <td className="r">{fmt(r.policies[p].dt_overload_min, 1)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <div className="note" style={{ marginTop: 6 }}>
                Per home per evening. Over rating: transformer-minutes per evening above rating, all 20 transformers.
                Most of the gain over rotating cuts comes from using meter limits at all; the feeder-wide split adds fairness between areas.
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  )
}
