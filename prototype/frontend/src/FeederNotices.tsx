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
  // an SMS time line: when each message arrives on a family's phone
  const items: [string, string, string][] = [
    ...(mode !== 'overload' ? [['12:00', 'fdNoonLabel', L('fdNoon', { w: num(lang, watts) })] as [string, string, string]] : []),
    ...(mode !== 'shortage' ? [['12:00', 'fdNoonDtLabel', L('fdNoonDt', { w: num(lang, watts) })] as [string, string, string]] : []),
    ['19:40', 'fdTripLabel', L('fdTrip', { m: num(lang, reconnect) })],
    ['23:00', 'fdReleaseLabel', L('fdRelease')],
    ['', 'fdMedicalLabel', L('fdMedical')],
  ]
  return (
    <section className="sms" lang={lang === 'mr' ? 'mr' : 'en'}>
      <div className="smshead">
        <h2>{L('fdTitle')}</h2>
        <span className="seg" role="group" aria-label="Language">
          <button className={lang === 'en' ? 'on' : ''} aria-pressed={lang === 'en'} onClick={() => setLang('en')}>English</button>
          <button className={lang === 'mr' ? 'on' : ''} aria-pressed={lang === 'mr'} onClick={() => setLang('mr')} lang="mr">मराठी</button>
        </span>
      </div>
      <ol>
        {items.map(([tm, k, v]) => (
          <li key={k}><time>{tm}</time><div><b>{L(k)}</b><p>{v}</p></div></li>
        ))}
      </ol>
      <p className="note">{L('fdHelp')}</p>
      <p className="note">{L('fdDraft')}</p>
    </section>
  )
}
