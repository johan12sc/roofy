# app/services/memory_service.py
# Mémoire de conversation de l'IA : une ligne en base par session (table search_sessions).
# La session appartient à la personne connectée : on ne relit jamais la session de quelqu'un d'autre.
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.search_session import SearchSession

SESSION_TTL_DAYS = 30  # les sessions inactives depuis plus longtemps sont supprimées


async def load_session(
    db: AsyncSession, session_id: Optional[str], user_id: Optional[int]
) -> SearchSession:
    """Retrouve la session de CETTE personne, sinon en ouvre une nouvelle.

    Si l'identifiant n'existe pas, ou appartient à quelqu'un d'autre, on ne le réutilise
    jamais : on crée une session neuve avec un identifiant choisi par le serveur.
    """
    if session_id:
        row = (
            await db.execute(select(SearchSession).where(SearchSession.session_id == session_id))
        ).scalar_one_or_none()
        if row is not None and row.user_id == user_id:
            return row

    # Nouvelle session : on en profite pour supprimer les très anciennes
    cutoff = datetime.now(timezone.utc) - timedelta(days=SESSION_TTL_DAYS)
    await db.execute(delete(SearchSession).where(SearchSession.updated_at < cutoff))

    row = SearchSession(
        session_id=str(uuid.uuid4()),
        user_id=user_id,
        filters={},
        first_query=None,
        updated_at=datetime.now(timezone.utc),
    )
    db.add(row)
    return row


async def save_session(db: AsyncSession, session: SearchSession) -> None:
    session.updated_at = datetime.now(timezone.utc)
    db.add(session)
    await db.commit()


def get_session_filters(session: SearchSession) -> dict:
    """Retourne uniquement les filtres (dictionnaire à plat)."""
    return dict(session.filters or {})


def is_first_turn(session: SearchSession) -> bool:
    """Vrai tant que la première demande n'a pas été enregistrée."""
    return session.first_query is None


def update_session_filters(session: SearchSession, new_filters: dict) -> dict:
    """Met à jour les filtres en ignorant les valeurs None."""
    old = dict(session.filters or {})

    # Nouveau quartier sans commune : l'ancienne commune n'est plus fiable
    if (new_filters.get("quartier")
            and "commune" not in new_filters
            and new_filters["quartier"] != old.get("quartier")):
        old.pop("commune", None)

    # Nouvelle commune sans quartier : l'ancien quartier n'est plus fiable
    if (new_filters.get("commune")
            and "quartier" not in new_filters
            and new_filters["commune"] != old.get("commune")):
        old.pop("quartier", None)

    for key, value in new_filters.items():
        if value is not None:
            old[key] = value

    session.filters = old  # on remplace le dictionnaire : SQLAlchemy voit le changement
    return old


def set_first_query(session: SearchSession, query: str) -> None:
    """Enregistre la toute première demande de l'utilisateur."""
    if session.first_query is None:
        session.first_query = query


def get_ml_query(session: SearchSession, current_query: str) -> str:
    """Combine la première demande et le message actuel pour le classement ML."""
    first = session.first_query
    if first and first != current_query:
        return f"{first} {current_query}"
    return current_query
