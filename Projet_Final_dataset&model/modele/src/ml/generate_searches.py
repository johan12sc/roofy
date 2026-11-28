import pandas as pd
import random
import os
from sqlalchemy import create_engine

# Créer le dossier si nécessaire
os.makedirs('data/processed', exist_ok=True)

# Connexion à la base
engine = create_engine('postgresql://postgres:Johan@localhost:5432/homefind')
df = pd.read_sql("SELECT * FROM properties", engine)
print(f"Biens : {len(df)}")

# Graine aléatoire pour reproduire les résultats
random.seed(42)

# Fonction d'arrondi à 5 000 FCFA
def arrondir_5000(prix):
    return int(round(prix / 5000) * 5000)

# Vocabulaire ivoirien par type et nombre de chambres (synonymes STRICTS)
def get_type_ivoirien(row):
    nb_ch = int(row['nombre_chambres']) if pd.notna(row['nombre_chambres']) else 0
    type_original = row['type_bien']
    
    if type_original == 'studio':
        # Studio = 1 pièce
        return random.choice(['studio', 'studio', 'studio'])
    
    if type_original == 'appartement':
        if nb_ch == 1:
            # 1 chambre + salon = 2 pièces
            return random.choice(['chambre salon', 'chambre-salon', '1 chambre salon'])
        elif nb_ch == 2:
            # 2 chambres + salon = 3 pièces
            return random.choice(['2 chambres salon', '2 chambres-salon', 'appartement 2 chambres'])
        elif nb_ch == 3:
            return random.choice(['3 chambres salon', '3 chambres-salon', 'appartement 3 chambres'])
        else:
            return random.choice([f'{nb_ch} chambres salon', f'appartement {nb_ch} chambres'])
    
    if type_original == 'maison':
        if nb_ch == 1:
            return random.choice(['maison 1 chambre salon', 'maison chambre salon'])
        elif nb_ch == 2:
            return random.choice(['maison 2 chambres salon', 'maison 2 chambres'])
        elif nb_ch == 3:
            return random.choice(['maison 3 chambres salon', 'maison 3 chambres'])
        else:
            return random.choice([f'maison {nb_ch} chambres', 'maison'])
    
    if type_original == 'villa':
        return random.choice(['villa', 'villa', 'villa'])
    
    return type_original

# Communes en clair (le LLM gérera les synonymes plus tard)
COMMUNES = {
    'Cocody': 'Cocody',
    'Yopougon': 'Yopougon',
    'Abobo': 'Abobo',
    'Bingerville': 'Bingerville',
    'Koumassi': 'Koumassi',
    'Marcory': 'Marcory',
    'Port-Bouët': 'Port-Bouët',
    'Treichville': 'Treichville',
    'Plateau': 'Plateau',
    'Adjamé': 'Adjamé'
}

# Formules de budget avec type (maximum ou approximatif)
BUDGETS = [
    ('max {prix}', 'maximum'),
    ('pas plus de {prix}', 'maximum'),
    ('budget {prix}', 'maximum'),
    ('maximum {prix}', 'maximum'),
    ('je peux mettre {prix}', 'maximum'),
    ('{prix} max', 'maximum'),
    ('environ {prix}', 'approximatif'),
    ('autour de {prix}', 'approximatif'),
    ('dans les {prix}', 'approximatif'),
    ('à {prix}', 'approximatif')
]

# Templates de recherche
TEMPLATES = [
    "je cherche un {type} à {commune} {budget}",
    "je cherche un {type} {budget} à {commune}",
    "{type} à {commune} {budget}",
    "{type} {budget} {commune}",
    "besoin d'un {type} à {commune} {budget}",
    "recherche {type} {commune} {budget}",
    "recherche {type} à {commune} {budget}",
    "un {type} à {commune} {budget} svp",
    "chui à la recherche d'un {type} à {commune} {budget}",
    "j'ai besoin d'un {type} {commune} {budget}",
    "{type} pas cher à {commune} {budget}",
    "qui a un {type} à {commune} {budget}",
    "{type} disponible à {commune} {budget}",
    "{type} à louer {commune} {budget}",
    "je veux un {type} à {commune} {budget}",
    "je veux louer un {type} {commune} {budget}"
]

def generer_recherche(row):
    # Type avec vocabulaire ivoirien
    type_ = get_type_ivoirien(row)
    
    # Commune en clair
    commune = COMMUNES.get(row['commune'], row['commune'])
    
    # Prix arrondi à 5 000
    prix_max = arrondir_5000(row['prix'] * 1.1)
    
    # Budget avec type
    budget_template, type_budget = random.choice(BUDGETS)
    budget = budget_template.format(prix=prix_max)
    
    # Template
    template = random.choice(TEMPLATES)
    
    # Générer la recherche
    result = template.format(type=type_, commune=commune, budget=budget)
    result = ' '.join(result.split())  # Nettoyer les espaces multiples
    
    return result, type_budget

# Génération : 10 recherches par bien
recherches = []
for _, row in df.iterrows():
    for _ in range(10):
        recherche, type_budget = generer_recherche(row)
        recherches.append({
            'bien_id': row['id'],
            'recherche': recherche,
            'type_budget': type_budget,
            'type_bien': row['type_bien'],
            'commune': row['commune'],
            'prix': row['prix'],
            'nombre_chambres': row['nombre_chambres']
        })

searches_df = pd.DataFrame(recherches)
print(f"Recherches générées : {len(searches_df)}")
print("\n--- 20 exemples ---")
print(searches_df[['recherche', 'type_budget']].head(20).to_string())

# Sauvegarde
searches_df.to_csv('data/processed/searches.csv', index=False, encoding='utf-8')
print("\nFichier sauvegardé : data/processed/searches.csv")