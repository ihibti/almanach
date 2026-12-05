import { FARM, PLOTS, RULE, dayMonth, longDay, runOf } from '../data/farm'
import { AddButton } from './AddButton'
import { UiIcon } from './Sprite'
import { chances, crossing, decide, pct, roundCost, totalArea, type Answers } from '../lib/forecast'

export function DecisionCard({ cutoff, answers, onAsk, onShare, added }: { cutoff: string; answers: Answers; onAsk: (question: string) => void; onShare: () => void; added: boolean }) {
  const d = decide(cutoff, answers)
  const settled = answers.probe !== undefined
  const lo = Math.max(0.01, RULE.ratio - RULE.band)
  const hi = RULE.ratio + RULE.band
  const cross = crossing(chances(cutoff, d.hingeSector, answers))
  const obs = runOf(cutoff)[d.hingeSector.id].obs
  // L'échelle s'arrête à 60 % pour donner de la place à la zone de décision.
  const x = (v: number) => `${Math.min(100, (v / 0.6) * 100)}%`
  const area = totalArea()

  return (
    <section className={`decision decision-${d.action}`} aria-labelledby="dec-title">
      <p className="decision-kicker">
        Premier tour d’eau du maïs, {PLOTS.length} parcelles, {area.toLocaleString('fr-FR', { maximumFractionDigits: 0 })} ha
        {d.action === 'start' && <span className="tag tag-green">À commencer</span>}
        {d.action === 'wait' && <span className="tag tag-gray">On attend</span>}
        {d.action === 'ask' && <span className="tag tag-blue">Relevé attendu</span>}
      </p>
      <h1 id="dec-title">
        {d.action === 'start' && (
          <>
            Commencer l’arrosage <em>{longDay(cutoff, 1)}</em>
          </>
        )}
        {d.action === 'wait' && (
          <>
            Attendre, revoir <em>{longDay(cutoff, RULE.reviewDays)}</em>
          </>
        )}
        {d.action === 'ask' && 'Un relevé de sonde avant de décider'}
      </h1>
      <p className="doc-lead">
        {d.action === 'ask' && 'La prévision seule ne tranche pas. Le relevé dit s’il faut commencer à arroser demain ou attendre.'}
        {d.action === 'start' &&
          `Arroser toutes les parcelles prend ${d.duration} jours : il faut commencer maintenant pour que la dernière parcelle soit arrosée avant de manquer d’eau.`}
        {d.action === 'wait' && 'Aucune parcelle ne devrait manquer d’eau avant la fin d’un tour.'}
      </p>

      <div className="risk">
        <p className="risk-num">
          <b>{pct(d.probability)}</b>
          <span>
            de chances que la parcelle la plus exposée ({d.hingeSector.name.toLowerCase()}) manque d’eau avant le passage de l’enrouleur
          </span>
        </p>
        <div className="scale" aria-hidden="true">
          {!settled && <span className="scale-band" style={{ left: x(lo), width: `calc(${x(hi)} - ${x(lo)})` }} />}
          <span className="scale-tick" style={{ left: x(RULE.ratio) }} />
          <span className="scale-mark" style={{ left: x(d.probability) }} />
        </div>
        <div className="scale-legend" aria-hidden="true">
          <span>On attend</span>
          <span style={{ left: x(RULE.ratio) }} className="scale-at">
            16 %
          </span>
          <span>On arrose</span>
        </div>
        <p className="risk-note">
          {settled
            ? 'Avec le relevé, la décision se prend directement au seuil de 16 %.'
            : `Dans la zone bleue, de ${pct(lo)} à ${pct(hi)}, l’agent demande une mesure avant de trancher.`}
        </p>
      </div>

      <dl className="stats">
        <div>
          <dt>Eau dans le sol</dt>
          <dd>{pct(obs)}</dd>
          <dd className="stat-sub">seuil à 45 %</dd>
        </div>
        <div>
          <dt>Seuil atteint</dt>
          <dd>{cross.median ? dayMonth(cutoff, cross.median) : 'après 14 j'}</dd>
          <dd className="stat-sub">{cross.earliest ? `au plus tôt le ${dayMonth(cutoff, cross.earliest)}` : 'aucun risque en vue'}</dd>
        </div>
        <div>
          <dt>Coût du tour</dt>
          <dd>{roundCost().toLocaleString('fr-FR')} €</dd>
          <dd className="stat-sub">40 €/ha pour {RULE.passMm} mm</dd>
        </div>
        <div>
          <dt>Durée du tour</dt>
          <dd>{d.duration} jours</dd>
          <dd className="stat-sub">{FARM.reel} ha par jour</dd>
        </div>
      </dl>

      <p className="ask-agent">
        <button type="button" className="text-btn chat-link" onClick={() => onAsk('Explique-moi cette décision simplement, puis dis ce qui la ferait changer.')}>
          <UiIcon name="chat" size={12} />
          Demander à l’agent d’expliquer cette décision
        </button>
        <AddButton added={added} onClick={onShare}>
          Ajouter cette décision à ma question
        </AddButton>
      </p>

      <details className="more">
        <summary>D’où viennent ces chiffres</summary>
        <ul>
          <li>Parcelles : {PLOTS.length} parcelles de maïs déclarées au registre parcellaire (RPG 2023).</li>
          <li>Eau dans le sol : analyse SIM2 de Météo-France, prévue à 14 jours par Timestral (modèle 28M).</li>
          <li>Seuil d’irrigation : 45 % d’eau disponible ({RULE.triggerSource}).</li>
          <li>Seuil de décision : un passage coûte 40 €/ha et protège au moins 250 €/ha, soit 16 %.</li>
          <li>L’eau compte le plus {RULE.window}.</li>
          <li>L’enrouleur ({FARM.reel} ha par jour) est fictif.</li>
        </ul>
      </details>
    </section>
  )
}
