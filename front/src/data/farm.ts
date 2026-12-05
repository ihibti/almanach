// Données réelles du seed (seed/*.jsonl), exportées par scripts/export_seed.py :
// 20 parcelles de maïs du RPG 2023 autour de Mont-de-Marsan, 4 mailles SIM2, prévisions Timestral 28M.
// Seul l'enrouleur est fictif. Les seuils viennent de runbook/maize_irrigation.toml.

import seed from './seed.json'

export const RULE = {
  trigger: 0.45,
  passCost: 40,
  passProtects: 250,
  ratio: 0.16,
  band: 0.15,
  reviewDays: 3,
  passMm: 30,
  triggerSource: 'FAO-56, maïs p = 0,55',
  window: 'de 15 feuilles à 10–15 jours après la floraison femelle',
}

export const FARM = {
  name: 'Ferme de démonstration',
  place: 'Mont-de-Marsan, Landes',
  reel: seed.farm.reel as number,
}

export interface Plot {
  id: string
  cell: string
  area: number
}

/** Un secteur regroupe les parcelles d'une même maille SIM2 : elles partagent la même prévision. */
export interface Sector {
  id: string
  name: string
  wp: number
  fc: number
  plots: Plot[]
  area: number
  /** Couleur d'identité du secteur (fixe : elle ne dépend pas de son état). */
  color: string
}

/** Teintes d'identité, distinctes des couleurs d'état (vert, bleu, rouge). */
const SECTOR_COLORS = ['#b08cf5', '#f08a4b', '#2cc7c0', '#ec6fa8', '#9aa3ad']

export const PLOTS: Plot[] = seed.plots

/** Nom d'un secteur d'après la position de sa maille par rapport au centre de l'exploitation. */
function sectorNames(cells: { id: string; lambx: number; lamby: number }[]) {
  if (cells.length === 1) return { [cells[0].id]: 'Secteur unique' }
  const xs = cells.map((c) => c.lambx)
  const ys = cells.map((c) => c.lamby)
  const mid = (v: number[]) => (Math.min(...v) + Math.max(...v)) / 2
  const span = (v: number[]) => Math.max(1, Math.max(...v) - Math.min(...v))
  const names: Record<string, string> = {}
  const seen: Record<string, number> = {}
  for (const c of cells) {
    const dx = (c.lambx - mid(xs)) / span(xs)
    const dy = (c.lamby - mid(ys)) / span(ys)
    const ns = dy > 0.2 ? 'nord' : dy < -0.2 ? 'sud' : ''
    const ew = dx > 0.2 ? 'est' : dx < -0.2 ? 'ouest' : ''
    const base = `Secteur ${[ns, ew].filter(Boolean).join('-') || 'centre'}`
    seen[base] = (seen[base] ?? 0) + 1
    names[c.id] = seen[base] > 1 ? `${base} ${seen[base]}` : base
  }
  return names
}

const NAMES = sectorNames(seed.cells)

export const SECTORS: Sector[] = seed.cells
  .map((c) => {
    const plots = PLOTS.filter((p) => p.cell === c.id)
    return { id: c.id, name: NAMES[c.id], wp: c.wp, fc: c.fc, plots, area: plots.reduce((s, p) => s + p.area, 0), color: '' }
  })
  .filter((s) => s.plots.length > 0)
  .sort((a, b) => b.area - a.area)
  .map((s, i) => ({ ...s, color: SECTOR_COLORS[Math.min(i, SECTOR_COLORS.length - 1)] }))

export const DATES: string[] = seed.dates
/** Dates du scénario de démo : le 18 juin la prévision ne tranche pas, le 20 juin on lance. */
export const DEMO_DATES = ['2025-06-18', '2025-06-20']
export const HORIZON = 14

export interface CellRun {
  /** 21 quantiles de l'eau disponible (SWI) pour chacun des 14 jours. */
  q: number[][]
  /** Valeur SIM2 le jour de la prévision. */
  obs: number
  /** Valeurs SIM2 des 14 jours suivants : ce qui s'est réellement passé, pour comparer après coup. */
  actual: (number | null)[]
}

const RUNS = seed.runs as unknown as Record<string, Record<string, CellRun>>
export const runOf = (cutoff: string) => RUNS[cutoff]

/** Décision de la règle de référence stockée dans le seed, pour vérifier notre calcul. */
export const EXPECT = seed.expect as unknown as Record<string, { action: string; probability: number; watered: Record<string, string> }>

/* Dates */
const WEEK = ['dimanche', 'lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi']
const MONTH = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre']
const at = (iso: string, plus = 0) => {
  const [y, m, d] = iso.split('-').map(Number)
  return new Date(Date.UTC(y, m - 1, d + plus))
}
/** « mercredi 18 juin » pour la date rejouée décalée de `plus` jours. */
export const longDay = (iso: string, plus = 0) => {
  const d = at(iso, plus)
  return `${WEEK[d.getUTCDay()]} ${d.getUTCDate() === 1 ? '1er' : d.getUTCDate()} ${MONTH[d.getUTCMonth()]}`
}
export const shortDay = (iso: string, plus = 0) => {
  const d = at(iso, plus)
  const w = WEEK[d.getUTCDay()]
  return `${w.charAt(0).toUpperCase()}${w.slice(1, 3)} ${d.getUTCDate()}`
}
export const dayMonth = (iso: string, plus = 0) => {
  const d = at(iso, plus)
  return `${d.getUTCDate() === 1 ? '1er' : d.getUTCDate()} ${MONTH[d.getUTCMonth()]}`
}
export const yearOf = (iso: string) => iso.slice(0, 4)
