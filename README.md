<div align="center">
  <img src="./assets/hero.svg" alt="TraceLine — NLP-Powered Digital Evidence Timeline Generator" width="100%">
</div>

<p align="center">
  <a href="https://github.com/iompatel/traceline/actions/workflows/ci.yml"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/iompatel/traceline/ci.yml?branch=master&style=for-the-badge&logo=githubactions&logoColor=white&label=CI"></a>
  <img alt="Backend tests" src="https://img.shields.io/badge/backend%20tests-106%20passing-10b981?style=for-the-badge&logo=pytest&logoColor=white">
  <img alt="Frontend tests" src="https://img.shields.io/badge/frontend%20tests-5%20passing-10b981?style=for-the-badge&logo=vitest&logoColor=white">
  <img alt="License" src="https://img.shields.io/badge/license-MIT-8b5cf6?style=for-the-badge&logo=opensourceinitiative&logoColor=white">
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.12%2B-3776AB?style=flat-square&logo=python&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-0.162-009688?style=flat-square&logo=fastapi&logoColor=white">
  <img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-16%2B-4169E1?style=flat-square&logo=postgresql&logoColor=white">
  <img alt="spaCy" src="https://img.shields.io/badge/spaCy-3.8-09A3D5?style=flat-square&logo=spacy&logoColor=white">
  <img alt="Next.js" src="https://img.shields.io/badge/Next.js-16.4.6-000000?style=flat-square&logo=nextdotjs&logoColor=white">
  <img alt="React" src="https://img.shields.io/badge/React-19-61DAFB?style=flat-square&logo=react&logoColor=black">
  <img alt="TypeScript" src="https://img.shields.io/badge/TypeScript-5.7-3178C6?style=flat-square&logo=typescript&logoColor=white">
  <img alt="Docker" src="https://img.shields.io/badge/Docker-ready-2496ED?style=flat-square&logo=docker&logoColor=white">
</p>

<p align="center">
  <b>Upload messy evidence. Get a defensible, source-cited timeline.</b><br>
  <sub>TraceLine ingests PDFs, emails, chat logs, CSVs and DOCX files, verifies their SHA-256 digests, extracts candidate events with spaCy and deterministic temporal rules, and builds an interactive chronology that a human reviewer must sign off on.</sub>
</p>

<div align="center">
  <img src="./assets/pipeline.svg" alt="Pipeline: evidence → ingestion → NLP → timeline → report" width="100%">
</div>

<br>

| <sub>BACKEND TESTS</sub> | <sub>REST ENDPOINTS</sub> | <sub>RBAC ROLES</sub> | <sub>DOC FORMATS</sub> | <sub>NER F1</sub> | <sub>TEMPORAL F1</sub> |
|:---:|:---:|:---:|:---:|:---:|:---:|
| **106** | **60** | **6** | **5** | **94.7%** | **96.6%** |

<div align="center">
  <img src="./assets/divider.svg" alt="" width="100%">
</div>

## 📖 Table of contents

<table>
  <tr>
    <td valign="top" width="50%">

**The project**
- [What TraceLine solves](#-what-traceline-solves)
- [Engineering guarantees](#-engineering-guarantees)
- [v1.0 highlights](#-v10-highlights)
- [Feature tour](#-feature-tour)

**Design**
- [System architecture](#-system-architecture)
- [Use cases &amp; roles](#use-cases--roles)
- [NLP pipeline](#-nlp-pipeline--temporal-normalization)
- [Database schema](#-database-schema)
- [Security model](#-security-model)

    </td>
    <td valign="top" width="50%">

**Build**
- [Tech stack](#-tech-stack)
- [Quickstart](#-quickstart)
- [Environment variables](#-environment-variables)
- [API reference](#-api-reference)
- [Project layout](#-project-layout)

**Evidence & notes**
- [NLP evaluation](#-nlp-evaluation)
- [Demo walkthrough](#-demo-walkthrough)
- [Viva / design Q&A](#-design-qa)
- [Limitations & ethics](#-limitations--ethical-use)
- [License](#-license)

    </td>
  </tr>
</table>

<div align="center">
  <img src="./assets/divider.svg" alt="" width="100%">
</div>

## 🎯 What TraceLine solves

A single digital investigation produces hundreds of unstructured artifacts: incident reports, `.eml` threads, chat logs, access logs, tabular CSVs and PDFs. Reconciling their timestamps by hand is slow, error-prone, and quietly loses the contradictions that decide a case.

TraceLine turns that pile into a **chronology you can defend line by line**:

| Step | What happens | Why it matters |
|:--|:--|:--|
| **Intake** | File is stored under a UUID key, hashed with SHA-256 | Chain of custody, duplicate detection |
| **Ingest** | Format adapter splits the document into segments + page maps | Text never leaves its original coordinates |
| **Analyze** | spaCy NER + temporal rules produce candidate events | Machine speed, human verdicts |
| **Review** | Reviewer accepts / rejects / corrects; Approver signs off | Nothing enters the timeline unreviewed |
| **Export** | PDF / CSV / JSON with digest + disclaimer | Reproducible, attributable output |

<br>

## 🛡️ Engineering guarantees

#### 🔍 Source traceability

Every candidate event is bound to a document, a page, and an exact character span. Open the Source Inspector and the quoted sentence is highlighted at its real offsets.

#### 🕰️ Zero temporal hallucination

Expressions without a year (*"at 14:00"*) stay `precision = "partial"`. TraceLine preserves ambiguity instead of inventing a date.

#### 🔐 Real server-side RBAC

Six roles, explicit case memberships, and authorisation enforced in the API layer — not in the UI. Viewers get honest `403`s.

#### ⚖️ Honest forensic posture

A digest proves the stored file is unchanged since upload. It does **not** prove the file was authentic before upload — and the UI says so.

<br>

## ✨ v1.0 highlights

<details open>
<summary><b>⚙️ Durable evidence pipeline</b></summary>

Uploads create a PostgreSQL-backed, leased NLP job (`POST /evidence/{id}/process?async=true` → `202`). Workers safely resume queued or stale work after a restart while the UI polls live progress. No lost analyses, no double-processing.

</details>

<details open>
<summary><b>🧠 Grounded NLP intelligence</b></summary>

Language and script detection (English, Hindi, Gujarati), document classification, extractive source-cited summaries, key topics, entity aliases, confidence scores, deterministic review signals, entity co-occurrence networks, and case-level data-quality checks.

</details>

<details open>
<summary><b>🤝 Independent review and final approval</b></summary>

The case creator becomes Lead Investigator. Assigned Reviewers verify NLP candidates, assigned Approvers give the final decision or explicitly request changes, and unresolved events block case closure.

</details>

<details open>
<summary><b>🗂️ Collaborative analysis (Timesketch-style)</b></summary>

Per-user event **stars** with a starred-only filter, **discussion threads** on every event, an **event-density histogram** (day/month buckets), and **duplicate-SHA-256 detection** that rejects identical re-uploads as a chain-of-custody signal.

</details>

<details open>
<summary><b>🔔 Case-scoped live updates</b></summary>

A persisted notification feed for assignments, evidence processing, discussion, review, approval, reports, and administrative changes, filterable by *all cases* or *this case*.

</details>

<details open>
<summary><b>🎛️ Full investigator toolkit</b></summary>

Manual event recording (labelled `manual_entry`, audit-logged), an Entities browser, admin-initiated password reset that signs out all devices, admin-only evidence deletion with cascade, timeline pagination, and a persistent light/dark theme.

</details>

<details open>
<summary><b>🛡️ Defence in depth</b></summary>

Session-bound CSRF tokens, nonce-based CSP, security headers, tiered rate limiting (per-IP + per-account with exponential backoff), magic-byte upload sniffing that rejects renamed executables, a global error handler that never leaks internals, and audited admin CRUD.

</details>

<details open>
<summary><b>✅ Review-safe re-processing</b></summary>

Unreviewed extraction is replaced idempotently. Once an event carries a review decision, a star, or a comment, re-processing is blocked — human work is never erased.

</details>

<div align="center">
  <img src="./assets/divider.svg" alt="" width="100%">
</div>

## 🧭 Feature tour

<table>
  <tr>
    <td width="33%" valign="top">
      <h3>📥 Intake</h3>
      <ul>
        <li>Drag-and-drop upload</li>
        <li>Magic-byte sniffing</li>
        <li>SHA-256 digest + re-verify</li>
        <li>Duplicate rejection</li>
        <li>Private UUID storage</li>
      </ul>
    </td>
    <td width="33%" valign="top">
      <h3>🧬 Analysis</h3>
      <ul>
        <li>spaCy NER (PERSON, ORG, LOC)</li>
        <li>Custom IP / email / account rules</li>
        <li>Temporal precision taxonomy</li>
        <li>Entity aliases &amp; co-occurrence</li>
        <li>Document &amp; language detection</li>
      </ul>
    </td>
    <td width="33%" valign="top">
      <h3>🕒 Timeline</h3>
      <ul>
        <li>UTC-sorted chronology</li>
        <li>Precision pills per event</li>
        <li>Density histogram</li>
        <li>Starred-only filtering</li>
        <li>Conflict &amp; duplicate detection</li>
      </ul>
    </td>
  </tr>
  <tr>
    <td valign="top">
      <h3>👥 Review</h3>
      <ul>
        <li>Accept / reject / correct</li>
        <li>Per-event discussion</li>
        <li>Approval queue</li>
        <li>Changes-requested loop</li>
        <li>Closure blocked while pending</li>
      </ul>
    </td>
    <td valign="top">
      <h3>📤 Reports</h3>
      <ul>
        <li>PDF via ReportLab</li>
        <li>CSV with formula-injection guard</li>
        <li>JSON for pipelines</li>
        <li>Approved-only or full case</li>
        <li>Digest + disclaimer embedded</li>
      </ul>
    </td>
    <td valign="top">
      <h3>🔎 Audit</h3>
      <ul>
        <li>Append-only log</li>
        <li>Before/after diffs</li>
        <li>Actor + timestamp</li>
        <li>Case-scoped viewer</li>
        <li>Export events recorded</li>
      </ul>
    </td>
  </tr>
</table>

<div align="center">
  <img src="./assets/divider.svg" alt="" width="100%">
</div>

## 🏗️ System architecture

TraceLine is a **modular monolith**: strong transactional consistency, one deployable, clean module boundaries that can be split into services later.

```mermaid
flowchart TD
    subgraph Client["Presentation Layer (Next.js 16 + TypeScript)"]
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

### Use cases & roles

```mermaid
flowchart LR
    Admin((System Admin))
    Investigator((Investigator))
    Reviewer((Reviewer))
    Approver((Final Approver))
    Viewer((Viewer))

    UC1[Manage User Accounts & Roles]
    UC2[Create & Manage Cases]
    UC3[Upload Evidence Files]
    UC4[Verify SHA-256 File Hashes]
    UC5[Run NLP Extraction]
    UC6[Explore Interactive Timeline]
    UC7[Inspect Supporting Quotations & Spans]
    UC8[Accept, Reject, or Correct Events]
    UC8B[Final Approve / Reject / Request Changes]
    UC9[Inspect Append-Only Audit History]
    UC10[Generate PDF/CSV/JSON Reports]

    Admin --> UC1
    Admin --> UC9
    Investigator --> UC2
    Investigator --> UC3
    Investigator --> UC4
    Investigator --> UC5
    Investigator --> UC6
    Investigator --> UC7
    Investigator --> UC10
    Reviewer --> UC7
    Reviewer --> UC8
    Approver --> UC8B
    Viewer --> UC6
    Viewer --> UC7
```

### Role-permission matrix

| Action | Admin | Lead Inv. | Investigator | Reviewer | Approver | Viewer |
|:---|:---:|:---:|:---:|:---:|:---:|:---:|
| **Manage global users/roles** | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ |
| **Create case / become Lead** | ✅ | ✅ | ✅ | ❌ | ❌ | ❌ |
| **Edit case / assign team** | ✅ | 🔒 | ❌ | ❌ | ❌ | ❌ |
| **Intake & process evidence** | ✅ | 🔒 | 🔒 | ❌ | ❌ | ❌ |
| **Verify SHA-256 digest** | ✅ | 🔒 | 🔒 | 🔒 | 🔒 | 🔒 |
| **Explore timeline & NLP insights** | ✅ | 🔒 | 🔒 | 🔒 | 🔒 | 🔒 |
| **Submit review recommendation** | ✅ | ❌ | ❌ | 🔒 | ❌ | ❌ |
| **Final approve / reject / reopen** | ✅ | ❌ | ❌ | ❌ | 🔒 | ❌ |
| **View case audit trail** | ✅ | 🔒 | 🔒 | 🔒 | 🔒 | ❌ |
| **Generate & download reports** | ✅ | 🔒 | 🔒 | ❌ | 🔒 | ❌ |

<sub>✅ global privilege · ❌ denied · 🔒 allowed strictly inside an assigned case membership</sub>

<div align="center">
  <img src="./assets/divider.svg" alt="" width="100%">
</div>

## 🧬 NLP pipeline & temporal normalization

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

### Temporal precision taxonomy

| Precision | Meaning | Example |
|:--|:--|:--|
| `exact` | Full date **and** clock time resolved | `2024-10-15T14:30:00Z` |
| `approximate` | Fuzzy marker | *"around 9:00 AM"*, *"circa 2022"* |
| `partial` | Incomplete but anchored | *"October 2024"*, *"year 2023"* |
| `range` | Explicit lower and upper bounds | *"between 09:00 and 09:30"* |
| `unknown` | Present but undated | rendered at the end, labelled `UNDATED` |

> **Why this exists:** most date parsers silently default a missing year to the current year. In forensics that is fabrication. TraceLine classifies instead of guessing.

<div align="center">
  <img src="./assets/divider.svg" alt="" width="100%">
</div>

## 🗄️ Database schema

UUID primary keys (no sequential enumeration), explicit foreign keys with cascading policies, and indexes on every query filter.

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

<div align="center">
  <img src="./assets/divider.svg" alt="" width="100%">
</div>

## 🔐 Security model

| Control | Implementation |
|:--|:--|
| **Password hashing** | `Argon2id` (`m=65536, t=3, p=4`) with automatic rehash detection |
| **Sessions** | `secrets.token_hex(32)`, stored as SHA-256 hashes; `HttpOnly`, `SameSite=Lax`, optional `Secure` |
| **CSRF** | Session-bound token validated on state-changing requests |
| **CSP** | Nonce-based `script-src`, no `unsafe-inline` |
| **Uploads** | Magic-byte sniffing, size caps, UUID storage keys, original filenames never used as paths |
| **Rate limiting** | Tiered: per-IP auth, per-account auth with exponential backoff, public and authenticated buckets |
| **Auditing** | Append-only entries with actor, timestamp, and before/after diffs |
| **Containers** | Non-root users, secret-safe build contexts, demo services bound to `127.0.0.1` |
| **Errors** | Global handler returns opaque messages; internals never reach the client |
| **Exports** | CSV formula prefixes neutralised, XML-escaped PDF text |

<div align="center">
  <img src="./assets/divider.svg" alt="" width="100%">
</div>

## 🧰 Tech stack

#### Backend

- **FastAPI 0.162** — typed REST, OpenAPI at `/api/docs`
- **SQLAlchemy 2.1 + Alembic** — models and migrations
- **PostgreSQL 16+** — `psycopg` 3 driver
- **spaCy 3.8** — `en_core_web_sm` NER baseline
- **PyMuPDF · python-docx** — PDF and DOCX parsing
- **ReportLab** — PDF report generation
- **argon2-cffi** — password hashing
- **pytest · ruff · mypy · pip-audit** — quality gates

#### Frontend

- **Next.js 16.4** (App Router, Turbopack)
- **React 19** + **TypeScript 5.7**
- **Tailwind CSS 3.4** — glass materials, dark mode
- **Vitest + Testing Library** — component tests
- **ESLint 10** — flat config

#### Infrastructure

- **Docker Compose** — db + backend + frontend
- **GitHub Actions** — Postgres service, migrations, lint, types, tests, audit

<div align="center">
  <img src="./assets/divider.svg" alt="" width="100%">
</div>

## 🚀 Quickstart

### Prerequisites

| Requirement | Version |
|:--|:--|
| Python | 3.12+ *(tested on 3.14.6)* |
| Node.js | 20+ *(tested on 24.18.1)* |
| PostgreSQL | 16+ *(local, port 5432)* |

### 1 · Database

```bash
psql postgres -c "CREATE USER traceline WITH PASSWORD 'traceline';"
psql postgres -c "CREATE DATABASE traceline OWNER traceline;"
psql postgres -c "CREATE DATABASE traceline_test OWNER traceline;"
```

### 2 · Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate

pip install -e ".[dev]"
python -m spacy download en_core_web_sm

alembic upgrade head
python -m app.db.seed          # roles + admin from BOOTSTRAP_ADMIN_*

python -m pytest tests/ -v     # 106 tests
uvicorn app.main:app --port 8000 --reload
```

### 3 · Frontend

```bash
cd ../frontend
npm install
npm run test -- --run          # Vitest
npm run dev                    # http://localhost:3000
```

### 4 · One command

```bash
./dev.sh    # backend :8000 + frontend :3000 — Ctrl+C stops both
```

### 5 · Docker Compose

```bash
python3 -c 'import secrets; print("SECRET_KEY=" + secrets.token_hex(32))' > .env
docker compose up --build
```

> [!WARNING]
> The frontend proxies `/api/*` to `http://localhost:8000`. If the backend is down, every request returns a bare `500`. Start both together with `./dev.sh`.
>
> The Compose demo binds PostgreSQL, the API, and the web app to `127.0.0.1` only. Do not expose demo accounts to a public network.

<div align="center">
  <img src="./assets/divider.svg" alt="" width="100%">
</div>

## ⚙️ Environment variables

Copy `.env.example` to `.env`. The backend refuses unsafe production defaults.

| Variable | Default | Purpose |
|:--|:--|:--|
| `DATABASE_URL` | `postgresql+psycopg://traceline:traceline@localhost:5432/traceline` | Database connection |
| `SECRET_KEY` | — | **Required.** Random 32-byte hex |
| `ENVIRONMENT` | `development` | `development` / `production` / `testing` |
| `ALLOW_REGISTRATION` | `true` | Enables Reviewer/Viewer self-registration |
| `STORAGE_PATH` | `./storage` | Private evidence + export root |
| `MAX_UPLOAD_BYTES` | `20971520` | 20 MiB upload cap |
| `SESSION_MAX_AGE_SECONDS` | `86400` | Session lifetime |
| `COOKIE_SECURE` | `false` | Set `true` behind HTTPS |
| `CSRF_ENABLED` | `true` | Session-bound CSRF validation |
| `RATE_LIMIT_*` | see `.env.example` | Per-IP, per-account, public and user buckets |
| `JOB_*` | see `.env.example` | Durable worker lease, polling, retries |
| `SPACY_MODEL` | `en_core_web_sm` | NER model name |
| `BOOTSTRAP_ADMIN_EMAIL` / `BOOTSTRAP_ADMIN_PASSWORD` | — | First-run admin provisioning |
| `SEED_DEMO_ACCOUNTS` | `false` | Local demo users — **never** in production |

<div align="center">
  <img src="./assets/divider.svg" alt="" width="100%">
</div>

## 🔌 API reference

Base path: **`/api/v1`** · interactive docs at **`/api/docs`** · 60 endpoints total.

| Group | Endpoints |
|:--|:--|
| **Auth** | `POST /auth/login` · `POST /auth/register` · `POST /auth/logout` · `GET /auth/me` · `PUT /auth/avatar` · `POST /auth/change-password` |
| **Users** | `GET /users` · `POST /users` · `PATCH /users/{id}` · `PUT /users/{id}/roles` · `POST /users/{id}/reset-password` |
| **Cases** | `POST /cases` · `GET /cases` · `GET /cases/{id}` · `PATCH /cases/{id}` · `GET/PATCH/DELETE /cases/{id}/members` |
| **Evidence** | `POST /cases/{id}/evidence` · `GET /cases/{id}/evidence` · `POST /evidence/{id}/process` · `POST /evidence/{id}/verify-integrity` · `GET /evidence/{id}/text` · `GET /evidence/{id}/download` |
| **Timeline** | `GET /cases/{id}/events` · `POST /cases/{id}/events` · `GET /events/{id}` · `PATCH /events/{id}` · `GET /events/{id}/sources` · `GET /cases/{id}/histogram` |
| **Collaboration** | `POST /events/{id}/star` · `GET/POST /events/{id}/comments` · `GET/POST /notifications` · `POST /notifications/read-all` |
| **Review & approval** | `POST /events/{id}/review` · `POST /events/{id}/approval` |
| **Intelligence** | `POST /nlp/analyze` · `GET /cases/{id}/insights` · `GET /evidence/{id}/insights` · `GET /cases/{id}/entities` |
| **Search** | `GET /cases/{id}/search` · `POST /cases/{id}/qa` · `GET /cases/{id}/correlations` |
| **Reports** | `POST /cases/{id}/exports` · `GET /cases/{id}/exports` · `GET /exports/{id}/download` · `GET /cases/{id}/audit` |
| **Admin** | `GET /admin/stats` · user CRUD · `DELETE /evidence/{id}` |

<div align="center">
  <img src="./assets/divider.svg" alt="" width="100%">
</div>

## 📊 NLP evaluation

Measured on the synthetic forensic benchmark (`sample_data/synthetic/evaluation_dataset.json`).

| Pipeline component | Precision | Recall | F1 |
|:--|:---:|:---:|:---:|
| **Named Entity Recognition** | 93.10% | 96.43% | **94.74%** |
| **Temporal expression extraction** | 93.33% | 100.00% | **96.55%** |
| **Candidate event extraction** | 78.57% | 78.57% | **78.57%** |

- **Latency:** `33.20 ms` per document
- **Throughput:** ~`30.1 docs/second` (single thread, CPU)

> Eight synthetic, one-to-one annotated cases. These numbers demonstrate regression quality and pipeline sanity — they are **not** a legal or field-accuracy certification.

<div align="center">
  <img src="./assets/divider.svg" alt="" width="100%">
</div>

## 🎬 Demo walkthrough

> **Production:** the first admin comes from `BOOTSTRAP_ADMIN_EMAIL` / `BOOTSTRAP_ADMIN_PASSWORD` via `python -m app.db.seed`.
> The accounts below exist **only** when `SEED_DEMO_ACCOUNTS=true` and must never exist in a deployed environment.

| Role | Email | Password | Demonstrates |
|:--|:--|:--|:--|
| **Investigator** | `investigator@traceline.demo` | `Invest@12345` | Upload, NLP, timeline, export |
| **Reviewer** | `reviewer@traceline.demo` | `Review@12345` | Inspect quotes, accept/correct |
| **Approver** | `approver@traceline.demo` | `Approve@12345` | Final decision, request changes |
| **Administrator** | `admin@traceline.demo` | `Admin@12345` | User management, system health |
| **Viewer** | `viewer@traceline.demo` | `Viewer@12345` | Read-only; honest `403` on writes |

<details>
<summary><b>5-minute demo script</b></summary>

1. **Log in as Investigator** — use the role preset on the login screen.
2. **Create a case** — *"+ New Case Dossier"*, e.g. `CASE-9901 · Operation Aegis`.
3. **Upload evidence** — `sample_data/synthetic/investigation_report.txt` or `email_thread.eml`.
4. **Prove integrity** — click *"Verify SHA-256"*; the server re-hashes the stored file and compares digests.
5. **Run NLP** — watch segmentation, NER, and event extraction stream in.
6. **Explore the timeline** — UTC ordering, precision pills, and *"Inspect"* to open the Source Inspector with the exact quote and offsets.
7. **Review** — sign in as Reviewer, recommend accept / reject / correct.
8. **Approve** — sign in as Approver, give the final decision.
9. **NLP Insights** — summaries, topics, language, entity links, review signals.
10. **Export** — approved-only or full dossier as PDF / CSV / JSON.
11. **Audit** — show the append-only history of every step above.

</details>

<div align="center">
  <img src="./assets/divider.svg" alt="" width="100%">
</div>

## 📁 Project layout

```text
NLP/
├── assets/                    # Animated README artwork (SVG)
├── backend/
│   ├── app/
│   │   ├── api/v1/            # REST route handlers
│   │   ├── core/              # Config, database, security, rate limiting, middleware
│   │   ├── db/                # SQLAlchemy models & seeders
│   │   ├── modules/
│   │   │   ├── auth/          # Service, dependencies, session resolution
│   │   │   ├── evidence/      # Intake, private storage, SHA-256, durable worker
│   │   │   ├── ingestion/     # Adapters: PDF, TXT, EML, CSV, DOCX
│   │   │   ├── nlp/           # Preprocessing, NER, temporal, events, evaluation
│   │   │   ├── analysis/      # Insights, summaries, correlations
│   │   │   ├── timeline/      # Chronology, duplicate & conflict detection
│   │   │   ├── review/        # Accept / reject / correct + approval
│   │   │   ├── notifications/ # Case-scoped feed
│   │   │   ├── audit/         # Append-only logger
│   │   │   ├── reports/       # PDF, CSV, JSON generation
│   │   │   └── search/        # Grounded search & Q&A
│   │   ├── schemas/           # Pydantic contracts
│   │   └── main.py            # FastAPI entrypoint
│   ├── migrations/            # Alembic revisions
│   ├── tests/                 # 106 unit & integration tests
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── app/               # App Router: login, dashboard, case workspace
│   │   ├── components/        # Timeline, modals, audit, insights
│   │   ├── context/           # Auth session provider
│   │   ├── lib/               # Typed API client, i18n
│   │   └── types/             # TypeScript interfaces
│   ├── tests/                 # Vitest component tests
│   └── package.json
├── sample_data/synthetic/     # Multi-format synthetic evidence
├── docker-compose.yml
├── dev.sh                     # One-command local startup
└── LICENSE
```

<div align="center">
  <img src="./assets/divider.svg" alt="" width="100%">
</div>

## 💬 Design Q&A

<details>
<summary><b>Why a modular monolith instead of microservices?</b></summary>

For an evidence-analysis application at this stage, a modular monolith gives strong transactional consistency, one deployable, and far less operational overhead — without distributed latency. The domain modules (auth, evidence, nlp, timeline, review, audit) have explicit interfaces and can be split out later if ingestion throughput demands distributed queues.

</details>

<details>
<summary><b>Why store session tokens as SHA-256 hashes instead of JWTs?</b></summary>

JWTs in `localStorage` are XSS-exfiltratable, and stateless tokens cannot be revoked the moment an account is compromised or deactivated. TraceLine keeps server-side sessions in PostgreSQL with cryptographically random tokens delivered over `HttpOnly`, `SameSite=Lax` cookies — and stores only the SHA-256 hash, so a read-only database compromise does not hand over live sessions.

</details>

<details>
<summary><b>How do you prevent temporal hallucinations?</b></summary>

Standard parsers default a missing year to the current year, so *"March 14 at 10:00"* silently becomes 2026. TraceLine classifies precision explicitly (`exact`, `approximate`, `partial`, `range`, `unknown`). If the document only says *"October 2024"* or *"at 14:00"*, the record stays partial or unresolved — the ambiguity is preserved instead of manufactured.

</details>

<details>
<summary><b>What are the forensic limitations?</b></summary>

TraceLine is an investigative decision-support prototype. A matching SHA-256 proves the stored file is unchanged since upload; it does not prove the document was untouched before upload. Extracted events are candidate propositions that require human reviewer and approver sign-off before any legal use.

</details>

<div align="center">
  <img src="./assets/divider.svg" alt="" width="100%">
</div>

## ⚠️ Limitations & ethical use

- **Decision support, not evidence.** TraceLine organises information for human investigators. It does not authenticate origin, establish intent, or declare guilt.
- **Synthetic demo data.** Everything under `sample_data/` is generated. No real case material is bundled.
- **English-first NLP.** `en_core_web_sm` is the default baseline; other languages are detected and reported but not fully parsed.
- **Single-node storage.** Evidence lives on local disk under `STORAGE_PATH`; swap for object storage with object-lock before real deployment.
- **Not hardened for the public internet.** Run it behind authentication-aware infrastructure, with `COOKIE_SECURE=true`, real `SECRET_KEY`s, and demo seeding disabled.

<div align="center">
  <img src="./assets/divider.svg" alt="" width="100%">
</div>

## 📄 License

Released under the **[MIT License](./LICENSE)** — Copyright © 2026 [iompatel](https://github.com/iompatel).

You may use, modify, and redistribute this software, including commercially, provided the copyright notice and permission notice are retained.

**Third-party components** keep their own licenses: FastAPI (MIT), SQLAlchemy (MIT), PostgreSQL (PostgreSQL License), spaCy (MIT), PyMuPDF (AGPL-3.0), ReportLab (BSD), Next.js (MIT), React (MIT), Tailwind CSS (MIT). PyMuPDF's AGPL terms apply to distribution of a network service built on it — review them before any commercial deployment.

**Synthetic sample data** in `sample_data/` is generated for demonstration and carries the same MIT terms.

<br>

<div align="center">
  <img src="./assets/divider.svg" alt="" width="100%">
  <br>
  <sub><b>TraceLine</b> — built as a college engineering project, engineered like production software.</sub>
  <br>
  <sub>NLP · Digital Forensics · FastAPI · Next.js · PostgreSQL</sub>
</div>
