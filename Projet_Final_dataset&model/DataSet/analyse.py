import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from sqlalchemy import create_engine

sns.set_style('whitegrid')
engine = create_engine('postgresql://postgres:Johan@localhost:5432/homefind')

df = pd.read_sql("SELECT * FROM properties", engine)
print(df.shape)
print(df.head())

# le prix moyen par les diferentes communes 

prix_commune = df.groupby('commune')['prix'].mean().sort_values(ascending=False)
prix_commune.plot(kind='bar', figsize=(12, 6), color='steelblue')
plt.title('Prix moyen par commune')
plt.ylabel('Prix (FCFA)')
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig('data/figures/prix_par_commune.png', dpi=150)
plt.show()

# Repartitions des types 

df['type_bien'].value_counts().plot(kind='pie', autopct='%1.1f%%', figsize=(8, 8))
plt.title('Répartition des types de biens')
plt.ylabel('')
plt.savefig('data/figures/repartition_types.png', dpi=150)
plt.show()

# Distribution des diff prix

plt.figure(figsize=(12, 6))
sns.histplot(df['prix'], bins=50, kde=True)
plt.title('Distribution des prix')
plt.xlabel('Prix (FCFA)')
plt.savefig('data/figures/distribution_prix.png', dpi=150)
plt.show()

# Nombre d'annonces par commune

df['commune'].value_counts().plot(kind='bar', figsize=(12, 6), color='coral')
plt.title("Nombre d'annonces par commune")
plt.ylabel("Nombre d'annonces")
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig('data/figures/annonces_par_commune.png', dpi=150)
plt.show()

# Surface moyenne par type

surface_type = df.groupby('type_bien')['surface_m2'].mean()
surface_type.plot(kind='bar', figsize=(10, 6), color='green')
plt.title('Surface moyenne par type')
plt.ylabel('Surface (m²)')
plt.savefig('data/figures/surface_par_type.png', dpi=150)
plt.show()

# Prix vs surface

plt.figure(figsize=(12, 6))
sns.scatterplot(data=df, x='surface_m2', y='prix', hue='type_bien', alpha=0.6)
plt.title('Prix vs Surface')
plt.xlabel('Surface (m²)')
plt.ylabel('Prix (FCFA)')
plt.savefig('data/figures/prix_vs_surface.png', dpi=150)
plt.show()

print("Graphiques sauvegardés dans data/figures/")


# ce script sert a analyser les données et produit des figures explicites