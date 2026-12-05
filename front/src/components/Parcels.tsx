import { PLOTS, RULE, dayMonth, runOf, type Plot, type Sector } from '../data/farm'
import { chances, crossing, decide, fr, pct, sectorById, type Answers } from '../lib/forecast'
import { ONE_IN_TEN, riskX, zoneOf, zones } from '../lib/scale'

interface Props {
  cutoff: string
  answers: Answers
  approved: boolean
  selected: string
  onSector: (id: string) => void
  onAsk: (question: string) => void
  onShare: (plotId: string) => void
  attached: Set<string>
}

/** Les 20 parcelles, dans l'ordre de passage de l'enrouleur. */
export function Parcels({ cutoff, answers, approved, selected, onSector, onAsk, onShare, attached }: Props) {
  const d = decide(cutoff, answers)
  const rows = [...PLOTS].sort((a, b) => d.watered[a.id] - d.watered[b.id] || a.id.localeCompare(b.id))
  const settled = answers.probe !== undefined
  // L'enrouleur passe secteur par secteur : on regroupe les lignes qui se suivent dans un même secteur.
  // Eau du jour et date de passage sous le seuil sont celles du secteur (une maille SIM2) : elles vont dans l'en-tête du groupe.
  const groups: { sector: Sector; plots: Plot[]; start: number }[] = []
  rows.forEach((p, i) => {
    const s = sectorById(p.cell)
    const last = groups[groups.length - 1]
    if (last && last.sector.id === s.id) last.plots.push(p)
    else groups.push({ sector: s, plots: [p], start: i })
  })
  const allPicked = rows.every((p) => attached.has(`plot-${p.id}`))
  const state = d.action === 'start' ? (approved ? 'Validé' : 'Proposé') : 'Si l’arrosage commençait demain'

  return (
    <section className="parcels" aria-labelledby="parcels-title">
      <div className="fc-head">
        <h2 id="parcels-title">Parcelles</h2>
        <p className="head-note">
          Cochez des parcelles pour les envoyer à l’agent.{' '}
          {PLOTS.length} parcelles, {fr(PLOTS.reduce((s, p) => s + p.area, 0), 2)} ha, dans l’ordre de passage de l’enrouleur
        </p>
      </div>
      <div className="table-wrap">
        <table className="grid">
          <thead>
            <tr>
              <th scope="col" className="cell-check">
                <label title={allPicked ? 'Tout désélectionner' : 'Tout sélectionner'}>
                  <input
                    type="checkbox"
                    checked={allPicked}
                    onChange={() => rows.filter((p) => attached.has(`plot-${p.id}`) === allPicked).forEach((p) => onShare(p.id))}
                  />
                  <span className="sr-only">Sélectionner toutes les parcelles pour l’agent</span>
                </label>
              </th>
              <th scope="col" className="num">Ordre</th>
              <th scope="col">Parcelle (RPG 2023)</th>
              <th scope="col" className="num">Surface</th>
              <th scope="col">Risque avant le passage de l’enrouleur</th>
              <th scope="col">Arrosée le ({state.toLowerCase()})</th>
            </tr>
          </thead>
          {groups.map((g) => {
            const s = g.sector
            const c = crossing(chances(cutoff, s, answers))
            const obs = runOf(cutoff)[s.id].obs
            const area = g.plots.reduce((t, p) => t + p.area, 0)
            return (
              <tbody key={`${s.id}-${g.start}`}>
                <tr className={`grp${s.id === selected ? ' is-sel' : ''}`} onClick={() => onSector(s.id)}>
                  <th scope="rowgroup" colSpan={6}>
                    <span className="grp-in">
                      <span className="sname">
                        <i className="sdot" style={{ background: s.color }} aria-hidden="true" />
                        <b>{s.name}</b>
                        <small>
                          {g.plots.length} parcelle{g.plots.length > 1 ? 's' : ''}, {fr(area, 1)} ha
                        </small>
                      </span>
                      <span className="grp-facts">
                        <span>
                          Eau aujourd’hui <b className={obs <= RULE.trigger ? 'is-low' : undefined}>{pct(obs)}</b>
                        </span>
                        <span>
                          Sous 45 % <b>{c.median ? `vers le ${dayMonth(cutoff, c.median)}` : 'pas avant 14 j'}</b>
                          {c.earliest && <small>{ONE_IN_TEN} dès le {dayMonth(cutoff, c.earliest)}</small>}
                        </span>
                      </span>
                    </span>
                  </th>
                </tr>
                {g.plots.map((p, k) => {
                  const risk = d.risks[p.id]
                  const level = { wait: 'safe', ask: 'unsure', start: 'risk' }[zoneOf(risk, settled)]
                  const hinge = p.id === d.hinge.id
                  return (
                    <tr key={p.id} className={`${s.id === selected ? 'is-sel' : ''} ${hinge ? 'is-hinge' : ''}`} onClick={() => onSector(s.id)}>
                      <td className="cell-check">
                        <label onClick={(e) => e.stopPropagation()}>
                          <input type="checkbox" checked={attached.has(`plot-${p.id}`)} onChange={() => onShare(p.id)} />
                          <span className="sr-only">Sélectionner la parcelle {p.id.replace('2023-', '')} pour l’agent</span>
                        </label>
                      </td>
                      <td className="num cell-order" data-label="Ordre">{g.start + k + 1}</td>
                      <td data-label="Parcelle" className="cell-id">
                        <span className="mono">{p.id.replace('2023-', '')}</span>
                        {hinge && <span className="tag tag-ink">La plus exposée</span>}
                      </td>
                      <td className="num" data-label="Surface">{fr(p.area, 2)} ha</td>
                      <td data-label="Risque avant passage">
                        <span className="riskcell">
                          <span className={`riskbar r-${level}`}>
                            {zones(settled).map((z) => (
                              <span key={z.key} className={`rz rz-${z.key}`} style={{ width: `${z.width}%` }} />
                            ))}
                            <i style={{ width: `${Math.max(1.5, riskX(risk, settled))}%` }} />
                            <b style={{ left: `${riskX(RULE.ratio, settled)}%` }} />
                          </span>
                          <span className="num">{risk < 0.01 ? '<1 %' : pct(risk)}</span>
                        </span>
                      </td>
                      <td data-label="Arrosée le">{dayMonth(cutoff, d.watered[p.id])}</td>
                    </tr>
                  )
                })}
              </tbody>
            )
          })}
        </table>
      </div>
      <p className="fc-foot">
        Risque avant passage : chance que la parcelle passe sous le seuil de 45 % avant que l’enrouleur l’atteigne. La barre suit la même
        échelle que la décision (on attend, on mesure, on arrose) ; le trait marque le seuil de rentabilité de 16 %. Les parcelles d’un même
        secteur partagent une maille SIM2, donc la même prévision : l’eau du jour et la date de passage sous 45 % sont données par secteur.{' '}
        <button type="button" className="text-btn" onClick={() => onAsk('Pourquoi l’enrouleur passe-t-il dans cet ordre, et quelle parcelle est la plus exposée ?')}>
          Demander à l’agent pourquoi cet ordre
        </button>
      </p>
    </section>
  )
}
