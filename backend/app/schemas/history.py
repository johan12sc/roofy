# app/schemas/history.py
from datetime import datetime
from typing import Optional

from pydantic import BaseModel

from app.schemas.property import PropertySummary


class SearchHistoryOut(BaseModel):
    id: int
    query: str
    at: datetime


class ConversationResult(BaseModel):
    property: PropertySummary
    score: float


class ConversationMessage(BaseModel):
    role: str                   # "user" ou "assistant"
    text: str = ""
    # Seulement pour une réponse qui contenait des biens
    results: Optional[list[ConversationResult]] = None
    total: Optional[int] = None


class SearchConversationOut(SearchHistoryOut):
    """Une recherche avec sa conversation, pour la rouvrir dans le chat."""
    # None si la mémoire de l'IA a expiré : la conversation se lit, mais ne se poursuit pas
    session_id: Optional[str] = None
    messages: list[ConversationMessage]


class ViewedPropertyOut(PropertySummary):
    viewed_at: datetime
