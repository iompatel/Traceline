# TraceLine — Digital Evidence Timeline Generator

**An NLP-Powered Digital Forensics Support and Chronological Data Analysis System**

[![Tests](https://img.shields.io/badge/Tests-37%20passed-emerald)](./backend/tests)
[![Frontend-Tests](https://img.shields.io/badge/Vitest-3%20passed-emerald)](./frontend/tests)
[![Python](https://img.shields.io/badge/Python-3.14%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-teal)](https://fastapi.tiangolo.com/)
[![Next.js](https://img.shields.io/badge/Next.js-15.1-black)](https://nextjs.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-18-blue)](https://www.postgresql.org/)

---

## 1. Project Overview & Problem Statement

Modern digital forensic investigations often face hundreds of unstructured files—incident reports, email threads (`.eml`), chat logs, tabular CSV records, and PDF documents. Manually reconciling timestamps across disjointed sources is labor-intensive, error-prone, and risks missing critical narrative contradictions.

**TraceLine** is a modular web application that ingests multi-format digital evidence files, computes immutable cryptographic SHA-256 digests, applies Natural Language Processing (Named Entity Recognition and Temporal Expression Normalization), extracts candidate events, and constructs an interactive, searchable chronological timeline.

### Core Engineering Guarantees
1. **Source Traceability:** Every candidate event is strictly grounded in an exact source document, page number, and character span quotation.
2. **Zero Temporal Hallucination:** Expressions lacking explicit years (e.g. *"at 14:00"*) are preserved with `precision = "partial"` rather than fabricating an arbitrary year.
3. **Multi-User Role-Based Access Control (RBAC):** Genuine server-side authorization enforcing least-privilege access across 4 distinct roles and explicit case memberships.
4. **Honest Forensic Disclaimers:** TraceLine organizes information for human investigators; it does not claim to authenticate origin or declare legal guilt.

---

## 2. System Architecture

TraceLine is designed as a **Modular Monolith** with clean boundaries between presentation, business logic, storage, and natural language processing.

```mermaid
flowchart TD
    subgraph Client["Presentation Layer (Next.js 15 + TypeScript)"]
        UI[Apple-Inspired Responsive UI]
        TL_VIEW[Interactive Chronological Timeline]
        INSP_MODAL[Source Offset & Quotation Inspector]
        API_CLIENT[Typed Fetch API Client]
    end

    subgraph Backend["Application Server (FastAPI REST API)"]
        AUTH[Auth & RBAC Module<br/>Argon2id + Secure Sessions]
        CASES[Case Management & Memberships]
        EVID[Evidence Intake & SHA-256 Engine]
        INGEST[Multi-Format Ingestion Adapters<br/>PDF, TXT, EML, CSV, DOCX]
        NLP_PIPE[NLP Pipeline<br/>spaCy + Deterministic Temporal Rules]
        TIMELINE_SVC[Timeline Engine<br/>Sorting, Deduplication & Conflict Detection]
        REVIEW_SVC[Human-in-the-Loop Review Queue]
        AUDIT_SVC[Append-Only Audit Trail]
        REPORT_SVC[ReportLab PDF / CSV / JSON Generator]
    end

    subgraph Storage["Persistent Storage"]
        PG[(PostgreSQL Database<br/>UUID PKs, Foreign Keys, Indexes)]
        LOCAL_STORE[(Isolated Private Disk Storage<br/>evidence/ & exports/)]
    end

    UI --> API_CLIENT
    API_CLIENT -->|HTTP / Cookies| AUTH
    API_CLIENT -->|REST /api/v1| CASES
    API_CLIENT -->|REST /api/v1| EVID
    API_CLIENT -->|REST /api/v1| TIMELINE_SVC
    API_CLIENT -->|REST /api/v1| REPORT_SVC

    AUTH --> PG
    CASES --> PG
    EVID --> PG
    EVID --> LOCAL_STORE
    INGEST --> LOCAL_STORE
    INGEST --> NLP_PIPE
    NLP_PIPE --> PG
    TIMELINE_SVC --> PG
    REVIEW_SVC --> PG
    AUDIT_SVC --> PG
    REPORT_SVC --> PG
    REPORT_SVC --> LOCAL_STORE
```

---

## 3. UML Use-Case Diagram

```mermaid
flowchart LR
    Admin((System Admin))
    Investigator((Investigator))
    Reviewer((Reviewer / Supervisor))
    Viewer((Viewer))

    UC1[Manage User Accounts & Roles]
    UC2[Create & Manage Cases]
    UC3[Upload Evidence Files]
    UC4[Verify SHA-256 File Hashes]
    UC5[Run NLP Extraction]
    UC6[Explore Interactive Timeline]
    UC7[Inspect Supporting Quotations & Spans]
    UC8[Accept, Reject, or Correct Events]
    UC9[Inspect Append-Only Audit History]
    UC10[Generate PDF/CSV/JSON Reports]

    Admin --> UC1
    Admin --> UC2
    Admin --> UC9

    Investigator --> UC2
    Investigator --> UC3
    Investigator --> UC4
    Investigator --> UC5
    Investigator --> UC6
    Investigator --> UC7
    Investigator --> UC8
    Investigator --> UC10

    Reviewer --> UC6
    Reviewer --> UC7
    Reviewer --> UC8
    Reviewer --> UC9

    Viewer --> UC6
    Viewer --> UC7
```

---

## 4. NLP Pipeline & Temporal Normalization

```mermaid
flowchart TD
    DOC[Uploaded Evidence Document] --> ADAPTER[Ingestion Adapter Selection<br/>Email, CSV, PDF, Docx, PlainText]
    ADAPTER --> EXTRACT_SEG[Structured Segments & Page Mapping]
    EXTRACT_SEG --> PREPROC[Sentence Segmentation & Span Tracker]
    
    PREPROC --> NER[Named Entity Recognition<br/>PERSON, ORG, LOC, IP, Email, Account]
    PREPROC --> TEMP[Temporal Normalizer<br/>Exact, Approximate, Range, Partial, Unknown]
    
    NER --> EVENT_EXTRACT[Candidate Event Synthesis]
    TEMP --> EVENT_EXTRACT
    
    EVENT_EXTRACT --> EVENT_RECORD[Candidate Event<br/>- Normalized UTC Start/End<br/>- Precision Level<br/>- Source Quote & Character Offsets<br/>- Review Status: Pending]
    EVENT_RECORD --> TIMELINE[Timeline Sorting & Duplicate / Conflict Engine]
```

### Temporal Precision Taxonomy
- `exact`: Full date and clock time resolved (e.g. `2024-10-15T14:30:00Z`).
- `approximate`: Fuzzy time markers (e.g. *"around 9:00 AM"*, *"circa 2022"*).
- `partial`: Incomplete specifications (e.g. *"October 2024"*, *"year 2023"*).
- `range`: Definite start and end bounds (e.g. *"between 09:00 AM and 09:30 AM"*).
- `unknown`: Present but undated records (placed at the end, explicitly labeled `UNDATED`).

---

## 5. Database Schema & Constraints

The PostgreSQL schema uses **UUID primary keys** to prevent sequential ID enumeration, explicit foreign keys with cascading policies, and indices on query filters.

```mermaid
erDiagram
    users ||--o{ user_roles : has
    users ||--o{ sessions : has
    users ||--o{ case_memberships : member_of
    users ||--o{ evidence_files : uploads
    users ||--o{ audit_logs : performs
    users ||--o{ report_exports : generates

    roles ||--o{ user_roles : assigned_to

    cases ||--o{ case_memberships : has_members
    cases ||--o{ evidence_files : contains
    cases ||--o{ events : contains
    cases ||--o{ entities : contains
    cases ||--o{ audit_logs : tracks
    cases ||--o{ report_exports : exports

    evidence_files ||--o{ evidence_extractions : produces
    evidence_files ||--o{ event_sources : cited_in
    evidence_files ||--o{ processing_jobs : tracked_in

    events ||--o{ event_times : has_times
    events ||--o{ event_sources : has_sources
    events ||--o{ event_entities : involves

    entities ||--o{ event_entities : linked_to
```

---

## 6. Role-Permission Matrix

| Action | Admin | Investigator | Reviewer | Viewer |
|:---|:---:|:---:|:---:|:---:|
| **Manage Users & Role Assignment** | ✅ | ❌ | ❌ | ❌ |
| **Create New Case** | ✅ | ✅ | ❌ | ❌ |
| **Intake Digital Evidence** | 🔒 | 🔒 | ❌ | ❌ |
| **Verify SHA-256 Digest** | 🔒 | 🔒 | 🔒 | 🔒 |
| **Run NLP Pipeline Extraction** | 🔒 | 🔒 | ❌ | ❌ |
| **Explore Interactive Timeline** | 🔒 | 🔒 | 🔒 | 🔒 |
| **Inspect Source Quotations & Offsets** | 🔒 | 🔒 | 🔒 | 🔒 |
| **Accept / Reject Candidate Event** | 🔒 | 🔒 | 🔒 | ❌ |
| **Correct Event Description** | 🔒 | 🔒 | 🔒 | ❌ |
| **View Append-Only Audit Trail** | 🔒 | 🔒 | 🔒 | ❌ |
| **Generate & Download Reports** | 🔒 | 🔒 | ❌ | ❌ |

*(Legend: ✅ Global Privilege | ❌ Denied | 🔒 Allowed strictly within assigned Case Membership)*

---

## 7. Security Architecture

1. **Password Security:** Hashes stored using `Argon2id` ($m=65536, t=3, p=4$) with automatic rehash detection.
2. **Session Storage:** Tokens generated via `secrets.token_hex(32)` stored as SHA-256 hashes in PostgreSQL; cookies transmitted with `HttpOnly`, `SameSite=Lax`, and configurable `Secure` flags.
3. **Storage Isolation:** Uploaded evidence files are placed in an isolated private directory with UUID file keys; user-supplied filenames are never used as filesystem paths.
4. **Append-Only Auditing:** Consequential operations (evidence upload, integrity check, review decisions, report generation) create irreversible audit entries recording actor, timestamp, and before/after diffs.
5. **Rate Limiting:** Brute-force protection on the login endpoint limits attempts per window.

---

## 8. Installation & Setup Guide

### Prerequisites
- Python 3.12+ (tested on Python 3.14.6)
- Node.js 20+ (tested on Node v24.18.1)
- PostgreSQL 16+ (running locally on port 5432)

### Step 1: Database Configuration
```bash
# Log in to PostgreSQL and create the user and database
psql postgres -c "CREATE USER traceline WITH PASSWORD 'traceline';"
psql postgres -c "CREATE DATABASE traceline OWNER traceline;"
psql postgres -c "CREATE DATABASE traceline_test OWNER traceline;"
```

### Step 2: Backend Setup
```bash
cd backend

# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -e ".[dev]"
python -m spacy download en_core_web_sm

# Apply database migrations
alembic upgrade head

# Seed default roles and demo accounts
python -m app.db.seed

# Run backend test suite (37 tests)
python -m pytest tests/ -v

# Start FastAPI server on port 8000
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### Step 3: Frontend Setup
```bash
cd ../frontend

# Install npm packages
npm install

# Run component test suite (Vitest)
npm run test -- --run

# Build production Next.js bundle
npm run build

# Start Next.js development server on port 3000
npm run dev
```

Visit **`http://localhost:3000`** in your browser.

---

## 9. Viva & Presentation Demo Walkthrough

TraceLine includes built-in demo credentials for all 4 roles. You can sign in using the 1-click preset buttons on `/login`:

| Role | Email | Password | Viva Demonstration Purpose |
|:---|:---|:---|:---|
| **Investigator** | `investigator@traceline.demo` | `Invest@12345` | Upload evidence, trigger NLP, build timeline, export reports |
| **Reviewer** | `reviewer@traceline.demo` | `Review@12345` | Examine pending candidate events, inspect source quotes, accept/correct |
| **Administrator** | `admin@traceline.demo` | `Admin@12345` | User management, activate/deactivate accounts, system health |
| **Viewer** | `viewer@traceline.demo` | `Viewer@12345` | Read-only inspection; demonstrate 403 Forbidden on upload/review |

### 5-Minute Viva Demo Script
1. **Log in as Investigator:** Click the "Investigator" preset button on the login screen.
2. **Create a Case:** Click *"+ New Case Dossier"* (e.g. `CASE-9901` — *"Operation Aegis"*).
3. **Upload Synthetic Evidence:** Click *"+ Intake Evidence"* and upload `sample_data/synthetic/investigation_report.txt` or `sample_data/synthetic/email_thread.eml`.
4. **Demonstrate Cryptographic Fingerprint:** Click *"Verify SHA-256"*. The system re-hashes the stored file and validates consistency against the recorded digest.
5. **Run NLP Pipeline:** Click *"Run NLP"*. Observe sentence segmentation, NER, and candidate event extraction in real-time.
6. **Timeline Exploration:** Switch to the *"Chronological Timeline"* tab. Show:
   - Chronologically ordered event sequence in UTC.
   - Uncertainty pills (`Exact`, `Approximate`, `Partial Date`, `Undated`).
   - Click *"Inspect"* on an event to open the **Source Inspector Modal**, showing the exact quoted sentence and character start/end offsets.
7. **Human-in-the-Loop Review:** Click the green Check to *Accept* an event, or the Pencil icon to *Correct* an event.
8. **Export Dossier:** Click *"Export Report"* → select **PDF Report**. Download and open the generated PDF displaying the executive table, SHA-256 digest, and forensic disclaimer.
9. **Audit Trail Verification:** Switch to the *"Audit Trail"* tab to show the append-only record of every upload, verification, and review decision.

---

## 10. NLP Evaluation & Performance Metrics

Evaluated on the synthetic forensic benchmark dataset (`sample_data/synthetic/evaluation_dataset.json`):

| Pipeline Component | Precision | Recall | F1 Score |
|:---|:---:|:---:|:---:|
| **Named Entity Recognition (NER)** | **75.00%** | **92.31%** | **82.76%** |
| **Temporal Expression Extraction** | **100.00%** | **100.00%** | **100.00%** |
| **Candidate Event Extraction** | **57.14%** | **57.14%** | **57.14%** |

- **Average Processing Latency:** `23.36 ms` per document
- **Throughput:** ~`42.8 docs/second` (single thread, CPU)
- *See [docs/evaluation.md](./docs/evaluation.md) for detailed confusion matrices and analysis.*

---

## 11. Viva Defense & Architectural Questions

#### Q1: Why did you choose a Modular Monolith instead of Microservices?
> *"For an evidence analysis application at this stage, a modular monolith provides strong transactional consistency, simplified deployment, lower operational complexity, and avoids distributed latency. Separate domain modules (auth, evidence, nlp, timeline, review, audit) have explicit interfaces and can be broken into independent microservices later if ingestion throughput requires distributed worker queues."*

#### Q2: Why did you store session tokens as SHA-256 hashes instead of plain JWTs?
> *"JWTs stored in browser `localStorage` are vulnerable to XSS exfiltration, and stateless JWTs cannot be revoked immediately when an account is compromised or deactivated. TraceLine uses server-side sessions stored in PostgreSQL with cryptographically random tokens delivered via `HttpOnly`, `SameSite=Lax` cookies. We only store the SHA-256 hash of the token in the database, protecting active sessions even if the database is read-compromised."*

#### Q3: How do you prevent temporal hallucinations in NLP?
> *"Standard date parsers often default missing years to the current year (e.g. parsing 'March 14 at 10:00 AM' as 2026). TraceLine introduces explicit precision classification (`exact`, `approximate`, `partial`, `range`, `unknown`). If a document only states 'October 2024' or 'at 14:00', the system flags it as partial or unresolved, preserving the ambiguity rather than manufacturing an unstated occurrence timestamp."*

#### Q4: What are the primary forensic limitations of this system?
> *"TraceLine is an exploratory and investigative decision-support prototype. A matching SHA-256 hash proves consistency with the file uploaded to the server; it does not prove the document was not manipulated before upload. Furthermore, extracted events are candidate propositions that require human reviewer sign-off before legal presentation."*

---

## 12. Project Directory Layout

```text
NLP/
├── backend/
│   ├── app/
│   │   ├── api/v1/          # REST route handlers (auth, cases, evidence, timeline, reports, search)
│   │   ├── core/            # Config, database engine, security (Argon2id)
│   │   ├── db/              # SQLAlchemy models & idempotent seed script
│   │   ├── modules/
│   │   │   ├── auth/        # Service, dependencies, session resolution
│   │   │   ├── evidence/    # Intake, private storage, SHA-256 verification
│   │   │   ├── ingestion/   # Document adapters (PDF, TXT, EML, CSV, DOCX)
│   │   │   ├── nlp/         # Preprocessing, NER, temporal extraction, event synthesis, evaluate
│   │   │   ├── timeline/    # Chronological engine, duplicate & conflict detection
│   │   │   ├── review/      # Human review decisions (accept/reject/correct)
│   │   │   ├── audit/       # Append-only audit logger
│   │   │   ├── reports/     # ReportLab PDF, CSV, JSON generator
│   │   │   └── search/      # Grounded Q&A and cross-document correlation
│   │   ├── schemas/         # Pydantic validation contracts
│   │   └── main.py          # FastAPI application entrypoint
│   ├── migrations/          # Alembic database migrations
│   ├── tests/               # 37 passing unit & integration tests
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── app/             # Next.js App Router (login, dashboard, case workspace)
│   │   ├── components/      # Navbar, Timeline, Modals, AuditViewer, Correlation
│   │   ├── context/         # AuthContext session provider
│   │   ├── lib/             # Typed API client
│   │   └── types/           # TypeScript interfaces
│   ├── tests/               # Vitest component tests
│   └── package.json
├── sample_data/synthetic/   # Multi-format synthetic evidence (PDF, TXT, EML, CSV)
├── docs/                    # Architecture, database ER, API, permissions, security, evaluation
├── docker-compose.yml       # Production/development container orchestration
└── README.md
```

---

**TraceLine — Completed College Engineering Project**
