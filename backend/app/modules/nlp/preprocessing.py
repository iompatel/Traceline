"""
NLP Preprocessing and Text Normalization Module.

Provides:
- Safe whitespace normalization while preserving original character offsets.
- Sentence boundary detection sensitive to legal/forensic abbreviations (e.g. "U.S.", "Inc.", "Corp.", "Dr.").
- Bidirectional character span mapping between raw text and normalized segments.
"""

import re
from dataclasses import dataclass


@dataclass
class SentenceSpan:
    """A sentence segment preserving its exact location in the original document."""

    sentence_id: int
    text: str
    clean_text: str
    start_offset: int
    end_offset: int


class TextPreprocessor:
    """Handles text cleaning, span mapping, and sentence segmentation."""

    # Abbreviations that do NOT terminate sentences
    ABBREVIATIONS = {
        "mr.",
        "mrs.",
        "ms.",
        "dr.",
        "prof.",
        "sgt.",
        "det.",
        "officer",
        "corp.",
        "inc.",
        "ltd.",
        "llc.",
        "co.",
        "dept.",
        "u.s.",
        "u.k.",
        "e.u.",
        "f.b.i.",
        "c.i.a.",
        "i.p.",
        "jan.",
        "feb.",
        "mar.",
        "apr.",
        "jun.",
        "jul.",
        "aug.",
        "sep.",
        "sept.",
        "oct.",
        "nov.",
        "dec.",
        "vs.",
        "approx.",
        "est.",
        "no.",
        "ref.",
        "p.",
        "pp.",
        "vol.",
    }

    def clean_whitespace(self, text: str) -> str:
        """Replace multiple spaces/tabs with single space, retaining newlines."""
        lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
        return "\n".join(lines).strip()

    def segment_sentences(self, text: str) -> list[SentenceSpan]:
        """
        Segment raw text into sentences while tracking the exact
        character start and end offsets in the original raw text.
        """
        if not text or not text.strip():
            return []

        sentences: list[SentenceSpan] = []
        raw_length = len(text)
        idx = 1

        # Match potential sentence boundary: period, exclamation, question mark, or double newline
        pattern = re.compile(r"([.?!।]+(?:\s+|\Z)|\n\s*\n+)")

        last_pos = 0
        for match in pattern.finditer(text):
            boundary_end = match.end()
            candidate = text[last_pos:boundary_end]
            candidate_stripped = candidate.strip()

            if not candidate_stripped:
                last_pos = boundary_end
                continue

            # Check if period belongs to an abbreviation
            words = candidate_stripped.split()
            last_word = words[-1].lower() if words else ""
            if last_word in self.ABBREVIATIONS and boundary_end < raw_length:
                # Do not split on abbreviation
                continue

            start_offset = text.find(candidate_stripped, last_pos)
            if start_offset == -1:
                start_offset = last_pos
            end_offset = start_offset + len(candidate_stripped)

            sentences.append(
                SentenceSpan(
                    sentence_id=idx,
                    text=text[start_offset:end_offset],
                    clean_text=re.sub(r"\s+", " ", candidate_stripped),
                    start_offset=start_offset,
                    end_offset=end_offset,
                )
            )
            idx += 1
            last_pos = boundary_end

        # Capture any remainder
        if last_pos < raw_length:
            remainder = text[last_pos:].strip()
            if remainder:
                start_offset = text.find(remainder, last_pos)
                if start_offset == -1:
                    start_offset = last_pos
                end_offset = start_offset + len(remainder)
                sentences.append(
                    SentenceSpan(
                        sentence_id=idx,
                        text=text[start_offset:end_offset],
                        clean_text=re.sub(r"\s+", " ", remainder),
                        start_offset=start_offset,
                        end_offset=end_offset,
                    )
                )

        return sentences
