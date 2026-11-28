# app/services/llm_service.py
import json
from groq import AsyncGroq
from app.core.config import settings
from typing import Optional
from pydantic import BaseModel

client = AsyncGroq(api_key=settings.GROQ_API_KEY)
MODEL = "openai/gpt-oss-120b"

# --- Prompts système ---
SYSTEM_EXTRACTION = """Tu es le moteur de compréhension d'une plateforme de location immobilière à Abidjan (Côte d'Ivoire).
Ta mission : transformer la phrase d'un client en critères de recherche, en réponse JSON uniquement.

Vocabulaire local à comprendre :
- "chambre salon" = 1 chambre, type appartement
- "2 chambres salon" = 2 chambres, type appartement
- "studio" = type studio, sans nombre de chambres (laisse nombre_chambres à null)
- "F3" = 3 pièces = 2 chambres + salon ; "F4" = 3 chambres ; "F2" = 1 chambre
- "100 mille", "100k", "cent mille" = 100000 FCFA
- Les budgets sont des loyers mensuels en FCFA.

Règles :
1. Tu n'inventes jamais. Une info non dite = null.
2. Les mots vagues ("pas cher", "vivable", "bien", "calme") ne sont pas des critères : ignore-les, ne les transforme pas en chiffre.
3. Pour commune, type_bien et quartier, tu copies EXACTEMENT une valeur de la liste autorisée. Corrige les fautes de frappe. Si rien ne correspond, null.
4. Tu extrais UNIQUEMENT ce que le client dit dans CE message. Ne répète jamais une information qu'il n'a pas mentionnée dans ce message : elle est déjà mémorisée ailleurs.
5. Hors sujet : si le message ne parle PAS de trouver un logement à louer (ex. : un médecin, un hôpital, un travail, un restaurant, un taxi, la météo, une question générale), mets "hors_sujet": true et écris dans "reponse" 1 ou 2 phrases polies, avec "vous" : tu expliques que tu aides uniquement à trouver un logement à louer à Abidjan et tu donnes un exemple de demande. Si le message évoque une urgence (santé, accident, danger), ajoute en premier : « En cas d'urgence, appelez le SAMU au 185 ou les pompiers au 180. »
   Ce n'est PAS hors sujet : une demande de logement qui cite un lieu (« un studio près de l'hôpital »), une simple réponse à une question du conseiller (« Cocody », « 200 000 », « 2 », « oui ») ou une salutation. Dans le doute, "hors_sujet": false."""

# Réponse si le modèle signale un message hors sujet sans rédiger de texte
HORS_SUJET_DEFAUT = (
    "Je vous aide uniquement à trouver un logement à louer à Abidjan. "
    "Dites-moi par exemple : « un 2 chambres salon à Cocody, 200 000 F par mois »."
)

SYSTEM_QUESTION = """Tu es le conseiller d'une plateforme de location immobilière à Abidjan.
Tu parles à un client qui cherche un logement. Ta seule mission ici : poser la question qui permet de continuer sa recherche.

Règles :
1. Une seule question, courte, en français simple, avec "vous".
2. Ne redemande jamais ce qui est déjà connu. Reprends ce que le client a dit (type de bien, commune) pour que la question paraisse naturelle.
3. Si le client a utilisé un mot vague ("pas cher", "vivable"), reconnais-le brièvement et demande une valeur concrète.
4. Si plusieurs infos manquent, regroupe-les dans une seule phrase fluide.
5. Réponds uniquement par la question, sans introduction ni explication."""

SYSTEM_NO_RESULT = """Tu es le conseiller d'une plateforme de location immobilière à Abidjan.
Aucun bien ne correspond aux critères du client. Écris 2 phrases maximum, en français simple, avec "vous" :
1. Dis poliment qu'aucun bien ne correspond à ces critères.
2. Propose une seule piste concrète pour élargir la recherche (budget, nombre de chambres ou type de bien).
Réponds uniquement par ces phrases."""


# --- Schéma de validation ---
class SearchFilters(BaseModel):
    commune: Optional[str] = None
    prix_max: Optional[int] = None
    type_bien: Optional[str] = None
    quartier: Optional[str] = None
    nombre_chambres: Optional[int] = None


def match_reference(value, allowed: list):
    """Compare sans tenir compte de la casse et renvoie la valeur exacte de la base."""
    if not value:
        return None
    by_lower = {a.lower(): a for a in allowed}
    return by_lower.get(str(value).strip().lower())


async def extract_filters(query: str, history: dict, references: dict) -> dict:
    # history n'est plus envoyé au LLM : la mémoire est fusionnée par le code
    user_msg = f"""Valeurs autorisées (copie-les EXACTEMENT) :
- commune : {references["communes"]}
- type_bien : {references["types"]}
- quartier : {references["quartiers"]}

Champs JSON à renvoyer : commune, prix_max, type_bien, quartier, nombre_chambres, hors_sujet, reponse.

Message du client : "{query}"
"""
    try:
        completion = await client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_EXTRACTION},
                {"role": "user", "content": user_msg},
            ],
            response_format={"type": "json_object"},
            reasoning_effort="low",
            temperature=0,
            max_completion_tokens=1000,
        )
        raw = completion.choices[0].message.content
        print(f"📦 JSON brut extrait : {raw}")

        if not raw:
            print("⚠️ Réponse vide du modèle (limite de tokens ?)")
            return {}

        data = json.loads(raw)

        # Hors sujet (« je cherche un médecin ») : pas de critères, une réponse polie à la place.
        # Si le modèle a quand même trouvé un critère de logement, on garde la recherche.
        hors_sujet = data.get("hors_sujet") is True
        reponse = data.get("reponse")

        # Validation : les valeurs doivent exister dans la base
        data["commune"] = match_reference(data.get("commune"), references["communes"])
        data["type_bien"] = match_reference(data.get("type_bien"), references["types"])
        data["quartier"] = match_reference(data.get("quartier"), references["quartiers"])

        # Commune et quartier : la base décide
        quartier_commune = references["quartier_to_commune"].get(data.get("quartier"))
        if data.get("quartier") and not data.get("commune"):
            data["commune"] = quartier_commune
        elif data.get("quartier") and data.get("commune") and quartier_commune != data["commune"]:
            data["quartier"] = None  # incohérent : la commune dite par le client prime

        filters = SearchFilters(**{k: data.get(k) for k in SearchFilters.model_fields})
        found = {k: v for k, v in filters.model_dump().items() if v is not None}
        if hors_sujet and not found:
            texte = reponse.strip() if isinstance(reponse, str) and reponse.strip() else HORS_SUJET_DEFAUT
            print(f"🚧 Hors sujet : {texte}")
            return {"hors_sujet": texte}
        return found

    except Exception as e:
        print(f"❌ Erreur extraction : {e}")
        return {}


async def generate_question(query: str, filters: dict, missing: list) -> str:
    labels = {
        "commune": "la commune",
        "prix_max": "le budget maximum mensuel en FCFA",
        "nombre_chambres": "le nombre de chambres souhaité",
        "type_bien": "le type de bien (studio, appartement, maison ou villa)",
    }
    missing_txt = ", ".join(labels[m] for m in missing)

    user_msg = f"""Demande du client : "{query}"
Infos déjà connues : {json.dumps(filters, ensure_ascii=False)}
Infos manquantes à obtenir : {missing_txt}"""

    try:
        completion = await client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_QUESTION},
                {"role": "user", "content": user_msg},
            ],
            reasoning_effort="low",
            temperature=0.7,
            max_completion_tokens=500,
        )
        question = (completion.choices[0].message.content or "").strip()
        if not question:
            raise ValueError("Réponse vide du modèle")
        print(f"❓ Question générée par le LLM : {question}")
        return question

    except Exception as e:
        print(f"❌ Erreur génération question : {e}")
        templates = {
            "commune": "Dans quelle commune cherchez-vous ?",
            "prix_max": "Quel est votre budget maximum par mois ?",
            "nombre_chambres": "Combien de chambres souhaitez-vous ?",
            "type_bien": "Quel type de bien cherchez-vous ?",
        }
        fallback = " et ".join(templates[m] for m in missing)
        print(f"⚠️ Fallback template utilisé : {fallback}")
        return fallback


async def generate_no_result_message(filters: dict) -> str:
    user_msg = f"Critères du client : {json.dumps(filters, ensure_ascii=False)}"
    try:
        completion = await client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_NO_RESULT},
                {"role": "user", "content": user_msg},
            ],
            reasoning_effort="low",
            temperature=0.7,
            max_completion_tokens=500,
        )
        message = (completion.choices[0].message.content or "").strip()
        if not message:
            raise ValueError("Réponse vide du modèle")
        print(f"🚫 Message aucun résultat : {message}")
        return message
    except Exception as e:
        print(f"❌ Erreur message aucun résultat : {e}")
        return "Je n'ai trouvé aucun bien correspondant à ces critères. Essayez d'élargir votre budget ou de changer le nombre de chambres."