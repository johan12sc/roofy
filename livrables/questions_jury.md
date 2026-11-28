# Questions probables du jury (avec réponses)

Réponses courtes, à dire avec tes mots. Les chiffres viennent du code et ont été recalculés le 12/11/2026.

---

## Bloc 1 : les données (25 pts)

**1. D'où viennent tes données ?**
J'ai collecté de vraies annonces de location sur un site ivoirien (moboo.ci). J'en ai gardé la structure : type, commune, quartier, prix, surface, chambres, parking. Comme il n'y en avait pas assez, je les ai complétées avec l'IA pour arriver à **4 000 biens** (`dataset_4000.csv`).

**2. Pourquoi avoir complété avec l'IA ? Ce n'est pas tricher ?**
Non, c'est de l'augmentation de données, et je le dis. Les vraies annonces m'ont donné les fourchettes de prix réalistes par commune. Sans augmentation, je n'aurais pas eu assez d'exemples pour entraîner un modèle.

**3. Et les recherches des utilisateurs, d'où viennent-elles ?**
Elles sont **simulées** : je n'avais pas encore d'utilisateurs. Un script (`generate_searches.py`) écrit 10 phrases par bien, avec le vocabulaire d'ici (« chambre salon », « chui à la recherche », « max 150000 »). Cela donne **40 000 recherches**.

**4. Comment tu sais quel bien est « pertinent » pour une recherche ?**
Chaque recherche est créée à partir d'un bien : ce bien est la bonne réponse (1). J'ajoute 3 mauvaises réponses (0) choisies exprès pour être proches :
- même type, même commune, mais **trop cher** ;
- même type, même prix, mais **autre commune** ;
- même commune, même prix, mais **autre type**.
Cela fait **160 000 paires** (25 % de positifs). Ce sont des pièges, pour que le modèle apprenne vraiment les critères.

**5. Comment as-tu nettoyé les données ?**
Communes et types écrits de la même façon (liste fermée de 10 communes et 4 types), prix en FCFA par mois, valeurs manquantes remplacées par 0 dans le modèle. J'ai vérifié l'orthographe (accents de Port-Bouët, Adjamé) avec `check.py`, et fait des graphiques dans `analyse.py` (prix par commune, prix selon la surface…).

**6. Où sont stockées les données ?**
Dans PostgreSQL : en local pendant le développement, puis copiées sur **Supabase** pour la version en ligne.

**7. Et les données personnelles (RGPD) ?**
Le code de connexion est **haché** (jamais stocké en clair). Chaque propriétaire ne voit que ses propres biens : c'est testé par `verifier_isolation.py`. Les signatures des reçus sont dans un dossier privé.

---

## Bloc 2 : l'entraînement du modèle (25 pts)

**8. Que fait ton modèle, en une phrase ?**
Il reçoit une phrase de recherche et un logement, et il donne une **note entre 0 et 1** : est-ce que ce logement correspond à ce qu'on cherche. On affiche les logements de la meilleure note à la moins bonne.

**9. Comment la phrase devient-elle des chiffres ?**
Avec **MiniLM** (`paraphrase-multilingual-MiniLM-L12-v2`), un modèle de langage déjà entraîné, qui comprend le français. Il transforme la phrase en **384 nombres** (un « embedding »). Deux phrases de même sens donnent des nombres proches.

**10. Quelles variables entrent dans le modèle ?**
**406 variables** : les 384 nombres de la phrase, plus les infos du logement (prix, surface, pièces, chambres, parking), le prix, les chambres et la surface ramenés entre 0 et 1, et le type et la commune en colonnes 0/1 (« one-hot »).

**11. Pourquoi XGBoost ?**
J'ai comparé deux modèles, **Random Forest et XGBoost** (`train.py`), et gardé XGBoost. Il marche très bien sur des tableaux de chiffres, il est rapide et léger, et je peux l'expliquer : c'est une suite d'arbres de décision, où chaque arbre corrige les erreurs du précédent.

**12. Comment as-tu séparé entraînement et test ?**
70 % pour l'entraînement, 30 % pour le test, **séparés par logement** (`GroupShuffleSplit`). Un logement du test n'a jamais été vu pendant l'entraînement. Cela évite que le modèle apprenne par cœur.

**13. Quels résultats ?**
Sur le jeu de test (logements jamais vus) :
- **Accuracy : 97 %**, **F1 : 0,94** ;
- **Précision@1 : 99,6 %** : dans presque tous les cas, le bon logement est classé premier ;
- **MRR : 0,998**.

**14. Pourquoi le F1 et pas seulement l'accuracy ?**
Il n'y a que 25 % de positifs. Un modèle qui dirait toujours « non » aurait déjà 75 % d'accuracy. Le F1 regarde si le modèle trouve vraiment les bons logements.

**15. 99 %, ce n'est pas trop beau ?** *(question piège très probable)*
Si, et je le reconnais : les recherches de test sont simulées avec les mêmes modèles de phrases que pour l'entraînement, donc le test est plus facile que la vraie vie. Pour mesurer la vraie performance, il faudra de vraies recherches : l'application les enregistre déjà (historique, favoris, contacts), et ce sera la base d'un ré-entraînement.

**16. Tu as réglé les hyperparamètres ?**
Peu : 100 arbres, réglages par défaut. Le modèle atteignait déjà un très bon score, donc je me suis concentré sur la qualité des données (les négatifs pièges). Prochaine étape : une recherche par grille avec validation croisée.

---

## Bloc 3 : les applications (30 pts)

**17. Pourquoi trois applications ?**
Chacune a un rôle différent :
- **mobile** (chercheur) : trouver un logement en discutant avec l'IA ;
- **web** (propriétaire) : publier ses biens et suivre ses statistiques (vues, favoris, contacts) ;
- **Windows, « Roofy Gestion »** (propriétaire) : suivre les loyers une fois le logement loué.

**18. Quelles technologies ?**
Back-end **FastAPI** (Python), base **PostgreSQL**. Mobile en **React Native / Expo**, web en **React**, logiciel Windows en **Tauri + React**. Les trois parlent au même back-end.

**19. Pourquoi Tauri et pas Electron ?**
Plus léger : l'installateur et la mémoire utilisée sont beaucoup plus petits. La partie Rust fait une dizaine de lignes, sans logique métier. Toutes les règles sont dans le back-end Python.

**20. Comment se passe la connexion ?**
Numéro de téléphone + code à 4 chiffres. Le code est haché. Le serveur renvoie un **jeton JWT** qui accompagne chaque requête.

**21. Faiblesse de sécurité ?** *(à dire toi-même si on te la demande)*
Un code de 4 chiffres, c'est 10 000 possibilités, et je ne limite pas encore le nombre d'essais. Prochaine étape : bloquer après 5 erreurs, ou passer à un code reçu par SMS.

**22. Où est-ce hébergé ?**
API sur **Modal** (un serveur qui s'éteint quand personne ne l'utilise, d'où les ~30 secondes d'attente au premier accès), base sur **Supabase**, sites web sur **Vercel**, APK et .exe sur GitHub. J'ai choisi ces services parce que le modèle a besoin d'environ 1,2 Go de mémoire, et les offres gratuites classiques n'en donnent que 512 Mo.

**23. Comment as-tu testé ?**
Scripts de vérification (`verifier_gestion.py` pour les loyers, l'avance et la caution ; `verifier_isolation.py` pour que chaque propriétaire ne voie que ses données), puis tests manuels sur téléphone et sur Windows. Ce que je n'ai pas encore : des tests automatiques lancés à chaque modification.

---

## Bloc 4 : l'agent IA (25 pts)

**24. Qu'est-ce qui fait de ton chat un « agent » et pas un simple chatbot ?**
Il a un but (trouver des logements), une **mémoire** de la conversation, et il **décide** quoi faire à chaque message :
1. il extrait les critères de la phrase ;
2. il les ajoute à ce qu'il sait déjà ;
3. s'il manque la commune ou le budget, il **pose une question** ;
4. sinon, il **cherche dans la base**, puis le modèle XGBoost classe les résultats ;
5. s'il ne trouve rien, il **propose d'élargir** la recherche.

**25. Quel LLM ? Pourquoi ?**
`gpt-oss-120b` via **Groq** : gratuit pour un projet comme le mien, très rapide, et capable de répondre en JSON. Pour l'extraction des critères, je mets la température à 0 pour qu'il donne toujours la même réponse.

**26. Comment empêches-tu le LLM d'inventer ?**
Trois protections :
- le prompt lui interdit d'inventer : une info non dite reste vide ;
- je lui donne la **liste exacte** des communes, types et quartiers de la base, et je **vérifie** chaque valeur dans le code : si elle n'existe pas, je l'ignore ;
- le résultat est validé par un schéma (**Pydantic**).
Et si le quartier ne correspond pas à la commune, c'est la base qui décide.

**27. Comment gères-tu la mémoire ?**
Les critères sont gardés dans une **session en base** (`memory_service.py`). Le LLM n'extrait que ce qui est dit dans le nouveau message, et c'est **mon code** qui fusionne avec l'ancien. Le LLM ne peut donc pas « oublier » ou déformer ce qui a été dit avant.

**28. Il comprend le langage d'ici ?**
Oui, le prompt lui explique le vocabulaire local : « chambre salon » = 1 chambre, « F3 » = 2 chambres, « 100k » ou « cent mille » = 100 000 FCFA. Et les mots vagues comme « pas cher » ne sont pas transformés en chiffre : il demande un budget précis.

**29. Et si Groq tombe en panne ?**
Il y a des solutions de secours : des questions toutes prêtes (« Dans quelle commune cherchez-vous ? ») et un message par défaut quand rien n'est trouvé. Le chat continue de marcher.

---

## Bloc 5 : l'intégration de l'IA (25 pts)

**30. Comment le LLM et ton modèle travaillent-ils ensemble ?**
Le LLM **comprend** la phrase et la transforme en filtres. La base de données **filtre** (commune, budget, type, chambres). XGBoost **classe** les logements restants du plus au moins pertinent.

**31. Si la base filtre déjà, à quoi sert XGBoost ?** *(question piège probable)*
Le filtre dit seulement « oui ou non ». Quand 30 logements passent le filtre, il faut savoir lequel montrer en premier. XGBoost les classe selon la phrase entière, y compris ce qui n'est pas un filtre : par exemple un prix proche du budget annoncé plutôt que beaucoup moins cher, ou la surface.

**32. Comment le modèle est-il chargé dans l'API ?**
Une seule fois, au démarrage du serveur (`app.state`). Le calcul tourne dans un thread à part (`asyncio.to_thread`) pour ne pas bloquer les autres utilisateurs pendant ce temps.

**33. Combien de temps prend une recherche ?**
Quelques secondes : l'appel au LLM d'abord, puis le calcul MiniLM et XGBoost. Au premier accès, il faut ajouter le réveil du serveur (~30 s).

**34. Comment améliorer le modèle avec le temps ?**
L'application enregistre ce que font les gens : ce qu'ils cherchent, ce qu'ils consultent, mettent en favori, et qui ils contactent. Un logement contacté après une recherche est un vrai exemple « pertinent ». Ces données remplaceront les recherches simulées au prochain entraînement.

---

## Questions générales

**35. Ta plus grande difficulté ?**
L'hébergement : le modèle a besoin de beaucoup de mémoire, et ma carte a été refusée par plusieurs services. J'ai trouvé Modal, qui fait tourner le modèle complet sans le simplifier.

**36. Si tu avais 3 mois de plus ?**
De vraies recherches pour ré-entraîner le modèle, une limite sur le nombre d'essais du code de connexion, des tests automatiques, et le paiement des loyers par Mobile Money.

**37. Qu'est-ce qui rend Roofy utile à Abidjan ?**
On cherche comme on parle (« chambre salon à Yop, max 100k »), on contacte directement le propriétaire par WhatsApp, et le propriétaire gère ses loyers et envoie ses reçus sans logiciel de comptabilité compliqué.
