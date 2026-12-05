import type { MouseEvent, ReactNode } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import { UiIcon } from './Sprite'

/** Bouton en toutes lettres pour ajouter une donnée de la page à la question posée à l'agent, ou la retirer. */
export function AddButton({
  added, onClick, children, small, label,
}: { added: boolean; onClick: (e: MouseEvent) => void; children: ReactNode; small?: boolean; label?: string }) {
  return (
    <motion.button
      type="button"
      className={`add-btn ${small ? 'is-small' : ''} ${added ? 'is-added' : ''}`}
      onClick={onClick}
      aria-pressed={added}
      aria-label={label}
      title={added ? 'Cliquer pour retirer' : undefined}
      whileTap={{ scale: 0.95 }}
    >
      <AnimatePresence mode="wait" initial={false}>
        <motion.span
          key={added ? 'on' : 'off'}
          className="add-btn-icon"
          initial={{ opacity: 0, scale: 0.4, rotate: added ? -45 : 45 }}
          animate={{ opacity: 1, scale: 1, rotate: 0 }}
          exit={{ opacity: 0, scale: 0.4 }}
          transition={{ duration: 0.14 }}
        >
          <UiIcon name={added ? 'check' : 'plus'} size={12} />
        </motion.span>
      </AnimatePresence>
      {added ? 'Ajouté' : children}
    </motion.button>
  )
}
