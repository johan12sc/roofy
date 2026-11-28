import pandas as pd
import numpy as np
import joblib
from sentence_transformers import SentenceTransformer
from sqlalchemy import create_engine

# Charger le modèle et l'encodeur
model = joblib.load('models/xgb_model.pkl')
embedder = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')

# Charger les biens
engine = create_engine('postgresql://postgres:Johan@localhost:5432/homefind')
properties = pd.read_sql("SELECT * FROM properties", engine)
print(f"Biens disponibles : {len(properties)}")

# Valeurs max pour normalisation (calculées sur le dataset d'entraînement)
prix_max = properties['prix'].max()
chambres_max = properties['nombre_chambres'].max()
surface_max = properties['surface_m2'].max()

# Types et communes (identiques à l'entraînement)
TYPES = ['appartement', 'maison', 'studio', 'villa']
COMMUNES = ['Abobo', 'Adjamé', 'Bingerville', 'Cocody', 'Koumassi', 
            'Marcory', 'Plateau', 'Port-Bouët', 'Treichville', 'Yopougon']

def construire_features(query, properties):
    """Construit les features pour chaque bien (query + bien)"""
    
    # Embedding de la requête
    emb_query = embedder.encode(query)
    
    rows = []
    for _, p in properties.iterrows():
        row = {}
        
        # Embedding de la requête (même pour tous les biens)
        for i, v in enumerate(emb_query):
            row[f'emb_{i}'] = v
        
        # Features structurées du bien
        row['prix'] = p['prix']
        row['surface_m2'] = p['surface_m2'] if pd.notna(p['surface_m2']) else 0
        row['nombre_pieces'] = p['nombre_pieces'] if pd.notna(p['nombre_pieces']) else 0
        row['nombre_chambres'] = p['nombre_chambres'] if pd.notna(p['nombre_chambres']) else 0
        row['parking'] = p['parking'] if pd.notna(p['parking']) else 0
        
        # Normalisation
        row['prix_norm'] = p['prix'] / prix_max
        row['chambres_norm'] = (p['nombre_chambres'] if pd.notna(p['nombre_chambres']) else 0) / chambres_max
        row['surface_norm'] = (p['surface_m2'] if pd.notna(p['surface_m2']) else 0) / surface_max
        
        # One-hot type_bien
        for t in TYPES:
            row[f'type_{t}'] = 1 if p['type_bien'] == t else 0
        
        # One-hot commune
        for c in COMMUNES:
            row[f'commune_{c}'] = 1 if p['commune'] == c else 0
        
        row['bien_id'] = p['id']
        row['titre'] = p['titre']
        row['prix_original'] = p['prix']
        row['commune'] = p['commune']
        row['type_bien'] = p['type_bien']
        
        rows.append(row)
    
    return pd.DataFrame(rows)

def rechercher(query, top_k=5):
    """Recherche les top_k biens les plus pertinents"""
    
    print(f"\nRecherche : '{query}'")
    
    # Construire les features
    df_features = construire_features(query, properties)
    
    # Garder l'ordre exact des colonnes du modèle
    feature_cols = model.get_booster().feature_names
    X = df_features[feature_cols]
    
    # Prédire les scores
    scores = model.predict_proba(X)[:, 1]
    df_features['score'] = scores
    
    # Trier par score décroissant
    df_result = df_features.sort_values('score', ascending=False).head(top_k)
    
    # Afficher
    print(f"\n=== Top {top_k} ===")
    for i, (_, row) in enumerate(df_result.iterrows(), 1):
        print(f"\n{i}. Score : {row['score']:.4f}")
        print(f"   {row['titre']}")
        print(f"   {row['type_bien']} à {row['commune']} - {row['prix_original']:,} FCFA/mois")
    
    return df_result

# Test
rechercher("je cherche un studio pas cher à Cocody", top_k=5)
rechercher("je veux une maison 2 chambre salon a yopougon j'ai 110000", top_k=5)
