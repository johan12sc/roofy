# app/models/property_event.py
# Un événement = quelqu'un a ouvert une annonce (view) ou a appuyé sur Appeler / WhatsApp.
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class PropertyEvent(Base):
    __tablename__ = "property_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    property_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("properties.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    # "view", "call" ou "whatsapp"
    kind: Mapped[str] = mapped_column(String(20), index=True)
    # Qui : "u:<id du compte>" si connecté, sinon "d:<identifiant aléatoire de l'appareil>"
    viewer_key: Mapped[str] = mapped_column(String(80), index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )