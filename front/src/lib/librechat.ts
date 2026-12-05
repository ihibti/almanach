// Intégration LibreChat : URL de l'instance, lien vers une discussion pré-remplie,
// et questions contextuelles construites à partir des données de la parcelle.
// Paramètres d'URL documentés : https://www.librechat.ai/docs/features/url_query

import { FARM, PLOTS, RULE, SECTORS, longDay, runOf, shortDay, yearOf, type Sector } from '../data/farm'
import { chances, decide, fr, pct, quantilesFor, askedSector, totalArea, type Answers } from './forecast'

const env = import.meta.env
export const LIBRECHAT_URL: string = (env.VITE_LIBRECHAT_URL || 'http://localhost:3080').replace(/\/$/, '')
const AGENT_ID: string | undefined = env.VITE_LIBRECHAT_AGENT_ID || undefined
const ENDPOINT: string | undefined = env.VITE_LIBRECHAT_ENDPOINT || undefined
const MODEL: string | undefined = env.VITE_LIBRECHAT_MODEL || undefined

export interface ChatTopic {
  /** Ce que l'utilisateur voit dans l'en-tête du panneau. */
  label: string
  prompt?: string
}

/** Lien vers une nouvelle discussion. `submit` envoie la question dès que LibreChat est prêt. */
export function chatUrl(prompt?: string, submit = true) {
  const params: [string, string][] = []
  if (AGENT_ID) params.push(['agent_id', AGENT_ID])
  else if (ENDPOINT) {
    params.push(['endpoint', ENDPOINT])
    if (MODEL) params.push(['model', MODEL])
  }
  if (prompt) {
    params.push(['prompt', prompt])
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

/** Les données que l'écran affiche, mises en phrases pour l'agent. */
function context(cutoff: string, answers: Answers, only?: Sector) {
  const d = decide(cutoff, answers)
  const asked = askedSector(cutoff)?.id
  const lines = [
    `${FARM.name}, ${FARM.place}. Journée rejouée : ${longDay(cutoff)} ${yearOf(cutoff)}.`,
    `Maïs irrigué : ${PLOTS.length} parcelles réelles (RPG 2023), ${fr(totalArea(), 1)} ha. Décision : quand lancer le premier tour d’eau.`,
    `Seuil : irriguer quand l’eau disponible (SWI) tombe à 45 % (${RULE.triggerSource}). Un passage de 30 mm coûte 40 €/ha et protège au moins 250 €/ha : ratio 0,16, zone d’attente ±0,15.`,
    `Enrouleur fictif : ${FARM.reel} ha par jour, un tour dure ${d.duration} jours.`,
  ]
  for (const s of only ? [only] : SECTORS) {
    const q = quantilesFor(cutoff, s, answers, asked).q
    const p = chances(cutoff, s, answers)
    const days = q.map((day, i) => `${shortDay(cutoff, i + 1)} ${pct(day[10])} (${pct(day[2])} à ${pct(day[18])}, P<seuil ${pct(p[i])})`).join(' ; ')
    lines.push(`${s.name} (maille SIM2 ${s.id}, ${s.plots.length} parcelles, ${fr(s.area, 1)} ha), ${pct(runOf(cutoff)[s.id].obs)} aujourd’hui. Prévision Timestral 28M, médiane et fourchette 10–90 % : ${days}.`)
  }
  if (answers.probe !== undefined) lines.push(`Relevé de sonde reçu : ${fr(answers.probe, 1)} % d’humidité volumique.`)
  lines.push(`Décision actuelle : ${d.action === 'ask' ? 'relevé demandé' : d.action === 'start' ? `lancer le tour ${longDay(cutoff, 1)}` : `attendre, revoir ${longDay(cutoff, RULE.reviewDays)}`} ; ${pct(d.probability)} de chances que la parcelle la plus exposée (${d.hingeSector.name}) manque d’eau avant le passage de l’enrouleur.`)
  return lines.join('\n')
}

export function topicForAsk(cutoff: string, question: string, sector: Sector, answers: Answers): ChatTopic {
  return {
    label: `Relevé demandé, ${sector.name.toLowerCase()}`,
    prompt: `${context(cutoff, answers, sector)}\n\nTu me demandes : « ${question} » Explique simplement pourquoi cette mesure est nécessaire et ce que tu décideras selon la valeur.`,
  }
}

export function topicForPlan(cutoff: string, answers: Answers, plan: { title: string; lines: string[]; rounds: { sector: string; when: string; detail: string }[] }): ChatTopic {
  const rounds = plan.rounds.map((r) => `${r.when} : ${r.sector} (${r.detail})`).join(' ; ')
  return {
    label: 'Plan du tour d’eau',
    prompt: `${context(cutoff, answers)}\n\nPlan proposé : « ${plan.title} ». ${rounds} ${plan.lines.join(' ')}\n\nJustifie ce plan en t’appuyant sur la prévision, le seuil et le coût, puis dis ce qui pourrait le faire changer.`,
  }
}

export function topicForSector(cutoff: string, sector: Sector, answers: Answers): ChatTopic {
  return {
    label: `Prévision, ${sector.name.toLowerCase()}`,
    prompt: `${context(cutoff, answers, sector)}\n\nQuand faut-il irriguer ce secteur, et avec quelle certitude ?`,
  }
}

/** Questions proposées dans le panneau, selon la décision du jour. Chacune part avec les données de l'écran. */
export function suggestions(cutoff: string, answers: Answers): ChatTopic[] {
  const d = decide(cutoff, answers)
  const ctx = context(cutoff, answers)
  const first =
    d.action === 'ask'
      ? ['Pourquoi as-tu besoin d’un relevé ?', 'Que se passe-t-il si je ne mesure pas ?']
      : d.action === 'start'
        ? ['Pourquoi lancer le tour maintenant ?', 'Que coûte un report de deux jours ?']
        : ['Pourquoi attendre ?', 'Qu’est-ce qui ferait changer la décision ?']
  return [...first, 'Quelle parcelle est la plus exposée, et pourquoi ?', 'À quel point cette prévision est-elle fiable ?'].map((q) => ({
    label: q,
    prompt: `${ctx}\n\n${q} Réponds simplement, en t’appuyant sur ces chiffres.`,
  }))
}
