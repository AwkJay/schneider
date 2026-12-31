import { useEffect, useState } from 'react'
import { Area, Bar, BarChart, CartesianGrid, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { Any } from './api'
import { api, fmt, TIERS } from './api'

const tick = (v: number) => (Math.abs(v) >= 10 ? v.toFixed(0) : Math.abs(v) >= 1 ? v.toFixed(1).replace(/\.0$/, '') : String(Number(v.toPrecision(1))))
import { Blocks, Windows } from './Evening'
import FeederLine from './FeederLine'
import FeederNotices from './FeederNotices'

const FPOL_COLOR: Record<string, string> = { none: 'var(--c-none)', rotate: 'var(--c-cut)', per_dt: 'var(--c-split)', feeder: 'var(--c-flex)' }
const FPOL_SHORT: Record<string, string> = {
  none: 'No control', rotate: 'Areas cut in turn', per_dt: 'Limits, split per transformer', feeder: 'FeederFlex',
}
const AREAS = ['poorer area', 'mixed area', 'richer area']

type Opt = { budget: number; response: number; reconnect: number; cut: number; lifeline: number; coverage: number; solar: number; june: number; shift: number; enrol: number; older: number; storage: number }

function Chips({ label, value, opts, on }: { label: string; value: number; opts: [number, string][]; on: (v: number) => void }) {
  return (
    <div className="pick" role="group" aria-label={label}>
      <span className="lbl">{label}</span>
      <span className="seg">
        {opts.map(([v, l]) => (
          <button key={v} className={value === v ? 'on' : ''} aria-pressed={value === v} onClick={() => on(v)}>{l}</button>
        ))}
      </span>
    </div>
  )
}

function Fact({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return <div className="fact"><dt>{label}</dt><dd>{value}</dd>{sub && <dd className="sub">{sub}</dd>}</div>
}

const START: Opt = { budget: 60, response: 0.8, reconnect: 2, cut: 60, lifeline: 300, coverage: 100, solar: 100, june: 0, shift: 0, enrol: 100, older: 0, storage: 500 }

function avg(o: Any, k: string): number {
  const v = TIERS.map((t) => o?.tiers?.[t]?.[k] ?? 0)
  const n = TIERS.map((t) => o?.tiers?.[t]?.homes ?? 0)
  const tot = n.reduce((a, b) => a + b, 0)
  return tot ? v.reduce((a, b, i) => a + b * n[i], 0) / tot : 0
}

export default function Feeder() {
  const [o, setO] = useState<Opt>(START)
  const [got, setGot] = useState<{ q: string; r?: Any; err?: string } | null>(null)
  const [last, setLast] = useState<Any>(null)
  const [plain, setPlain] = useState<{ q: string; dark: number } | null>(null)
  const ask = (storage: number) => new URLSearchParams({ budget_pct: String(o.budget), response: String(o.response), reconnect_min: String(o.reconnect), cut_minutes: String(o.cut), lifeline_w: String(o.lifeline), coverage_pct: String(o.coverage), solar_pct: String(o.solar), solar_month: o.june ? 'jun' : 'apr', shift_pct: String(o.shift), enrol_pct: String(o.enrol), ratings: o.older ? 'older' : 'typical', storage_kwh: String(storage) }).toString()
  const q = ask(o.budget > 0 ? o.storage : 0)
  const q0 = o.budget > 0 && o.storage > 0 ? ask(0) : ''
  useEffect(() => {
    let live = true
    api.feeder(q).then((x) => { if (live) { setGot({ q, r: x }); setLast(x) } }).catch((e) => { if (live) setGot({ q, err: String(e) }) })
    return () => { live = false }
  }, [q])
  useEffect(() => {
    // the same evening without a battery: today's cuts, for the first row of windows
    let live = true
    if (q0) api.feeder(q0).then((x) => { if (live) setPlain({ q: q0, dark: avg(x.policies.rotate, 'total_dark_min') }) }).catch(() => {})
    return () => { live = false }
  }, [q0])
  const fresh = got?.q === q
  const r: Any = fresh && got?.r ? got.r : last
  const shown: Any = r?.params ?? {}
  const pols: string[] = r ? Object.keys(r.policies) : []
  const shortage = shown.budget_frac != null
  const polName = (p: string) => (p === 'rotate' && shown.storage_kwh > 0 ? 'Cuts + battery' : FPOL_SHORT[p])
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
  const top = Math.max(0, ...dayData.map((d: Any) => Math.max(d.demand, d.solar, d.supply ?? 0)))
  const low = Math.floor(Math.min(0, ...dayData.map((d: Any) => d.charge ?? 0)) / 50) * 50
  const ticks = Array.from({ length: Math.ceil(top / 400) + 1 }, (_, i) => i * 400)
  const a23 = ff?.after23
  const a23i = ff?.after23_if_instant
  const val: Any = r?.value
  const byTier = TIERS.map((t) => {
    const x: Any = { tier: t[3].toUpperCase() + t.slice(4) }
    pols.forEach((p) => { x[p] = r.policies[p].tiers[t].total_dark_min })
    return x
  })
  const byArea = AREAS.map((a) => {
    const x: Any = { area: a[0].toUpperCase() + a.slice(1, a.indexOf(' ')) }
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
  const short = o.budget > 0
  const failed = fresh && got?.err ? got.err.replace(/^Error: \d+ /, '') : ''
  const ready = r && shortage === short && !failed
  const warned = tiles.filter((t) => t.warn).length
  const changed = JSON.stringify({ ...o, budget: 0, storage: 0 }) !== JSON.stringify({ ...START, budget: 0, storage: 0 })
  const cutsName = shown.storage_kwh > 0 ? 'Cuts + battery' : 'Areas cut in turn'
  const battery = !!pr?.battery_discharge_kw
  const inr = (v: number) => v.toLocaleString('en-IN')
  return (
    <>
      <section className="sky">
        <div className="wrap">
          <h1>{short ? `Supply is ${o.budget}% of the evening peak. How long is each home dark?` : 'Enough power, but a hot evening. Which transformers carry too much?'}</h1>
          <p className="lead">
            One simulated feeder: 20 transformers, 3,100 homes, 14 test evenings. The solar curve is real weather data for Nashik.
            {o.budget > 0 && o.budget < 80 ? ' A shortage this deep is a stress test. It is rare today.' : ''}{!short ? ' This is the common case.' : ''}
          </p>
          <div className="controls">
            <Chips label="Evening" value={o.budget} opts={[[0, 'Hot, enough power'], [80, 'Mild shortage: 80%'], [60, 'Deep shortage: 60%'], [45, 'Very deep: 45%']]} on={(v) => setO({ ...o, budget: v })} />
            {short && <Chips label="Shared battery, filled only by solar" value={o.storage} opts={[[0, 'None'], [500, '500 kWh'], [1000, '1 MWh'], [2000, '2 MWh']]} on={(v) => setO({ ...o, storage: v })} />}
          </div>
          {short
            ? <Windows busy={!fresh} rows={[
              ...(q0 ? [{ name: 'Areas cut in turn, today', value: plain?.q === q0 ? plain.dark : null }] : []),
              { name: q0 ? 'Same cuts, with the battery' : 'Areas cut in turn, today', value: ready ? avg(base, 'total_dark_min') : null },
              { name: q0 ? 'FeederFlex, with the battery' : 'FeederFlex limits only', value: ready ? avg(ff, 'total_dark_min') : null }]} />
            : <Blocks busy={!fresh} rows={[
              { name: 'No control, today', value: ready ? base.dt_overload_min : null },
              { name: 'FeederFlex', value: ready ? ff.dt_overload_min : null }]} />}
          <p className="status" role="status">{!fresh ? (last ? 'Working out the new settings. The numbers are from the last ones.' : 'Simulating 14 evenings. This takes a few seconds.') : ''}</p>
          {failed && <p className="problem" role="alert">{failed} The page below still shows the last settings. <button type="button" onClick={() => setO(START)}>Reset the settings</button></p>}
        </div>
      </section>
      {r && <div className={`wrap page ${!fresh || failed ? 'busy' : ''}`}>
        <dl className="facts">
          {shortage ? <>
            <Fact label={`Homes with medical devices (${ff.exempt_homes})`} value={`${fmt(base.exempt_homes_dark_min)} to ${fmt(ff.exempt_homes_dark_min)} min`} sub={`Dark time: ${cutsName.toLowerCase()}, then FeederFlex. Their meters are never limited.`} />
            <Fact label="Poorest and richest homes" value={`${fmt(ff.tiers[TIERS[0]].total_dark_min, 1)} and ${fmt(ff.tiers[TIERS[3]].total_dark_min, 1)} min`} sub="Dark time with FeederFlex, per evening." />
            <Fact label="Darkness avoided" value={`${inr(Math.round((avg(base, 'total_dark_min') - avg(ff, 'total_dark_min')) * r.homes / 60))} home-hours`} sub={`Per evening on this feeder, against ${cutsName.toLowerCase()}.`} />
            <Fact label="The cost for homes" value={`${fmt(avg(ff, 'trips_per_evening'), 1)} meter trips`} sub={`Per home per evening, ${fmt(shown.reconnect_min ?? 2)} min each. ${fmt(ff.homes_dark_over_30_min_pct, 1)}% of homes are dark over 30 min.`} />
          </> : <>
            <Fact label="Hottest transformer winding" value={`${fmt(base.thermal.peak_hot_spot_c)} to ${fmt(ff.thermal.peak_hot_spot_c)} °C`} sub="No control, then FeederFlex. An estimate; 98 °C is the usual design reference." />
            <Fact label="Lowest voltage at a home" value={`${fmt(base.lv?.lowest_voltage_pu, 3)} to ${fmt(ff.lv?.lowest_voltage_pu, 3)} pu`} sub={`The limit is 0.94 pu. Wire losses ${fmt(base.lv?.losses_pct_of_energy, 1)}%, then ${fmt(ff.lv?.losses_pct_of_energy, 1)}% (modelled).`} />
            <Fact label="Dark time per home" value={`${fmt(avg(ff, 'total_dark_min'), 1)} min`} sub="Per evening, with FeederFlex." />
            <Fact label="The cost for homes" value={`${fmt(avg(ff, 'trips_per_evening'), 2)} meter trips`} sub="Per home per evening." />
          </>}
        </dl>

        <details className="whatif" open={changed || undefined}>
          <summary>What if the assumptions are wrong? Change them</summary>
          <div className="picks">
            <Chips label="Basic amount in every home's limit" value={o.lifeline} opts={[[300, '300 W'], [500, '500 W']]} on={(v) => setO({ ...o, lifeline: v })} />
            <Chips label="Homes with a working smart meter" value={o.coverage} opts={[[100, 'All'], [75, '3 in 4']]} on={(v) => setO({ ...o, coverage: v })} />
            <Chips label="Homes that stay under the limit after a trip" value={o.response} opts={[[0.8, '8 in 10'], [0.5, '5 in 10']]} on={(v) => setO({ ...o, response: v })} />
            <Chips label="Meter comes back after" value={o.reconnect} opts={[[2, '2 min'], [15, '15 min']]} on={(v) => setO({ ...o, reconnect: v })} />
            <Chips label="Solar plant at the substation" value={o.solar} opts={[[0, 'None'], [100, 'Normal'], [200, 'Double']]} on={(v) => setO({ ...o, solar: v })} />
            <Chips label="Solar weather, Nashik 2020" value={o.june} opts={[[0, 'April, sunny'], [1, 'June, cloudy']]} on={(v) => setO({ ...o, june: v })} />
            <Chips label="Heavy use moved to the afternoon" value={o.shift} opts={[[0, 'None'], [20, '20% of it']]} on={(v) => setO({ ...o, shift: v })} />
            <Chips label="Transformer rating against its usual peak" value={o.older} opts={[[0, 'Typical, 1.0 to 1.2x'], [1, 'Older, 0.85 to 1.0x']]} on={(v) => setO({ ...o, older: v })} />
            {!short && <Chips label="Homes that joined the evening plan" value={o.enrol} opts={[[100, 'All'], [50, 'Half'], [25, '1 in 4']]} on={(v) => setO({ ...o, enrol: v })} />}
            {short && <Chips label="Length of each area cut" value={o.cut} opts={[[60, '1 hour'], [120, '2 hours']]} on={(v) => setO({ ...o, cut: v })} />}
          </div>
        </details>

        <section>
          <h2>Noon warning: {warned} of 20 transformers may overload tonight</h2>
          <p className="lede">
            This is the hottest test evening (forecast {w.last_day.temp_fc_c} °C, actual {w.last_day.temp_c} °C). Each bar is a transformer's forecast evening peak, and the line across it is its rating.
            Red means a warning above {fmt(100 - w.warn_margin_pct, 1)}%, six hours ahead, and a limit for its homes tonight. "Over" marks the ones that really went over their rating.
          </p>
          <FeederLine tiles={tiles} storage={shortage ? shown.storage_kwh ?? 0 : 0} supply={shortage ? `${Math.round(shown.budget_frac * 100)}% of peak` : 'enough'} solar={r.solar?.plant_kwp ? `${inr(Math.round(r.solar.plant_kwp))} kWp` : 'none'} />
          <div className="split">
            <div className="scroll"><table>
              <caption>How good is the warning? Tested on 14 days it had not seen</caption>
              <thead><tr><th>Rule</th><th className="r">Overloads caught</th><th className="r">False alarms</th><th className="r">Missed</th><th className="r">Right when it warns</th></tr></thead>
              <tbody>
                {sc('model', 'FeederFlex: meters + weather')}
                {sc('yesterday_weather', 'Yesterday x weather')}
                {sc('yesterday', 'Yesterday was over')}
                {sc('no_weather', 'Meters, no weather')}
              </tbody>
            </table></div>
            <p className="note">
              {w.transformer_evenings} transformer-evenings. The median overload is {fmt(w.overload_size_pct_median, 1)}% above rating and the median forecast error is {fmt(w.peak_error_pct_median, 1)}%.
              Across six simulated feeders the warning caught 102 of 162 overloads, with 131 false alarms. Yesterday's peak times the weather caught 88, with 182 false alarms.
              A false alarm costs little, because limits on a warned transformer rarely bind.
            </p>
          </div>
        </section>

        <section>
          <h2>{battery ? 'Midday sun, used at 9 pm' : 'Solar stops before the evening peak'}</h2>
          <p className="lede">
            {battery
              ? 'The battery takes only solar that homes do not need, and gives it back when the shortage starts after sunset.'
              : 'More solar alone does not shorten the dark time. It can run heavy machines in the afternoon, which the noon message asks for, or fill a shared battery.'}
          </p>
          <div className="chart" style={{ height: 320 }}>
            <ResponsiveContainer>
              <ComposedChart data={dayData} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
                <CartesianGrid stroke="var(--grid)" vertical={false} />
                <XAxis dataKey="h" interval={11} tickLine={false} axisLine={{ stroke: 'var(--grid)' }} /><YAxis unit=" kW" width={76} domain={[low, 400 * (ticks.length - 1)]} ticks={ticks} tickLine={false} axisLine={false} />
                <Tooltip formatter={(v: Any) => `${Number(v).toFixed(0)} kW`} />
                <Legend />
                <Area dataKey="solar" name="Solar plant" fill="var(--sun)" fillOpacity={1} stroke="none" legendType="square" isAnimationActive={false} />
                {pr?.battery_charge_kw && <Area dataKey="charge" name="Battery fills" fill="var(--bat-soft)" fillOpacity={1} stroke="none" legendType="square" isAnimationActive={false} />}
                {battery && <Area dataKey="discharge" name="Battery gives" fill="var(--bat)" fillOpacity={1} stroke="none" legendType="square" isAnimationActive={false} />}
                {shortage && <Line dataKey="supply" name={battery ? 'Grid share + solar + battery' : 'Grid share + solar'} stroke="var(--alert)" strokeWidth={2} strokeDasharray="6 4" legendType="plainline" dot={false} isAnimationActive={false} />}
                <Line dataKey="demand" name="What homes use" stroke="var(--ink)" strokeWidth={2.5} legendType="plainline" dot={false} isAnimationActive={false} />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
          <p className="note">{r.solar?.label}. Averages over the 14 test days, 6 am to 1 am.{pr?.battery_charge_kw ? ' Filling is drawn below zero.' : ''}</p>
          {shortage && o.storage > 0 && r.storage_cost?.kwh > 0 && ff.storage && (
            <div className="split">
              <div className="scroll"><table>
                <caption>What the {fmt(shown.storage_kwh)} kWh battery costs</caption>
                <tbody>
                  <tr><td>To build, at 2026 Indian prices</td><td className="r">₹{(r.storage_cost.capex_rs.low / 1e7).toFixed(2)} to {(r.storage_cost.capex_rs.high / 1e7).toFixed(2)} crore</td></tr>
                  <tr><td>Per home, up front</td><td className="r">₹{inr(r.storage_cost.capex_per_home_rs.low)} to {inr(r.storage_cost.capex_per_home_rs.high)}</td></tr>
                  <tr className="key"><td>Per home a month, after what the stored solar earns</td><td className="r">₹{r.storage_cost.net_per_home_per_month_rs.low} to {r.storage_cost.net_per_home_per_month_rs.high}</td></tr>
                </tbody>
              </table></div>
              <p className="note">
                It takes {fmt(ff.storage.charged_from_solar_kwh_per_evening)} kWh of spare solar a day and gives {fmt(ff.storage.discharged_kwh_per_evening)} kWh in the evening.
                The DISCOM pays and recovers it in the tariff, as Delhi's regulator allows for BRPL's substation batteries. Prices from IEEFA (Dec 2026) and a Jaipur tender (Aug 2026).
                A 12-year life, 10% cost of capital and 300 cycles a year are assumptions.
              </p>
            </div>
          )}
        </section>

        <section>
          <h2>Who is still in the dark</h2>
          <p className="lede">Minutes fully dark per home, per evening. Every home gets the same basic amount, so richer homes trip more: their fridge and fans can need more than the limit.</p>
          <div className="duo">
            {([['By income group', byTier, 'tier'], ['By area', byArea, 'area']] as [string, Any[], string][]).map(([title, data, key]) => (
              <div key={key}>
                <h3>{title}</h3>
                <div className="chart" style={{ height: 260 }}>
                  <ResponsiveContainer>
                    <BarChart data={data} barGap={2} barCategoryGap="24%" margin={{ top: 8, right: 0, bottom: 0, left: 0 }}>
                      <CartesianGrid stroke="var(--grid)" vertical={false} />
                      <XAxis dataKey={key} tickLine={false} axisLine={{ stroke: 'var(--grid)' }} /><YAxis unit=" min" width={64} tickFormatter={tick} tickLine={false} axisLine={false} />
                      <Tooltip formatter={(v: Any) => `${Number(v).toFixed(1)} min`} cursor={{ fill: 'var(--soft)' }} />
                      <Legend />
                      {pols.map((p) => <Bar key={p} dataKey={p} name={polName(p)} fill={FPOL_COLOR[p]} radius={[4, 4, 0, 0]} maxBarSize={26} isAnimationActive={false} />)}
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            ))}
          </div>
          <p className="note">Splitting the power per transformer leaves poorer areas darker, because their transformers have less room above the basic amount. Sharing across the feeder protects them.</p>
        </section>

        <FeederNotices watts={shown.lifeline_kw ? Math.round(shown.lifeline_kw * 1000) : 300} mode={shortage ? 'shortage' : 'overload'} reconnect={shown.reconnect_min ?? 2} />

        <section>
          <h2>For engineers</h2>
          {shortage && a23 && (
            <details>
              <summary>After 11 pm: limits lift step by step</summary>
              <div className="split">
                <div className="scroll"><table>
                  <thead><tr><th>11 pm to 1 am</th><th className="r">Feeder peak, % of usual</th><th className="r">Overload minutes</th></tr></thead>
                  <tbody>
                    <tr><td>Area cuts end at once</td><td className="r">{fmt(base.after23.feeder_peak_pct)}</td><td className="r">{fmt(base.after23.dt_overload_min)}</td></tr>
                    {a23i && <tr><td>FeederFlex, all limits lift at 11 pm</td><td className="r">{fmt(a23i.feeder_peak_pct)}</td><td className="r">{fmt(a23i.dt_overload_min)}</td></tr>}
                    <tr className="key"><td>FeederFlex, step by step</td><td className="r">{fmt(a23.feeder_peak_pct)}</td><td className="r">{fmt(a23.dt_overload_min)}</td></tr>
                  </tbody>
                </table></div>
                <p className="note">
                  Assumes 60% of the use that was held back comes back after 11 pm. Each transformer's limits rise only as far as its forecast load leaves room under its rating,
                  so pumps and geysers wait their turn. {fmt(a23.still_waiting_kwh_at_01)} kWh is still waiting at 1 am.
                </p>
              </div>
            </details>
          )}
          <details>
            <summary>All policies side by side</summary>
            <div className="split">
              <div className="scroll"><table>
                <thead><tr><th>Policy</th><th className="r">Dark min</th><th className="r">Basic lost, poorest</th><th className="r">Trips</th><th className="r">Over rating, min</th><th className="r">Wire losses</th></tr></thead>
                <tbody>
                  {pols.map((p) => (
                    <tr key={p} className={p === 'feeder' ? 'key' : ''}>
                      <td>{polName(p)}</td>
                      <td className="r">{fmt(avg(r.policies[p], 'total_dark_min'), 1)}</td>
                      <td className="r">{fmt(r.policies[p].tiers[TIERS[0]].dark_min, 1)}</td>
                      <td className="r">{fmt(avg(r.policies[p], 'trips_per_evening'), 1)}</td>
                      <td className="r">{fmt(r.policies[p].dt_overload_min, 1)}</td>
                      <td className="r">{fmt(r.policies[p].lv?.losses_pct_of_energy, 1)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table></div>
              <p className="note">
                Per home per evening. Over rating adds up all transformers. Wire losses cover transformers and low-voltage lines, 3 pm to 1 am, on an assumed network
                (lowest voltage {fmt(ff.lv?.lowest_voltage_pu, 3)} pu with FeederFlex). Most of the gain over area cuts comes from using meter limits at all; sharing across the feeder adds protection for poorer areas.
              </p>
            </div>
          </details>
          <details>
            <summary>Transformer heat, and what fewer failures are worth</summary>
            <div className="split">
              {val && <div className="scroll"><table>
                <thead><tr><th>Share of failures caused by overload</th><th className="r">Saving per feeder, a year</th></tr></thead>
                <tbody>
                  {val.saving_per_feeder_per_year_rs.map((x: Any) => (
                    <tr key={x.overload_share}><td>{Math.round(x.overload_share * 100)}%, half of them prevented</td><td className="r">₹{inr(x.low)} to {inr(x.high)}</td></tr>
                  ))}
                </tbody>
              </table></div>}
              <p className="note">
                Hottest spot: {fmt(ff.thermal.peak_hot_spot_c)} °C with FeederFlex, {fmt(base.thermal.peak_hot_spot_c)} °C {shortage ? 'with area cuts' : 'with no control'}. Insulation ages fast only above 98 °C, so the model finds little ageing to save.
                {val && <> The value is in avoided failures: {fmt(val.failures_per_feeder_year, 1)} a year on 20 transformers at Maharashtra's 8.85% rate, ₹{inr(val.cost_per_failure_rs.low)} to {inr(val.cost_per_failure_rs.high)} each
                (ICA India 2022, MSEDCL rates 2024-25). No source gives the overload share, so it is a range. The national programme already pays the meter contractor
                ₹{(val.meter_contractor_fee_per_feeder_year_rs.low / 1e5).toFixed(0)} to {(val.meter_contractor_fee_per_feeder_year_rs.high / 1e5).toFixed(0)} lakh a year for this feeder's meters; FeederFlex is software on top.</>}
              </p>
            </div>
          </details>
        </section>
      </div>}
    </>
  )
}
