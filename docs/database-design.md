# TraceLine — Database Design

> Complete database schema, relationships, constraints, and indexing strategy.

---

## 1. Overview

TraceLine uses **PostgreSQL 18** as its sole data store. The schema is designed around the following principles:

- **UUIDs** as primary keys for all major entities (collision-free, non-sequential)
- **Immutable audit trail** — audit log records are append-only
- **Referential integrity** — foreign keys enforce all relationships
- **JSONB** for flexible metadata where the schema is not fixed
- **ENUM types** for constrained status fields
- **Timestamptz** for all temporal data (timezone-aware)

---

## 2. Entity-Relationship Diagram

```mermaid
erDiagram
    users {
        UUID id PK
        VARCHAR full_name
        VARCHAR email UK
        VARCHAR password_hash
        BOOLEAN is_active
        TIMESTAMPTZ created_at
        TIMESTAMPTZ updated_at
    }

    roles {
        INT id PK
        VARCHAR name UK
        VARCHAR description
    }

    user_roles {
        UUID user_id FK
        INT role_id FK
    }

    sessions {
        UUID id PK
        UUID user_id FK
        VARCHAR token_hash
        INET ip_address
        TEXT user_agent
        TIMESTAMPTZ expires_at
        TIMESTAMPTZ created_at
    }

    cases {
        UUID id PK
        VARCHAR title
        VARCHAR case_number UK
        TEXT description
        VARCHAR status
        UUID created_by FK
        TIMESTAMPTZ created_at
        TIMESTAMPTZ updated_at
    }

    case_memberships {
        UUID id PK
        UUID case_id FK
        UUID user_id FK
        VARCHAR membership_role
        UUID granted_by FK
        TIMESTAMPTZ created_at
    }

    evidence_files {
        UUID id PK
        UUID case_id FK
        VARCHAR original_name
        VARCHAR storage_key UK
        VARCHAR sha256
        VARCHAR media_type
        BIGINT size_bytes
        VARCHAR ingestion_status
        UUID uploaded_by FK
        TIMESTAMPTZ uploaded_at
    }

    evidence_extractions {
        UUID id PK
        UUID evidence_id FK
        VARCHAR extraction_version
        VARCHAR processor_version
        TEXT raw_text
        VARCHAR artifact_reference
        VARCHAR extraction_status
        JSONB warnings
        TIMESTAMPTZ created_at
    }

    entities {
        UUID id PK
        UUID case_id FK
        VARCHAR entity_type
        VARCHAR canonical_label
        JSONB metadata
        TIMESTAMPTZ created_at
    }

    events {
        UUID id PK
        UUID case_id FK
        VARCHAR event_type
        TEXT description
        VARCHAR review_status
        VARCHAR extraction_method
        VARCHAR extraction_version
        TIMESTAMPTZ created_at
        TIMESTAMPTZ updated_at
    }

    event_times {
        UUID id PK
        UUID event_id FK
        VARCHAR original_time_expression
        TIMESTAMPTZ normalized_start
        TIMESTAMPTZ normalized_end
        VARCHAR timezone
        VARCHAR precision
        VARCHAR normalization_status
    }

    event_sources {
        UUID id PK
        UUID event_id FK
        UUID evidence_id FK
        INT page_number
        VARCHAR message_identifier
        INT start_offset
        INT end_offset
        TEXT source_quote
    }

    event_entities {
        UUID event_id FK
        UUID entity_id FK
        VARCHAR relationship
    }

    audit_logs {
        UUID id PK
        UUID actor_id FK
        UUID case_id FK
        VARCHAR action
        VARCHAR resource_type
        UUID resource_id
        JSONB before_json
        JSONB after_json
        INET ip_address
        TIMESTAMPTZ created_at
    }

    report_exports {
        UUID id PK
        UUID case_id FK
        UUID generated_by FK
        VARCHAR format
        VARCHAR storage_key
        VARCHAR report_hash
        JSONB parameters
        TIMESTAMPTZ generated_at
    }

    processing_jobs {
        UUID id PK
        UUID evidence_id FK
        VARCHAR job_type
        VARCHAR status
        TIMESTAMPTZ started_at
        TIMESTAMPTZ completed_at
        TEXT error_message
        TIMESTAMPTZ created_at
    }

    %% Relationships
    users ||--o{ user_roles : "has"
    roles ||--o{ user_roles : "assigned to"
    users ||--o{ sessions : "has"
    users ||--o{ cases : "creates"
    users ||--o{ case_memberships : "member of"
    users ||--o{ case_memberships : "grants"
    cases ||--o{ case_memberships : "has members"
    cases ||--o{ evidence_files : "contains"
    users ||--o{ evidence_files : "uploads"
    evidence_files ||--o{ evidence_extractions : "produces"
    evidence_files ||--o{ processing_jobs : "processed by"
    cases ||--o{ entities : "contains"
    cases ||--o{ events : "contains"
    events ||--o{ event_times : "has"
    events ||--o{ event_sources : "sourced from"
    evidence_files ||--o{ event_sources : "referenced by"
    events ||--o{ event_entities : "involves"
    entities ||--o{ event_entities : "participates in"
    users ||--o{ audit_logs : "performed by"
    cases ||--o{ audit_logs : "logged for"
    cases ||--o{ report_exports : "generates"
    users ||--o{ report_exports : "generated by"
```

---

## 3. Table Definitions

### 3.1 `users`

Stores all user accounts.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `UUID` | `PRIMARY KEY, DEFAULT gen_random_uuid()` | Unique user identifier |
| `full_name` | `VARCHAR(255)` | `NOT NULL` | User's display name |
| `email` | `VARCHAR(255)` | `NOT NULL, UNIQUE` | Login email address |
| `password_hash` | `VARCHAR(255)` | `NOT NULL` | Argon2id password hash |
| `is_active` | `BOOLEAN` | `NOT NULL, DEFAULT TRUE` | Soft-delete / deactivation flag |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT NOW()` | Account creation timestamp |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT NOW()` | Last modification timestamp |

**Indexes:**
- `idx_users_email` — UNIQUE index on `email`
- `idx_users_is_active` — Partial index on `is_active = TRUE`

---

### 3.2 `roles`

Static lookup table for the four system roles.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `INT` | `PRIMARY KEY` | Role identifier |
| `name` | `VARCHAR(50)` | `NOT NULL, UNIQUE` | Role name |
| `description` | `VARCHAR(255)` | | Human-readable description |

**Seed Data:**

| id | name | description |
|---|---|---|
| 1 | `admin` | Full system access, user management |
| 2 | `investigator` | Create cases, upload evidence, manage events |
| 3 | `reviewer` | Review and validate extracted events |
| 4 | `viewer` | Read-only access to assigned cases |

---

### 3.3 `user_roles`

Junction table mapping users to roles (many-to-many).

| Column | Type | Constraints | Description |
|---|---|---|---|
| `user_id` | `UUID` | `FK → users.id, NOT NULL` | User reference |
| `role_id` | `INT` | `FK → roles.id, NOT NULL` | Role reference |

**Constraints:**
- `PRIMARY KEY (user_id, role_id)` — composite primary key
- A user may hold multiple roles simultaneously

---

### 3.4 `sessions`

Tracks active user sessions for authentication.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `UUID` | `PRIMARY KEY, DEFAULT gen_random_uuid()` | Session identifier |
| `user_id` | `UUID` | `FK → users.id, NOT NULL` | Owning user |
| `token_hash` | `VARCHAR(255)` | `NOT NULL` | SHA-256 hash of the session token |
| `ip_address` | `INET` | | Client IP at session creation |
| `user_agent` | `TEXT` | | Client User-Agent string |
| `expires_at` | `TIMESTAMPTZ` | `NOT NULL` | Session expiry time |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT NOW()` | Session creation time |

**Indexes:**
- `idx_sessions_token_hash` — Index on `token_hash` for fast session lookup
- `idx_sessions_user_id` — Index on `user_id` for listing user sessions
- `idx_sessions_expires_at` — Index on `expires_at` for cleanup of expired sessions

---

### 3.5 `cases`

Core case entity — all evidence, events, and timelines belong to a case.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `UUID` | `PRIMARY KEY, DEFAULT gen_random_uuid()` | Case identifier |
| `title` | `VARCHAR(255)` | `NOT NULL` | Case title |
| `case_number` | `VARCHAR(50)` | `NOT NULL, UNIQUE` | Auto-generated case number (e.g., `TL-2026-0001`) |
| `description` | `TEXT` | | Detailed case description |
| `status` | `VARCHAR(20)` | `NOT NULL, DEFAULT 'open', CHECK (status IN ('open', 'closed', 'archived'))` | Case lifecycle status |
| `created_by` | `UUID` | `FK → users.id, NOT NULL` | User who created the case |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT NOW()` | Case creation timestamp |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT NOW()` | Last modification timestamp |

**Indexes:**
- `idx_cases_case_number` — UNIQUE index on `case_number`
- `idx_cases_status` — Index on `status` for filtering
- `idx_cases_created_by` — Index on `created_by` for "my cases" queries

---

### 3.6 `case_memberships`

Controls which users have access to which cases and their role within the case.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `UUID` | `PRIMARY KEY, DEFAULT gen_random_uuid()` | Membership identifier |
| `case_id` | `UUID` | `FK → cases.id, NOT NULL` | Case reference |
| `user_id` | `UUID` | `FK → users.id, NOT NULL` | User reference |
| `membership_role` | `VARCHAR(50)` | `NOT NULL` | Role within this case (e.g., `lead`, `member`, `viewer`) |
| `granted_by` | `UUID` | `FK → users.id, NOT NULL` | User who granted membership |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT NOW()` | When membership was granted |

**Constraints:**
- `UNIQUE (case_id, user_id)` — a user can only have one membership per case

**Indexes:**
- `idx_case_memberships_user_id` — Index on `user_id` for "my cases" lookups
- `idx_case_memberships_case_id` — Index on `case_id` for listing case members

---

### 3.7 `evidence_files`

Metadata for uploaded evidence files. The actual files are stored on the filesystem.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `UUID` | `PRIMARY KEY, DEFAULT gen_random_uuid()` | Evidence file identifier |
| `case_id` | `UUID` | `FK → cases.id, NOT NULL` | Owning case |
| `original_name` | `VARCHAR(255)` | `NOT NULL` | Original uploaded filename |
| `storage_key` | `VARCHAR(500)` | `NOT NULL, UNIQUE` | Path/key to the stored file |
| `sha256` | `VARCHAR(64)` | `NOT NULL` | SHA-256 hash of the original file |
| `media_type` | `VARCHAR(100)` | `NOT NULL` | MIME type (e.g., `application/pdf`) |
| `size_bytes` | `BIGINT` | `NOT NULL` | File size in bytes |
| `ingestion_status` | `VARCHAR(20)` | `NOT NULL, DEFAULT 'pending', CHECK (ingestion_status IN ('pending', 'processing', 'completed', 'failed'))` | Processing pipeline status |
| `uploaded_by` | `UUID` | `FK → users.id, NOT NULL` | User who uploaded the file |
| `uploaded_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT NOW()` | Upload timestamp |

**Indexes:**
- `idx_evidence_files_case_id` — Index on `case_id` for listing case evidence
- `idx_evidence_files_sha256` — Index on `sha256` for integrity checks and deduplication
- `idx_evidence_files_ingestion_status` — Index on `ingestion_status` for processing queue queries

---

### 3.8 `evidence_extractions`

Stores extracted text content from evidence files. One evidence file may produce multiple extractions (e.g., re-processing with a newer version).

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `UUID` | `PRIMARY KEY, DEFAULT gen_random_uuid()` | Extraction identifier |
| `evidence_id` | `UUID` | `FK → evidence_files.id, NOT NULL` | Source evidence file |
| `extraction_version` | `VARCHAR(50)` | `NOT NULL` | Schema/format version of the extraction |
| `processor_version` | `VARCHAR(50)` | `NOT NULL` | Version of the processor that ran |
| `raw_text` | `TEXT` | | Full extracted text content |
| `artifact_reference` | `VARCHAR(500)` | | Reference to additional extraction artifacts |
| `extraction_status` | `VARCHAR(20)` | `NOT NULL` | Status of the extraction (success, partial, failed) |
| `warnings` | `JSONB` | | Array of warnings generated during extraction |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT NOW()` | Extraction timestamp |

**Indexes:**
- `idx_evidence_extractions_evidence_id` — Index on `evidence_id`

---

### 3.9 `entities`

Named entities extracted by the NER module. Entities are scoped to a case.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `UUID` | `PRIMARY KEY, DEFAULT gen_random_uuid()` | Entity identifier |
| `case_id` | `UUID` | `FK → cases.id, NOT NULL` | Owning case |
| `entity_type` | `VARCHAR(50)` | `NOT NULL` | Entity type (PERSON, ORG, LOCATION, DATE, etc.) |
| `canonical_label` | `VARCHAR(255)` | `NOT NULL` | Canonical / normalized name |
| `metadata` | `JSONB` | | Additional entity metadata (aliases, confidence, etc.) |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT NOW()` | Creation timestamp |

**Indexes:**
- `idx_entities_case_id` — Index on `case_id`
- `idx_entities_entity_type` — Index on `entity_type` for filtered queries
- `idx_entities_canonical_label` — Index on `canonical_label` for search

---

### 3.10 `events`

Core extracted events — the building blocks of timelines.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `UUID` | `PRIMARY KEY, DEFAULT gen_random_uuid()` | Event identifier |
| `case_id` | `UUID` | `FK → cases.id, NOT NULL` | Owning case |
| `event_type` | `VARCHAR(50)` | `NOT NULL` | Event type (communication, meeting, transaction, etc.) |
| `description` | `TEXT` | `NOT NULL` | Human-readable event description |
| `review_status` | `VARCHAR(20)` | `NOT NULL, DEFAULT 'pending', CHECK (review_status IN ('pending', 'accepted', 'rejected', 'corrected'))` | Review workflow status |
| `extraction_method` | `VARCHAR(50)` | | How the event was extracted (spacy, rule-based, manual) |
| `extraction_version` | `VARCHAR(50)` | | Version of the extraction pipeline |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT NOW()` | Event creation timestamp |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT NOW()` | Last modification timestamp |

**Indexes:**
- `idx_events_case_id` — Index on `case_id`
- `idx_events_review_status` — Index on `review_status` for review queue
- `idx_events_event_type` — Index on `event_type` for filtering

---

### 3.11 `event_times`

Temporal information associated with events. An event may have multiple time expressions (e.g., "from Monday to Wednesday").

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `UUID` | `PRIMARY KEY, DEFAULT gen_random_uuid()` | Time record identifier |
| `event_id` | `UUID` | `FK → events.id, NOT NULL` | Owning event |
| `original_time_expression` | `VARCHAR(500)` | `NOT NULL` | Original text expression (e.g., "last Tuesday at 3pm") |
| `normalized_start` | `TIMESTAMPTZ` | | Normalized start timestamp |
| `normalized_end` | `TIMESTAMPTZ` | | Normalized end timestamp (same as start for point-in-time events) |
| `timezone` | `VARCHAR(50)` | | Detected or assumed timezone |
| `precision` | `VARCHAR(20)` | `CHECK (precision IN ('exact', 'approximate', 'partial', 'range', 'unknown'))` | Confidence in the normalization |
| `normalization_status` | `VARCHAR(20)` | `NOT NULL` | Success, partial, or failed |

**Indexes:**
- `idx_event_times_event_id` — Index on `event_id`
- `idx_event_times_normalized_start` — Index on `normalized_start` for chronological ordering
- `idx_event_times_normalized_end` — Index on `normalized_end`

---

### 3.12 `event_sources`

Provenance records linking events back to their source evidence and specific locations within the source.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `UUID` | `PRIMARY KEY, DEFAULT gen_random_uuid()` | Source record identifier |
| `event_id` | `UUID` | `FK → events.id, NOT NULL` | Linked event |
| `evidence_id` | `UUID` | `FK → evidence_files.id, NOT NULL` | Source evidence file |
| `page_number` | `INT` | | Page number (for PDFs) |
| `message_identifier` | `VARCHAR(255)` | | Message ID (for chat/email) |
| `start_offset` | `INT` | | Character start offset in extracted text |
| `end_offset` | `INT` | | Character end offset in extracted text |
| `source_quote` | `TEXT` | | Exact quote from the source |

**Indexes:**
- `idx_event_sources_event_id` — Index on `event_id`
- `idx_event_sources_evidence_id` — Index on `evidence_id`

---

### 3.13 `event_entities`

Junction table linking events to the entities involved.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `event_id` | `UUID` | `FK → events.id, NOT NULL` | Event reference |
| `entity_id` | `UUID` | `FK → entities.id, NOT NULL` | Entity reference |
| `relationship` | `VARCHAR(50)` | | Nature of involvement (sender, recipient, subject, location, etc.) |

**Constraints:**
- `PRIMARY KEY (event_id, entity_id)` — composite primary key

---

### 3.14 `audit_logs`

Immutable, append-only audit trail for all state-changing operations.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `UUID` | `PRIMARY KEY, DEFAULT gen_random_uuid()` | Log entry identifier |
| `actor_id` | `UUID` | `FK → users.id` | User who performed the action (nullable for system actions) |
| `case_id` | `UUID` | `FK → cases.id` | Associated case (nullable for system-level actions) |
| `action` | `VARCHAR(100)` | `NOT NULL` | Action type (e.g., `evidence.upload`, `event.accept`) |
| `resource_type` | `VARCHAR(50)` | `NOT NULL` | Type of resource acted upon |
| `resource_id` | `UUID` | | ID of the specific resource |
| `before_json` | `JSONB` | | State before the action |
| `after_json` | `JSONB` | | State after the action |
| `ip_address` | `INET` | | Client IP address |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT NOW()` | Timestamp of the action |

> **Important**: Audit log rows are **never updated or deleted**. This table is append-only.

**Indexes:**
- `idx_audit_logs_actor_id` — Index on `actor_id`
- `idx_audit_logs_case_id` — Index on `case_id`
- `idx_audit_logs_action` — Index on `action` for filtering by action type
- `idx_audit_logs_created_at` — Index on `created_at` for time-range queries
- `idx_audit_logs_resource` — Composite index on `(resource_type, resource_id)`

---

### 3.15 `report_exports`

Records of generated reports for download and audit.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `UUID` | `PRIMARY KEY, DEFAULT gen_random_uuid()` | Report identifier |
| `case_id` | `UUID` | `FK → cases.id, NOT NULL` | Case the report covers |
| `generated_by` | `UUID` | `FK → users.id, NOT NULL` | User who generated the report |
| `format` | `VARCHAR(20)` | `NOT NULL` | Output format (pdf, csv, json) |
| `storage_key` | `VARCHAR(500)` | | Path/key to the generated file |
| `report_hash` | `VARCHAR(64)` | | SHA-256 hash of the generated report |
| `parameters` | `JSONB` | | Parameters used to generate the report (filters, date range, etc.) |
| `generated_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT NOW()` | Generation timestamp |

**Indexes:**
- `idx_report_exports_case_id` — Index on `case_id`
- `idx_report_exports_generated_by` — Index on `generated_by`

---

### 3.16 `processing_jobs`

Tracks background processing jobs (ingestion, NLP pipeline, etc.).

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `UUID` | `PRIMARY KEY, DEFAULT gen_random_uuid()` | Job identifier |
| `evidence_id` | `UUID` | `FK → evidence_files.id, NOT NULL` | Evidence being processed |
| `job_type` | `VARCHAR(50)` | `NOT NULL` | Job type (ingestion, ner, temporal, events) |
| `status` | `VARCHAR(20)` | `NOT NULL, DEFAULT 'queued', CHECK (status IN ('queued', 'running', 'completed', 'failed'))` | Job status |
| `started_at` | `TIMESTAMPTZ` | | When processing began |
| `completed_at` | `TIMESTAMPTZ` | | When processing finished |
| `error_message` | `TEXT` | | Error details if job failed |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL, DEFAULT NOW()` | Job creation timestamp |

**Indexes:**
- `idx_processing_jobs_evidence_id` — Index on `evidence_id`
- `idx_processing_jobs_status` — Index on `status` for queue management
- `idx_processing_jobs_job_type_status` — Composite index on `(job_type, status)` for monitoring

---

## 4. Indexing Strategy

### 4.1 Index Categories

| Category | Purpose | Examples |
|---|---|---|
| **Primary Keys** | Row identification | All `id` columns (auto-indexed) |
| **Unique Constraints** | Data integrity | `users.email`, `cases.case_number`, `evidence_files.storage_key` |
| **Foreign Keys** | Join performance | All FK columns |
| **Status / Type Filters** | Query filtering | `events.review_status`, `processing_jobs.status` |
| **Temporal Ordering** | Timeline sorting | `event_times.normalized_start`, `audit_logs.created_at` |
| **Composite** | Multi-column queries | `(resource_type, resource_id)`, `(job_type, status)` |

### 4.2 Partial Indexes

- `idx_users_active` — `WHERE is_active = TRUE` (most user queries only care about active users)
- `idx_events_pending_review` — `WHERE review_status = 'pending'` (optimizes the review queue)
- `idx_processing_jobs_active` — `WHERE status IN ('queued', 'running')` (optimizes job queue monitoring)

### 4.3 GIN Indexes (JSONB)

- `idx_entities_metadata_gin` — GIN index on `entities.metadata` for JSONB containment queries
- `idx_audit_logs_after_gin` — GIN index on `audit_logs.after_json` for audit searches (if needed)

---

## 5. Deletion & Lifecycle Policies

### 5.1 Soft Deletes

| Table | Mechanism | Notes |
|---|---|---|
| `users` | `is_active = FALSE` | Users are never physically deleted; they are deactivated |
| `cases` | `status = 'archived'` | Archived cases are retained but hidden from default views |

### 5.2 Cascade Rules

| Parent Table | Child Table | On Delete |
|---|---|---|
| `cases` | `evidence_files` | `CASCADE` — deleting a case removes all its evidence |
| `cases` | `case_memberships` | `CASCADE` — deleting a case removes all memberships |
| `cases` | `events` | `CASCADE` — deleting a case removes all events |
| `cases` | `entities` | `CASCADE` — deleting a case removes all entities |
| `cases` | `audit_logs` | `SET NULL` — audit logs are preserved but case reference is nulled |
| `cases` | `report_exports` | `CASCADE` — reports are removed with the case |
| `evidence_files` | `evidence_extractions` | `CASCADE` — extractions are removed with evidence |
| `evidence_files` | `processing_jobs` | `CASCADE` — jobs are removed with evidence |
| `evidence_files` | `event_sources` | `CASCADE` — source links are removed with evidence |
| `events` | `event_times` | `CASCADE` — times are removed with the event |
| `events` | `event_sources` | `CASCADE` — sources are removed with the event |
| `events` | `event_entities` | `CASCADE` — entity links are removed with the event |
| `entities` | `event_entities` | `CASCADE` — entity links are removed with the entity |
| `users` | `sessions` | `CASCADE` — sessions are removed when a user is deleted |
| `users` | `user_roles` | `CASCADE` — role assignments are removed with the user |
| `users` | `audit_logs` | `SET NULL` — audit logs are preserved but actor reference is nulled |

### 5.3 Data Retention

| Data Type | Retention Policy |
|---|---|
| **Audit Logs** | Never deleted — permanent append-only record |
| **Sessions** | Expired sessions cleaned up by a periodic background task |
| **Processing Jobs** | Completed/failed jobs retained for 90 days (configurable) |
| **Evidence Files** | Retained until case is explicitly deleted by an admin |
| **Reports** | Retained until case is explicitly deleted by an admin |

---

## 6. Custom Types (PostgreSQL ENUMs)

```sql
CREATE TYPE case_status AS ENUM ('open', 'closed', 'archived');
CREATE TYPE ingestion_status AS ENUM ('pending', 'processing', 'completed', 'failed');
CREATE TYPE review_status AS ENUM ('pending', 'accepted', 'rejected', 'corrected');
CREATE TYPE time_precision AS ENUM ('exact', 'approximate', 'partial', 'range', 'unknown');
CREATE TYPE job_status AS ENUM ('queued', 'running', 'completed', 'failed');
```

> **Note**: In the table definitions above, these are shown as `VARCHAR` with `CHECK` constraints for clarity. The actual implementation may use PostgreSQL ENUM types or CHECK constraints depending on migration flexibility needs.

---

## 7. Migration Strategy

- **Tool**: Alembic (SQLAlchemy migration framework)
- **Naming Convention**: `YYYY_MM_DD_HHMM_description.py` (e.g., `2026_01_15_1030_create_users_table.py`)
- **Approach**: Incremental migrations — each migration is a small, reversible step
- **Seed Data**: Roles table is seeded in an initial migration
- **Environment**: All migrations run against local Homebrew PostgreSQL instance
