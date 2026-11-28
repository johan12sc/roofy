from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import BigInteger, String, Text, Boolean, Float, ForeignKey
from app.db.base import Base

class Property(Base):
    __tablename__ = "properties"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    url: Mapped[str | None] = mapped_column(Text, nullable=True)
    date_collecte: Mapped[str | None] = mapped_column(String, nullable=True)
    transaction: Mapped[str | None] = mapped_column(String, nullable=True)
    type_bien: Mapped[str | None] = mapped_column(String, nullable=True)
    commune: Mapped[str | None] = mapped_column(String, nullable=True)
    quartier: Mapped[str | None] = mapped_column(String, nullable=True)
    prix: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    frequence_prix: Mapped[str | None] = mapped_column(String, nullable=True)
    surface_m2: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    nombre_pieces: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    nombre_chambres: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    parking: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    titre: Mapped[str | None] = mapped_column(Text, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    disponible: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")

    # Position exacte choisie par le propriétaire sur la carte (facultative)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)