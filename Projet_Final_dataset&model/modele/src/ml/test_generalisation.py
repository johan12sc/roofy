import joblib
import pandas as pd
from sentence_transformers import SentenceTransformer
from sqlalchemy import create_engine

model = joblib.load('models/xgb_model.pkl')
embedder = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')
engine = create_engine('postgresql://postgres:Johan@localhost:5432/homefind')
properties = pd.read_sql("SELECT * FROM properties LIMIT 100", engine)

# Phrases jamais vues
phrases = [
    "chui à la recherche d'un appart pas cher à cocody",
    "je veux un studio à yop budget 100k",
    "besoin d'une maison 3 chambres Angré pas trop chère",
    "un 2 pièces à Marcory max 400000",
    "grande villa riviera avec jardin"
]

for phrase in phrases:
    emb = embedder.encode(phrase)
    # Comparer avec les biens (simplifié)
    print(f"\nRecherche : {phrase}")
    print("Top 3 biens :")
    # Ici on utiliserait le vrai pipeline de features
    print("  → (classement à implémenter)")