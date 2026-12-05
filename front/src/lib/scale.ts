// Échelle commune des risques (jauge de décision, tableau des parcelles, prévisions) :
// trois zones de la règle — on attend, on mesure, on arrose — chacune avec une largeur fixe à l'écran.
// L'échelle est donc linéaire par morceaux : la zone « on attend » (0 à 1 %) reste visible.

import { RULE } from '../data/farm'
import { pct } from './forecast'

export type Zone = 'wait' | 'ask' | 'start'

export interface ZoneSpan {
  key: Zone
  label: string
  /** Bornes en probabilité. */
  from: number
  to: number
  /** Largeur à l'écran, en %. */
  width: number
  /** Bornes en clair. */
  range: string
}

export const LO = Math.max(0.01, RULE.ratio - RULE.band)
export const HI = RULE.ratio + RULE.band

/** Sans relevé : trois zones. Relevé reçu : deux zones, séparées au seuil de 16 %. */
export function zones(settled: boolean): ZoneSpan[] {
  return settled
    ? [
        { key: 'wait', label: 'On attend', from: 0, to: RULE.ratio, width: 50, range: `moins de ${pct(RULE.ratio)}` },
        { key: 'start', label: 'On arrose', from: RULE.ratio, to: 1, width: 50, range: `${pct(RULE.ratio)} ou plus` },
      ]
    : [
        { key: 'wait', label: 'On attend', from: 0, to: LO, width: 16, range: `${pct(LO)} ou moins` },
        { key: 'ask', label: 'On mesure', from: LO, to: HI, width: 54, range: `${pct(LO)} à ${pct(HI)}` },
        { key: 'start', label: 'On arrose', from: HI, to: 1, width: 30, range: `${pct(HI)} ou plus` },
      ]
}

/** Position à l'écran (0 à 100) d'une probabilité. */
export function riskX(v: number, settled = false) {
  const zs = zones(settled)
  let acc = 0
  for (const z of zs) {
    if (v <= z.to || z === zs[zs.length - 1]) return acc + ((Math.min(Math.max(v, z.from), z.to) - z.from) / (z.to - z.from)) * z.width
    acc += z.width
  }
  return 100
}

/** Zone de la règle où tombe une probabilité. */
export function zoneOf(v: number, settled = false): Zone {
  if (settled) return v >= RULE.ratio ? 'start' : 'wait'
  return v >= HI ? 'start' : v <= LO ? 'wait' : 'ask'
}

/** « 1 chance sur 10 dès le … » plutôt que « au plus tôt » : dit ce que le chiffre mesure. */
export const ONE_IN_TEN = '1 chance sur 10'
