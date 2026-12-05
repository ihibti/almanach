import { useState } from 'react'
import { HORIZON, RULE, SECTORS, longDay, runOf, shortDay, yearOf } from '../data/farm'
import { askedSector, chances, crossing, decide, fr, pct, quantilesFor, sectorById, type Answers } from '../lib/forecast'
import { attachDay, attachSector, type Attachment } from '../lib/librechat'
import { ONE_IN_TEN, riskX, zoneOf } from '../lib/scale'
import { AddButton } from './AddButton'
import { UiIcon } from './Sprite'

interface Props {
  cutoff: string
  day: number
  sector: string
  answers: Answers
  approved: boolean
  onDay: (d: number) => void
  onSector: (id: string) => void
  onAsk: (question: string, attach: Attachment[]) => void
  onShare: (a: Attachment) => void
  /** Identifiants des données déjà ajoutées à la question. */
  attached: Set<string>
}

// Axe du graphique d'eau disponible.
const MIN = 0.2
const MAX = 0.8
const y = (v: number) => Math.max(0, Math.min(100, ((v - MIN) / (MAX - MIN)) * 100))
const LEADS = Array.from({ length: HORIZON }, (_, i) => i)

export function Forecast({ cutoff, day, sector: sectorId, answers, approved, onDay, onSector, onAsk, onShare, attached }: Props) {
  const [hindsight, setHindsight] = useState(false)
  const sector = sectorById(sectorId)
  const asked = askedSector(cutoff)?.id
  const now = quantilesFor(cutoff, sector, answers, asked)
  const before = now.shift !== 0 ? runOf(cutoff)[sector.id].q : undefined
  const actual = runOf(cutoff)[sector.id].actual
  const p = chances(cutoff, sector, answers)
  const decision = decide(cutoff, answers)
  const counts = LEADS.map((i) => sector.plots.filter((pl) => decision.watered[pl.id] === i + 1).length)
  const cross = crossing(p)
  const settled = answers.probe !== undefined
  const sel = (i: number) => (i === day ? ' is-sel' : '')
  const draft = decision.action !== 'start'
  const sectorItem = attachSector(cutoff, sector, answers)

  return (
    <section className="forecast" aria-labelledby="fc-title">
      <div className="fc-head">
        <h2 id="fc-title">Prévisions sur 14 jours</h2>
        <div className="tabs" role="tablist" aria-label="Secteur">
          {SECTORS.map((s) => (
            <button key={s.id} type="button" role="tab" aria-selected={s.id === sectorId} className={s.id === sectorId ? 'tab is-on' : 'tab'} onClick={() => onSector(s.id)}>
              <span>
                <i className="sdot" style={{ background: s.color }} aria-hidden="true" />
                <b>{s.name}</b>
                <small>
                  {s.plots.length} parc., {fr(s.area)} ha
                </small>
              </span>
            </button>
          ))}
        </div>
      </div>

      <p className="fc-intro">
        Pour chaque jour : l’eau que le sol du {sector.name.toLowerCase()} devrait contenir, et le risque qu’elle passe sous le seuil d’irrigation de 45 %.
      </p>

      <div className="share-bar">
        <p>Cochez les jours à envoyer à l’agent. Cliquez une date pour la voir sur le plan.</p>
        <AddButton added={attached.has(sectorItem.id)} onClick={() => onShare(sectorItem)}>
          Ajouter les 14 jours
        </AddButton>
      </div>

      <div className="fc-sheet" role="tabpanel">
        <div className="fgrid fgrid-days">
          <span />
          {LEADS.map((i) => (
            <span key={i} className={`fdayw${sel(i)}`}>
              <button type="button" className="fday" onClick={() => onDay(i)} aria-pressed={i === day}>
                {shortDay(cutoff, i + 1)}
              </button>
              <label title={`Sélectionner ${longDay(cutoff, i + 1)} pour l’agent`}>
                <input type="checkbox" checked={attached.has(`day-${sector.id}-${i}`)} onChange={() => onShare(attachDay(cutoff, sector, i, answers))} />
                <span className="sr-only">Sélectionner {longDay(cutoff, i + 1)} pour l’agent</span>
              </label>
            </span>
          ))}
        </div>

        <div className="fgrid frow">
          <span className="flabel">
            <b>Eau disponible</b>
            <small>Barre : 8 chances sur 10. Pointillés : seuil 45 %</small>
          </span>
          {LEADS.map((i) => {
            const q = now.q[i]
            const [a, m, b] = [q[2], q[10], q[18]]
            const v = b <= RULE.trigger ? 'risk' : a > RULE.trigger ? 'safe' : 'unsure'
            const real = actual[i]
            return (
              <button
                key={i}
                type="button"
                tabIndex={-1}
                className={`fcell v-${v}${sel(i)}`}
                onClick={() => onDay(i)}
                title={`${longDay(cutoff, i + 1)} : ${pct(m)} le plus probable, entre ${pct(a)} et ${pct(b)}${hindsight && real != null ? `. Réel : ${pct(real)}` : ''}`}
              >
                <span className="fval">{pct(m)}</span>
                <span className="ftrack">
                  <i className="fth" style={{ bottom: `${y(RULE.trigger)}%` }} />
                  {before && (
                    <span className="fband-old" style={{ bottom: `${y(before[i][2])}%`, height: `${y(before[i][18]) - y(before[i][2])}%` }} />
                  )}
                  <span className="fband" style={{ bottom: `${y(a)}%`, height: `${Math.max(2, y(b) - y(a))}%` }} />
                  <span className="fmid" style={{ bottom: `${y(m)}%` }} />
                  {hindsight && real != null && <span className="freal" style={{ bottom: `${y(real)}%` }} />}
                </span>
                <span className="frange">
                  {Math.round(a * 100)}–{Math.round(b * 100)}
                </span>
              </button>
            )
          })}
        </div>

        <div className="fgrid frow frow-chance">
          <span className="flabel">
            <b>Risque d’être sous 45 %</b>
            <small>Pointillés : seuil de rentabilité, 16 %</small>
          </span>
          {LEADS.map((i) => {
            const z = zoneOf(p[i], settled)
            const k = z === 'start' ? 'risk' : z === 'ask' ? 'unsure' : 'safe'
            return (
              <button
                key={i}
                type="button"
                tabIndex={-1}
                className={`fcell c-${k}${sel(i)}`}
                onClick={() => onDay(i)}
                title={`${longDay(cutoff, i + 1)} : ${pct(p[i])} de chances d’être sous le seuil`}
              >
                <span className="fval">{p[i] < 0.01 ? '<1 %' : pct(p[i])}</span>
                <span className="ctrack">
                  <i className="cratio" style={{ bottom: `${riskX(RULE.ratio, settled)}%` }} />
                  <span className="cbar" style={{ height: `${Math.max(2, riskX(p[i], settled))}%` }} />
                </span>
              </button>
            )
          })}
        </div>

        <div className="fgrid frow-round">
          <span className="flabel">
            <b>Parcelles arrosées</b>
            <small>{draft ? 'Si l’arrosage commençait demain' : approved ? 'Plan validé' : 'Proposé, à valider'}</small>
          </span>
          {LEADS.map((i) => (
            <span key={i} className={`fround${sel(i)}`}>
              {counts[i] > 0 && (
                <span className={`chip-round ${draft ? 'is-draft' : approved ? 'is-ok' : ''}`} title={`${counts[i]} parcelle${counts[i] > 1 ? 's' : ''} arrosée${counts[i] > 1 ? 's' : ''}`}>
                  {counts[i]} parc.
                </span>
              )}
            </span>
          ))}
        </div>

        <p className="frow-sum">
          {cross.median
            ? `Le ${sector.name.toLowerCase()} passe sous le seuil vers le ${longDay(cutoff, cross.median)}`
            : `Le ${sector.name.toLowerCase()} ne devrait pas passer sous le seuil dans les 14 jours`}
          {cross.earliest && (!cross.median || cross.earliest < cross.median) ? ` (${ONE_IN_TEN} dès le ${longDay(cutoff, cross.earliest)}).` : '.'}{' '}
          <button type="button" className="text-btn chat-link" onClick={() => onAsk('Quand faut-il irriguer ce secteur, et avec quelle certitude ?', [attachSector(cutoff, sector, answers)])}>
            <UiIcon name="chat" size={12} />
            Demander à l’agent
          </button>
        </p>

        <ul className="legend">
          <li>
            <i className="key key-safe" /> Assez d’eau
          </li>
          <li>
            <i className="key key-unsure" /> Incertain : la fourchette passe le seuil
          </li>
          <li>
            <i className="key key-risk" /> Sous le seuil
          </li>
          {before && (
            <li>
              <i className="key key-old" /> Fourchette avant le relevé
            </li>
          )}
          <li className="legend-toggle">
            <label>
              <input type="checkbox" checked={hindsight} onChange={(e) => setHindsight(e.target.checked)} />
              <i className="key key-real" /> Montrer ce qui s’est réellement passé ensuite
            </label>
          </li>
        </ul>
      </div>
      <p className="fc-foot">
        Eau disponible dans la zone des racines : 0 % au point de flétrissement, 100 % quand le sol est plein. Chaque barre couvre 8
        chances sur 10 ; le trait au milieu est la valeur la plus probable. Prévision Timestral 28M du {longDay(cutoff)} {yearOf(cutoff)}, maille
        SIM2 {sector.id}. Les valeurs réelles viennent de SIM2 et n’étaient pas connues à cette date.
      </p>
    </section>
  )
}
