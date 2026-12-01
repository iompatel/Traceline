"""
Candidate Event Extraction Module for Digital Evidence.

Identifies verifiable events from ingested text by linking:
- Action predicates & investigative trigger phrases (e.g. "met", "transferred", "emailed", "downloaded", "accessed", "deleted", "called")
- Associated participants (Person, Organization, Location, Identifier)
- Grounded temporal anchors (exact, approximate, partial, or unknown)
- Exact supporting source quote with character offsets

Design Guarantees:
- Every event is anchored to a genuine source sentence quote and character span.
- Zero fabrication of unstated occurrence times.
- Initial review_status is always 'pending'.
"""

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.core.config import settings
from app.modules.nlp.entities import ExtractedEntity, NamedEntityRecognizer
from app.modules.nlp.preprocessing import TextPreprocessor
from app.modules.nlp.temporal import ExtractedTime, TemporalExtractor


@dataclass
class CandidateEvent:
    """A proposed event grounded in evidence text ready for timeline insertion and human review."""

    event_type: str  # e.g., communication, financial, cyber_access, meeting, incident, observation
    description: str  # Brief, concise description of the event
    action_phrase: str  # The detected verb or action trigger
    supporting_quote: str  # Exact text snippet from document
    start_offset: int  # Start char offset in document
    end_offset: int  # End char offset in document
    page_number: int | None  # Document page number
    message_identifier: str | None  # Document message identifier
    temporal_info: ExtractedTime  # Extracted time entity (contains precision and normalized UTC)
    entities: list[ExtractedEntity]  # Associated participants or identifiers
    extraction_method: str  # e.g., 'linguistic_rule_v1'
    extraction_version: str  # e.g., '1.0'
    confidence: float
    is_inferred: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)


class EventExtractor:
    """Extracts candidate events from segmented sentences and entity/temporal annotations."""

    # Event category trigger verbs & phrases
    ACTION_PATTERNS = {
        "communication": re.compile(
            r"\b(?:emailed|sent an? email|called|telephoned|phoned|contacted|texted|messaged|spoke with|discussed with|conversed with|interviewed|notified|warned|forwarded|ईमेल|फोन|कॉल|संदेश|बताया|सूचित|ઇમેઇલ|ફોન|કૉલ|સંદેશ|જણાવ્યું|સૂચિત)\b",
            re.IGNORECASE,
        ),
        "financial": re.compile(
            r"\b(?:transferred|wired|paid|deposited|withdrew|received funds|invoiced|charged|laundered|bribed|remitted|purchased|bought|sold|ट्रांसफर|भुगतान|जमा|निकाला|खरीदा|बेचा|ટ્રાન્સફર|ચુકવણી|જમા|ઉપાડ|ખરીદ્યું|વેચ્યું)\b",
            re.IGNORECASE,
        ),
        "cyber_access": re.compile(
            r"\b(?:logged in|accessed|downloaded|uploaded|deleted|wiped|modified|exfiltrated|cloned|breached|hacked|executed(?:\s+scripts?)?|installed|connected to|pinged|लॉग इन|एक्सेस|डाउनलोड|अपलोड|डिलीट|हैक|लॉग मिटाया|લૉગ ઇન|એક્સેસ|ડાઉનલોડ|અપલોડ|ડિલીટ|હેક)\b",
            re.IGNORECASE,
        ),
        "meeting": re.compile(
            r"\b(?:met with|gathered at|conferenced with|attended|convened with|rendezvoused|visited|arrived at|departed from|मिला|मिली|बैठक|पहुंचा|गया|મળ્યા|મળી|બેઠક|પહોંચ્યા|ગયા)\b",
            re.IGNORECASE,
        ),
        "incident": re.compile(
            r"\b(?:threatened|demanded|assaulted|stole|intercepted|falsified|altered document|destroyed evidence|arrested|detained|interrogated|धमकी|हमला|चोरी|गिरफ्तार|हिरासत|पूछताछ|ધમકી|હુમલો|ચોરી|ધરપકડ|પૂછપરછ)\b",
            re.IGNORECASE,
        ),
        "general": re.compile(
            r"\b(?:occurred|happened|discovered|observed|witnessed|reported|stated|confirmed|signed|delivered|हुआ|देखा|रिपोर्ट|कहा|पुष्टि|हस्ताक्षर|दिया|થયું|જોયું|અહેવાલ|કહ્યું|પુષ્ટિ|સહી|આપ્યું)\b",
            re.IGNORECASE,
        ),
    }

    def __init__(self):
        self.preprocessor = TextPreprocessor()
        self.ner = NamedEntityRecognizer(settings.SPACY_MODEL)
        self.temporal_extractor = TemporalExtractor()

    def extract_events(
        self,
        full_text: str,
        page_number: int | None = 1,
        message_identifier: str | None = None,
        reference_date: datetime | None = None,
    ) -> list[CandidateEvent]:
        """
        Process document text to yield grounded candidate events.
        """
        if not full_text or not full_text.strip():
            return []

        # 1. Segment document into traceable sentences
        sentences = self.preprocessor.segment_sentences(full_text)
        if not sentences:
            return []

        # 2. Extract document-wide entities and temporal expressions
        doc_entities = self.ner.extract_entities(full_text)
        doc_times = self.temporal_extractor.extract_temporal_expressions(
            full_text, reference_date=reference_date
        )

        candidate_events: list[CandidateEvent] = []

        # 3. Analyze each sentence for actions and context
        for s_idx, sentence in enumerate(sentences):
            s_text = sentence.clean_text
            s_start = sentence.start_offset
            s_end = sentence.end_offset

            # Find matching entities inside or immediately preceding this sentence
            sentence_entities = [
                e for e in doc_entities if e.start_offset >= s_start and e.end_offset <= s_end
            ]

            # Find temporal expressions in this sentence
            sentence_times = [
                t for t in doc_times if t.start_offset >= s_start and t.end_offset <= s_end
            ]

            # If no time in this sentence, check if immediately prior sentence has a time anchor
            temporal_anchor: ExtractedTime | None = None
            if sentence_times:
                temporal_anchor = sentence_times[0]
            elif s_idx > 0:
                prior_sentence = sentences[s_idx - 1]
                prior_times = [
                    t
                    for t in doc_times
                    if t.start_offset >= prior_sentence.start_offset
                    and t.end_offset <= prior_sentence.end_offset
                ]
                if prior_times:
                    # Inherit as contextual anchor
                    temporal_anchor = ExtractedTime(
                        raw_expression=f"(Context from prior sentence: {prior_times[-1].raw_expression})",
                        normalized_start=prior_times[-1].normalized_start,
                        normalized_end=prior_times[-1].normalized_end,
                        precision=prior_times[-1].precision,
                        timezone_str=prior_times[-1].timezone_str,
                        normalization_status="contextual_inheritance",
                        start_offset=prior_times[-1].start_offset,
                        end_offset=prior_times[-1].end_offset,
                    )

            # If still no time anchor found, assign an 'unknown' precision temporal anchor
            if not temporal_anchor:
                temporal_anchor = ExtractedTime(
                    raw_expression="[Undated / Not specified in sentence]",
                    normalized_start=None,
                    normalized_end=None,
                    precision="unknown",
                    timezone_str=None,
                    normalization_status="unspecified",
                    start_offset=s_start,
                    end_offset=s_start,
                )

            # Check action triggers across categories
            detected_action = False
            for cat_name, pattern in self.ACTION_PATTERNS.items():
                m = pattern.search(s_text)
                if m:
                    action_word = m.group(0)
                    desc = self._synthesize_description(
                        s_text, action_word, sentence_entities, temporal_anchor
                    )

                    candidate_events.append(
                        CandidateEvent(
                            event_type=cat_name,
                            description=desc,
                            action_phrase=action_word,
                            supporting_quote=sentence.text.strip(),
                            start_offset=s_start,
                            end_offset=s_end,
                            page_number=page_number,
                            message_identifier=message_identifier,
                            temporal_info=temporal_anchor,
                            entities=sentence_entities,
                            extraction_method="linguistic_action_rule_v1",
                            extraction_version="1.0",
                            confidence=0.85 if sentence_entities else 0.70,
                            is_inferred=(
                                temporal_anchor.normalization_status == "contextual_inheritance"
                            ),
                        )
                    )
                    detected_action = True
                    break

            # If no specific action verb but sentence has both explicit temporal anchor AND entities,
            # consider it an observational candidate event
            if not detected_action and sentence_times and sentence_entities:
                candidate_events.append(
                    CandidateEvent(
                        event_type="observation",
                        description=f"Record noting: {s_text[:120]}...",
                        action_phrase="noted",
                        supporting_quote=sentence.text.strip(),
                        start_offset=s_start,
                        end_offset=s_end,
                        page_number=page_number,
                        message_identifier=message_identifier,
                        temporal_info=temporal_anchor,
                        entities=sentence_entities,
                        extraction_method="entity_temporal_cooccurrence_v1",
                        extraction_version="1.0",
                        confidence=0.65,
                        is_inferred=False,
                    )
                )

        return candidate_events

    def _synthesize_description(
        self,
        sentence_text: str,
        action_word: str,
        entities: list[ExtractedEntity],
        time_info: ExtractedTime,
    ) -> str:
        """Construct a clean, human-readable summary without altering truth value."""
        # Truncate cleanly if sentence is very long
        if len(sentence_text) <= 180:
            return sentence_text

        # Extract subject entities if present
        person_names = [e.text for e in entities if e.label == "PERSON"]
        org_names = [e.text for e in entities if e.label == "ORGANIZATION"]

        lead = ""
        if person_names:
            lead = f"{person_names[0]} "
        elif org_names:
            lead = f"{org_names[0]} "

        return f"{lead}{sentence_text[:140].rstrip()}..."
