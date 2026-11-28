# vider_base.py
# Vide TOUTES les données de la base (biens, photos, comptes, favoris, historiques,
# gestion locative) pour repartir sur une base propre.
# La structure des tables et le modèle d'IA (app/ml_models/xgb_model.pkl) ne sont PAS touchés.
#
# Utilisation (dans backend/) :  python vider_base.py --oui
# Conseil : faites d'abord une sauvegarde avec pg_dump (voir sauvegardes/).
import asyncio
import os
import shutil
import sys
from pathlib import Path

import asyncpg
from dotenv import load_dotenv

load_dotenv(".env")

# Les fichiers rangés sur le disque (photos des biens, signatures des reçus).
DOSSIERS = [Path("uploads") / "properties", Path(os.getenv("PRIVATE_DIR", "private")) / "signatures"]


async def main() -> None:
    url = os.environ["DATABASE_URL"].replace("postgresql+asyncpg", "postgresql")
    conn = await asyncpg.connect(url)
    tables = [r["tablename"] for r in await conn.fetch(
        "SELECT tablename FROM pg_tables WHERE schemaname = 'public'"
    )]
    # TRUNCATE ... CASCADE vide toutes les tables d'un coup, dans le bon ordre ;
    # RESTART IDENTITY fait repartir les numéros (id) à 1.
    liste = ", ".join(f'"{t}"' for t in tables)
    await conn.execute(f"TRUNCATE {liste} RESTART IDENTITY CASCADE")
    for t in sorted(tables):
        print(f"  {t:<16} {await conn.fetchval(f'SELECT count(*) FROM "{t}"')} ligne(s)")
    await conn.close()

    for dossier in DOSSIERS:
        if dossier.is_dir():
            shutil.rmtree(dossier)
        dossier.mkdir(parents=True, exist_ok=True)
        print(f"  dossier {dossier} vidé")


if __name__ == "__main__":
    if "--oui" not in sys.argv:
        print("Ce script efface toutes les données. Relancez avec :  python vider_base.py --oui")
        sys.exit(1)
    asyncio.run(main())
    print("Base vide. Le modèle d'IA est intact : créez vos comptes et publiez vos biens.")
