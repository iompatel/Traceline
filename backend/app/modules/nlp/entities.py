"""
Named Entity Recognition (NER) Module for Digital Evidence.

Extracts candidate entities:
- PERSON
- ORGANIZATION
- LOCATION / GPE
- IDENTIFIER (IP addresses, emails, phone numbers, accounts, transaction IDs)
- DATE & TIME (referenced during temporal alignment)

Integrates spaCy when available, layered with domain-specific forensic regex
and heuristic extractors that guarantee zero hallucination of offsets.
"""

from dataclasses import dataclass, field
import logging
import re
from typing import Any

logger = logging.getLogger("traceline.nlp.entities")


@dataclass
class ExtractedEntity:
    """An identified entity span grounded in the source text."""
    label: str            # PERSON, ORGANIZATION, LOCATION, IDENTIFIER
    text: str             # Exact surface form in original document
    start_offset: int     # Character start offset in document
    end_offset: int       # Character end offset in document
    confidence: float     # 0.0 - 1.0 confidence indicator
    source: str           # e.g., 'spacy', 'regex_ip', 'regex_email', 'rule_honorific'
    metadata: dict[str, Any] = field(default_factory=dict)


class NamedEntityRecognizer:
    """Combines statistical NER with forensic deterministic pattern extractors."""

    # Regex patterns for forensic identifiers
    IP_PATTERN = re.compile(
        r'\b(?:(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.){3}(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\b'
    )
    EMAIL_PATTERN = re.compile(
        r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,7}\b'
    )
    PHONE_PATTERN = re.compile(
        r'(?:\+?1[-. ]?)?(?:\(?\d{3}\)?[-. ]?)?\d{3}[-. ]?\d{4}\b'
    )
    TRANSACTION_ID_PATTERN = re.compile(
        r'\b(?:TX|REF|ACC|CASE|INV|LOG)[-_]?[A-Z0-9]{4,16}\b', re.IGNORECASE
    )

    # Heuristic titles for PERSON extraction
    HONORIFIC_PATTERN = re.compile(
        r'\b(?:Mr\.|Mrs\.|Ms\.|Dr\.|Prof\.|Agent|Det\.|Officer|Inspector|Capt\.|Col\.)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2})\b'
    )

    # Standard forensic corporate suffixes
    ORG_PATTERN = re.compile(
        r'\b([A-Z][A-Za-z0-9&]+(?:\s+[A-Z][A-Za-z0-9&]+)*\s+(?:Inc\.|Corp\.|LLC|Ltd\.|Co\.|Bank|Enterprises|Solutions|Holdings|Group|Technologies))\b'
    )

    def __init__(self, spacy_model: str = "en_core_web_sm"):
        self.nlp = None
        try:
            import spacy  # type: ignore
            try:
                self.nlp = spacy.load(spacy_model)
                logger.info("Loaded spaCy model: %s", spacy_model)
            except Exception as e:
                logger.warning("Could not load spaCy model '%s': %s. Falling back to rules.", spacy_model, e)
        except ImportError:
            logger.info("spaCy not installed; using built-in deterministic entity extractor.")

    def extract_entities(self, text: str) -> list[ExtractedEntity]:
        """
        Extract all named entities and identifiers from the input text,
        resolving overlaps by favoring high-specificity patterns.
        """
        if not text or not text.strip():
            return []

        entities: list[ExtractedEntity] = []

        # 1. Forensic Identifiers (IP, Email, Phone, Transaction/Case IDs)
        for match in self.EMAIL_PATTERN.finditer(text):
            entities.append(
                ExtractedEntity(
                    label="IDENTIFIER",
                    text=match.group(0),
                    start_offset=match.start(),
                    end_offset=match.end(),
                    confidence=0.99,
                    source="regex_email",
                    metadata={"sub_type": "email"},
                )
            )

        for match in self.IP_PATTERN.finditer(text):
            entities.append(
                ExtractedEntity(
                    label="IDENTIFIER",
                    text=match.group(0),
                    start_offset=match.start(),
                    end_offset=match.end(),
                    confidence=0.98,
                    source="regex_ip",
                    metadata={"sub_type": "ip_address"},
                )
            )

        for match in self.TRANSACTION_ID_PATTERN.finditer(text):
            entities.append(
                ExtractedEntity(
                    label="IDENTIFIER",
                    text=match.group(0),
                    start_offset=match.start(),
                    end_offset=match.end(),
                    confidence=0.95,
                    source="regex_identifier",
                    metadata={"sub_type": "reference_id"},
                )
            )

        for match in self.PHONE_PATTERN.finditer(text):
            # Exclude match if already overlapping with IP or transaction ID
            s, e = match.start(), match.end()
            if not any(e_item.start_offset <= s and e_item.end_offset >= e for e_item in entities):
                entities.append(
                    ExtractedEntity(
                        label="IDENTIFIER",
                        text=match.group(0),
                        start_offset=s,
                        end_offset=e,
                        confidence=0.88,
                        source="regex_phone",
                        metadata={"sub_type": "phone"},
                    )
                )

        # 2. Heuristic Organization extraction
        for match in self.ORG_PATTERN.finditer(text):
            entities.append(
                ExtractedEntity(
                    label="ORGANIZATION",
                    text=match.group(1),
                    start_offset=match.start(1),
                    end_offset=match.end(1),
                    confidence=0.92,
                    source="rule_org",
                )
            )

        # 3. Honorific Person extraction
        for match in self.HONORIFIC_PATTERN.finditer(text):
            full_span_text = match.group(0)
            entities.append(
                ExtractedEntity(
                    label="PERSON",
                    text=full_span_text,
                    start_offset=match.start(),
                    end_offset=match.end(),
                    confidence=0.94,
                    source="rule_honorific",
                )
            )

        # 4. Statistical spaCy Extraction (if available)
        if self.nlp:
            try:
                # Limit length to avoid catastrophic memory consumption on untrusted giant text
                chunk = text[:1000000]
                doc = self.nlp(chunk)
                for ent in doc.ents:
                    mapped_label = None
                    if ent.label_ == "PERSON":
                        mapped_label = "PERSON"
                    elif ent.label_ in ("ORG", "NORP"):
                        mapped_label = "ORGANIZATION"
                    elif ent.label_ in ("GPE", "LOC", "FAC"):
                        mapped_label = "LOCATION"

                    if mapped_label:
                        entities.append(
                            ExtractedEntity(
                                label=mapped_label,
                                text=ent.text,
                                start_offset=ent.start_char,
                                end_offset=ent.end_char,
                                confidence=0.85,
                                source="spacy",
                            )
                        )
            except Exception as e:
                logger.warning("spaCy processing error: %e", e)

        # 5. Overlap Deduplication: sort by start offset then by length descending
        return self._deduplicate_entities(entities)

    def _deduplicate_entities(self, entities: list[ExtractedEntity]) -> list[ExtractedEntity]:
        """Eliminate overlapping entity boundaries, prioritizing high confidence and longer spans."""
        if not entities:
            return []

        # Sort: priority by confidence desc, then length desc
        sorted_entities = sorted(
            entities,
            key=lambda x: (x.confidence, (x.end_offset - x.start_offset)),
            reverse=True,
        )

        accepted: list[ExtractedEntity] = []
        for cand in sorted_entities:
            # Check overlap with any already accepted entity
            overlap = False
            for acc in accepted:
                if not (cand.end_offset <= acc.start_offset or cand.start_offset >= acc.end_offset):
                    overlap = True
                    break
            if not overlap:
                accepted.append(cand)

        # Final return sorted chronologically by character start offset
        accepted.sort(key=lambda x: x.start_offset)
        return accepted
