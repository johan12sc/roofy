# app/api/favorites.py : biens mis en favori par l'utilisateur connecté
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth import get_current_user
from app.api.properties import _first_images
from app.db.session import get_db
from app.models.favorite import Favorite
from app.models.property import Property
from app.models.user import User
from app.schemas.property import PropertySummary

router = APIRouter(prefix="/favorites", tags=["Favoris"])


# Seulement les identifiants : l'app s'en sert pour dessiner les cœurs
@router.get("/ids", response_model=list[int])
async def favorite_ids(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rows = await db.execute(select(Favorite.property_id).where(Favorite.user_id == user.id))
    return list(rows.scalars().all())


# La liste complète, du plus récent au plus ancien (biens encore disponibles seulement)
@router.get("/", response_model=list[PropertySummary])
async def my_favorites(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Property)
        .join(Favorite, Favorite.property_id == Property.id)
        .where(Favorite.user_id == user.id, Property.disponible == True)
        .order_by(Favorite.created_at.desc())
    )
    properties = result.scalars().all()
    first_image = await _first_images(db, [p.id for p in properties])

    return [
        PropertySummary(
            id=p.id,
            titre=p.titre,
            type_bien=p.type_bien,
            commune=p.commune,
            quartier=p.quartier,
            prix=p.prix,
            frequence_prix=p.frequence_prix,
            nombre_chambres=p.nombre_chambres,
            surface_m2=p.surface_m2,
            image_url=first_image.get(p.id),
        )
        for p in properties
    ]


# Ajouter un favori (sans effet s'il y est déjà)
@router.post("/{property_id}")
async def add_favorite(
    property_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    exists = (
        await db.execute(
            select(Property.id).where(Property.id == property_id, Property.disponible == True)
        )
    ).first()
    if exists is None:
        raise HTTPException(status_code=404, detail="Bien introuvable")

    await db.execute(
        pg_insert(Favorite)
        .values(user_id=user.id, property_id=property_id)
        .on_conflict_do_nothing()
    )
    await db.commit()
    return {"favorite": True}


# Retirer un favori (sans effet s'il n'y est pas)
@router.delete("/{property_id}")
async def remove_favorite(
    property_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await db.execute(
        delete(Favorite).where(Favorite.user_id == user.id, Favorite.property_id == property_id)
    )
    await db.commit()
    return {"favorite": False}