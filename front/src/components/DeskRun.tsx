import { useEffect, useRef, useState, type FormEvent } from 'react'
import { dayMonth } from '../data/farm'
import { answerAsk, decideOrder, fetchProgress, runDesk, type DeskAction, type DeskResult, type DeskScore, type DeskStep } from '../lib/desk'
import { pct } from '../lib/forecast'
import { DeskScores, DeskSteps } from './DeskSteps'
import './desk.css'

type Phase = 'idle' | 'running' | 'answering' | 'deciding'

const VERB: Record<DeskAction, string> = { start: 'commencer l’arrosage', wait: 'attendre', ask: 'demander un relevé' }
const TAG: Record<DeskAction, { text: string; tone: string }> = {
  start: { text: 'Commencer l’arrosage', tone: 'tag-green' },
  wait: { text: 'Attendre', tone: 'tag-gray' },
  ask: { text: 'Relevé demandé', tone: 'tag-blue' },
}

export function DeskRun({ cutoff }: { cutoff: string }) {
  const [result, setResult] = useState<DeskResult | null>(null)
  const [phase, setPhase] = useState<Phase>('idle')
  const [error, setError] = useState('')
  const [reading, setReading] = useState('')
  const [order, setOrder] = useState<'' | 'approved' | 'rejected'>('')
  const token = useRef(0)
  const card = useRef<HTMLElement>(null)
  const [steps, setSteps] = useState<DeskStep[]>([])
  const [scores, setScores] = useState<Record<string, DeskScore>>({})

  useEffect(() => {
    token.current += 1
    setResult(null)
    setPhase('idle')
    setError('')
    setReading('')
    setOrder('')
    setSteps([])
    setScores({})
  }, [cutoff])

  const track = async (next: Phase, work: () => Promise<void>) => {
    const mine = token.current
    setPhase(next)
    setError('')
    try {
      await work()
    } catch (problem) {
      if (mine === token.current) setError(problem instanceof Error ? problem.message : String(problem))
    } finally {
      if (mine === token.current) setPhase('idle')
    }
  }
  const keep = (mine: number, next: DeskResult) => {
    if (mine !== token.current) return
    setResult(next)
    setReading('')
    setOrder('')
    if (next.steps) setSteps(next.steps)
    if (next.scores) setScores(next.scores)
  }

  const watched = async (work: (progressId: string) => Promise<DeskResult>) => {
    const mine = token.current
    const progressId = crypto.randomUUID()
    card.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
    let live = true
    setSteps([])
    setScores({})
    const timer = window.setInterval(() => {
      void fetchProgress(progressId)
        .then((progress) => {
          if (live && mine === token.current) {
            setSteps(progress.steps)
            setScores(progress.scores)
          }
        })
        .catch(() => undefined)
    }, 500)
    try {
      keep(mine, await work(progressId))
    } finally {
      live = false
      window.clearInterval(timer)
    }
  }
  const run = () => void track('running', () => watched((id) => runDesk(cutoff, id)))
  const answer = (event: FormEvent) => {
    event.preventDefault()
    const value = Number(reading.trim().replace(',', '.'))
    if (!reading.trim() || Number.isNaN(value)) {
      setError('Saisissez le relevé sous forme de nombre, par exemple 0,20.')
      return
    }
    const askId = result?.ask_id
    if (askId) void track('answering', () => watched((id) => answerAsk(askId, value, id)))
  }
  const decide = (status: 'approved' | 'rejected') => {
    const mine = token.current
    const itemId = result?.outbox_id
    if (itemId)
      void track('deciding', async () => {
        await decideOrder(itemId, status)
        if (mine === token.current) setOrder(status)
      })
  }

  const busy = phase !== 'idle'
  const working = phase === 'running' || phase === 'answering'
  return (
    <section className="box desk" aria-labelledby="desk-title" ref={card}>
      <div className="desk-head">
        <div>
          <h2 id="desk-title">Avis des agents</h2>
          <p className="box-intro">
            Cinq agents Mistral lisent la prévision Timestral, la règle coût-perte et le tour de l’enrouleur ; Mistral Large 4 tranche. Chaque passage est enregistré dans ClickHouse et
            tracé dans Langfuse.
          </p>
        </div>
        <button type="button" className="btn btn-go" onClick={run} disabled={busy}>
          {result ? 'Relancer' : 'Lancer'} les agents pour le {dayMonth(cutoff)}
        </button>
      </div>

      {!working && !result && (
        <ul className="desk-tools">
          <li>
            <span className="step-tool tool-timestral">Timestral</span>
            <span>regarde devant : une fourchette pour chacun des 14 jours, recalculée quand la sonde parle</span>
          </li>
          <li>
            <span className="step-tool tool-clickhouse">ClickHouse</span>
            <span>la mémoire : 205 millions de lignes de sol depuis 1970, chaque prévision, chaque décision</span>
          </li>
          <li>
            <span className="step-tool tool-mistral">Mistral</span>
            <span>cinq rôles étroits, chacun contrôlé par le code ; Large 4 tranche : agir ou demander un relevé</span>
          </li>
          <li>
            <span className="step-tool tool-langfuse">Langfuse</span>
            <span>la preuve : chaque étape tracée, chaque passage noté, coût compris</span>
          </li>
        </ul>
      )}

      <p className="desk-status" role="status">
        {phase === 'running' && 'Les agents travaillent, environ 30 secondes…'}
        {phase === 'answering' && 'Nouvelle prévision Timestral avec le relevé, puis nouvelle décision, environ 30 secondes…'}
      </p>

      {working && <DeskSteps steps={steps} />}

      {result && !working && (
        <div className="desk-result">
          <p className="desk-line">
            <span className={`tag ${TAG[result.action].tone}`}>{TAG[result.action].text}</span>
            {result.start_date && <span>départ le {dayMonth(result.start_date)}</span>}
            {result.farm_chance !== null && result.cost_loss_ratio !== null && (
              <span className="mono">
                risque {pct(result.farm_chance)}, seuil {pct(result.cost_loss_ratio)}
              </span>
            )}
          </p>
          <p className="desk-reason">{result.reason}</p>
          {result.hinge_factor && <p className="desk-note">Ce qui décide : {result.hinge_factor}</p>}
          {(result.title || result.message) && (
            <blockquote className="desk-message">
              <b>{result.title}</b>
              <span>{result.message}</span>
            </blockquote>
          )}
          <p className="desk-note">
            Règle coût-perte seule : {VERB[result.rule_action]}. Table avec zone d’indécision : {VERB[result.table_action]}.
            {result.seconds !== null && ` Durée : ${Math.round(result.seconds)} s.`}
            {result.cost_usd !== null && ` Coût des modèles : ${result.cost_usd.toFixed(4)} $.`}{' '}
            {result.trace_url && (
              <a href={result.trace_url} target="_blank" rel="noreferrer">
                Ouvrir la trace Langfuse
              </a>
            )}
          </p>

          {result.ask_id && (
            <form onSubmit={answer} className="ask-form" noValidate>
              <label htmlFor="desk-reading">Relevé de la sonde, en fraction du volume (par exemple 0,20)</label>
              <div className="ask-row">
                <span className="ask-input">
                  <input id="desk-reading" inputMode="decimal" value={reading} onChange={(e) => setReading(e.target.value)} placeholder="0,20" disabled={busy} aria-describedby="desk-error" />
                </span>
                <button type="submit" className="btn btn-go" disabled={busy}>
                  Envoyer le relevé
                </button>
              </div>
            </form>
          )}

          {result.outbox_id && (
            <div className="desk-order">
              <button type="button" className="btn btn-go" onClick={() => decide('approved')} disabled={busy || order !== ''}>
                Valider le plan
              </button>
              <button type="button" className="btn" onClick={() => decide('rejected')} disabled={busy || order !== ''}>
                Refuser
              </button>
              <span role="status">{order === 'approved' ? 'Plan validé.' : order === 'rejected' ? 'Plan refusé.' : 'Rien ne part sans votre accord.'}</span>
            </div>
          )}
        </div>
      )}

      {!working && steps.length > 0 && (
        <details className="desk-how" open>
          <summary>Comment les agents ont décidé, étape par étape</summary>
          <DeskSteps steps={steps} />
          <DeskScores scores={scores} action={result?.action} />
          {result?.trace_url && (
            <a className="btn desk-trace" href={result.trace_url} target="_blank" rel="noreferrer">
              Voir ces étapes dans Langfuse
            </a>
          )}
        </details>
      )}

      <p className="ask-error" id="desk-error" role="alert">
        {error}
      </p>
    </section>
  )
}
