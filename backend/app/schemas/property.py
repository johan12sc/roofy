from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from typing import Literal, Optional

class PropertyBase(BaseModel):
    type_bien: str
    commune: str
    quartier: Optional[str] = None
    prix: int
    surface_m2: Optional[int] = None
    nombre_pieces: Optional[int] = None
    nombre_chambres: Optional[int] = None
    parking: Optional[int] = 0
    titre: Optional[str] = None
    description: Optional[str] = None
    transaction: str = "location"

class PropertyCreate(PropertyBase):
    pass

class PropertyResponse(PropertyBase):
    id: int
    frequence_prix: str = "mois"
    disponible: bool = True
    # Photo principale (remplie par la recherche pour afficher les cartes du chat)
    image_url: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)

class PropertySummary(BaseModel):
    id: int
    titre: Optional[str] = None
    type_bien: Optional[str] = None
    commune: Optional[str] = None
    quartier: Optional[str] = None
    prix: Optional[int] = None
    frequence_prix: Optional[str] = None
    nombre_chambres: Optional[int] = None
    surface_m2: Optional[int] = None
    image_url: Optional[str] = None


class PropertyListResponse(BaseModel):
    total: int
    items: list[PropertySummary]


class CommuneCount(BaseModel):
    commune: str
    count: int


class PropertyDetail(BaseModel):
    id: int
    titre: Optional[str] = None
    transaction: Optional[str] = None
    type_bien: Optional[str] = None
    commune: Optional[str] = None
    quartier: Optional[str] = None
    prix: Optional[int] = None
    frequence_prix: Optional[str] = None
    surface_m2: Optional[int] = None
    nombre_pieces: Optional[int] = None
    nombre_chambres: Optional[int] = None
    parking: Optional[int] = None
    description: Optional[str] = None
    images: list[str] = []
    # Contact : le téléphone n'est renvoyé qu'aux personnes connectées
    has_contact: bool = False
    owner_name: Optional[str] = None
    contact_phone: Optional[str] = None


# ---------------------------------------------------------------------------
# Espace propriétaire
# ---------------------------------------------------------------------------

# Mêmes valeurs que celles connues du modèle IA (ml_service.py)
CommuneName = Literal[
    "Abobo", "Adjamé", "Bingerville", "Cocody", "Koumassi",
    "Marcory", "Plateau", "Port-Bouët", "Treichville", "Yopougon",
]
TypeBien = Literal["studio", "appartement", "maison", "villa"]


class PropertyCreateOwner(BaseModel):
    """Ce qu'un propriétaire envoie pour publier un bien (location, au mois)."""
    titre: str = Field(min_length=3, max_length=120)
    type_bien: TypeBien
    commune: CommuneName
    quartier: Optional[str] = Field(default=None, max_length=80)
    prix: int = Field(gt=0, le=100_000_000)
    surface_m2: Optional[int] = Field(default=None, ge=1, le=10_000)
    nombre_pieces: Optional[int] = Field(default=None, ge=1, le=50)
    nombre_chambres: Optional[int] = Field(default=None, ge=0, le=50)
    parking: bool = False
    description: Optional[str] = Field(default=None, max_length=2000)
    # Position sur la carte (facultative) : les deux valeurs ensemble, ou aucune
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)

    @field_validator("titre", mode="before")
    @classmethod
    def titre_sans_espaces(cls, v):
        return v.strip() if isinstance(v, str) else v

    @field_validator("quartier", "description", mode="before")
    @classmethod
    def vide_devient_none(cls, v):
        if isinstance(v, str):
            v = v.strip()
            return v or None
        return v

    @model_validator(mode="after")
    def position_complete(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("La position doit avoir une latitude et une longitude")
        return self


class MyPropertySummary(PropertySummary):
    disponible: bool
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class PropertyImageOut(BaseModel):
    id: int
    url: str
    position: int


class MyPropertyDetail(PropertyDetail):
    """Un bien vu par son propriétaire : avec son état et l'identifiant de chaque photo."""
    disponible: bool
    photos: list[PropertyImageOut] = []
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class PropertyUpdateOwner(BaseModel):
    """Modification d'un bien : seuls les champs envoyés sont changés."""
    titre: Optional[str] = Field(default=None, min_length=3, max_length=120)
    type_bien: Optional[TypeBien] = None
    commune: Optional[CommuneName] = None
    quartier: Optional[str] = Field(default=None, max_length=80)
    prix: Optional[int] = Field(default=None, gt=0, le=100_000_000)
    surface_m2: Optional[int] = Field(default=None, ge=1, le=10_000)
    nombre_pieces: Optional[int] = Field(default=None, ge=1, le=50)
    nombre_chambres: Optional[int] = Field(default=None, ge=0, le=50)
    parking: Optional[bool] = None
    description: Optional[str] = Field(default=None, max_length=2000)
    disponible: Optional[bool] = None
    # Position sur la carte : envoyer les deux valeurs, ou les deux à null pour la retirer
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)

    @field_validator("titre", mode="before")
    @classmethod
    def titre_sans_espaces(cls, v):
        return v.strip() if isinstance(v, str) else v

    @field_validator("quartier", "description", mode="before")
    @classmethod
    def vide_devient_none(cls, v):
        if isinstance(v, str):
            v = v.strip()
            return v or None
        return v

    @model_validator(mode="after")
    def champs_obligatoires_non_vides(self):
        # quartier, surface, pièces, chambres et description peuvent être vidés (null) ;
        # les autres champs, s'ils sont envoyés, doivent avoir une valeur.
        for name in ("titre", "type_bien", "commune", "prix", "parking", "disponible"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"Le champ {name} ne peut pas être vide")
        sent = {"latitude", "longitude"} & self.model_fields_set
        if sent and (len(sent) != 2 or (self.latitude is None) != (self.longitude is None)):
            raise ValueError("La position doit avoir une latitude et une longitude")
        return self