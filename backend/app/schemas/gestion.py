# app/schemas/gestion.py : ce que l'application desktop envoie et reçoit
from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.property import CommuneName, TypeBien
from app.schemas.user import normalize_phone

ModePaiement = Literal["especes", "mobile_money", "virement"]
# payé, payé en partie, rien payé, couvert par l'avance versée à l'entrée
StatutMois = Literal["paye", "partiel", "impaye", "avance"]


def _strip_or_none(v):
    if isinstance(v, str):
        v = v.strip()
        return v or None
    return v


class _Clean(BaseModel):
    """Enlève les espaces autour des textes ; un texte vide devient None."""

    @field_validator("*", mode="before")
    @classmethod
    def _nettoyer(cls, v):
        return _strip_or_none(v)


# --- Immeubles ----------------------------------------------------------------------------
class BuildingIn(_Clean):
    nom: str = Field(min_length=2, max_length=120)
    commune: Optional[CommuneName] = None
    quartier: Optional[str] = Field(default=None, max_length=120)
    adresse: Optional[str] = Field(default=None, max_length=255)


class BuildingUpdate(_Clean):
    nom: Optional[str] = Field(default=None, min_length=2, max_length=120)
    commune: Optional[CommuneName] = None
    quartier: Optional[str] = Field(default=None, max_length=120)
    adresse: Optional[str] = Field(default=None, max_length=255)


class BuildingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    nom: str
    commune: Optional[str] = None
    quartier: Optional[str] = None
    adresse: Optional[str] = None
    nb_logements: int = 0
    nb_occupes: int = 0
    loyers_mensuels: int = 0  # somme des loyers des logements occupés


# --- Logements ----------------------------------------------------------------------------
class UnitIn(_Clean):
    building_id: int
    nom: str = Field(min_length=1, max_length=80)
    type_bien: TypeBien
    nombre_chambres: Optional[int] = Field(default=None, ge=0, le=50)
    loyer: int = Field(gt=0, le=100_000_000)


class UnitUpdate(_Clean):
    nom: Optional[str] = Field(default=None, min_length=1, max_length=80)
    type_bien: Optional[TypeBien] = None
    nombre_chambres: Optional[int] = Field(default=None, ge=0, le=50)
    loyer: Optional[int] = Field(default=None, gt=0, le=100_000_000)


class CurrentLease(BaseModel):
    lease_id: int
    tenant_id: int
    tenant_nom: str
    tenant_telephone: str
    date_debut: date
    loyer: int


class UnitOut(BaseModel):
    id: int
    building_id: int
    building_nom: str
    nom: str
    type_bien: str
    nombre_chambres: Optional[int] = None
    loyer: int
    property_id: Optional[int] = None
    annonce_en_ligne: bool = False
    location: Optional[CurrentLease] = None  # None = logement libre


# --- Locataires ---------------------------------------------------------------------------
class TenantIn(_Clean):
    nom: str = Field(min_length=2, max_length=120)
    telephone: str
    notes: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("telephone")
    @classmethod
    def telephone_valide(cls, v: str) -> str:
        phone = normalize_phone(v)
        if phone is None:
            raise ValueError("Numéro de téléphone invalide")
        return phone


class TenantUpdate(_Clean):
    nom: Optional[str] = Field(default=None, min_length=2, max_length=120)
    telephone: Optional[str] = None
    notes: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("telephone")
    @classmethod
    def telephone_valide(cls, v):
        if v is None:
            return v
        phone = normalize_phone(v)
        if phone is None:
            raise ValueError("Numéro de téléphone invalide")
        return phone


class TenantOut(BaseModel):
    id: int
    nom: str
    telephone: str
    notes: Optional[str] = None
    # Logement occupé en ce moment (None = ancien locataire)
    lease_id: Optional[int] = None
    logement: Optional[str] = None  # ex. « Résidence Les Palmiers · A3 »
    reste_du: int = 0  # total des loyers dus et non payés à ce jour


# --- Locations (baux) ---------------------------------------------------------------------
class LeaseIn(BaseModel):
    unit_id: int
    tenant_id: int
    date_debut: date
    loyer: Optional[int] = Field(default=None, gt=0, le=100_000_000)  # vide = loyer du logement
    avance_mois: int = Field(default=0, ge=0, le=24)
    caution: int = Field(default=0, ge=0, le=1_000_000_000)


class LeaseEnd(BaseModel):
    date_fin: date


class LeaseOut(BaseModel):
    id: int
    unit_id: int
    tenant_id: int
    tenant_nom: str
    logement: str
    date_debut: date
    date_fin: Optional[date] = None
    loyer: int
    avance_mois: int
    caution: int


# --- Paiements ----------------------------------------------------------------------------
class PaymentIn(BaseModel):
    lease_id: int
    periode: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")  # le mois payé, ex. 2026-11
    montant: int = Field(gt=0, le=1_000_000_000)
    date_paiement: Optional[date] = None  # vide = aujourd'hui
    mode: ModePaiement = "especes"
    note: Optional[str] = Field(default=None, max_length=255)

    @field_validator("note", mode="before")
    @classmethod
    def _note(cls, v):
        return _strip_or_none(v)


class PaymentOut(BaseModel):
    id: int
    lease_id: int
    periode: str  # 2026-11
    montant: int
    date_paiement: date
    mode: str
    note: Optional[str] = None
    numero_recu: str
    tenant_nom: str
    tenant_telephone: str
    logement: str
    recu_url: str  # lien public du reçu PDF (à envoyer par WhatsApp)
    reste_du_mois: int  # ce qu'il reste à payer pour ce mois après ce versement


# --- Vue du mois et rapports --------------------------------------------------------------
class MonthLine(BaseModel):
    lease_id: int
    unit_id: int
    building_id: int
    building_nom: str
    logement: str
    tenant_id: int
    tenant_nom: str
    tenant_telephone: str
    loyer: int
    paye: int
    reste: int
    statut: StatutMois
    arrieres: int  # loyers impayés des mois précédents
    dernier_paiement: Optional[date] = None


class MonthTotals(BaseModel):
    attendu: int
    encaisse: int
    reste: int
    nb_payes: int
    nb_partiels: int
    nb_impayes: int
    nb_avance: int
    nb_libres: int  # logements sans locataire


class MonthReport(BaseModel):
    periode: str
    lignes: list[MonthLine]
    totaux: MonthTotals


class YearMonth(BaseModel):
    periode: str
    attendu: int
    encaisse: int
    taux: Optional[float] = None  # % encaissé
    a_venir: bool = False  # mois pas encore commencé : pas compté dans les totaux


class YearReport(BaseModel):
    annee: int
    mois: list[YearMonth]
    attendu: int
    encaisse: int


# --- Profil affiché sur les reçus ---------------------------------------------------------
class ProfileIn(_Clean):
    nom_recu: Optional[str] = Field(default=None, max_length=120)
    telephone: Optional[str] = Field(default=None, max_length=30)
    adresse: Optional[str] = Field(default=None, max_length=255)


class ProfileOut(BaseModel):
    nom_recu: Optional[str] = None
    telephone: Optional[str] = None
    adresse: Optional[str] = None
    has_signature: bool = False
