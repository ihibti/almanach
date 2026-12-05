import { useCallback, useEffect, useState, type CSSProperties } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import farmanachLogo from './assets/farmanach-logo.png'
import { Asks } from './components/Asks'
import { ChatDrawer } from './components/ChatDrawer'
import { DecisionCard } from './components/Decision'
import { DeskRun } from './components/DeskRun'
import { FarmMap } from './components/FarmMap'
import { NationalMap } from './components/NationalMap'
import { Forecast } from './components/Forecast'
import { Outbox, planText } from './components/Outbox'
import { Parcels } from './components/Parcels'
import { SectorList } from './components/SectorList'
import { UiIcon } from './components/Sprite'
import { DATES, DEMO_DATES, FARM, HORIZON, PLOTS, SECTORS, dayMonth, longDay, yearOf } from './data/farm'
import { baseDecision, decide, fr, pct, totalArea, type Answers } from './lib/forecast'
import { useReducedMotion, useTicker } from './lib/hooks'
import { panelSpring, popSpring } from './lib/motion'
import { attachDecision, attachParcel, exampleQuestions, topicFor, isReachable, type Attachment, type ChatTopic } from './lib/librechat'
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
  // Mode sélection : les cases à cocher et boutons « Ajouter » n'apparaissent que sur demande, et le chat s'ouvre.
  const [picking, setPicking] = useState(false)
  const togglePicking = () => {
    setPicking((p) => !p)
    if (!picking) setChat((c) => ({ ...c, open: true }))
  }
  const attachedIds = new Set(attachments.map((a) => a.id))
  // Ajoute la donnée à la sélection, ou la retire si elle y est déjà.
  const share = (a: Attachment) => setAttachments((list) => (list.some((x) => x.id === a.id) ? list.filter((x) => x.id !== a.id) : [...list, a]))
  /** Envoie une question : les données jointes, plus celles que le lien cliqué apporte. */
  const ask = (question: string, extra: Attachment[] = []) => {
    const all = [...attachments, ...extra.filter((e) => !attachments.some((a) => a.id === e.id))]
    openChat(topicFor(cutoff, answers, question, all))
    setAttachments([])
    setPicking(false)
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

  // En-tête : pleine largeur en haut de page, puis pilule flottante dès qu'on fait défiler.
  const [compact, setCompact] = useState(false)
  useEffect(() => {
    const onScroll = () => setCompact(window.scrollY > 24)
    onScroll()
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  const [chatWidth, setChatWidth] = useState(480)
  // Petit : fenêtre flottante en bas à droite. Grand : panneau ancré sur toute la hauteur.
  const [chatSize, setChatSize] = useState<'small' | 'large'>('small')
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
    <div className={`shell${chat.open && chatSize === 'large' ? ' chat-open' : ''}${picking ? ' is-picking' : ''}`} style={{ '--chat-w': `${chatWidth}px` } as CSSProperties}>
      <header className={compact ? 'top compact' : 'top'}>
        <div className="top-in">
          <div className="farm-id">
            <span className="wordmark"><img className="brand-logo" src={farmanachLogo} alt="Farmanach" width={150} height={50} /></span>
            <span className="farm-text">
              <b>{FARM.name}</b>
              <span>
                {FARM.place}, {PLOTS.length} parcelles, {fr(totalArea())} ha
              </span>
            </span>
          </div>

          <a className={`top-status is-${decision.action}`} href="#decision" title="Aller à la décision">
            <i aria-hidden="true" />
            <span>{decision.action === 'ask' ? 'Relevé attendu' : decision.action === 'start' ? 'Arrosage à commencer' : 'On attend'}</span>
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
          </div>
        </div>
      </header>

      <main className="page">
        <div className="hero" id="decision">
          <DecisionCard cutoff={cutoff} answers={answers} onAsk={(q) => ask(q, [attachDecision(cutoff, answers)])} onShare={() => share(attachDecision(cutoff, answers))} added={attachedIds.has('decision')} />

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
            <SectorList cutoff={cutoff} day={day} answers={answers} view={view} selected={sector} onSelect={setSector} />
          </section>
        </div>

        <div className="work">
          <Asks cutoff={cutoff} answers={answers} onAnswer={(v) => setAnswers(v === undefined ? {} : { probe: v })} onShow={showSector} onAsk={ask} />
          <Outbox cutoff={cutoff} answers={answers} status={status} onStatus={(id, s) => setStatus((x) => ({ ...x, [id]: s }))} onAsk={ask} onShare={share} attached={attachedIds} />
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
          attached={attachedIds}
        />

        <div id="forecast">
          <Forecast cutoff={cutoff} day={day} sector={sector} answers={answers} approved={approved} onDay={setDay} onSector={setSector} onAsk={ask} onShare={share} attached={attachedIds} />
        </div>

        <p className="foot">
          Parcelles, sol et prévisions réels (seed du dépôt) ; enrouleur fictif. La décision affichée est celle de la règle de référence.{' '}
          <button type="button" className="text-btn" onClick={reset}>
            Tout remettre à zéro
          </button>
        </p>
      </main>

      <AnimatePresence>
        {attachments.length > 0 && !chat.open && (
          <motion.div
            key="pick-bar"
            className="pick-bar"
            role="region"
            aria-label="Données sélectionnées pour l’agent"
            initial={{ opacity: 0, y: 24, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 24, scale: 0.98, transition: { duration: 0.16 } }}
            transition={panelSpring}
          >
            <p>
              <AnimatePresence mode="popLayout" initial={false}>
                <motion.b key={attachments.length} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }} transition={popSpring}>
                  {attachments.length} donnée{attachments.length > 1 ? 's' : ''} sélectionnée{attachments.length > 1 ? 's' : ''}
                </motion.b>
              </AnimatePresence>
              <span>{attachments.map((a) => a.label).join(', ')}</span>
            </p>
            <motion.button type="button" className="btn btn-go" onClick={() => setChat((c) => ({ ...c, open: true }))} whileTap={{ scale: 0.96 }}>
              <UiIcon name="chat" size={14} />
              Poser ma question à l’agent
            </motion.button>
            <motion.button type="button" className="btn" onClick={() => setAttachments([])} whileTap={{ scale: 0.96 }}>
              Tout désélectionner
            </motion.button>
          </motion.div>
        )}
      </AnimatePresence>

      <AnimatePresence>
        {!chat.open && (
          <motion.button
            key="launcher"
            type="button"
            className="launcher"
            onClick={() => setChat((c) => ({ ...c, open: true }))}
            title={link === 'up' ? 'Ouvrir le chat avec l’agent' : link === 'down' ? 'LibreChat ne répond pas' : 'Connexion à LibreChat…'}
            style={{ originX: 1, originY: 1 }}
            initial={{ opacity: 0, scale: 0.6, y: 12 }}
            animate={{ opacity: 1, scale: 1, y: 0, transition: { ...popSpring, delay: 0.08 } }}
            exit={{ opacity: 0, scale: 0.6, y: 8, transition: { duration: 0.12 } }}
            whileHover={{ y: -2 }}
            whileTap={{ scale: 0.95 }}
          >
            <i className={`dot dot-${link}`} aria-hidden="true" />
            <UiIcon name="chat" size={18} />
            <span>Demander à l’agent</span>
            <kbd>/</kbd>
          </motion.button>
        )}
      </AnimatePresence>

      <ChatDrawer
        open={chat.open}
        topic={chat.topic}
        nonce={chat.nonce}
        link={link}
        suggestions={exampleQuestions(cutoff, answers)}
        attachments={attachments}
        picking={picking}
        onPick={togglePicking}
        onRemove={(id) => setAttachments((list) => list.filter((a) => a.id !== id))}
        onQuestion={(q) => ask(q)}
        width={chatWidth}
        size={chatSize}
        onSize={setChatSize}
        onWidth={setChatWidth}
        onRetry={checkLink}
        onClose={closeChat}
      />
    </div>
  )
}
