import { useEffect, useRef, useState } from 'react'
import { LIBRECHAT_URL, chatUrl, type ChatTopic } from '../lib/librechat'
import { UiIcon } from './Sprite'

interface Props {
  open: boolean
  topic: ChatTopic | null
  /** Change à chaque nouvelle demande : recharge LibreChat sur une nouvelle discussion. */
  nonce: number
  link: 'checking' | 'up' | 'down'
  suggestions: ChatTopic[]
  onAsk: (t: ChatTopic) => void
  onRetry: () => void
  onClose: () => void
  onNew: () => void
}

const ENV_SNIPPET = `CSP_ENABLED=true
CSP_REPORT_ONLY=false
X_FRAME_OPTIONS=off
CSP_FRAME_ANCESTORS="'self' ${typeof window !== 'undefined' ? window.location.origin : 'http://localhost:5173'}"`

const LINK_TEXT = { checking: 'Connexion…', up: 'LibreChat connecté', down: 'LibreChat ne répond pas' }

export function ChatDrawer({ open, topic, nonce, link, suggestions, onAsk, onRetry, onClose, onNew }: Props) {
  const [loaded, setLoaded] = useState(false)
  const [showContext, setShowContext] = useState(false)
  const closeRef = useRef<HTMLButtonElement>(null)
  const opener = useRef<Element | null>(null)
  // La discussion ne démarre qu'à la première question ou au premier clic sur « Nouvelle ».
  const started = nonce > 0

  useEffect(() => {
    setLoaded(false)
    setShowContext(false)
  }, [nonce])

  // Focus : sur le bouton fermer à l'ouverture, retour à l'élément d'origine à la fermeture.
  useEffect(() => {
    if (open) {
      opener.current = document.activeElement
      closeRef.current?.focus()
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

  const chips = (
    <div className="chat-chips">
      {suggestions.map((s) => (
        <button key={s.label} type="button" onClick={() => onAsk(s)} disabled={link === 'down'}>
          {s.label}
        </button>
      ))}
    </div>
  )

  return (
    <aside className={`chat ${open ? 'is-open' : ''}`} aria-label="Agent" aria-hidden={!open} inert={!open}>
      <header className="chat-head">
        <div className="chat-title">
          <h2>Agent</h2>
          <p>
            <i className={`dot dot-${link}`} aria-hidden="true" />
            {LINK_TEXT[link]}
          </p>
        </div>
        <div className="chat-actions">
          {started && link !== 'down' && (
            <>
              <button type="button" className="chat-btn" onClick={onNew}>
                Nouvelle discussion
              </button>
              <a className="chat-btn" href={chatUrl(topic?.prompt, false)} target="_blank" rel="noopener noreferrer">
                Ouvrir dans un onglet
              </a>
            </>
          )}
          <button type="button" className="chat-btn chat-close" onClick={onClose} ref={closeRef} aria-label="Fermer le panneau de l’agent">
            <UiIcon name="cross" size={12} />
          </button>
        </div>
      </header>

      {link === 'down' ? (
        <div className="chat-body">
          <div className="chat-off">
            <h3>LibreChat ne répond pas</h3>
            <p>
              Adresse essayée : <code>{LIBRECHAT_URL}</code>
            </p>
            <ol>
              <li>
                Lancez LibreChat, puis vérifiez l’adresse dans <code>front/.env</code> (<code>VITE_LIBRECHAT_URL</code>).
              </li>
              <li>
                Autorisez ce site à l’afficher, dans le <code>.env</code> de LibreChat :<pre>{ENV_SNIPPET}</pre>
              </li>
            </ol>
            <button type="button" className="btn btn-go" onClick={onRetry}>
              Réessayer
            </button>
            <h4>Questions prêtes dès que la connexion revient</h4>
            {chips}
          </div>
        </div>
      ) : !started ? (
        <div className="chat-body">
          <div className="chat-start">
            <h3>Posez une question sur la journée affichée</h3>
            <p>
              Chaque question part avec les chiffres de l’écran : prévision par secteur, seuils, plan du tour et relevé reçu. L’agent n’a pas
              besoin qu’on les lui redonne.
            </p>
            {chips}
            <button type="button" className="text-btn" onClick={onNew}>
              Ou ouvrir une discussion vide
            </button>
          </div>
        </div>
      ) : (
        <>
          <div className="chat-context">
            <p>
              <span>Sujet</span>
              <b>{topic ? topic.label : 'Discussion libre'}</b>
              {topic?.prompt && (
                <button type="button" className="text-btn" onClick={() => setShowContext((v) => !v)} aria-expanded={showContext}>
                  {showContext ? 'Masquer ce qui a été envoyé' : 'Voir ce qui a été envoyé'}
                </button>
              )}
            </p>
            {showContext && topic?.prompt && <pre>{topic.prompt}</pre>}
          </div>
          <div className="chat-body">
            {link === 'up' && (
              <iframe
                key={nonce}
                title="LibreChat"
                src={chatUrl(topic?.prompt)}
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
          <details className="chat-more">
            <summary>Autres questions</summary>
            {chips}
          </details>
        </>
      )}
    </aside>
  )
}
