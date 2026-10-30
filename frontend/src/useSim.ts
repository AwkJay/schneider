import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from './api'
import type { Any } from './api'

export function useSim() {
  const [meta, setMeta] = useState<Any>(null)
  const [st, setSt] = useState<Any>(null)
  const [playing, setPlaying] = useState(false)
  const [speed, setSpeed] = useState(2)
  const [err, setErr] = useState('')
  const busy = useRef(false)

  useEffect(() => {
    api.meta().then(setMeta).catch((e) => setErr(String(e)))
    api.state().then(setSt).catch((e) => setErr(String(e)))
  }, [])

  const step = useCallback(async (n: number) => {
    if (busy.current) return
    busy.current = true
    try { setSt(await api.step(n)) } catch (e) { setErr(String(e)) } finally { busy.current = false }
  }, [])

  useEffect(() => {
    if (!playing) return
    if (st?.done) { setPlaying(false); return }
    const id = setInterval(() => step(speed), 500)
    return () => clearInterval(id)
  }, [playing, speed, step, st?.done])

  const start = async (body: Any) => {
    setPlaying(false)
    try {
      setSt(await api.start(body))
      setMeta(await api.meta())
    } catch (e) { setErr(String(e)) }
  }
  const fault = async (active: boolean) => { try { setSt(await api.fault(active)) } catch (e) { setErr(String(e)) } }
  return { meta, st, playing, setPlaying, speed, setSpeed, step, start, fault, err }
}
