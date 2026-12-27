"""In-memory branded PDF Booking Voucher generator (ReportLab Platypus)."""

from __future__ import annotations

import io
from typing import TYPE_CHECKING

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

if TYPE_CHECKING:
    from .models import Reservation


def build_booking_voucher_pdf(reservation: Reservation) -> bytes:
    """Builds a branded PDF booking confirmation voucher in memory (io.BytesIO)."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
        title=f"Voucher {reservation.reference_code}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "GlinnaTitle",
        parent=styles["Heading1"],
        fontSize=20,
        textColor=colors.HexColor("#1C3424"),
        spaceAfter=6,
    )
    sub_style = ParagraphStyle(
        "GlinnaSub",
        parent=styles["Normal"],
        fontSize=11,
        textColor=colors.HexColor("#B68D40"),
        spaceAfter=16,
    )
    body_style = ParagraphStyle(
        "GlinnaBody",
        parent=styles["Normal"],
        fontSize=10,
        leading=15,
        textColor=colors.HexColor("#1C3424"),
    )

    addons_list = ", ".join(a.name for a in reservation.addons.all()) or "Brak"
    rows = [
        ["Numer rezerwacji", reservation.reference_code],
        ["Gość", f"{reservation.guest_name} ({reservation.guest_email})"],
        ["Telefon", reservation.guest_phone],
        ["Domek", reservation.cabin.name],
        ["Termin pobytu", f"{reservation.check_in} -> {reservation.check_out}"],
        ["Liczba gości", str(reservation.guests_count)],
        ["Dodatki", addons_list],
        ["Status", reservation.get_status_display()],
        ["Kwota całkowita", f"{reservation.total_price} PLN"],
        ["Zadatek (30%)", f"{reservation.deposit_amount} PLN"],
    ]

    table = Table(rows, colWidths=[55 * mm, 115 * mm])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F5EFE6")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#1C3424")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D8D2C7")),
                ("PADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )

    story = [
        Paragraph("GLINNA PRZY PUSZCZY BUKOWEJ", title_style),
        Paragraph("VOUCHER POTWIERDZENIA REZERWACJI", sub_style),
        table,
        Spacer(1, 14 * mm),
        Paragraph(
            "Adres: Glinna, gmina Stare Czarnowo, woj. zachodniopomorskie | Tel: +48 501 067 881",
            body_style,
        ),
    ]
    doc.build(story)
    return buffer.getvalue()
