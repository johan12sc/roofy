# reset_pin.py : donne un nouveau code à 4 chiffres à un compte existant.
# À lancer depuis le dossier backend, avec le venv activé :  python reset_pin.py
# Modifie les deux lignes ci-dessous, lance le script, puis SUPPRIME ce fichier.
import asyncio

from sqlalchemy import update

from app.core.security import hash_password
from app.db.session import engine
from app.models.user import User

TELEPHONE = "0700000011"  # numéro du compte, tel qu'enregistré en base
NOUVEAU_CODE = "1234"     # 4 chiffres


async def main():
    async with engine.begin() as conn:
        result = await conn.execute(
            update(User)
            .where(User.telephone == TELEPHONE)
            .values(hashed_password=hash_password(NOUVEAU_CODE))
        )
    print("Comptes modifiés :", result.rowcount)
    await engine.dispose()


asyncio.run(main())