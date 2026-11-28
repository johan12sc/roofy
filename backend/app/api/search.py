# app/api/search.py
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.api.properties import _first_images, optional_user
from app.db.session import get_db
from app.models.property import Property
from app.models.search_session import SearchSession
from app.models.user import User
from app.schemas.search import (
    SearchRequest, SearchResponse, SuccessResponse,
    ClarificationResponse, SearchResult, MoreRequest,
)
from app.services.llm_service import (
    extract_filters, generate_question, generate_no_result_message,
)
from app.services.ml_service import get_ml_model, get_ranking_scores, COMMUNES, TYPES
from app.services.history_service import append_messages, extend_last_results, record_search

PAGE_SIZE = 10  # biens renvoyés par page de résultats
from app.services.memory_service import (
    load_session,
    save_session,
    get_session_filters,
    update_session_filters,
    is_first_turn,
    set_first_query,
    get_ml_query,
)

router = APIRouter(prefix="/search", tags=["Recherche"])


async def get_references(db: AsyncSession) -> dict:
    """Valeurs uniques réelles de la base (communes, types, quartiers).

    Les communes et les types connus du modèle ML sont TOUJOURS inclus : l'IA
    comprend donc les demandes même si la base contient peu de biens (ou aucun).
    """
    communes = (await db.execute(select(Property.commune).distinct())).scalars().all()
    types = (await db.execute(select(Property.type_bien).distinct())).scalars().all()
    pairs = (await db.execute(
        select(Property.quartier, Property.commune).distinct()
    )).all()
    quartier_to_commune = {q: c for q, c in pairs if q and c}
    return {
        "communes": sorted(set(COMMUNES) | {c for c in communes if c}),
        "types": sorted(set(TYPES) | {t for t in types if t}),
        "quartiers": list(quartier_to_commune.keys()),
        "quartier_to_commune": quartier_to_commune,
    }


async def find_properties(db: AsyncSession, filters: dict) -> list[Property]:
    """Les biens disponibles qui respectent les critères."""
    stmt = select(Property).where(Property.disponible == True)
    if filters.get("type_bien"):
        stmt = stmt.where(Property.type_bien == filters["type_bien"])
    if filters.get("commune"):
        stmt = stmt.where(Property.commune == filters["commune"])
    if filters.get("quartier"):
        stmt = stmt.where(Property.quartier == filters["quartier"])
    if filters.get("prix_max"):
        stmt = stmt.where(Property.prix <= filters["prix_max"])
    if filters.get("nombre_chambres"):
        stmt = stmt.where(Property.nombre_chambres == filters["nombre_chambres"])
    properties = list((await db.execute(stmt)).scalars().all())
    # Photo principale de chaque bien, pour les cartes de résultats du chat
    first = await _first_images(db, [p.id for p in properties])
    for p in properties:
        p.image_url = first.get(p.id)
    return properties


async def rank(ml_model, ml_query: str, properties: list[Property]) -> list[SearchResult]:
    """Tous les biens trouvés, du plus pertinent au moins pertinent (ordre stable)."""
    scores = await get_ranking_scores(ml_model, ml_query, properties)
    print(f"🧠 ML query : {ml_query} | scores min/max : {min(scores):.4f} / {max(scores):.4f}")
    results = [
        SearchResult(property=prop, score=float(score))
        for prop, score in zip(properties, scores)
    ]
    results.sort(key=lambda r: (-r.score, r.property.id))
    return results


def stored(results: list[SearchResult]) -> list[dict]:
    """Ce qu'on garde d'une liste de résultats dans la conversation."""
    return [{"id": r.property.id, "score": r.score} for r in results]


@router.post("/", response_model=SearchResponse)
async def search_properties(
    request: SearchRequest,
    db: AsyncSession = Depends(get_db),
    ml_model=Depends(get_ml_model),
    user: Optional[User] = Depends(optional_user),
):
    # Qui cherche ? Le compte du token (jamais un identifiant envoyé par le client).
    # Visiteur non connecté : la recherche marche, mais rien n'est gardé dans un historique.
    user_id = user.id if user else None

    # 1. La session de CETTE personne (une session qui appartient à quelqu'un d'autre
    #    n'est jamais relue : on en ouvre une nouvelle)
    session = await load_session(db, request.session_id, user_id)
    session_id = session.session_id

    # 2. Premier tour ? (AVANT d'enregistrer la demande)
    first_turn = is_first_turn(session)

    # 3. Filtres déjà connus
    history = get_session_filters(session)

    # 4. Références réelles de la base
    references = await get_references(db)

    # 5. Extraction par le LLM
    new_filters = await extract_filters(request.query, history, references)

    # 6. Hors sujet (« je cherche un médecin ») : on répond sans chercher de logement,
    #    et on ne garde rien de ce message (ni critère, ni phrase pour le classement)
    hors_sujet = new_filters.pop("hors_sujet", None)
    if hors_sujet:
        await save_session(db, session)
        return ClarificationResponse(session_id=session_id, message=hors_sujet, missing_fields=[])

    # Enregistrer la première demande (contexte ML)
    set_first_query(session, request.query)
    update_session_filters(session, new_filters)
    current_filters = get_session_filters(session)

    # 7. On garde la mémoire de la session (et la phrase qui servira au classement),
    #    et la recherche dans l'historique de la personne (une seule fois par conversation :
    #    la demande de départ, pas les réponses aux questions)
    ml_query = get_ml_query(session, request.query)
    session.last_query = ml_query
    await save_session(db, session)
    if user_id is not None and first_turn:
        await record_search(db, user_id, request.query, session_id)

    # La conversation est gardée avec la recherche, pour la rouvrir depuis l'historique
    async def remember(answer: dict) -> None:
        if user_id is not None:
            await append_messages(
                db, user_id, session_id,
                [{"role": "user", "text": request.query}, {"role": "assistant", **answer}],
            )

    # 8. Le code décide quels champs manquent
    missing_required = [f for f in ("commune", "prix_max") if not current_filters.get(f)]

    missing_optional = []
    if first_turn:
        if not current_filters.get("type_bien"):
            missing_optional.append("type_bien")
        # Un studio est une seule pièce : on ne demande pas le nombre de chambres
        if not current_filters.get("nombre_chambres") and current_filters.get("type_bien") != "studio":
            missing_optional.append("nombre_chambres")

    missing_fields = missing_required + missing_optional

    # 9. Clarification : le LLM rédige la question
    if missing_fields:
        question = await generate_question(request.query, current_filters, missing_fields)
        await remember({"text": question})
        return ClarificationResponse(
            session_id=session_id,
            message=question,
            missing_fields=missing_fields,
        )

    # 10. Recherche SQL
    properties = await find_properties(db, current_filters)

    # 11. Aucun résultat : message rédigé par le LLM
    if not properties:
        message = await generate_no_result_message(current_filters)
        await remember({"text": message})
        return SuccessResponse(session_id=session_id, results=[], total=0, message=message)

    # 12. Classement ML : on renvoie la première page, « Voir plus » donne la suite
    results = await rank(ml_model, ml_query, properties)
    page = results[:PAGE_SIZE]
    await remember({"text": "", "results": stored(page), "total": len(results)})
    return SuccessResponse(session_id=session_id, results=page, total=len(results))


# La suite des résultats de la recherche en cours : mêmes critères, même classement, sans IA
@router.post("/more", response_model=SuccessResponse)
async def more_results(
    request: MoreRequest,
    db: AsyncSession = Depends(get_db),
    ml_model=Depends(get_ml_model),
    user: Optional[User] = Depends(optional_user),
):
    user_id = user.id if user else None
    row = (
        await db.execute(select(SearchSession).where(SearchSession.session_id == request.session_id))
    ).scalar_one_or_none()
    # Une session qui appartient à quelqu'un d'autre est traitée comme inexistante
    if row is None or row.user_id != user_id or not row.last_query:
        raise HTTPException(status_code=404, detail="Cette recherche a expiré. Relancez-la.")

    session_id, ml_query = row.session_id, row.last_query
    properties = await find_properties(db, get_session_filters(row))
    if not properties:
        return SuccessResponse(session_id=session_id, results=[], total=0)

    results = await rank(ml_model, ml_query, properties)
    page = results[request.offset : request.offset + PAGE_SIZE]
    if user_id is not None and page:
        await extend_last_results(db, user_id, session_id, stored(page))
    return SuccessResponse(session_id=session_id, results=page, total=len(results))