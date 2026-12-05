import { RULE, SECTORS } from '../data/farm'
import { chances, decide, quantilesFor, askedSector, type Answers } from './forecast'

export type Status = 'pending' | 'approved' | 'rejected'
export type Level = 'ok' | 'watch' | 'urgent'

export interface SectorView {
  water: 'dry' | 'near' | 'ok'
  watering: boolean
  watered: boolean
  sign: { text: string; level: Level }
}

/** Ce que montre le plan pour un jour donné (0 = demain), selon le relevé reçu et le plan validé. */
export interface MapView {
  sectors: Record<string, SectorView>
  /** État de chaque parcelle ce jour-là. */
  plots: Record<string, { watering: boolean; watered: boolean }>
  hinge: string
}

export function mapView(cutoff: string, day: number, answers: Answers, approved: boolean): MapView {
  const decision = decide(cutoff, answers)
  const planned = approved && decision.action === 'start'
  const asked = askedSector(cutoff)?.id
  const out: Record<string, SectorView> = {}
  const plots: MapView['plots'] = {}
  for (const s of SECTORS) {
    for (const p of s.plots) {
      plots[p.id] = { watering: planned && decision.watered[p.id] === day + 1, watered: planned && decision.watered[p.id] < day + 1 }
    }
    const leads = s.plots.map((p) => decision.watered[p.id])
    const watering = planned && leads.includes(day + 1)
    const watered = planned && Math.max(...leads) < day + 1
    const median = quantilesFor(cutoff, s, answers, asked).q[day][10]
    const chance = chances(cutoff, s, answers)[day]
    const water = median <= RULE.trigger ? 'dry' : chance >= 0.1 ? 'near' : 'ok'
    out[s.id] = {
      water,
      watering,
      watered,
      sign: watering
        ? { text: 'Arrosage', level: 'ok' }
        : watered
          ? { text: 'Arrosé', level: 'ok' }
          : water === 'dry'
            ? { text: 'Sous le seuil', level: 'urgent' }
            : water === 'near'
              ? { text: 'Proche du seuil', level: 'watch' }
              : { text: 'Assez d’eau', level: 'ok' },
    }
  }
  return { sectors: out, plots, hinge: decision.hinge.id }
}
