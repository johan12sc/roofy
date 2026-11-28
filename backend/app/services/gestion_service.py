# app/services/gestion_service.py
# Règles de la gestion locative : quels mois sont dus, ce qui a été payé, ce qui reste.
#
# Pour un mois donné, une location en cours doit :
#   - rien, si le mois est couvert par l'avance versée à l'entrée  -> « avance »
#   - son loyer sinon. Selon ce qui a été versé pour ce mois :
#       tout ou plus      -> « paye »
#       une partie        -> « partiel »
#       rien              -> « impaye »
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

MOIS_FR = [
    "janvier", "février", "mars", "avril", "mai", "juin",
    "juillet", "août", "septembre", "octobre", "novembre", "décembre",
]


# --- Mois ---------------------------------------------------------------------------------
def month_start(d: date) -> date:
    return date(d.year, d.month, 1)


def add_months(d: date, n: int) -> date:
    total = d.year * 12 + (d.month - 1) + n
    return date(total // 12, total % 12 + 1, 1)


def parse_periode(value: str) -> date:
    """'2026-11' -> date(2026, 11, 1)"""
    year, month = value.split("-")
    return date(int(year), int(month), 1)


def format_periode(d: date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def periode_label(d: date) -> str:
    """date(2026, 11, 1) -> 'novembre 2026'"""
    return f"{MOIS_FR[d.month - 1]} {d.year}"


# --- Règles d'une location ----------------------------------------------------------------
@dataclass
class LeaseTerms:
    date_debut: date
    date_fin: date | None
    loyer: int
    avance_mois: int


def is_active(terms: LeaseTerms, periode: date) -> bool:
    """La location court-elle pendant ce mois ?"""
    if month_start(terms.date_debut) > periode:
        return False
    return terms.date_fin is None or month_start(terms.date_fin) >= periode


def covered_by_advance(terms: LeaseTerms, periode: date) -> bool:
    first = month_start(terms.date_debut)
    return first <= periode < add_months(first, terms.avance_mois)


def amount_due(terms: LeaseTerms, periode: date) -> int:
    if not is_active(terms, periode) or covered_by_advance(terms, periode):
        return 0
    return terms.loyer


def month_status(terms: LeaseTerms, periode: date, paid: int) -> tuple[str, int]:
    """(statut, reste à payer) pour un mois."""
    if covered_by_advance(terms, periode):
        return "avance", 0
    due = amount_due(terms, periode)
    reste = max(due - paid, 0)
    if reste == 0:
        return "paye", 0
    return ("partiel" if paid > 0 else "impaye"), reste


def arrears(terms: LeaseTerms, paid_by_month: dict[date, int], before: date) -> int:
    """Loyers non payés des mois qui précèdent `before` (non compris)."""
    total = 0
    m = month_start(terms.date_debut)
    while m < before:
        if not is_active(terms, m):
            break
        total += max(amount_due(terms, m) - paid_by_month.get(m, 0), 0)
        m = add_months(m, 1)
    return total


# --- Montant en lettres (pour le reçu) ----------------------------------------------------
_UNITS = [
    "zéro", "un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf",
    "dix", "onze", "douze", "treize", "quatorze", "quinze", "seize",
    "dix-sept", "dix-huit", "dix-neuf",
]
_TENS = ["", "", "vingt", "trente", "quarante", "cinquante", "soixante"]


def _below_100(n: int) -> str:
    if n < 20:
        return _UNITS[n]
    if n < 70:
        tens, unit = divmod(n, 10)
        if unit == 0:
            return _TENS[tens]
        if unit == 1:
            return f"{_TENS[tens]} et un"
        return f"{_TENS[tens]}-{_UNITS[unit]}"
    if n < 80:  # 70 à 79 : soixante-dix, soixante et onze...
        rest = n - 60
        return "soixante et onze" if rest == 11 else f"soixante-{_UNITS[rest]}"
    rest = n - 80  # 80 à 99 : quatre-vingts, quatre-vingt-un...
    return "quatre-vingts" if rest == 0 else f"quatre-vingt-{_UNITS[rest]}"


def _below_1000(n: int) -> str:
    hundreds, rest = divmod(n, 100)
    parts = []
    if hundreds:
        if hundreds == 1:
            parts.append("cent")
        else:
            parts.append(f"{_UNITS[hundreds]} cent" + ("s" if rest == 0 else ""))
    if rest:
        parts.append(_below_100(rest))
    return " ".join(parts)


def number_to_words(n: int) -> str:
    """75000 -> 'soixante-quinze mille' (règles d'avant 1990, les plus courantes sur les reçus)."""
    if n == 0:
        return "zéro"
    parts = []
    for value, singular, plural in (
        (1_000_000_000, "milliard", "milliards"),
        (1_000_000, "million", "millions"),
    ):
        count, n = divmod(n, value)
        if count:
            parts.append(f"{number_to_words(count)} {singular if count == 1 else plural}")
    thousands, n = divmod(n, 1000)
    if thousands:
        if thousands == 1:
            parts.append("mille")
        else:
            # « deux cent mille », « quatre-vingt mille » : pas de s devant mille
            words = _below_1000(thousands)
            if words.endswith("cents"):
                words = words[:-1]
            if words.endswith("quatre-vingts"):
                words = words[:-1]
            parts.append(f"{words} mille")
    if n:
        parts.append(_below_1000(n))
    return " ".join(parts)


def format_fcfa(n: int) -> str:
    """110000 -> '110 000 FCFA'"""
    return f"{n:,}".replace(",", " ") + " FCFA"


def whatsapp_number(telephone: str) -> str:
    """Numéro local ivoirien (10 chiffres) -> format international pour wa.me."""
    digits = "".join(c for c in telephone if c.isdigit())
    if len(digits) == 10:
        return "225" + digits
    return digits
