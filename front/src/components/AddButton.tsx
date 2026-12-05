import type { MouseEvent, ReactNode } from 'react'
import { UiIcon } from './Sprite'

/** Bouton en toutes lettres pour ajouter une donnée de la page à la question posée à l'agent, ou la retirer. */
export function AddButton({
  added, onClick, children, small, label,
}: { added: boolean; onClick: (e: MouseEvent) => void; children: ReactNode; small?: boolean; label?: string }) {
  return (
    <button type="button" className={`add-btn ${small ? 'is-small' : ''} ${added ? 'is-added' : ''}`} onClick={onClick} aria-pressed={added} aria-label={label} title={added ? 'Cliquer pour retirer' : undefined}>
      <UiIcon name={added ? 'check' : 'plus'} size={12} />
      {added ? 'Ajouté' : children}
    </button>
  )
}
