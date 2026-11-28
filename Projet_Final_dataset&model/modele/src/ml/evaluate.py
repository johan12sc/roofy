import pandas as pd
import numpy as np
import joblib
from sklearn.metrics import ndcg_score
import time

start = time.time()

df = pd.read_pickle('data/processed/features.pkl')
model = joblib.load('models/xgb_model.pkl')

print(f"Modèle : {type(model).__name__}")
print(f"Paires : {len(df)}")

exclude = ['pertinent', 'recherche', 'bien_id', 'id', 'titre', 'description',
           'url', 'date_collecte', 'embedding', 'frequence_prix', 'transaction',
           'quartier', 'search_id']

X = df.drop(columns=[c for c in exclude if c in df.columns], errors='ignore')
X = X.select_dtypes(include=['number', 'bool'])

print("Prédictions...")
df['score'] = model.predict_proba(X)[:, 1]

print("\n=== Évaluation ===")

grouped = df.groupby('search_id')

precisions = []
mrrs = []
ndcgs = []

for sid, group in grouped:
    subset = group.sort_values('score', ascending=False)
    y_true = subset['pertinent'].values
    y_score = subset['score'].values
    
    precisions.append(y_true[0])
    
    idx_pertinent = np.where(y_true == 1)[0]
    if len(idx_pertinent) > 0:
        mrrs.append(1 / (idx_pertinent[0] + 1))
    else:
        mrrs.append(0)
    
    if y_true.sum() > 0:
        ndcgs.append(ndcg_score([y_true], [y_score], k=4))

print(f"Précision@1 : {np.mean(precisions):.4f}")
print(f"MRR         : {np.mean(mrrs):.4f}")
print(f"NDCG@4      : {np.mean(ndcgs):.4f}")

print(f"\nTemps : {time.time() - start:.1f}s")