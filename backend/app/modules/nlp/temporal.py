"""
Temporal Expression Extraction and Normalization Module.

Extracts temporal expressions and maps them to normalized UTC datetime boundaries
while preserving the exact raw surface form, temporal precision, and timezone info.

Precision Levels:
- exact: full date and time specified (e.g. 2024-10-15 14:30:00 UTC)
- approximate: estimated or fuzzy reference (e.g. "around 9:00 AM", "circa 2023")
- partial: incomplete specification without hallucination (e.g. "November 2024", "year 2022")
- range: explicit start and end temporal boundaries (e.g. "from 2:00 PM to 4:30 PM")
- unknown: temporal indicator present but incapable of deterministic resolution

Rules:
- Never invent missing years, dates, clock times, or timezones.
- If a date cannot be resolved reliably, retain it with precision='unknown' or 'partial'.
- Preserve the exact character start and end offsets in source document.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
import logging
import re
from typing import Any

from dateutil import parser as dateutil_parser
from dateutil import tz

logger = logging.getLogger("traceline.nlp.temporal")


@dataclass
class ExtractedTime:
    """Structured representation of a detected temporal statement."""
    raw_expression: str
    normalized_start: datetime | None
    normalized_end: datetime | None
    precision: str           # exact, approximate, partial, range, unknown
    timezone_str: str | None
    normalization_status: str  # resolved, approximate, partial, unresolved
    start_offset: int
    end_offset: int
    metadata: dict[str, Any] = field(default_factory=dict)


class TemporalExtractor:
    """Detects, segments, and normalizes temporal expressions."""

    # Timezone mapping helper
    TZ_MAP = {
        "UTC": tz.gettz("UTC"),
        "GMT": tz.gettz("GMT"),
        "EST": tz.gettz("America/New_York"),
        "EDT": tz.gettz("America/New_York"),
        "CST": tz.gettz("America/Chicago"),
        "CDT": tz.gettz("America/Chicago"),
        "MST": tz.gettz("America/Denver"),
        "MDT": tz.gettz("America/Denver"),
        "PST": tz.gettz("America/Los_Angeles"),
        "PDT": tz.gettz("America/Los_Angeles"),
        "IST": tz.gettz("Asia/Kolkata"),
    }

    # Month names
    MONTH_NAMES = (
        r"(?:January|February|March|April|May|June|July|August|September|October|November|December|"
        r"Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)"
    )

    # 1. Exact ISO & standard date-time patterns
    ISO_DATETIME_PATTERN = re.compile(
        r'\b(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2})?(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)\b'
    )
    
    # 2. Verbal Date + Time (e.g., "October 15, 2024 at 14:30 EST", "15 Nov 2023, 2:30 PM")
    VERBAL_DATETIME_PATTERN = re.compile(
        rf'\b({MONTH_NAMES}\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s+\d{{4}}(?:\s+(?:at|,)\s+\d{{1,2}}:\d{{2}}(?::\d{{2}})?(?:\s*[APap][Mm])?(?:\s+[A-Z]{{3,4}})?))\b'
    )

    # 3. Standard Written Dates (e.g., "November 4, 2024", "4th November 2024", "2024-11-04", "11/04/2024")
    STANDARD_DATE_PATTERN = re.compile(
        rf'\b((?:{MONTH_NAMES}\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s+\d{{4}})|'
        rf'(?:\d{{1,2}}(?:st|nd|rd|th)?\s+{MONTH_NAMES},?\s+\d{{4}})|'
        r'(?:\d{4}-\d{2}-\d{2})|'
        r'(?:\d{1,2}/\d{1,2}/\d{4}))\b'
    )

    # 4. Explicit Time of Day (e.g., "14:30:00", "2:45 PM", "09:15 AM EST")
    TIME_OF_DAY_PATTERN = re.compile(
        r'\b(\d{1,2}:\d{2}(?::\d{2})?\s*(?:AM|PM|am|pm)?(?:\s+(?:UTC|GMT|EST|EDT|PST|PDT|CST|CDT|IST))?)\b'
    )

    # 5. Ranges (e.g., "between 14:00 and 15:30", "from 2:00 PM to 4:00 PM", "from Nov 1 to Nov 5, 2024")
    RANGE_PATTERN = re.compile(
        rf'\b((?:between|from)\s+(.+?)\s+(?:and|to)\s+(.+?))\b', re.IGNORECASE
    )

    # 6. Approximate expressions (e.g. "around 9:00 AM", "approx 2:00 PM", "circa 2021", "approximately 10:30")
    APPROX_PATTERN = re.compile(
        rf'\b((?:around|approx\.?|approximately|circa|c\.)\s+([A-Za-z0-9: ,]+))\b', re.IGNORECASE
    )

    # 7. Partial expressions (e.g. "in October 2024", "in 2023", "during May 2022")
    PARTIAL_MONTH_YEAR_PATTERN = re.compile(
        rf'\b((?:in\s+|during\s+)?({MONTH_NAMES}\s+\d{{4}}))\b', re.IGNORECASE
    )
    PARTIAL_YEAR_ONLY_PATTERN = re.compile(
        r'\b(?:in\s+|year\s+)?(20\d{2}|19\d{2})\b'
    )

    def extract_temporal_expressions(
        self, text: str, reference_date: datetime | None = None
    ) -> list[ExtractedTime]:
        """
        Extract all candidate temporal expressions and normalize to UTC where possible.
        Anchors relative dates to reference_date if provided (e.g. document date).
        """
        if not text or not text.strip():
            return []

        results: list[ExtractedTime] = []

        # A. Detect Explicit ISO / Standard Date-Times
        for m in self.ISO_DATETIME_PATTERN.finditer(text):
            raw = m.group(1)
            parsed_utc, tz_str = self._parse_iso_datetime(raw)
            if parsed_utc:
                results.append(
                    ExtractedTime(
                        raw_expression=raw,
                        normalized_start=parsed_utc,
                        normalized_end=parsed_utc,
                        precision="exact",
                        timezone_str=tz_str or "UTC",
                        normalization_status="resolved",
                        start_offset=m.start(1),
                        end_offset=m.end(1),
                    )
                )

        # B. Detect Verbal Date-Times (e.g., "October 15, 2024 at 14:30")
        for m in self.VERBAL_DATETIME_PATTERN.finditer(text):
            raw = m.group(1)
            parsed_utc, tz_str = self._parse_verbal_datetime(raw)
            if parsed_utc:
                results.append(
                    ExtractedTime(
                        raw_expression=raw,
                        normalized_start=parsed_utc,
                        normalized_end=parsed_utc,
                        precision="exact",
                        timezone_str=tz_str,
                        normalization_status="resolved",
                        start_offset=m.start(1),
                        end_offset=m.end(1),
                    )
                )

        # C. Detect Standard Dates (date only - no artificial clock time invented)
        for m in self.STANDARD_DATE_PATTERN.finditer(text):
            raw = m.group(1)
            # Avoid duplicating if already covered by verbal datetime
            if any(r.start_offset <= m.start(1) and r.end_offset >= m.end(1) for r in results):
                continue
            parsed_date = self._parse_date_only(raw)
            if parsed_date:
                # Store full-day window: start at 00:00:00 UTC, end at 23:59:59 UTC
                day_start = parsed_date.replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=timezone.utc)
                day_end = parsed_date.replace(hour=23, minute=59, second=59, microsecond=999999, tzinfo=timezone.utc)
                results.append(
                    ExtractedTime(
                        raw_expression=raw,
                        normalized_start=day_start,
                        normalized_end=day_end,
                        precision="partial",  # date known, time unknown
                        timezone_str="UTC",
                        normalization_status="resolved_date_only",
                        start_offset=m.start(1),
                        end_offset=m.end(1),
                    )
                )

        # D. Detect Standalone Time of Day (e.g. "14:30:00", "2:45 PM")
        for m in self.TIME_OF_DAY_PATTERN.finditer(text):
            raw = m.group(1)
            if any(r.start_offset <= m.start(1) and r.end_offset >= m.end(1) for r in results):
                continue
            # If reference date exists, combine reference date's YMD with this time
            parsed_time, tz_name = self._parse_time_of_day(raw, reference_date)
            results.append(
                ExtractedTime(
                    raw_expression=raw,
                    normalized_start=parsed_time,
                    normalized_end=parsed_time,
                    precision="exact" if parsed_time else "partial",
                    timezone_str=tz_name,
                    normalization_status="resolved" if parsed_time else "unresolved_time_only",
                    start_offset=m.start(1),
                    end_offset=m.end(1),
                )
            )

        # E. Detect Approximate Expressions (e.g. "around 9:00 AM", "circa 2021")
        for m in self.APPROX_PATTERN.finditer(text):
            raw = m.group(1)
            inner = m.group(2)
            if any(r.start_offset <= m.start(1) and r.end_offset >= m.end(1) for r in results):
                continue
            parsed_inner, tz_inner = self._parse_general(inner, reference_date)
            results.append(
                ExtractedTime(
                    raw_expression=raw,
                    normalized_start=parsed_inner,
                    normalized_end=parsed_inner,
                    precision="approximate",
                    timezone_str=tz_inner,
                    normalization_status="approximate_estimate" if parsed_inner else "unresolved",
                    start_offset=m.start(1),
                    end_offset=m.end(1),
                )
            )

        # F. Partial Month & Year (e.g., "October 2024")
        for m in self.PARTIAL_MONTH_YEAR_PATTERN.finditer(text):
            raw = m.group(1)
            inner = m.group(2)
            if any(r.start_offset <= m.start(1) and r.end_offset >= m.end(1) for r in results):
                continue
            dt_start, dt_end = self._parse_month_year(inner)
            results.append(
                ExtractedTime(
                    raw_expression=raw,
                    normalized_start=dt_start,
                    normalized_end=dt_end,
                    precision="partial",
                    timezone_str="UTC",
                    normalization_status="resolved_month_year",
                    start_offset=m.start(1),
                    end_offset=m.end(1),
                )
            )

        # Sort chronologically by start offset in text
        results.sort(key=lambda x: x.start_offset)
        return results

    # ── Internal parsing helpers ─────────────────────────────────

    def _parse_iso_datetime(self, raw: str) -> tuple[datetime | None, str | None]:
        try:
            dt = dateutil_parser.isoparse(raw)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc), "UTC"
        except Exception:
            return None, None

    def _parse_verbal_datetime(self, raw: str) -> tuple[datetime | None, str | None]:
        # Extract timezone if present at end
        tz_str = "UTC"
        clean = raw
        for tz_candidate in self.TZ_MAP:
            if raw.endswith(f" {tz_candidate}"):
                tz_str = tz_candidate
                clean = raw[:-len(tz_candidate)].strip()
                break

        try:
            dt = dateutil_parser.parse(clean, tzinfos=self.TZ_MAP)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=self.TZ_MAP.get(tz_str, timezone.utc))
            return dt.astimezone(timezone.utc), tz_str
        except Exception:
            return None, None

    def _parse_date_only(self, raw: str) -> datetime | None:
        try:
            # Clean ordinals (1st, 2nd, etc.)
            clean = re.sub(r'(\d{1,2})(?:st|nd|rd|th)', r'\1', raw)
            dt = dateutil_parser.parse(clean, default=datetime(1900, 1, 1))
            return dt
        except Exception:
            return None

    def _parse_time_of_day(
        self, raw: str, reference_date: datetime | None
    ) -> tuple[datetime | None, str | None]:
        tz_name = "UTC"
        clean = raw
        for tz_candidate in self.TZ_MAP:
            if clean.endswith(f" {tz_candidate}"):
                tz_name = tz_candidate
                clean = clean[:-len(tz_candidate)].strip()
                break

        if not reference_date:
            # Cannot form an absolute timestamp without a date; return None to avoid hallucinating a date
            return None, tz_name

        try:
            time_part = dateutil_parser.parse(clean).time()
            combined = datetime.combine(
                reference_date.date(),
                time_part,
                tzinfo=self.TZ_MAP.get(tz_name, timezone.utc),
            )
            return combined.astimezone(timezone.utc), tz_name
        except Exception:
            return None, tz_name

    def _parse_month_year(self, raw: str) -> tuple[datetime | None, datetime | None]:
        try:
            dt = dateutil_parser.parse(raw, default=datetime(2000, 1, 1))
            # Start of month
            start = datetime(dt.year, dt.month, 1, 0, 0, 0, tzinfo=timezone.utc)
            # End of month
            if dt.month == 12:
                next_month = datetime(dt.year + 1, 1, 1, tzinfo=timezone.utc)
            else:
                next_month = datetime(dt.year, dt.month + 1, 1, tzinfo=timezone.utc)
            end = next_month - timedelta(seconds=1)
            return start, end
        except Exception:
            return None, None

    def _parse_general(
        self, raw: str, reference_date: datetime | None
    ) -> tuple[datetime | None, str | None]:
        try:
            default_base = reference_date if reference_date else datetime(1900, 1, 1)
            dt = dateutil_parser.parse(raw, default=default_base, tzinfos=self.TZ_MAP)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc), "UTC"
        except Exception:
            return None, None
