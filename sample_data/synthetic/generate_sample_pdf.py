"""
Generates synthetic PDF evidence document for testing and demo.
"""

from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def generate_security_pdf():
    output_path = Path(__file__).parent / "security_incident_report.pdf"
    doc = SimpleDocTemplate(str(output_path), pagesize=letter)
    styles = getSampleStyleSheet()

    h1 = ParagraphStyle("H1", parent=styles["Heading1"], fontSize=18, textColor=colors.HexColor("#0f172a"))
    body = ParagraphStyle("B", parent=styles["Normal"], fontSize=10, leading=14, textColor=colors.HexColor("#334155"))

    elements = [
        Paragraph("FORENSIC SECURITY AUDIT: INCIDENT 2024-EX-88", h1),
        Spacer(1, 10),
        Paragraph(
            "On October 15, 2024 at 09:15 AM EST, an external IP 198.51.100.42 initiated multiple brute-force "
            "authentication queries against the primary gateway. Suspect Marcus Vance successfully downloaded "
            "sensitive credentials.",
            body,
        ),
        Spacer(1, 10),
        Paragraph(
            "At 10:30 AM, an unauthorized wire transfer of $350,000 was executed to Zurich Capital Bank. "
            "Director Alice Smith notified the security operations center.",
            body,
        ),
        Spacer(1, 10),
        Paragraph(
            "Det. Sarah Connor interviewed David Chen on 2024-10-16T11:00:00Z regarding database access logs.",
            body,
        ),
    ]

    doc.build(elements)
    print(f"Generated synthetic PDF evidence at: {output_path}")


if __name__ == "__main__":
    generate_security_pdf()
