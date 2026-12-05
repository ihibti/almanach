import { FARM, RULE, SECTORS, dayMonth, longDay } from '../data/farm'
import { decide, fr, pct, roundCost, type Answers } from '../lib/forecast'
import { attachDecision, attachPlan, type Attachment } from '../lib/librechat'
import type { Status } from '../lib/view'
import { AddButton } from './AddButton'
import { UiIcon } from './Sprite'

interface Props {
  cutoff: string
  answers: Answers
  status: Record<string, Status>
  onStatus: (id: string, s: Status) => void
  onAsk: (question: string, attach: Attachment[]) => void
  onShare: (a: Attachment) => void
  attached: Set<string>
}

export interface Plan {
  id: string
  title: string
  lines: string[]
  /** Passages de l'enrouleur, secteur par secteur. */
  rounds: { sector: string; color: string; when: string; detail: string }[]
}

/** Le plan proposé, en mots, tel qu'il partira une fois validé. */
export function planText(cutoff: string, answers: Answers): Plan | null {
  const d = decide(cutoff, answers)
  if (d.action === 'ask') return null
  if (d.action === 'wait') {
    return {
      id: `${cutoff}-wait`,
      title: `Pas d’irrigation avant ${longDay(cutoff, RULE.reviewDays)}`,
      lines: [
        `${pct(d.probability)} de chances qu’une parcelle manque d’eau avant le passage de l’enrouleur, sous les 16 % qui justifient un tour.`,
        `Nouvelle prévision et nouvelle décision ${longDay(cutoff, RULE.reviewDays)}.`,
      ],
      rounds: [],
    }
  }
  const rounds = SECTORS.map((s) => {
    const leads = s.plots.map((p) => d.watered[p.id])
    const a = Math.min(...leads)
    const b = Math.max(...leads)
    return {
      a,
      sector: s.name,
      color: s.color,
      when: a === b ? dayMonth(cutoff, a) : `${dayMonth(cutoff, a).split(' ')[0]} au ${dayMonth(cutoff, b)}`,
      detail: `${s.plots.length} parcelle${s.plots.length > 1 ? 's' : ''}, ${fr(s.area, 1)} ha`,
    }
  }).sort((x, y) => x.a - y.a)
  return {
    id: `${cutoff}-start`,
    title: `Arrosage à partir de ${longDay(cutoff, 1)}`,
    lines: [
      `${RULE.passMm} mm par passage, ${d.duration} jours, ${roundCost().toLocaleString('fr-FR')} €.`,
      `${pct(d.probability)} de chances que la parcelle la plus exposée manque d’eau avant son passage, au-dessus des 16 % qui justifient un tour.`,
    ],
    rounds,
  }
}

export function Outbox({ cutoff, answers, status, onStatus, onAsk, onShare, attached }: Props) {
  const plan = planText(cutoff, answers)
  const d = decide(cutoff, answers)
  const s = plan ? (status[plan.id] ?? 'pending') : 'pending'

  return (
    <section className="box" aria-labelledby="out-title">
      <h2 id="out-title">Plan à valider {plan && s === 'pending' && <span className="tag tag-gray">En attente</span>}</h2>
      <p className="box-intro">Rien ne part à l’enrouleur sans votre accord.</p>
      {!plan ? (
        <div className="bulletin is-waiting">
          <p>Le plan sera rédigé dès que le relevé demandé est envoyé.</p>
          <ol className="steps" aria-label="Étapes avant l’arrosage">
            <li className="is-now">
              <b>Relevé de sonde</b>
              <span>{d.hingeSector.name}, à saisir dans « Mesure demandée »</span>
            </li>
            <li>
              <b>Plan rédigé</b>
              <span>arroser ou attendre, et l’ordre des parcelles jour par jour</span>
            </li>
            <li>
              <b>Votre accord</b>
              <span>valider ou refuser le plan</span>
            </li>
            <li>
              <b>Ordre envoyé à l’enrouleur</b>
              <span>{FARM.reel} ha par jour</span>
            </li>
          </ol>
        </div>
      ) : (
        <div className={`bulletin is-${s}`}>
          <h3>{plan.title}</h3>
          {plan.rounds.length > 0 && <p className="rounds-note">Jours où l’enrouleur termine chaque secteur ({FARM.reel} ha par jour) :</p>}
          {plan.rounds.length > 0 && (
            <dl className="rounds">
              {plan.rounds.map((r) => (
                <div key={r.sector}>
                  <dt>{r.when}</dt>
                  <dd>
                    <b className="sname">
                      <i className="sdot" style={{ background: r.color }} aria-hidden="true" />
                      {r.sector}
                    </b>
                    <span>{r.detail}</span>
                  </dd>
                </div>
              ))}
            </dl>
          )}
          <ul className="bulletin-body">
            {plan.lines.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
          <div className="bulletin-actions">
            {s === 'pending' ? (
              <>
                <button type="button" className="btn btn-go" onClick={() => onStatus(plan.id, 'approved')}>
                  <UiIcon name="check" size={14} />
                  Valider le plan
                </button>
                <button type="button" className="btn" onClick={() => onStatus(plan.id, 'rejected')}>
                  Refuser
                </button>
              </>
            ) : (
              <>
                <span className={`tag ${s === 'approved' ? 'tag-green' : 'tag-red'}`}>
                  {s === 'approved' ? (plan.rounds.length ? 'Validé, ordre envoyé à l’enrouleur' : 'Validé') : 'Refusé'}
                </span>
                <button type="button" className="text-btn" onClick={() => onStatus(plan.id, 'pending')}>
                  Annuler
                </button>
              </>
            )}
            <button
              type="button"
              className="text-btn chat-link"
              onClick={() => onAsk('Justifie ce plan, puis dis ce qui pourrait le faire changer.', [attachDecision(cutoff, answers), attachPlan(plan)])}
            >
              <UiIcon name="chat" size={12} />
              Discuter avec l’agent
            </button>
            <AddButton added={attached.has('plan')} onClick={() => onShare(attachPlan(plan))}>
              Ajouter ce plan à ma question
            </AddButton>
          </div>
          <p className="trace-note">Décision de la règle de référence. La trace Langfuse s’affichera ici quand les agents seront branchés.</p>
        </div>
      )}
    </section>
  )
}
