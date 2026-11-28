# Roofy : application desktop « Roofy Gestion » (11/11/2026)

Suivi des loyers pour le propriétaire : qui a payé, paiements en plusieurs fois, avance et caution,
reçus PDF signés envoyés par WhatsApp, relances, rapports imprimables. Détails dans `desktop/README.md`.

## Pour l'activer
1. Backend : `pip install reportlab`, puis `python create_tables.py` (crée 6 nouvelles tables sans
   toucher aux autres), puis redémarrez `uvicorn`.
2. Desktop : dans `desktop/`, `npm install` puis `npm run app`. L'installateur Windows est déjà fabriqué :
   `desktop/src-tauri/target/release/bundle/nsis/Roofy Gestion_1.0.0_x64-setup.exe`.
3. En ligne : réglez `PUBLIC_API_URL` (adresse publique du backend). Sans elle, les liens de reçus
   envoyés par WhatsApp pointent vers l'ordinateur et ne s'ouvrent pas sur le téléphone du locataire.

## Fichiers
- Backend (nouveaux) : `app/models/gestion.py`, `app/schemas/gestion.py`, `app/api/gestion.py`,
  `app/services/gestion_service.py`, `app/services/receipt_pdf.py`, `tests/verifier_gestion.py`.
- Backend (modifiés) : `app/main.py` (routes et origine de l'application desktop), `create_tables.py`,
  `requirements.txt` (reportlab).
- Signatures rangées dans `backend/private/signatures/` (hors du dossier public `uploads/`).
- Nouveau dossier `desktop/` (Tauri 2 + React).

---

# Roofy : mise à jour du design

## Installer cette version
1. Extrayez ce zip **par-dessus** votre dossier `homefind` (acceptez de remplacer les fichiers).
   Vos fichiers `.env`, `venv`, `node_modules`, photos `uploads/` et le dépôt git du mobile restent en place.
2. Site web : dans `web/`, lancez `npm install` (nouvelles polices), puis `npm run dev`.
3. Mobile : rien à installer, relancez `npx expo start`.
4. Backend : rien à installer, redémarrez `uvicorn`.

## Ce qui change
### Backend
- `app/schemas/stats.py` : ajout du champ `favorites` (le tableau de bord web plantait sans lui).

### Site web (`web/`)
- `/` : page d'accueil publique avec un quartier d'Abidjan animé (canvas), une mosaïque
  qui explique le service, un aperçu animé du tableau de bord et le bouton « Se connecter ».
- `/connexion` : page de connexion en deux colonnes (l'ancienne adresse `/login` y renvoie).
- `/tableau-de-bord` : salutation, chiffres animés avec mini-courbes, courbe des 7/30/90 jours
  (survol pour le détail d'un jour), entonnoir « de la vue au contact », biens en mosaïque.
- `/biens/:id` : galerie photos, entonnoir, jauge du loyer face au marché, pistes d'amélioration.
- Polices Bricolage Grotesque et Figtree (installées avec npm, pas besoin d'internet).

### Application mobile (`mobile/`)
- Nouvel onglet **Historique** : biens consultés (mosaïque) et recherches du chat
  (un appui relance la recherche). Gardé sur le téléphone uniquement (expo-secure-store).
- Accueil : bloc « Vus récemment », catégories en tuiles, barre de recherche IA.
- Chat : suggestions de départ (vos dernières recherches ou des exemples), nouvelles bulles.
- Fiche d'un bien, cartes, profil et barre d'onglets flottante redessinés.
- Fichiers nouveaux : `src/services/history.ts`, `src/context/history-context.tsx`,
  `src/app/(tabs)/history.tsx`.

Les écrans propriétaire (publier, modifier un bien) et connexion/inscription mobiles gardent
leur mise en page ; ils utilisent la même palette.
