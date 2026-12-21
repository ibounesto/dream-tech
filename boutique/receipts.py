from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .templatetags.shop import gnf


def order_pdf(order):
    stream = BytesIO()
    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(stream, pagesize=A4, title=f"DREAM TECH - Commande {order.reference}")

    def paragraph(value):
        return Paragraph(escape(str(value)), styles["BodyText"])

    rows = [["Article", "Qté", "Prix unitaire", "Total"]]
    for line in order.lines.all():
        rows.append([paragraph(line.name), line.quantity, gnf(line.unit_price), gnf(line.total)])
    table = Table(rows, colWidths=[235, 36, 90, 90], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eaf0ff")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, 0), 1, colors.HexColor("#2549ce")),
    ]))
    paid = "Encaissement enregistré" if order.paid_at else "Encaissement non enregistré"
    doc.build([
        Paragraph("DREAM TECH Boutique", styles["Title"]),
        paragraph(f"Récapitulatif de commande {order.reference}"),
        paragraph(f"Client : {order.name} · Zone ou ville : {order.city}"),
        paragraph(f"Statut : {order.get_status_display()} · {paid}"),
        Spacer(1, 14), table, Spacer(1, 14),
        paragraph(f"Sous-total : {gnf(order.subtotal)}"),
        paragraph(f"Remise : {gnf(order.discount)}"),
        paragraph(f"Livraison : {gnf(order.delivery_fee)}"),
        paragraph(f"Total : {gnf(order.total)}"),
        paragraph(f"Remboursement enregistré : {gnf(order.refunded_amount)}"),
    ])
    stream.seek(0)
    return stream
