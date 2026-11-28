import pandas as pd
import numpy as np
from sentence_transformers import SentenceTransformer
from sqlalchemy import create_engine
import time

start = time.time()

# Charger les paires et les biens
pairs = pd.read_csv('data/processed/pairs.csv', encoding='utf-8')
print(f"Paires : {len(pairs)}")

engine = create_engine('postgresql://postgres:Johan@localhost:5432/homefind')
properties = pd.read_sql("SELECT * FROM properties", engine)
print(f"Biens : {len(properties)}")

# Fusionner
df = pairs.merge(properties, left_on='bien_id', right_on='id', how='left')
print(f"Paires fusionnées : {len(df)}")

# Embeddings par LOT (batch)
print("Génération des embeddings (batch)...")
model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')

# Liste unique des recherches (beaucoup plus rapide)
recherches_uniques = df['recherche'].unique().tolist()
print(f"Recherches uniques : {len(recherches_uniques)}")

# Encoder en batch
embeddings = model.encode(
    recherches_uniques,
    batch_size=64,
    show_progress_bar=True,
    convert_to_numpy=True
)
print(f"Embeddings générés : {embeddings.shape}")

# Mapping recherche → embedding
emb_dict = {rech: emb for rech, emb in zip(recherches_uniques, embeddings)}

# Appliquer à chaque ligne
emb_df = pd.DataFrame(
    [emb_dict[r] for r in df['recherche']],
    index=df.index
)
emb_df.columns = [f'emb_{i}' for i in range(emb_df.shape[1])]
df = pd.concat([df, emb_df], axis=1)
print(f"Embeddings ajoutés : {emb_df.shape}")

# Features structurées
df['prix_norm'] = df['prix'] / df['prix'].max()
df['chambres_norm'] = df['nombre_chambres'] / df['nombre_chambres'].max()
df['surface_norm'] = df['surface_m2'] / df['surface_m2'].max()

# Encodage catégoriel
df = pd.get_dummies(df, columns=['type_bien', 'commune'], prefix=['type', 'commune'])

# Sauvegarder
df.to_pickle('data/processed/features.pkl')
print(f"Features créées : {df.shape}")
print(f"Temps total : {time.time() - start:.1f} secondes")