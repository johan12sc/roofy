# app/schemas/search.py
from pydantic import BaseModel, Field
from typing import List, Literal, Optional
from app.schemas.property import PropertyResponse


class SearchRequest(BaseModel):
    query: str = Field(..., description="La phrase de recherche de l'utilisateur.")
    session_id: Optional[str] = Field(None, description="Identifiant de session pour la mémoire conversationnelle.")


class MoreRequest(BaseModel):
    """« Voir plus » : la suite des résultats de la recherche en cours."""
    session_id: str
    offset: int = Field(..., ge=0, description="Nombre de biens déjà affichés.")


class SearchResult(BaseModel):
    property: PropertyResponse
    score: float


class SuccessResponse(BaseModel):
    status: Literal["success"] = "success"
    session_id: str = Field(..., description="Identifiant de session à réutiliser.")
    results: List[SearchResult]
    total: int = Field(0, description="Nombre total de biens qui correspondent (results n'en contient qu'une page).")
    message: Optional[str] = Field(None, description="Message affiché quand il n'y a aucun résultat.")


class ClarificationResponse(BaseModel):
    status: Literal["clarification_needed"] = "clarification_needed"
    session_id: str = Field(..., description="Identifiant de session à réutiliser.")
    message: str = Field(..., description="La question à poser à l'utilisateur.")
    missing_fields: List[str] = Field(..., description="Les champs manquants (ex: ['commune', 'prix_max']).")


SearchResponse = SuccessResponse | ClarificationResponse
