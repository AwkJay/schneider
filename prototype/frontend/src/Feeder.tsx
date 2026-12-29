import { useEffect, useState } from 'react'
import { Area, Bar, BarChart, CartesianGrid, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { Any } from './api'
import { api, fmt, TIERS } from './api'

const tick = (v: number) => (Math.abs(v) >= 10 ? v.toFixed(0) : Math.abs(v) >= 1 ? v.toFixed(1).replace(/\.0$/, '') : String(Number(v.toPrecision(1))))
import { Kpi } from './Discom'
import FeederNotices from './FeederNotices'

const FPOL_COLOR: Record<string, string> = { none: '#5F6B7A', rotate: '#B42318', per_dt: '#B7791F', feeder: '#1F7A4D' }
const FPOL_SHORT: Record<string, string> = {
  none: 'No control', rotate: 'Rotating cuts (today)', per_dt: 'Caps, split per transformer', feeder: 'FeederFlex',
}
const AREAS = ['poorer area', 'mixed area', 'richer area']

type Opt = { budget: number; response: number; reconnect: number; cut: number; lifeline: number; coverage: number; solar: number; june: number; shift: number; enrol: number; older: number; storage: number }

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
  const [o, setO] = useState<Opt>({ budget: 0, response: 0.8, reconnect: 2, cut: 60, lifeline: 300, coverage: 100, solar: 100, june: 0, shift: 0, enrol: 100, older: 0, storage: 0 })
  const [got, setGot] = useState<{ q: string; r?: Any; err?: string } | null>(null)
  const [last, setLast] = useState<Any>(null)
  const [two, setTwo] = useState<{ hot?: Any; short?: Any; bat?: Any }>({})
  useEffect(() => {
    // headline for both evenings with default settings, shown above the controls
    api.feeder('budget_pct=0').then((x) => setTwo((t) => ({ ...t, hot: x }))).catch(() => {})
    api.feeder('budget_pct=80').then((x) => setTwo((t) => ({ ...t, short: x }))).catch(() => {})
    api.feeder('budget_pct=60&storage_kwh=500').then((x) => setTwo((t) => ({ ...t, bat: x }))).catch(() => {})
  }, [])
  const q = new URLSearchParams({ budget_pct: String(o.budget), response: String(o.response), reconnect_min: String(o.reconnect), cut_minutes: String(o.cut), lifeline_w: String(o.lifeline), coverage_pct: String(o.coverage), solar_pct: String(o.solar), solar_month: o.june ? 'jun' : 'apr', shift_pct: String(o.shift), enrol_pct: String(o.enrol), ratings: o.older ? 'older' : 'typical', storage_kwh: String(o.budget > 0 ? o.storage : 0) }).toString()
  useEffect(() => {
    let live = true
    api.feeder(q).then((x) => { if (live) { setGot({ q, r: x }); setLast(x) } }).catch((e) => { if (live) setGot({ q, err: String(e) }) })
    return () => { live = false }
  }, [q])
  const fresh = got?.q === q
  const r: Any = fresh && got?.r ? got.r : last
  const msg = !fresh ? (last ? 'Updating for the new settings, a few seconds. The numbers below are from the last settings.' : 'Simulating the feeder over 14 evenings, a few seconds.') : (got?.err ?? '')
  const shown: Any = r?.params ?? {}
  const pols: string[] = r ? Object.keys(r.policies) : []
  const shortage = shown.budget_frac != null
  const polName = (p: string) => (p === 'rotate' && shown.storage_kwh > 0 ? 'Rotating cuts + battery' : FPOL_SHORT[p])
  const base = r?.policies?.[shortage ? 'rotate' : 'none']
  const ff = r?.policies?.feeder
  const w = r?.warning
  const tiles: Any[] = w?.last_day?.transformers ?? []
  const pr: Any = r?.profile
  const dayData = pr ? pr.demand_kw.map((d: number, i: number) => {
    const mins = 6 * 60 + i * 15
    const hh = Math.floor(mins / 60) % 24
    const chg = pr.battery_charge_kw?.[i] ?? 0
    const dis = pr.battery_discharge_kw?.[i] ?? 0
    return { h: `${String(hh).padStart(2, '0')}:${String(mins % 60).padStart(2, '0')}`, demand: d, solar: pr.solar_kw[i],
      charge: pr.battery_charge_kw ? -chg : null, discharge: pr.battery_discharge_kw ? dis : null,
      supply: pr.grid_kw != null && mins >= 15 * 60 && mins < 23 * 60 ? pr.grid_kw + pr.solar_kw[i] + dis : null }
  }) : []
  const a23 = ff?.after23
  const a23i = ff?.after23_if_instant
  const val: Any = r?.value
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
          At 12:00 FeederFlex forecasts each transformer's evening peak from home smart-meter readings and the weather,
          and warns which will overload. Tonight it sets a limit on homes' meters instead of switching whole
          transformers off: every limit includes the same lifeline, up to {shown.lifeline_kw ? Math.round(shown.lifeline_kw * 1000) : 300} W (lights, fans, phone charging) and heavy
          appliances wait. All {r?.homes ? r.homes.toLocaleString('en-IN') : ''} homes, their loads and the weather are simulated.
        </div>
        {(two.hot || two.short) && (
          <div className="grid g4" style={{ marginTop: 8 }}>
            {two.hot && <Kpi label="Hot evening (common): minutes transformers are over rating" value={`${fmt(two.hot.policies.none.dt_overload_min)} → ${fmt(two.hot.policies.feeder.dt_overload_min)}`}
              sub="per evening, 20 transformers added up; no control, then FeederFlex" cls="ok" />}
            {two.hot && <Kpi label="Hot evening: noon warning on unseen days" value={`${two.hot.warning.model.caught} of ${two.hot.warning.overloads}`}
              sub={`overloads caught (${two.hot.warning.model.false_alarms} false); yesterday x weather ${two.hot.warning.yesterday_weather.caught} (${two.hot.warning.yesterday_weather.false_alarms} false)`} />}
            {two.short && <Kpi label="Mild shortage (80% of the evening peak): dark per home" value={`${fmt(avg(two.short.policies.rotate, 'total_dark_min'))} → ${fmt(avg(two.short.policies.feeder, 'total_dark_min'), 1)} min`}
              sub="rotating cuts, then FeederFlex" cls="ok" />}
            {two.bat && <Kpi label="Deep shortage (60%, stress test) + 500 kWh solar battery: dark per home" value={`${fmt(avg(two.bat.policies.rotate, 'total_dark_min'))} → ${fmt(avg(two.bat.policies.feeder, 'total_dark_min'), 1)} min`}
              sub="battery with rotating cuts, then battery + FeederFlex" cls="ok" />}
          </div>
        )}
        <div style={{ marginTop: 8 }}>
          <Chips label="Explore tonight" value={o.budget}
            opts={[[0, 'Hot evening, enough power (common)'], [80, 'Mild shortage: 80% of the peak'], [60, 'Deep shortage: 60% (stress test)'], [45, 'Very deep: 45%']]} on={(v) => setO({ ...o, budget: v })} />
          {o.budget > 0 && <Chips label="Shared battery at the substation, charged only from solar" value={o.storage}
            opts={[[0, 'None'], [500, '500 kWh'], [1000, '1 MWh'], [2000, '2 MWh']]} on={(v) => setO({ ...o, storage: v })} />}
        </div>
      </div>
      {msg && <div className="note">{msg}</div>}
      {r && (
        <>
          <div className="grid g4">
            {shortage ? <>
              <Kpi label="Dark per home: rotating cuts, then FeederFlex" value={`${fmt(avg(base, 'total_dark_min'), avg(base, 'total_dark_min') < 10 ? 1 : 0)} → ${fmt(avg(ff, 'total_dark_min'), 1)} min`}
                sub={`per evening; FeederFlex poorest ${fmt(ff.tiers[TIERS[0]].total_dark_min, 1)}, richest ${fmt(ff.tiers[TIERS[3]].total_dark_min, 1)}`} cls="ok" />
              <Kpi label={`Medical-device homes (${ff.exempt_homes})`} value={`${fmt(base.exempt_homes_dark_min)} → ${fmt(ff.exempt_homes_dark_min)} min`}
                sub="dark per evening; their meters are never limited" cls="ok" />
              <Kpi label="Home-hours of darkness avoided" value={fmt((avg(base, 'total_dark_min') - avg(ff, 'total_dark_min')) * r.homes / 60)}
                sub="on this feeder, per short evening" />
              <Kpi label="The cost: meter trips per home" value={fmt(avg(ff, 'trips_per_evening'), 1)}
                sub={`per evening, ${fmt(shown.reconnect_min ?? 2)} min each; ${fmt(ff.homes_dark_over_30_min_pct, 1)}% of homes dark over 30 min`} cls={avg(ff, 'trips_per_evening') > 3 ? 'warn' : ''} />
            </> : <>
              <Kpi label="Hottest transformer winding: no control, then FeederFlex" value={`${fmt(base.thermal.peak_hot_spot_c)} → ${fmt(ff.thermal.peak_hot_spot_c)} °C`}
                sub="hot-spot estimate; 98 °C is the usual design reference" cls="ok" />
              <Kpi label="Lowest voltage at a home" value={`${fmt(base.lv?.lowest_voltage_pu, 3)} → ${fmt(ff.lv?.lowest_voltage_pu, 3)} pu`}
                sub={`limit 0.94 pu; wire losses ${fmt(base.lv?.losses_pct_of_energy, 1)}% → ${fmt(ff.lv?.losses_pct_of_energy, 1)}% (modelled)`} />
              <Kpi label="Dark per home" value={`${fmt(avg(ff, 'total_dark_min'), 1)} min`} sub="per evening, FeederFlex" cls="ok" />
              <Kpi label="The cost: meter trips per home" value={fmt(avg(ff, 'trips_per_evening'), 2)} sub="per evening" />
            </>}
          </div>
          <details className="card">
            <summary><b>What if…</b> change the assumptions</summary>
            <div className="grid" style={{ gap: 8, marginTop: 8 }}>
            <Chips label="Lifeline in every home's limit" value={o.lifeline}
              opts={[[300, '300 W'], [500, '500 W']]} on={(v) => setO({ ...o, lifeline: v })} />
            <Chips label="Homes with a working smart meter" value={o.coverage}
              opts={[[100, 'All'], [75, '3 in 4']]} on={(v) => setO({ ...o, coverage: v })} />
            <Chips label="Homes that keep under their limit after a trip" value={o.response}
              opts={[[0.8, '8 in 10'], [0.5, '5 in 10']]} on={(v) => setO({ ...o, response: v })} />
            <Chips label="Meter reconnects after a trip in" value={o.reconnect}
              opts={[[2, '2 min'], [15, '15 min']]} on={(v) => setO({ ...o, reconnect: v })} />
            <Chips label="Solar plant at the substation" value={o.solar}
              opts={[[0, 'None'], [100, 'Normal'], [200, 'Double']]} on={(v) => setO({ ...o, solar: v })} />
            <Chips label="Solar weather (Nashik 2020)" value={o.june}
              opts={[[0, 'April, sunny'], [1, 'June, cloudy']]} on={(v) => setO({ ...o, june: v })} />
            <Chips label="Homes that move heavy use to the afternoon" value={o.shift}
              opts={[[0, 'None'], [20, '20% of it']]} on={(v) => setO({ ...o, shift: v })} />
            <Chips label="Transformers" value={o.older}
              opts={[[0, 'Typical (rated 1.0-1.2x their peak)'], [1, 'Older, heavily loaded (0.85-1.0x)']]} on={(v) => setO({ ...o, older: v })} />
            {!shortage && <Chips label="Homes signed up to the opt-in contract (hot evening)" value={o.enrol}
              opts={[[100, 'All'], [50, 'Half'], [25, '1 in 4']]} on={(v) => setO({ ...o, enrol: v })} />}
            {shortage && <Chips label="Rotating cut length" value={o.cut}
              opts={[[60, '1 hour'], [120, '2 hours']]} on={(v) => setO({ ...o, cut: v })} />}
            </div>
          </details>
          <div className="card">
            <h2>{pr?.battery_discharge_kw ? 'A typical test day: the battery stores spare solar by day and gives it back in the evening' : 'A typical test day on the feeder: the solar plant stops before the evening peak'}</h2>
            <div style={{ height: 240 }}>
              <ResponsiveContainer>
                <ComposedChart data={dayData}>
                  <CartesianGrid stroke="#e6e9ee" vertical={false} />
                  <XAxis dataKey="h" interval={7} /><YAxis unit=" kW" width={70} />
                  <Tooltip formatter={(v: Any) => `${Number(v).toFixed(0)} kW`} />
                  <Legend />
                  <Area dataKey="solar" name="Solar plant output" fill="#F2C94C" stroke="#B7791F" isAnimationActive={false} />
                  <Line dataKey="demand" name="Homes' demand" stroke="#1E2B3C" dot={false} isAnimationActive={false} />
                  {pr?.battery_charge_kw && <Area dataKey="charge" name="Battery charging (from solar)" fill="#9DC3E6" stroke="#2E75B6" isAnimationActive={false} />}
                  {pr?.battery_discharge_kw && <Area dataKey="discharge" name="Battery giving back" fill="#2E75B6" stroke="#1F4E79" isAnimationActive={false} />}
                  {shortage && <Line dataKey="supply" name={pr?.battery_discharge_kw ? 'Grid allocation + solar + battery' : 'Grid allocation + solar'} stroke="#B42318" strokeDasharray="5 3" dot={false} isAnimationActive={false} />}
                </ComposedChart>
              </ResponsiveContainer>
            </div>
            <div className="note">
              {r.solar?.label}; plant {fmt(r.solar?.plant_kwp)} kWp. Averages over the 14 test days, 06:00 to 01:00.{pr?.battery_charge_kw ? ' Charging is drawn below zero.' : ''}{' '}
              {pr?.battery_discharge_kw
                ? 'Without the battery, more solar does not reduce evening darkness, because the shortage starts after sunset. The battery moves spare daytime solar into the evening gap; the noon message also asks homes to run heavy appliances in the afternoon.'
                : 'More solar does not reduce evening darkness: the shortage starts after sunset. What solar can do is run heavy appliances in the afternoon, which the noon message asks homes to do, or charge a shared battery (pick one above).'}
            </div>
          </div>
          <div className="card">
            <h2>Noon warning on the hottest test evening, day {w.last_day.day} (forecast {w.last_day.temp_fc_c} °C, actual {w.last_day.temp_c} °C)</h2>
            <div className="note">Each box is one transformer: forecast evening peak as % of its rating. It warns above {fmt(100 - w.warn_margin_pct, 1)}% (the forecast's usual error below the rating), and warned boxes get limits tonight. "Went over" marks the ones that did (actual peak in the tooltip).</div>
            <div className="tiles" style={{ marginTop: 8 }}>
              {tiles.map((t) => {
                const pct = (t.forecast_peak_kw / t.rating_kw) * 100
                return (
                  <div key={t.idx} className={`tile ${t.warn ? 'tw' : ''}`} title={`${t.area}: rating ${t.rating_kw} kW, forecast ${t.forecast_peak_kw} kW, actual ${t.actual_peak_kw} kW`}>
                    <b>DT {t.idx + 1}</b>
                    <span>{fmt(pct)}%</span>
                    <small>{t.warn ? 'Warning' : 'OK'} · {t.area.split(' ')[0]}</small>
                    {t.overloaded && <small className="bad">Went over</small>}
                  </div>
                )
              })}
            </div>
          </div>
          <div className="card">
            <h2>How good is the noon warning? Tested on 14 days it was not fitted on</h2>
            <table>
              <thead><tr><th>Rule</th><th className="r">Overloads caught</th><th className="r">False alarms</th><th className="r">Missed</th><th className="r">Right when it warns</th></tr></thead>
              <tbody>
                {sc('model', 'FeederFlex: meters + weather')}
                {sc('yesterday', 'Yesterday was over')}
                {sc('yesterday_weather', 'Yesterday x weather')}
                {sc('no_weather', 'Meters, no weather')}
              </tbody>
            </table>
            <div className="note" style={{ marginTop: 6 }}>
              {w.transformer_evenings} transformer-evenings, median overload {fmt(w.overload_size_pct_median, 1)}% above rating,
              median forecast error {fmt(w.peak_error_pct_median, 1)}%. Warning comes 6 hours ahead; a meter on the
              transformer itself would see every overload but only as it happens. Across six simulated feeders it caught
              102 of 162 overloads with 131 false alarms; yesterday's peak times the weather caught 88 with 182 false alarms (docs/feeder_results.txt). A false
              alarm costs little: limits on a warned transformer rarely bind.
            </div>
          </div>
          <div className="grid g2">
            <div className="card">
              <h2>Minutes fully dark per home per evening, by group</h2>
              <div style={{ height: 280 }}>
                <ResponsiveContainer>
                  <BarChart data={byTier}>
                    <CartesianGrid stroke="#e6e9ee" vertical={false} />
                    <XAxis dataKey="tier" /><YAxis unit=" min" width={60} tickFormatter={tick} allowDecimals />
                    <Tooltip formatter={(v: Any) => `${Number(v).toFixed(1)} min`} />
                    <Legend />
                    {pols.map((p) => <Bar key={p} dataKey={p} name={polName(p)} fill={FPOL_COLOR[p]} isAnimationActive={false} />)}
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
                    <XAxis dataKey="area" tickFormatter={(a: string) => a.split(' ')[0]} /><YAxis unit=" min" width={60} tickFormatter={tick} />
                    <Tooltip formatter={(v: Any) => `${Number(v).toFixed(1)} min`} />
                    {pols.map((p) => <Bar key={p} dataKey={p} name={polName(p)} fill={FPOL_COLOR[p]} isAnimationActive={false} />)}
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <div className="note">Splitting the power per transformer leaves poorer areas darker, because their transformers have less room above the lifeline. Sharing across the feeder protects them. With an equal lifeline, richer homes trip more: their fridge and fans can be above it.</div>
            </div>
          </div>
          {shortage && <div className={`grid ${o.storage > 0 ? 'g2' : ''}`}>
            {shortage && o.storage > 0 && r.storage_cost?.kwh > 0 && (
              <div className="card">
                <h2>Shared solar battery: {fmt(o.storage)} kWh at the substation</h2>
                <div className="note">
                  Charged 06:00 to 15:00 only from solar above what the homes use then ({fmt(ff.storage.charged_from_solar_kwh_per_evening)} kWh a day),
                  then discharged where the noon forecast shows the evening shortfall ({fmt(ff.storage.discharged_kwh_per_evening)} kWh used an evening).
                  Dark minutes per home: rotating cuts with this battery {fmt(avg(base, 'total_dark_min'), 1)}, FeederFlex with it {fmt(avg(ff, 'total_dark_min'), 1)}.
                  Fair sharing matters when the battery is smaller than the shortage; with a battery big enough for the shortage, rotating cuts also get close to zero.
                </div>
                <table style={{ marginTop: 6 }}>
                  <tbody>
                    <tr><td>Cost to build (Indian 2026 prices)</td><td className="r">Rs {(r.storage_cost.capex_rs.low / 1e7).toFixed(2)} to {(r.storage_cost.capex_rs.high / 1e7).toFixed(2)} crore</td></tr>
                    <tr><td>Per home on the feeder, up front</td><td className="r">Rs {r.storage_cost.capex_per_home_rs.low.toLocaleString('en-IN')} to {r.storage_cost.capex_per_home_rs.high.toLocaleString('en-IN')}</td></tr>
                    <tr><td>Per home a month, after what moving solar into the evening earns</td><td className="r">Rs {r.storage_cost.net_per_home_per_month_rs.low} to {r.storage_cost.net_per_home_per_month_rs.high}</td></tr>
                  </tbody>
                </table>
                <div className="note" style={{ marginTop: 6 }}>Capex from IEEFA (Dec 2026) and a Jaipur distribution tender (Aug 2026); 2 hours of storage; 12-year life, 10% cost of capital, 300 cycles a year and 10% extra for a 2-hour battery are assumptions. The DISCOM would pay and recover it in tariffs, as Delhi's regulator allows for BRPL's substation batteries.</div>
              </div>
            )}
            {a23 && (
              <div className="card">
                <h2>After 11 pm: the limits lift and delayed use comes back</h2>
                <table>
                  <thead><tr><th>23:00 to 01:00</th><th className="r">Feeder peak, % of typical evening peak</th><th className="r">Minutes transformers overload</th></tr></thead>
                  <tbody>
                    <tr><td>Rotating cuts end at once</td><td className="r">{fmt(base.after23.feeder_peak_pct)}</td><td className="r">{fmt(base.after23.dt_overload_min)}</td></tr>
                    {a23i && <tr><td>FeederFlex, all limits lift at 23:00</td><td className="r">{fmt(a23i.feeder_peak_pct)}</td><td className="r">{fmt(a23i.dt_overload_min)}</td></tr>}
                    <tr><td>FeederFlex, staged release</td><td className="r">{fmt(a23.feeder_peak_pct)}</td><td className="r">{fmt(a23.dt_overload_min)}</td></tr>
                  </tbody>
                </table>
                <div className="note" style={{ marginTop: 6 }}>
                  Assumes 60% of the use that was held back comes back after 23:00. A staged release raises each
                  transformer's limits only as far as its forecast load leaves room under its rating, so returning pumps
                  and geysers wait their turn. {fmt(a23.still_waiting_kwh_at_01)} kWh is still waiting at 01:00.
                </div>
              </div>
            )}
          </div>}
          <div className="grid g2">
            <div className="card">
              <h2>All policies</h2>
              <table>
                <thead><tr><th>Policy</th><th className="r">Dark min</th><th className="r">Basic lost, poorest</th><th className="r">Trips</th><th className="r">Over rating</th><th className="r">Wire losses</th></tr></thead>
                <tbody>
                  {pols.map((p) => (
                    <tr key={p}>
                      <td>{polName(p)}</td>
                      <td className="r">{fmt(avg(r.policies[p], 'total_dark_min'), 1)}</td>
                      <td className="r">{fmt(r.policies[p].tiers[TIERS[0]].dark_min, 1)}</td>
                      <td className="r">{fmt(avg(r.policies[p], 'trips_per_evening'), 1)}</td>
                      <td className="r">{fmt(r.policies[p].dt_overload_min, 1)}</td>
                      <td className="r">{fmt(r.policies[p].lv?.losses_pct_of_energy, 1)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <div className="note" style={{ marginTop: 6 }}>
                Per home per evening. Over rating: minutes per evening transformers are overloaded, all added up. Wire
                losses: transformers and low-voltage lines, 15:00 to 01:00, as a share of the energy delivered, on an assumed
                network (modelled; lowest voltage {fmt(ff.lv?.lowest_voltage_pu, 3)} pu with FeederFlex).
                {ff.exempt_homes > 0 && ` Homes on the medical-device register (${ff.exempt_homes}) are dark ${fmt(ff.exempt_homes_dark_min)} min with FeederFlex${shortage ? `, ${fmt(base.exempt_homes_dark_min)} with rotating cuts` : ''}.`}{' '}
                Most of the gain over rotating cuts comes from using meter limits at all; sharing across the feeder adds
                protection for poorer areas.
              </div>
            </div>
            <div className="card">
              <h2>Transformer heat and what it is worth</h2>
              <div className="note">
                Hottest transformer hot spot: {fmt(ff.thermal.peak_hot_spot_c)} °C with FeederFlex
                ({fmt(base.thermal.peak_hot_spot_c)} °C {shortage ? 'with rotating cuts' : 'with no control'}); insulation ages
                fast only above 98 °C. The simulated overloads are small, so the heat model finds little ageing to save;
                the value is in avoided failures (below) and in fewer whole-transformer cuts.
              </div>
              {val && (
                <table style={{ marginTop: 6 }}>
                  <thead><tr><th>If this share of failures is overload-driven</th><th className="r">Saving per feeder per year</th></tr></thead>
                  <tbody>
                    {val.saving_per_feeder_per_year_rs.map((x: Any) => (
                      <tr key={x.overload_share}><td>{Math.round(x.overload_share * 100)}%, half of them prevented</td>
                        <td className="r">Rs {x.low.toLocaleString('en-IN')} to {x.high.toLocaleString('en-IN')}</td></tr>
                    ))}
                  </tbody>
                </table>
              )}
              {val && <div className="note" style={{ marginTop: 6 }}>
                {fmt(val.failures_per_feeder_year, 1)} failures a year on 20 transformers at Maharashtra's 8.85% rate, Rs
                {' '}{val.cost_per_failure_rs.low.toLocaleString('en-IN')} to {val.cost_per_failure_rs.high.toLocaleString('en-IN')} each
                (ICA India 2022, MSEDCL rates 2024-25). No source gives the overload share, so it is a range. For scale,
                the national programme already pays the meter contractor Rs {(val.meter_contractor_fee_per_feeder_year_rs.low / 1e5).toFixed(0)} to
                {' '}{(val.meter_contractor_fee_per_feeder_year_rs.high / 1e5).toFixed(0)} lakh a year for this feeder's meters; FeederFlex is software on top.
              </div>}
            </div>
          </div>
          <FeederNotices watts={shown.lifeline_kw ? Math.round(shown.lifeline_kw * 1000) : 300} mode={shortage ? 'shortage' : 'overload'} reconnect={shown.reconnect_min ?? 2} />
        </>
      )}
    </div>
  )
}
