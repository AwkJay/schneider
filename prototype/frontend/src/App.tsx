import { useState } from 'react'
import Compare from './Compare'
import Discom from './Discom'
import Feeder from './Feeder'
import Household from './Household'
import Operator from './Operator'
import { useSim } from './useSim'

const TABS = [
  ['feeder', 'Whole feeder (DISCOM)'],
  ['household', "Family's messages"],
  ['earlier', 'Earlier version'],
] as const

const EARLIER = [
  ['discom', 'One transformer + battery'],
  ['operator', 'Co-op operator'],
  ['coop', 'Co-op family phone'],
  ['compare', 'Compare policies'],
] as const

export default function App() {
  const sim = useSim()
  const [top, setTop] = useState<(typeof TABS)[number][0]>('feeder')
  const [sub, setSub] = useState<(typeof EARLIER)[number][0]>('discom')
  const tab: string = top === 'earlier' ? sub : top
  const { meta, st, err } = sim
  return (
    <>
      <header className="top">
        <span className="brand">FeederFlex</span>
        <span className="tag">{tab === 'feeder' || tab === 'household' ? 'Simulated feeder: 20 transformers' : `${meta?.feeder_label ?? 'Simulated feeder: 150 homes'} on one transformer`}</span>
        <span className="tag">Meters: {meta?.meter_source ?? '...'}</span>
        <span className="tag">Solar: {tab === 'feeder' || tab === 'household' ? 'PVGIS hourly, Nashik 2020' : <>{st?.solar?.label ?? meta?.solar?.label ?? '...'}
          {st?.solar?.label === 'public data' ? ' (PVGIS, Nashik 2020)' : ''}</>}</span>
        <span className="sp" />
      </header>
      <nav className="tabs">
        {TABS.map(([k, l]) => <button key={k} className={top === k ? 'on' : ''} onClick={() => setTop(k)}>{l}</button>)}
      </nav>
      {top === 'earlier' && (
        <nav className="tabs sub">
          {EARLIER.map(([k, l]) => <button key={k} className={sub === k ? 'on' : ''} onClick={() => setSub(k)}>{l}</button>)}
          <span className="note" style={{ alignSelf: 'center', marginLeft: 8 }}>The first version: a co-op battery on one transformer. Kept for reference.</span>
        </nav>
      )}
      <main>
        {err && <div className="bad">API error: {err}</div>}
        {tab === 'feeder' && <Feeder />}
        {tab === 'discom' && <Discom sim={sim} />}
        {tab === 'operator' && <Operator sim={sim} />}
        {tab === 'household' && <Household step={0} fault={false} />}
        {tab === 'coop' && <Household step={st?.step ?? 0} fault={st?.fault ?? false} coop />}
        {tab === 'compare' && st && <Compare sim={sim} />}
        {(tab === 'discom') && st && (
          <div className="row" style={{ marginTop: 12 }}>
            <button className="btn primary" onClick={() => sim.setPlaying(!sim.playing)} disabled={st.done}>{sim.playing ? 'Pause' : 'Play'}</button>
            <button className="btn" onClick={() => sim.step(4)} disabled={st.done || sim.playing}>Step 1 h</button>
            <span className="note">Controls are shared with the operator view.</span>
          </div>
        )}
      </main>
    </>
  )
}
