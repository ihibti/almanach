// Réglages de mouvement partagés (Motion, ex-Framer Motion).
// Ressorts courts et amortis : ça répond vite et ça ne rebondit pas.

import type { Transition, Variants } from 'motion/react'

/** Ouverture et fermeture des panneaux, changement de taille. */
export const panelSpring: Transition = { type: 'spring', stiffness: 380, damping: 34, mass: 0.9 }

/** Petits éléments : pastilles, boutons, icônes. */
export const popSpring: Transition = { type: 'spring', stiffness: 520, damping: 32 }

/** Hauteur qui s'ouvre ou se ferme (bloc de saisie, aide, sélection). */
export const collapse: Variants = {
  hidden: { height: 0, opacity: 0, transition: { height: { duration: 0.22, ease: [0.4, 0, 0.2, 1] }, opacity: { duration: 0.12 } } },
  shown: { height: 'auto', opacity: 1, transition: { height: { type: 'spring', stiffness: 420, damping: 38 }, opacity: { duration: 0.2, delay: 0.05 } } },
}

/** Liste qui entre élément par élément. */
export const stagger: Variants = {
  hidden: {},
  shown: { transition: { staggerChildren: 0.045, delayChildren: 0.06 } },
}

export const rise: Variants = {
  hidden: { opacity: 0, y: 8 },
  shown: { opacity: 1, y: 0, transition: { type: 'spring', stiffness: 420, damping: 34 } },
}
