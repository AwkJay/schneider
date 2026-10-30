import { useEffect, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api, POLICY_COLOR, POLICY_LABEL, TIERS } from './api'
import type { Any } from './api'

const POLS = ['none', 'greedy', 'profit', 'fair']

export default function Compare({ conv, params }: { conv: string; params: Any }) {
  const [cmp, setCmp] = useState<Any>(null)
  const [sw, setSw] = useState<Any>(null)
  const [msg, setMsg] = useState('Running all four policies over 7 days, about 20 seconds.')
  const q = new URLSearchParams({
    evening_cap_kw: String(params.evening_cap_kw), battery_kwh: String(params.battery_kwh),
    solar_kwp: String(params.solar_kwp), solar_source: params.solar_source,
  }).toString()
  useEffect(() => {
    setCmp(null)
    api.compare(q).then((r) => { setCmp(r); setMsg('') }).catch((e) => setMsg(String(e)))
  }, [q])
  useEffect(() => {
    const sq = new URLSearchParams({ battery_kwh: String(params.battery_kwh), solar_kwp: String(params.solar_kwp), solar_source: params.solar_source }).toString()
    api.capsweep(sq).then(setSw).catch(() => setSw(null))
  }, [params.battery_kwh, params.solar_kwp, params.solar_source])
  const key = conv === 'ref' ? 'dark_min_ref' : 'dark_min'
  const bars = cmp ? TIERS.map((t) => {
    const o: Any = { tier: t.split(' ')[0] }
    POLS.forEach((p) => { o[p] = cmp.policies[p][key][t] })
    return o
  }) : []
  const sweepData = sw ? sw.rows.map((r: Any) => {
    const o: Any = { cap: r.cap_kw }
    sw.policies.forEach((p: string) => { o[p + '_T1'] = r[p][key][TIERS[0]]; o[p + '_T4'] = r[p][key][TIERS[3]] })
    return o
  }) : []
  return (
    <div className="grid">
      <div className="card">
        <h2>Minutes dark per evening, by tier and policy</h2>
        <div className="note">
          Evening limit {params.evening_cap_kw} kW, battery {params.battery_kwh} kWh, 7 days, solar {cmp?.solar_label ?? '...'}.
          {conv === 'ref' ? ' Phase 1 reference basis (4 times smaller).' : ' Corrected basis.'}
        </div>
        {msg && <div className="note">{msg}</div>}
        <div style={{ height: 320 }}>
          <ResponsiveContainer>
            <BarChart data={bars}>
              <CartesianGrid stroke="#e6e9ee" vertical={false} />
              <XAxis dataKey="tier" /><YAxis unit=" min" width={60} />
              <Tooltip formatter={(v: Any) => `${Number(v).toFixed(0)} min`} />
              <Legend />
              {POLS.map((p) => <Bar key={p} dataKey={p} name={POLICY_LABEL[p]} fill={POLICY_COLOR[p]} isAnimationActive={false} />)}
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
      {cmp && (
        <div className="card">
          <table>
            <thead><tr><th>Policy</th><th className="r">Energy not served (kWh)</th><th className="r">Fairness gap (min)</th><th className="r">Worst basic served (%)</th>
              <th className="r">Interruptions</th><th className="r">Peak evening import (kW)</th><th className="r">Solve (ms)</th></tr></thead>
            <tbody>
              {POLS.map((p) => {
                const r = cmp.policies[p]
                const worst = Math.min(...(Object.values(r.crit_served_pct) as number[]))
                const gapv = Math.max(...(Object.values(r[key]) as number[])) - Math.min(...(Object.values(r[key]) as number[]))
                return (
                  <tr key={p}><td>{POLICY_LABEL[p]}</td><td className="r">{r.ens_kwh.toFixed(0)}</td><td className="r">{gapv.toFixed(0)}</td>
                    <td className="r">{worst.toFixed(1)}</td>
                    <td className="r">{(Object.values(r.interruptions) as number[]).reduce((a, b) => a + b, 0)}</td>
                    <td className="r">{r.peak_import_evening_kw.toFixed(1)}</td><td className="r">{r.solve_ms_mean ? r.solve_ms_mean.toFixed(0) : '-'}</td></tr>
                )
              })}
            </tbody>
          </table>
          <div className="note" style={{ marginTop: 6 }}>
            Energy not served is the same for the three battery policies. The fair rule changes who gets the light, not how much is lost.
          </div>
        </div>
      )}
      <div className="card">
        <h2>Evening-limit sweep: minutes dark for the poorest (T1) and upper (T4) tier</h2>
        <div className="note">20 kWh battery, 7 days. A looser DISCOM limit removes the problem; the fair rule matters where the limit is tight.</div>
        {!sw && <div className="note">Sweep data not cached for these battery and solar settings.</div>}
        {sw && (
          <div style={{ height: 320 }}>
            <ResponsiveContainer>
              <LineChart data={sweepData}>
                <CartesianGrid stroke="#e6e9ee" vertical={false} />
                <XAxis dataKey="cap" unit=" kW" /><YAxis unit=" min" width={60} />
                <Tooltip formatter={(v: Any) => `${Number(v).toFixed(0)} min`} />
                <Legend />
                {sw.policies.map((p: string) => <Line key={p + 'a'} dataKey={p + '_T1'} name={`${POLICY_LABEL[p]} T1`} stroke={POLICY_COLOR[p]} strokeWidth={2} isAnimationActive={false} />)}
                {sw.policies.filter((p: string) => p !== 'none').map((p: string) => <Line key={p + 'b'} dataKey={p + '_T4'} name={`${POLICY_LABEL[p]} T4`} stroke={POLICY_COLOR[p]} strokeDasharray="5 4" isAnimationActive={false} />)}
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>
    </div>
  )
}
