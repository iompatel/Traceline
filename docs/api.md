# TraceLine — API Documentation

> Complete REST API reference for TraceLine v1.
> Base URL: `/api/v1`

---

## 1. Conventions

### 1.1 Authentication

All endpoints (except `POST /auth/login`) require a valid session cookie. The session token is set as an `HttpOnly`, `Secure`, `SameSite=Lax` cookie on login.

### 1.2 Request Format

- **JSON body**: `Content-Type: application/json`
- **File uploads**: `Content-Type: multipart/form-data`
- **CSRF protection**: State-changing requests (`POST`, `PUT`, `PATCH`, `DELETE`) must include the `X-CSRF-Token` header

### 1.3 Response Format

All responses follow a consistent structure:

```json
// Success (single resource)
{
  "id": "uuid",
  "field": "value",
  ...
}

// Success (list)
{
  "items": [...],
  "total": 100,
  "page": 1,
  "page_size": 20
}

// Error
{
  "detail": "Human-readable error message",
  "error_code": "MACHINE_READABLE_CODE"
}
```

### 1.4 Common Status Codes

| Code | Meaning |
|---|---|
| `200` | Success |
| `201` | Created |
| `204` | No Content (successful deletion) |
| `400` | Bad Request — invalid input |
| `401` | Unauthorized — not authenticated |
| `403` | Forbidden — insufficient permissions |
| `404` | Not Found |
| `409` | Conflict — duplicate resource |
| `413` | Payload Too Large — file exceeds size limit |
| `422` | Unprocessable Entity — validation error |
| `429` | Too Many Requests — rate limited |
| `500` | Internal Server Error |

---

## 2. Auth Endpoints

### `POST /auth/login`

Authenticate a user and create a session.

| Property | Value |
|---|---|
| **Roles** | Public (no auth required) |
| **Rate Limit** | 5 attempts per minute per IP |

**Request Body:**
```json
{
  "email": "string (required)",
  "password": "string (required)"
}
```

**Response (200):**
```json
{
  "user": {
    "id": "uuid",
    "full_name": "string",
    "email": "string",
    "roles": ["investigator"]
  },
  "csrf_token": "string"
}
```
*Also sets `Set-Cookie: session=<token>; HttpOnly; Secure; SameSite=Lax`*

**Status Codes:**
| Code | Description |
|---|---|
| `200` | Login successful |
| `401` | Invalid email or password |
| `429` | Too many login attempts |

---

### `POST /auth/logout`

Invalidate the current session.

| Property | Value |
|---|---|
| **Roles** | Any authenticated user |

**Request Body:** None

**Response (204):** No content. Session cookie is cleared.

**Status Codes:**
| Code | Description |
|---|---|
| `204` | Logout successful |
| `401` | Not authenticated |

---

### `GET /auth/me`

Get the current authenticated user's profile and roles.

| Property | Value |
|---|---|
| **Roles** | Any authenticated user |

**Response (200):**
```json
{
  "id": "uuid",
  "full_name": "string",
  "email": "string",
  "roles": ["investigator"],
  "is_active": true,
  "created_at": "datetime"
}
```

---

### `PUT /auth/password`

Change the current user's password.

| Property | Value |
|---|---|
| **Roles** | Any authenticated user |

**Request Body:**
```json
{
  "current_password": "string (required)",
  "new_password": "string (required, min 12 chars)"
}
```

**Response (200):**
```json
{
  "message": "Password updated successfully"
}
```

**Status Codes:**
| Code | Description |
|---|---|
| `200` | Password changed |
| `400` | New password does not meet requirements |
| `401` | Current password is incorrect |

---

## 3. User Endpoints

### `GET /users`

List all users (paginated).

| Property | Value |
|---|---|
| **Roles** | Admin |

**Query Parameters:**
| Param | Type | Description |
|---|---|---|
| `page` | int | Page number (default: 1) |
| `page_size` | int | Items per page (default: 20, max: 100) |
| `is_active` | bool | Filter by active status |
| `search` | string | Search by name or email |

**Response (200):**
```json
{
  "items": [
    {
      "id": "uuid",
      "full_name": "string",
      "email": "string",
      "roles": ["investigator"],
      "is_active": true,
      "created_at": "datetime"
    }
  ],
  "total": 50,
  "page": 1,
  "page_size": 20
}
```

---

### `POST /users`

Create a new user account.

| Property | Value |
|---|---|
| **Roles** | Admin |

**Request Body:**
```json
{
  "full_name": "string (required)",
  "email": "string (required)",
  "password": "string (required, min 12 chars)",
  "role_ids": [2]
}
```

**Response (201):**
```json
{
  "id": "uuid",
  "full_name": "string",
  "email": "string",
  "roles": ["investigator"],
  "is_active": true,
  "created_at": "datetime"
}
```

**Status Codes:**
| Code | Description |
|---|---|
| `201` | User created |
| `409` | Email already exists |
| `422` | Validation error |

---

### `GET /users/{user_id}`

Get a specific user's details.

| Property | Value |
|---|---|
| **Roles** | Admin |

**Response (200):**
```json
{
  "id": "uuid",
  "full_name": "string",
  "email": "string",
  "roles": ["investigator"],
  "is_active": true,
  "created_at": "datetime",
  "updated_at": "datetime"
}
```

---

### `PUT /users/{user_id}`

Update a user's profile information.

| Property | Value |
|---|---|
| **Roles** | Admin |

**Request Body:**
```json
{
  "full_name": "string (optional)",
  "email": "string (optional)"
}
```

**Response (200):** Updated user object.

---

### `PATCH /users/{user_id}/deactivate`

Deactivate a user account (soft delete).

| Property | Value |
|---|---|
| **Roles** | Admin |

**Response (200):**
```json
{
  "id": "uuid",
  "is_active": false,
  "message": "User deactivated"
}
```

---

### `PUT /users/{user_id}/roles`

Assign roles to a user (replaces all existing roles).

| Property | Value |
|---|---|
| **Roles** | Admin |

**Request Body:**
```json
{
  "role_ids": [2, 3]
}
```

**Response (200):**
```json
{
  "id": "uuid",
  "roles": ["investigator", "reviewer"]
}
```

---

## 4. Case Endpoints

### `POST /cases`

Create a new case. The creator is automatically added as a member with the `lead` role.

| Property | Value |
|---|---|
| **Roles** | Admin, Investigator |

**Request Body:**
```json
{
  "title": "string (required)",
  "description": "string (optional)"
}
```

**Response (201):**
```json
{
  "id": "uuid",
  "title": "string",
  "case_number": "TL-2026-0001",
  "description": "string",
  "status": "open",
  "created_by": "uuid",
  "created_at": "datetime"
}
```

---

### `GET /cases`

List cases the current user has access to.

| Property | Value |
|---|---|
| **Roles** | Admin (all cases), Investigator / Reviewer / Viewer (assigned cases only) |

**Query Parameters:**
| Param | Type | Description |
|---|---|---|
| `page` | int | Page number (default: 1) |
| `page_size` | int | Items per page (default: 20) |
| `status` | string | Filter by status: `open`, `closed`, `archived` |
| `search` | string | Search by title or case number |

**Response (200):**
```json
{
  "items": [
    {
      "id": "uuid",
      "title": "string",
      "case_number": "TL-2026-0001",
      "status": "open",
      "created_at": "datetime",
      "member_count": 3,
      "evidence_count": 12
    }
  ],
  "total": 5,
  "page": 1,
  "page_size": 20
}
```

---

### `GET /cases/{case_id}`

Get full details for a specific case.

| Property | Value |
|---|---|
| **Roles** | Admin ✅, Investigator / Reviewer / Viewer 🔒 |

**Response (200):**
```json
{
  "id": "uuid",
  "title": "string",
  "case_number": "TL-2026-0001",
  "description": "string",
  "status": "open",
  "created_by": {
    "id": "uuid",
    "full_name": "string"
  },
  "created_at": "datetime",
  "updated_at": "datetime",
  "stats": {
    "evidence_count": 12,
    "event_count": 156,
    "pending_review_count": 43
  }
}
```

---

### `PUT /cases/{case_id}`

Update case details (title, description).

| Property | Value |
|---|---|
| **Roles** | Admin ✅, Investigator 🔒 |

**Request Body:**
```json
{
  "title": "string (optional)",
  "description": "string (optional)"
}
```

**Response (200):** Updated case object.

---

### `PATCH /cases/{case_id}/status`

Change case status (open → closed → archived).

| Property | Value |
|---|---|
| **Roles** | Admin ✅, Investigator 🔒 |

**Request Body:**
```json
{
  "status": "closed"
}
```

**Response (200):** Updated case object.

**Status Codes:**
| Code | Description |
|---|---|
| `200` | Status updated |
| `400` | Invalid status transition |

---

### `GET /cases/{case_id}/members`

List all members of a case.

| Property | Value |
|---|---|
| **Roles** | Admin ✅, Investigator / Reviewer / Viewer 🔒 |

**Response (200):**
```json
{
  "items": [
    {
      "id": "uuid",
      "user": {
        "id": "uuid",
        "full_name": "string",
        "email": "string"
      },
      "membership_role": "lead",
      "granted_by": {
        "id": "uuid",
        "full_name": "string"
      },
      "created_at": "datetime"
    }
  ]
}
```

---

### `POST /cases/{case_id}/members`

Add a member to a case.

| Property | Value |
|---|---|
| **Roles** | Admin ✅, Investigator 🔒 |

**Request Body:**
```json
{
  "user_id": "uuid (required)",
  "membership_role": "member (optional, default: member)"
}
```

**Response (201):** Membership object.

**Status Codes:**
| Code | Description |
|---|---|
| `201` | Member added |
| `409` | User is already a member |
| `404` | User not found |

---

### `DELETE /cases/{case_id}/members/{user_id}`

Remove a member from a case.

| Property | Value |
|---|---|
| **Roles** | Admin ✅, Investigator 🔒 |

**Response (204):** No content.

---

## 5. Evidence Endpoints

### `POST /cases/{case_id}/evidence`

Upload an evidence file.

| Property | Value |
|---|---|
| **Roles** | Admin ✅, Investigator 🔒 |
| **Content-Type** | `multipart/form-data` |
| **Max File Size** | 50 MB (configurable) |

**Request Body (multipart):**
| Field | Type | Description |
|---|---|---|
| `file` | file | The evidence file (PDF, DOCX, TXT, CSV, JSON) |
| `description` | string | Optional description |

**Response (201):**
```json
{
  "id": "uuid",
  "original_name": "chat_log_2026.pdf",
  "sha256": "a1b2c3...",
  "media_type": "application/pdf",
  "size_bytes": 1048576,
  "ingestion_status": "pending",
  "uploaded_by": "uuid",
  "uploaded_at": "datetime"
}
```

**Status Codes:**
| Code | Description |
|---|---|
| `201` | File uploaded, processing queued |
| `400` | Unsupported file type |
| `413` | File exceeds size limit |

---

### `GET /cases/{case_id}/evidence`

List all evidence files for a case.

| Property | Value |
|---|---|
| **Roles** | Admin ✅, Investigator / Reviewer / Viewer 🔒 |

**Query Parameters:**
| Param | Type | Description |
|---|---|---|
| `page` | int | Page number |
| `page_size` | int | Items per page |
| `status` | string | Filter by ingestion status |
| `media_type` | string | Filter by media type |

**Response (200):**
```json
{
  "items": [
    {
      "id": "uuid",
      "original_name": "chat_log_2026.pdf",
      "media_type": "application/pdf",
      "size_bytes": 1048576,
      "ingestion_status": "completed",
      "uploaded_by": {
        "id": "uuid",
        "full_name": "string"
      },
      "uploaded_at": "datetime"
    }
  ],
  "total": 12,
  "page": 1,
  "page_size": 20
}
```

---

### `GET /cases/{case_id}/evidence/{evidence_id}`

Get evidence file metadata and extraction status.

| Property | Value |
|---|---|
| **Roles** | Admin ✅, Investigator / Reviewer / Viewer 🔒 |

**Response (200):**
```json
{
  "id": "uuid",
  "original_name": "string",
  "storage_key": "string",
  "sha256": "string",
  "media_type": "string",
  "size_bytes": 1048576,
  "ingestion_status": "completed",
  "uploaded_by": { "id": "uuid", "full_name": "string" },
  "uploaded_at": "datetime",
  "extractions": [
    {
      "id": "uuid",
      "extraction_version": "1.0",
      "extraction_status": "success",
      "created_at": "datetime"
    }
  ],
  "processing_jobs": [
    {
      "id": "uuid",
      "job_type": "ingestion",
      "status": "completed",
      "completed_at": "datetime"
    }
  ]
}
```

---

### `GET /cases/{case_id}/evidence/{evidence_id}/download`

Download the original evidence file.

| Property | Value |
|---|---|
| **Roles** | Admin ✅, Investigator / Reviewer 🔒 |

**Response (200):** Binary file with appropriate `Content-Type` and `Content-Disposition` headers.

---

### `DELETE /cases/{case_id}/evidence/{evidence_id}`

Delete an evidence file and all associated extractions, events, and source links.

| Property | Value |
|---|---|
| **Roles** | Admin ✅, Investigator 🔒 |

**Response (204):** No content.

---

### `POST /cases/{case_id}/evidence/{evidence_id}/verify`

Re-hash the stored file and verify SHA-256 integrity against the recorded hash.

| Property | Value |
|---|---|
| **Roles** | Admin ✅, Investigator / Reviewer 🔒 |

**Response (200):**
```json
{
  "evidence_id": "uuid",
  "original_hash": "a1b2c3...",
  "current_hash": "a1b2c3...",
  "integrity_verified": true
}
```

---

### `POST /cases/{case_id}/evidence/{evidence_id}/process`

Trigger (or re-trigger) the ingestion and NLP pipeline for an evidence file.

| Property | Value |
|---|---|
| **Roles** | Admin ✅, Investigator 🔒 |

**Response (202):**
```json
{
  "job_id": "uuid",
  "evidence_id": "uuid",
  "job_type": "full_pipeline",
  "status": "queued",
  "message": "Processing job queued"
}
```

---

## 6. Events & Timeline Endpoints

### `GET /cases/{case_id}/events`

List all extracted events for a case.

| Property | Value |
|---|---|
| **Roles** | Admin ✅, Investigator / Reviewer / Viewer 🔒 |

**Query Parameters:**
| Param | Type | Description |
|---|---|---|
| `page` | int | Page number |
| `page_size` | int | Items per page |
| `review_status` | string | Filter: `pending`, `accepted`, `rejected`, `corrected` |
| `event_type` | string | Filter by event type |
| `start_date` | datetime | Events after this date |
| `end_date` | datetime | Events before this date |
| `entity_id` | uuid | Events involving a specific entity |
| `evidence_id` | uuid | Events sourced from a specific evidence file |

**Response (200):**
```json
{
  "items": [
    {
      "id": "uuid",
      "event_type": "communication",
      "description": "John sent an email to Jane regarding the contract",
      "review_status": "pending",
      "extraction_method": "spacy",
      "times": [
        {
          "original_time_expression": "January 15, 2026 at 3:30 PM",
          "normalized_start": "2026-01-15T15:30:00Z",
          "precision": "exact"
        }
      ],
      "entities": [
        { "id": "uuid", "canonical_label": "John Smith", "relationship": "sender" },
        { "id": "uuid", "canonical_label": "Jane Doe", "relationship": "recipient" }
      ],
      "source_count": 1,
      "created_at": "datetime"
    }
  ],
  "total": 156,
  "page": 1,
  "page_size": 20
}
```

---

### `GET /cases/{case_id}/events/{event_id}`

Get full details for a specific event, including sources and entity links.

| Property | Value |
|---|---|
| **Roles** | Admin ✅, Investigator / Reviewer / Viewer 🔒 |

**Response (200):**
```json
{
  "id": "uuid",
  "event_type": "communication",
  "description": "string",
  "review_status": "pending",
  "extraction_method": "spacy",
  "extraction_version": "3.7.0",
  "times": [...],
  "entities": [...],
  "sources": [
    {
      "id": "uuid",
      "evidence": {
        "id": "uuid",
        "original_name": "chat_log.pdf"
      },
      "page_number": 3,
      "start_offset": 1420,
      "end_offset": 1580,
      "source_quote": "On Jan 15, John emailed Jane about..."
    }
  ],
  "created_at": "datetime",
  "updated_at": "datetime"
}
```

---

### `PUT /cases/{case_id}/events/{event_id}`

Edit an event's description, type, or other fields.

| Property | Value |
|---|---|
| **Roles** | Admin ✅, Investigator 🔒 |

**Request Body:**
```json
{
  "event_type": "string (optional)",
  "description": "string (optional)"
}
```

**Response (200):** Updated event object.

---

### `PATCH /cases/{case_id}/events/{event_id}/review`

Accept, reject, or request correction for an event.

| Property | Value |
|---|---|
| **Roles** | Admin ✅, Reviewer 🔒 |

**Request Body:**
```json
{
  "review_status": "accepted | rejected | corrected",
  "review_comment": "string (optional, required for rejected/corrected)"
}
```

**Response (200):** Updated event object with new `review_status`.

---

### `GET /cases/{case_id}/timeline`

Get the chronological timeline view for a case.

| Property | Value |
|---|---|
| **Roles** | Admin ✅, Investigator / Reviewer / Viewer 🔒 |

**Query Parameters:**
| Param | Type | Description |
|---|---|---|
| `start_date` | datetime | Timeline start boundary |
| `end_date` | datetime | Timeline end boundary |
| `review_status` | string | Filter by review status |
| `event_types` | string | Comma-separated event types |
| `entity_ids` | string | Comma-separated entity UUIDs |
| `sort` | string | `asc` (default) or `desc` |

**Response (200):**
```json
{
  "case_id": "uuid",
  "case_number": "TL-2026-0001",
  "timeline": [
    {
      "event_id": "uuid",
      "description": "string",
      "event_type": "communication",
      "review_status": "accepted",
      "timestamp": "2026-01-15T15:30:00Z",
      "precision": "exact",
      "entities": [
        { "label": "John Smith", "type": "PERSON", "relationship": "sender" }
      ],
      "evidence_name": "chat_log.pdf"
    }
  ],
  "total_events": 156,
  "date_range": {
    "earliest": "2026-01-10T08:00:00Z",
    "latest": "2026-03-22T17:45:00Z"
  }
}
```

---

### `POST /cases/{case_id}/timeline/export`

Export the timeline in a specified format.

| Property | Value |
|---|---|
| **Roles** | Admin ✅, Investigator / Reviewer 🔒 |

**Request Body:**
```json
{
  "format": "pdf | csv | json",
  "filters": {
    "start_date": "datetime (optional)",
    "end_date": "datetime (optional)",
    "review_status": "accepted (optional)",
    "event_types": ["communication"]
  }
}
```

**Response (202):**
```json
{
  "report_id": "uuid",
  "format": "pdf",
  "status": "generating",
  "message": "Report generation started"
}
```

---

### `GET /cases/{case_id}/entities`

List all entities for a case.

| Property | Value |
|---|---|
| **Roles** | Admin ✅, Investigator / Reviewer / Viewer 🔒 |

**Query Parameters:**
| Param | Type | Description |
|---|---|---|
| `entity_type` | string | Filter by type (PERSON, ORG, LOCATION, etc.) |
| `search` | string | Search by canonical label |

**Response (200):**
```json
{
  "items": [
    {
      "id": "uuid",
      "entity_type": "PERSON",
      "canonical_label": "John Smith",
      "metadata": { "aliases": ["J. Smith", "John S."] },
      "event_count": 23,
      "created_at": "datetime"
    }
  ],
  "total": 45
}
```

---

## 7. Audit Endpoints

### `GET /cases/{case_id}/audit`

Get the audit log for a specific case.

| Property | Value |
|---|---|
| **Roles** | Admin ✅, Investigator / Reviewer 🔒 |

**Query Parameters:**
| Param | Type | Description |
|---|---|---|
| `page` | int | Page number |
| `page_size` | int | Items per page |
| `action` | string | Filter by action type |
| `actor_id` | uuid | Filter by user |
| `start_date` | datetime | Entries after this date |
| `end_date` | datetime | Entries before this date |

**Response (200):**
```json
{
  "items": [
    {
      "id": "uuid",
      "actor": { "id": "uuid", "full_name": "string" },
      "action": "evidence.upload",
      "resource_type": "evidence_file",
      "resource_id": "uuid",
      "ip_address": "192.168.1.100",
      "created_at": "datetime"
    }
  ],
  "total": 340,
  "page": 1,
  "page_size": 20
}
```

---

### `GET /admin/audit`

Get the system-wide audit log (all cases).

| Property | Value |
|---|---|
| **Roles** | Admin only |

**Query Parameters:** Same as case audit, plus:
| Param | Type | Description |
|---|---|---|
| `case_id` | uuid | Filter by case |

**Response (200):** Same structure as case audit.

---

## 8. Report Endpoints

### `GET /cases/{case_id}/reports`

List all generated reports for a case.

| Property | Value |
|---|---|
| **Roles** | Admin ✅, Investigator / Reviewer / Viewer 🔒 |

**Response (200):**
```json
{
  "items": [
    {
      "id": "uuid",
      "format": "pdf",
      "generated_by": { "id": "uuid", "full_name": "string" },
      "report_hash": "string",
      "parameters": { "review_status": "accepted" },
      "generated_at": "datetime"
    }
  ]
}
```

---

### `POST /cases/{case_id}/reports`

Generate a new report.

| Property | Value |
|---|---|
| **Roles** | Admin ✅, Investigator 🔒 |

**Request Body:**
```json
{
  "format": "pdf | csv | json",
  "parameters": {
    "start_date": "datetime (optional)",
    "end_date": "datetime (optional)",
    "review_status": "accepted (optional)",
    "include_sources": true
  }
}
```

**Response (202):**
```json
{
  "id": "uuid",
  "format": "pdf",
  "status": "generating"
}
```

---

### `GET /cases/{case_id}/reports/{report_id}/download`

Download a generated report file.

| Property | Value |
|---|---|
| **Roles** | Admin ✅, Investigator / Reviewer / Viewer 🔒 |

**Response (200):** Binary file with appropriate headers.

**Status Codes:**
| Code | Description |
|---|---|
| `200` | Report file |
| `404` | Report not found or still generating |

---

## 9. System / Admin Endpoints

### `GET /admin/health`

System health check.

| Property | Value |
|---|---|
| **Roles** | Admin |

**Response (200):**
```json
{
  "status": "healthy",
  "database": "connected",
  "storage": "accessible",
  "uptime_seconds": 86400,
  "version": "1.0.0"
}
```

---

### `GET /admin/jobs`

List processing jobs across all cases.

| Property | Value |
|---|---|
| **Roles** | Admin |

**Query Parameters:**
| Param | Type | Description |
|---|---|---|
| `status` | string | Filter: `queued`, `running`, `completed`, `failed` |
| `job_type` | string | Filter by job type |
| `page` | int | Page number |
| `page_size` | int | Items per page |

**Response (200):**
```json
{
  "items": [
    {
      "id": "uuid",
      "evidence_id": "uuid",
      "job_type": "ingestion",
      "status": "running",
      "started_at": "datetime",
      "created_at": "datetime"
    }
  ],
  "total": 25,
  "page": 1,
  "page_size": 20
}
```

---

### `GET /cases/{case_id}/jobs`

List processing jobs for a specific case's evidence.

| Property | Value |
|---|---|
| **Roles** | Admin ✅, Investigator 🔒 |

**Response (200):** Same structure as admin jobs endpoint.

---

### `GET /admin/config`

View current system configuration (non-sensitive values).

| Property | Value |
|---|---|
| **Roles** | Admin |

**Response (200):**
```json
{
  "max_upload_size_mb": 50,
  "session_lifetime_hours": 24,
  "allowed_file_types": ["application/pdf", "text/plain", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"],
  "nlp_model": "en_core_web_trf",
  "nlp_version": "3.7.0"
}
```

---

### `PUT /admin/config`

Update system configuration.

| Property | Value |
|---|---|
| **Roles** | Admin |

**Request Body:**
```json
{
  "max_upload_size_mb": 100,
  "session_lifetime_hours": 48
}
```

**Response (200):** Updated configuration object.
