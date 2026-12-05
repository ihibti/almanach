// Portage fidèle du cœur de décision Python (src/farmanach/core : quantiles, round, decision, probe).
// Le front ne décide rien de son côté : il rejoue la règle de référence sur les prévisions du seed.

import { FARM, HORIZON, PLOTS, RULE, SECTORS, runOf, type Plot, type Sector } from '../data/farm'

/** Relevé de sonde en % d'humidité volumique. */
export interface Answers {
  probe?: number
}

export const fr = (v: number, d = 0) =>
  v.toLocaleString('fr-FR', { maximumFractionDigits: d, minimumFractionDigits: d }).replace('-', '−')
export const pct = (v: number) => `${fr(v * 100)} %`
export const sectorById = (id: string) => SECTORS.find((s) => s.id === id)!
export const sectorOfPlot = (plotId: string) => sectorById(PLOTS.find((p) => p.id === plotId)!.cell)

const LEVELS = [0.01, ...Array.from({ length: 19 }, (_, i) => Math.round(0.05 * (i + 1) * 100) / 100), 0.99]

/** Probabilité d'être sous `x`, lue dans les 21 quantiles par interpolation linéaire (quantiles.prob_below). */
export function probBelow(quantiles: number[], x: number) {
  const q: number[] = []
  quantiles.forEach((v, i) => q.push(i === 0 ? v : Math.max(v, q[i - 1])))
  const lower = q.filter((v) => v <= x).length - 1
  const upper = q.length - q.filter((v) => v >= x).length
  if (lower < 0) return 0.005
  if (upper > q.length - 1) return 0.995
  const span = q[upper] - q[lower]
  const f = span > 0 ? (x - q[lower]) / span : 0.5
  return LEVELS[lower] + (LEVELS[upper] - LEVELS[lower]) * f
}

/** Relevé de sonde (fraction volumique) → eau disponible (probe.volumetric_to_swi). */
export const swiFromReading = (s: Sector, percent: number) => (percent / 100 - s.wp) / (s.fc - s.wp)
export const readingFromSwi = (s: Sector, swi: number) => (s.wp + swi * (s.fc - s.wp)) * 100

/**
 * Quantiles d'un secteur. Quand un relevé est arrivé pour ce secteur, la prévision est décalée de l'écart
 * entre le relevé et la valeur modélisée. C'est un remplaçant simple de la nouvelle prévision Timestral
 * que les agents calculeront (answer_ask) ; il est signalé comme tel à l'écran.
 */
export function quantilesFor(cutoff: string, sector: Sector, answers: Answers, askedSector?: string) {
  const cell = runOf(cutoff)[sector.id]
  if (answers.probe === undefined || askedSector !== sector.id) return { q: cell.q, shift: 0 }
  const shift = swiFromReading(sector, answers.probe) - cell.obs
  return { q: cell.q.map((day) => day.map((v) => v + shift)), shift }
}

export interface FarmDecision {
  action: 'start' | 'wait' | 'ask'
  probability: number
  hinge: Plot
  hingeSector: Sector
  /** Jour d'arrosage de chaque parcelle, en jours après la date rejouée (1 = demain). */
  watered: Record<string, number>
  /** Durée du tour en jours. */
  duration: number
  risks: Record<string, number>
}

function decideFrom(cutoff: string, answers: Answers, askedSector: string | undefined, band: number): FarmDecision {
  const p: Record<string, number[]> = {}
  for (const s of SECTORS) p[s.id] = quantilesFor(cutoff, s, answers, askedSector).q.map((day) => probBelow(day, RULE.trigger))

  // round.watering_order : les parcelles qui atteignent le seuil le plus tôt passent d'abord.
  const key = (plot: Plot) => {
    const lead = p[plot.cell].findIndex((v) => v >= 0.5)
    return [lead === -1 ? Infinity : lead + 1, -p[plot.cell][HORIZON - 1]] as const
  }
  const ordered = PLOTS.map((plot, i) => ({ plot, i, k: key(plot) })).sort(
    (a, b) => a.k[0] - b.k[0] || a.k[1] - b.k[1] || a.i - b.i,
  )

  // round.watering_offsets, puis le risque de chaque parcelle avant le passage de l'enrouleur.
  let covered = 0
  const watered: Record<string, number> = {}
  const risks: Record<string, number> = {}
  let hinge = ordered[0].plot
  let duration = 1
  for (const { plot } of ordered) {
    covered += plot.area
    const offset = Math.max(0, Math.ceil(covered / FARM.reel - 1e-9) - 1)
    watered[plot.id] = 1 + offset
    duration = Math.max(duration, offset + 1)
    risks[plot.id] = Math.max(...p[plot.cell].slice(0, Math.min(HORIZON, RULE.reviewDays + 1 + offset)))
    if (risks[plot.id] > risks[hinge.id]) hinge = plot
  }
  const probability = risks[hinge.id]
  const action = probability >= RULE.ratio + band ? 'start' : probability <= RULE.ratio - band ? 'wait' : 'ask'
  return { action, probability, hinge, hingeSector: sectorById(hinge.cell), watered, duration, risks }
}

/** Décision de la règle de référence, sans relevé. */
export const baseDecision = (cutoff: string) => decideFrom(cutoff, {}, undefined, RULE.band)

/** Décision affichée : la règle de référence, ou la décision tranchée (sans zone d'attente) une fois le relevé reçu. */
export function decide(cutoff: string, answers: Answers): FarmDecision {
  const base = baseDecision(cutoff)
  if (answers.probe === undefined || base.action !== 'ask') return base
  return decideFrom(cutoff, answers, base.hingeSector.id, 0)
}

/** Secteur sur lequel porte la demande de relevé, s'il y en a une. */
export const askedSector = (cutoff: string) => {
  const base = baseDecision(cutoff)
  return base.action === 'ask' ? base.hingeSector : undefined
}

/** Chance d'être sous le seuil, jour par jour, pour un secteur. */
export function chances(cutoff: string, sector: Sector, answers: Answers) {
  return quantilesFor(cutoff, sector, answers, askedSector(cutoff)?.id).q.map((day) => probBelow(day, RULE.trigger))
}

/** decision.crossing_date_range : jours (1 = demain) où le passage sous le seuil devient possible, probable, quasi certain. */
export function crossing(p: number[]) {
  const first = (level: number) => {
    const i = p.findIndex((v) => v >= level)
    return i === -1 ? undefined : i + 1
  }
  return { earliest: first(0.1), median: first(0.5), latest: first(0.9) }
}

export const totalArea = () => PLOTS.reduce((s, p) => s + p.area, 0)
export const roundCost = () => Math.round(totalArea() * RULE.passCost)
