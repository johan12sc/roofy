# app/schemas/stats.py
from typing import Literal, Optional

from pydantic import BaseModel


class EventIn(BaseModel):
    kind: Literal["view", "call", "whatsapp"]


class EventOut(BaseModel):
    counted: bool


class PropertyStats(BaseModel):
    property_id: int
    views: int = 0              # nombre d'ouvertures de l'annonce
    unique_views: int = 0       # nombre de personnes différentes
    contacts: int = 0           # nombre d'appuis sur Appeler / WhatsApp
    unique_contacts: int = 0    # nombre de personnes différentes qui ont contacté
    favorites: int = 0          # nombre de personnes qui ont mis le bien en favori
    # Part des personnes qui ont vu l'annonce et l'ont contactée (en %)
    conversion_rate: Optional[float] = None


class OwnerStatsResponse(BaseModel):
    totals: PropertyStats       # property_id = 0 : total de tous les biens
    items: list[PropertyStats]


class DailyPoint(BaseModel):
    date: str                   # AAAA-MM-JJ
    views: int
    contacts: int


class PropertyStatsDetail(PropertyStats):
    days: int
    daily: list[DailyPoint]
