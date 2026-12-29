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
  ['discom', 'Earlier: one transformer + battery'],
  ['operator', 'Earlier: co-op operator'],
  ['compare', 'Earlier: compare policies'],
] as const

export default function App() {
  const sim = useSim()
  const [tab, setTab] = useState<(typeof TABS)[number][0]>('feeder')
  const { meta, st, err } = sim
  return (
    <>
      <header className="top">
        <span className="brand">Feeder Flex</span>
        <span className="tag">{tab === 'feeder' ? 'Simulated feeder: 20 transformers' : `${meta?.feeder_label ?? 'Simulated feeder: 150 homes'} on one transformer`}</span>
        <span className="tag">Meters: {meta?.meter_source ?? '...'}</span>
        <span className="tag">Solar: {tab === 'feeder' ? 'PVGIS hourly, Nashik 2020' : <>{st?.solar?.label ?? meta?.solar?.label ?? '...'}
          {st?.solar?.label === 'public data' ? ' (PVGIS, Nashik 2020)' : ''}</>}</span>
        <span className="sp" />
      </header>
      <nav className="tabs">
        {TABS.map(([k, l]) => <button key={k} className={tab === k ? 'on' : ''} onClick={() => setTab(k)}>{l}</button>)}
      </nav>
      <main>
        {err && <div className="bad">API error: {err}</div>}
        {tab === 'feeder' && <Feeder />}
        {tab === 'discom' && <Discom sim={sim} />}
        {tab === 'operator' && <Operator sim={sim} />}
        {tab === 'household' && <Household step={st?.step ?? 0} fault={st?.fault ?? false} />}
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
