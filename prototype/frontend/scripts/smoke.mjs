// Smoke test (optional; needs: npm i --no-save jsdom@24, and the app running on port 8000).
// Loads the built app from the local server into jsdom, clicks through the tabs and chips,
// and prints visible text and any errors. Not a visual test: layout and charts are not seen.
import { JSDOM, VirtualConsole } from 'jsdom'
const BASE = process.env.BASE ?? 'http://localhost:8000'
const errors = []
const vc = new VirtualConsole()
vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.message || e)))
vc.on('error', (...a) => errors.push('console.error: ' + a.join(' ')))
vc.on('warn', (...a) => errors.push('console.warn: ' + a.join(' ').slice(0, 200)))
const html = await (await fetch(BASE + '/')).text()
const dom = new JSDOM(html, {
  url: BASE + '/', runScripts: 'dangerously', pretendToBeVisual: true, virtualConsole: vc,
  beforeParse(w) {
    w.fetch = (u, o) => fetch(new URL(u, BASE), o)
    w.ResizeObserver = class { observe() {} unobserve() {} disconnect() {} }
    w.matchMedia = () => ({ matches: false, addListener() {}, removeListener() {}, addEventListener() {}, removeEventListener() {} })
    w.HTMLElement.prototype.getBoundingClientRect = () => ({ width: 800, height: 300, top: 0, left: 0, right: 800, bottom: 300 })
  },
})
const w = dom.window
const src = html.match(/src="\.?(\/assets\/[^"]+\.js)"/)[1]
const code = await (await fetch(BASE + src)).text()
const sc = w.document.createElement('script'); sc.textContent = code; w.document.body.appendChild(sc)
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const text = () => w.document.querySelector('main')?.textContent ?? ''
async function waitFor(s, ms = 60000) { const t0 = Date.now(); while (Date.now() - t0 < ms) { if (text().includes(s)) return true; await sleep(300) } return false }
const click = (label) => { const b = [...w.document.querySelectorAll('button')].find((x) => x.textContent.trim() === label); if (!b) { errors.push('no button ' + label); return false } b.dispatchEvent(new w.MouseEvent('click', { bubbles: true })); return true }
const checks = []
const check = async (name, s, ms) => checks.push([name, await waitFor(s, ms)])
await check('feeder tab loads (deep shortage with battery)', 'How long is each home dark?', 90000)
await check('windows: today, battery, FeederFlex', 'FeederFlex, with the battery', 90000)
await check('medical homes', 'Homes with medical devices', 90000)
click('Hot, enough power'); await check('hot evening', 'Hottest transformer winding', 90000)
await check('day chart card', 'Solar stops before the evening peak')
await check('warning tiles', 'transformers may overload tonight')
await check('warning quality next to tiles', 'How good is the warning')
await check('heat and rupees card', 'Transformer heat, and what fewer failures are worth')
await check('notices English, hot evening', 'your transformer may overload tonight')
click('मराठी'); await check('notices Marathi', 'संध्याकाळ योजना')
click('Deep shortage: 60%'); await check('shortage mode', 'Darkness avoided', 90000)
await check('after 11 pm card', 'After 11 pm: limits lift step by step')
click('June, cloudy'); await check('june option shows update note', 'Working out the new settings', 5000) // can miss when the answer is already cached
await check('june loads', 'from 2020-06-01', 90000)
click('1 MWh'); await check('battery card', 'What the 1000 kWh battery costs', 120000)
await check('battery chart', 'Midday sun, used at 9 pm')
await check('battery cost', 'Per home a month, after what the stored solar earns')
click('Family messages'); await check('household notices', 'आज रात्री तुमच्या फीडरवर', 60000)
click('Earlier version'); await check('one transformer tab', 'Peak import in evening', 60000)
click('Co-op family phone'); await check('co-op phone', 'Co-op battery scenario', 60000)
click('Compare policies'); await check('compare tab', 'Minutes dark per evening, by tier and policy', 60000)
console.log(JSON.stringify({ checks, errors: errors.slice(0, 20) }, null, 1))
const kpis = [...w.document.querySelectorAll('.kpi')].map((k) => k.textContent).slice(0, 4)
console.log('compare kpis sample', kpis)
w.close(); process.exit(0)
