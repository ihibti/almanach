import { PLOTS, RULE, dayMonth, runOf } from '../data/farm'
import { chances, crossing, decide, fr, pct, sectorById, type Answers } from '../lib/forecast'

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
  const cross: Record<string, ReturnType<typeof crossing>> = {}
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
              <th scope="col">Secteur</th>
              <th scope="col" className="num">Surface</th>
              <th scope="col" className="num">Eau aujourd’hui</th>
              <th scope="col">Seuil atteint vers</th>
              <th scope="col">Risque avant passage</th>
              <th scope="col">Arrosage ({state.toLowerCase()})</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((p, i) => {
              const s = sectorById(p.cell)
              cross[s.id] ??= crossing(chances(cutoff, s, answers))
              const risk = d.risks[p.id]
              const level = risk >= RULE.ratio + RULE.band ? 'risk' : risk > Math.max(0.01, RULE.ratio - RULE.band) ? 'unsure' : 'safe'
              const hinge = p.id === d.hinge.id
              return (
                <tr key={p.id} className={`${s.id === selected ? 'is-sel' : ''} ${hinge ? 'is-hinge' : ''}`} onClick={() => onSector(s.id)}>
                  <td className="cell-check">
                    <label onClick={(e) => e.stopPropagation()}>
                      <input type="checkbox" checked={attached.has(`plot-${p.id}`)} onChange={() => onShare(p.id)} />
                      <span className="sr-only">Sélectionner la parcelle {p.id.replace('2023-', '')} pour l’agent</span>
                    </label>
                  </td>
                  <td className="num" data-label="Ordre">{i + 1}</td>
                  <td data-label="Parcelle" className="cell-id">
                    <span className="mono">{p.id.replace('2023-', '')}</span>
                    {hinge && <span className="tag tag-ink">La plus exposée</span>}
                  </td>
                  <td data-label="Secteur">
                    <span className="sname">
                      <i className="sdot" style={{ background: s.color }} aria-hidden="true" />
                      {s.name.replace('Secteur ', '')}
                    </span>
                  </td>
                  <td className="num" data-label="Surface">{fr(p.area, 2)} ha</td>
                  <td className="num" data-label="Eau aujourd’hui">{pct(runOf(cutoff)[s.id].obs)}</td>
                  <td data-label="Seuil atteint vers">{cross[s.id].median ? dayMonth(cutoff, cross[s.id].median!) : 'après 14 jours'}</td>
                  <td data-label="Risque avant passage">
                    <span className="riskcell">
                      <span className={`riskbar r-${level}`}>
                        <i style={{ width: `${Math.max(2, risk * 100)}%` }} />
                        <b style={{ left: `${RULE.ratio * 100}%` }} />
                      </span>
                      <span className="num">{risk < 0.01 ? '<1 %' : pct(risk)}</span>
                    </span>
                  </td>
                  <td data-label="Arrosage">{dayMonth(cutoff, d.watered[p.id])}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      <p className="fc-foot">
        Risque avant passage : chance que la parcelle passe sous le seuil de 45 % avant que l’enrouleur l’atteigne. Le trait marque le
        seuil de décision de 16 %. Les parcelles d’un même secteur partagent la même maille SIM2, donc la même prévision.{' '}
        <button type="button" className="text-btn" onClick={() => onAsk('Pourquoi l’enrouleur passe-t-il dans cet ordre, et quelle parcelle est la plus exposée ?')}>
          Demander à l’agent pourquoi cet ordre
        </button>
      </p>
    </section>
  )
}
