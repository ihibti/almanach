import { useEffect, useState } from 'react'

/** Compteur d'images à faible cadence pour l'animation pixel (12 i/s par défaut). */
export function useTicker(fps = 12, paused = false) {
  const [frame, setFrame] = useState(0)
  useEffect(() => {
    if (paused) return
    const id = setInterval(() => setFrame((f) => f + 1), 1000 / fps)
    return () => clearInterval(id)
  }, [fps, paused])
  return frame
}

export function useReducedMotion() {
  const [reduced, setReduced] = useState(
    () => typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches,
  )
  useEffect(() => {
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)')
    const on = () => setReduced(mq.matches)
    mq.addEventListener('change', on)
    return () => mq.removeEventListener('change', on)
  }, [])
  return reduced
}

/** Vrai tant que la requête média correspond (ex. '(max-width: 760px)'). */
export function useMediaQuery(query: string) {
  const [match, setMatch] = useState(() => typeof window !== 'undefined' && window.matchMedia(query).matches)
  useEffect(() => {
    const mq = window.matchMedia(query)
    const on = () => setMatch(mq.matches)
    on()
    mq.addEventListener('change', on)
    return () => mq.removeEventListener('change', on)
  }, [query])
  return match
}

/** Interpolation numérique simple vers une cible (compteurs KPI). */
export function useTween(target: number, ms = 700) {
  const [value, setValue] = useState(target)
  useEffect(() => {
    const from = value
    if (from === target) return
    const t0 = performance.now()
    let raf = 0
    const step = (now: number) => {
      const k = Math.min(1, (now - t0) / ms)
      setValue(from + (target - from) * k)
      if (k < 1) raf = requestAnimationFrame(step)
    }
    raf = requestAnimationFrame(step)
    return () => cancelAnimationFrame(raf)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [target, ms])
  return value
}
