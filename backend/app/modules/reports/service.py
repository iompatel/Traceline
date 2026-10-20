"""
Report Generation and Export Service for TraceLine.

Supports:
- Structured JSON export (complete case graph, evidence manifests, events, entities, sources)
- Tabular CSV export (events, timestamps, precision, source quotes, review status)
- Executive PDF report (using ReportLab with clean typography, tables, and forensic disclaimer)
- Computes SHA-256 digest of every generated report for independent integrity verification.
"""

import csv
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
from typing import Any
import uuid

from fastapi import HTTPException, status
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.db.models import (
    Case,
    Entity,
    Event,
    EventEntity,
    EventSource,
    EventTime,
    EvidenceFile,
    ReportExport,
    User,
)
from app.modules.audit.service import AuditService
from app.schemas.reports import ReportGenerateRequest


class ReportService:
    """Generates verifiable and reproducible investigative timeline reports."""

    DISCLAIMER = (
        "CONFIDENTIAL & PROTOTYPE NOTICE: TraceLine is an academic college research prototype "
        "designed for digital evidence exploration and timeline compilation. Automated extractions, "
        "entities, and timestamps are candidate suggestions derived via natural language processing. "
        "This document does not establish judicial guilt, authenticity of source files, or legal admissibility."
    )

    def __init__(self, db: Session):
        self.db = db
        self.audit = AuditService(db)

    def generate_report(
        self,
        case_id: uuid.UUID,
        generator: User,
        request: ReportGenerateRequest,
    ) -> ReportExport:
        """Create a report export in the specified format and record in database."""
        case = self.db.get(Case, case_id)
        if not case:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found.")

        # Load evidence files
        evidence_files = self.db.execute(
            select(EvidenceFile).where(EvidenceFile.case_id == case_id)
        ).scalars().all()

        # Load events with times, sources, entities
        events = self.db.execute(
            select(Event)
            .where(Event.case_id == case_id)
            .options(
                selectinload(Event.times),
                selectinload(Event.sources),
                selectinload(Event.entity_links).selectinload(EventEntity.entity),
            )
        ).scalars().all()

        # Filter by date if requested
        if request.date_from or request.date_to:
            filtered_events = []
            for ev in events:
                t = ev.times[0] if ev.times else None
                if not t or not t.normalized_start:
                    continue
                if request.date_from and t.normalized_start < request.date_from:
                    continue
                if request.date_to and t.normalized_start > request.date_to:
                    continue
            events = filtered_events

        # Sort chronologically (resolved dates first, then undated)
        dated = [e for e in events if e.times and e.times[0].normalized_start]
        undated = [e for e in events if not (e.times and e.times[0].normalized_start)]
        dated.sort(key=lambda x: x.times[0].normalized_start)
        sorted_events = dated + undated

        export_uuid = uuid.uuid4()
        export_filename = f"report_{case.case_number}_{export_uuid.hex[:8]}.{request.format}"
        target_dir = settings.exports_storage_path
        target_dir.mkdir(parents=True, exist_ok=True)
        target_path = target_dir / export_filename

        # Render format
        if request.format == "json":
            file_bytes = self._render_json(case, evidence_files, sorted_events, generator)
        elif request.format == "csv":
            file_bytes = self._render_csv(case, evidence_files, sorted_events)
        elif request.format == "pdf":
            file_bytes = self._render_pdf(case, evidence_files, sorted_events, generator)
        else:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unsupported format {request.format}")

        # Compute SHA-256 digest of the generated report
        report_hash = hashlib.sha256(file_bytes).hexdigest()

        # Write to disk
        target_path.write_bytes(file_bytes)

        # Record export
        report_export = ReportExport(
            id=export_uuid,
            case_id=case_id,
            generated_by=generator.id,
            format=request.format,
            storage_key=export_filename,
            report_hash=report_hash,
            parameters={
                "include_sources": request.include_sources,
                "include_review_status": request.include_review_status,
                "date_from": request.date_from.isoformat() if request.date_from else None,
                "date_to": request.date_to.isoformat() if request.date_to else None,
            },
        )
        self.db.add(report_export)

        # Audit log entry
        self.audit.log(
            actor_id=generator.id,
            action="generate_report",
            resource_type="report_export",
            resource_id=report_export.id,
            case_id=case_id,
            after={
                "format": request.format,
                "report_hash": report_hash,
                "event_count": len(sorted_events),
            },
        )
        self.db.commit()
        self.db.refresh(report_export)
        return report_export

    def _render_json(
        self, case: Case, evidence_files: list[EvidenceFile], events: list[Event], generator: User
    ) -> bytes:
        payload = {
            "metadata": {
                "system": "TraceLine Digital Evidence Timeline Generator",
                "version": settings.APP_VERSION,
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "generated_by": generator.full_name,
                "disclaimer": self.DISCLAIMER,
            },
            "case": {
                "id": str(case.id),
                "case_number": case.case_number,
                "title": case.title,
                "description": case.description,
                "status": case.status.value,
            },
            "evidence_manifest": [
                {
                    "evidence_id": str(e.id),
                    "original_name": e.original_name,
                    "sha256": e.sha256,
                    "media_type": e.media_type,
                    "size_bytes": e.size_bytes,
                    "uploaded_at": e.uploaded_at.isoformat(),
                }
                for e in evidence_files
            ],
            "timeline": [
                {
                    "event_id": str(ev.id),
                    "event_type": ev.event_type,
                    "description": ev.description,
                    "review_status": ev.review_status.value,
                    "time": {
                        "raw": ev.times[0].original_time_expression if ev.times else None,
                        "normalized_start": ev.times[0].normalized_start.isoformat() if ev.times and ev.times[0].normalized_start else None,
                        "normalized_end": ev.times[0].normalized_end.isoformat() if ev.times and ev.times[0].normalized_end else None,
                        "precision": ev.times[0].precision.value if ev.times else "unknown",
                        "timezone": ev.times[0].timezone if ev.times else None,
                    },
                    "sources": [
                        {
                            "evidence_id": str(s.evidence_id),
                            "quote": s.source_quote,
                            "page": s.page_number,
                            "message_id": s.message_identifier,
                            "offsets": [s.start_offset, s.end_offset],
                        }
                        for s in ev.sources
                    ],
                    "entities": [
                        {
                            "type": l.entity.entity_type,
                            "label": l.entity.canonical_label,
                        }
                        for l in ev.entity_links if l.entity
                    ],
                }
                for ev in events
            ],
        }
        return json.dumps(payload, indent=2).encode("utf-8")

    def _render_csv(
        self, case: Case, evidence_files: list[EvidenceFile], events: list[Event]
    ) -> bytes:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "Case Number",
            "Event ID",
            "Event Type",
            "Normalized Start (UTC)",
            "Precision",
            "Original Time Expression",
            "Description",
            "Review Status",
            "Entities Involved",
            "Supporting Source Quote",
            "Page / Message ID",
        ])

        for ev in events:
            t = ev.times[0] if ev.times else None
            s = ev.sources[0] if ev.sources else None
            ents = "; ".join(f"{l.entity.canonical_label} ({l.entity.entity_type})" for l in ev.entity_links if l.entity)
            start_str = t.normalized_start.strftime("%Y-%m-%d %H:%M:%S UTC") if t and t.normalized_start else "UNDATED"

            writer.writerow([
                case.case_number,
                str(ev.id),
                ev.event_type,
                start_str,
                t.precision.value if t else "unknown",
                t.original_time_expression if t else "",
                ev.description,
                ev.review_status.value,
                ents,
                s.source_quote if s else "",
                f"Page {s.page_number}" if s and s.page_number else (s.message_identifier if s else ""),
            ])

        return output.getvalue().encode("utf-8")

    def _render_pdf(
        self, case: Case, evidence_files: list[EvidenceFile], events: list[Event], generator: User
    ) -> bytes:
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=letter,
            rightMargin=40,
            leftMargin=40,
            topMargin=40,
            bottomMargin=40,
        )
        styles = getSampleStyleSheet()

        title_style = ParagraphStyle(
            "DocTitle",
            parent=styles["Heading1"],
            fontSize=22,
            leading=26,
            textColor=colors.HexColor("#0f172a"),
            spaceAfter=6,
        )
        subtitle_style = ParagraphStyle(
            "DocSubTitle",
            parent=styles["Normal"],
            fontSize=10,
            leading=14,
            textColor=colors.HexColor("#64748b"),
            spaceAfter=15,
        )
        section_style = ParagraphStyle(
            "SectionHeader",
            parent=styles["Heading2"],
            fontSize=13,
            leading=17,
            textColor=colors.HexColor("#1e293b"),
            spaceBefore=12,
            spaceAfter=6,
        )
        body_style = ParagraphStyle(
            "Body",
            parent=styles["Normal"],
            fontSize=9,
            leading=13,
            textColor=colors.HexColor("#334155"),
        )
        disclaimer_style = ParagraphStyle(
            "Disclaimer",
            parent=styles["Normal"],
            fontSize=8,
            leading=11,
            textColor=colors.HexColor("#94a3b8"),
        )

        elements = []

        # Title & Metadata
        elements.append(Paragraph("TRACELINE DIGITAL EVIDENCE TIMELINE REPORT", title_style))
        gen_time = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        elements.append(Paragraph(
            f"<b>Case:</b> {case.title} (Case #: {case.case_number}) | <b>Status:</b> {case.status.value.upper()}<br/>"
            f"<b>Generated By:</b> {generator.full_name} | <b>Timestamp:</b> {gen_time}",
            subtitle_style,
        ))
        elements.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#e2e8f0"), spaceAfter=15))

        # 1. Evidence Manifest Table
        elements.append(Paragraph("1. Evidence Manifest & Hash Integrity Table", section_style))
        manifest_data = [["Evidence Name", "Media Type", "Size", "SHA-256 Consistency Digest"]]
        for ef in evidence_files:
            hash_display = f"{ef.sha256[:16]}...{ef.sha256[-8:]}"
            manifest_data.append([
                Paragraph(ef.original_name, body_style),
                Paragraph(ef.media_type, body_style),
                f"{ef.size_bytes // 1024} KB",
                Paragraph(f"<font name='Courier'>{hash_display}</font>", body_style),
            ])

        t_manifest = Table(manifest_data, colWidths=[180, 100, 60, 190])
        t_manifest.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f8fafc")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 9),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ]))
        elements.append(t_manifest)
        elements.append(Spacer(1, 15))

        # 2. Chronological Timeline Table
        elements.append(Paragraph("2. Chronological Event Sequence & Grounded Evidence", section_style))
        event_data = [["Time (UTC)", "Type / Precision", "Description & Entities", "Supporting Quote & Source"]]

        for ev in events:
            t = ev.times[0] if ev.times else None
            s = ev.sources[0] if ev.sources else None
            ents = ", ".join(l.entity.canonical_label for l in ev.entity_links if l.entity)

            time_str = t.normalized_start.strftime("%Y-%m-%d\n%H:%M:%S") if t and t.normalized_start else "UNDATED"
            prec_str = f"[{t.precision.value.upper()}]" if t else "[UNKNOWN]"
            status_str = f"Status: {ev.review_status.value}"

            desc_cell = Paragraph(
                f"<b>{ev.description}</b><br/>"
                f"<font color='#64748b'>Participants: {ents or 'None identified'}</font>",
                body_style,
            )

            quote_text = s.source_quote[:140] + "..." if s and len(s.source_quote) > 140 else (s.source_quote if s else "N/A")
            source_cell = Paragraph(
                f"<i>\"{quote_text}\"</i><br/>"
                f"<font color='#94a3b8'>Source: Page {s.page_number if s and s.page_number else 1}</font>",
                body_style,
            )

            event_data.append([
                Paragraph(f"<font name='Courier'>{time_str}</font>", body_style),
                Paragraph(f"{ev.event_type.upper()}<br/>{prec_str}<br/>{status_str}", body_style),
                desc_cell,
                source_cell,
            ])

        t_events = Table(event_data, colWidths=[80, 95, 185, 170])
        t_events.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f8fafc")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 9),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        elements.append(t_events)
        elements.append(Spacer(1, 20))

        # 3. Disclaimer Footer
        elements.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#e2e8f0"), spaceAfter=10))
        elements.append(Paragraph(self.DISCLAIMER, disclaimer_style))

        doc.build(elements)
        return buffer.getvalue()
