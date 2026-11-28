import pandas as pd
import numpy as np
from sqlalchemy import create_engine

# Connexion à la base
engine = create_engine('postgresql://postgres:Johan@localhost:5432/homefind')
properties = pd.read_sql("SELECT * FROM properties", engine)

# Charger les recherches générées
searches = pd.read_csv('data/processed/searches.csv', encoding='utf-8')
print(f"Recherches : {len(searches)}")
print(f"Biens : {len(properties)}")

# Ajouter un identifiant unique par recherche
searches['search_id'] = range(len(searches))

# S'assurer que les colonnes nécessaires sont présentes
# (elles le sont normalement déjà depuis generate_searches.py)
# Si ce n'est pas le cas, on les récupère depuis properties
if 'type_bien' not in searches.columns:
    searches = searches.merge(
        properties[['id', 'type_bien', 'commune', 'prix', 'nombre_chambres']],
        left_on='bien_id', right_on='id', how='left', suffixes=('', '_bien')
    )

# Fonction d'arrondi à 5 000 FCFA
def arrondir_5000(prix):
    return int(round(prix / 5000) * 5000)

pairs = []
np.random.seed(42)

for i, row in enumerate(searches.itertuples()):
    if i % 5000 == 0:
        print(f"Progression : {i}/{len(searches)}")

    # Prix de référence du bien (entier)
    prix_ref = int(row.prix)

    # Calcul des bornes arrondies à 5 000
    borne_basse = arrondir_5000(prix_ref * 0.7)
    borne_haute = arrondir_5000(prix_ref * 1.3)
    seuil_cher = arrondir_5000(prix_ref * 1.3)

    # POSITIF : le bien qui a généré la recherche
    pairs.append({
        'search_id': row.search_id,
        'recherche': row.recherche,
        'bien_id': row.bien_id,
        'pertinent': 1
    })

    # NÉGATIF 1 : même type, même commune, prix TROP ÉLEVÉ (> 1.3x)
    neg1 = properties[
        (properties['id'] != row.bien_id) &
        (properties['type_bien'] == row.type_bien) &
        (properties['commune'] == row.commune) &
        (properties['prix'] > seuil_cher)
    ]
    if len(neg1) > 0:
        n = neg1.sample(1).iloc[0]
        pairs.append({
            'search_id': row.search_id,
            'recherche': row.recherche,
            'bien_id': n['id'],
            'pertinent': 0
        })

    # NÉGATIF 2 : même type, autre commune, prix proche
    neg2 = properties[
        (properties['id'] != row.bien_id) &
        (properties['type_bien'] == row.type_bien) &
        (properties['commune'] != row.commune) &
        (properties['prix'] >= borne_basse) &
        (properties['prix'] <= borne_haute)
    ]
    if len(neg2) > 0:
        n = neg2.sample(1).iloc[0]
        pairs.append({
            'search_id': row.search_id,
            'recherche': row.recherche,
            'bien_id': n['id'],
            'pertinent': 0
        })

    # NÉGATIF 3 : autre type, même commune, prix proche
    neg3 = properties[
        (properties['id'] != row.bien_id) &
        (properties['type_bien'] != row.type_bien) &
        (properties['commune'] == row.commune) &
        (properties['prix'] >= borne_basse) &
        (properties['prix'] <= borne_haute)
    ]
    if len(neg3) > 0:
        n = neg3.sample(1).iloc[0]
        pairs.append({
            'search_id': row.search_id,
            'recherche': row.recherche,
            'bien_id': n['id'],
            'pertinent': 0
        })

    # COMPLÉTER au hasard si on n'a pas 4 paires (1 positif + 3 négatifs)
    count = len([p for p in pairs if p['search_id'] == row.search_id])
    while count < 4:
        n = properties[properties['id'] != row.bien_id].sample(1).iloc[0]
        pairs.append({
            'search_id': row.search_id,
            'recherche': row.recherche,
            'bien_id': n['id'],
            'pertinent': 0
        })
        count += 1

# Créer le DataFrame final
pairs_df = pd.DataFrame(pairs)
print(f"\nPaires totales : {len(pairs_df)}")
print(pairs_df['pertinent'].value_counts())

# Sauvegarde
pairs_df.to_csv('data/processed/pairs.csv', index=False, encoding='utf-8')
print("Fichier sauvegardé : data/processed/pairs.csv")