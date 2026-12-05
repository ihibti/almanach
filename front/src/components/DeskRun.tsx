import { useEffect, useRef, useState, type FormEvent } from 'react'
import { dayMonth } from '../data/farm'
import { answerAsk, decideOrder, runDesk, type DeskAction, type DeskResult } from '../lib/desk'
import { pct } from '../lib/forecast'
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

  useEffect(() => {
    token.current += 1
    setResult(null)
    setPhase('idle')
    setError('')
    setReading('')
    setOrder('')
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
  }

  const run = () => {
    const mine = token.current
    void track('running', async () => keep(mine, await runDesk(cutoff)))
  }
  const answer = (event: FormEvent) => {
    event.preventDefault()
    const value = Number(reading.trim().replace(',', '.'))
    if (!reading.trim() || Number.isNaN(value)) {
      setError('Saisissez le relevé sous forme de nombre, par exemple 0,20.')
      return
    }
    const mine = token.current
    const askId = result?.ask_id
    if (askId) void track('answering', async () => keep(mine, await answerAsk(askId, value)))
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
  return (
    <section className="box desk" aria-labelledby="desk-title">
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

      <p className="desk-status" role="status">
        {phase === 'running' && 'Les agents travaillent, environ 30 secondes…'}
        {phase === 'answering' && 'Nouvelle prévision Timestral avec le relevé, puis nouvelle décision, environ 30 secondes…'}
      </p>

      {result && (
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

      <p className="ask-error" id="desk-error" role="alert">
        {error}
      </p>
    </section>
  )
}
