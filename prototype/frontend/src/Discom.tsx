import { Area, CartesianGrid, ComposedChart, Legend, Line, ReferenceArea, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { Any } from './api'
import { C, fmt } from './api'
import PresetBar from './PresetBar'

export function Kpi({ label, value, sub, cls }: { label: string; value: string; sub?: string; cls?: string }) {
  return (
    <div className="card kpi">
      <h3>{label}</h3>
      <div className={`v ${cls ?? ''}`}>{value}</div>
      {sub && <div className="s">{sub}</div>}
    </div>
  )
}

export default function Discom({ sim }: { sim: Any }) {
  const st = sim?.st
  if (!st) return null
  const s = st.series
  const m = st.metrics
  const evKw: Any[] = Array.isArray(s.ev_kw) ? s.ev_kw : []
  const hasEv = evKw.some((v) => v != null && v > 0)
  const data = s.hour.map((h: number, i: number) => {
    const lo = s.forecast_lo[i], hi = s.forecast_hi[i]
    return {
      h,
      demand: s.demand[i],
      import: s.feeder_import[i],
      cap: s.cap[i],
      plan: s.plan_import[i],
      forecast: s.forecast[i],
      bandLo: lo,
      bandSpan: lo != null && hi != null ? hi - lo : null,
      ev: evKw[i] ?? null,
    }
  })
  const over = m.import_over_cap_kwh
  const su = m.sustainability
  const fl = m.floor
  const evOn = su?.ev_kwh_total != null || su?.ev_kwh_solar_hours != null
  const flOk = fl?.group_days != null && fl.group_days_met === fl.group_days
  const noise = st.params?.forecast_noise ?? 0
  return (
    <div className="grid">
      <PresetBar sim={sim} />
      <div className="grid g4">
        <Kpi label="Peak import in evening" value={`${m.peak_import_evening_kw.toFixed(1)} kW`}
          sub={`limit ${st.params.evening_cap_kw} kW, over limit ${over.toFixed(1)} kWh`}
          cls={over > 0.5 ? 'bad' : 'ok'} />
        <Kpi label="Battery energy moved out of peak" value={`${m.battery_shifted_kwh.toFixed(0)} kWh`}
          sub="discharged 18:00-23:00, run total" />
        <Kpi label="Flexible load delayed in peak" value={`${m.flex_delayed_peak_kwh.toFixed(0)} kWh`}
          sub="counted as not served in ENS (no rebound modelled)" />
        <Kpi label="DR actions taken" value={String(m.actions)}
          sub={`${m.n_solves} re-plans, solve ${m.solve_ms_mean.toFixed(0)} ms mean`} />
      </div>
      <h3>Clean energy</h3>
      <div className="grid g4">
        <Kpi label="Solar used" value={su?.solar_used_pct != null ? `${fmt(su.solar_used_pct)}%` : '-'}
          sub={su?.solar_kwh != null ? `of ${fmt(su.solar_kwh)} kWh available` : 'not reported by this backend'} />
        <Kpi label="CO2 from solar used (gross)" value={su?.co2_avoided_kg != null ? `${fmt(su.co2_avoided_kg)} kg` : '-'}
          sub={su?.co2_factor_kg_per_kwh != null ? `all solar used, not only what the controller adds; grid factor ${su.co2_factor_kg_per_kwh} kg/kWh (CEA)` : undefined} />
        {evOn
          ? <Kpi label="EV charging in solar hours" value={`${fmt(su.ev_kwh_solar_hours)} kWh`}
              sub={`${fmt(su.ev_kwh_evening)} kWh in 18:00-23:00`} />
          : <Kpi label="EV charging in solar hours" value="-" sub="No EV hub in this scenario" />}
        <Kpi label={`${fl?.floor_pct ?? 95}% promise kept`}
          value={fl?.group_days != null ? `${fl.group_days_met ?? 0} of ${fl.group_days} group-days` : '-'}
          sub={fl?.worst_day_pct != null ? `worst day ${fmt(fl.worst_day_pct, 1)}%` : undefined}
          cls={fl?.group_days != null ? (flOk ? 'ok' : 'warn') : ''} />
      </div>
      <div className="grid g4">
        <Kpi label="Energy not served" value={`${m.ens_kwh.toFixed(0)} kWh`} sub={`of which basic load ${m.ens_basic_kwh.toFixed(0)} kWh`} />
        <Kpi label="Interruptions (SAIFI-style)" value={String(m.interruptions_total)}
          sub="events with under 50% of basic load met, all tiers" />
        <Kpi label="Import over limit" value={`${over.toFixed(1)} kWh`} cls={over > 0.5 ? 'bad' : 'ok'} sub="run total" />
        <Kpi label="Now" value={st.clock} sub={st.fault ? 'controller fault' : `policy ${st.params.policy}`} cls={st.fault ? 'bad' : ''} />
      </div>
      <div className="card">
        <h2>Feeder import against the DISCOM evening limit, day {st.day}</h2>
        <div className="note" style={{ marginBottom: 6 }}>
          Grey band: forecast of uncontrolled feeder load for the rest of the day, plus or minus 8% (assumed, illustrative).
          {noise > 0
            ? ` This run adds ${Math.round(noise * 100)}% forecast error, so the controller plans with a wrong forecast.`
            : ' The forecast is exact in this run, so the band shows the width a real forecast would need to cover.'}
        </div>
        <div style={{ height: 340 }}>
          <ResponsiveContainer>
            <ComposedChart data={data} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
              <CartesianGrid stroke="#e6e9ee" vertical={false} />
              <XAxis dataKey="h" type="number" domain={[0, 24]} ticks={[0, 3, 6, 9, 12, 15, 18, 21, 24]} unit=" h" />
              <YAxis unit=" kW" width={60} />
              <Tooltip formatter={(v: Any) => (typeof v === 'number' ? v.toFixed(1) : v)} labelFormatter={(h) => `${h} h`} />
              <Legend />
              <ReferenceArea x1={18} x2={23} fill="#B42318" fillOpacity={0.05} />
              <Area dataKey="bandLo" stackId="b" stroke="none" fill="none" legendType="none" isAnimationActive={false} />
              <Area dataKey="bandSpan" stackId="b" stroke="none" fill="#5F6B7A" fillOpacity={0.2} name="Forecast band" isAnimationActive={false} />
              <Line dataKey="demand" name="Uncontrolled load" stroke={C.grey} dot={false} strokeWidth={1.5} isAnimationActive={false} />
              <Line dataKey="plan" name="Planned import" stroke={C.green} strokeDasharray="4 3" dot={false} isAnimationActive={false} />
              <Line dataKey="import" name="Feeder import" stroke={C.green} dot={false} strokeWidth={2.5} isAnimationActive={false} />
              {hasEv && <Line dataKey="ev" name="EV hub charging" stroke={C.amber} dot={false} strokeWidth={1.5} isAnimationActive={false} />}
              <Line dataKey="cap" name="DISCOM limit" stroke={C.red} dot={false} strokeWidth={2} type="stepAfter" isAnimationActive={false} />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
        <div className="note">Shaded strip: 18:00 to 23:00 evening window.</div>
      </div>
    </div>
  )
}
