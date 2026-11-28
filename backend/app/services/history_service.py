# app/services/history_service.py
# Écriture de l'historique d'une personne (toujours filtré par user_id).
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.property_view import PropertyView
from app.models.search_history import SearchHistory

MAX_SEARCHES = 50  # gardées par personne
MAX_VIEWS = 50


MAX_MESSAGES = 60  # par conversation gardée


async def _conversation(db: AsyncSession, user_id: int, session_id: str) -> SearchHistory | None:
    """La ligne d'historique de cette conversation, si elle appartient à cette personne."""
    rows = await db.execute(
        select(SearchHistory)
        .where(SearchHistory.user_id == user_id, SearchHistory.session_id == session_id)
        .order_by(SearchHistory.id.desc())
        .limit(1)
    )
    return rows.scalar_one_or_none()


async def append_messages(db: AsyncSession, user_id: int, session_id: str, messages: list[dict]) -> None:
    """Ajoute des messages à la conversation gardée (sans effet si elle a été effacée)."""
    row = await _conversation(db, user_id, session_id)
    if row is None:
        return
    row.messages = [*(row.messages or []), *messages][-MAX_MESSAGES:]
    await db.commit()


async def extend_last_results(db: AsyncSession, user_id: int, session_id: str, results: list[dict]) -> None:
    """« Voir plus » : les biens ajoutés rejoignent la dernière liste de résultats gardée."""
    row = await _conversation(db, user_id, session_id)
    if row is None:
        return
    messages = [dict(m) for m in (row.messages or [])]
    for message in reversed(messages):
        if message.get("results") is not None:
            seen = {r["id"] for r in message["results"]}
            message["results"] = [*message["results"], *(r for r in results if r["id"] not in seen)]
            row.messages = messages
            await db.commit()
            return


async def record_search(db: AsyncSession, user_id: int, query: str, session_id: str | None = None) -> None:
    """Ajoute une recherche en tête de l'historique de cette personne (sans doublon)."""
    q = (query or "").strip()[:120]
    if not q:
        return
    await db.execute(
        delete(SearchHistory).where(
            SearchHistory.user_id == user_id, func.lower(SearchHistory.query) == q.lower()
        )
    )
    db.add(SearchHistory(user_id=user_id, query=q, session_id=session_id, messages=[]))
    await db.flush()
    # On ne garde que les plus récentes
    too_old = (
        select(SearchHistory.id)
        .where(SearchHistory.user_id == user_id)
        .order_by(SearchHistory.id.desc())
        .offset(MAX_SEARCHES)
    )
    await db.execute(delete(SearchHistory).where(SearchHistory.id.in_(too_old)))
    await db.commit()


async def record_view(db: AsyncSession, user_id: int, property_id: int) -> None:
    """Note qu'une personne a ouvert un bien (remet la date à jour s'il y est déjà)."""
    await db.execute(
        pg_insert(PropertyView)
        .values(user_id=user_id, property_id=property_id)
        .on_conflict_do_update(
            index_elements=[PropertyView.user_id, PropertyView.property_id],
            set_={"viewed_at": func.now()},
        )
    )
    too_old = (
        select(PropertyView.id)
        .where(PropertyView.user_id == user_id)
        .order_by(PropertyView.viewed_at.desc(), PropertyView.id.desc())
        .offset(MAX_VIEWS)
    )
    await db.execute(delete(PropertyView).where(PropertyView.id.in_(too_old)))
    await db.commit()
