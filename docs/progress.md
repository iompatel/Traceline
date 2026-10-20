# TraceLine Project Progress & Milestones Tracker

**Project Name:** TraceLine — NLP-Powered Digital Evidence Timeline Generator  
**Architecture:** Next.js (TypeScript) + FastAPI (Python) + PostgreSQL  
**Current Status:** All Phases (Phase 0 through Phase 9) 100% COMPLETE & VERIFIED  

---

## Milestone Checklist & Acceptance Criteria

### [x] Phase 0 — Architecture & Inspection
- [x] Development environment inspected (Python 3.14.6, Node 24.18.1, PostgreSQL 18.6 Homebrew).
- [x] Architecture design finalized (`docs/architecture.md`).
- [x] Database ER diagram & schema constraints documented (`docs/database-design.md`).
- [x] Role-Permission Matrix established (`docs/role-permissions.md`).
- [x] API specification created (`docs/api.md`).
- [x] Security considerations & threat model detailed (`docs/security.md`).

### [x] Phase 1 — Project Foundation
- [x] Backend structure: `app/core`, `app/db`, `app/api`, `app/modules`, `app/schemas`.
- [x] Database configuration with psycopg v3 + SQLAlchemy 2.0.
- [x] Alembic migration setup and initial migration generated and applied.
- [x] Database seed script (`app/db/seed.py`) with 4 roles and 4 default demo accounts.
- [x] Automated pytest test suite configured with isolated test database (`traceline_test`).
- [x] Health check endpoint (`GET /api/health`).

### [x] Phase 2 — Authentication & Multi-User Access Control (RBAC)
- [x] Argon2id password hashing with automatic rehash detection.
- [x] Server-side session management with SHA-256 hashed tokens in PostgreSQL.
- [x] Secure HttpOnly cookies with configurable SameSite & Secure flags.
- [x] Login rate limiting (with test environment bypass).
- [x] 4 distinct roles: Admin, Investigator, Reviewer, Viewer.
- [x] Case-specific membership enforcement (`CaseMembership` model & dependencies).
- [x] Unit tests for security utilities (`test_security.py`).
- [x] Integration tests for Auth (`test_auth.py`) and Cases (`test_cases.py`).

### [x] Phase 3 — Evidence Intake & Document Ingestion
- [x] Evidence upload route (`POST /api/v1/cases/{case_id}/evidence`).
- [x] SHA-256 hash calculation upon receipt, storing files in isolated disk storage (`storage/evidence`).
- [x] Integrity check route (`POST /api/v1/evidence/{evidence_id}/verify-integrity`).
- [x] Document ingestion adapters:
  - Plain Text (.txt) & synthetic chat logs.
  - Email exports (.eml) with header parsing (From, To, Date, Subject).
  - CSV records (structured tabular data).
  - PDF documents (PyMuPDF with page offsets).
  - DOCX documents (python-docx).
- [x] Character offset tracking, segment boundaries, page numbering.

### [x] Phase 4 — NLP Pipeline (Preprocessing, NER, Temporal, Candidate Events)
- [x] Text normalization & sentence segmentation preserving original character spans.
- [x] Named Entity Recognition:
  - People (PERSON), Organizations (ORG), Locations (GPE/LOC), Identifiers.
  - spaCy integration with `en_core_web_sm` augmented with regex patterns for forensic entities (IP, email, account).
- [x] Temporal Extraction & Normalization:
  - Exact dates (ISO formats, standard written dates).
  - Partial dates (e.g., "November 2024").
  - Date/time ranges (e.g., "from 2:00 PM to 4:30 PM").
  - Relative expressions ("yesterday", "three days later", anchored to document timestamp).
  - Approximate times ("around 9 AM", "late evening").
  - Explicit precision classification: `exact`, `approximate`, `partial`, `range`, `unknown`.
  - UTC normalization without hallucinating missing years.
- [x] Candidate Event Extraction:
  - Subject-Action-Object-Time associations.
  - Traceable supporting quote with exact start/end character offsets.
  - Initial review status defaults to `pending`.

### [x] Phase 5 — Timeline Engine & Review Module
- [x] Event persistence and relational linking (`event_times`, `event_sources`, `event_entities`).
- [x] Chronological sorting (handling undated events gracefully at the end or separated).
- [x] Filtering: date ranges, entities, event types, evidence files, review statuses.
- [x] Candidate duplicate & conflict detection (e.g. contradictory timestamps).
- [x] Review workflows: Accept, Reject, Correct (capturing audit diffs).

### [x] Phase 6 — Audit Trail & Reporting
- [x] Append-only `audit_logs` entries for evidence intake, event review, case edits.
- [x] Export generation in PDF (ReportLab), CSV, JSON formats with hash manifest.

### [x] Phase 7 — Frontend Application (Next.js + Tailwind + TypeScript)
- [x] Clean Apple-inspired design (typography, subtle borders, soft shadows, restrained blue accent).
- [x] Pages:
  - Authentication (Login with 1-click viva demo presets).
  - Role-specific Dashboard (Admin view vs Investigator view).
  - Case Workspace with Evidence Manager.
  - Interactive Chronological Timeline with visual uncertainty indicators.
  - Source Inspector & Quote Highlighting modal.
  - Reviewer Queue & Event Verification.
  - Audit Trail Viewer.
  - Report Export Center.
- [x] Vitest Component Testing suite passing (3/3).
- [x] Production build (`npm run build`) passing with zero errors.

### [x] Phase 8 — Advanced Search & Analysis Extensions
- [x] Keyword & phrase search across evidence documents (`GET /api/v1/cases/{case_id}/search`).
- [x] Evidence-grounded Question Answering (`POST /api/v1/cases/{case_id}/qa`).
- [x] Cross-document entity correlation (`GET /api/v1/cases/{case_id}/correlations`).

### [x] Phase 9 — Final Integration, Synthetic Data & Evaluation
- [x] Synthetic multi-document evidence dataset (`.txt`, `.eml`, `.csv`, `.pdf`).
- [x] NLP precision/recall/F1 empirical evaluation report (`docs/evaluation.md`).
- [x] Comprehensive university submission README with setup guide and viva questions (`README.md`).
- [x] Docker Compose orchestration configured (`docker-compose.yml`, Dockerfiles).
- [x] 37/37 Backend Tests Passing + 3/3 Frontend Tests Passing.

---
**Status: 100% COMPLETE.** Ready for viva, evaluation, and live college presentation.
