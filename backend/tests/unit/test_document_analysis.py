"""Unit tests for grounded document-level NLP intelligence."""

from app.modules.nlp.document_analysis import DocumentAnalyzer
from app.modules.nlp.entities import NamedEntityRecognizer
from app.modules.nlp.events import EventExtractor
from app.modules.nlp.temporal import TemporalExtractor


class TestDocumentAnalyzer:
    def test_language_and_document_type_detection(self):
        analyzer = DocumentAnalyzer()
        email = analyzer.analyze(
            "From: officer@example.com\nTo: lead@example.com\nSubject: Urgent incident\n\n"
            "The administrator accessed the server and deleted logs.",
            filename="message.eml",
            media_type="message/rfc822",
        )
        assert email["language"]["code"] == "en"
        assert email["document_type"]["label"] == "email"
        assert any(item["signal"] == "data_destruction" for item in email["review_signals"])

    def test_hindi_and_gujarati_scripts(self):
        analyzer = DocumentAnalyzer()
        hindi = analyzer.analyze("अधिकारी ने गवाह का बयान दर्ज किया और तुरंत रिपोर्ट भेजी।")
        gujarati = analyzer.analyze("અધિકારીએ સાક્ષીનું નિવેદન નોંધ્યું અને અહેવાલ મોકલ્યો.")
        assert hindi["language"]["code"] == "hi"
        assert gujarati["language"]["code"] == "gu"

    def test_summary_offsets_are_exact(self):
        analyzer = DocumentAnalyzer()
        text = (
            "Routine cover note. "
            "On 2024-10-15T08:30:00Z, Officer Maya Patel accessed the secure server. "
            "The audit team reported that logs were deleted immediately."
        )
        result = analyzer.analyze(text)
        assert result["summary"]
        for sentence in result["summary"]:
            assert text[sentence["start_offset"] : sentence["end_offset"]] == sentence["quote"]

    def test_currency_and_identifier_grounding(self):
        result = DocumentAnalyzer().analyze(
            "₹250,000 was transferred from account ACC-77881 via IP 198.51.100.9."
        )
        assert result["amounts"][0]["value"] == 250000.0
        assert result["identifiers"]["ip_addresses"] == 1
        assert result["identifiers"]["reference_ids"] == 1


class TestMultilingualEvents:
    def test_hindi_and_gujarati_action_triggers(self):
        extractor = EventExtractor()
        hindi_events = extractor.extract_events("अधिकारी ने सर्वर लॉग डिलीट किया।")
        gujarati_events = extractor.extract_events("અધિકારીએ ફાઇલ ડાઉનલોડ કરી.")
        assert any(event.event_type == "cyber_access" for event in hindi_events)
        assert any(event.event_type == "cyber_access" for event in gujarati_events)

    def test_person_alias_canonicalization(self):
        assert NamedEntityRecognizer.canonicalize("PERSON", "Dr. Maya Patel") == "Maya Patel"
        assert NamedEntityRecognizer.canonicalize("PERSON", "Officer Maya Patel") == "Maya Patel"


class TestAmbiguousDates:
    def test_ambiguous_slash_date_is_not_guessed(self):
        result = TemporalExtractor().extract_temporal_expressions(
            "The event occurred on 04/05/2024."
        )
        value = next(item for item in result if item.raw_expression == "04/05/2024")
        assert value.normalized_start is None
        assert value.normalization_status == "ambiguous_numeric_date"
