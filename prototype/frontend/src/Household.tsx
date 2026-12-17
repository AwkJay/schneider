import { useEffect, useState } from 'react'
import { api } from './api'
import type { Any } from './api'
import type { Lang } from './i18n'
import { num, t } from './i18n'

export default function Household({ step, fault }: { step: number; fault: boolean }) {
  const [lang, setLang] = useState<Lang>('mr')
  const [id, setId] = useState(5)
  const [h, setH] = useState<Any>(null)
  useEffect(() => { api.household(id).then(setH).catch(() => setH(null)) }, [id, step, fault])
  const L = (k: string, v?: Any) => t(lang, k, v)
  return (
    <div className="grid" style={{ justifyItems: 'center' }}>
      <div className="row">
        <label className="f">House number (0 to 149)
          <input type="number" min={0} max={149} value={id} onChange={(e) => setId(Math.min(149, Math.max(0, +e.target.value || 0)))} />
        </label>
        <span className="note">{h?.tier}. The phone shows what this household would see.</span>
      </div>
      <div className="phone">
        <div className="bar">
          <strong>{L('appName')}</strong>
          <span className="langsw">
            <button className={lang === 'en' ? 'on' : ''} onClick={() => setLang('en')}>English</button>
            <button className={lang === 'mr' ? 'on' : ''} onClick={() => setLang('mr')}>मराठी</button>
          </span>
        </div>
        {h && (
          <div className="body">
            <div style={{ color: '#5F6B7A', fontSize: 12 }}>{L('simulatedHome')} {num(lang, h.id)} , {h.clock}</div>
            <div className="pill">
              <h3>{L('basicToday')}</h3>
              <div className={`big ${h.guarantee_met ? 'ok' : 'bad'}`}>{num(lang, h.basic_load_pct_today, 0)}%</div>
              <div className="bar-track"><div className="bar-fill" style={{ width: `${Math.min(100, h.basic_load_pct_today)}%`, background: h.guarantee_met ? '#1F7A4D' : '#B42318' }} /></div>
              <div className="note" style={{ marginTop: 6 }}>{L('basicWhat')}</div>
              <div className="note">{L('guarantee')}. {h.guarantee_met ? L('guaranteeMet') : L('guaranteeNot')}.</div>
              <div style={{ marginTop: 6, fontWeight: 600 }} className={h.status === 2 ? 'bad' : h.status === 1 ? 'warn' : 'ok'}>
                {h.fault ? L('faultOn') : h.status === 2 ? L('basicLow') : h.status === 1 ? L('flexDelayed') : L('basicOn')}
              </div>
            </div>
            <div className="pill">
              <h3>{L('balance')}</h3>
              <div style={{ fontSize: 22, fontWeight: 600 }}>{num(lang, h.balance_kwh, 2)} kWh</div>
              <div className="note">{L('balanceOf')} {num(lang, h.balance_cap_kwh, 2)} kWh</div>
            </div>
            <div className="pill">
              <h3>{L('bill')}</h3>
              <table>
                <tbody>
                  <tr><td>{num(lang, h.bill.units)} {L('units')}</td><td className="r">₹ {num(lang, h.bill.fee, 0)}</td></tr>
                  <tr><td>{L('fee')} (₹{num(lang, h.bill.fixed)} + ₹{num(lang, h.bill.per_unit, 2)}/{L('units')})</td><td className="r" /></tr>
                  <tr><td>{L('solarCredit')}</td><td className="r">- ₹ {num(lang, h.bill.solar_credit, 0)}</td></tr>
                  <tr><td><strong>{L('youPay')}</strong></td><td className="r"><strong>₹ {num(lang, h.bill.net, 0)}</strong></td></tr>
                </tbody>
              </table>
              <div className="note" style={{ marginTop: 4 }}>{L('billNote')}</div>
            </div>
            <div>
              <h3>{L('notices')}</h3>
              {h.notifications.length === 0 && <div className="note">{L('none')}</div>}
              {h.notifications.map((n: Any, i: number) => (
                <div className="nt" key={i}>
                  <small>{n.clock}</small>
                  {L('n_' + n.kind, { appliance: n.params.appliance ? L(n.params.appliance) : '', minutes: n.params.minutes != null ? num(lang, n.params.minutes) : '' })}
                </div>
              ))}
            </div>
            <div className="note">{L('simNote')}</div>
          </div>
        )}
      </div>
    </div>
  )
}
