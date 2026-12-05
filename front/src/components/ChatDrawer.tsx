import { useEffect, useRef, useState } from 'react'
import { LIBRECHAT_URL, chatUrl, isReachable, type ChatTopic } from '../lib/librechat'
import { UiIcon } from './Sprite'

interface Props {
  open: boolean
  topic: ChatTopic | null
  /** Change à chaque nouvelle demande : recharge LibreChat sur une nouvelle discussion. */
  nonce: number
  onClose: () => void
  onNew: () => void
}

type Link = 'checking' | 'up' | 'down'

const ENV_SNIPPET = `CSP_ENABLED=true
CSP_REPORT_ONLY=false
X_FRAME_OPTIONS=off
CSP_FRAME_ANCESTORS="'self' ${typeof window !== 'undefined' ? window.location.origin : 'http://localhost:5173'}"`

export function ChatDrawer({ open, topic, nonce, onClose, onNew }: Props) {
  const [link, setLink] = useState<Link>('checking')
  const [loaded, setLoaded] = useState(false)
  const [check, setCheck] = useState(0)
  const [started, setStarted] = useState(false)
  const checked = useRef(-1)
  const closeRef = useRef<HTMLButtonElement>(null)
  const opener = useRef<Element | null>(null)

  const src = chatUrl(topic?.prompt)
  const tabUrl = chatUrl(topic?.prompt, false)

  // Vérifie que LibreChat répond à la première ouverture, puis à chaque « Réessayer ».
  useEffect(() => {
    if (!open || checked.current === check) return
    checked.current = check
    setStarted(true)
    setLink('checking')
    isReachable().then((ok) => setLink(ok ? 'up' : 'down'))
  }, [open, check])

  useEffect(() => setLoaded(false), [nonce])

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

  return (
    <aside className={`chat ${open ? 'is-open' : ''}`} aria-label="Discussion avec l’agent" aria-hidden={!open} inert={!open}>
      <header className="chat-head">
        <div className="chat-title">
          <h2>Discussion avec l’agent</h2>
          <p>{topic ? topic.label : 'Nouvelle discussion'}</p>
        </div>
        <div className="chat-actions">
          <button type="button" className="chat-btn" onClick={onNew}>
            Nouvelle
          </button>
          <a className="chat-btn" href={tabUrl} target="_blank" rel="noopener noreferrer">
            Onglet
          </a>
          <button type="button" className="chat-btn chat-close" onClick={onClose} ref={closeRef} aria-label="Fermer la discussion">
            <UiIcon name="cross" size={12} />
          </button>
        </div>
      </header>

      <div className="chat-body">
        {link === 'down' ? (
          <div className="chat-off">
            <h3>LibreChat ne répond pas</h3>
            <p>
              Adresse essayée : <code>{LIBRECHAT_URL}</code>
            </p>
            <ol>
              <li>Lancez LibreChat, puis vérifiez l’adresse dans <code>front/.env</code> (<code>VITE_LIBRECHAT_URL</code>).</li>
              <li>
                Autorisez ce site à l’afficher, dans le <code>.env</code> de LibreChat :
                <pre>{ENV_SNIPPET}</pre>
              </li>
            </ol>
            <button type="button" className="btn btn-go" onClick={() => setCheck((c) => c + 1)}>
              Réessayer
            </button>
          </div>
        ) : (
          <>
            {started && link === 'up' && (
              <iframe
                key={nonce}
                title="LibreChat"
                src={src}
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
          </>
        )}
      </div>

      {link !== 'down' && (
        <p className="chat-foot">
          Page blanche ? LibreChat refuse peut-être de s’afficher ici : ajoutez cette adresse à <code>CSP_FRAME_ANCESTORS</code> dans
          son <code>.env</code>, ou ouvrez la discussion dans un onglet.
        </p>
      )}
    </aside>
  )
}
