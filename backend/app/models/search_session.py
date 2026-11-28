# app/models/search_session.py
# Mémoire de la conversation avec l'IA, gardée en base (elle survit à un redémarrage du
# serveur) et rattachée à UNE personne : user_id vient du token, jamais du client.
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class SearchSession(Base):
    __tablename__ = "search_sessions"

    session_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    # None = visiteur non connecté
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=True
    )
    filters: Mapped[dict] = mapped_column(JSONB, default=dict)
    first_query: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # Phrase utilisée pour le dernier classement : « Voir plus » reprend exactement le même
    last_query: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
