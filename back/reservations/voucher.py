"""In-memory branded PDF Booking Voucher generator (ReportLab Platypus, UTF-8 Polish)."""

from __future__ import annotations

import io
from pathlib import Path
from typing import TYPE_CHECKING

from django.conf import settings
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

if TYPE_CHECKING:
    from .models import Reservation

_FONT_REGULAR = "Helvetica"
_FONT_BOLD = "Helvetica-Bold"
_FONTS_REGISTERED = False


def _ensure_utf8_fonts() -> tuple[str, str]:
    """Registers a UTF-8 TrueType font supporting Polish diacritics (ą ć ę ł ń ó ś ź ż)."""
    global _FONT_REGULAR, _FONT_BOLD, _FONTS_REGISTERED
    if _FONTS_REGISTERED:
        return _FONT_REGULAR, _FONT_BOLD

    candidates = [
        (
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
            "GlinnaSans",
            "GlinnaSans-Bold",
        ),
        (
            Path("C:/Windows/Fonts/arial.ttf"),
            Path("C:/Windows/Fonts/arialbd.ttf"),
            "GlinnaArial",
            "GlinnaArial-Bold",
        ),
    ]
    for reg_path, bold_path, reg_name, bold_name in candidates:
        if reg_path.exists() and bold_path.exists():
            pdfmetrics.registerFont(TTFont(reg_name, str(reg_path)))
            pdfmetrics.registerFont(TTFont(bold_name, str(bold_path)))
            _FONT_REGULAR = reg_name
            _FONT_BOLD = bold_name
            break

    _FONTS_REGISTERED = True
    return _FONT_REGULAR, _FONT_BOLD


def build_booking_voucher_pdf(reservation: Reservation) -> bytes:
    """Builds a branded dark-forest & gold PDF booking voucher in memory (io.BytesIO)."""
    font_reg, font_bold = _ensure_utf8_fonts()

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"Voucher {reservation.reference_code}",
    )

    styles = getSampleStyleSheet()
    header_title_style = ParagraphStyle(
        "GlinnaHeaderTitle",
        parent=styles["Heading1"],
        fontName=font_bold,
        fontSize=19,
        leading=24,
        textColor=colors.HexColor("#F5EFE6"),
        spaceAfter=4,
    )
    header_sub_style = ParagraphStyle(
        "GlinnaHeaderSub",
        parent=styles["Normal"],
        fontName=font_reg,
        fontSize=10,
        textColor=colors.HexColor("#D4A853"),
    )
    notice_style = ParagraphStyle(
        "GlinnaNotice",
        parent=styles["Normal"],
        fontName=font_reg,
        fontSize=9,
        leading=14,
        textColor=colors.HexColor("#1C3424"),
    )
    footer_style = ParagraphStyle(
        "GlinnaFooter",
        parent=styles["Normal"],
        fontName=font_bold,
        fontSize=9,
        leading=14,
        textColor=colors.HexColor("#174B46"),
    )

    # Branded Dark Forest Green Header Banner with Logo
    logo_path = Path(settings.PROJECT_ROOT) / "front" / "static" / "img" / "logo" / "logo-ref.jpg"
    header_text = [
        Paragraph("GLINNA PRZY PUSZCZY BUKOWEJ", header_title_style),
        Paragraph("VOUCHER POTWIERDZENIA REZERWACJI", header_sub_style),
    ]
    if logo_path.exists():
        logo_img = Image(str(logo_path), width=28 * mm, height=20 * mm)
        banner_table = Table([[logo_img, header_text]], colWidths=[34 * mm, 140 * mm])
    else:
        banner_table = Table([[header_text]], colWidths=[174 * mm])

    banner_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#1C3424")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                ("TOPPADDING", (0, 0), (-1, -1), 12),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
                ("LINEBELOW", (0, 0), (-1, -1), 3, colors.HexColor("#B68D40")),
            ]
        )
    )

    addons_list = ", ".join(a.name for a in reservation.addons.all()) or "Brak"
    rows = [
        ["Numer rezerwacji", reservation.reference_code],
        ["Gość", f"{reservation.guest_name} ({reservation.guest_email})"],
        ["Telefon", reservation.guest_phone],
        ["Domek", reservation.cabin.name],
        ["Termin pobytu", f"{reservation.check_in} → {reservation.check_out}"],
        ["Liczba gości", str(reservation.guests_count)],
        ["Dodatki", addons_list],
        ["Status", reservation.get_status_display()],
        ["Kwota całkowita", f"{reservation.total_price} PLN"],
        ["Zadatek (30%)", f"{reservation.deposit_amount} PLN"],
    ]

    table = Table(rows, colWidths=[56 * mm, 118 * mm])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#174B46")),
                ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#F5EFE6")),
                ("BACKGROUND", (1, 0), (1, -1), colors.HexColor("#F5EFE6")),
                ("TEXTCOLOR", (1, 0), (1, -1), colors.HexColor("#1C3424")),
                ("FONTNAME", (0, 0), (0, -1), font_bold),
                ("FONTNAME", (1, 0), (1, -1), font_reg),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("GRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#D4A853")),
                ("PADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )

    policy_box = Table(
        [
            [
                Paragraph(
                    "<b>Ważne informacje dotyczące anulowania i zwrotu zadatku:</b><br/>"
                    "Dla zwrotu zadatku w przypadku anulowania zamówienia prosimy o kontakt z "
                    "managerem kompleksu — manager zapyta o numer tej rezerwacji. "
                    "Anulowanie rezerwacji ze statusem «Oczekuje» jest możliwe w każdej chwili, "
                    "natomiast przy statusie «Potwierdzono» — nie później niż 48 godzin przed "
                    "przyjazdem (w tym przypadku prosimy o kontakt z managerem kompleksu).",
                    notice_style,
                )
            ]
        ],
        colWidths=[174 * mm],
    )
    policy_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#EFE6D8")),
                ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#174B46")),
                ("PADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )

    story = [
        banner_table,
        Spacer(1, 8 * mm),
        table,
        Spacer(1, 8 * mm),
        policy_box,
        Spacer(1, 6 * mm),
        Paragraph(
            "Adres: Glinna, gmina Stare Czarnowo, woj. zachodniopomorskie | Tel: +48 501 067 881",
            footer_style,
        ),
    ]
    doc.build(story)
    return buffer.getvalue()
