import type { DeskScore, DeskStep } from '../lib/desk'
import { pct } from '../lib/forecast'

type Tool = 'clickhouse' | 'timestral' | 'mistral' | 'large'

const STEPS: Record<string, { tool: Tool; label: string }> = {
  'clickhouse.farm': { tool: 'clickhouse', label: 'Lit la ferme : parcelles, sols, enrouleur' },
  'clickhouse.forecast': { tool: 'clickhouse', label: 'Cherche la prévision déjà stockée pour cette date' },
  'timestral.forecast': { tool: 'timestral', label: 'Prévoit la réserve du sol sur 14 jours, avec sa fourchette' },
  'timestral.anchored_forecast': { tool: 'timestral', label: 'Repart du relevé de la sonde : nouvelle prévision sur 14 jours' },
  'clickhouse.evidence': { tool: 'clickhouse', label: 'Rassemble les preuves : historique, années semblables, pluie, scores' },
  'timestral.reading_check': { tool: 'timestral', label: 'Et si la sonde lisait autre chose ? Trois prévisions de plus' },
  forecaster: { tool: 'mistral', label: 'Prévisionniste : que dit la fourchette, peut-on s’y fier ?' },
  agronomist: { tool: 'mistral', label: 'Agronome : que dit le référentiel sourcé ?' },
  planner: { tool: 'mistral', label: 'Planificateur : le tour de l’enrouleur' },
  critic: { tool: 'mistral', label: 'Critique : un relevé changerait-il la décision ?' },
  'orchestrator.decide': { tool: 'large', label: 'Orchestrateur : tranche' },
  drafter: { tool: 'mistral', label: 'Rédacteur : le message à l’exploitant' },
  'clickhouse.write': { tool: 'clickhouse', label: 'Enregistre la décision, la question ou l’ordre de travail' },
}

const VERB: Record<string, string> = { start: 'commencer', wait: 'attendre', ask: 'demander un relevé' }

const record = (value: unknown): Record<string, unknown> => (value && typeof value === 'object' && !Array.isArray(value) ? (value as Record<string, unknown>) : {})
const text = (value: unknown): string => (typeof value === 'string' ? value : '')
const num = (value: unknown): number | null => (typeof value === 'number' && Number.isFinite(value) ? value : null)

function toolName(step: DeskStep, tool: Tool): string {
  if (tool === 'clickhouse') return 'ClickHouse'
  if (tool === 'timestral') return 'Timestral'
  const model = step.model ?? ''
  if (model.includes('large')) return 'Mistral Large 4'
  if (model.includes('medium')) return 'Mistral Medium'
  if (model.includes('small')) return 'Mistral Small'
  return 'Mistral'
}

function whatIf(out: Record<string, unknown>, key: string, name: string): string {
  const one = record(out[key])
  const chance = num(one.chance) ?? num(one.probability)
  return chance === null ? '' : `${name} ${pct(chance)}, ${VERB[text(one.action)] ?? text(one.action)}`
}

function detail(step: DeskStep): string {
  const out = record(step.output)
  switch (step.name) {
    case 'clickhouse.farm':
      return num(out.plots) === null ? '' : `${out.plots} parcelles, un enrouleur de ${out.reel_ha_per_day} ha par jour`
    case 'clickhouse.forecast':
      return num(out.cells_with_forecast) === null ? '' : `${out.cells_with_forecast} mailles avec une prévision en base`
    case 'timestral.forecast':
      return text(out.forecast_run) ? `nouvelle prévision ${text(out.forecast_run)}` : ''
    case 'timestral.anchored_forecast':
      return num(out.swi) === null ? '' : `relevé ${String(out.reading_volumetric).replace('.', ',')} sur la parcelle ${text(out.plot_id)}, soit une réserve de ${String(out.swi).replace('.', ',')} ; la prévision repart de cette valeur`
    case 'clickhouse.evidence': {
      const rows = num(out.history_rows)
      const share = num(out.similar_share_within_14)
      const rain = num(out.rain_next_7_days_mm)
      return [
        rows ? `${rows.toLocaleString('fr-FR')} jours-mailles depuis ${out.history_since}` : '',
        share === null ? '' : `années semblables : ${pct(share)} sont passées sous le seuil en 14 jours`,
        rain === null ? '' : `pluie prévue : ${rain.toLocaleString('fr-FR')} mm`,
        num(out.score_rows) ? `${out.score_rows} scores de backtest` : '',
      ]
        .filter(Boolean)
        .join(' · ')
    }
    case 'timestral.reading_check': {
      const cases = [whatIf(out, 'reading_lower', 'sol plus sec de 0,05 :'), whatIf(out, 'as_modelled', 'tel que modélisé :'), whatIf(out, 'reading_higher', 'plus humide de 0,05 :')].filter(Boolean).join(' · ')
      if (!cases) return ''
      return `${cases}. ${out.could_change_action ? 'Un relevé peut changer la décision.' : 'Un relevé ne changerait rien.'}`
    }
    case 'forecaster':
      return text(out.chance_statement)
    case 'agronomist': {
      const reasons = Array.isArray(out.reasons) ? out.reasons.map(text).filter(Boolean) : []
      const keys = Array.isArray(out.cited_keys) ? out.cited_keys.map(text).filter(Boolean) : []
      return reasons.length ? `${reasons[0]}${keys.length ? ` (référentiel : ${keys.join(', ')})` : ''}` : ''
    }
    case 'planner':
      return text(out.constraint)
    case 'critic':
      return text(out.reason)
    case 'orchestrator.decide':
      return text(out.action) ? `${VERB[text(out.action)] ?? text(out.action)} : ${text(out.hinge_factor)}` : ''
    case 'drafter':
      return text(out.title)
    case 'clickhouse.write':
      return step.status === 'done' ? 'tables agent_outputs, decisions, asks, outbox' : ''
    default:
      return ''
  }
}

export function DeskSteps({ steps }: { steps: DeskStep[] }) {
  const shown = steps.filter((step) => step.name !== 'farmanach.run')
  if (shown.length === 0) return <p className="steps-wait">Connexion à ClickHouse…</p>
  return (
    <ol className="steps">
      {shown.map((step, index) => {
        const known = STEPS[step.name] ?? { tool: 'mistral' as Tool, label: step.name }
        const line = detail(step)
        return (
          <li key={`${step.name}-${index}`} className={`step ${step.status === 'running' ? 'step-running' : ''} ${step.error ? 'step-rejected' : ''}`}>
            <span className={`step-tool tool-${known.tool}`}>{toolName(step, known.tool)}</span>
            <span className="step-text">
              <b>{known.label}</b>
              {step.error ? <span className="step-detail">Sortie refusée par le contrôle ({step.error}), nouvel essai.</span> : line && <span className="step-detail">{line}</span>}
            </span>
            <span className="step-time mono">{step.status === 'running' ? '…' : step.seconds !== null ? `${step.seconds.toLocaleString('fr-FR')} s` : ''}</span>
          </li>
        )
      })}
    </ol>
  )
}

export function DeskScores({ scores, action }: { scores: Record<string, DeskScore>; action?: string }) {
  const chips: string[] = []
  if (scores.grounding) chips.push(`références vérifiées : ${pct(scores.grounding.value)}`)
  if (scores.rule_agreement) chips.push(scores.rule_agreement.value === 1 ? 'même avis que la règle seule' : 'avis différent de la règle seule')
  if (scores.hindsight_match && action !== 'ask') chips.push(scores.hindsight_match.value === 1 ? 'confirmé par la suite de la saison' : 'contredit par la suite de la saison')
  if (scores.cost_usd) chips.push(`coût des modèles : ${scores.cost_usd.value.toFixed(4).replace('.', ',')} $`)
  if (chips.length === 0) return null
  return (
    <p className="step-scores">
      <b>Scores envoyés à Langfuse</b>
      {chips.map((chip) => (
        <span key={chip} className="step-score">
          {chip}
        </span>
      ))}
    </p>
  )
}
