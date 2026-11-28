# app/models/property_image.py
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import BigInteger, Integer, String, ForeignKey
from app.db.base import Base


class PropertyImage(Base):
    __tablename__ = "property_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    property_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("properties.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    # Chemin relatif (ex: /uploads/properties/12/photo1.jpg) ou lien https complet
    url: Mapped[str] = mapped_column(String, nullable=False)
    # Ordre d'affichage : la photo 0 est la photo principale
    position: Mapped[int] = mapped_column(Integer, default=0, server_default="0")