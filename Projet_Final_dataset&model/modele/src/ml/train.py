import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from xgboost import XGBClassifier
from sklearn.metrics import classification_report, accuracy_score, f1_score
import joblib
import os

os.makedirs('models', exist_ok=True)

X_train = pd.read_pickle('data/processed/X_train.pkl')
X_test = pd.read_pickle('data/processed/X_test.pkl')
y_train = pd.read_pickle('data/processed/y_train.pkl')
y_test = pd.read_pickle('data/processed/y_test.pkl')

# Random Forest
print("=== Random Forest ===")
rf = RandomForestClassifier(n_estimators=100, random_state=42, n_jobs=-1)
rf.fit(X_train, y_train)
y_pred_rf = rf.predict(X_test)
print(f"Accuracy : {accuracy_score(y_test, y_pred_rf):.4f}")
print(f"F1 : {f1_score(y_test, y_pred_rf):.4f}")
print(classification_report(y_test, y_pred_rf))

# XGBoost
print("=== XGBoost ===")
xgb = XGBClassifier(n_estimators=100, random_state=42, eval_metric='logloss', n_jobs=-1)
xgb.fit(X_train, y_train)
y_pred_xgb = xgb.predict(X_test)
print(f"Accuracy : {accuracy_score(y_test, y_pred_xgb):.4f}")
print(f"F1 : {f1_score(y_test, y_pred_xgb):.4f}")
print(classification_report(y_test, y_pred_xgb))

# Sauvegarder le meilleur
joblib.dump(xgb, 'models/xgb_model.pkl')
print("Modèle sauvegardé dans models/xgb_model.pkl")