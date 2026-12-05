import './future.css'

const STEPS: { title: string; data: string; change: string; state: string }[] = [
  {
    title: 'La pluie prévue dans le modèle',
    data: 'Prévisions ECMWF, déjà archivées dans ClickHouse',
    change: 'Une prévision plus fine à 7 et 14 jours, là où nous sommes les moins bons.',
    state: 'Mesuré aujourd’hui : erreur à 7 jours de 0,043 à 0,035',
  },
  {
    title: 'Des sondes connectées',
    data: 'Tensiomètres et sondes capacitives sur les parcelles',
    change: 'Un relevé chaque matin au lieu d’une question ; la prévision repart du sol mesuré.',
    state: 'Mécanisme déjà construit, utilisé ici avec un relevé saisi',
  },
  {
    title: 'Les données du tracteur et de l’enrouleur',
    data: 'Journaux ISOBUS, J1939 et GPS des machines',
    change: 'Le tour d’eau n’est plus une hypothèse : hectares réels par jour, position, pannes. En CUMA, un seul plan pour du matériel partagé.',
    state: 'À faire avec une coopérative : pas de données ouvertes suffisantes',
  },
  {
    title: 'L’azote et les minéraux du sol',
    data: 'Drainage et ruissellement, déjà dans la table SIM2 ; analyses de sol (BDAT, RMQS, LUCAS)',
    change: 'Une deuxième décision : ne pas épandre l’azote juste avant que le sol ne le lessive. Et une réserve en eau propre à chaque parcelle.',
    state: 'Données chargées, décision à construire',
  },
  {
    title: 'D’autres cultures, d’autres stades',
    data: 'Températures SIM2 pour les sommes de degrés-jours ; un référentiel sourcé par culture',
    change: 'Le seuil suit le stade de la culture ; le même outil pour le blé, le tournesol, la vigne.',
    state: 'Les seuils tiennent dans un fichier sourcé ; le choix par parcelle reste à brancher',
  },
  {
    title: 'Tout le bassin, pour les gestionnaires de l’eau',
    data: 'Le balayage national : 9 892 mailles, tous les deux jours ; arrêtés sécheresse',
    change: 'La demande d’irrigation de la semaine prochaine par bassin, et les restrictions comme contrainte du plan.',
    state: 'La carte nationale est déjà sur cette page',
  },
]

export function Future() {
  return (
    <section className="box future" aria-labelledby="future-title">
      <h2 id="future-title">Et demain</h2>
      <p className="box-intro">
        Aujourd’hui : une décision, l’eau du maïs, sur une ferme. La même boucle (prévoir avec une fourchette, appliquer une règle sourcée, demander quand un fait changerait la réponse, tout
        enregistrer et tout noter) accepte d’autres données et d’autres décisions.
      </p>
      <ol className="future-list">
        {STEPS.map((step) => (
          <li key={step.title}>
            <b>{step.title}</b>
            <span className="future-data">{step.data}</span>
            <span>{step.change}</span>
            <span className="future-state">{step.state}</span>
          </li>
        ))}
      </ol>
    </section>
  )
}
