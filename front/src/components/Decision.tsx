import { AnimatePresence, motion } from 'motion/react'
import { FARM, PLOTS, RULE, dayMonth, longDay, runOf } from '../data/farm'
import { AddButton } from './AddButton'
import { UiIcon } from './Sprite'
import { chances, crossing, decide, pct, roundCost, totalArea, type Answers } from '../lib/forecast'
import { useTween } from '../lib/hooks'
import { panelSpring } from '../lib/motion'
import { HI, LO, ONE_IN_TEN, riskX, zones } from '../lib/scale'

export function DecisionCard({ cutoff, answers, onAsk, onShare, added }: { cutoff: string; answers: Answers; onAsk: (question: string) => void; onShare: () => void; added: boolean }) {
  const d = decide(cutoff, answers)
  const settled = answers.probe !== undefined
  const cross = crossing(chances(cutoff, d.hingeSector, answers))
  const obs = runOf(cutoff)[d.hingeSector.id].obs
  const margin = Math.round((obs - RULE.trigger) * 100)
  const area = totalArea()
  const shown = useTween(d.probability, 500)
  const zs = zones(settled)
  const note = settled
    ? `Relevé reçu : on arrose dès ${pct(RULE.ratio)} de risque, sinon on attend.`
    : d.action === 'ask'
      ? `Entre ${pct(LO)} et ${pct(HI)}, la prévision seule ne suffit pas : un relevé de sonde tranche.`
      : d.action === 'start'
        ? `À ${pct(HI)} ou plus, on arrose sans attendre de relevé.`
        : `À ${pct(LO)} ou moins, aucune parcelle ne risque de manquer d’eau avant le passage.`

  return (
    <section className={`decision decision-${d.action}`} aria-labelledby="dec-title">
      <p className="decision-kicker">
        Premier tour d’eau du maïs, {PLOTS.length} parcelles, {area.toLocaleString('fr-FR', { maximumFractionDigits: 0 })} ha
        {d.action === 'start' && <span className="tag tag-green">À commencer</span>}
        {d.action === 'wait' && <span className="tag tag-gray">On attend</span>}
        {d.action === 'ask' && <span className="tag tag-blue">Relevé attendu</span>}
      </p>
      <AnimatePresence mode="wait" initial={false}>
        <motion.div key={`${cutoff}-${d.action}`} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }} transition={{ duration: 0.2 }}>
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
        </motion.div>
      </AnimatePresence>

      <div className="risk">
        <p className="risk-num">
          <b>{pct(shown)}</b>
          <span>
            de risque que la parcelle la plus exposée ({d.hingeSector.name.toLowerCase()}) manque d’eau avant le passage de l’enrouleur
          </span>
        </p>
        <div className="gauge" role="img" aria-label={`${pct(d.probability)} de risque. ${zs.map((z) => `${z.label} : ${z.range}`).join(', ')}.`}>
          <div className="gauge-track">
            {zs.map((z) => (
              <span key={z.key} className={`gauge-zone z-${z.key}${z.key === d.action ? ' is-on' : ''}`} style={{ width: `${z.width}%` }} />
            ))}
            {!settled && (
              <span className="gauge-tick" style={{ left: `${riskX(RULE.ratio)}%` }} title="Seuil de rentabilité : un passage coûte 40 €/ha et protège 250 €/ha">
                <small>{pct(RULE.ratio)}</small>
              </span>
            )}
            <motion.span className="gauge-needle" initial={false} animate={{ left: `${riskX(d.probability, settled)}%` }} transition={panelSpring} />
          </div>
          <div className="gauge-labels">
            {zs.map((z) => (
              <span key={z.key} className={`z-${z.key}${z.key === d.action ? ' is-on' : ''}`} style={{ width: `${z.width}%` }}>
                <b>{z.label}</b>
                <small>{z.range}</small>
              </span>
            ))}
          </div>
        </div>
        <AnimatePresence mode="wait" initial={false}>
          <motion.p key={note} className="risk-note" initial={{ opacity: 0, y: 4 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -4 }} transition={{ duration: 0.18 }}>
            {note}
          </motion.p>
        </AnimatePresence>
      </div>

      <dl className="stats">
        <div>
          <dt>Eau dans le sol</dt>
          <dd>{pct(obs)}</dd>
          <dd className="stat-sub">
            {d.hingeSector.name.toLowerCase()}, {margin >= 0 ? `${margin} points au-dessus` : `${-margin} points sous`} du seuil de 45 %
          </dd>
        </div>
        <div>
          <dt>Passage sous 45 %</dt>
          <dd>{cross.median ? `vers le ${dayMonth(cutoff, cross.median)}` : 'pas avant 14 j'}</dd>
          <dd className="stat-sub">{cross.earliest ? `${ONE_IN_TEN} dès le ${dayMonth(cutoff, cross.earliest)}` : 'aucun risque dans les 14 jours'}</dd>
        </div>
        <div>
          <dt>Coût du tour</dt>
          <dd>{roundCost().toLocaleString('fr-FR')} €</dd>
          <dd className="stat-sub">
            {RULE.passCost} €/ha pour {RULE.passMm} mm, sur {area.toLocaleString('fr-FR', { maximumFractionDigits: 0 })} ha
          </dd>
        </div>
        <div>
          <dt>Durée du tour</dt>
          <dd>{d.duration} jours</dd>
          <dd className="stat-sub">l’enrouleur arrose {FARM.reel} ha par jour</dd>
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
