import re
from pydantic import BaseModel, ConfigDict, field_validator
from datetime import datetime
from typing import Literal, Optional


def normalize_phone(raw: str) -> Optional[str]:
    """Met un numéro sous une seule forme : '+225 07 00 00 00 11' -> '0700000011'.
    Renvoie None si ce n'est pas un numéro valide."""
    v = re.sub(r"[\s\-\.\(\)]", "", raw or "")
    if v.startswith("+"):
        v = v[1:]
    elif v.startswith("00"):
        v = v[2:]
    if v.startswith("225") and len(v) == 13:
        v = v[3:]
    return v if re.fullmatch(r"\d{8,15}", v) else None


class UserCreate(BaseModel):
    full_name: str
    role: Literal["chercheur", "proprietaire"]
    telephone: str
    password: str  # le code à 4 chiffres

    @field_validator("full_name", mode="before")
    @classmethod
    def nom_valide(cls, v):
        v = v.strip() if isinstance(v, str) else v
        if not isinstance(v, str) or len(v) < 2:
            raise ValueError("Entrez votre nom complet")
        return v

    @field_validator("telephone")
    @classmethod
    def telephone_valide(cls, v: str) -> str:
        phone = normalize_phone(v)
        if phone is None:
            raise ValueError("Numéro de téléphone invalide")
        return phone

    @field_validator("password")
    @classmethod
    def code_a_4_chiffres(cls, v: str) -> str:
        if not re.fullmatch(r"\d{4}", v):
            raise ValueError("Le code doit contenir exactement 4 chiffres")
        return v


class UserResponse(BaseModel):
    id: int
    email: Optional[str] = None  # seulement pour les anciens comptes
    full_name: str
    role: Literal["chercheur", "proprietaire"]
    telephone: Optional[str] = None
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)