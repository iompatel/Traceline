"""
Report Generation and Export Service for TraceLine.

Supports:
- Structured JSON export (complete case graph, evidence manifests, events, entities, sources)
- Tabular CSV export (events, timestamps, precision, source quotes, review status)
- Executive PDF report (using ReportLab with clean typography, tables, and forensic disclaimer)
- Computes SHA-256 digest of every generated report for independent integrity verification.
"""

import csv
import hashlib
import io
import json
import os
import uuid
from datetime import UTC, datetime
from xml.sax.saxutils import escape as xml_escape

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
    Event,
    EventEntity,
    EvidenceFile,
    ReportExport,
    User,
)
from app.modules.audit.service import AuditService
from app.modules.notifications.service import NotificationService
from app.schemas.reports import ReportGenerateRequest


class ReportService:
    """Generates verifiable and reproducible investigative timeline reports."""

    DISCLAIMER = (
        "CONFIDENTIAL — INVESTIGATIVE WORK PRODUCT. TraceLine timelines are compiled with "
        "automated natural language extraction under human review. Entities, timestamps, and "
        "events are investigative leads, not established facts; every entry must be verified "
        "against its cited source. SHA-256 digests verify file integrity since intake only and "
        "do not attest to provenance or chain of custody before upload. This document does not "
        "itself establish authenticity or admissibility in any proceeding."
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
        evidence_files = list(
            self.db.execute(select(EvidenceFile).where(EvidenceFile.case_id == case_id))
            .scalars()
            .all()
        )

        # Load events with times, sources, entities
        events = list(
            self.db.execute(
                select(Event)
                .where(Event.case_id == case_id)
                .options(
                    selectinload(Event.times),
                    selectinload(Event.sources),
                    selectinload(Event.entity_links).selectinload(EventEntity.entity),
                )
            )
            .scalars()
            .all()
        )
        if request.approved_only:
            events = [event for event in events if event.approval_status.value == "approved"]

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
                filtered_events.append(ev)
            events = filtered_events

        # Sort chronologically (resolved dates first, then undated)
        dated = [e for e in events if e.times and e.times[0].normalized_start]
        undated = [e for e in events if not (e.times and e.times[0].normalized_start)]
        dated.sort(
            key=lambda event: event.times[0].normalized_start or datetime.max.replace(tzinfo=UTC)
        )
        sorted_events = dated + undated

        export_uuid = uuid.uuid4()
        export_filename = f"report_{case.case_number}_{export_uuid.hex[:8]}.{request.format}"
        target_dir = settings.exports_storage_path
        target_dir.mkdir(parents=True, exist_ok=True)
        target_path = target_dir / export_filename

        # Render format
        if request.format == "json":
            file_bytes = self._render_json(case, evidence_files, sorted_events, generator, request)
        elif request.format == "csv":
            file_bytes = self._render_csv(case, evidence_files, sorted_events, request)
        elif request.format == "pdf":
            file_bytes = self._render_pdf(case, evidence_files, sorted_events, generator, request)
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported format {request.format}",
            )

        # Compute SHA-256 digest of the generated report
        report_hash = hashlib.sha256(file_bytes).hexdigest()

        # Write atomically so a process interruption never leaves a partial
        # report that appears valid on disk.
        temporary_path = target_path.with_suffix(target_path.suffix + ".tmp")
        temporary_path.write_bytes(file_bytes)
        temporary_path.chmod(0o440)
        os.replace(temporary_path, target_path)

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
                "approved_only": request.approved_only,
                "date_from": request.date_from.isoformat() if request.date_from else None,
                "date_to": request.date_to.isoformat() if request.date_to else None,
            },
        )
        try:
            self.db.add(report_export)
            NotificationService(self.db).notify_case_members(
                case_id,
                generator.id,
                title="Report generated",
                message=(
                    f"{request.format.upper()} report for case {case.case_number} "
                    f"was generated by {generator.full_name}."
                ),
                type="info",
            )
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
        except Exception:
            self.db.rollback()
            target_path.unlink(missing_ok=True)
            temporary_path.unlink(missing_ok=True)
            raise
        self.db.refresh(report_export)
        return report_export

    def _render_json(
        self,
        case: Case,
        evidence_files: list[EvidenceFile],
        events: list[Event],
        generator: User,
        request: ReportGenerateRequest,
    ) -> bytes:
        payload = {
            "metadata": {
                "system": "TraceLine Digital Evidence Timeline Generator",
                "version": settings.APP_VERSION,
                "generated_at": datetime.now(UTC).isoformat(),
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
                    "confidence": ev.confidence,
                    "is_inferred": ev.is_inferred,
                    **(
                        {"review_status": ev.review_status.value}
                        if request.include_review_status
                        else {}
                    ),
                    **(
                        {
                            "approval_status": ev.approval_status.value,
                            "reviewed_by": str(ev.reviewed_by) if ev.reviewed_by else None,
                            "reviewed_at": ev.reviewed_at.isoformat() if ev.reviewed_at else None,
                            "approved_by": str(ev.approved_by) if ev.approved_by else None,
                            "approved_at": ev.approved_at.isoformat() if ev.approved_at else None,
                        }
                        if request.include_review_status
                        else {}
                    ),
                    "time": {
                        "raw": ev.times[0].original_time_expression if ev.times else None,
                        "normalized_start": ev.times[0].normalized_start.isoformat()
                        if ev.times and ev.times[0].normalized_start
                        else None,
                        "normalized_end": ev.times[0].normalized_end.isoformat()
                        if ev.times and ev.times[0].normalized_end
                        else None,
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
                    ]
                    if request.include_sources
                    else [],
                    "entities": [
                        {
                            "type": link.entity.entity_type,
                            "label": link.entity.canonical_label,
                        }
                        for link in ev.entity_links
                        if link.entity
                    ],
                }
                for ev in events
            ],
        }
        return json.dumps(payload, indent=2).encode("utf-8")

    def _render_csv(
        self,
        case: Case,
        evidence_files: list[EvidenceFile],
        events: list[Event],
        request: ReportGenerateRequest,
    ) -> bytes:
        output = io.StringIO()
        writer = csv.writer(output)
        headers = [
            "Case Number",
            "Event ID",
            "Event Type",
            "Normalized Start (UTC)",
            "Precision",
            "Original Time Expression",
            "Description",
            "Extraction Confidence",
            "Time Inferred",
            "Entities Involved",
        ]
        if request.include_review_status:
            headers.extend(["Review Status", "Approval Status"])
        if request.include_sources:
            headers.extend(["Supporting Source Quote", "Page / Message ID"])
        writer.writerow(headers)

        for ev in events:
            t = ev.times[0] if ev.times else None
            s = ev.sources[0] if ev.sources else None
            ents = "; ".join(
                f"{link.entity.canonical_label} ({link.entity.entity_type})"
                for link in ev.entity_links
                if link.entity
            )
            start_str = (
                t.normalized_start.strftime("%Y-%m-%d %H:%M:%S UTC")
                if t and t.normalized_start
                else "UNDATED"
            )

            row = [
                self._csv_safe(case.case_number),
                str(ev.id),
                self._csv_safe(ev.event_type),
                start_str,
                self._csv_safe(t.precision.value if t else "unknown"),
                self._csv_safe(t.original_time_expression if t else ""),
                self._csv_safe(ev.description),
                f"{ev.confidence:.3f}",
                "yes" if ev.is_inferred else "no",
                self._csv_safe(ents),
            ]
            if request.include_review_status:
                row.extend(
                    [
                        self._csv_safe(ev.review_status.value),
                        self._csv_safe(ev.approval_status.value),
                    ]
                )
            if request.include_sources:
                row.extend(
                    [
                        self._csv_safe(s.source_quote if s else ""),
                        self._csv_safe(
                            f"Page {s.page_number}"
                            if s and s.page_number
                            else (s.message_identifier if s else "")
                        ),
                    ]
                )
            writer.writerow(row)

        return output.getvalue().encode("utf-8")

    def _render_pdf(
        self,
        case: Case,
        evidence_files: list[EvidenceFile],
        events: list[Event],
        generator: User,
        request: ReportGenerateRequest,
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
        gen_time = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S UTC")
        elements.append(
            Paragraph(
                f"<b>Case:</b> {xml_escape(case.title)} (Case #: {xml_escape(case.case_number)}) | "
                f"<b>Status:</b> {case.status.value.upper()}<br/>"
                f"<b>Generated By:</b> {xml_escape(generator.full_name)} | <b>Timestamp:</b> {gen_time}",
                subtitle_style,
            )
        )
        elements.append(
            HRFlowable(width="100%", thickness=1, color=colors.HexColor("#e2e8f0"), spaceAfter=15)
        )

        # 1. Evidence Manifest Table
        elements.append(Paragraph("1. Evidence Manifest & Hash Integrity Table", section_style))
        manifest_data = [["Evidence Name", "Media Type", "Size", "SHA-256 Consistency Digest"]]
        for ef in evidence_files:
            hash_display = f"{ef.sha256[:16]}...{ef.sha256[-8:]}"
            manifest_data.append(
                [
                    Paragraph(xml_escape(ef.original_name), body_style),
                    Paragraph(xml_escape(ef.media_type), body_style),
                    f"{ef.size_bytes // 1024} KB",
                    Paragraph(f"<font name='Courier'>{hash_display}</font>", body_style),
                ]
            )

        t_manifest = Table(manifest_data, colWidths=[180, 100, 60, 190])
        t_manifest.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f8fafc")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ]
            )
        )
        elements.append(t_manifest)
        elements.append(Spacer(1, 15))

        # 2. Chronological Timeline Table
        elements.append(
            Paragraph("2. Chronological Event Sequence & Grounded Evidence", section_style)
        )
        event_data = [
            [
                "Time (UTC)",
                "Type / Precision",
                "Description & Entities",
                "Supporting Quote & Source",
            ]
        ]

        for ev in events:
            t = ev.times[0] if ev.times else None
            s = ev.sources[0] if ev.sources else None
            ents = ", ".join(
                xml_escape(link.entity.canonical_label) for link in ev.entity_links if link.entity
            )

            time_str = (
                t.normalized_start.strftime("%Y-%m-%d\n%H:%M:%S")
                if t and t.normalized_start
                else "UNDATED"
            )
            prec_str = f"[{t.precision.value.upper()}]" if t else "[UNKNOWN]"
            status_str = (
                (f"Review: {ev.review_status.value}<br/>Approval: {ev.approval_status.value}")
                if request.include_review_status
                else ""
            )

            desc_cell = Paragraph(
                f"<b>{xml_escape(ev.description)}</b><br/>"
                f"<font color='#64748b'>Participants: {ents or 'None identified'}</font>",
                body_style,
            )

            raw_quote = s.source_quote if s and request.include_sources else "Sources excluded"
            quote_text = (
                xml_escape(raw_quote[:140] + "...")
                if len(raw_quote) > 140
                else xml_escape(raw_quote)
            )
            source_label = (
                f"Source: Page {s.page_number if s and s.page_number else 1}"
                if request.include_sources
                else "Source references excluded"
            )
            source_cell = Paragraph(
                f"<i>\"{quote_text}\"</i><br/><font color='#94a3b8'>{source_label}</font>",
                body_style,
            )

            event_data.append(
                [
                    Paragraph(f"<font name='Courier'>{time_str}</font>", body_style),
                    Paragraph(
                        (
                            f"{ev.event_type.upper()}<br/>{prec_str}<br/>"
                            f"Confidence: {ev.confidence:.0%}<br/>{status_str}"
                        ),
                        body_style,
                    ),
                    desc_cell,
                    source_cell,
                ]
            )

        t_events = Table(event_data, colWidths=[80, 95, 185, 170])
        t_events.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f8fafc")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        elements.append(t_events)
        elements.append(Spacer(1, 20))

        # 3. Disclaimer Footer
        elements.append(
            HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#e2e8f0"), spaceAfter=10)
        )
        elements.append(Paragraph(self.DISCLAIMER, disclaimer_style))

        doc.build(elements)
        return buffer.getvalue()

    @staticmethod
    def _csv_safe(value: str | None) -> str:
        """Prevent spreadsheet formula execution when an export is opened."""
        if not value:
            return ""
        if value.lstrip().startswith(("=", "+", "-", "@")):
            return "'" + value
        return value
