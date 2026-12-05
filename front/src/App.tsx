import { useCallback, useEffect, useState, type CSSProperties } from 'react'
import { Asks } from './components/Asks'
import { ChatDrawer } from './components/ChatDrawer'
import { DecisionCard } from './components/Decision'
import { DeskRun } from './components/DeskRun'
import { FarmMap } from './components/FarmMap'
import { NationalMap } from './components/NationalMap'
import { Forecast } from './components/Forecast'
import { Outbox, planText } from './components/Outbox'
import { Parcels } from './components/Parcels'
import { UiIcon } from './components/Sprite'
import { DATES, DEMO_DATES, FARM, HORIZON, PLOTS, SECTORS, dayMonth, longDay, yearOf } from './data/farm'
import { baseDecision, decide, fr, pct, totalArea, type Answers } from './lib/forecast'
import { useReducedMotion, useTicker } from './lib/hooks'
import { attachDecision, attachParcel, compose, exampleQuestions, isReachable, type Attachment, type ChatTopic } from './lib/librechat'
import { mapView, type MapView, type Status } from './lib/view'

function story(view: MapView) {
  const plots = view.sectors
  const names = (f: (v: MapView['sectors'][string]) => boolean) => SECTORS.filter((s) => f(plots[s.id])).map((s) => s.name.replace('Secteur ', ''))
  const watering = names((v) => v.watering)
  const dry = names((v) => v.water === 'dry')
  const near = names((v) => v.water === 'near')
  const parts: string[] = []
  if (watering.length) parts.push(`L’enrouleur arrose : ${watering.join(', ')}.`)
  if (dry.length) parts.push(`Sous le seuil : ${dry.join(', ')}.`)
  if (near.length) parts.push(`Proche du seuil : ${near.join(', ')}.`)
  if (!parts.length) parts.push('Tous les secteurs ont assez d’eau.')
  return parts.join(' ')
}

export default function App() {
  const reduced = useReducedMotion()
  const frame = useTicker(8, reduced)
  const [cutoff, setCutoffState] = useState(DEMO_DATES[0])
  const [day, setDay] = useState(0)
  const [sector, setSector] = useState(() => baseDecision(DEMO_DATES[0]).hingeSector.id)
  const [answers, setAnswers] = useState<Answers>({})
  const [status, setStatus] = useState<Record<string, Status>>({})
  const [chat, setChat] = useState<{ open: boolean; topic: ChatTopic | null; nonce: number }>({ open: false, topic: null, nonce: 0 })
  const openChat = (topic: ChatTopic | null) => setChat((c) => ({ open: true, topic, nonce: c.nonce + 1 }))

  // Données de l'écran que l'utilisateur a choisi de joindre à sa prochaine question.
  const [attachments, setAttachments] = useState<Attachment[]>([])
  const share = (a: Attachment) => {
    setAttachments((list) => (list.some((x) => x.id === a.id) ? list : [...list, a]))
    setChat((c) => ({ ...c, open: true }))
  }
  /** Envoie une question : les données jointes, plus celles que le lien cliqué apporte. */
  const ask = (question: string, extra: Attachment[] = []) => {
    const all = [...attachments, ...extra.filter((e) => !attachments.some((a) => a.id === e.id))]
    openChat({ label: question, prompt: compose(cutoff, answers, question, all) })
    setAttachments([])
  }
  const closeChat = useCallback(() => setChat((c) => ({ ...c, open: false })), [])

  // Changer de date rejoue une autre journée : le relevé saisi ne vaut plus.
  const setCutoff = (c: string) => {
    setCutoffState(c)
    setAnswers({})
    setAttachments([])
    setDay(0)
    setSector(baseDecision(c).hingeSector.id)
  }

  const plan = planText(cutoff, answers)
  const approved = !!plan && status[plan.id] === 'approved'
  const view = mapView(cutoff, day, answers, approved)

  const showSector = (id: string) => {
    setSector(id)
    document.getElementById('forecast')?.scrollIntoView({ behavior: reduced ? 'auto' : 'smooth', block: 'start' })
  }
  const reset = () => {
    setStatus({})
    setCutoff(DEMO_DATES[0])
    window.scrollTo({ top: 0, behavior: reduced ? 'auto' : 'smooth' })
  }

  const title = `${day === 0 ? 'Demain' : 'Prévision'}, ${longDay(cutoff, day + 1)}`
  const decision = decide(cutoff, answers)
  const dateIndex = DATES.indexOf(cutoff)
  const stepDate = (by: number) => setCutoff(DATES[Math.max(0, Math.min(DATES.length - 1, dateIndex + by))])

  // Thème : sombre par défaut, clair si l'utilisateur l'a choisi.
  const [theme, setTheme] = useState<'light' | 'dark'>(() => {
    const saved = localStorage.getItem('theme')
    return saved === 'light' ? 'light' : 'dark'
  })
  useEffect(() => {
    document.documentElement.dataset.theme = theme
  }, [theme])
  const toggleTheme = () =>
    setTheme((t) => {
      const next = t === 'dark' ? 'light' : 'dark'
      localStorage.setItem('theme', next)
      return next
    })

  const [chatWidth, setChatWidth] = useState(480)
  // « / » ouvre le panneau de l'agent, prêt à recevoir une question.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement
      if (e.key !== '/' || e.metaKey || e.ctrlKey || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName)) return
      e.preventDefault()
      setChat((c) => ({ ...c, open: true }))
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  // LibreChat répond-il ? Vérifié au chargement, puis à la demande.
  const [link, setLink] = useState<'checking' | 'up' | 'down'>('checking')
  const checkLink = useCallback(() => {
    setLink('checking')
    isReachable().then((ok) => setLink(ok ? 'up' : 'down'))
  }, [])
  useEffect(checkLink, [checkLink])

  return (
    <div className={chat.open ? 'shell chat-open' : 'shell'} style={{ '--chat-w': `${chatWidth}px` } as CSSProperties}>
      <header className="top">
        <div className="top-in">
          <div className="farm-id">
            <span className="wordmark">Farmanach</span>
            <span className="farm-text">
              <b>{FARM.name}</b>
              <span>
                {FARM.place}, {PLOTS.length} parcelles, {fr(totalArea())} ha
              </span>
            </span>
          </div>

          <a className={`top-status is-${decision.action}`} href="#decision" title="Aller à la décision">
            <i aria-hidden="true" />
            <span>{decision.action === 'ask' ? 'Relevé attendu' : decision.action === 'start' ? 'Tour à lancer' : 'On attend'}</span>
            <b className="mono">{pct(decision.probability)}</b>
          </a>

          <div className="top-right">
            <div className="replay" role="group" aria-label="Journée rejouée">
              <button type="button" className="replay-step" onClick={() => stepDate(-1)} disabled={dateIndex === 0} aria-label="Date précédente">
                <UiIcon name="left" size={14} />
              </button>
              <label className="sr-only" htmlFor="cutoff">
                Journée rejouée
              </label>
              <select id="cutoff" value={cutoff} onChange={(e) => setCutoff(e.target.value)}>
                {DATES.map((c) => (
                  <option key={c} value={c}>
                    {dayMonth(c)} {yearOf(c)}
                  </option>
                ))}
              </select>
              <button type="button" className="replay-step" onClick={() => stepDate(1)} disabled={dateIndex === DATES.length - 1} aria-label="Date suivante">
                <UiIcon name="right" size={14} />
              </button>
              <span className="replay-demo">
                {DEMO_DATES.map((c) => (
                  <button key={c} type="button" className={c === cutoff ? 'is-on' : ''} aria-pressed={c === cutoff} onClick={() => setCutoff(c)}>
                    {dayMonth(c)}
                  </button>
                ))}
              </span>
            </div>
            <button
              type="button"
              className="theme-btn"
              onClick={toggleTheme}
              aria-label={theme === 'dark' ? 'Passer en version claire' : 'Passer en version sombre'}
              title={theme === 'dark' ? 'Version claire' : 'Version sombre'}
            >
              <UiIcon name={theme === 'dark' ? 'sun' : 'moon'} size={15} />
            </button>
            <button
              type="button"
              className="btn btn-chat"
              onClick={() => (chat.open ? closeChat() : setChat((c) => ({ ...c, open: true })))}
              aria-expanded={chat.open}
              title={link === 'up' ? 'Agent connecté' : link === 'down' ? 'LibreChat ne répond pas' : 'Connexion à LibreChat…'}
            >
              <i className={`dot dot-${link}`} aria-hidden="true" />
              <span>Agent</span>
              <kbd>/</kbd>
            </button>
          </div>
        </div>
      </header>

      <main className="page">
        <div className="hero" id="decision">
          <DecisionCard cutoff={cutoff} answers={answers} onAsk={(q) => ask(q, [attachDecision(cutoff, answers)])} onShare={() => share(attachDecision(cutoff, answers))} />

          <section className="map-block" aria-labelledby="map-title">
            <div className="map-head">
              <h2 id="map-title">{title}</h2>
              <div className="stepper">
                <button type="button" className="btn btn-icon" onClick={() => setDay((x) => Math.max(0, x - 1))} disabled={day === 0} aria-label="Jour précédent">
                  <UiIcon name="left" size={16} />
                </button>
                <button type="button" className="btn btn-icon" onClick={() => setDay((x) => Math.min(HORIZON - 1, x + 1))} disabled={day === HORIZON - 1} aria-label="Jour suivant">
                  <UiIcon name="right" size={16} />
                </button>
              </div>
            </div>
            <FarmMap frame={frame} view={view} selected={sector} onSelect={setSector} reduced={reduced} />
            <p className="story" aria-live="polite">{story(view)}</p>
          </section>
        </div>

        <div className="work">
          <Asks cutoff={cutoff} answers={answers} onAnswer={(v) => setAnswers(v === undefined ? {} : { probe: v })} onShow={showSector} onAsk={ask} />
          <Outbox cutoff={cutoff} answers={answers} status={status} onStatus={(id, s) => setStatus((x) => ({ ...x, [id]: s }))} onAsk={ask} onShare={share} />
        </div>

        <DeskRun cutoff={cutoff} />

        <NationalMap cutoff={cutoff} />

        <Parcels
          cutoff={cutoff}
          answers={answers}
          approved={approved}
          selected={sector}
          onSector={setSector}
          onAsk={(q) => ask(q)}
          onShare={(id) => share(attachParcel(cutoff, PLOTS.find((p) => p.id === id)!, answers))}
        />

        <div id="forecast">
          <Forecast cutoff={cutoff} day={day} sector={sector} answers={answers} approved={approved} onDay={setDay} onSector={setSector} onAsk={ask} onShare={share} />
        </div>

        <p className="foot">
          Parcelles, sol et prévisions réels (seed du dépôt) ; enrouleur fictif. La décision affichée est celle de la règle de référence.{' '}
          <button type="button" className="text-btn" onClick={reset}>
            Tout remettre à zéro
          </button>
        </p>
      </main>

      <ChatDrawer
        open={chat.open}
        topic={chat.topic}
        nonce={chat.nonce}
        link={link}
        suggestions={exampleQuestions(cutoff, answers)}
        attachments={attachments}
        onRemove={(id) => setAttachments((list) => list.filter((a) => a.id !== id))}
        preview={(q) => compose(cutoff, answers, q, attachments)}
        onQuestion={(q) => ask(q)}
        width={chatWidth}
        onWidth={setChatWidth}
        onRetry={checkLink}
        onClose={closeChat}
        onNew={() => openChat(null)}
      />
    </div>
  )
}
