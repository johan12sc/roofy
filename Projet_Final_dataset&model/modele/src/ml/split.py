import pandas as pd
from sklearn.model_selection import GroupShuffleSplit

df = pd.read_pickle('data/processed/features.pkl')
print(f"Features : {df.shape}")

exclude = ['pertinent', 'recherche', 'bien_id', 'id', 'titre', 'description',
           'url', 'date_collecte', 'embedding', 'frequence_prix', 'transaction',
           'quartier', 'search_id']

X = df.drop(columns=[c for c in exclude if c in df.columns], errors='ignore')
X = X.select_dtypes(include=['number', 'bool'])
y = df['pertinent']
groups = df['bien_id']  # ← split par bien

print(f"X : {X.shape}")
print(f"y : {y.shape}")

# Split par groupe (bien_id)
gss = GroupShuffleSplit(n_splits=1, test_size=0.3, random_state=42)
train_idx, test_idx = next(gss.split(X, y, groups=groups))

X_train = X.iloc[train_idx]
X_test = X.iloc[test_idx]
y_train = y.iloc[train_idx]
y_test = y.iloc[test_idx]

print(f"Train : {X_train.shape}")
print(f"Test : {X_test.shape}")
print(f"Biens uniques train : {groups.iloc[train_idx].nunique()}")
print(f"Biens uniques test : {groups.iloc[test_idx].nunique()}")

# Vérifier qu'aucun bien n'est dans les deux
train_biens = set(groups.iloc[train_idx])
test_biens = set(groups.iloc[test_idx])
overlap = train_biens & test_biens
print(f"Biens en commun : {len(overlap)}")

X_train.to_pickle('data/processed/X_train.pkl')
X_test.to_pickle('data/processed/X_test.pkl')
y_train.to_pickle('data/processed/y_train.pkl')
y_test.to_pickle('data/processed/y_test.pkl')

print("Fichiers sauvegardés")