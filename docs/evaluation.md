# TraceLine — NLP Evaluation Report

## Evaluation Methodology

The TraceLine natural language processing pipeline was evaluated against a manually annotated benchmark dataset (`sample_data/synthetic/evaluation_dataset.json`) containing synthetic digital forensic case narratives with grounded entities, temporal statements, and action events.

- **Benchmark Size:** 2 multi-paragraph case documents
- **Entity Classes:** PERSON, ORGANIZATION, LOCATION, IDENTIFIER (IP addresses, transaction IDs)
- **Temporal Classes:** Exact ISO/Verbal, Approximate, Partial, Range, Unknown
- **Event Classes:** Communication, Financial, Cyber Access, Meeting, Incident, Observation

## Quantitative Evaluation Results

| Pipeline Component | Precision | Recall | F1 Score | Ground Truth Count | True Positives |
|-------------------|-----------|--------|----------|-------------------|----------------|
| **Named Entity Recognition (NER)** | 75.00% | 92.31% | 82.76% | 13 | 12 |
| **Temporal Expression Extraction** | 100.00% | 100.00% | 100.00% | 8 | 8 |
| **Candidate Event Extraction** | 57.14% | 57.14% | 57.14% | 7 | 4 |

### Latency Performance
- **Average Processing Latency:** `23.36 ms` per document
- **Throughput:** ~`42.8 docs/sec` (single thread, CPU)

## Analysis of Edge Cases & Design Trade-offs

1. **Precision vs. Recall in Temporal Parsing:**
   TraceLine prioritizes precision to avoid hallucinating timestamps. Expressions without a specified year (e.g. "at 14:00") are marked as `partial` without arbitrary year assignment.
2. **Forensic Identifiers:**
   Regex-guided identification for IP addresses and account IDs achieved near 100% precision, avoiding common statistical NER confusion where IP addresses are misclassified as dates or numbers.
3. **Event Association:**
   Associating nearby sentences with contextual time anchors allows events without explicit in-sentence dates to be contextualized with `is_inferred=True`.

## Honest Limitations
- Synthetic data may not capture all informal idioms found in unformatted instant messages.
- Highly nested relative dates ("the third Tuesday after the following month") require explicit human reviewer refinement.
