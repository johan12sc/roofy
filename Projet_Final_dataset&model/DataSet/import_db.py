import pandas as pd
from sqlalchemy import create_engine

df = pd.read_csv('dataset_4000.csv', encoding='latin-1')

print(f"Ligne dans le CSV : {len(df)}")
print(f"nombre de colonne : {list(df.columns)}")

engine = create_engine('postgresql://postgres:Johan@localhost:5432/homefind')

df.to_sql('properties', engine, if_exists='replace', index=False, chunksize=500)

print(f"{len(df)} annonces importées dans PostgreSQL")

# pour importer les donneé de mon dataset dans ma base cree avec postgresSQL