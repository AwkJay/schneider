import { useState } from 'react'
import Compare from './Compare'
import Discom from './Discom'
import Household from './Household'
import Operator from './Operator'
import { useSim } from './useSim'

const TABS = [
  ['discom', 'DISCOM view'],
  ['operator', 'Co-op operator'],
  ['household', 'Household app'],
  ['compare', 'Compare'],
] as const

export default function App() {
  const sim = useSim()
  const [tab, setTab] = useState<(typeof TABS)[number][0]>('discom')
  const [conv, setConv] = useState('true')
  const { meta, st, err } = sim
  return (
    <>
      <header className="top">
        <span className="brand">Feeder Flex</span>
        <span className="tag">{meta?.feeder_label ?? 'Simulated feeder: 150 homes'}</span>
        <span className="tag">Meters: {meta?.meter_source ?? '...'}</span>
        <span className="tag">Solar: {st?.solar.label ?? meta?.solar.label ?? '...'}
          {st?.solar.label === 'public data' ? ' (PVGIS, Nashik 2020)' : ''}</span>
        <span className="sp" />
        <label className="tag" title={meta?.dark_minutes_note}>Dark-minute basis{' '}
          <select value={conv} onChange={(e) => setConv(e.target.value)}>
            <option value="true">Corrected</option>
            <option value="ref">Phase 1 reference</option>
          </select>
        </label>
      </header>
      <nav className="tabs">
        {TABS.map(([k, l]) => <button key={k} className={tab === k ? 'on' : ''} onClick={() => setTab(k)}>{l}</button>)}
      </nav>
      <main>
        {err && <div className="bad">API error: {err}</div>}
        {tab === 'discom' && <Discom st={st} />}
        {tab === 'operator' && <Operator sim={sim} conv={conv} />}
        {tab === 'household' && st && <Household step={st.step} fault={st.fault} />}
        {tab === 'compare' && st && <Compare conv={conv} params={st.params} />}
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
