"""
Unit tests for NLP preprocessing, Entity Recognition, Temporal Parsing, and Event Extraction.
"""

from datetime import datetime, timezone
import pytest

from app.modules.nlp.entities import NamedEntityRecognizer
from app.modules.nlp.events import EventExtractor
from app.modules.nlp.preprocessing import TextPreprocessor
from app.modules.nlp.temporal import TemporalExtractor


class TestNLPPreprocessing:
    """Tests for sentence segmentation and offset preservation."""

    def test_segment_sentences_preserves_offsets(self):
        preprocessor = TextPreprocessor()
        text = "Agent Smith arrived at 09:00. He interviewed Dr. Robert Vance. Case closed."
        sentences = preprocessor.segment_sentences(text)

        assert len(sentences) == 3
        assert sentences[0].text == "Agent Smith arrived at 09:00."
        assert text[sentences[0].start_offset:sentences[0].end_offset] == sentences[0].text

        # Verify Dr. abbreviation did not prematurely break the sentence
        assert "Dr. Robert Vance" in sentences[1].text
        assert text[sentences[1].start_offset:sentences[1].end_offset] == sentences[1].text

    def test_clean_whitespace(self):
        preprocessor = TextPreprocessor()
        raw = "Line 1   with   tabs \t\t\n\n   Line 2   "
        cleaned = preprocessor.clean_whitespace(raw)
        assert "Line 1 with tabs" in cleaned
        assert "Line 2" in cleaned


class TestNamedEntityRecognizer:
    """Tests for forensic entity and identifier extraction."""

    def test_extract_forensic_identifiers(self):
        ner = NamedEntityRecognizer()
        text = "Suspect contacted alice@example.com from IP 192.168.1.105 with ref REF_99214A."
        entities = ner.extract_entities(text)

        labels = {e.label: e.text for e in entities}
        assert "IDENTIFIER" in labels
        texts = [e.text for e in entities if e.label == "IDENTIFIER"]
        assert "alice@example.com" in texts
        assert "192.168.1.105" in texts
        assert "REF_99214A" in texts

        # Verify exact offsets
        for ent in entities:
            assert text[ent.start_offset:ent.end_offset] == ent.text

    def test_extract_person_honorifics(self):
        ner = NamedEntityRecognizer()
        text = "Special Agent John Miller met with Dr. Sarah Connor in Geneva."
        entities = ner.extract_entities(text)

        person_texts = [e.text for e in entities if e.label == "PERSON"]
        assert any("John Miller" in p for p in person_texts)
        assert any("Sarah Connor" in p for p in person_texts)


class TestTemporalExtractor:
    """Tests for explicit, approximate, and partial temporal normalization."""

    def test_extract_iso_datetime(self):
        te = TemporalExtractor()
        text = "The log indicates an intrusion on 2024-11-04T14:32:00Z."
        times = te.extract_temporal_expressions(text)

        assert len(times) >= 1
        t = times[0]
        assert t.precision == "exact"
        assert t.normalized_start == datetime(2024, 11, 4, 14, 32, 0, tzinfo=timezone.utc)
        assert t.normalization_status == "resolved"

    def test_extract_approximate_time(self):
        te = TemporalExtractor()
        text = "The witness heard a loud noise around 9:00 PM."
        times = te.extract_temporal_expressions(text)

        assert len(times) >= 1
        t = [item for item in times if "around" in item.raw_expression.lower()][0]
        assert t.precision == "approximate"
        assert t.normalization_status == "approximate_estimate"

    def test_extract_partial_date(self):
        te = TemporalExtractor()
        text = "The offshore account was opened in October 2024."
        times = te.extract_temporal_expressions(text)

        assert len(times) >= 1
        t = times[0]
        assert t.precision == "partial"
        assert t.normalized_start.year == 2024
        assert t.normalized_start.month == 10
        assert t.normalized_end.month == 10

    def test_does_not_fabricate_year(self):
        te = TemporalExtractor()
        # "at 14:00" without reference date should NOT hallucinate an arbitrary year like 2026
        text = "The suspect was seen at 14:00."
        times = te.extract_temporal_expressions(text, reference_date=None)

        assert len(times) >= 1
        assert times[0].normalized_start is None
        assert times[0].precision == "partial"


class TestEventExtractor:
    """Tests for candidate event extraction and source traceability."""

    def test_extract_grounded_event(self):
        extractor = EventExtractor()
        text = (
            "On 2024-10-15T10:00:00Z, Agent Smith interviewed Dr. Sarah Connor. "
            "Later that morning, the suspect transferred $50,000 from Bank of America."
        )
        events = extractor.extract_events(text)

        assert len(events) >= 1
        event_types = [e.event_type for e in events]
        assert "financial" in event_types or "meeting" in event_types or "communication" in event_types

        for ev in events:
            # Check source quote grounding
            assert ev.supporting_quote in text
            assert text[ev.start_offset:ev.end_offset] == ev.supporting_quote
            assert ev.temporal_info is not None
