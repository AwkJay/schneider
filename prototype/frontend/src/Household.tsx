import { useEffect, useState } from 'react'
import FeederNotices from './FeederNotices'
import { api, wiringLabel } from './api'
import type { Any } from './api'
import type { Lang } from './i18n'
import { num, t } from './i18n'

export default function Household({ step, fault, coop = false }: { step: number; fault: boolean; coop?: boolean }) {
  const [lang, setLang] = useState<Lang>('mr')
  const [id, setId] = useState(5)
  const [h, setH] = useState<Any>(null)
  useEffect(() => { if (coop) api.household(id).then(setH).catch(() => setH(null)) }, [id, step, fault, coop])
  const L = (k: string, v?: Any) => t(lang, k, v)
  const raw = typeof h?.basic_load_pct_today === 'number' ? h.basic_load_pct_today : 0
  const met: boolean = h?.guarantee_met ?? raw >= 95
  // Below the promise show one decimal, cut not rounded, so 94.96 never reads as "95".
  const pctText = raw < 95 ? num(lang, Math.floor(raw * 10 + 1e-6) / 10, 1) : num(lang, raw, 0)
  const notes: Any[] = Array.isArray(h?.notifications) ? h.notifications : []
  const noteVars = (np: Any) => ({
    appliance: np?.appliance ? L(np.appliance) : '',
    minutes: np?.minutes != null ? num(lang, np.minutes) : '',
    pct: typeof np?.pct === 'number' ? num(lang, np.pct, 1) : np?.pct != null ? String(np.pct) : '',
  })
  if (!coop) return (
    <>
      <section className="sky">
        <div className="wrap">
          <h1>What a family reads on its phone</h1>
          <p className="lead">No app to install. FeederFlex sends a few SMS on a hot or short evening, in English or Marathi.</p>
        </div>
      </section>
      <div className="wrap page"><FeederNotices initial="mr" /></div>
    </>
  )
  return (
    <div className="grid" style={{ justifyItems: 'center' }}>
      <h2>Co-op battery scenario (one transformer, 150 homes)</h2>
      <div className="note" style={{ maxWidth: 560 }}>
        The older part of the app: a shared battery on one transformer. Its fee and its 95% basic-load rule belong to
        that scenario, not to the whole-feeder FeederFlex.
      </div>
      <div className="row">
        <label className="f">House number (0 to 149)
          <input type="number" min={0} max={149} value={id} onChange={(e) => setId(Math.min(149, Math.max(0, +e.target.value || 0)))} />
        </label>
        <span className="note">{h?.tier}{h?.wiring ? `, home control: ${wiringLabel(null, h.wiring).toLowerCase()}` : ''}. The phone shows what this household would see.</span>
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
              <div className={`big ${met ? 'ok' : 'bad'}`}>{pctText}%</div>
              <div className="bar-track"><div className="bar-fill" style={{ width: `${Math.max(0, Math.min(100, raw))}%`, background: met ? '#1F7A4D' : '#B42318' }} /></div>
              <div className="note" style={{ marginTop: 6 }}>{L('basicWhat')}</div>
              <div className="note">{L('guarantee')}. {met ? L('guaranteeMet') : L('guaranteeNot')}.</div>
              <div style={{ marginTop: 6, fontWeight: 600 }} className={h.status === 2 ? 'bad' : h.status === 1 ? 'warn' : 'ok'}>
                {h.fault ? L('faultOn') : h.status === 2 ? L('basicLow') : h.status === 1 ? L('flexDelayed') : L('basicOn')}
              </div>
            </div>
            {h.power_limit_kw_now != null && !h.fault && (
              <div className="pill">
                <h3>{L('limitNow')}</h3>
                <div style={{ fontSize: 22, fontWeight: 600 }}>{num(lang, h.power_limit_kw_now * 1000, 0)} W</div>
                <div className="note">{L('limitNote')}</div>
              </div>
            )}
            <div className="pill">
              <h3>{L('balance')}</h3>
              <div style={{ fontSize: 22, fontWeight: 600 }}>{num(lang, h.balance_kwh, 2)} kWh</div>
              <div className="note">{L('balanceOf')} {num(lang, h.balance_cap_kwh, 2)} kWh</div>
            </div>
            <div className="pill">
              <h3>{L('bill')}</h3>
              {h.bill?.mode === 'hub' ? (
                <div>
                  <div style={{ fontSize: 22, fontWeight: 600 }}>₹ 0</div>
                  <div className="note">{L('hubBillNote')}</div>
                </div>
              ) : (<>
              <table>
                <tbody>
                  <tr><td>{num(lang, h.bill.units)} {L('units')}</td><td className="r">₹ {num(lang, h.bill.fee, 0)}</td></tr>
                  <tr><td>{L('fee')} (₹{num(lang, h.bill.fixed)} + ₹{num(lang, h.bill.per_unit, 2)}/{L('units')})</td><td className="r" /></tr>
                  <tr><td>{L('solarCredit')}</td><td className="r">- ₹ {num(lang, h.bill.solar_credit, 0)}</td></tr>
                  <tr><td><strong>{L('youPay')}</strong></td><td className="r"><strong>₹ {num(lang, h.bill.net, 0)}</strong></td></tr>
                </tbody>
              </table>
              <div className="note" style={{ marginTop: 4 }}>{L('billNote')}</div>
              </>)}
            </div>
            <div>
              <h3>{L('notices')}</h3>
              {notes.length === 0 && <div className="note">{L('none')}</div>}
              {notes.map((n: Any, i: number) => (
                <div className={`nt ${n.kind === 'floor_short' ? 'nt-bad' : ''}`} key={i}>
                  <small>{n.clock}</small>
                  {L('n_' + n.kind, noteVars(n.params))}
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
