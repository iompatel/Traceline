"""
Unit tests for NLP preprocessing, Entity Recognition, Temporal Parsing, and Event Extraction.
"""

from datetime import UTC, datetime

from app.modules.nlp.entities import ExtractedEntity, NamedEntityRecognizer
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
        assert text[sentences[0].start_offset : sentences[0].end_offset] == sentences[0].text

        # Verify Dr. abbreviation did not prematurely break the sentence
        assert "Dr. Robert Vance" in sentences[1].text
        assert text[sentences[1].start_offset : sentences[1].end_offset] == sentences[1].text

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
            assert text[ent.start_offset : ent.end_offset] == ent.text

    def test_extract_person_honorifics(self):
        ner = NamedEntityRecognizer()
        text = "Special Agent John Miller met with Dr. Sarah Connor in Geneva."
        entities = ner.extract_entities(text)

        person_texts = [e.text for e in entities if e.label == "PERSON"]
        assert any("John Miller" in p for p in person_texts)
        assert any("Sarah Connor" in p for p in person_texts)

    def test_rejects_csv_headers_and_workflow_tokens(self):
        ner = NamedEntityRecognizer()
        assert ner._is_structural_noise("transaction_id", "PERSON")
        assert ner._is_structural_noise("timestamp_utc", "PERSON")
        assert ner._is_structural_noise("COMPLETED", "ORGANIZATION")
        assert not ner._is_structural_noise("Apex Financial Corp", "ORGANIZATION")

    def test_reconciles_cross_type_duplicate(self):
        ner = NamedEntityRecognizer()
        person = ExtractedEntity("PERSON", "Marcus Vance", 0, 12, 0.9, "spacy")
        org = ExtractedEntity("ORGANIZATION", "Marcus Vance", 30, 42, 0.85, "spacy")
        org_with_suffix = ExtractedEntity(
            "ORGANIZATION", "Apex Financial Corp", 60, 79, 0.92, "rule_org"
        )

        result = ner._reconcile_types([person, org, org_with_suffix])
        labels = {(e.label, e.text) for e in result}
        assert ("PERSON", "Marcus Vance") in labels
        assert ("ORGANIZATION", "Marcus Vance") not in labels
        assert ("ORGANIZATION", "Apex Financial Corp") in labels


class TestTemporalExtractor:
    """Tests for explicit, approximate, and partial temporal normalization."""

    def test_extract_iso_datetime(self):
        te = TemporalExtractor()
        text = "The log indicates an intrusion on 2024-11-04T14:32:00Z."
        times = te.extract_temporal_expressions(text)

        assert len(times) >= 1
        t = times[0]
        assert t.precision == "exact"
        assert t.normalized_start == datetime(2024, 11, 4, 14, 32, 0, tzinfo=UTC)
        assert t.normalization_status == "resolved"

    def test_naive_iso_datetime_does_not_invent_utc(self):
        te = TemporalExtractor()
        times = te.extract_temporal_expressions("Observed at 2024-11-04T14:32:00.")
        value = times[0]
        assert value.normalized_start is None
        assert value.timezone_str is None
        assert value.normalization_status == "unresolved_timezone"

    def test_explicit_est_uses_fixed_standard_offset(self):
        te = TemporalExtractor()
        times = te.extract_temporal_expressions("October 15, 2024 at 09:15 EST")
        assert times[0].normalized_start == datetime(2024, 10, 15, 14, 15, tzinfo=UTC)

    def test_extract_approximate_time(self):
        te = TemporalExtractor()
        text = "The witness heard a loud noise around 9:00 PM."
        times = te.extract_temporal_expressions(text)

        assert len(times) >= 1
        t = [item for item in times if "around" in item.raw_expression.lower()][0]
        assert t.precision == "approximate"
        # No reference date is available, so no timestamp may be fabricated
        # (previously this silently anchored the time to the year 1900).
        assert t.normalized_start is None
        assert t.normalization_status == "unresolved"

    def test_extract_approximate_time_with_reference_date(self):
        from datetime import datetime

        te = TemporalExtractor()
        ref = datetime(2024, 10, 15, tzinfo=UTC)
        times = te.extract_temporal_expressions(
            "The witness heard a loud noise around 9:00 PM.", reference_date=ref
        )
        t = [item for item in times if "around" in item.raw_expression.lower()][0]
        assert t.precision == "approximate"
        assert t.normalized_start is not None
        assert t.normalized_start.year == 2024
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

    def test_extract_year_only_partial(self):
        te = TemporalExtractor()
        times = te.extract_temporal_expressions("The shell company was registered in 2023.")

        year_entries = [t for t in times if t.raw_expression == "2023"]
        assert len(year_entries) == 1
        t = year_entries[0]
        assert t.precision == "partial"
        assert t.normalized_start.year == 2023
        assert t.normalized_start.month == 1
        assert t.normalized_end.month == 12

    def test_year_inside_identifier_not_extracted(self):
        te = TemporalExtractor()
        # "CASE-2024" is an identifier, not a temporal statement
        times = te.extract_temporal_expressions("The dossier CASE-2024 was sealed.")
        assert all(t.raw_expression != "2024" for t in times)

    def test_extract_time_range_with_reference_date(self):
        te = TemporalExtractor()
        ref = datetime(2024, 10, 15, tzinfo=UTC)
        times = te.extract_temporal_expressions(
            "The attacker was on the server from 2:00 PM to 4:00 PM.", reference_date=ref
        )

        ranges = [t for t in times if t.precision == "range"]
        assert len(ranges) == 1
        r = ranges[0]
        assert r.normalized_start.hour == 14
        assert r.normalized_end.hour == 16

    def test_time_range_without_reference_does_not_resolve(self):
        te = TemporalExtractor()
        times = te.extract_temporal_expressions(
            "The attacker was on the server from 2:00 PM to 4:00 PM.", reference_date=None
        )
        # No day anchor → no fabricated range; bare times stay unresolved
        assert all(t.precision != "range" for t in times)
        assert all(t.normalized_start is None for t in times)

    def test_no_junk_range_from_prose(self):
        te = TemporalExtractor()
        times = te.extract_temporal_expressions(
            "He transferred the funds from Acme Bank to an offshore account."
        )
        assert all(t.precision != "range" for t in times)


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
        assert (
            "financial" in event_types or "meeting" in event_types or "communication" in event_types
        )

        for ev in events:
            # Check source quote grounding
            assert ev.supporting_quote in text
            assert text[ev.start_offset : ev.end_offset] == ev.supporting_quote
            assert ev.temporal_info is not None
