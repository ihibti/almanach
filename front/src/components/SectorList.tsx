import { motion } from 'motion/react'
import { SECTORS } from '../data/farm'
import { askedSector, chances, fr, pct, quantilesFor, type Answers } from '../lib/forecast'
import type { MapView } from '../lib/view'

interface Props {
  cutoff: string
  day: number
  answers: Answers
  view: MapView
  selected: string
  onSelect: (id: string) => void
}

/** Sous le plan : les quatre secteurs nommés, avec l'eau prévue et le risque du jour affiché. */
export function SectorList({ cutoff, day, answers, view, selected, onSelect }: Props) {
  const asked = askedSector(cutoff)?.id
  return (
    <ul className="sectors" aria-label="Secteurs, jour affiché">
      {SECTORS.map((s) => {
        const v = view.sectors[s.id]
        const median = quantilesFor(cutoff, s, answers, asked).q[day][10]
        const p = chances(cutoff, s, answers)[day]
        const on = s.id === selected
        return (
          <li key={s.id}>
            <button type="button" className={`sector${on ? ' is-on' : ''}`} onClick={() => onSelect(s.id)} aria-pressed={on}>
              {on && <motion.span layoutId="sector-on" className="sector-bg" transition={{ type: 'spring', stiffness: 500, damping: 40 }} />}
              <span className="sector-name">
                <i className="sdot" style={{ background: s.color }} aria-hidden="true" />
                <b>{s.name.replace('Secteur ', '')}</b>
                <small>
                  {s.plots.length} parc., {fr(s.area)} ha
                </small>
              </span>
              <span className={`sector-sign lvl-${v.sign.level}`}>{v.sign.text}</span>
              <span className="sector-num">
                <b>{pct(median)}</b>
                <small>eau prévue</small>
              </span>
              <span className="sector-num">
                <b>{p < 0.01 ? '<1 %' : pct(p)}</b>
                <small>risque sous 45 %</small>
              </span>
            </button>
          </li>
        )
      })}
    </ul>
  )
}
