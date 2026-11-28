# app/api/gestion.py
# Gestion locative, utilisée par l'application desktop du propriétaire :
# immeubles, logements, locataires, locations, paiements, reçus et rapports.
# Toutes les routes /gestion sont réservées au propriétaire connecté et ne touchent
# qu'à SES données (owner_id). Seul le lien public d'un reçu (/recus/<clé>.pdf) est ouvert,
# protégé par une clé aléatoire impossible à deviner.
import os
import secrets
from datetime import date
from typing import Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.properties import require_owner
from app.db.session import get_db
from app.models.gestion import Building, Lease, OwnerProfile, Payment, Tenant, Unit
from app.models.property import Property
from app.models.user import User
from app.schemas.gestion import (
    BuildingIn,
    BuildingOut,
    BuildingUpdate,
    CurrentLease,
    LeaseEnd,
    LeaseIn,
    LeaseOut,
    MonthLine,
    MonthReport,
    MonthTotals,
    PaymentIn,
    PaymentOut,
    ProfileIn,
    ProfileOut,
    TenantIn,
    TenantOut,
    TenantUpdate,
    UnitIn,
    UnitOut,
    UnitUpdate,
    YearMonth,
    YearReport,
)
from app.services.gestion_service import (
    LeaseTerms,
    add_months,
    amount_due,
    arrears,
    covered_by_advance,
    format_fcfa,
    format_periode,
    is_active,
    month_start,
    month_status,
    parse_periode,
    periode_label,
    whatsapp_number,
)
from app.services.receipt_pdf import SIGNATURES_DIR, ReceiptData, build_receipt

router = APIRouter(prefix="/gestion", tags=["Gestion locative"])
public_router = APIRouter(tags=["Reçus"])

MAX_SIGNATURE_BYTES = 1 * 1024 * 1024  # 1 Mo


# =========================================================================================
# Outils communs
# =========================================================================================
async def _owned(db: AsyncSession, model, item_id: int, owner: User, label: str):
    """L'élément demandé, à condition qu'il appartienne à ce propriétaire (sinon 404)."""
    item = await db.get(model, item_id)
    if item is None or item.owner_id != owner.id:
        raise HTTPException(status_code=404, detail=f"{label} introuvable")
    return item


def _terms(lease: Lease) -> LeaseTerms:
    return LeaseTerms(lease.date_debut, lease.date_fin, lease.loyer, lease.avance_mois)


def _today_month() -> date:
    return month_start(date.today())


def _check_periode(value: str) -> date:
    try:
        return parse_periode(value)
    except (ValueError, AttributeError):
        raise HTTPException(status_code=422, detail="Mois invalide (format attendu : 2026-11)")


def _public_base(request: Request) -> str:
    """Adresse publique du serveur, pour les liens envoyés aux locataires.
    En ligne, règle PUBLIC_API_URL (ex. https://api.roofy.ci)."""
    return os.getenv("PUBLIC_API_URL", str(request.base_url)).rstrip("/")


async def _units_by_id(db: AsyncSession, owner: User) -> dict[int, tuple[Unit, Building]]:
    rows = await db.execute(
        select(Unit, Building)
        .join(Building, Building.id == Unit.building_id)
        .where(Unit.owner_id == owner.id)
    )
    return {u.id: (u, b) for u, b in rows.all()}


def _unit_label(unit: Unit, building: Building) -> str:
    return f"{building.nom} · {unit.nom}"


async def _paid_by_lease_month(
    db: AsyncSession, lease_ids: list[int]
) -> dict[int, dict[date, int]]:
    """{location: {mois: total verse}}"""
    out: dict[int, dict[date, int]] = {i: {} for i in lease_ids}
    if not lease_ids:
        return out
    rows = await db.execute(
        select(Payment.lease_id, Payment.periode, func.sum(Payment.montant))
        .where(Payment.lease_id.in_(lease_ids))
        .group_by(Payment.lease_id, Payment.periode)
    )
    for lease_id, periode, total in rows.all():
        out[lease_id][periode] = int(total)
    return out


async def _active_lease(db: AsyncSession, unit_id: int) -> Optional[Lease]:
    result = await db.execute(
        select(Lease).where(Lease.unit_id == unit_id, Lease.date_fin.is_(None))
    )
    return result.scalars().first()


# =========================================================================================
# Profil affiché sur les reçus (nom, contact, signature)
# =========================================================================================
async def _profile(db: AsyncSession, owner: User) -> OwnerProfile:
    profile = await db.get(OwnerProfile, owner.id)
    if profile is None:
        profile = OwnerProfile(user_id=owner.id)
        db.add(profile)
    return profile


def _profile_out(p: OwnerProfile, owner: User) -> ProfileOut:
    # Tant que rien n'est saisi, le reçu affiche le nom et le numéro du compte : on les montre
    return ProfileOut(
        nom_recu=p.nom_recu or owner.full_name,
        telephone=p.telephone or owner.telephone,
        adresse=p.adresse,
        has_signature=bool(p.signature_path) and (SIGNATURES_DIR / p.signature_path).is_file(),
    )


@router.get("/profil", response_model=ProfileOut)
async def get_profile(owner: User = Depends(require_owner), db: AsyncSession = Depends(get_db)):
    profile = await db.get(OwnerProfile, owner.id)
    if profile is None:
        return ProfileOut(nom_recu=owner.full_name, telephone=owner.telephone)
    return _profile_out(profile, owner)


@router.put("/profil", response_model=ProfileOut)
async def update_profile(
    data: ProfileIn, owner: User = Depends(require_owner), db: AsyncSession = Depends(get_db)
):
    profile = await _profile(db, owner)
    profile.nom_recu = data.nom_recu
    profile.telephone = data.telephone
    profile.adresse = data.adresse
    await db.commit()
    return _profile_out(profile, owner)


@router.post("/profil/signature", response_model=ProfileOut)
async def upload_signature(
    file: UploadFile = File(...),
    owner: User = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
):
    data = await file.read(MAX_SIGNATURE_BYTES + 1)
    if len(data) > MAX_SIGNATURE_BYTES:
        raise HTTPException(status_code=413, detail="Image trop lourde (1 Mo maximum)")
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        ext = ".png"
    elif data[:3] == b"\xff\xd8\xff":
        ext = ".jpg"
    else:
        raise HTTPException(status_code=400, detail="La signature doit être une image PNG ou JPG")

    SIGNATURES_DIR.mkdir(parents=True, exist_ok=True)
    profile = await _profile(db, owner)
    if profile.signature_path:
        (SIGNATURES_DIR / profile.signature_path).unlink(missing_ok=True)
    name = f"{owner.id}-{secrets.token_hex(6)}{ext}"
    (SIGNATURES_DIR / name).write_bytes(data)
    profile.signature_path = name
    await db.commit()
    return _profile_out(profile, owner)


@router.get("/profil/signature")
async def get_signature(owner: User = Depends(require_owner), db: AsyncSession = Depends(get_db)):
    profile = await db.get(OwnerProfile, owner.id)
    path = SIGNATURES_DIR / profile.signature_path if profile and profile.signature_path else None
    if path is None or not path.is_file():
        raise HTTPException(status_code=404, detail="Aucune signature")
    return FileResponse(path, headers={"Cache-Control": "no-store"})


@router.delete("/profil/signature", response_model=ProfileOut)
async def delete_signature(owner: User = Depends(require_owner), db: AsyncSession = Depends(get_db)):
    profile = await _profile(db, owner)
    if profile.signature_path:
        (SIGNATURES_DIR / profile.signature_path).unlink(missing_ok=True)
        profile.signature_path = None
    await db.commit()
    return _profile_out(profile, owner)


# =========================================================================================
# Immeubles
# =========================================================================================
@router.get("/immeubles", response_model=list[BuildingOut])
async def list_buildings(owner: User = Depends(require_owner), db: AsyncSession = Depends(get_db)):
    buildings = (
        await db.execute(select(Building).where(Building.owner_id == owner.id).order_by(Building.nom))
    ).scalars().all()
    units = (await db.execute(select(Unit).where(Unit.owner_id == owner.id))).scalars().all()
    active = (
        await db.execute(
            select(Lease).where(Lease.owner_id == owner.id, Lease.date_fin.is_(None))
        )
    ).scalars().all()
    active_by_unit = {l.unit_id: l for l in active}

    out = []
    for b in buildings:
        mine = [u for u in units if u.building_id == b.id]
        occupied = [active_by_unit[u.id] for u in mine if u.id in active_by_unit]
        out.append(
            BuildingOut(
                id=b.id, nom=b.nom, commune=b.commune, quartier=b.quartier, adresse=b.adresse,
                nb_logements=len(mine), nb_occupes=len(occupied),
                loyers_mensuels=sum(l.loyer for l in occupied),
            )
        )
    return out


@router.post("/immeubles", response_model=BuildingOut, status_code=201)
async def create_building(
    data: BuildingIn, owner: User = Depends(require_owner), db: AsyncSession = Depends(get_db)
):
    b = Building(owner_id=owner.id, **data.model_dump())
    db.add(b)
    await db.commit()
    await db.refresh(b)
    return BuildingOut(id=b.id, nom=b.nom, commune=b.commune, quartier=b.quartier, adresse=b.adresse)


@router.patch("/immeubles/{building_id}", response_model=BuildingOut)
async def update_building(
    building_id: int,
    data: BuildingUpdate,
    owner: User = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
):
    b = await _owned(db, Building, building_id, owner, "Immeuble")
    for key, value in data.model_dump(exclude_unset=True).items():
        if key == "nom" and value is None:
            continue
        setattr(b, key, value)
    await db.commit()
    return BuildingOut(id=b.id, nom=b.nom, commune=b.commune, quartier=b.quartier, adresse=b.adresse)


@router.delete("/immeubles/{building_id}")
async def delete_building(
    building_id: int, owner: User = Depends(require_owner), db: AsyncSession = Depends(get_db)
):
    b = await _owned(db, Building, building_id, owner, "Immeuble")
    has_leases = await db.scalar(
        select(func.count()).select_from(Lease).join(Unit, Unit.id == Lease.unit_id)
        .where(Unit.building_id == b.id)
    )
    if has_leases:
        raise HTTPException(
            status_code=409,
            detail="Cet immeuble a un historique de locations : il ne peut pas être supprimé.",
        )
    await db.delete(b)
    await db.commit()
    return {"ok": True}


# =========================================================================================
# Logements
# =========================================================================================
async def _unit_out(db: AsyncSession, unit: Unit, building: Building) -> UnitOut:
    lease = await _active_lease(db, unit.id)
    current = None
    if lease:
        tenant = await db.get(Tenant, lease.tenant_id)
        current = CurrentLease(
            lease_id=lease.id, tenant_id=tenant.id, tenant_nom=tenant.nom,
            tenant_telephone=tenant.telephone, date_debut=lease.date_debut, loyer=lease.loyer,
        )
    online = False
    if unit.property_id:
        p = await db.get(Property, unit.property_id)
        online = bool(p and p.disponible)
    return UnitOut(
        id=unit.id, building_id=building.id, building_nom=building.nom, nom=unit.nom,
        type_bien=unit.type_bien, nombre_chambres=unit.nombre_chambres, loyer=unit.loyer,
        property_id=unit.property_id, annonce_en_ligne=online, location=current,
    )


@router.get("/logements", response_model=list[UnitOut])
async def list_units(
    building_id: Optional[int] = None,
    owner: User = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
):
    units = await _units_by_id(db, owner)
    rows = [
        (u, b) for u, b in units.values() if building_id is None or b.id == building_id
    ]
    rows.sort(key=lambda r: (r[1].nom.lower(), r[0].nom.lower()))
    return [await _unit_out(db, u, b) for u, b in rows]


@router.post("/logements", response_model=UnitOut, status_code=201)
async def create_unit(
    data: UnitIn, owner: User = Depends(require_owner), db: AsyncSession = Depends(get_db)
):
    building = await _owned(db, Building, data.building_id, owner, "Immeuble")
    unit = Unit(owner_id=owner.id, **data.model_dump())
    db.add(unit)
    await db.commit()
    await db.refresh(unit)
    return await _unit_out(db, unit, building)


@router.patch("/logements/{unit_id}", response_model=UnitOut)
async def update_unit(
    unit_id: int,
    data: UnitUpdate,
    owner: User = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
):
    unit = await _owned(db, Unit, unit_id, owner, "Logement")
    for key, value in data.model_dump(exclude_unset=True).items():
        if value is None and key in ("nom", "type_bien", "loyer"):
            continue
        setattr(unit, key, value)
    # Le loyer de l'annonce suit celui du logement
    if data.loyer is not None and unit.property_id:
        p = await db.get(Property, unit.property_id)
        if p:
            p.prix = data.loyer
    await db.commit()
    building = await db.get(Building, unit.building_id)
    return await _unit_out(db, unit, building)


@router.delete("/logements/{unit_id}")
async def delete_unit(
    unit_id: int, owner: User = Depends(require_owner), db: AsyncSession = Depends(get_db)
):
    unit = await _owned(db, Unit, unit_id, owner, "Logement")
    has_leases = await db.scalar(select(func.count()).select_from(Lease).where(Lease.unit_id == unit.id))
    if has_leases:
        raise HTTPException(
            status_code=409,
            detail="Ce logement a un historique de locations : il ne peut pas être supprimé.",
        )
    await db.delete(unit)
    await db.commit()
    return {"ok": True}


@router.post("/logements/{unit_id}/publier", response_model=UnitOut)
async def publish_unit(
    unit_id: int, owner: User = Depends(require_owner), db: AsyncSession = Depends(get_db)
):
    """Met un logement libre en ligne dans l'application : crée l'annonce, ou remet l'ancienne."""
    unit = await _owned(db, Unit, unit_id, owner, "Logement")
    building = await db.get(Building, unit.building_id)
    if await _active_lease(db, unit.id):
        raise HTTPException(status_code=409, detail="Ce logement est occupé : terminez d'abord la location.")

    p = await db.get(Property, unit.property_id) if unit.property_id else None
    if p is None:
        if not building.commune:
            raise HTTPException(
                status_code=422,
                detail="Indiquez la commune de l'immeuble avant de publier une annonce.",
            )
        p = Property(
            transaction="location",
            type_bien=unit.type_bien,
            commune=building.commune,
            quartier=building.quartier,
            prix=unit.loyer,
            frequence_prix="mois",
            nombre_chambres=unit.nombre_chambres,
            parking=0,
            titre=f"{unit.type_bien.capitalize()} à louer, {building.quartier or building.commune}",
            owner_id=owner.id,
            disponible=True,
        )
        db.add(p)
        await db.flush()
        unit.property_id = p.id
    else:
        p.disponible = True
        p.prix = unit.loyer
    await db.commit()
    return await _unit_out(db, unit, building)


# =========================================================================================
# Locataires
# =========================================================================================
async def _tenant_out(
    tenant: Tenant,
    active: Optional[Lease],
    units: dict[int, tuple[Unit, Building]],
    paid: dict[int, dict[date, int]],
    leases: list[Lease],
) -> TenantOut:
    """Le locataire, son logement actuel et tout ce qu'il doit encore (toutes locations)."""
    next_month = add_months(_today_month(), 1)
    reste = sum(arrears(_terms(l), paid.get(l.id, {}), next_month) for l in leases)
    logement = None
    if active and active.unit_id in units:
        logement = _unit_label(*units[active.unit_id])
    return TenantOut(
        id=tenant.id, nom=tenant.nom, telephone=tenant.telephone, notes=tenant.notes,
        lease_id=active.id if active else None, logement=logement, reste_du=reste,
    )


@router.get("/locataires", response_model=list[TenantOut])
async def list_tenants(owner: User = Depends(require_owner), db: AsyncSession = Depends(get_db)):
    tenants = (
        await db.execute(select(Tenant).where(Tenant.owner_id == owner.id).order_by(Tenant.nom))
    ).scalars().all()
    leases = (await db.execute(select(Lease).where(Lease.owner_id == owner.id))).scalars().all()
    units = await _units_by_id(db, owner)
    paid = await _paid_by_lease_month(db, [l.id for l in leases])

    out = []
    for t in tenants:
        mine = [l for l in leases if l.tenant_id == t.id]
        active = next((l for l in mine if l.date_fin is None), None)
        out.append(await _tenant_out(t, active, units, paid, mine))
    return out


@router.post("/locataires", response_model=TenantOut, status_code=201)
async def create_tenant(
    data: TenantIn, owner: User = Depends(require_owner), db: AsyncSession = Depends(get_db)
):
    t = Tenant(owner_id=owner.id, **data.model_dump())
    db.add(t)
    await db.commit()
    await db.refresh(t)
    return TenantOut(id=t.id, nom=t.nom, telephone=t.telephone, notes=t.notes)


@router.patch("/locataires/{tenant_id}", response_model=TenantOut)
async def update_tenant(
    tenant_id: int,
    data: TenantUpdate,
    owner: User = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
):
    t = await _owned(db, Tenant, tenant_id, owner, "Locataire")
    for key, value in data.model_dump(exclude_unset=True).items():
        if value is None and key in ("nom", "telephone"):
            continue
        setattr(t, key, value)
    await db.commit()
    leases = (await db.execute(select(Lease).where(Lease.tenant_id == t.id))).scalars().all()
    units = await _units_by_id(db, owner)
    paid = await _paid_by_lease_month(db, [l.id for l in leases])
    active = next((l for l in leases if l.date_fin is None), None)
    return await _tenant_out(t, active, units, paid, list(leases))


@router.delete("/locataires/{tenant_id}")
async def delete_tenant(
    tenant_id: int, owner: User = Depends(require_owner), db: AsyncSession = Depends(get_db)
):
    t = await _owned(db, Tenant, tenant_id, owner, "Locataire")
    has_leases = await db.scalar(select(func.count()).select_from(Lease).where(Lease.tenant_id == t.id))
    if has_leases:
        raise HTTPException(
            status_code=409,
            detail="Ce locataire a un historique de locations et de paiements : il ne peut pas être supprimé.",
        )
    await db.delete(t)
    await db.commit()
    return {"ok": True}


# =========================================================================================
# Locations (baux)
# =========================================================================================
def _lease_out(lease: Lease, tenant: Tenant, unit: Unit, building: Building) -> LeaseOut:
    return LeaseOut(
        id=lease.id, unit_id=unit.id, tenant_id=tenant.id, tenant_nom=tenant.nom,
        logement=_unit_label(unit, building), date_debut=lease.date_debut, date_fin=lease.date_fin,
        loyer=lease.loyer, avance_mois=lease.avance_mois, caution=lease.caution,
    )


@router.get("/locations", response_model=list[LeaseOut])
async def list_leases(
    tenant_id: Optional[int] = None,
    unit_id: Optional[int] = None,
    owner: User = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
):
    query = select(Lease, Tenant).join(Tenant, Tenant.id == Lease.tenant_id).where(Lease.owner_id == owner.id)
    if tenant_id is not None:
        query = query.where(Lease.tenant_id == tenant_id)
    if unit_id is not None:
        query = query.where(Lease.unit_id == unit_id)
    rows = (await db.execute(query.order_by(Lease.date_debut.desc()))).all()
    units = await _units_by_id(db, owner)
    return [_lease_out(l, t, *units[l.unit_id]) for l, t in rows if l.unit_id in units]


@router.post("/locations", response_model=LeaseOut, status_code=201)
async def create_lease(
    data: LeaseIn, owner: User = Depends(require_owner), db: AsyncSession = Depends(get_db)
):
    unit = await _owned(db, Unit, data.unit_id, owner, "Logement")
    tenant = await _owned(db, Tenant, data.tenant_id, owner, "Locataire")
    if await _active_lease(db, unit.id):
        raise HTTPException(status_code=409, detail="Ce logement a déjà un locataire.")

    lease = Lease(
        owner_id=owner.id, unit_id=unit.id, tenant_id=tenant.id, date_debut=data.date_debut,
        loyer=data.loyer or unit.loyer, avance_mois=data.avance_mois, caution=data.caution,
    )
    db.add(lease)
    # Le logement est loué : son annonce disparaît de l'application mobile
    if unit.property_id:
        p = await db.get(Property, unit.property_id)
        if p:
            p.disponible = False
    await db.commit()
    await db.refresh(lease)
    building = await db.get(Building, unit.building_id)
    return _lease_out(lease, tenant, unit, building)


@router.post("/locations/{lease_id}/terminer", response_model=LeaseOut)
async def end_lease(
    lease_id: int,
    data: LeaseEnd,
    owner: User = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
):
    """Le locataire part. Le logement redevient libre (l'annonce n'est pas remise en ligne
    automatiquement : le propriétaire choisit avec « Publier une annonce »)."""
    lease = await _owned(db, Lease, lease_id, owner, "Location")
    if lease.date_fin is not None:
        raise HTTPException(status_code=409, detail="Cette location est déjà terminée.")
    if data.date_fin < lease.date_debut:
        raise HTTPException(status_code=422, detail="La date de départ est avant la date d'entrée.")
    lease.date_fin = data.date_fin
    await db.commit()
    unit = await db.get(Unit, lease.unit_id)
    building = await db.get(Building, unit.building_id)
    tenant = await db.get(Tenant, lease.tenant_id)
    return _lease_out(lease, tenant, unit, building)


@router.get("/locations/{lease_id}/relance")
async def reminder_link(
    lease_id: int,
    owner: User = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
):
    """Lien WhatsApp avec un rappel poli du montant dû (mois en cours compris)."""
    lease = await _owned(db, Lease, lease_id, owner, "Location")
    tenant = await db.get(Tenant, lease.tenant_id)
    paid = (await _paid_by_lease_month(db, [lease.id]))[lease.id]
    terms = _terms(lease)
    month = _today_month()
    du = arrears(terms, paid, add_months(month, 1))
    if du == 0:
        raise HTTPException(status_code=409, detail="Ce locataire est à jour : rien à relancer.")

    unpaid = []
    m = month_start(lease.date_debut)
    while m <= month and is_active(terms, m):
        if amount_due(terms, m) - paid.get(m, 0) > 0:
            unpaid.append(periode_label(m))
        m = add_months(m, 1)
    mois = ", ".join(unpaid[-6:])
    profile = await db.get(OwnerProfile, owner.id)
    signature = (profile.nom_recu if profile and profile.nom_recu else owner.full_name)

    message = (
        f"Bonjour {tenant.nom}, "
        f"sauf erreur de ma part, il reste {format_fcfa(du)} à régler pour le loyer "
        f"({mois}). Merci de passer régulariser dès que possible. "
        f"Si vous avez déjà payé, ne tenez pas compte de ce message. {signature}"
    )
    return {
        "message": message,
        "montant": du,
        "url": f"https://wa.me/{whatsapp_number(tenant.telephone)}?text={quote(message)}",
    }


# =========================================================================================
# Paiements et reçus
# =========================================================================================
async def _new_receipt_number(db: AsyncSession, owner_id: int, year: int) -> str:
    prefix = f"R-{year}-"
    numbers = (
        await db.execute(
            select(Payment.numero_recu).where(
                Payment.owner_id == owner_id, Payment.numero_recu.like(f"{prefix}%")
            )
        )
    ).scalars().all()
    last = max((int(n[len(prefix):]) for n in numbers if n[len(prefix):].isdigit()), default=0)
    return f"{prefix}{last + 1:04d}"


async def _payment_out(db: AsyncSession, request: Request, p: Payment) -> PaymentOut:
    lease = await db.get(Lease, p.lease_id)
    tenant = await db.get(Tenant, lease.tenant_id)
    unit = await db.get(Unit, lease.unit_id)
    building = await db.get(Building, unit.building_id)
    paid = await db.scalar(
        select(func.coalesce(func.sum(Payment.montant), 0)).where(
            Payment.lease_id == lease.id, Payment.periode == p.periode
        )
    )
    _, reste = month_status(_terms(lease), p.periode, int(paid))
    return PaymentOut(
        id=p.id, lease_id=lease.id, periode=format_periode(p.periode), montant=p.montant,
        date_paiement=p.date_paiement, mode=p.mode, note=p.note, numero_recu=p.numero_recu,
        tenant_nom=tenant.nom, tenant_telephone=tenant.telephone,
        logement=_unit_label(unit, building),
        recu_url=f"{_public_base(request)}/recus/{p.token}.pdf",
        reste_du_mois=reste,
    )


@router.get("/paiements", response_model=list[PaymentOut])
async def list_payments(
    request: Request,
    periode: Optional[str] = None,
    lease_id: Optional[int] = None,
    tenant_id: Optional[int] = None,
    limit: int = Query(default=200, ge=1, le=1000),
    owner: User = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
):
    query = select(Payment).where(Payment.owner_id == owner.id)
    if periode:
        query = query.where(Payment.periode == _check_periode(periode))
    if lease_id is not None:
        query = query.where(Payment.lease_id == lease_id)
    if tenant_id is not None:
        query = query.join(Lease, Lease.id == Payment.lease_id).where(Lease.tenant_id == tenant_id)
    rows = (
        await db.execute(query.order_by(Payment.date_paiement.desc(), Payment.id.desc()).limit(limit))
    ).scalars().all()
    return [await _payment_out(db, request, p) for p in rows]


@router.post("/paiements", response_model=PaymentOut, status_code=201)
async def create_payment(
    data: PaymentIn,
    request: Request,
    owner: User = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
):
    lease = await _owned(db, Lease, data.lease_id, owner, "Location")
    periode = _check_periode(data.periode)
    terms = _terms(lease)
    if not is_active(terms, periode):
        raise HTTPException(
            status_code=422,
            detail=f"La location ne court pas en {periode_label(periode)}.",
        )
    if periode > add_months(_today_month(), 12):
        raise HTTPException(status_code=422, detail="On ne peut pas payer plus de 12 mois à l'avance.")
    paye_date = data.date_paiement or date.today()
    if paye_date > date.today():
        raise HTTPException(status_code=422, detail="La date de paiement est dans le futur.")
    # Pas plus que ce qui reste à payer pour ce mois : le surplus irait sur le mois suivant
    if covered_by_advance(terms, periode):
        raise HTTPException(
            status_code=422,
            detail=f"{periode_label(periode).capitalize()} est déjà couvert par l'avance versée à l'entrée.",
        )
    already = int(
        await db.scalar(
            select(func.coalesce(func.sum(Payment.montant), 0)).where(
                Payment.lease_id == lease.id, Payment.periode == periode
            )
        )
    )
    reste = amount_due(terms, periode) - already
    if reste <= 0:
        raise HTTPException(status_code=409, detail=f"Le loyer de {periode_label(periode)} est déjà entièrement payé.")
    if data.montant > reste:
        raise HTTPException(
            status_code=422,
            detail=(
                f"Il ne reste que {format_fcfa(reste)} à payer pour {periode_label(periode)}. "
                "Enregistrez le surplus sur le mois suivant."
            ),
        )

    # Valeurs gardées à part : un rollback rend les objets chargés inutilisables
    owner_id, lease_id = owner.id, lease.id

    # Le numéro de reçu se suit par année ; on réessaie si deux paiements arrivent en même temps
    for _ in range(3):
        payment = Payment(
            owner_id=owner_id, lease_id=lease_id, periode=periode, montant=data.montant,
            date_paiement=paye_date, mode=data.mode, note=data.note,
            numero_recu=await _new_receipt_number(db, owner_id, paye_date.year),
            token=secrets.token_urlsafe(24),
        )
        db.add(payment)
        try:
            await db.commit()
            break
        except IntegrityError:
            await db.rollback()
    else:
        raise HTTPException(status_code=503, detail="Réessayez dans un instant.")
    await db.refresh(payment)
    return await _payment_out(db, request, payment)


@router.delete("/paiements/{payment_id}")
async def delete_payment(
    payment_id: int, owner: User = Depends(require_owner), db: AsyncSession = Depends(get_db)
):
    """Annule un paiement saisi par erreur. Son reçu n'est plus valable (le lien ne marche plus)."""
    p = await _owned(db, Payment, payment_id, owner, "Paiement")
    await db.delete(p)
    await db.commit()
    return {"ok": True}


@router.get("/paiements/{payment_id}/whatsapp")
async def receipt_whatsapp_link(
    payment_id: int,
    request: Request,
    owner: User = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
):
    """Lien WhatsApp vers le locataire avec un message et le lien du reçu."""
    p = await _owned(db, Payment, payment_id, owner, "Paiement")
    out = await _payment_out(db, request, p)
    reste = (
        f" Il reste {format_fcfa(out.reste_du_mois)} pour ce mois."
        if out.reste_du_mois > 0 else ""
    )
    message = (
        f"Bonjour {out.tenant_nom}, merci pour votre paiement de {format_fcfa(p.montant)} "
        f"(loyer de {periode_label(p.periode)}).{reste} "
        f"Votre reçu n° {p.numero_recu} : {out.recu_url}"
    )
    return {
        "message": message,
        "url": f"https://wa.me/{whatsapp_number(out.tenant_telephone)}?text={quote(message)}",
    }


async def _receipt_pdf(db: AsyncSession, p: Payment) -> bytes:
    lease = await db.get(Lease, p.lease_id)
    tenant = await db.get(Tenant, lease.tenant_id)
    unit = await db.get(Unit, lease.unit_id)
    building = await db.get(Building, unit.building_id)
    owner = await db.get(User, p.owner_id)
    profile = await db.get(OwnerProfile, p.owner_id)
    paid = await db.scalar(
        select(func.coalesce(func.sum(Payment.montant), 0)).where(
            Payment.lease_id == lease.id, Payment.periode == p.periode
        )
    )
    _, reste = month_status(_terms(lease), p.periode, int(paid))
    lieu = ", ".join(x for x in (building.nom, building.quartier, building.commune) if x)
    return build_receipt(
        ReceiptData(
            numero=p.numero_recu,
            date_paiement=p.date_paiement,
            periode=p.periode,
            montant=p.montant,
            mode=p.mode,
            reste_du_mois=reste,
            tenant_nom=tenant.nom,
            logement=unit.nom,
            immeuble=lieu,
            proprietaire_nom=(profile.nom_recu if profile and profile.nom_recu else owner.full_name),
            proprietaire_telephone=(profile.telephone if profile and profile.telephone else owner.telephone),
            proprietaire_adresse=profile.adresse if profile else None,
            signature_path=(
                SIGNATURES_DIR / profile.signature_path
                if profile and profile.signature_path else None
            ),
            note=p.note,
        )
    )


def _pdf_response(pdf: bytes, numero: str) -> Response:
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="recu-{numero}.pdf"',
            "Cache-Control": "no-store",
            "X-Robots-Tag": "noindex",
        },
    )


@router.get("/paiements/{payment_id}/recu.pdf")
async def receipt_pdf(
    payment_id: int, owner: User = Depends(require_owner), db: AsyncSession = Depends(get_db)
):
    p = await _owned(db, Payment, payment_id, owner, "Paiement")
    return _pdf_response(await _receipt_pdf(db, p), p.numero_recu)


@public_router.get("/recus/{token}.pdf", include_in_schema=False)
async def public_receipt(token: str, db: AsyncSession = Depends(get_db)):
    """Lien envoyé au locataire par WhatsApp : pas de connexion, la clé sert de mot de passe."""
    if len(token) < 20:
        raise HTTPException(status_code=404, detail="Reçu introuvable")
    p = (await db.execute(select(Payment).where(Payment.token == token))).scalar_one_or_none()
    if p is None:
        raise HTTPException(status_code=404, detail="Reçu introuvable")
    return _pdf_response(await _receipt_pdf(db, p), p.numero_recu)


# =========================================================================================
# Vue du mois et rapport de l'année
# =========================================================================================
@router.get("/mois", response_model=MonthReport)
async def month_report(
    periode: Optional[str] = None,
    owner: User = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
):
    """Pour chaque location du mois : loyer, verse, reste, statut et arriérés."""
    month = _check_periode(periode) if periode else _today_month()
    units = await _units_by_id(db, owner)
    leases = (await db.execute(select(Lease).where(Lease.owner_id == owner.id))).scalars().all()
    leases = [l for l in leases if is_active(_terms(l), month) and l.unit_id in units]
    tenants = {
        t.id: t
        for t in (
            await db.execute(select(Tenant).where(Tenant.owner_id == owner.id))
        ).scalars().all()
    }
    paid = await _paid_by_lease_month(db, [l.id for l in leases])
    last_dates = dict(
        (
            await db.execute(
                select(Payment.lease_id, func.max(Payment.date_paiement))
                .where(Payment.lease_id.in_([l.id for l in leases] or [0]))
                .group_by(Payment.lease_id)
            )
        ).all()
    )

    lines: list[MonthLine] = []
    for l in leases:
        unit, building = units[l.unit_id]
        tenant = tenants[l.tenant_id]
        terms = _terms(l)
        verse = paid[l.id].get(month, 0)
        statut, reste = month_status(terms, month, verse)
        lines.append(
            MonthLine(
                lease_id=l.id, unit_id=unit.id, building_id=building.id, building_nom=building.nom,
                logement=unit.nom, tenant_id=tenant.id, tenant_nom=tenant.nom,
                tenant_telephone=tenant.telephone, loyer=amount_due(terms, month), paye=verse,
                reste=reste, statut=statut, arrieres=arrears(terms, paid[l.id], month),
                dernier_paiement=last_dates.get(l.id),
            )
        )
    lines.sort(key=lambda x: (x.building_nom.lower(), x.logement.lower()))

    occupied_units = {l.unit_id for l in leases}
    totals = MonthTotals(
        attendu=sum(x.loyer for x in lines),
        encaisse=sum(min(x.paye, x.loyer) if x.statut != "avance" else 0 for x in lines),
        reste=sum(x.reste for x in lines),
        nb_payes=sum(x.statut == "paye" for x in lines),
        nb_partiels=sum(x.statut == "partiel" for x in lines),
        nb_impayes=sum(x.statut == "impaye" for x in lines),
        nb_avance=sum(x.statut == "avance" for x in lines),
        nb_libres=len([u for u in units if u not in occupied_units]),
    )
    return MonthReport(periode=format_periode(month), lignes=lines, totaux=totals)


@router.get("/annee", response_model=YearReport)
async def year_report(
    annee: Optional[int] = Query(default=None, ge=2000, le=2100),
    owner: User = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
):
    """Attendu et encaissé, mois par mois, pour une année."""
    year = annee or date.today().year
    this_month = _today_month()
    leases = (await db.execute(select(Lease).where(Lease.owner_id == owner.id))).scalars().all()
    paid = await _paid_by_lease_month(db, [l.id for l in leases])
    months = []
    for i in range(12):
        m = date(year, i + 1, 1)
        attendu = encaisse = 0
        for l in leases:
            due = amount_due(_terms(l), m)
            attendu += due
            encaisse += min(paid[l.id].get(m, 0), due)
        months.append(
            YearMonth(
                periode=format_periode(m), attendu=attendu, encaisse=encaisse,
                taux=round(encaisse * 100 / attendu, 1) if attendu else None,
                a_venir=m > this_month,
            )
        )
    # Les totaux s'arrêtent au mois en cours : un mois futur n'est pas « non encaissé »
    counted = [m for m in months if not m.a_venir]
    return YearReport(
        annee=year, mois=months,
        attendu=sum(m.attendu for m in counted), encaisse=sum(m.encaisse for m in counted),
    )
