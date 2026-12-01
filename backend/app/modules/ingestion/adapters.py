"""
Document Ingestion Adapters for TraceLine.

Provides format-specific adapters to extract structured text segments from:
- Plain text (.txt, chat logs, notes)
- Email exports (.eml - RFC 822)
- Structured tabular data (.csv)
- PDF documents (.pdf) with page-level offset mapping
- Word documents (.docx)

Each extraction returns structured segments with page/message context,
character offsets, and warnings, preserving source traceability.
(Image OCR is not implemented; image uploads are rejected at intake.)
"""

import csv
import email
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from email import policy
from pathlib import Path
from typing import Any


@dataclass
class ExtractionSegment:
    """A contiguous unit of extracted text (e.g. a page, an email header, or paragraph)."""

    segment_id: str
    page_number: int | None
    message_identifier: str | None
    start_offset: int  # character offset in the concatenated full_text
    end_offset: int  # end character offset in full_text
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ExtractionResult:
    """Overall document extraction payload with metadata and segments."""

    full_text: str
    segments: list[ExtractionSegment]
    extraction_method: str
    processor_version: str
    warnings: list[str] = field(default_factory=list)


class BaseDocumentAdapter(ABC):
    """Abstract base class for all file format ingestion adapters."""

    @abstractmethod
    def can_handle(self, media_type: str, filename: str) -> bool:
        """Return True if this adapter can process the given file."""
        pass

    @abstractmethod
    def extract(self, file_path: Path, original_filename: str) -> ExtractionResult:
        """Extract text segments and metadata from the document."""
        pass


class PlainTextAdapter(BaseDocumentAdapter):
    """Adapter for plain text, notes, and synthetic chat log exports."""

    def can_handle(self, media_type: str, filename: str) -> bool:
        ext = Path(filename).suffix.lower()
        return media_type.startswith("text/plain") or ext in {".txt", ".log", ".chat"}

    def extract(self, file_path: Path, original_filename: str) -> ExtractionResult:
        warnings = []
        try:
            with open(file_path, encoding="utf-8", errors="replace") as f:
                content = f.read()
        except Exception as e:
            content = file_path.read_text(encoding="latin-1", errors="replace")
            warnings.append(f"Fallback to latin-1 encoding due to error: {e}")

        # Split into paragraph segments to preserve reading sections
        segments = []
        paragraphs = content.split("\n\n")
        current_offset = 0

        for idx, para in enumerate(paragraphs, start=1):
            para_text = para.strip()
            if not para_text:
                continue

            # locate exact position of this paragraph in content
            start = content.find(para, current_offset)
            if start == -1:
                start = current_offset
            end = start + len(para)
            current_offset = end

            segments.append(
                ExtractionSegment(
                    segment_id=f"para-{idx}",
                    page_number=1,
                    message_identifier=None,
                    start_offset=start,
                    end_offset=end,
                    text=para_text,
                    metadata={"paragraph_index": idx},
                )
            )

        if not segments:
            segments.append(
                ExtractionSegment(
                    segment_id="full-1",
                    page_number=1,
                    message_identifier=None,
                    start_offset=0,
                    end_offset=len(content),
                    text=content,
                )
            )

        return ExtractionResult(
            full_text=content,
            segments=segments,
            extraction_method="plaintext_reader",
            processor_version="1.0.0",
            warnings=warnings,
        )


class EmailAdapter(BaseDocumentAdapter):
    """Adapter for EML (RFC 822) email message files."""

    def can_handle(self, media_type: str, filename: str) -> bool:
        ext = Path(filename).suffix.lower()
        # Browsers upload .eml with varying content types (message/rfc822,
        # application/octet-stream, or even text/plain) — trust the extension.
        return ext in {".eml", ".msg"} or media_type == "message/rfc822"

    def extract(self, file_path: Path, original_filename: str) -> ExtractionResult:
        warnings = []
        with open(file_path, "rb") as f:
            msg = email.message_from_binary_file(f, policy=policy.default)

        subject = msg.get("Subject", "(No Subject)")
        sender = msg.get("From", "(Unknown Sender)")
        recipient = msg.get("To", "(Unknown Recipient)")
        date_str = msg.get("Date", "")
        message_id = msg.get("Message-ID", "")

        # Extract body text
        body_text = ""
        if msg.is_multipart():
            for part in msg.walk():
                ctype = part.get_content_type()
                cdispo = str(part.get("Content-Disposition", ""))
                if ctype == "text/plain" and "attachment" not in cdispo:
                    try:
                        body_text += part.get_content()
                    except Exception as e:
                        warnings.append(f"Failed decoding body part: {e}")
        else:
            try:
                body_text = msg.get_content()
            except Exception as e:
                warnings.append(f"Failed decoding simple message body: {e}")
                body_text = str(msg.get_payload())

        # Construct structured presentation
        header_text = (
            f"Date: {date_str}\n"
            f"From: {sender}\n"
            f"To: {recipient}\n"
            f"Subject: {subject}\n"
            f"Message-ID: {message_id}\n\n"
        )
        full_text = header_text + body_text

        header_segment = ExtractionSegment(
            segment_id="email-header",
            page_number=1,
            message_identifier=message_id or original_filename,
            start_offset=0,
            end_offset=len(header_text),
            text=header_text.strip(),
            metadata={
                "type": "header",
                "sender": sender,
                "recipient": recipient,
                "subject": subject,
                "date": date_str,
            },
        )

        body_segment = ExtractionSegment(
            segment_id="email-body",
            page_number=1,
            message_identifier=message_id or original_filename,
            start_offset=len(header_text),
            end_offset=len(full_text),
            text=body_text.strip(),
            metadata={"type": "body"},
        )

        return ExtractionResult(
            full_text=full_text,
            segments=[header_segment, body_segment],
            extraction_method="email_rfc822_parser",
            processor_version="1.0.0",
            warnings=warnings,
        )


class CSVAdapter(BaseDocumentAdapter):
    """Adapter for CSV records (e.g. call data records, transaction logs, access logs)."""

    def can_handle(self, media_type: str, filename: str) -> bool:
        ext = Path(filename).suffix.lower()
        return media_type in {"text/csv", "application/csv"} or ext == ".csv"

    def extract(self, file_path: Path, original_filename: str) -> ExtractionResult:
        warnings = []
        segments = []
        lines = []

        try:
            with open(file_path, encoding="utf-8", errors="replace") as f:
                reader = csv.reader(f)
                header = None
                row_idx = 0
                current_offset = 0

                for row in reader:
                    row_idx += 1
                    if not row or not any(field.strip() for field in row):
                        continue
                    if header is None:
                        header = row
                        line_repr = f"Header: {', '.join(header)}\n"
                    else:
                        line_repr = f"Record {row_idx}: {', '.join(row)}\n"

                    start = current_offset
                    end = start + len(line_repr)
                    current_offset = end
                    lines.append(line_repr)

                    segments.append(
                        ExtractionSegment(
                            segment_id=f"csv-row-{row_idx}",
                            page_number=1,
                            message_identifier=f"row-{row_idx}",
                            start_offset=start,
                            end_offset=end,
                            text=line_repr.strip(),
                            metadata={"row_index": row_idx, "fields": row},
                        )
                    )
        except Exception as e:
            warnings.append(f"CSV read error: {e}")

        full_text = "".join(lines)
        return ExtractionResult(
            full_text=full_text,
            segments=segments,
            extraction_method="csv_tabular_parser",
            processor_version="1.0.0",
            warnings=warnings,
        )


class DocxAdapter(BaseDocumentAdapter):
    """Adapter for Microsoft Word (.docx) documents."""

    def can_handle(self, media_type: str, filename: str) -> bool:
        ext = Path(filename).suffix.lower()
        return ext == ".docx" or "wordprocessingml" in media_type

    def extract(self, file_path: Path, original_filename: str) -> ExtractionResult:
        warnings = []
        try:
            import docx  # type: ignore

            doc = docx.Document(str(file_path))
            paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
            full_text = "\n\n".join(paragraphs)
        except ImportError:
            warnings.append("python-docx library not installed. DOCX extraction unavailable.")
            return ExtractionResult(
                full_text="",
                segments=[],
                extraction_method="docx_disabled",
                processor_version="1.0.0",
                warnings=warnings,
            )
        except Exception as e:
            warnings.append(f"Failed to extract DOCX: {e}")
            return ExtractionResult(
                full_text="",
                segments=[],
                extraction_method="docx_error",
                processor_version="1.0.0",
                warnings=warnings,
            )

        segments = []
        curr_offset = 0
        for i, p_text in enumerate(paragraphs, start=1):
            start = full_text.find(p_text, curr_offset)
            if start == -1:
                start = curr_offset
            end = start + len(p_text)
            curr_offset = end
            segments.append(
                ExtractionSegment(
                    segment_id=f"docx-para-{i}",
                    page_number=1,
                    message_identifier=None,
                    start_offset=start,
                    end_offset=end,
                    text=p_text,
                    metadata={"paragraph_index": i},
                )
            )

        return ExtractionResult(
            full_text=full_text,
            segments=segments,
            extraction_method="python_docx_parser",
            processor_version="1.0.0",
            warnings=warnings,
        )


class PDFAdapter(BaseDocumentAdapter):
    """Adapter for PDF documents with page-level offset mapping."""

    def can_handle(self, media_type: str, filename: str) -> bool:
        ext = Path(filename).suffix.lower()
        return media_type == "application/pdf" or ext == ".pdf"

    def extract(self, file_path: Path, original_filename: str) -> ExtractionResult:
        warnings = []
        segments = []
        full_text_parts = []
        current_offset = 0

        # Try PyMuPDF (fitz) first
        try:
            import fitz  # PyMuPDF type: ignore

            doc = fitz.open(file_path)
            total_pages = len(doc)

            for page_num in range(1, total_pages + 1):
                page = doc.load_page(page_num - 1)
                page_text = page.get_text("text").strip()
                if not page_text:
                    warnings.append(
                        f"Page {page_num} produced no extractable text (may be scanned image)."
                    )
                    continue

                formatted_page = f"--- [Page {page_num}] ---\n{page_text}\n\n"
                start = current_offset
                end = start + len(formatted_page)
                current_offset = end
                full_text_parts.append(formatted_page)

                segments.append(
                    ExtractionSegment(
                        segment_id=f"pdf-page-{page_num}",
                        page_number=page_num,
                        message_identifier=None,
                        start_offset=start,
                        end_offset=end,
                        text=page_text,
                        metadata={"page": page_num, "total_pages": total_pages},
                    )
                )
            doc.close()

            return ExtractionResult(
                full_text="".join(full_text_parts),
                segments=segments,
                extraction_method="pymupdf_fitz",
                processor_version="1.25.0",
                warnings=warnings,
            )
        except ImportError:
            # Fallback to pure-python pypdf if fitz not installed
            try:
                import pypdf  # type: ignore

                reader = pypdf.PdfReader(str(file_path))
                for i, page in enumerate(reader.pages, start=1):
                    txt = page.extract_text() or ""
                    if not txt.strip():
                        warnings.append(f"Page {i} produced no extractable text.")
                        continue
                    formatted_page = f"--- [Page {i}] ---\n{txt}\n\n"
                    start = current_offset
                    end = start + len(formatted_page)
                    current_offset = end
                    full_text_parts.append(formatted_page)
                    segments.append(
                        ExtractionSegment(
                            segment_id=f"pypdf-page-{i}",
                            page_number=i,
                            message_identifier=None,
                            start_offset=start,
                            end_offset=end,
                            text=txt.strip(),
                            metadata={"page": i},
                        )
                    )
                return ExtractionResult(
                    full_text="".join(full_text_parts),
                    segments=segments,
                    extraction_method="pypdf_fallback",
                    processor_version="4.0.0",
                    warnings=warnings,
                )
            except Exception as e:
                warnings.append(f"PyMuPDF and PyPDF failed: {e}")
                return ExtractionResult(
                    full_text="",
                    segments=[],
                    extraction_method="pdf_failed",
                    processor_version="1.0.0",
                    warnings=warnings,
                )


class DocumentIngestionService:
    """Orchestrates adapter selection and structured document ingestion."""

    def __init__(self) -> None:
        self.adapters: list[BaseDocumentAdapter] = [
            EmailAdapter(),
            CSVAdapter(),
            DocxAdapter(),
            PDFAdapter(),
            PlainTextAdapter(),  # Fallback for general text
        ]

    def ingest(self, file_path: Path, media_type: str, original_filename: str) -> ExtractionResult:
        """Select appropriate adapter and ingest document content."""
        for adapter in self.adapters:
            if adapter.can_handle(media_type, original_filename):
                return adapter.extract(file_path, original_filename)

        # Default fallback
        warnings = [
            f"No specialized adapter for media_type '{media_type}'. Attempting plain text extraction."
        ]
        pt_adapter = PlainTextAdapter()
        res = pt_adapter.extract(file_path, original_filename)
        res.warnings.extend(warnings)
        return res
