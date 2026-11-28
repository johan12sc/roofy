# Historique, recherches et sessions IA : un compte = ses propres données

## Ce qui était partagé avant
- L'historique (biens vus, recherches) était gardé **sur le téléphone**, sous les mêmes clés pour tout le monde :
  un autre compte sur le même téléphone retrouvait l'historique du précédent.
- La mémoire de l'IA était un dictionnaire en mémoire du serveur, rattaché à un simple `session_id`
  envoyé par le client (perdue au redémarrage, sans propriétaire).

## Ce qui a changé
**Backend**
- 3 nouvelles tables : `search_history` (user_id, requête, date), `property_views` (user_id, property_id, date,
  une ligne par bien) et `search_sessions` (session_id, user_id, filtres, première demande).
- `app/api/history.py` : `GET/DELETE /history/searches`, `DELETE /history/searches/{id}`,
  `GET/DELETE /history/views`, `POST /history/views/{property_id}`.
  Le `user_id` vient **toujours du token** (jamais d'un paramètre) et chaque requête est filtrée dessus.
- `POST /search/` : lit le compte dans le token (optionnel), garde la mémoire de l'IA en base et enregistre
  la recherche dans l'historique du compte (une fois par conversation). Une session qui appartient à quelqu'un
  d'autre n'est jamais relue : le serveur en ouvre une neuve. Visiteur sans compte : la recherche marche,
  rien n'est enregistré. Sessions inactives depuis plus de 30 jours supprimées.
- Plafond de 50 recherches et 50 biens par personne.

**Mobile**
- `services/history.ts` et `context/history-context.tsx` passent par l'API avec le token.
- À chaque changement de compte l'historique affiché est vidé puis rechargé ; le chat ferme la conversation.
- Les anciennes listes locales (partagées) sont supprimées du téléphone au premier lancement.
- L'onglet Historique demande de se connecter pour un visiteur.

## À faire pour mettre en ligne
1. Dans `backend/` : `python create_tables.py` (crée seulement les 3 tables manquantes, ne touche à rien d'autre).
2. Redémarrer le backend.
3. Vérification : `python tests/verifier_isolation.py` (voir l'en-tête du fichier).
