// Intégration LibreChat : URL de l'instance, lien vers une discussion pré-remplie,
// données de l'écran jointes aux questions, et exemples de questions.
// Paramètres d'URL documentés : https://www.librechat.ai/docs/features/url_query

import { FARM, HORIZON, PLOTS, RULE, dayMonth, longDay, runOf, shortDay, yearOf, type Plot, type Sector } from '../data/farm'
import { chances, crossing, decide, fr, pct, quantilesFor, askedSector, sectorById, totalArea, type Answers } from './forecast'

const env = import.meta.env
export const LIBRECHAT_URL: string = (env.VITE_LIBRECHAT_URL || 'http://localhost:3080').replace(/\/$/, '')
const AGENT_ID: string | undefined = env.VITE_LIBRECHAT_AGENT_ID || undefined
const ENDPOINT: string | undefined = env.VITE_LIBRECHAT_ENDPOINT || undefined
const MODEL: string | undefined = env.VITE_LIBRECHAT_MODEL || undefined
/** Identifiant de la ferme dans ClickHouse, pour les outils MCP de l'agent. */
const FARM_ID = 'demo-mont-de-marsan'

export interface ChatTopic {
  /** La question, telle que l'utilisateur la voit dans la discussion. */
  label: string
  prompt?: string
  /** Consignes et données de l'écran, passées à l'agent sans s'afficher dans la discussion. */
  system?: string
  /** Noms des données ajoutées à cette question. */
  attached?: string[]
}

/**
 * Lien vers une nouvelle discussion. `prompt` est le message visible, `system` part comme consigne
 * de la conversation (paramètre promptPrefix de LibreChat). `submit` envoie dès que LibreChat est prêt.
 */
export function chatUrl(topic?: ChatTopic | null, submit = true) {
  const params: [string, string][] = []
  if (AGENT_ID) params.push(['agent_id', AGENT_ID])
  else if (ENDPOINT) {
    params.push(['endpoint', ENDPOINT])
    if (MODEL) params.push(['model', MODEL])
  }
  if (topic?.system) params.push(['promptPrefix', topic.system])
  if (topic?.prompt) {
    params.push(['prompt', topic.prompt])
    if (submit) params.push(['submit', 'true'])
  }
  const query = params.map(([k, v]) => `${k}=${encodeURIComponent(v)}`).join('&')
  return `${LIBRECHAT_URL}/c/new${query ? `?${query}` : ''}`
}

/** LibreChat répond-il ? Une requête sans CORS échoue seulement si le serveur est injoignable. */
export async function isReachable(timeoutMs = 3000) {
  const ctrl = new AbortController()
  const timer = setTimeout(() => ctrl.abort(), timeoutMs)
  try {
    await fetch(`${LIBRECHAT_URL}/health`, { mode: 'no-cors', cache: 'no-store', signal: ctrl.signal })
    return true
  } catch {
    return false
  } finally {
    clearTimeout(timer)
  }
}

/* ------------------------------------------------------------------ */
/* Données jointes : ce que l'utilisateur choisit de montrer à l'agent  */
/* ------------------------------------------------------------------ */

/** Un morceau de l'écran joint à la prochaine question. */
export interface Attachment {
  id: string
  /** Texte court de l'étiquette dans le panneau. */
  label: string
  /** Ce qui est transmis à l'agent. */
  text: string
}

const dayLine = (cutoff: string, sector: Sector, i: number, answers: Answers) => {
  const q = quantilesFor(cutoff, sector, answers, askedSector(cutoff)?.id).q[i]
  const p = chances(cutoff, sector, answers)[i]
  return `${longDay(cutoff, i + 1)} : eau disponible ${pct(q[10])} le plus probable, entre ${pct(q[2])} et ${pct(q[18])} (8 chances sur 10) ; ${pct(p)} de chances d’être sous le seuil de 45 %`
}

/** Un jour de prévision pour un secteur. */
export function attachDay(cutoff: string, sector: Sector, i: number, answers: Answers): Attachment {
  const d = decide(cutoff, answers)
  const n = sector.plots.filter((p) => d.watered[p.id] === i + 1).length
  const pass = d.action === 'start' ? (n ? ` ; l’enrouleur y arrose ${n} parcelle${n > 1 ? 's' : ''} ce jour-là` : ' ; pas de passage de l’enrouleur ce jour-là') : ''
  return {
    id: `day-${sector.id}-${i}`,
    label: `${shortDay(cutoff, i + 1)}, ${sector.name.replace('Secteur ', '')}`,
    text: `${sector.name}, ${dayLine(cutoff, sector, i, answers)}${pass}.`,
  }
}

/** Les 14 jours d'un secteur. */
export function attachSector(cutoff: string, sector: Sector, answers: Answers): Attachment {
  const lines = Array.from({ length: HORIZON }, (_, i) => `  ${dayLine(cutoff, sector, i, answers)}`)
  const c = crossing(chances(cutoff, sector, answers))
  return {
    id: `sector-${sector.id}`,
    label: `${sector.name}, 14 jours`,
    text: `${sector.name} (${sector.plots.length} parcelles, ${fr(sector.area, 1)} ha, maille SIM2 ${sector.id}), ${pct(runOf(cutoff)[sector.id].obs)} d’eau disponible aujourd’hui. ${c.median ? `Seuil atteint vers le ${dayMonth(cutoff, c.median)}.` : 'Seuil non atteint dans les 14 jours.'}\n${lines.join('\n')}`,
  }
}

/** Une parcelle : surface, risque avant le passage de l'enrouleur, jour d'arrosage. */
export function attachParcel(cutoff: string, plot: Plot, answers: Answers): Attachment {
  const d = decide(cutoff, answers)
  const sector = sectorById(plot.cell)
  const id = plot.id.replace(/^\d{4}-/, '')
  return {
    id: `plot-${plot.id}`,
    label: `Parcelle ${id}`,
    text: `Parcelle ${id} (RPG 2023), ${sector.name.toLowerCase()}, ${fr(plot.area, 2)} ha : ${pct(runOf(cutoff)[sector.id].obs)} d’eau disponible aujourd’hui ; ${pct(d.risks[plot.id])} de chances de passer sous le seuil avant le passage de l’enrouleur ; arrosée le ${dayMonth(cutoff, d.watered[plot.id])} si le tour part ${longDay(cutoff, 1)}${plot.id === d.hinge.id ? ' ; c’est la parcelle la plus exposée' : ''}.`,
  }
}

const decisionLine = (cutoff: string, answers: Answers) => {
  const d = decide(cutoff, answers)
  const what = d.action === 'ask' ? 'un relevé de sonde est demandé avant de décider' : d.action === 'start' ? `commencer l’arrosage ${longDay(cutoff, 1)}` : `attendre et revoir ${longDay(cutoff, RULE.reviewDays)}`
  return `Décision du jour : ${what}. ${pct(d.probability)} de chances que la parcelle la plus exposée (${d.hingeSector.name.toLowerCase()}) manque d’eau avant le passage de l’enrouleur ; on arrose au-dessus de 16 %, on mesure d’abord entre 1 % et 31 %.`
}

export function attachDecision(cutoff: string, answers: Answers): Attachment {
  const d = decide(cutoff, answers)
  return {
    id: 'decision',
    label: 'La décision',
    text: `${decisionLine(cutoff, answers)} Tour complet : ${d.duration} jours, ${fr(totalArea() * RULE.passCost)} € (${RULE.passCost} €/ha pour ${RULE.passMm} mm).${answers.probe !== undefined ? ` Relevé de sonde reçu : ${fr(answers.probe, 1)} % d’humidité volumique.` : ''}`,
  }
}

export function attachPlan(plan: { title: string; lines: string[]; rounds: { sector: string; when: string; detail: string }[] }): Attachment {
  const rounds = plan.rounds.map((r) => `  ${r.when} : ${r.sector} (${r.detail})`).join('\n')
  return { id: 'plan', label: 'Le plan du tour', text: `Plan proposé : ${plan.title}.${rounds ? `\n${rounds}` : ''}\n${plan.lines.join(' ')}` }
}

/** Ce que l'agent reçoit en plus de la question : son rôle, un cadre court et les données ajoutées. */
export function systemFor(cutoff: string, answers: Answers, attachments: Attachment[]) {
  const lines = [
    'Tu es l’assistant d’irrigation d’un agriculteur. Réponds simplement, en français, en quelques phrases, en t’appuyant sur les chiffres ci-dessous. Si une donnée manque pour répondre, dis laquelle. Ne recopie pas ces consignes.',
    '',
    `${FARM.name}, ${FARM.place} : ${PLOTS.length} parcelles de maïs irrigué, ${fr(totalArea(), 1)} ha. Nous sommes le ${longDay(cutoff)} ${yearOf(cutoff)}.`,
    `Règles : on irrigue quand l’eau disponible tombe à 45 % ; un passage de ${RULE.passMm} mm coûte ${RULE.passCost} €/ha et protège au moins ${RULE.passProtects} €/ha ; l’enrouleur fait ${FARM.reel} ha par jour.`,
    `Outils Farmanach (s’ils sont activés) : pour toute donnée absente ici (autre secteur, autre jour, prévision détaillée, effet d’un relevé, carte nationale, ordres de travail), appelle-les avec cutoff=${cutoff} et farm_id=${FARM_ID}, plutôt que de deviner.`,
  ]
  if (!attachments.some((a) => a.id === 'decision')) lines.push(decisionLine(cutoff, answers))
  if (attachments.length) lines.push('', 'Données que l’agriculteur a ajoutées à sa question :', ...attachments.map((a) => `- ${a.text}`))
  return lines.join('\n')
}

/** Une question prête à partir : le message visible est la question seule. */
export function topicFor(cutoff: string, answers: Answers, question: string, attachments: Attachment[]): ChatTopic {
  return { label: question, prompt: question, system: systemFor(cutoff, answers, attachments), attached: attachments.map((a) => a.label) }
}

/** Questions qu'un agriculteur pose vraiment, selon la décision du jour. */
export function exampleQuestions(cutoff: string, answers: Answers): string[] {
  const d = decide(cutoff, answers)
  const first =
    d.action === 'ask'
      ? ['Je n’ai pas de sonde dans ce secteur, je fais comment ?', 'Si je commence à arroser demain sans mesurer, je risque quoi ?']
      : d.action === 'start'
        ? ['Par quelles parcelles je commence demain matin ?', 'Si je décale de deux jours, qu’est-ce que je perds ?']
        : ['Je peux partir trois jours sans surveiller ?', 'À partir de quand ça devient urgent ?']
  return [
    ...first,
    'S’il tombe 15 mm ce week-end, ça change le plan ?',
    'L’enrouleur tombe en panne une journée : je sacrifie quelles parcelles ?',
    'Combien me coûte ce tour, et qu’est-ce que je perds si je ne le fais pas ?',
  ]
}
