# app/api/history.py : historique de la personne connectée (recherches et biens consultés)
# Règle d'or : user_id vient TOUJOURS du token (get_current_user), jamais d'un paramètre.
# Chaque requête est filtrée par user_id : on ne peut lire ou effacer que son propre historique.
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth import get_current_user
from app.api.properties import _first_images
from app.db.session import get_db
from app.models.property import Property
from app.models.property_view import PropertyView
from app.models.search_history import SearchHistory
from app.models.search_session import SearchSession
from app.models.user import User
from app.schemas.history import (
    ConversationMessage,
    ConversationResult,
    SearchConversationOut,
    SearchHistoryOut,
    ViewedPropertyOut,
)
from app.schemas.property import PropertySummary
from app.services.history_service import MAX_SEARCHES, MAX_VIEWS, record_view

router = APIRouter(prefix="/history", tags=["Historique"])


# --- Recherches ----------------------------------------------------------------------
# Elles sont enregistrées par POST /search/ (quand la personne est connectée).
@router.get("/searches", response_model=list[SearchHistoryOut])
async def my_searches(
    limit: int = Query(15, ge=1, le=MAX_SEARCHES),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rows = await db.execute(
        select(SearchHistory)
        .where(SearchHistory.user_id == user.id)
        .order_by(SearchHistory.id.desc())
        .limit(limit)
    )
    return [SearchHistoryOut(id=s.id, query=s.query, at=s.created_at) for s in rows.scalars().all()]


# Une recherche avec sa conversation complète (questions, réponses, biens proposés)
@router.get("/searches/{search_id}", response_model=SearchConversationOut)
async def my_search_conversation(
    search_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    row = (
        await db.execute(
            select(SearchHistory).where(SearchHistory.id == search_id, SearchHistory.user_id == user.id)
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Recherche introuvable")

    # Les biens proposés, avec leur photo. Ceux qui ne sont plus en ligne sont laissés de côté.
    stored_messages = list(row.messages or [])
    ids = {r["id"] for m in stored_messages for r in (m.get("results") or [])}
    summaries: dict[int, PropertySummary] = {}
    if ids:
        found = (
            await db.execute(select(Property).where(Property.id.in_(ids), Property.disponible == True))
        ).scalars().all()
        first_image = await _first_images(db, [p.id for p in found])
        summaries = {
            p.id: PropertySummary(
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
            for p in found
        }

    messages = []
    for m in stored_messages:
        results = None
        if m.get("results") is not None:
            results = [
                ConversationResult(property=summaries[r["id"]], score=r["score"])
                for r in m["results"]
                if r["id"] in summaries
            ]
        messages.append(
            ConversationMessage(role=m.get("role", "assistant"), text=m.get("text", ""), results=results, total=m.get("total"))
        )

    # La conversation peut continuer tant que la mémoire de l'IA existe encore pour ce compte
    session_id = None
    if row.session_id:
        session_id = (
            await db.execute(
                select(SearchSession.session_id).where(
                    SearchSession.session_id == row.session_id, SearchSession.user_id == user.id
                )
            )
        ).scalar_one_or_none()

    return SearchConversationOut(
        id=row.id, query=row.query, at=row.created_at, session_id=session_id, messages=messages
    )


@router.delete("/searches/{search_id}")
async def delete_search(
    search_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        delete(SearchHistory).where(SearchHistory.id == search_id, SearchHistory.user_id == user.id)
    )
    await db.commit()
    if result.rowcount == 0:
        raise HTTPException(status_code=404, detail="Recherche introuvable")
    return {"ok": True}


@router.delete("/searches")
async def clear_searches(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await db.execute(delete(SearchHistory).where(SearchHistory.user_id == user.id))
    await db.commit()
    return {"ok": True}


# --- Biens consultés -------------------------------------------------------------------
@router.get("/views", response_model=list[ViewedPropertyOut])
async def my_views(
    limit: int = Query(12, ge=1, le=MAX_VIEWS),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rows = await db.execute(
        select(Property, PropertyView.viewed_at)
        .join(PropertyView, PropertyView.property_id == Property.id)
        .where(PropertyView.user_id == user.id, Property.disponible == True)
        .order_by(PropertyView.viewed_at.desc(), PropertyView.id.desc())
        .limit(limit)
    )
    found = rows.all()
    first_image = await _first_images(db, [p.id for p, _ in found])
    return [
        ViewedPropertyOut(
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
            viewed_at=viewed_at,
        )
        for p, viewed_at in found
    ]


@router.post("/views/{property_id}")
async def add_view(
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
    await record_view(db, user.id, property_id)
    return {"ok": True}


@router.delete("/views")
async def clear_views(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await db.execute(delete(PropertyView).where(PropertyView.user_id == user.id))
    await db.commit()
    return {"ok": True}
