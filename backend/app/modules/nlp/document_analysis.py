"""Grounded document-level NLP intelligence.

This module deliberately uses extractive and deterministic techniques. It can
rank exact source sentences, classify document shape, identify key phrases,
detect language/script, and surface review signals without generating facts
that are absent from the evidence.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from pathlib import Path
from typing import Any

from app.modules.nlp.entities import NamedEntityRecognizer
from app.modules.nlp.preprocessing import TextPreprocessor


class DocumentAnalyzer:
    """Produce explainable document intelligence with exact source spans."""

    VERSION = "2.0"
    WORD_PATTERN = re.compile(r"[^\W\d_][^\W_'-]*", re.UNICODE)
    CURRENCY_PATTERN = re.compile(
        r"(?P<currency>[$₹€£])\s?(?P<amount>\d{1,3}(?:,\d{3})*(?:\.\d+)?)"
    )

    STOP_WORDS = {
        # English
        "about",
        "after",
        "again",
        "against",
        "also",
        "and",
        "are",
        "been",
        "before",
        "being",
        "between",
        "both",
        "but",
        "could",
        "did",
        "does",
        "during",
        "each",
        "for",
        "from",
        "had",
        "has",
        "have",
        "into",
        "its",
        "more",
        "not",
        "said",
        "that",
        "the",
        "their",
        "then",
        "there",
        "these",
        "they",
        "this",
        "through",
        "under",
        "was",
        "were",
        "what",
        "when",
        "where",
        "which",
        "while",
        "with",
        "would",
        "you",
        "your",
        # Hindi
        "और",
        "का",
        "की",
        "के",
        "को",
        "में",
        "से",
        "पर",
        "था",
        "थी",
        "थे",
        "है",
        "हैं",
        "यह",
        "उस",
        "एक",
        "ने",
        "भी",
        "लिए",
        "द्वारा",
        "बाद",
        # Gujarati
        "અને",
        "ના",
        "ની",
        "નું",
        "ને",
        "માં",
        "થી",
        "પર",
        "હતું",
        "હતી",
        "છે",
        "આ",
        "તે",
        "એક",
        "પણ",
        "માટે",
        "દ્વારા",
        "પછી",
    }

    DOCUMENT_PATTERNS: dict[str, tuple[str, ...]] = {
        "email": ("from:", "to:", "subject:", "message-id:", "sent:"),
        "transaction_record": (
            "transaction",
            "amount",
            "account",
            "debit",
            "credit",
            "beneficiary",
            "wire",
            "invoice",
            "payment",
            "transfer",
        ),
        "system_log": (
            "login",
            "logout",
            "server",
            "firewall",
            "failed",
            "success",
            "ip",
            "user_agent",
            "gateway",
            "access.log",
            "timestamp",
        ),
        "witness_statement": (
            "witness",
            "statement",
            "i saw",
            "i heard",
            "i observed",
            "deposition",
            "गवाह",
            "मैंने देखा",
            "बयान",
            "સાક્ષી",
            "મેં જોયું",
            "નિવેદન",
        ),
        "incident_report": (
            "incident",
            "officer",
            "investigation",
            "case number",
            "reported by",
            "finding",
            "evidence",
            "घटना",
            "जांच",
            "અહેવાલ",
            "તપાસ",
        ),
        "chat_or_message": ("whatsapp", "chat", "message", "sender", "recipient"),
    }

    SIGNAL_PATTERNS: dict[str, tuple[str, ...]] = {
        "threat_or_coercion": (
            "threat",
            "threatened",
            "demanded",
            "coerce",
            "blackmail",
            "intimidat",
            "धमकी",
            "डराया",
            "दबाव",
            "ધમકી",
            "દબાણ",
        ),
        "physical_harm": (
            "assault",
            "attacked",
            "injury",
            "weapon",
            "killed",
            "violence",
            "हमला",
            "चोट",
            "हथियार",
            "હુમલો",
            "ઇજા",
            "હથિયાર",
        ),
        "harassment_or_misconduct": (
            "harass",
            "misconduct",
            "inappropriate",
            "unwanted",
            "retaliat",
            "उत्पीड़न",
            "अनुचित",
            "હેરાન",
            "ગેરવર્તન",
        ),
        "credential_or_access": (
            "password",
            "credential",
            "logged in",
            "accessed",
            "admin account",
            "token",
            "otp",
            "पासवर्ड",
            "लॉग इन",
            "એક્સેસ",
            "પાસવર્ડ",
        ),
        "data_destruction": (
            "deleted",
            "wiped",
            "destroyed",
            "erased",
            "removed logs",
            "shredded",
            "डिलीट",
            "मिटाया",
            "नष्ट",
            "ડિલીટ",
            "નાશ",
        ),
        "financial_transfer": (
            "transferred",
            "wired",
            "payment",
            "paid",
            "deposit",
            "withdraw",
            "invoice",
            "राशि",
            "भुगतान",
            "ट्रांसफर",
            "ચુકવણી",
            "ટ્રાન્સફર",
        ),
        "urgency_or_concealment": (
            "urgent",
            "immediately",
            "secret",
            "confidential",
            "do not tell",
            "hide",
            "conceal",
            "तुरंत",
            "गुप्त",
            "छिपा",
            "તાત્કાલિક",
            "ગુપ્ત",
        ),
    }

    HIGH_PRIORITY_SIGNALS = {"threat_or_coercion", "physical_harm", "data_destruction"}

    def __init__(self) -> None:
        self.preprocessor = TextPreprocessor()

    def analyze(
        self,
        text: str,
        *,
        filename: str = "document",
        media_type: str = "text/plain",
    ) -> dict[str, Any]:
        """Return serializable insights; every summary sentence is source-grounded."""
        language = self._detect_language(text)
        document_type = self._classify_document(text, filename, media_type)
        keywords = self._extract_keywords(text)
        summary = self._extract_summary(text, keywords)
        signals = self._detect_signals(text)
        identifiers = self._identifier_counts(text)
        amounts = self._extract_amounts(text)
        sentences = self.preprocessor.segment_sentences(text)
        tokens = self._tokens(text)
        replacement_count = text.count("\ufffd")

        active_signals = [signal for signal in signals if signal["count"] > 0]
        tone = self._tone_label(active_signals)
        return {
            "analysis_version": self.VERSION,
            "language": language,
            "document_type": document_type,
            "keywords": keywords,
            "summary": summary,
            "review_signals": active_signals,
            "tone": tone,
            "identifiers": identifiers,
            "amounts": amounts,
            "text_quality": {
                "characters": len(text),
                "words": len(tokens),
                "sentences": len(sentences),
                "replacement_characters": replacement_count,
                "quality": "needs_review" if replacement_count else "clean",
            },
            "disclaimer": (
                "Signals are deterministic review aids, not findings of fact, intent, "
                "authenticity, guilt, or legal relevance. Verify every item against its source."
            ),
        }

    def _detect_language(self, text: str) -> dict[str, Any]:
        counts = {
            "latin": len(re.findall(r"[A-Za-z]", text)),
            "devanagari": len(re.findall(r"[\u0900-\u097F]", text)),
            "gujarati": len(re.findall(r"[\u0A80-\u0AFF]", text)),
        }
        total = sum(counts.values())
        if total == 0:
            return {"code": "unknown", "label": "Unknown", "confidence": 0.0, "scripts": counts}

        ranked = sorted(counts.items(), key=lambda item: item[1], reverse=True)
        top_script, top_count = ranked[0]
        confidence = top_count / total
        material_scripts = sum(1 for count in counts.values() if count / total >= 0.2)
        if material_scripts > 1:
            code, label = "mixed", "Mixed language"
        else:
            code, label = {
                "latin": ("en", "English / Latin script"),
                "devanagari": ("hi", "Hindi / Devanagari"),
                "gujarati": ("gu", "Gujarati"),
            }[top_script]
        return {
            "code": code,
            "label": label,
            "confidence": round(confidence, 3),
            "scripts": counts,
        }

    def _classify_document(self, text: str, filename: str, media_type: str) -> dict[str, Any]:
        lowered = text.lower()
        extension = Path(filename).suffix.lower()
        scores: dict[str, float] = {label: 0.0 for label in self.DOCUMENT_PATTERNS}
        for label, patterns in self.DOCUMENT_PATTERNS.items():
            scores[label] = sum(lowered.count(pattern) for pattern in patterns)

        if extension == ".eml" or media_type == "message/rfc822":
            scores["email"] += 5
        if extension == ".csv" or media_type == "text/csv":
            scores["transaction_record"] += 2
        if extension == ".log":
            scores["system_log"] += 5

        best_label, best_score = max(scores.items(), key=lambda item: item[1])
        if best_score <= 0:
            return {"label": "general_document", "confidence": 0.4, "scores": scores}
        total = sum(scores.values()) or best_score
        return {
            "label": best_label,
            "confidence": round(min(0.99, 0.55 + 0.45 * best_score / total), 3),
            "scores": {key: round(value, 2) for key, value in scores.items() if value > 0},
        }

    def _tokens(self, text: str) -> list[str]:
        return [match.group(0).casefold() for match in self.WORD_PATTERN.finditer(text)]

    def _extract_keywords(self, text: str, limit: int = 15) -> list[dict[str, Any]]:
        raw_tokens = self._tokens(text)
        tokens = [token for token in raw_tokens if len(token) >= 3 and token not in self.STOP_WORDS]
        if not tokens:
            return []
        unigram_counts = Counter(tokens)
        bigram_counts = Counter(
            f"{left} {right}" for left, right in zip(tokens, tokens[1:]) if left != right
        )
        candidates: list[tuple[str, int, float]] = []
        total = len(tokens)
        for term, count in unigram_counts.items():
            score = count * math.log1p(total / max(1, count))
            candidates.append((term, count, score))
        for term, count in bigram_counts.items():
            if count >= 2:
                score = count * 1.35 * math.log1p(total / count)
                candidates.append((term, count, score))
        candidates.sort(key=lambda item: (-item[2], -item[1], item[0]))
        return [
            {"term": term, "count": count, "score": round(score, 3)}
            for term, count, score in candidates[:limit]
        ]

    def _extract_summary(
        self, text: str, keywords: list[dict[str, Any]], limit: int = 3
    ) -> list[dict[str, Any]]:
        sentences = self.preprocessor.segment_sentences(text)
        if not sentences:
            return []
        keyword_weights = {str(item["term"]): float(item["score"]) for item in keywords[:10]}
        ranked: list[tuple[float, int, Any]] = []
        for index, sentence in enumerate(sentences):
            clean = sentence.clean_text.strip()
            if len(clean) < 20:
                continue
            lowered = clean.casefold()
            keyword_score = sum(
                weight for term, weight in keyword_weights.items() if term in lowered
            )
            signal_bonus = sum(
                0.8
                for patterns in self.SIGNAL_PATTERNS.values()
                if any(p in lowered for p in patterns)
            )
            temporal_bonus = 0.8 if re.search(r"\b(?:19|20)\d{2}\b|\d{1,2}:\d{2}", clean) else 0
            position_bonus = 1 / (index + 1)
            length_penalty = max(0.25, 1 - max(0, len(clean) - 350) / 700)
            score = (
                keyword_score + signal_bonus + temporal_bonus + position_bonus
            ) * length_penalty
            ranked.append((score, index, sentence))

        selected = sorted(ranked, key=lambda item: (-item[0], item[1]))[:limit]
        selected.sort(key=lambda item: item[1])
        return [
            {
                "quote": sentence.text.strip(),
                "start_offset": sentence.start_offset,
                "end_offset": sentence.end_offset,
                "score": round(score, 3),
            }
            for score, _, sentence in selected
        ]

    def _detect_signals(self, text: str) -> list[dict[str, Any]]:
        lowered = text.casefold()
        results = []
        for signal, patterns in self.SIGNAL_PATTERNS.items():
            matches = {pattern for pattern in patterns if pattern.casefold() in lowered}
            count = sum(lowered.count(pattern.casefold()) for pattern in matches)
            results.append(
                {
                    "signal": signal,
                    "count": count,
                    "priority": "high" if signal in self.HIGH_PRIORITY_SIGNALS else "review",
                    "matched_terms": sorted(matches)[:8],
                }
            )
        return results

    @staticmethod
    def _tone_label(active_signals: list[dict[str, Any]]) -> dict[str, Any]:
        if not active_signals:
            return {"label": "documentary_or_neutral", "score": 0.0}
        ordered = sorted(active_signals, key=lambda item: (-int(item["count"]), item["signal"]))
        top = ordered[0]
        return {
            "label": top["signal"],
            "score": round(min(1.0, int(top["count"]) / 4), 3),
        }

    @staticmethod
    def _identifier_counts(text: str) -> dict[str, int]:
        return {
            "emails": len(list(NamedEntityRecognizer.EMAIL_PATTERN.finditer(text))),
            "ip_addresses": len(list(NamedEntityRecognizer.IP_PATTERN.finditer(text))),
            "phone_numbers": len(list(NamedEntityRecognizer.PHONE_PATTERN.finditer(text))),
            "reference_ids": len(list(NamedEntityRecognizer.TRANSACTION_ID_PATTERN.finditer(text))),
        }

    def _extract_amounts(self, text: str) -> list[dict[str, Any]]:
        amounts = []
        for match in self.CURRENCY_PATTERN.finditer(text):
            value = float(match.group("amount").replace(",", ""))
            amounts.append(
                {
                    "currency_symbol": match.group("currency"),
                    "value": value,
                    "raw": match.group(0),
                    "start_offset": match.start(),
                    "end_offset": match.end(),
                }
            )
        return amounts[:50]
