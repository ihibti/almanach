import { useState, type FormEvent } from 'react'
import { RULE, longDay, runOf, type Sector } from '../data/farm'
import { askedSector, baseDecision, decide, fr, readingFromSwi, swiFromReading, type Answers } from '../lib/forecast'
import { attachDecision, attachSector, type Attachment } from '../lib/librechat'
import { UiIcon } from './Sprite'

interface Ask {
  sector: Sector
  question: string
  why: string
  hint: string
  unit: string
  placeholder: string
  min: number
  max: number
}

interface Props {
  cutoff: string
  answers: Answers
  onAnswer: (value: number | undefined) => void
  onShow: (sectorId: string) => void
  onAsk: (question: string, attach: Attachment[]) => void
}

interface Impact {
  min: number
  max: number
  /** Valeur qui fait basculer la décision. */
  limit: number
  /** Valeur attendue par la prévision, si elle existe. */
  expected?: number
  low: { when: string; label: string; then: string }
  high: { when: string; label: string; then: string }
  /** Côté qui déclenche une action. */
  hot: 'low' | 'high'
}

/** Ce que le relevé change, calculé avec la même règle de décision que le reste de la page. */
function impact(cutoff: string, ask: Ask): Impact {
  const s = ask.sector
  const min = Math.round(s.wp * 1000) / 10
  const max = Math.round(s.fc * 1000) / 10
  // Relevé le plus humide qui fait encore lancer le tour.
  let limit = min
  for (let t = max; t >= min; t = Math.round((t - 0.1) * 10) / 10) {
    if (decide(cutoff, { probe: t }).action === 'start') {
      limit = t
      break
    }
  }
  return {
    min,
    max,
    limit,
    expected: readingFromSwi(s, runOf(cutoff)[s.id].obs),
    hot: 'low',
    low: { when: `${fr(limit, 1)} % ou moins`, label: 'On arrose', then: `Pas assez de réserve pour tenir jusqu’au passage de l’enrouleur : l’arrosage commence ${longDay(cutoff, 1)}.` },
    high: {
      when: `Plus de ${fr(limit, 1)} %`,
      label: 'On attend',
      then: `Assez d’eau pour l’instant : on attend et on revoit la prévision ${longDay(cutoff, RULE.reviewDays)}.`,
    },
  }
}

const parse = (text: string) => {
  const v = Number(text.replace(',', '.').replace('−', '-').trim())
  return text.trim() === '' || Number.isNaN(v) ? undefined : v
}

function AskForm({
  cutoff, ask, answers, onAnswer, onShow, onAsk,
}: { cutoff: string; ask: Ask; answers: Answers; onAnswer: Props['onAnswer']; onShow: Props['onShow']; onAsk: Props['onAsk'] }) {
  const [text, setText] = useState('')
  const [error, setError] = useState('')
  const needed = true
  const im = impact(cutoff, ask)
  const typed = parse(text)
  // Côté où tombe la valeur en cours de saisie, pour l'éclairer avant l'envoi.
  const side = typed === undefined ? undefined : im.hot === 'low' ? (typed <= im.limit ? 'low' : 'high') : typed >= im.limit ? 'high' : 'low'
  const pos = (v: number) => `${Math.max(0, Math.min(100, ((v - im.min) / (im.max - im.min)) * 100))}%`

  const submit = (e: FormEvent) => {
    e.preventDefault()
    const v = parse(text)
    if (v === undefined) return setError('Entrez un nombre, par exemple ' + ask.placeholder + '.')
    if (v < ask.min || v > ask.max) return setError(`La valeur doit être entre ${ask.min} et ${ask.max} ${ask.unit}.`)
    setError('')
    onAnswer(v)
  }

  const meta = (
    <p className="ask-meta">
      <span className={needed ? 'tag tag-ink' : 'tag tag-gray'}>{needed ? 'Nécessaire' : 'Facultatif'}</span>
      <span className="sname">
        <i className="sdot" style={{ background: ask.sector.color }} aria-hidden="true" />
        {ask.sector.name}
      </span>
    </p>
  )
  const form = (
    <form onSubmit={submit} className="ask-form" noValidate>
      <label htmlFor="ask-probe">{ask.hint}</label>
      <div className="ask-row">
        <span className="ask-input">
          <input
            id="ask-probe"
            inputMode="decimal"
            value={text}
            placeholder={ask.placeholder}
            onChange={(e) => setText(e.target.value)}
            aria-invalid={error !== ''}
            aria-describedby={error ? 'ask-probe-err' : undefined}
          />
          <span>{ask.unit}</span>
        </span>
        <button type="submit" className="btn btn-go">Envoyer</button>
      </div>
      {error && (
        <p className="ask-error" id={'ask-probe-err'} role="alert">
          {error}
        </p>
      )}
    </form>
  )
  const links = (
    <p className="ask-links">
      <button type="button" className="text-btn" onClick={() => onShow(ask.sector.id)}>
        Voir la prévision
      </button>
      <button type="button" className="text-btn chat-link" onClick={() =>
          onAsk(`Tu me demandes : « ${ask.question} » Pourquoi, et que décideras-tu selon la valeur ?`, [
            attachDecision(cutoff, answers),
            attachSector(cutoff, ask.sector, answers),
          ])
        }>
        <UiIcon name="chat" size={12} />
        Demander à l’agent
      </button>
    </p>
  )

  return (
    <li className={needed ? 'ask ask-b is-needed' : 'ask ask-b'}>
      <div>
        <div>
          {meta}
          <h3>{ask.question}</h3>
          <p className="ask-why">{ask.why}</p>
        </div>
        {form}
      </div>
      <div className="ruler" aria-hidden="true">
        <div className="ruler-bar">
          <span className={`ruler-zone ${im.hot === 'low' ? 'is-hot' : ''} ${side === 'low' ? 'is-on' : ''}`} style={{ width: pos(im.limit) }}>
            <b>{im.low.label}</b>
            <small>{im.low.when}</small>
          </span>
          <span className={`ruler-zone ${im.hot === 'high' ? 'is-hot' : ''} ${side === 'high' ? 'is-on' : ''}`} style={{ flex: 1 }}>
            <b>{im.high.label}</b>
            <small>{im.high.when.replace('Plus de', 'plus de')}</small>
          </span>
          {im.expected !== undefined && (
            <i className="ruler-exp" style={{ left: pos(im.expected) }}>
              <small>modèle ≈ {fr(im.expected, 1)} %</small>
            </i>
          )}
          {typed !== undefined && <i className="ruler-dot" style={{ left: pos(typed) }} />}
        </div>
        <div className="ruler-ticks">
          <span>
            {fr(im.min)} {ask.unit === '%' ? '%' : ''}
          </span>
          <span className="ruler-at" style={{ left: pos(im.limit) }}>
            {fr(im.limit, 1)} {ask.unit === '%' ? '%' : ''}
          </span>
          <span>
            {fr(im.max)} {ask.unit === '%' ? '%' : ''}
          </span>
        </div>
      </div>
      <p className="ruler-note">
        {side
          ? im[side].then
          : im.expected !== undefined
            ? `Lisez la sonde et tapez la valeur : la barre montre aussitôt de quel côté elle tombe. Le modèle estime environ ${fr(im.expected, 1)} %, tout près de la limite : c’est pour ça que la mesure compte.`
            : 'Tapez votre comptage pour voir de quel côté il tombe.'}
      </p>
      {links}
    </li>
  )
}

export function Asks({ cutoff, answers, onAnswer, onShow, onAsk }: Props) {
  const sector = askedSector(cutoff)
  const base = baseDecision(cutoff)

  const ask: Ask | undefined = sector && {
    sector,
    question: `Que lit la sonde du ${sector.name.toLowerCase()} à 30 cm ?`,
    why: 'C’est là que se trouve la parcelle la plus exposée, et la prévision seule ne permet pas de trancher.',
    hint: 'Humidité volumique lue sur la sonde',
    unit: '%',
    placeholder: fr(Math.round(readingFromSwi(sector, runOf(cutoff)[sector.id].obs) * 2) / 2, 1),
    min: 2,
    max: 60,
  }

  return (
    <section className="box" aria-labelledby="asks-title">
      <h2 id="asks-title">
        Mesure demandée
      </h2>
      {!ask ? (
        <p className="box-intro">
          {base.action === 'start'
            ? 'Aucune : la prévision suffit pour décider quand arroser.'
            : 'Aucune : la prévision suffit pour décider d’attendre.'}
        </p>
      ) : answers.probe === undefined ? (
        <>
          <p className="box-intro">Sans ce relevé, le plan ne part pas.</p>
          <ul className="asks">
            <AskForm key={cutoff} cutoff={cutoff} ask={ask} answers={answers} onAnswer={onAnswer} onShow={onShow} onAsk={onAsk} />
          </ul>
        </>
      ) : (
        <ul className="asks">
          <li className="ask is-done">
            <span className="tick" aria-hidden="true">
              <UiIcon name="check" size={14} />
            </span>
            <p>
              <b>{fr(answers.probe, 1)} %</b> relevés au {ask.sector.name.toLowerCase()}, soit {fr(swiFromReading(ask.sector, answers.probe) * 100)} %
              d’eau disponible (le modèle estimait {fr(runOf(cutoff)[ask.sector.id].obs * 100)} %). Prévision décalée d’autant, en attendant le
              recalcul par les agents.{' '}
              <button type="button" className="text-btn" onClick={() => onAnswer(undefined)}>
                Corriger
              </button>
            </p>
          </li>
        </ul>
      )}
    </section>
  )
}
