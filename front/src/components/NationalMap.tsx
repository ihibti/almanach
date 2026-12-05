import { useEffect, useRef, useState } from 'react'
import { dayMonth } from '../data/farm'
import { API_URL } from '../lib/desk'
import './national.css'

// Stream A: every SIM2 cell's chance of being below the irrigation trigger 7 days after the cutoff,
// from the national Timestral sweep stored in ClickHouse (GET /api/national).

type Cell = [number, number, number, number] // cell_id, lat, lon, chance
interface Region { region: string; cells: number; at_risk: number }
interface National { cutoff: string; lead_day: number; model_size: string; cost_loss_ratio: number; cells: Cell[]; at_risk: number; regions: Region[] }

const DEMO_CELLS = new Set([364018810, 372018810, 372018730, 380018810])
const BOUNDS = { latMin: 41.3, latMax: 51.2, lonMin: -5.3, lonMax: 9.7 }
const STEPS = [
  { upTo: 0.05, color: '#d9ead3', label: '< 5 %' },
  { upTo: 0.16, color: '#a8d5a2', label: '5–16 %' },
  { upTo: 0.4, color: '#f2c14e', label: '16–40 %' },
  { upTo: 0.7, color: '#e8833a', label: '40–70 %' },
  { upTo: 1.01, color: '#c0392b', label: '≥ 70 %' },
]
const colorOf = (p: number) => (STEPS.find((s) => p < s.upTo) ?? STEPS[STEPS.length - 1]).color
const fmt = (n: number) => n.toLocaleString('fr-FR')

export function NationalMap({ cutoff }: { cutoff: string }) {
  const [data, setData] = useState<National | null>(null)
  const [error, setError] = useState('')
  const canvas = useRef<HTMLCanvasElement>(null)
  const [width, setWidth] = useState(0)

  useEffect(() => {
    const el = canvas.current
    if (!el) return
    const observer = new ResizeObserver(([entry]) => setWidth(Math.round(entry.contentRect.width)))
    observer.observe(el)
    return () => observer.disconnect()
  }, [data !== null])

  useEffect(() => {
    let live = true
    setError('')
    fetch(`${API_URL}/api/national?cutoff=${cutoff}&lead=7`)
      .then(async (r) => {
        const body = await r.json().catch(() => ({}))
        if (!r.ok) throw new Error(typeof body.detail === 'string' ? body.detail : `La demande a échoué (${r.status}).`)
        return body as National
      })
      .then((d) => live && setData(d))
      .catch((e) => live && (setData(null), setError(e instanceof TypeError ? `Le service ne répond pas (${API_URL}).` : String(e.message ?? e))))
    return () => {
      live = false
    }
  }, [cutoff])

  useEffect(() => {
    const el = canvas.current
    if (!el || !data || !width) return
    const ratio = window.devicePixelRatio || 1
    const kx = Math.cos((46.5 * Math.PI) / 180)
    const height = (width * (BOUNDS.latMax - BOUNDS.latMin)) / ((BOUNDS.lonMax - BOUNDS.lonMin) * kx)
    el.width = width * ratio
    el.height = height * ratio
    el.style.height = `${height}px`
    const ctx = el.getContext('2d')
    if (!ctx) return
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0)
    ctx.clearRect(0, 0, width, height)
    const x = (lon: number) => ((lon - BOUNDS.lonMin) / (BOUNDS.lonMax - BOUNDS.lonMin)) * width
    const y = (lat: number) => ((BOUNDS.latMax - lat) / (BOUNDS.latMax - BOUNDS.latMin)) * height
    const size = Math.max(2, width / 115)
    for (const [, lat, lon, p] of data.cells) {
      ctx.fillStyle = colorOf(p)
      ctx.fillRect(x(lon) - size / 2, y(lat) - size / 2, size, size)
    }
    ctx.lineWidth = 2
    ctx.strokeStyle = getComputedStyle(el).getPropertyValue('--ink').trim() || '#12161b'
    for (const [id, lat, lon] of data.cells) {
      if (!DEMO_CELLS.has(id)) continue
      ctx.beginPath()
      ctx.arc(x(lon), y(lat), size * 1.6, 0, 2 * Math.PI)
      ctx.stroke()
    }
  }, [data, width])

  return (
    <section className="box national" aria-labelledby="national-title">
      <h2 id="national-title">La France entière dans 7 jours</h2>
      <p className="box-intro">
        Chance que la réserve du sol passe sous le seuil d’irrigation du maïs d’ici le {dayMonth(cutoff)} + 7 jours, pour les {data ? fmt(data.cells.length) : '9 892'} mailles SIM2 de
        Météo-France. Prévision Timestral {data?.model_size ?? '5M'} lue dans ClickHouse ; la ferme de démo est entourée.
      </p>
      {error && <p className="national-status">{error}</p>}
      {data && (
        <div className="national-body">
          <canvas ref={canvas} className="national-canvas" role="img" aria-label={`Carte de France : ${fmt(data.at_risk)} mailles sur ${fmt(data.cells.length)} au-dessus de ${Math.round(data.cost_loss_ratio * 100)} %`} />
          <div className="national-side">
            <p className="national-big">
              <strong>{fmt(data.at_risk)}</strong> mailles sur {fmt(data.cells.length)} dépassent {Math.round(data.cost_loss_ratio * 100)} %, le seuil où arroser coûte moins que perdre.
            </p>
            <ul className="national-legend" aria-label="Légende">
              {STEPS.map((s) => (
                <li key={s.label}>
                  <span className="national-swatch" style={{ background: s.color }} />
                  {s.label}
                </li>
              ))}
            </ul>
            <table className="national-regions">
              <thead>
                <tr><th>Région</th><th>À risque</th></tr>
              </thead>
              <tbody>
                {data.regions.filter((r) => r.region !== 'hors régions').slice(0, 6).map((r) => (
                  <tr key={r.region}>
                    <td>{r.region}</td>
                    <td>{Math.round((100 * r.at_risk) / r.cells)} % <span className="national-muted">({fmt(r.at_risk)}/{fmt(r.cells)})</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </section>
  )
}
