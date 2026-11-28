# app/models/gestion.py
# Gestion locative (application desktop) : immeubles, logements, locataires,
# locations (baux) et paiements des loyers.
#
#   Immeuble 1 ── n Logement 1 ── n Location n ── 1 Locataire
#                                      │
#                                      1 ── n Paiement (un reçu chacun)
#
# Toutes les tables ont un owner_id : un propriétaire ne voit jamais les données d'un autre.
from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Building(Base):
    """Un immeuble (ou une cour commune) qui regroupe plusieurs logements."""

    __tablename__ = "buildings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    nom: Mapped[str] = mapped_column(String(120))
    commune: Mapped[str | None] = mapped_column(String(80), nullable=True)
    quartier: Mapped[str | None] = mapped_column(String(120), nullable=True)
    adresse: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Unit(Base):
    """Un logement d'un immeuble (ex. « Porte A3 », un studio à 75 000)."""

    __tablename__ = "units"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    building_id: Mapped[int] = mapped_column(
        ForeignKey("buildings.id", ondelete="CASCADE"), index=True
    )
    nom: Mapped[str] = mapped_column(String(80))
    type_bien: Mapped[str] = mapped_column(String(40))  # studio, appartement, maison, villa...
    nombre_chambres: Mapped[int | None] = mapped_column(Integer, nullable=True)
    loyer: Mapped[int] = mapped_column(BigInteger)  # loyer mensuel en FCFA
    # Annonce publiée dans l'application pour ce logement (facultative)
    property_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("properties.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Tenant(Base):
    """Un locataire."""

    __tablename__ = "tenants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    nom: Mapped[str] = mapped_column(String(120))
    telephone: Mapped[str] = mapped_column(String(30))  # numéro normalisé, ex. 0700000011
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Lease(Base):
    """Une location (un bail) : tel locataire occupe tel logement depuis telle date."""

    __tablename__ = "leases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    unit_id: Mapped[int] = mapped_column(ForeignKey("units.id", ondelete="CASCADE"), index=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id", ondelete="CASCADE"), index=True)
    date_debut: Mapped[date] = mapped_column(Date)
    date_fin: Mapped[date | None] = mapped_column(Date, nullable=True)  # vide = location en cours
    # Loyer convenu au moment de la location (le loyer du logement peut changer ensuite)
    loyer: Mapped[int] = mapped_column(BigInteger)
    # Nombre de mois payés d'avance à l'entrée : ils couvrent les premiers mois
    avance_mois: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # Caution versée à l'entrée (rendue au départ, ne compte pas comme loyer)
    caution: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Payment(Base):
    """Un versement de loyer. Un mois peut être payé en plusieurs fois."""

    __tablename__ = "payments"
    __table_args__ = (UniqueConstraint("owner_id", "numero_recu", name="uq_payments_owner_recu"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    lease_id: Mapped[int] = mapped_column(ForeignKey("leases.id", ondelete="CASCADE"), index=True)
    periode: Mapped[date] = mapped_column(Date, index=True)  # le mois payé (toujours le 1er du mois)
    montant: Mapped[int] = mapped_column(BigInteger)
    date_paiement: Mapped[date] = mapped_column(Date)
    mode: Mapped[str] = mapped_column(String(20))  # especes, mobile_money, virement
    note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    numero_recu: Mapped[str] = mapped_column(String(30))  # ex. R-2026-0007
    # Clé secrète du lien public du reçu (envoyé par WhatsApp)
    token: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class OwnerProfile(Base):
    """Ce qui apparaît sur les reçus : nom affiché, contact et signature du propriétaire."""

    __tablename__ = "owner_profiles"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    nom_recu: Mapped[str | None] = mapped_column(String(120), nullable=True)
    telephone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    adresse: Mapped[str | None] = mapped_column(String(255), nullable=True)
    signature_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
