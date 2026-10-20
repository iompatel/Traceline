# TraceLine — Architecture Document

> **NLP-Powered Digital Evidence Timeline Generator**
> College Research Project — Architecture Overview

---

## 1. Project Overview

**TraceLine** is an NLP-powered digital evidence timeline generator designed to automate the construction of chronological event timelines from unstructured digital evidence. Investigators upload evidence files (documents, chat logs, emails, PDFs), and the system uses natural language processing to extract entities, temporal expressions, and events — then assembles them into a reviewable, exportable timeline.

### Core Objectives

| Objective | Description |
|---|---|
| **Automated Extraction** | Use NLP to extract events, entities, and temporal data from digital evidence |
| **Timeline Construction** | Automatically build chronological timelines from extracted data |
| **Human Review** | Enable investigators and reviewers to verify, accept, reject, or correct extracted events |
| **Audit Trail** | Maintain a complete audit log of all actions for accountability |
| **Evidence Integrity** | Preserve original evidence with SHA-256 hashing and immutable storage |
| **Role-Based Access** | Enforce least-privilege access using RBAC and case-based membership |

---

## 2. Architecture Style

TraceLine follows a **modular monolith** architecture. All modules are deployed within a single backend process but are logically separated by domain boundaries. This approach provides the simplicity of a monolith while maintaining clean separation of concerns.

```
┌─────────────────────────────────────────────────────┐
│                   CLIENT (Browser)                  │
│                Next.js 15 Frontend                  │
│        React 19 · TailwindCSS · shadcn/ui           │
└────────────────────────┬────────────────────────────┘
                         │  HTTPS / REST
                         ▼
┌─────────────────────────────────────────────────────┐
│                  API GATEWAY LAYER                  │
│               FastAPI (Python 3.14)                 │
│          Versioned REST API  /api/v1/*              │
├─────────────────────────────────────────────────────┤
│                   MODULE LAYER                      │
│  ┌──────┐ ┌───────┐ ┌───────┐ ┌──────────┐         │
│  │ Auth │ │ Users │ │ Cases │ │ Evidence │         │
│  └──────┘ └───────┘ └───────┘ └──────────┘         │
│  ┌───────────┐ ┌─────┐ ┌────────┐ ┌────────┐       │
│  │ Ingestion │ │ NLP │ │ Review │ │ Audit  │       │
│  └───────────┘ └─────┘ └────────┘ └────────┘       │
│  ┌──────────┐ ┌────────┐ ┌──────────┐ ┌────────┐   │
│  │ Timeline │ │ Search │ │ Analysis │ │Reports │   │
│  └──────────┘ └────────┘ └──────────┘ └────────┘   │
├─────────────────────────────────────────────────────┤
│                  DATA ACCESS LAYER                  │
│           SQLAlchemy ORM + Alembic Migrations       │
└────────────────────────┬────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────┐
│              PostgreSQL 18 (Homebrew)               │
│            Local Development Instance               │
└─────────────────────────────────────────────────────┘
```

---

## 3. Module Breakdown

### 3.1 Core Modules

| Module | Responsibility |
|---|---|
| **auth** | Session-based authentication, login/logout, Argon2id password hashing, CSRF protection |
| **users** | User registration, profile management, role assignment |
| **cases** | Case CRUD, case status lifecycle (open → closed → archived), member management |
| **evidence** | Evidence file upload, storage, integrity verification (SHA-256), metadata management |

### 3.2 Processing Modules

| Module | Responsibility |
|---|---|
| **ingestion** | File type detection, text extraction (PDF, DOCX, plain text, chat exports), processing job management |
| **nlp** | Orchestrates the full NLP pipeline (see §3.3) |
| **timeline** | Constructs ordered event timelines from extracted events, supports filtering and querying |

### 3.3 NLP Pipeline Sub-Modules

The `nlp` module is internally composed of four sequential stages:

| Sub-Module | Responsibility |
|---|---|
| **nlp.preprocessing** | Text cleaning, normalization, sentence segmentation, tokenization |
| **nlp.entities** | Named Entity Recognition (NER) — identifies people, organizations, locations, etc. |
| **nlp.temporal** | Temporal expression extraction and normalization (dates, times, relative references) |
| **nlp.events** | Event detection and extraction — identifies what happened, who was involved, and when |

### 3.4 Review & Output Modules

| Module | Responsibility |
|---|---|
| **review** | Human review workflow — accept, reject, correct extracted events |
| **audit** | Immutable audit logging of all state-changing actions |
| **reports** | Timeline export in multiple formats (PDF, CSV, JSON) |
| **search** | Full-text and filtered search across cases, evidence, events, and entities |
| **analysis** | Analytical views — entity co-occurrence, activity frequency, gap detection |

---

## 4. Data Flow

The following diagram illustrates the end-to-end data flow from evidence upload through timeline export:

```mermaid
flowchart TD
    A["👤 User Upload"] --> B["📁 Evidence Intake"]
    B --> C["🔒 Integrity Check\n(SHA-256 Hash)"]
    C --> D["📄 Document Ingestion\n(Text Extraction)"]
    D --> E["🧹 Preprocessing\n(Clean + Segment)"]
    
    subgraph NLP["🧠 NLP Pipeline"]
        direction TB
        E --> F["🏷️ Named Entity\nRecognition (NER)"]
        F --> G["⏰ Temporal\nExpression Extraction"]
        G --> H["📌 Event\nExtraction"]
    end
    
    H --> I["🔗 Entity-Event\nLinking"]
    I --> J["📊 Timeline Builder\n(Chronological Ordering)"]
    J --> K["👁️ Human Review\n(Accept / Reject / Correct)"]
    K --> L["📤 Export\n(PDF / CSV / JSON)"]
    
    C --> M["💾 Secure File\nStorage"]
    K --> N["📝 Audit Log"]
    B --> N
    
    style NLP fill:#f0f4ff,stroke:#4a6fa5,stroke-width:2px
```

### 4.1 Processing Stages Detail

| Stage | Input | Output | Key Operations |
|---|---|---|---|
| **Evidence Intake** | Raw file upload | `evidence_files` record | Validate file type/size, compute SHA-256, store file, create DB record |
| **Document Ingestion** | Stored file | `evidence_extractions` record | Extract text from PDF/DOCX/TXT/chat, store raw text |
| **Preprocessing** | Raw extracted text | Cleaned, segmented text | Normalize whitespace, strip artifacts, segment into sentences |
| **NER** | Segmented text | `entities` records | Identify PERSON, ORG, LOCATION, DATE entities using spaCy |
| **Temporal Extraction** | Segmented text + entities | `event_times` records | Parse temporal expressions, normalize to timestamps |
| **Event Extraction** | Text + entities + times | `events` records | Identify events, link to entities and times, record source provenance |
| **Timeline Builder** | Events + times | Ordered timeline | Sort by normalized timestamps, resolve conflicts, build display model |
| **Human Review** | Timeline events | Reviewed events | Accept, reject, or correct events; update `review_status` |
| **Export** | Reviewed timeline | PDF / CSV / JSON | Generate formatted report, store in `report_exports` |

---

## 5. API Architecture

### 5.1 API Design Principles

- **Versioned REST**: All endpoints under `/api/v1/` prefix
- **JSON Request/Response**: `application/json` content type (except file uploads using `multipart/form-data`)
- **Session-Based Auth**: HttpOnly secure cookies — no Bearer tokens
- **Consistent Error Format**: Standardized error response schema across all endpoints
- **Pagination**: Cursor-based or offset/limit pagination for list endpoints

### 5.2 API Route Groups

| Prefix | Module | Description |
|---|---|---|
| `/api/v1/auth` | auth | Login, logout, session management |
| `/api/v1/users` | users | User CRUD, role assignment |
| `/api/v1/cases` | cases | Case CRUD, membership management |
| `/api/v1/cases/{id}/evidence` | evidence | Evidence upload, listing, download |
| `/api/v1/cases/{id}/events` | events | Event listing, review actions |
| `/api/v1/cases/{id}/timeline` | timeline | Timeline view, filtering, export |
| `/api/v1/cases/{id}/audit` | audit | Case-level audit log |
| `/api/v1/cases/{id}/reports` | reports | Report generation and download |
| `/api/v1/admin/audit` | audit | System-wide audit log (admin only) |
| `/api/v1/admin/system` | system | Health checks, processing jobs, config |

### 5.3 Request/Response Pattern

```
Request:
  POST /api/v1/cases
  Cookie: session=<session_token>
  X-CSRF-Token: <csrf_token>
  Content-Type: application/json
  
  { "title": "...", "description": "..." }

Response:
  201 Created
  Content-Type: application/json
  
  {
    "id": "uuid",
    "title": "...",
    "case_number": "TL-2026-0001",
    "status": "open",
    "created_at": "2026-01-15T10:30:00Z"
  }

Error Response:
  403 Forbidden
  Content-Type: application/json
  
  {
    "detail": "You do not have permission to create cases",
    "error_code": "FORBIDDEN"
  }
```

---

## 6. Security Architecture

### 6.1 Authentication Flow

```mermaid
sequenceDiagram
    participant U as User (Browser)
    participant F as Next.js Frontend
    participant B as FastAPI Backend
    participant D as PostgreSQL

    U->>F: Enter credentials
    F->>B: POST /api/v1/auth/login
    B->>D: Verify credentials (Argon2id)
    D-->>B: User record
    B->>D: Create session record
    B-->>F: Set-Cookie: session=<token> (HttpOnly, Secure, SameSite)
    F-->>U: Redirect to dashboard
    
    Note over U,D: Subsequent requests include session cookie automatically
    
    U->>F: Navigate to /cases
    F->>B: GET /api/v1/cases (Cookie: session=<token>)
    B->>D: Validate session + check RBAC + check membership
    D-->>B: Authorized data
    B-->>F: 200 OK + case list
    F-->>U: Render cases
```

### 6.2 Authorization Model

| Layer | Mechanism | Description |
|---|---|---|
| **Authentication** | Session cookies | Validates that the user is who they claim to be |
| **Role-Based Access (RBAC)** | `user_roles` table | Determines what *type* of actions a user can perform |
| **Case Membership** | `case_memberships` table | Determines *which cases* a user can access |
| **Resource Ownership** | `created_by` / `uploaded_by` fields | Additional ownership checks where applicable |

> **Principle**: The **backend is the security boundary**. Frontend checks are for UX only — all authorization is enforced server-side in FastAPI middleware and dependencies.

### 6.3 Evidence Integrity

- **SHA-256 hashing** on upload — stored in `evidence_files.sha256`
- **Immutable storage** — original files are never modified after upload
- **Integrity verification** endpoint to re-hash and compare
- **Isolated storage** — each case's evidence is stored in a separate directory

---

## 7. Technology Stack

### 7.1 Backend

| Technology | Version | Purpose |
|---|---|---|
| Python | 3.14 | Runtime |
| FastAPI | Latest | Web framework, REST API |
| SQLAlchemy | 2.x | ORM, database access |
| Alembic | Latest | Database migrations |
| Pydantic | 2.x | Request/response validation |
| spaCy | 3.x | NLP pipeline (NER, tokenization) |
| argon2-cffi | Latest | Password hashing (Argon2id) |
| python-multipart | Latest | File upload handling |
| uvicorn | Latest | ASGI server |

### 7.2 Frontend

| Technology | Version | Purpose |
|---|---|---|
| Node.js | 24 | Runtime |
| Next.js | 15 | React framework (App Router) |
| React | 19 | UI library |
| TailwindCSS | 4.x | Utility-first CSS |
| shadcn/ui | Latest | Component library |
| TypeScript | 5.x | Type safety |

### 7.3 Database & Infrastructure

| Technology | Version | Purpose |
|---|---|---|
| PostgreSQL | 18 | Primary database |
| Homebrew | Latest | Package manager (macOS) |

> **Note**: No Docker. PostgreSQL runs locally via Homebrew for development simplicity.

### 7.4 Development Tools

| Tool | Purpose |
|---|---|
| pytest | Backend testing |
| Ruff | Python linting and formatting |
| ESLint + Prettier | Frontend linting and formatting |
| Git | Version control |

---

## 8. Environment & Deployment

### 8.1 Development Environment

- **OS**: macOS
- **Python**: 3.14 (via `pyenv` or system install)
- **Node.js**: 24 (via `nvm` or system install)
- **PostgreSQL**: 18 (via Homebrew — `brew install postgresql@18`)
- **No Docker**: All services run locally for simplicity

### 8.2 Project Structure

```
traceline/
├── backend/                  # FastAPI application
│   ├── app/
│   │   ├── main.py           # FastAPI app entry point
│   │   ├── core/             # Config, security, database
│   │   ├── models/           # SQLAlchemy ORM models
│   │   ├── schemas/          # Pydantic request/response schemas
│   │   ├── api/
│   │   │   └── v1/           # Versioned API routes
│   │   ├── services/         # Business logic
│   │   ├── nlp/              # NLP pipeline modules
│   │   │   ├── preprocessing.py
│   │   │   ├── entities.py
│   │   │   ├── temporal.py
│   │   │   └── events.py
│   │   └── utils/            # Shared utilities
│   ├── migrations/           # Alembic migrations
│   ├── tests/                # pytest test suite
│   └── requirements.txt
├── frontend/                 # Next.js application
│   ├── src/
│   │   ├── app/              # App Router pages
│   │   ├── components/       # React components
│   │   ├── lib/              # Utilities, API client
│   │   └── types/            # TypeScript types
│   ├── package.json
│   └── tsconfig.json
├── docs/                     # Project documentation
├── storage/                  # Local evidence file storage
├── .env.example              # Environment variable template
└── .gitignore
```

### 8.3 Environment Variables

| Variable | Description | Example |
|---|---|---|
| `DATABASE_URL` | PostgreSQL connection string | `postgresql://user:pass@localhost:5432/traceline` |
| `SECRET_KEY` | Session signing key | Random 64-char hex string |
| `CORS_ORIGINS` | Allowed frontend origins | `http://localhost:3000` |
| `STORAGE_PATH` | Evidence file storage directory | `./storage` |
| `MAX_UPLOAD_SIZE_MB` | Maximum file upload size | `50` |
| `SESSION_LIFETIME_HOURS` | Session expiry duration | `24` |

---

## 9. Key Design Decisions

| Decision | Rationale |
|---|---|
| **Modular monolith over microservices** | Simpler to develop, test, and deploy for a college project; avoids distributed systems complexity |
| **Session-based auth over JWT** | Sessions can be revoked server-side; simpler security model; HttpOnly cookies prevent XSS token theft |
| **PostgreSQL over NoSQL** | Strong relational model for evidence chains; JSONB for flexible metadata; ACID guarantees |
| **spaCy over LLM-based NLP** | Deterministic, reproducible results; runs locally without API costs; well-suited for NER and temporal extraction |
| **No Docker** | Reduces complexity for local development; Homebrew PostgreSQL is sufficient |
| **Server-side rendering (Next.js)** | Better initial load performance; SEO not critical but SSR simplifies auth state management |
