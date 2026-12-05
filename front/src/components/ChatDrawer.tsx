import { useEffect, useRef, useState, type FormEvent, type PointerEvent } from 'react'
import { flushSync } from 'react-dom'
import { AnimatePresence, animate, motion, useDragControls, useMotionValue, useReducedMotion, type TargetAndTransition } from 'motion/react'
import { LIBRECHAT_URL, chatUrl, type Attachment, type ChatTopic } from '../lib/librechat'
import { useMediaQuery } from '../lib/hooks'
import { collapse, panelSpring, popSpring, rise, stagger } from '../lib/motion'
import { UiIcon } from './Sprite'

interface Props {
  open: boolean
  topic: ChatTopic | null
  /** Change à chaque nouvelle demande : recharge LibreChat sur une nouvelle discussion. */
  nonce: number
  link: 'checking' | 'up' | 'down'
  suggestions: string[]
  attachments: Attachment[]
  /** Mode sélection : la page montre les cases à cocher. */
  picking: boolean
  onPick: () => void
  onRemove: (id: string) => void
  width: number
  size: 'small' | 'large'
  onSize: (s: 'small' | 'large') => void
  onWidth: (w: number) => void
  /** Question tapée par l'utilisateur : elle part avec les données de l'écran. */
  onQuestion: (q: string) => void
  onRetry: () => void
  onClose: () => void
}

const ENV_SNIPPET = `cd front/librechat
docker compose up -d`

const LINK_TEXT = { checking: 'Connexion…', up: 'Connecté', down: 'Ne répond pas' }
const MIN_W = 380
const MAX_W = 960
const plural = (n: number, word: string) => `${n} ${word}${n > 1 ? 's' : ''}`

export function ChatDrawer({ open, topic, nonce, link, suggestions, attachments, picking, onPick, onRemove, width, size, onSize, onWidth, onQuestion, onRetry, onClose }: Props) {
  const reduced = useReducedMotion() ?? false
  const mobile = useMediaQuery('(max-width: 760px)')
  const large = size === 'large'
  // La discussion ne démarre qu'à la première question.
  const started = nonce > 0
  const down = link === 'down'

  const [loaded, setLoaded] = useState(false)
  const [question, setQuestion] = useState('')
  const [resizing, setResizing] = useState(false)
  const [moving, setMoving] = useState(false)
  // Discussion en cours : le champ du haut (nouvelle discussion) reste replié tant qu'on ne le demande pas.
  const [composing, setComposing] = useState(false)
  const [copied, setCopied] = useState(false)
  const composer = !down && (!started || composing || picking || attachments.length > 0)

  const inputRef = useRef<HTMLInputElement>(null)
  const frameRef = useRef<HTMLIFrameElement>(null)
  const panel = useRef<HTMLElement>(null)
  const opener = useRef<Element | null>(null)

  useEffect(() => {
    setLoaded(false)
    setComposing(false)
  }, [nonce])

  // Pour une discussion déjà ouverte : LibreChat ne reçoit rien de l'extérieur, on passe par le presse-papiers.
  useEffect(() => {
    if (!copied) return
    const t = setTimeout(() => setCopied(false), 2000)
    return () => clearTimeout(t)
  }, [copied])
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(attachments.map((a) => `- ${a.text}`).join('\n'))
      setCopied(true)
    } catch {
      setCopied(false)
    }
  }

  // Focus : sur le champ de question à l'ouverture (ou sur LibreChat si une discussion est ouverte), retour à l'élément d'origine à la fermeture.
  useEffect(() => {
    if (open) {
      opener.current = document.activeElement
      if (composer) inputRef.current?.focus()
      else frameRef.current?.focus()
    } else if (opener.current instanceof HTMLElement) {
      opener.current.focus()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open])
  useEffect(() => {
    if (composing) inputRef.current?.focus()
  }, [composing])

  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return
      if (composing && !picking && !attachments.length) setComposing(false)
      else onClose()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, onClose, composing, picking, attachments.length])

  const submit = (e: FormEvent) => {
    e.preventDefault()
    const q = question.trim()
    if (!q || down) return
    onQuestion(q)
    setQuestion('')
  }

  // Poignée : on tire le bord gauche pour élargir ou réduire le panneau.
  const resize = (e: PointerEvent<HTMLDivElement>) => {
    if (!resizing) return
    onWidth(Math.max(MIN_W, Math.min(Math.min(MAX_W, window.innerWidth - 80), window.innerWidth - e.clientX)))
  }

  /* -------------------------------------------------------------- */
  /* Position : la petite fenêtre se déplace par son en-tête, le grand */
  /* panneau glisse depuis la droite. x et y appartiennent à Motion.  */
  /* -------------------------------------------------------------- */
  const x = useMotionValue(0)
  const y = useMotionValue(0)
  const drag = useDragControls()
  const spring = reduced ? { duration: 0 } : panelSpring
  const home = () => {
    animate(x, 0, spring)
    animate(y, 0, spring)
  }
  useEffect(() => {
    if (!large) return
    const w = panel.current?.offsetWidth ?? width
    animate(x, open ? 0 : w + 48, spring)
    animate(y, 0, spring)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [large, open])
  // Si la fenêtre du navigateur change de taille, la petite fenêtre revient à sa place d'origine.
  const state = useRef({ large, open })
  state.current = { large, open }
  useEffect(() => {
    const reset = () => {
      if (state.current.large && !state.current.open) return
      x.jump(0)
      y.jump(0)
    }
    window.addEventListener('resize', reset)
    return () => window.removeEventListener('resize', reset)
  }, [x, y])
  // Limites mesurées à chaque prise : la fenêtre reste entière dans l'écran, à 8 px des bords.
  // (Pas de limites par ref : Motion repositionnerait la fenêtre à chaque changement de géométrie.)
  const [limits, setLimits] = useState({ left: 0, right: 0, top: 0, bottom: 0 })
  const startMove = (e: PointerEvent<HTMLElement>) => {
    if (large || e.button !== 0 || (e.target as HTMLElement).closest('button, a') || !panel.current) return
    if (!mobile) {
      const r = panel.current.getBoundingClientRect()
      const left = r.left - x.get()
      const top = r.top - y.get()
      const m = 8
      flushSync(() => setLimits({ left: m - left, right: window.innerWidth - m - (left + r.width), top: m - top, bottom: window.innerHeight - m - (top + r.height) }))
    }
    drag.start(e)
  }

  // Petite fenêtre : elle naît du bouton en bas à droite. Grand panneau : il glisse (x, plus haut) et s'efface.
  const shown: TargetAndTransition = {
    opacity: 1,
    scale: 1,
    visibility: 'visible',
    transition: { opacity: { duration: 0.18 }, scale: reduced ? { duration: 0 } : panelSpring },
  }
  const hidden: TargetAndTransition = large
    ? { opacity: 0, scale: 1, transitionEnd: { visibility: 'hidden' }, transition: { opacity: { duration: 0.32, ease: 'easeIn' } } }
    : { opacity: 0, scale: 0.92, transitionEnd: { visibility: 'hidden' }, transition: { opacity: { duration: 0.16 }, scale: { duration: reduced ? 0 : 0.2, ease: [0.4, 0, 1, 1] } } }

  return (
    <motion.aside
      ref={panel}
      className={`chat is-${size} ${open ? 'is-open' : ''} ${resizing || moving ? 'is-dragging' : ''}`}
      style={{ x, y, originX: mobile ? 0.5 : 1, originY: 1 }}
      initial={false}
      animate={open ? shown : hidden}
      drag={large ? false : mobile ? 'y' : true}
      dragControls={drag}
      dragListener={false}
      dragMomentum={false}
      dragElastic={mobile ? { top: 0, bottom: 0.5 } : 0.1}
      dragConstraints={mobile ? { top: 0, bottom: 0 } : limits}
      onDragStart={() => setMoving(true)}
      onDragEnd={(_, info) => {
        setMoving(false)
        // Sur téléphone, tirer la feuille vers le bas la ferme.
        if (mobile && (info.offset.y > 110 || info.velocity.y > 650)) onClose()
      }}
      aria-label="Agent"
      aria-hidden={!open}
      inert={!open}
    >
      <div
        className="chat-grip"
        role="separator"
        aria-orientation="vertical"
        aria-label="Largeur du panneau"
        tabIndex={0}
        onPointerDown={(e) => {
          e.currentTarget.setPointerCapture(e.pointerId)
          setResizing(true)
        }}
        onPointerMove={resize}
        onPointerUp={() => setResizing(false)}
        onKeyDown={(e) => {
          if (e.key === 'ArrowLeft') onWidth(Math.min(MAX_W, width + 40))
          if (e.key === 'ArrowRight') onWidth(Math.max(MIN_W, width - 40))
        }}
      />

      <header
        className="chat-head"
        title={large || mobile ? undefined : 'Glisser pour déplacer'}
        onPointerDown={startMove}
        onDoubleClick={(e) => !(e.target as HTMLElement).closest('button, a') && home()}
      >
        {mobile && !large && <span className="chat-handle" aria-hidden="true" />}
        <div className="chat-title">
          <h2>Agent</h2>
          <Status link={link} />
        </div>
        <div className="chat-actions">
          <AnimatePresence initial={false}>
            {started && !down && (
              <motion.a
                key="external"
                className="chat-btn"
                href={chatUrl(topic, false)}
                target="_blank"
                rel="noopener noreferrer"
                title="Ouvrir dans un onglet"
                aria-label="Ouvrir dans un onglet"
                initial={{ opacity: 0, scale: 0.6 }}
                animate={{ opacity: 1, scale: 1 }}
                exit={{ opacity: 0, scale: 0.6 }}
                transition={popSpring}
              >
                <UiIcon name="external" size={14} />
              </motion.a>
            )}
          </AnimatePresence>
          <motion.button
            type="button"
            className="chat-btn"
            onClick={() => onSize(large ? 'small' : 'large')}
            title={large ? 'Réduire en petite fenêtre' : 'Agrandir sur toute la hauteur'}
            aria-label={large ? 'Réduire le chat en petite fenêtre' : 'Agrandir le chat sur toute la hauteur'}
            whileTap={{ scale: 0.88 }}
          >
            <AnimatePresence mode="wait" initial={false}>
              <motion.span
                key={size}
                className="chat-btn-icon"
                initial={{ opacity: 0, scale: 0.4, rotate: -90 }}
                animate={{ opacity: 1, scale: 1, rotate: 0 }}
                exit={{ opacity: 0, scale: 0.4, rotate: 90 }}
                transition={{ duration: 0.14 }}
              >
                <UiIcon name={large ? 'collapse' : 'expand'} size={14} />
              </motion.span>
            </AnimatePresence>
          </motion.button>
          <motion.button type="button" className="chat-btn" onClick={onClose} title="Réduire (Échap)" aria-label="Réduire le chat" whileTap={{ scale: 0.88 }}>
            <UiIcon name="cross" size={12} />
          </motion.button>
        </div>
      </header>

      {/* Poser une question : en haut du panneau, les données ajoutées partent avec elle */}
      <AnimatePresence initial={false}>
        {composer && (
          <motion.div key="ask" className="chat-ask" variants={collapse} initial="hidden" animate="shown" exit="hidden">
            <div className="chat-ask-in">
              {started && (
                <div className="chat-ask-note">
                  <p>
                    <b>Nouvelle discussion</b>
                    <span>Pour continuer celle en cours, écrivez en bas.</span>
                  </p>
                  {!picking && !attachments.length && (
                    <button type="button" className="chat-btn" onClick={() => setComposing(false)} aria-label="Replier" title="Replier (Échap)">
                      <UiIcon name="cross" size={10} />
                    </button>
                  )}
                </div>
              )}
              <form onSubmit={submit} className={question.trim() ? 'has-text' : undefined}>
                <label className="sr-only" htmlFor="chat-q">
                  Votre question à l’agent
                </label>
                <input
                  id="chat-q"
                  ref={inputRef}
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  placeholder={attachments.length ? 'Votre question sur ces données' : 'Posez une question sur cette journée'}
                  autoComplete="off"
                />
                <motion.button type="submit" className="btn btn-go" disabled={!question.trim()} aria-label="Envoyer la question" whileTap={{ scale: 0.9 }}>
                  <UiIcon name="send" size={14} />
                </motion.button>
              </form>

              <div className="chat-ask-tools">
                <button type="button" className={`pick-toggle${picking ? ' is-on' : ''}`} onClick={onPick} aria-pressed={picking}>
                  <AnimatePresence mode="wait" initial={false}>
                    <motion.span key={picking ? 'on' : 'off'} className="chat-btn-icon" initial={{ opacity: 0, scale: 0.5 }} animate={{ opacity: 1, scale: 1 }} exit={{ opacity: 0, scale: 0.5 }} transition={{ duration: 0.12 }}>
                      <UiIcon name={picking ? 'check' : 'attach'} size={12} />
                    </motion.span>
                  </AnimatePresence>
                  {picking ? 'Terminer la sélection' : 'Partager des données de la page'}
                </button>
              </div>

              <AnimatePresence initial={false}>
                {picking && attachments.length === 0 && (
                  <motion.p key="hint" className="pick-hint" variants={collapse} initial="hidden" animate="shown" exit="hidden">
                    <span>Dans la page, cochez des parcelles ou des jours, ou cliquez « Ajouter » sur la décision ou le plan.</span>
                  </motion.p>
                )}
              </AnimatePresence>

              <AnimatePresence initial={false}>
                {attachments.length > 0 && (
                  <motion.div key="attach" className="chat-attach-wrap" variants={collapse} initial="hidden" animate="shown" exit="hidden">
                    <div className="chat-attach">
                      <p>
                        <b>{plural(attachments.length, 'donnée')} avec votre question</b>
                        <button type="button" className="chat-copy" onClick={copy} title="Pour les coller dans la discussion en cours">
                          <AnimatePresence mode="wait" initial={false}>
                            <motion.span key={copied ? 'ok' : 'copy'} className="chat-btn-icon" initial={{ opacity: 0, y: 4 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -4 }} transition={{ duration: 0.12 }}>
                              <UiIcon name={copied ? 'check' : 'copy'} size={12} />
                            </motion.span>
                          </AnimatePresence>
                          {copied ? 'Copié' : 'Copier'}
                        </button>
                      </p>
                      <ul>
                        <AnimatePresence mode="popLayout" initial={false}>
                          {attachments.map((a) => (
                            <motion.li
                              key={a.id}
                              title={a.text}
                              layout
                              initial={{ opacity: 0, scale: 0.7 }}
                              animate={{ opacity: 1, scale: 1 }}
                              exit={{ opacity: 0, scale: 0.7, transition: { duration: 0.12 } }}
                              transition={popSpring}
                            >
                              <UiIcon name="attach" size={12} />
                              <span>{a.label}</span>
                              <button type="button" onClick={() => onRemove(a.id)} aria-label={`Retirer ${a.label}`}>
                                <UiIcon name="cross" size={10} />
                              </button>
                            </motion.li>
                          ))}
                        </AnimatePresence>
                      </ul>
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>

              {started && (
                <div className="chat-chips" aria-label="Exemples de questions">
                  {suggestions.map((q) => (
                    <motion.button key={q} type="button" onClick={() => onQuestion(q)} whileTap={{ scale: 0.96 }}>
                      {q}
                    </motion.button>
                  ))}
                </div>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* La discussion en cours : son sujet, puis LibreChat */}
      {started && !down && (
        <div className="chat-thread">
          <AnimatePresence mode="wait" initial={false}>
            <motion.p key={nonce} initial={{ opacity: 0, y: -6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: 6 }} transition={{ duration: 0.18 }}>
              <span>{topic ? topic.label : 'Discussion vide'}</span>
              {topic?.attached && topic.attached.length > 0 && <small>avec {topic.attached.join(', ')}</small>}
            </motion.p>
          </AnimatePresence>
          <AnimatePresence initial={false}>
            {!composer && (
              <motion.button
                key="new"
                type="button"
                className="chat-new"
                onClick={() => setComposing(true)}
                initial={{ opacity: 0, scale: 0.85 }}
                animate={{ opacity: 1, scale: 1 }}
                exit={{ opacity: 0, scale: 0.85 }}
                transition={popSpring}
                whileTap={{ scale: 0.94 }}
              >
                <UiIcon name="plus" size={12} />
                Nouvelle question
              </motion.button>
            )}
          </AnimatePresence>
        </div>
      )}

      <div className="chat-body">
        <AnimatePresence mode="wait" initial={false}>
          {down ? (
            <motion.div key="off" className="chat-off" variants={stagger} initial="hidden" animate="shown" exit={{ opacity: 0, transition: { duration: 0.12 } }}>
              <motion.span variants={rise} className="chat-off-icon" aria-hidden="true">
                <UiIcon name="warn" size={16} />
              </motion.span>
              <motion.h3 variants={rise}>LibreChat ne répond pas</motion.h3>
              <motion.p variants={rise}>
                Adresse essayée : <code>{LIBRECHAT_URL}</code>. Pour le lancer sur cette machine :
              </motion.p>
              <motion.pre variants={rise}>{ENV_SNIPPET}</motion.pre>
              <motion.p variants={rise}>
                Autre adresse : <code>VITE_LIBRECHAT_URL</code> dans <code>front/.env</code>. Le détail est dans <code>front/librechat/README.md</code>.
              </motion.p>
              <motion.button variants={rise} type="button" className="btn btn-go" onClick={onRetry} whileTap={{ scale: 0.96 }}>
                Réessayer
              </motion.button>
            </motion.div>
          ) : !started ? (
            <motion.div key="intro" className="chat-intro" variants={stagger} initial="hidden" animate="shown" exit={{ opacity: 0, transition: { duration: 0.12 } }}>
              <motion.h3 variants={rise}>L’agent voit la même journée que vous</motion.h3>
              <motion.p variants={rise} className="chat-intro-sub">
                Il connaît la ferme, les règles d’arrosage et la décision du jour. Pour qu’il voie aussi des parcelles ou des jours précis, partagez-les.
              </motion.p>
              <motion.p variants={rise} className="chat-label">
                Questions fréquentes
              </motion.p>
              <motion.ul className="chat-suggest" variants={stagger}>
                {suggestions.map((q) => (
                  <motion.li key={q} variants={rise}>
                    <motion.button type="button" onClick={() => onQuestion(q)} whileTap={{ scale: 0.98 }}>
                      <span>{q}</span>
                      <UiIcon name="send" size={14} />
                    </motion.button>
                  </motion.li>
                ))}
              </motion.ul>
              <motion.ul variants={rise} className="chat-tips">
                <li>
                  <UiIcon name="attach" size={14} />
                  <span>
                    <b>Partager des données</b> : cochez des parcelles ou des jours dans la page, ou « Ajouter » sur la décision et le plan.
                  </span>
                </li>
                <li>
                  <UiIcon name="chat" size={14} />
                  <span>
                    <b>Une question, une discussion.</b> Pour continuer, écrivez en bas du chat.
                  </span>
                </li>
                <li className="chat-keys">
                  <kbd>/</kbd> ouvre le chat, <kbd>Échap</kbd> le ferme.
                </li>
              </motion.ul>
            </motion.div>
          ) : (
            <motion.div key="frame" className="chat-frame-wrap" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.15 }}>
              {link === 'up' && (
                <iframe
                  key={nonce}
                  ref={frameRef}
                  title="LibreChat"
                  src={chatUrl(topic)}
                  className={`chat-frame${loaded ? ' is-loaded' : ''}`}
                  onLoad={() => setLoaded(true)}
                  allow="clipboard-write; microphone"
                />
              )}
              <AnimatePresence>
                {(!loaded || link !== 'up') && (
                  <motion.div key="wait" className="chat-wait" role="status" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0, transition: { duration: 0.25 } }}>
                    <span className="chat-dots" aria-hidden="true">
                      {[0, 1, 2].map((i) => (
                        <motion.i key={i} animate={reduced ? undefined : { y: [0, -4, 0], opacity: [0.35, 1, 0.35] }} transition={{ repeat: Infinity, duration: 0.9, delay: i * 0.15, ease: 'easeInOut' }} />
                      ))}
                    </span>
                    Ouverture de la discussion…
                  </motion.div>
                )}
              </AnimatePresence>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </motion.aside>
  )
}

function Status({ link }: { link: Props['link'] }) {
  return (
    <p className="chat-status">
      <motion.i
        className={`dot dot-${link}`}
        aria-hidden="true"
        animate={link === 'checking' ? { opacity: [1, 0.3, 1] } : { opacity: 1 }}
        transition={link === 'checking' ? { repeat: Infinity, duration: 1.1 } : { duration: 0.2 }}
      />
      <AnimatePresence mode="wait" initial={false}>
        <motion.span key={link} initial={{ opacity: 0, y: 3 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -3 }} transition={{ duration: 0.14 }}>
          {LINK_TEXT[link]}
        </motion.span>
      </AnimatePresence>
    </p>
  )
}
