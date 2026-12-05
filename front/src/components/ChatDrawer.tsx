import { useEffect, useRef, useState, type CSSProperties, type FormEvent, type PointerEvent } from 'react'
import { LIBRECHAT_URL, chatUrl, type Attachment, type ChatTopic } from '../lib/librechat'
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
  onNew: () => void
}

const ENV_SNIPPET = `cd front/librechat
docker compose up -d`

const LINK_TEXT = { checking: 'Connexion…', up: 'Connecté', down: 'Ne répond pas' }
const MIN_W = 380
const MAX_W = 960

export function ChatDrawer({ open, topic, nonce, link, suggestions, attachments, picking, onPick, onRemove, width, size, onSize, onWidth, onQuestion, onRetry, onClose, onNew }: Props) {
  const [loaded, setLoaded] = useState(false)
  const [question, setQuestion] = useState('')
  const [dragging, setDragging] = useState(false)
  const [copied, setCopied] = useState(false)
  // Pour une discussion déjà ouverte : LibreChat ne reçoit rien de l'extérieur, on passe par le presse-papiers.
  const copy = async () => {
    const text = attachments.map((a) => `- ${a.text}`).join('\n')
    try {
      await navigator.clipboard.writeText(text)
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    } catch {
      setCopied(false)
    }
  }
  const inputRef = useRef<HTMLInputElement>(null)
  const opener = useRef<Element | null>(null)
  // La discussion ne démarre qu'à la première question.
  const started = nonce > 0
  const down = link === 'down'

  useEffect(() => {
    setLoaded(false)
  }, [nonce])

  // Focus : sur le champ de question à l'ouverture, retour à l'élément d'origine à la fermeture.
  useEffect(() => {
    if (open) {
      opener.current = document.activeElement
      inputRef.current?.focus()
    } else if (opener.current instanceof HTMLElement) {
      opener.current.focus()
    }
  }, [open])

  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, onClose])

  const submit = (e: FormEvent) => {
    e.preventDefault()
    const q = question.trim()
    if (!q || down) return
    onQuestion(q)
    setQuestion('')
  }

  // Poignée : on tire le bord gauche pour élargir ou réduire le panneau.
  const drag = (e: PointerEvent<HTMLDivElement>) => {
    if (!dragging) return
    onWidth(Math.max(MIN_W, Math.min(Math.min(MAX_W, window.innerWidth - 80), window.innerWidth - e.clientX)))
  }
  const large = size === 'large'

  // Petite fenêtre : on la déplace en la tirant par son en-tête. Elle reste toujours entière dans l'écran.
  const panel = useRef<HTMLElement>(null)
  const [offset, setOffset] = useState({ x: 0, y: 0 })
  const [moving, setMoving] = useState(false)
  const grab = useRef<{ px: number; py: number; x: number; y: number; minX: number; maxX: number; minY: number; maxY: number } | null>(null)
  const startMove = (e: PointerEvent<HTMLElement>) => {
    if (large || e.button !== 0 || (e.target as HTMLElement).closest('button, a') || !panel.current) return
    if (window.matchMedia('(max-width: 760px)').matches) return
    const r = panel.current.getBoundingClientRect()
    const m = 8
    grab.current = {
      px: e.clientX,
      py: e.clientY,
      x: offset.x,
      y: offset.y,
      minX: offset.x - (r.left - m),
      maxX: offset.x + (window.innerWidth - m - r.right),
      minY: offset.y - (r.top - m),
      maxY: offset.y + (window.innerHeight - m - r.bottom),
    }
    e.currentTarget.setPointerCapture(e.pointerId)
    setMoving(true)
  }
  const move = (e: PointerEvent<HTMLElement>) => {
    const g = grab.current
    if (!g) return
    setOffset({
      x: Math.max(g.minX, Math.min(g.maxX, g.x + e.clientX - g.px)),
      y: Math.max(g.minY, Math.min(g.maxY, g.y + e.clientY - g.py)),
    })
  }
  const endMove = () => {
    grab.current = null
    setMoving(false)
  }
  // Si la fenêtre du navigateur change de taille, le chat revient à sa place d'origine.
  useEffect(() => {
    const reset = () => setOffset({ x: 0, y: 0 })
    window.addEventListener('resize', reset)
    return () => window.removeEventListener('resize', reset)
  }, [])

  return (
    <aside
      ref={panel}
      className={`chat is-${size} ${open ? 'is-open' : ''} ${dragging || moving ? 'is-dragging' : ''}`}
      style={large ? undefined : ({ '--dx': `${offset.x}px`, '--dy': `${offset.y}px` } as CSSProperties)}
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
          setDragging(true)
        }}
        onPointerMove={drag}
        onPointerUp={() => setDragging(false)}
        onKeyDown={(e) => {
          if (e.key === 'ArrowLeft') onWidth(Math.min(MAX_W, width + 40))
          if (e.key === 'ArrowRight') onWidth(Math.max(MIN_W, width - 40))
        }}
      />

      <header
        className="chat-head"
        title={large ? undefined : 'Glisser pour déplacer'}
        onPointerDown={startMove}
        onPointerMove={move}
        onPointerUp={endMove}
        onPointerCancel={endMove}
        onDoubleClick={(e) => !(e.target as HTMLElement).closest('button, a') && setOffset({ x: 0, y: 0 })}
      >
        <div className="chat-title">
          <h2>Agent</h2>
          <p>
            <i className={`dot dot-${link}`} aria-hidden="true" />
            {LINK_TEXT[link]}
          </p>
        </div>
        <div className="chat-actions">
          {started && !down && (
            <>
              <button type="button" className="chat-btn" onClick={onNew} title="Nouvelle discussion, sans contexte" aria-label="Nouvelle discussion">
                <UiIcon name="plus" size={14} />
              </button>
              <a className="chat-btn" href={chatUrl(topic, false)} target="_blank" rel="noopener noreferrer" title="Ouvrir dans un onglet" aria-label="Ouvrir dans un onglet">
                <UiIcon name="external" size={14} />
              </a>
            </>
          )}
          <button
            type="button"
            className="chat-btn"
            onClick={() => onSize(large ? 'small' : 'large')}
            title={large ? 'Réduire en petite fenêtre' : 'Agrandir sur toute la hauteur'}
            aria-label={large ? 'Réduire le chat en petite fenêtre' : 'Agrandir le chat sur toute la hauteur'}
          >
            <UiIcon name="expand" size={14} />
          </button>
          <button type="button" className="chat-btn" onClick={onClose} title="Réduire (Échap)" aria-label="Réduire le chat">
            <UiIcon name="cross" size={12} />
          </button>
        </div>
      </header>

      {/* Poser une question : toujours au même endroit, les chiffres de l'écran sont joints */}
      <div className="chat-ask">
        <form onSubmit={submit}>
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
            disabled={down}
          />
          <button type="submit" className="btn btn-go" disabled={down || !question.trim()} aria-label="Envoyer la question">
            <UiIcon name="send" size={14} />
          </button>
        </form>
        <button type="button" className={`pick-toggle${picking ? ' is-on' : ''}`} onClick={onPick} aria-pressed={picking}>
          <UiIcon name={picking ? 'check' : 'attach'} size={12} />
          {picking ? 'Terminer la sélection' : 'Partager des données de la page'}
        </button>
        {picking && attachments.length === 0 && (
          <p className="pick-hint">Dans la page, cochez des parcelles ou des jours, ou cliquez « Ajouter » sur la décision ou le plan.</p>
        )}
        {attachments.length > 0 && (
          <div className="chat-attach">
            <p>
              <b>Sélection envoyée avec votre question</b>
              <button type="button" className="text-btn" onClick={copy} title="Pour les coller dans la discussion en cours">
                {copied ? 'Copié' : 'Copier'}
              </button>
            </p>
            <ul>
              {attachments.map((a) => (
                <li key={a.id} title={a.text}>
                  <UiIcon name="attach" size={12} />
                  <span>{a.label}</span>
                  <button type="button" onClick={() => onRemove(a.id)} aria-label={`Retirer ${a.label}`}>
                    <UiIcon name="cross" size={10} />
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}
        <div className="chat-chips" aria-label="Exemples de questions">
          {suggestions.map((q) => (
            <button key={q} type="button" onClick={() => onQuestion(q)} disabled={down}>
              {q}
            </button>
          ))}
        </div>
      </div>

      {down ? (
        <div className="chat-body">
          <div className="chat-off">
            <h3>LibreChat ne répond pas</h3>
            <p>
              Adresse essayée : <code>{LIBRECHAT_URL}</code>. Pour le lancer sur cette machine :
            </p>
            <pre>{ENV_SNIPPET}</pre>
            <p>
              Autre adresse : <code>VITE_LIBRECHAT_URL</code> dans <code>front/.env</code>. Le détail est dans <code>front/librechat/README.md</code>.
            </p>
            <button type="button" className="btn btn-go" onClick={onRetry}>
              Réessayer
            </button>
          </div>
        </div>
      ) : !started ? (
        <div className="chat-body">
          <div className="chat-start">
            <h3>L’agent voit la même journée que vous</h3>
            <ul>
              <li>
                <b>Tapez une question</b> ci-dessus, ou choisissez-en une prête.
              </li>
              <li>
                <b>Partagez des données de la page</b> : le lien ci-dessus fait apparaître des cases à cocher sur les parcelles et les jours, et un
                bouton « Ajouter » sur la décision et le plan. Vous pouvez en choisir plusieurs. L’agent les reçoit avec votre question ; la discussion n’affiche que la question.
              </li>
              <li>
                <b>Dans la page</b>, les liens « Demander à l’agent » posent directement une question sur le sujet concerné.
              </li>
              <li>
                <b>Chaque question ouvre une nouvelle discussion.</b> Pour ajouter des données à une discussion en cours, ajoutez-les puis
                cliquez « Copier » et collez-les dans le message.
              </li>
            </ul>
            <p className="chat-tip">
              Raccourci : <kbd>/</kbd> ouvre ce panneau, <kbd>Échap</kbd> le ferme.
            </p>
          </div>
        </div>
      ) : (
        <>
          <div className="chat-context">
            <p>
              <span>Votre question</span>
              <b>{topic ? topic.label : 'Discussion vide'}</b>
            </p>
            {topic?.attached && topic.attached.length > 0 && <p className="chat-with">Avec : {topic.attached.join(', ')}</p>}
          </div>
          <div className="chat-body">
            {link === 'up' && (
              <iframe
                key={nonce}
                title="LibreChat"
                src={chatUrl(topic)}
                className="chat-frame"
                onLoad={() => setLoaded(true)}
                allow="clipboard-write; microphone"
              />
            )}
            {(!loaded || link === 'checking') && (
              <p className="chat-wait" role="status">
                Connexion à LibreChat…
              </p>
            )}
          </div>
        </>
      )}
    </aside>
  )
}
