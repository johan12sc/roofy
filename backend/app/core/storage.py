# app/core/storage.py
# Enregistrement des photos des biens.
# Tout le stockage passe par save_property_image() : pour passer plus tard à un
# stockage en ligne (R2, S3, Cloudinary), seule cette fonction change.
import os
import shutil
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile

# Dossier des photos. Sur ton PC : ./uploads. Sur Railway : mets la variable
# UPLOADS_DIR sur le chemin de montage du volume (ex. /data/uploads).
UPLOADS_DIR = Path(os.getenv("UPLOADS_DIR", "uploads"))

MAX_IMAGES_PER_PROPERTY = 10
MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 Mo par photo


def _extension_from_content(data: bytes) -> str | None:
    """Reconnaît le vrai format d'après le contenu du fichier (pas son nom)."""
    if data[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return None


async def save_property_image(property_id: int, file: UploadFile) -> str:
    """Enregistre une photo et renvoie son chemin public (ex. /uploads/properties/12/ab12.jpg)."""
    data = await file.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Photo trop lourde (5 Mo maximum)")

    extension = _extension_from_content(data)
    if extension is None:
        raise HTTPException(
            status_code=400, detail="Format non pris en charge (JPG, PNG ou WEBP)"
        )

    folder = UPLOADS_DIR / "properties" / str(property_id)
    folder.mkdir(parents=True, exist_ok=True)

    # Nom généré par le serveur : jamais celui envoyé par l'utilisateur
    filename = f"{uuid.uuid4().hex}{extension}"
    (folder / filename).write_bytes(data)

    return f"/uploads/properties/{property_id}/{filename}"


def delete_image_file(url: str) -> None:
    """Supprime le fichier d'une photo (uniquement dans le dossier des photos)."""
    prefix = "/uploads/"
    if not url.startswith(prefix):
        return  # lien externe : rien à supprimer sur le disque
    target = (UPLOADS_DIR / url[len(prefix):]).resolve()
    root = UPLOADS_DIR.resolve()
    if root in target.parents and target.is_file():
        target.unlink()


def delete_property_files(property_id: int) -> None:
    """Supprime tout le dossier de photos d'un bien."""
    shutil.rmtree(UPLOADS_DIR / "properties" / str(property_id), ignore_errors=True)