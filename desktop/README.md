# Roofy Gestion : l'application desktop du propriétaire

Le propriétaire d'un immeuble y suit ses loyers sans cahier :
- il voit qui a payé, qui a payé en partie et qui n'a rien versé ;
- il enregistre un paiement, même en plusieurs fois ;
- il envoie le reçu signé par WhatsApp en un clic ;
- il relance poliment un locataire en retard ;
- il imprime l'état du mois ou de l'année.

Elle utilise **le même backend et le même compte** que l'application mobile et le site web.

## Installer (pour le propriétaire)
1. Lancez `Roofy Gestion_1.0.0_x64-setup.exe`. Windows peut afficher « Windows a protégé votre ordinateur » : cliquez sur *Informations complémentaires*, puis *Exécuter quand même*. L'application n'est pas signée par un éditeur payant, d'où cet avertissement.
2. L'installation se fait pour l'utilisateur courant : aucun droit administrateur n'est demandé.
3. Ouvrez **Roofy Gestion** depuis le menu Démarrer et connectez-vous avec votre numéro et votre code à 4 chiffres. C'est le même compte que dans l'application Roofy.

Configuration requise : Windows 10 ou 11 et une connexion internet. Le moteur d'affichage WebView2 est déjà présent sur ces versions de Windows ; sinon, l'installateur le télécharge.

## Premiers pas
1. **Immeubles et logements** : ajoutez votre immeuble, puis chaque logement avec son loyer.
2. Sur un logement occupé, cliquez sur **Installer un locataire** et indiquez son nom, son numéro WhatsApp, sa date d'entrée, les mois d'avance et la caution.
3. **Réglages** : signez à la souris. La signature sera imprimée sur chaque reçu.
4. **Ce mois** : quand un locataire paie, cliquez sur **Encaisser**, puis sur **Envoyer sur WhatsApp**.

## Lancer en développement
```
cd desktop
npm install
copy env.example .env          (puis réglez VITE_API_URL : l'adresse du backend)
npm run app                    (ouvre la fenêtre de l'application)
```
Le backend doit tourner (`uvicorn app.main:app --reload` dans `backend/`) et ses tables doivent être à jour (`python create_tables.py`).

## Fabriquer l'installateur
```
npm run installateur
```
L'installateur `.exe` se trouve dans `src-tauri/target/release/bundle/nsis/`. Il faut Rust (`rustup`) et les outils C++ de Visual Studio, qui ne servent qu'à fabriquer l'installateur.

## Comment c'est construit

| Partie | Rôle | Dossier |
|---|---|---|
| Interface | React + TypeScript, comme le site web | `src/` |
| Fenêtre Windows | Tauri 2 (moteur WebView2 de Windows) | `src-tauri/` |
| Données, règles, reçus PDF | Backend FastAPI commun aux 3 applications | `backend/app/api/gestion.py` |

### Le code Rust (à savoir expliquer)
Il n'y a que deux petits fichiers :
- `src-tauri/src/main.rs` : le point d'entrée. La ligne `windows_subsystem = "windows"` évite d'ouvrir une fenêtre de terminal noire derrière l'application.
- `src-tauri/src/lib.rs` : crée la fenêtre (`tauri::Builder`) et active un seul module, **opener**, qui ouvre un lien dans le navigateur ou dans WhatsApp.

Toute la logique métier est ailleurs : dans le backend Python (calculs des loyers, reçus) et dans l'interface React (écrans).

### Sécurité
- **Permissions Tauri** (`src-tauri/capabilities/default.json`) : la page n'a le droit que d'ouvrir des liens web. Elle ne peut ni lire les fichiers du PC ni lancer de programme.
- **Politique de contenu** (`csp` dans `tauri.conf.json`) : la page ne charge que ses propres fichiers.
- **Backend** : chaque route `/gestion` vérifie que le compte est propriétaire et ne renvoie que **ses** données. Un autre propriétaire reçoit « introuvable ».
- **Reçus envoyés par WhatsApp** : le lien contient une clé aléatoire de 32 caractères, impossible à deviner. Si un paiement est annulé, son lien ne marche plus.
- **Signature** : elle est rangée hors du dossier public des photos. Elle n'apparaît que dans les reçus.

### Pourquoi Tauri plutôt qu'Electron
- L'installateur pèse moins de 2 Mo (1,8 Mo) contre environ 100 Mo pour Electron, et l'application utilise beaucoup moins de mémoire. C'est utile sur un PC modeste.
- Tauri utilise le moteur WebView2 déjà présent dans Windows au lieu d'embarquer un Chrome complet.
- Son modèle de permissions refuse tout ce qui n'est pas autorisé explicitement.
- L'interface reste en React/TypeScript, comme le site.

## Règles de calcul
- **Avance** : les N mois d'avance versés à l'entrée couvrent les N premiers mois. Ils apparaissent avec le statut « Avance ».
- **Caution** : elle est notée dans la location, mais ne compte pas comme loyer.
- **Paiement en plusieurs fois** : un mois est « Partiel » tant que la somme des versements est inférieure au loyer.
- **Arriérés** : ce sont les loyers non soldés des mois précédents de la location en cours.
- **Reçus** : ils sont numérotés par année (`R-2026-0001`, `R-2026-0002`…), séparément pour chaque propriétaire.

## Tests
Dans `backend/` : `python tests/verifier_gestion.py`. Le script lance une base PostgreSQL temporaire et fait 63 vérifications : paiements partiels, avance, reçus, WhatsApp, séparation des comptes, etc.
