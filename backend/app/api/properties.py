# app/api/properties.py
import re
from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import APIRouter, Depends, File, Header, HTTPException, Query, UploadFile
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth import get_current_user
from app.core.security import decode_access_token
from app.core.storage import (
    MAX_IMAGES_PER_PROPERTY,
    delete_image_file,
    delete_property_files,
    save_property_image,
)
from app.db.session import get_db
from app.models.favorite import Favorite
from app.models.property import Property
from app.models.property_event import PropertyEvent
from app.models.property_image import PropertyImage
from app.models.user import User
from app.schemas.stats import (
    DailyPoint,
    EventIn,
    EventOut,
    OwnerStatsResponse,
    PropertyStats,
    PropertyStatsDetail,
)
from app.schemas.property import (
    CommuneCount,
    MyPropertyDetail,
    MyPropertySummary,
    PropertyCreateOwner,
    PropertyDetail,
    PropertyImageOut,
    PropertyListResponse,
    PropertySummary,
    PropertyUpdateOwner,
)

router = APIRouter(prefix="/properties", tags=["Biens"])

# Comme get_current_user, mais sans erreur quand il n'y a pas de token
oauth2_optional = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)


def _conditions(type_bien: Optional[str], commune: Optional[str]):
    """Filtres communs : biens disponibles, avec type et commune optionnels."""
    conditions = [Property.disponible == True]
    if type_bien:
        conditions.append(Property.type_bien == type_bien.lower())
    if commune:
        conditions.append(Property.commune == commune)
    return conditions


async def require_owner(user: User = Depends(get_current_user)) -> User:
    """Réserve une route aux comptes propriétaires."""
    if user.role != "proprietaire":
        raise HTTPException(status_code=403, detail="Réservé aux propriétaires")
    return user


async def optional_user(
    token: Optional[str] = Depends(oauth2_optional),
    db: AsyncSession = Depends(get_db),
) -> Optional[User]:
    """La personne connectée, ou None si on ne la connaît pas (visiteur)."""
    if not token:
        return None
    payload = decode_access_token(token)
    sub = payload.get("sub") if payload else None
    if not sub or not str(sub).isdigit():
        return None
    result = await db.execute(select(User).where(User.id == int(sub)))
    return result.scalar_one_or_none()


async def _get_owned_property(db: AsyncSession, property_id: int, owner: User) -> Property:
    """Le bien demandé, à condition qu'il appartienne à ce propriétaire."""
    result = await db.execute(select(Property).where(Property.id == property_id))
    p = result.scalar_one_or_none()
    if p is None:
        raise HTTPException(status_code=404, detail="Bien introuvable")
    if p.owner_id != owner.id:
        raise HTTPException(status_code=403, detail="Ce bien ne vous appartient pas")
    return p


async def _first_images(db: AsyncSession, ids: list[int]) -> dict[int, str]:
    """Première photo de chaque bien de la liste."""
    first: dict[int, str] = {}
    if ids:
        rows = await db.execute(
            select(PropertyImage.property_id, PropertyImage.url)
            .where(PropertyImage.property_id.in_(ids))
            .order_by(PropertyImage.position, PropertyImage.id)
        )
        for property_id, url in rows.all():
            first.setdefault(property_id, url)
    return first


async def _my_detail(db: AsyncSession, p: Property) -> MyPropertyDetail:
    rows = await db.execute(
        select(PropertyImage)
        .where(PropertyImage.property_id == p.id)
        .order_by(PropertyImage.position, PropertyImage.id)
    )
    images = rows.scalars().all()
    return MyPropertyDetail(
        id=p.id,
        titre=p.titre,
        transaction=p.transaction,
        type_bien=p.type_bien,
        commune=p.commune,
        quartier=p.quartier,
        prix=p.prix,
        frequence_prix=p.frequence_prix,
        surface_m2=p.surface_m2,
        nombre_pieces=p.nombre_pieces,
        nombre_chambres=p.nombre_chambres,
        parking=p.parking,
        description=p.description,
        images=[i.url for i in images],
        disponible=p.disponible,
        photos=[PropertyImageOut(id=i.id, url=i.url, position=i.position) for i in images],
        latitude=p.latitude,
        longitude=p.longitude,
    )


@router.get("/", response_model=PropertyListResponse)
async def list_properties(
    type_bien: Optional[str] = None,
    commune: Optional[str] = None,
    limit: int = Query(20, ge=1, le=50),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    conditions = _conditions(type_bien, commune)

    total = (
        await db.execute(select(func.count()).select_from(Property).where(*conditions))
    ).scalar_one()

    result = await db.execute(
        select(Property)
        .where(*conditions)
        .order_by(Property.id.desc())
        .limit(limit)
        .offset(offset)
    )
    properties = result.scalars().all()

    first_image = await _first_images(db, [p.id for p in properties])

    items = [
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
    return PropertyListResponse(total=total, items=items)


# Publier un bien (propriétaires uniquement). Les photos s'envoient ensuite,
# une par une, avec POST /properties/{id}/images.
@router.post("/", response_model=PropertyDetail, status_code=201)
async def create_property(
    data: PropertyCreateOwner,
    owner: User = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
):
    p = Property(
        transaction="location",
        type_bien=data.type_bien,
        commune=data.commune,
        quartier=data.quartier,
        prix=data.prix,
        frequence_prix="mois",
        surface_m2=data.surface_m2,
        nombre_pieces=data.nombre_pieces,
        nombre_chambres=data.nombre_chambres,
        parking=1 if data.parking else 0,
        titre=data.titre,
        description=data.description,
        owner_id=owner.id,
        disponible=True,
        latitude=data.latitude,
        longitude=data.longitude,
    )
    db.add(p)
    await db.commit()
    await db.refresh(p)

    return PropertyDetail(
        id=p.id,
        titre=p.titre,
        transaction=p.transaction,
        type_bien=p.type_bien,
        commune=p.commune,
        quartier=p.quartier,
        prix=p.prix,
        frequence_prix=p.frequence_prix,
        surface_m2=p.surface_m2,
        nombre_pieces=p.nombre_pieces,
        nombre_chambres=p.nombre_chambres,
        parking=p.parking,
        description=p.description,
        images=[],
    )


# IMPORTANT : "/communes", "/mine", "/mine/{id}" et "/by-ids" doivent rester
# AVANT la route "/{property_id}"
@router.get("/communes", response_model=list[CommuneCount])
async def list_communes(
    type_bien: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    conditions = _conditions(type_bien, None)
    conditions.append(Property.commune.is_not(None))

    result = await db.execute(
        select(Property.commune, func.count().label("count"))
        .where(*conditions)
        .group_by(Property.commune)
        .order_by(func.count().desc())
    )
    return [CommuneCount(commune=c, count=n) for c, n in result.all()]


# Les biens du propriétaire connecté (disponibles ou non)
@router.get("/mine", response_model=list[MyPropertySummary])
async def my_properties(
    owner: User = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Property).where(Property.owner_id == owner.id).order_by(Property.id.desc())
    )
    properties = result.scalars().all()
    first_image = await _first_images(db, [p.id for p in properties])

    return [
        MyPropertySummary(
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
            disponible=p.disponible,
            latitude=p.latitude,
            longitude=p.longitude,
        )
        for p in properties
    ]


# --- Statistiques ----------------------------------------------------------------------
_VIEW = PropertyEvent.kind == "view"
_CONTACT = PropertyEvent.kind.in_(("call", "whatsapp"))


def _aggregates():
    """Vues, vues uniques, contacts, personnes ayant contacté."""
    return (
        func.count().filter(_VIEW),
        func.count(PropertyEvent.viewer_key.distinct()).filter(_VIEW),
        func.count().filter(_CONTACT),
        func.count(PropertyEvent.viewer_key.distinct()).filter(_CONTACT),
    )


async def _favorite_counts(db: AsyncSession, ids: list[int]) -> dict[int, int]:
    """Nombre de personnes qui ont mis chaque bien en favori."""
    if not ids:
        return {}
    rows = await db.execute(
        select(Favorite.property_id, func.count())
        .where(Favorite.property_id.in_(ids))
        .group_by(Favorite.property_id)
    )
    return {pid: n for pid, n in rows.all()}


def _rate(unique_contacts: int, unique_views: int) -> Optional[float]:
    if unique_views <= 0:
        return None
    return round(100 * unique_contacts / unique_views, 1)


# IMPORTANT : "/mine/stats" doit rester AVANT "/mine/{property_id}"
@router.get("/mine/stats", response_model=OwnerStatsResponse)
async def my_stats(
    owner: User = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
):
    ids = (
        await db.execute(select(Property.id).where(Property.owner_id == owner.id))
    ).scalars().all()
    if not ids:
        return OwnerStatsResponse(totals=PropertyStats(property_id=0), items=[])

    rows = await db.execute(
        select(PropertyEvent.property_id, *_aggregates())
        .where(PropertyEvent.property_id.in_(ids))
        .group_by(PropertyEvent.property_id)
    )
    by_property: dict[int, PropertyStats] = {}
    for pid, views, unique_views, contacts, unique_contacts in rows.all():
        by_property[pid] = PropertyStats(
            property_id=pid,
            views=views,
            unique_views=unique_views,
            contacts=contacts,
            unique_contacts=unique_contacts,
            conversion_rate=_rate(unique_contacts, unique_views),
        )

    # Totaux : les personnes sont comptées une seule fois, même si elles ont vu plusieurs biens
    views, unique_views, contacts, unique_contacts = (
        await db.execute(
            select(*_aggregates()).where(PropertyEvent.property_id.in_(ids))
        )
    ).one()
    totals = PropertyStats(
        property_id=0,
        views=views,
        unique_views=unique_views,
        contacts=contacts,
        unique_contacts=unique_contacts,
        conversion_rate=_rate(unique_contacts, unique_views),
    )
    favorites = await _favorite_counts(db, ids)
    items = []
    for i in ids:
        item = by_property.get(i, PropertyStats(property_id=i))
        item.favorites = favorites.get(i, 0)
        items.append(item)
    totals.favorites = sum(favorites.values())
    return OwnerStatsResponse(totals=totals, items=items)


# Statistiques détaillées d'un bien : totaux et courbe par jour
@router.get("/mine/{property_id}/stats", response_model=PropertyStatsDetail)
async def my_property_stats(
    property_id: int,
    days: int = Query(30, ge=7, le=90),
    owner: User = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
):
    await _get_owned_property(db, property_id, owner)

    views, unique_views, contacts, unique_contacts = (
        await db.execute(
            select(*_aggregates()).where(PropertyEvent.property_id == property_id)
        )
    ).one()

    # Courbe : un point par jour, y compris les jours sans activité
    today = datetime.now(timezone.utc).date()
    first_day = today - timedelta(days=days - 1)
    start = datetime(first_day.year, first_day.month, first_day.day, tzinfo=timezone.utc)
    day = func.date(func.timezone("UTC", PropertyEvent.created_at))
    rows = await db.execute(
        select(day, func.count().filter(_VIEW), func.count().filter(_CONTACT))
        .where(PropertyEvent.property_id == property_id, PropertyEvent.created_at >= start)
        .group_by(day)
    )
    per_day = {d.isoformat(): (v, c) for d, v, c in rows.all()}
    daily = []
    for i in range(days):
        d = (first_day + timedelta(days=i)).isoformat()
        v, c = per_day.get(d, (0, 0))
        daily.append(DailyPoint(date=d, views=v, contacts=c))

    favorites = (await _favorite_counts(db, [property_id])).get(property_id, 0)

    return PropertyStatsDetail(
        property_id=property_id,
        favorites=favorites,
        views=views,
        unique_views=unique_views,
        contacts=contacts,
        unique_contacts=unique_contacts,
        conversion_rate=_rate(unique_contacts, unique_views),
        days=days,
        daily=daily,
    )


# Un de mes biens, même s'il est marqué indisponible, avec l'identifiant de ses photos
@router.get("/mine/{property_id}", response_model=MyPropertyDetail)
async def my_property(
    property_id: int,
    owner: User = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
):
    p = await _get_owned_property(db, property_id, owner)
    return await _my_detail(db, p)


# Résumés (avec la première photo) d'une liste de biens : utilisé par le chat IA
# pour afficher les résultats de recherche avec leurs photos.
# Exemple : GET /properties/by-ids?ids=12,45,78
@router.get("/by-ids", response_model=list[PropertySummary])
async def properties_by_ids(
    ids: str = Query(..., description="Identifiants séparés par des virgules"),
    db: AsyncSession = Depends(get_db),
):
    try:
        wanted = [int(x) for x in ids.split(",") if x.strip()][:50]
    except ValueError:
        raise HTTPException(status_code=400, detail="Identifiants invalides")
    if not wanted:
        return []

    result = await db.execute(select(Property).where(Property.id.in_(wanted)))
    found = {p.id: p for p in result.scalars().all()}
    first_image = await _first_images(db, list(found))

    # On garde l'ordre demandé (celui du classement IA)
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
        for p in (found[i] for i in wanted if i in found)
    ]


@router.get("/{property_id}", response_model=PropertyDetail)
async def get_property(
    property_id: int,
    db: AsyncSession = Depends(get_db),
    viewer: Optional[User] = Depends(optional_user),
):
    result = await db.execute(
        select(Property).where(Property.id == property_id, Property.disponible == True)
    )
    p = result.scalar_one_or_none()
    if p is None:
        raise HTTPException(status_code=404, detail="Bien introuvable")

    rows = await db.execute(
        select(PropertyImage.url)
        .where(PropertyImage.property_id == p.id)
        .order_by(PropertyImage.position, PropertyImage.id)
    )
    images = [url for (url,) in rows.all()]

    # Contact : seuls les biens publiés par un propriétaire inscrit en ont un.
    # Le nom et le numéro ne sont donnés qu'aux personnes connectées.
    has_contact = False
    owner_name: Optional[str] = None
    contact_phone: Optional[str] = None
    if p.owner_id is not None:
        owner = (
            await db.execute(
                select(User).where(User.id == p.owner_id, User.is_active == True)
            )
        ).scalar_one_or_none()
        if owner is not None and owner.telephone:
            has_contact = True
            if viewer is not None:
                owner_name = owner.full_name
                contact_phone = owner.telephone

    return PropertyDetail(
        id=p.id,
        titre=p.titre,
        transaction=p.transaction,
        type_bien=p.type_bien,
        commune=p.commune,
        quartier=p.quartier,
        prix=p.prix,
        frequence_prix=p.frequence_prix,
        surface_m2=p.surface_m2,
        nombre_pieces=p.nombre_pieces,
        nombre_chambres=p.nombre_chambres,
        parking=p.parking,
        description=p.description,
        images=images,
        has_contact=has_contact,
        owner_name=owner_name,
        contact_phone=contact_phone,
    )


# Modifier un bien (ou le marquer indisponible : disponible = false)
@router.patch("/{property_id}", response_model=MyPropertyDetail)
async def update_property(
    property_id: int,
    data: PropertyUpdateOwner,
    owner: User = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
):
    p = await _get_owned_property(db, property_id, owner)

    changes = data.model_dump(exclude_unset=True)
    if "parking" in changes:
        changes["parking"] = 1 if changes["parking"] else 0
    for field, value in changes.items():
        setattr(p, field, value)

    await db.commit()
    await db.refresh(p)
    return await _my_detail(db, p)


# Supprimer un bien et ses photos
@router.delete("/{property_id}")
async def delete_property(
    property_id: int,
    owner: User = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
):
    p = await _get_owned_property(db, property_id, owner)
    try:
        # Les favoris des chercheurs n'ont pas de suppression automatique : on les retire d'abord
        await db.execute(delete(Favorite).where(Favorite.property_id == property_id))
        await db.delete(p)
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Ce bien ne peut pas être supprimé car il est lié à d'autres données. "
            "Marquez-le comme indisponible à la place.",
        )
    delete_property_files(property_id)
    return {"ok": True}


# Ajouter UNE photo à un bien (le mobile les envoie une par une)
@router.post("/{property_id}/images", response_model=PropertyImageOut, status_code=201)
async def upload_property_image(
    property_id: int,
    file: UploadFile = File(...),
    owner: User = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
):
    await _get_owned_property(db, property_id, owner)

    count = (
        await db.execute(
            select(func.count())
            .select_from(PropertyImage)
            .where(PropertyImage.property_id == property_id)
        )
    ).scalar_one()
    if count >= MAX_IMAGES_PER_PROPERTY:
        raise HTTPException(
            status_code=400,
            detail=f"Maximum {MAX_IMAGES_PER_PROPERTY} photos par bien",
        )

    url = await save_property_image(property_id, file)

    # La nouvelle photo passe après toutes les autres, même si certaines ont été supprimées
    last_position = (
        await db.execute(
            select(func.max(PropertyImage.position)).where(
                PropertyImage.property_id == property_id
            )
        )
    ).scalar_one()
    position = 0 if last_position is None else last_position + 1

    image = PropertyImage(property_id=property_id, url=url, position=position)
    db.add(image)
    await db.commit()
    await db.refresh(image)
    return PropertyImageOut(id=image.id, url=image.url, position=image.position)


# Supprimer une photo d'un bien
@router.delete("/{property_id}/images/{image_id}")
async def delete_property_image(
    property_id: int,
    image_id: int,
    owner: User = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
):
    await _get_owned_property(db, property_id, owner)

    result = await db.execute(
        select(PropertyImage).where(
            PropertyImage.id == image_id, PropertyImage.property_id == property_id
        )
    )
    image = result.scalar_one_or_none()
    if image is None:
        raise HTTPException(status_code=404, detail="Photo introuvable")

    url = image.url
    await db.delete(image)
    await db.commit()
    delete_image_file(url)
    return {"ok": True}


# Enregistrer qu'une personne a vu une annonce ou appuyé sur Appeler / WhatsApp.
# Les vues de la même personne sont comptées une seule fois par tranche de 30 minutes.
@router.post("/{property_id}/events", response_model=EventOut)
async def record_event(
    property_id: int,
    data: EventIn,
    x_device_id: Optional[str] = Header(default=None),
    viewer: Optional[User] = Depends(optional_user),
    db: AsyncSession = Depends(get_db),
):
    row = (
        await db.execute(select(Property.owner_id).where(Property.id == property_id))
    ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Bien introuvable")
    owner_id = row[0]

    # Qui regarde ? Le compte s'il est connecté, sinon l'identifiant de l'appareil.
    if viewer is not None:
        if owner_id == viewer.id:
            return EventOut(counted=False)  # le propriétaire ne compte pas dans ses chiffres
        viewer_key = f"u:{viewer.id}"
    elif x_device_id and re.fullmatch(r"[A-Za-z0-9\-]{8,64}", x_device_id):
        viewer_key = f"d:{x_device_id}"
    else:
        return EventOut(counted=False)

    if data.kind == "view":
        since = datetime.now(timezone.utc) - timedelta(minutes=30)
        recent = (
            await db.execute(
                select(func.count())
                .select_from(PropertyEvent)
                .where(
                    PropertyEvent.property_id == property_id,
                    PropertyEvent.kind == "view",
                    PropertyEvent.viewer_key == viewer_key,
                    PropertyEvent.created_at >= since,
                )
            )
        ).scalar_one()
        if recent:
            return EventOut(counted=False)

    db.add(PropertyEvent(property_id=property_id, kind=data.kind, viewer_key=viewer_key))
    await db.commit()
    return EventOut(counted=True)