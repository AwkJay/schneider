import { useState } from 'react'
import type { Any } from './api'
import { fmt } from './api'

const TOP = 128 // the bars run to 125% of rating

/** The feeder as a single-line diagram: the 11 kV line with 20 transformers hanging from it. Each bar is the forecast
 *  evening peak against the transformer's rating (the line across). It wraps to more rows on small screens. */
export default function FeederLine({ tiles, supply, storage, solar }: { tiles: Any[]; supply: string; storage: number; solar: string }) {
  const [sel, setSel] = useState<number | null>(null)
  const s = sel == null ? null : tiles.find((t) => t.idx === sel)
  return (
    <div className="feeder">
      <div className="source">
        <div className="bus" />
        <ul>
          <li><b>Grid</b> {supply}</li>
          <li><b>Solar plant</b> {solar}</li>
          <li className={storage ? 'bat' : 'off'}><b>Battery</b> {storage ? `${fmt(storage)} kWh` : 'none'}</li>
        </ul>
      </div>
      <div className="line">
        {tiles.map((t) => {
          const pct = (t.forecast_peak_kw / t.rating_kw) * 100
          return (
            <button key={t.idx} type="button" className={`dt ${t.warn ? 'warned' : ''}`} aria-pressed={sel === t.idx}
              aria-label={`Transformer ${t.idx + 1}: forecast ${fmt(pct)}% of rating${t.warn ? ', warning' : ''}${t.overloaded ? ', went over' : ''}`}
              onClick={() => setSel(sel === t.idx ? null : t.idx)} onMouseEnter={() => setSel(t.idx)} onFocus={() => setSel(t.idx)}>
              <svg viewBox="0 0 48 34" aria-hidden="true"><path d="M24 0V8M24 28V34" /><circle cx="24" cy="14" r="6" /><circle cx="24" cy="22" r="6" /></svg>
              <span className="tank"><i style={{ height: `${Math.min(pct, TOP) / TOP * 100}%` }} /><em style={{ bottom: `${100 / TOP * 100}%` }} /></span>
              <b>{fmt(pct)}%</b>
              <small>DT {t.idx + 1}</small>
              <small className="over">{t.overloaded ? 'over' : '\u00a0'}</small>
            </button>
          )
        })}
      </div>
      <p className="readout" aria-live="polite">
        {s ? <><b>Transformer {s.idx + 1}, {s.area}.</b> Rating {fmt(s.rating_kw)} kW, forecast peak {fmt(s.forecast_peak_kw)} kW, actual peak {fmt(s.actual_peak_kw)} kW. {s.warn ? (s.overloaded ? 'Warned, and it went over.' : 'Warned, but it stayed under: a false alarm.') : (s.overloaded ? 'Not warned, but it went over: a miss.' : 'No warning, and it stayed under.')}</>
          : 'Point at or tap a transformer to see its forecast and what really happened.'}
      </p>
    </div>
  )
}
