# app/services/ml_service.py
import asyncio
import pandas as pd
import joblib
from fastapi import Request
from sentence_transformers import SentenceTransformer

# On charge le modèle d'embedding (Sentence-BERT) une seule fois au démarrage du module.
# C'est un modèle léger et rapide, parfait pour encoder les requêtes utilisateur.
embedder = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')

# Les catégories vues lors de l'entraînement (pour le One-Hot Encoding)
TYPES = ['appartement', 'maison', 'studio', 'villa']
COMMUNES = ['Abobo', 'Adjamé', 'Bingerville', 'Cocody', 'Koumassi', 
            'Marcory', 'Plateau', 'Port-Bouët', 'Treichville', 'Yopougon']

# Les valeurs maximales pour la normalisation (basées sur ton dataset d'entraînement)
PRIX_MAX = 3050000.0
CHAMBRES_MAX = 5.0
SURFACE_MAX = 600.0

def get_ml_model(request: Request):
    """
    Récupère le modèle XGBoost stocké dans app.state.
    C'est la fonction de dépendance utilisée par les routes.
    """
    return request.app.state.ml_model

def _predict_scores_sync(model, query: str, properties: list) -> list:
    """
    Fonction synchrone qui exécute l'inférence.
    Elle est exécutée dans un thread séparé via asyncio.to_thread pour ne pas bloquer l'API.
    """
    if model is None:
        raise RuntimeError("Modèle XGBoost non chargé.")

    # 1. Transformer la requête utilisateur en embedding
    emb_query = embedder.encode(query)

    rows = []
    for p in properties:
        row = {}
        # Ajout de l'embedding (identique pour tous les biens, car c'est la requête)
        for i, v in enumerate(emb_query):
            row[f'emb_{i}'] = v

        # Ajout des features structurées du bien
        row['prix'] = p.prix if p.prix is not None else 0
        row['surface_m2'] = p.surface_m2 if p.surface_m2 is not None else 0
        row['nombre_pieces'] = p.nombre_pieces if p.nombre_pieces is not None else 0
        row['nombre_chambres'] = p.nombre_chambres if p.nombre_chambres is not None else 0
        row['parking'] = p.parking if p.parking is not None else 0

        # Normalisation
        row['prix_norm'] = row['prix'] / PRIX_MAX
        row['chambres_norm'] = row['nombre_chambres'] / CHAMBRES_MAX
        row['surface_norm'] = row['surface_m2'] / SURFACE_MAX

        # One-Hot Encoding pour le type de bien
        for t in TYPES:
            row[f'type_{t}'] = 1 if p.type_bien == t else 0

        # One-Hot Encoding pour la commune
        for c in COMMUNES:
            row[f'commune_{c}'] = 1 if p.commune == c else 0

        rows.append(row)

    # 2. Créer le DataFrame et réordonner les colonnes comme attendu par le modèle
    df = pd.DataFrame(rows)
    expected_features = model.get_booster().feature_names
    df = df[expected_features]

    # 3. Prédire les probabilités (score de pertinence)
    scores = model.predict_proba(df)[:, 1].tolist()
    return scores

async def get_ranking_scores(model, query: str, properties: list) -> list:
    """
    Fonction asynchrone qui exécute l'inférence dans un thread séparé (asyncio.to_thread).
    Cela empêche le blocage de la boucle d'événements de FastAPI.
    """
    return await asyncio.to_thread(_predict_scores_sync, model, query, properties)