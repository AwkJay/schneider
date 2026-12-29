import { useState } from 'react'
import type { Lang } from './i18n'
import { num, t } from './i18n'

/** What a home is told: noon message (short evening or transformer overload), a meter trip, 11 pm release,
 *  medical register, helpline (English and Marathi). Draft text; the register process is a proposal. */
export default function FeederNotices({ watts = 300, initial = 'en', mode, reconnect = 2 }: {
  watts?: number; initial?: Lang; mode?: 'shortage' | 'overload'; reconnect?: number
}) {
  const [lang, setLang] = useState<Lang>(initial)
  const L = (k: string, v?: Record<string, string | number>) => t(lang, k, v)
  const items: [string, string][] = [
    ...(mode !== 'overload' ? [['fdNoonLabel', L('fdNoon', { w: num(lang, watts) })] as [string, string]] : []),
    ...(mode !== 'shortage' ? [['fdNoonDtLabel', L('fdNoonDt', { w: num(lang, watts) })] as [string, string]] : []),
    ['fdTripLabel', L('fdTrip', { m: num(lang, reconnect) })],
    ['fdReleaseLabel', L('fdRelease')],
    ['fdMedicalLabel', L('fdMedical')],
  ]
  return (
    <div className="card">
      <div className="row" style={{ justifyContent: 'space-between' }}>
        <h2>{L('fdTitle')}</h2>
        <span className="row" role="group" aria-label="Language">
          <button className={`btn chip ${lang === 'en' ? 'on' : ''}`} aria-pressed={lang === 'en'} onClick={() => setLang('en')}>English</button>
          <button className={`btn chip ${lang === 'mr' ? 'on' : ''}`} aria-pressed={lang === 'mr'} onClick={() => setLang('mr')}>मराठी</button>
        </span>
      </div>
      <div className="notices" lang={lang === 'mr' ? 'mr' : 'en'}>
        {items.map(([k, v]) => (
          <div key={k} className="nt"><small>{L(k)}</small>{v}</div>
        ))}
        <div className="nt"><small>{L('fdHelp')}</small></div>
      </div>
      <div className="note" style={{ marginTop: 6 }}>{L('fdDraft')}</div>
    </div>
  )
}
