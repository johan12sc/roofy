# app/services/receipt_pdf.py
# Fabrique le reçu de loyer en PDF (format A5 à l'italienne, comme un carnet de reçus).
from __future__ import annotations

import io
import os
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A5, landscape
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from app.services.gestion_service import format_fcfa, number_to_words, periode_label

# Les signatures ne sont PAS dans le dossier des photos (servi publiquement sur /uploads) :
# elles ne sortent du serveur qu'imprimées dans un reçu.
PRIVATE_DIR = Path(os.getenv("PRIVATE_DIR", "private"))
SIGNATURES_DIR = PRIVATE_DIR / "signatures"

GREEN = HexColor("#1B7F55")
INK = HexColor("#18181B")
MUTE = HexColor("#6B7280")
LINE = HexColor("#E4E4E7")

MODES = {"especes": "Espèces", "mobile_money": "Mobile Money", "virement": "Virement"}


@dataclass
class ReceiptData:
    numero: str
    date_paiement: date
    periode: date
    montant: int
    mode: str
    reste_du_mois: int
    tenant_nom: str
    logement: str  # « Porte A3 »
    immeuble: str  # « Résidence Les Palmiers, Cocody Angré »
    proprietaire_nom: str
    proprietaire_telephone: str | None
    proprietaire_adresse: str | None
    signature_path: Path | None
    note: str | None = None


def _wrap(c: canvas.Canvas, text: str, font: str, size: float, width: float) -> list[str]:
    """Coupe un texte en lignes qui tiennent dans la largeur donnée."""
    lines, current = [], ""
    for word in text.split():
        trial = f"{current} {word}".strip()
        if c.stringWidth(trial, font, size) <= width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def build_receipt(data: ReceiptData) -> bytes:
    buffer = io.BytesIO()
    width, height = landscape(A5)
    c = canvas.Canvas(buffer, pagesize=(width, height))
    c.setTitle(f"Reçu {data.numero}")
    c.setAuthor(data.proprietaire_nom)
    margin = 14 * mm
    right = width - margin

    # Bandeau
    c.setFillColor(GREEN)
    c.rect(0, height - 6 * mm, width, 6 * mm, stroke=0, fill=1)

    y = height - 20 * mm
    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 18)
    c.drawString(margin, y, "REÇU DE LOYER")
    c.setFont("Helvetica", 9.5)
    c.setFillColor(MUTE)
    c.drawRightString(right, y + 4, f"N° {data.numero}")
    c.drawRightString(right, y - 8, f"Le {data.date_paiement.strftime('%d/%m/%Y')}")

    # Propriétaire
    y -= 9 * mm
    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 10.5)
    c.drawString(margin, y, data.proprietaire_nom)
    c.setFont("Helvetica", 9)
    c.setFillColor(MUTE)
    phone = data.proprietaire_telephone
    if phone and phone.isdigit() and len(phone) == 10:
        phone = " ".join(phone[i:i + 2] for i in range(0, 10, 2))  # 07 00 00 00 01
    details = [d for d in (phone, data.proprietaire_adresse) if d]
    if details:
        c.drawString(margin, y - 12, " · ".join(details))

    # Montant mis en avant
    y -= 12 * mm
    c.setStrokeColor(LINE)
    c.line(margin, y, right, y)
    y -= 10 * mm
    c.setFillColor(GREEN)
    c.setFont("Helvetica-Bold", 22)
    c.drawString(margin, y, format_fcfa(data.montant))
    c.setFillColor(MUTE)
    c.setFont("Helvetica", 9)
    c.drawRightString(right, y + 6, "Mode de paiement")
    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 10)
    c.drawRightString(right, y - 6, MODES.get(data.mode, data.mode))

    # Phrase du reçu
    y -= 10 * mm
    words = number_to_words(data.montant)
    phrase = (
        f"Reçu de {data.tenant_nom} la somme de {words} francs CFA "
        f"({format_fcfa(data.montant)}) pour le loyer du mois de {periode_label(data.periode)}, "
        f"logement {data.logement}, {data.immeuble}."
    )
    c.setFont("Helvetica", 10.5)
    c.setFillColor(INK)
    for line in _wrap(c, phrase, "Helvetica", 10.5, right - margin):
        c.drawString(margin, y, line)
        y -= 14

    if data.note:
        c.setFont("Helvetica-Oblique", 9)
        c.setFillColor(MUTE)
        for line in _wrap(c, f"Note : {data.note}", "Helvetica-Oblique", 9, right - margin):
            c.drawString(margin, y, line)
            y -= 12

    # Solde du mois
    y -= 4
    c.setFont("Helvetica-Bold", 10)
    if data.reste_du_mois > 0:
        c.setFillColor(HexColor("#B45309"))
        c.drawString(
            margin, y,
            f"Paiement partiel · reste à payer pour {periode_label(data.periode)} : "
            f"{format_fcfa(data.reste_du_mois)}",
        )
    else:
        c.setFillColor(GREEN)
        c.drawString(margin, y, f"Loyer de {periode_label(data.periode)} entièrement réglé.")

    # Signature
    sig_w, sig_h = 48 * mm, 18 * mm
    base = 16 * mm
    c.setFillColor(MUTE)
    c.setFont("Helvetica", 9)
    c.drawRightString(right, base + sig_h + 4 * mm, "Signature du propriétaire")
    if data.signature_path and data.signature_path.is_file():
        try:
            c.drawImage(
                ImageReader(str(data.signature_path)), right - sig_w, base + 2 * mm, sig_w, sig_h,
                preserveAspectRatio=True, anchor="e", mask="auto",
            )
        except Exception:
            pass  # image illisible : le reçu reste valable sans elle
    c.setStrokeColor(LINE)
    c.line(right - sig_w, base, right, base)
    c.setFillColor(INK)
    c.setFont("Helvetica", 9)
    c.drawRightString(right, base - 11, data.proprietaire_nom)

    c.setFillColor(MUTE)
    c.setFont("Helvetica", 7.5)
    c.drawString(margin, 8 * mm, "Reçu établi avec Roofy · à conserver par le locataire")

    c.showPage()
    c.save()
    return buffer.getvalue()
