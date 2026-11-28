# app/models/search_history.py
# Les recherches faites par UNE personne (compte connecté). Chaque ligne a son user_id.
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class SearchHistory(Base):
    __tablename__ = "search_history"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    query: Mapped[str] = mapped_column(String(120))
    # La conversation de cette recherche, pour la rouvrir telle quelle depuis l'historique.
    # Chaque message : {"role", "text", et pour des résultats "results": [{"id", "score"}], "total"}
    session_id: Mapped[Optional[str]] = mapped_column(String(64), index=True, nullable=True)
    messages: Mapped[list] = mapped_column(JSONB, default=list, server_default="[]")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
