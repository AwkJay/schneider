import type { CSSProperties } from 'react'
import { fmt } from './api'

export type Row = { name: string; value: number | null }
const CELLS = 60

/** The evening from 6 to 11 pm as a row of lit windows, 5 minutes each. The dark ones add up to a home's average dark time. */
export function Windows({ rows, busy }: { rows: Row[]; busy: boolean }) {
  return (
    <figure className={`strips ${busy ? 'busy' : ''}`}>
      {rows.map(({ name, value }) => {
        const dark = (value ?? 0) / 5
        return (
          <div className="strip" key={name}>
            <span className="who">{name}</span>
            <div className={`windows ${value == null ? 'unlit' : ''}`} role="img" aria-label={value == null ? `${name}: loading` : `${name}: ${fmt(value, 1)} dark minutes of 300`}>
              {Array.from({ length: CELLS }, (_, i) => {
                const d = Math.max(0, Math.min(1, dark - (CELLS - 1 - i)))
                return <i key={i} style={{ '--lit': `${Math.round((1 - d) * 100)}%`, '--i': i } as CSSProperties} />
              })}
            </div>
            <span className="num">{value == null ? '' : fmt(value, value < 10 ? 1 : 0)}{value != null && <small> min dark</small>}</span>
          </div>
        )
      })}
      <div className="strip axis" aria-hidden="true"><span /><div>{['6 pm', '7', '8', '9', '10', '11 pm'].map((h) => <span key={h}>{h}</span>)}</div><span /></div>
      <figcaption>Each window is 5 minutes of an average home's evening. Dark windows show the total dark time, not the exact hour.</figcaption>
    </figure>
  )
}

/** Overload minutes as blocks: one block is one minute that a transformer runs over its rating. */
export function Blocks({ rows, busy }: { rows: Row[]; busy: boolean }) {
  const max = Math.max(1, ...rows.map((r) => r.value ?? 0))
  const per = Math.ceil(max / CELLS)
  return (
    <figure className={`strips ${busy ? 'busy' : ''}`}>
      {rows.map(({ name, value }) => (
        <div className="strip" key={name}>
          <span className="who">{name}</span>
          <div className="windows blocks" role="img" aria-label={value == null ? `${name}: loading` : `${name}: ${fmt(value)} minutes over rating`}>
            {Array.from({ length: CELLS }, (_, i) => <i key={i} className={i < Math.round((value ?? 0) / per) ? 'hot' : ''} style={{ '--i': i } as CSSProperties} />)}
          </div>
          <span className="num">{value == null ? '' : fmt(value)}{value != null && <small> min over</small>}</span>
        </div>
      ))}
      <figcaption>Each red block is {per === 1 ? 'one minute' : `${per} minutes`} that a transformer runs over its rating, all 20 added up, per evening. The battery does not help here; the warning and the limits do.</figcaption>
    </figure>
  )
}
