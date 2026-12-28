import { useState } from 'react'
import { Area, Bar, BarChart, CartesianGrid, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { Any } from './api'
import { C, POLICY_LABEL, TIERS, WIRING_FALLBACK } from './api'
import { Kpi } from './Discom'
import PresetBar from './PresetBar'

const NOISE_OPTS = [0, 0.05, 0.1, 0.2]

export default function Operator({ sim }: { sim: Any }) {
  const { st, meta, playing, setPlaying, speed, setSpeed, step, start, fault } = sim
  const [form, setForm] = useState<Any>(null)
  if (!st) return null
  const p = st.params ?? {}
  const f = form ?? {
    policy: p.policy, evening_cap_kw: p.evening_cap_kw, battery_kwh: p.battery_kwh,
    solar_kwp: p.solar_kwp, solar_source: p.solar_source,
    wiring: p.wiring ?? 'meter_cap', ev_vehicles: p.ev_vehicles ?? 0, ev_kwh_each: p.ev_kwh_each ?? 6,
    ev_charger_kw: p.ev_charger_kw, swap_kwh_day: p.swap_kwh_day ?? 0, forecast_noise: p.forecast_noise ?? 0,
  }
  const wiringOpts: Any[] = meta?.wiring_options ?? WIRING_FALLBACK
  const noiseOpts = NOISE_OPTS.includes(f.forecast_noise) ? NOISE_OPTS : [...NOISE_OPTS, f.forecast_noise].sort((a, b) => a - b)
  const set = (k: string, v: Any) => setForm({ ...f, [k]: v })
  const s = st.series
  const m = st.metrics
  const today = m.dark_min_today, avg = m.dark_min_avg_per_evening
  const gap = (() => { const v = Object.values(today) as number[]; return Math.max(...v) - Math.min(...v) })()
  const socData = s.hour.map((h: number, i: number) => ({ h, soc: s.soc_kwh[i], kw: s.battery_kw[i] }))
  const bars = TIERS.map((t) => ({ tier: t.split(' ')[0], today: today[t], avg: avg[t] }))
  const pubOk = meta?.solar?.public_file_present
  const cnt = [0, 0, 0, 0]
  st.houses.forEach((c: number) => cnt[c]++)
  return (
    <div className="grid">
      <PresetBar sim={sim} onApplied={() => setForm(null)} />
      <div className="card">
        <div className="row">
          <button className="btn primary" onClick={() => setPlaying(!playing)} disabled={st.done}>{playing ? 'Pause' : 'Play'}</button>
          <button className="btn" onClick={() => step(1)} disabled={st.done || playing}>Step 15 min</button>
          <label className="f">Speed
            <select value={speed} onChange={(e) => setSpeed(+e.target.value)}>
              <option value={1}>1 step / 0.5 s</option><option value={2}>2 steps</option>
              <option value={4}>1 h / tick</option><option value={12}>3 h / tick</option><option value={24}>6 h / tick</option>
            </select>
          </label>
          <span className="note">{st.clock}, step {st.step} of {st.total_steps}{st.done ? ' (finished)' : ''}</span>
          <span style={{ flex: 1 }} />
          <button className={`btn danger ${st.fault ? 'on' : ''}`} onClick={() => fault(!st.fault)}>
            {st.fault ? 'Clear controller fault' : 'Fail-safe test: stop controller'}
          </button>
        </div>
        {st.fault && <div className="bad" style={{ marginTop: 8 }}>
          Controller is down. Meter caps are lifted and any shortfall is shared equally by all homes. Flexible loads and EV chargers run unmanaged
          and the battery follows its local rule. The DISCOM limit is then not protected, which shows up as dark minutes in the
          evening.
        </div>}
      </div>

      <div className="grid g2">
        <div className="grid">
          <div className="grid g3">
            <Kpi label="Battery state of charge" value={`${st.battery.soc_pct.toFixed(0)}%`} sub={`${st.battery.kwh} kWh, ${st.battery.kw} kW`} />
            <Kpi label="Fairness gap (worst minus best tier)" value={`${gap.toFixed(0)} min`}
              sub={`latest evening (day ${m.dark_today_day}); run average ${m.fairness_gap_min_avg.toFixed(0)} min`}
              cls={gap > 30 ? 'bad' : 'ok'} />
            <Kpi label="Solve time per step" value={`${st.solve.last_ms.toFixed(0)} ms`}
              sub={`mean ${st.solve.mean_ms.toFixed(0)}, max ${st.solve.max_ms.toFixed(0)} ms, ${st.solve.n} solves`} />
          </div>
          <div className="grid" style={{ gridTemplateColumns: '1fr 1fr' }}>
            <div className="card">
              <h2>Minutes dark per tier</h2>
              <div className="note">Latest evening and run average.</div>
              <div style={{ height: 220 }}>
                <ResponsiveContainer>
                  <BarChart data={bars}>
                    <CartesianGrid stroke="#e6e9ee" vertical={false} />
                    <XAxis dataKey="tier" /><YAxis width={40} />
                    <Tooltip formatter={(v: Any) => `${Number(v).toFixed(0)} min`} />
                    <Legend />
                    <Bar dataKey="today" name="Latest evening" fill={C.ink} isAnimationActive={false} />
                    <Bar dataKey="avg" name="Run average" fill={C.amber} isAnimationActive={false} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
            <div className="card">
              <h2>Battery, day {st.day}</h2>
              <div style={{ height: 250 }}>
                <ResponsiveContainer>
                  <ComposedChart data={socData}>
                    <CartesianGrid stroke="#e6e9ee" vertical={false} />
                    <XAxis dataKey="h" type="number" domain={[0, 24]} ticks={[0, 6, 12, 18, 24]} />
                    <YAxis yAxisId="a" width={40} /><YAxis yAxisId="b" orientation="right" width={40} />
                    <Tooltip formatter={(v: Any) => (typeof v === 'number' ? v.toFixed(1) : v)} />
                    <Legend />
                    <Area yAxisId="a" dataKey="soc" name="SoC kWh" stroke={C.green} fill={C.green} fillOpacity={0.15} isAnimationActive={false} />
                    <Line yAxisId="b" dataKey="kw" name="kW (+ discharge)" stroke={C.ink} dot={false} isAnimationActive={false} />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
          <div className="card">
            <h2>Controller action log</h2>
            <div className="log">
              {st.log.map((l: Any, i: number) => (
                <div key={i} className={l.level === 'alert' ? 'alert' : ''}><span className="c">{l.clock}</span>{l.text}</div>
              ))}
            </div>
          </div>
        </div>

        <div className="grid" style={{ alignContent: 'start' }}>
          <div className="card">
            <h2>Scenario knobs</h2>
            <div className="row" style={{ marginTop: 8 }}>
              <label className="f">Policy
                <select value={f.policy} onChange={(e) => set('policy', e.target.value)}>
                  {Object.entries(POLICY_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                </select>
              </label>
              <label className="f">Evening limit (kW)
                <input type="number" min={5} max={60} step={1} value={f.evening_cap_kw} onChange={(e) => set('evening_cap_kw', +e.target.value)} />
              </label>
              <label className="f">Battery (kWh)
                <input type="number" min={0} max={200} step={5} value={f.battery_kwh} onChange={(e) => set('battery_kwh', +e.target.value)} />
              </label>
              <label className="f">Solar (kWp)
                <input type="number" min={0} max={200} step={5} value={f.solar_kwp} onChange={(e) => set('solar_kwp', +e.target.value)} />
              </label>
              <label className="f">Solar data
                <select value={f.solar_source} onChange={(e) => set('solar_source', e.target.value)}>
                  <option value="simulated">Simulated</option>
                  <option value="public" disabled={!pubOk}>Public data (PVGIS Nashik 2020)</option>
                </select>
              </label>
              <label className="f">Home control
                <select style={{ width: 230 }} value={f.wiring} onChange={(e) => set('wiring', e.target.value)}>
                  {wiringOpts.map((o: Any) => <option key={o.id} value={o.id}>{o.label}</option>)}
                </select>
              </label>
              <label className="f">E-rickshaws at hub
                <input type="number" min={0} max={100} step={1} value={f.ev_vehicles}
                  onChange={(e) => set('ev_vehicles', Math.max(0, Math.round(+e.target.value || 0)))} />
              </label>
              <label className="f">kWh per e-rickshaw per night
                <input type="number" min={0} max={30} step={0.5} value={f.ev_kwh_each} disabled={!(f.ev_vehicles > 0)}
                  onChange={(e) => set('ev_kwh_each', Math.max(0, +e.target.value || 0))} />
              </label>
              <label className="f">Swap rack kWh per day
                <input type="number" min={0} max={200} step={5} value={f.swap_kwh_day}
                  onChange={(e) => set('swap_kwh_day', Math.max(0, +e.target.value || 0))} />
              </label>
              <label className="f">Forecast error
                <select value={String(f.forecast_noise)} onChange={(e) => set('forecast_noise', +e.target.value)}>
                  {noiseOpts.map((v) => <option key={v} value={String(v)}>{Math.round(v * 100)}%</option>)}
                </select>
              </label>
            </div>
            <div className="note" style={{ marginTop: 6 }}>E-rickshaws 0 means no charging hub. Swap rack 0 means no battery-swap rack.</div>
            <div className="row" style={{ marginTop: 10 }}>
              <button className="btn primary" onClick={() => { start({ ...f, days: 7 }); setForm(null) }}>Apply and restart week</button>
            </div>
            <div className="note" style={{ marginTop: 6 }}>Solar does little for homes: the shortfall is in the evening when solar is zero. With an EV hub, solar hours are the cheap time to charge.</div>
          </div>
          <div className="card">
            <h2>Houses (150)</h2>
            <div className="houses" style={{ margin: '8px 0' }}>
              {st.houses.map((c: number, i: number) => <i key={i} className={`s${c}`} title={`house ${i}`} />)}
            </div>
            <div className="legend">
              <span style={{ ['--c' as Any]: C.green }}>ok {cnt[0]}</span>
              <span style={{ ['--c' as Any]: C.amber }}>flexible delayed {cnt[1]}</span>
              <span style={{ ['--c' as Any]: C.red }}>basic reduced {cnt[2]}</span>
              <span style={{ ['--c' as Any]: C.grey }}>fault mode {cnt[3]}</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
