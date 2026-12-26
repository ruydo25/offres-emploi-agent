# offres-emploi-agent

Agent IA personnel qui analyse les offres d'emploi chaque jour et envoie un récapitulatif.
Dépôt séparé de `rappel-rdv`.

## Objectif

- Collecter les offres (alertes email d'abord, API officielle ensuite).
- Filtrer par zone : rayon de 15 km autour de Cernay (68700), plus le télétravail.
- Scorer chaque offre selon deux familles de postes :
  1. Production et qualité avec une composante numérique.
  2. Transition vers le numérique ou l'IA (assistance, formation, no-code, contenu).
- Envoyer un récap quotidien par notification (ntfy), comme `rappel-rdv`.

## Statut

Première version à construire. Les critères sont dans `config/criteres.json` et seront validés avant le développement.

## Notes

- Ne pas postuler automatiquement : l'agent propose, la décision reste humaine.
- Respecter les conditions d'utilisation des sites ; privilégier les alertes email et les API officielles.
- Aucune donnée personnelle sensible dans le dépôt (pas de CV, pas de coordonnées).
