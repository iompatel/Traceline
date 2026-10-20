# TraceLine — Security Considerations

> Security architecture, threat model, and data protection policies.

---

> [!CAUTION]
> **Disclaimer**: TraceLine is a **college research prototype** built for educational purposes. It is **not** a certified digital forensic tool and has **not** undergone formal security auditing, penetration testing, or compliance review. It should **not** be used for real criminal investigations or legal proceedings. The security measures described here represent best-effort practices appropriate for an academic project.

---

## 1. Authentication

### 1.1 Password Hashing — Argon2id

All user passwords are hashed using **Argon2id**, the winner of the Password Hashing Competition and currently recommended by OWASP.

| Parameter | Value | Rationale |
|---|---|---|
| **Algorithm** | Argon2id | Hybrid (resists both side-channel and GPU attacks) |
| **Memory Cost** | 65536 KiB (64 MB) | Sufficient for a local dev environment |
| **Time Cost** | 3 iterations | Balances security with login response time |
| **Parallelism** | 4 | Matches typical development machine cores |
| **Salt** | 16 bytes (random) | Auto-generated per password |
| **Hash Length** | 32 bytes | Standard output length |

**Implementation Notes:**
- The `argon2-cffi` library handles parameter encoding automatically
- Password hashes are stored in PHC string format in `users.password_hash`
- Plaintext passwords are **never** stored, logged, or returned in API responses

### 1.2 Session Management

TraceLine uses **server-side sessions** rather than JWTs:

| Property | Implementation |
|---|---|
| **Session Token** | 32 bytes of `secrets.token_urlsafe()`, cryptographically random |
| **Storage** | Only the **SHA-256 hash** of the token is stored in `sessions.token_hash` |
| **Cookie Flags** | `HttpOnly`, `Secure`, `SameSite=Lax`, `Path=/` |
| **Expiry** | Configurable (default: 24 hours), stored in `sessions.expires_at` |
| **Revocation** | Delete the session row from the database — immediate invalidation |
| **Cleanup** | Background task periodically removes expired sessions |

**Why sessions over JWTs?**
- Server-side sessions can be **immediately revoked** (e.g., on password change or account deactivation)
- No risk of token leakage via URL query parameters or `localStorage`
- `HttpOnly` cookies cannot be accessed by JavaScript, preventing XSS token theft
- Simpler security model for a monolithic application

### 1.3 CSRF Protection

Cross-Site Request Forgery is mitigated using a **synchronizer token pattern**:

1. On login, a `csrf_token` is returned in the response body
2. The frontend stores this token in memory (not in a cookie)
3. All state-changing requests (`POST`, `PUT`, `PATCH`, `DELETE`) must include the token in the `X-CSRF-Token` header
4. The backend validates the CSRF token before processing the request

**Combined with `SameSite=Lax` cookies**, this provides defense-in-depth against CSRF attacks.

### 1.4 Rate Limiting

| Endpoint | Limit | Window | Rationale |
|---|---|---|---|
| `POST /auth/login` | 5 requests | 1 minute | Prevent brute-force attacks |
| `PUT /auth/password` | 3 requests | 5 minutes | Prevent password guessing |
| All other endpoints | 100 requests | 1 minute | General abuse prevention |

Rate limiting is implemented per IP address. Exceeding the limit returns `429 Too Many Requests`.

---

## 2. Authorization

### 2.1 Role-Based Access Control (RBAC)

Four system roles control access at the action level:

| Role | Access Level |
|---|---|
| **Admin** | Full system access, all cases, user management |
| **Investigator** | Case management, evidence upload, event editing (assigned cases) |
| **Reviewer** | Event review (accept/reject/correct) (assigned cases) |
| **Viewer** | Read-only access to timelines and reports (assigned cases) |

See [Role & Permission Matrix](role-permissions.md) for the complete permission table.

### 2.2 Case Membership

For non-admin users, access to case-scoped resources requires an active entry in the `case_memberships` table. This is enforced as a **FastAPI dependency** injected into every case-scoped endpoint.

```
Authorization Check Order:
1. Is the session valid? → 401 if not
2. Does the user have the required system role? → 403 if not
3. Is the user a member of the target case? (skip for Admin) → 403 if not
4. Process the request
```

### 2.3 Server-Side Enforcement

> **The backend is the only security boundary.**

- All authorization logic lives in FastAPI dependencies and middleware
- Frontend role-based UI rendering is a UX convenience only
- Direct API calls bypass the frontend but still hit the same authorization checks
- No authorization decisions rely on client-supplied data (other than the session cookie)

---

## 3. Evidence Integrity

### 3.1 SHA-256 Hashing

Every uploaded evidence file is hashed with **SHA-256** at upload time:

1. File bytes are streamed through a SHA-256 hash function during upload
2. The hash is stored in `evidence_files.sha256`
3. A verification endpoint re-hashes the stored file and compares against the recorded hash
4. Any mismatch indicates tampering or corruption

### 3.2 Immutable Original Files

| Principle | Implementation |
|---|---|
| **No modification** | Original evidence files are never modified after upload |
| **Read-only storage** | File permissions are set to read-only after writing |
| **Separate copies** | NLP processing works on extracted text, never the original file |
| **Audit on access** | File downloads are logged in the audit trail |

### 3.3 Storage Isolation

- Each case's evidence is stored in a **separate subdirectory**: `storage/{case_id}/`
- The `storage_key` in `evidence_files` uses a UUID-based filename to prevent path traversal
- Direct filesystem access is restricted — all file access goes through the API layer

### 3.4 Integrity Verification Flow

```mermaid
flowchart LR
    A["Verify Request"] --> B["Load evidence_files\nrecord from DB"]
    B --> C["Read stored file\nfrom filesystem"]
    C --> D["Compute SHA-256\nof stored file"]
    D --> E{"Computed hash ==\nrecorded sha256?"}
    E -- Yes --> F["✅ Integrity Verified"]
    E -- No --> G["❌ Integrity Failed\n(Log alert)"]
```

---

## 4. Input Validation

### 4.1 File Upload Validation

| Check | Implementation |
|---|---|
| **File type** | Whitelist of allowed MIME types: `application/pdf`, `text/plain`, `application/vnd.openxmlformats-officedocument.wordprocessingml.document`, `text/csv`, `application/json` |
| **File extension** | Must match the MIME type |
| **Magic bytes** | File header bytes are checked to confirm actual file type matches the declared MIME type |
| **File size** | Maximum 50 MB per file (configurable via `MAX_UPLOAD_SIZE_MB`) |
| **Filename sanitization** | Original filename is recorded but never used for storage — a UUID-based key is generated instead |

### 4.2 Request Validation

- **Pydantic models** validate all request bodies with strict type checking
- **Path parameters** are validated as UUIDs where applicable
- **Query parameters** have type constraints and maximum values
- **String fields** have maximum length constraints
- **SQL injection** is prevented by SQLAlchemy's parameterized queries — no raw SQL string interpolation

### 4.3 Content Security

| Threat | Mitigation |
|---|---|
| **Path traversal** | Storage keys are UUID-based; original filenames are never used for file paths |
| **XXE attacks** | XML parsing (if any) disables external entities |
| **File bombs** | File size limits enforced before processing |
| **Malicious PDFs** | PDF text extraction runs in a sandboxed context; extracted text is plain text only |

---

## 5. Data Protection

### 5.1 Secrets Management

| Secret | Storage | Never In |
|---|---|---|
| Database password | `.env` file (gitignored) | Source code, logs, API responses |
| `SECRET_KEY` | `.env` file (gitignored) | Source code, logs, API responses |
| Session tokens | Hashed in DB (`sessions.token_hash`) | Logs, API responses (only in `Set-Cookie`) |
| Passwords | Hashed in DB (`users.password_hash`) | Logs, API responses, anywhere in plaintext |

### 5.2 Logging Policy

| What Is Logged | What Is Never Logged |
|---|---|
| Request method and path | Password values |
| User ID (from session) | Session token values |
| Action performed | Full request bodies containing sensitive data |
| IP address | File contents |
| Error types and codes | Database credentials |
| Response status codes | `SECRET_KEY` |

### 5.3 Demo Data

- All demonstration data uses **synthetic / fictional** information
- No real personal data is used in development or testing
- Demo users use placeholder emails and generated passwords
- Sample evidence files contain fabricated scenarios

---

## 6. Network Security

### 6.1 CORS Configuration

| Setting | Value |
|---|---|
| **Allowed Origins** | Restricted to `http://localhost:3000` (frontend dev server) |
| **Allowed Methods** | `GET, POST, PUT, PATCH, DELETE, OPTIONS` |
| **Allowed Headers** | `Content-Type, X-CSRF-Token` |
| **Credentials** | `true` (to include cookies) |

### 6.2 HTTP Headers

The following security headers are set on all responses:

| Header | Value | Purpose |
|---|---|---|
| `X-Content-Type-Options` | `nosniff` | Prevent MIME type sniffing |
| `X-Frame-Options` | `DENY` | Prevent clickjacking |
| `X-XSS-Protection` | `0` | Disabled (modern browsers use CSP instead) |
| `Referrer-Policy` | `strict-origin-when-cross-origin` | Limit referrer information leakage |
| `Content-Security-Policy` | Strict policy | Prevent XSS and data injection |

---

## 7. Threat Model

### 7.1 In-Scope Threats

| Threat | Mitigation |
|---|---|
| **Brute-force login** | Rate limiting (5/min), Argon2id (slow hash) |
| **Session hijacking** | `HttpOnly` + `Secure` + `SameSite` cookies, HTTPS |
| **CSRF** | Synchronizer token + `SameSite=Lax` |
| **SQL injection** | SQLAlchemy parameterized queries, Pydantic validation |
| **XSS** | CSP headers, server-side rendering, no `dangerouslySetInnerHTML` |
| **Unauthorized access** | RBAC + case membership, enforced server-side |
| **Evidence tampering** | SHA-256 hashing, immutable storage, audit logging |
| **Privilege escalation** | Role checks on every endpoint, no client-side trust |
| **Path traversal** | UUID-based storage keys, no user-controlled paths |
| **Information leakage** | No secrets in logs, consistent error messages |

### 7.2 Out-of-Scope Threats

The following threats are **acknowledged but not fully mitigated** given the project scope:

| Threat | Reason |
|---|---|
| **DDoS attacks** | No CDN or WAF — this is a local development project |
| **Server compromise** | No OS-level hardening, no intrusion detection system |
| **Supply chain attacks** | Dependencies are not pinned to exact hashes |
| **Advanced persistent threats** | No behavioral analysis or anomaly detection |
| **Physical security** | Local development machine — no physical access controls |
| **Encrypted storage at rest** | Files and database are not encrypted at rest (would require full-disk encryption at the OS level) |
| **Formal audit / compliance** | Not SOC 2, HIPAA, CJIS, or ISO 27001 compliant |
| **Multi-factor authentication** | Not implemented (could be a future enhancement) |
| **Key rotation** | `SECRET_KEY` rotation is not automated |

### 7.3 Trust Boundaries

```mermaid
flowchart TD
    subgraph UNTRUSTED["Untrusted Zone"]
        A["User Browser"]
    end
    
    subgraph TRUST_BOUNDARY["Trust Boundary (Server)"]
        B["FastAPI Backend\n(Auth + RBAC + Validation)"]
        C["File Storage\n(Read-only originals)"]
        D["PostgreSQL\n(Encrypted connections)"]
    end
    
    A -->|"HTTPS\n(Session Cookie)"| B
    B -->|"SQLAlchemy\n(Parameterized)"| D
    B -->|"UUID-keyed\n(No user paths)"| C
    
    style UNTRUSTED fill:#ffe0e0,stroke:#cc0000
    style TRUST_BOUNDARY fill:#e0ffe0,stroke:#00cc00
```

---

## 8. Security Checklist

### Pre-Deployment

- [ ] All environment variables are set and `.env` is gitignored
- [ ] `SECRET_KEY` is a cryptographically random 64-character hex string
- [ ] Database password is strong and unique
- [ ] CORS origins are restricted to the actual frontend URL
- [ ] Rate limiting is enabled on auth endpoints
- [ ] File upload size limits are configured appropriately
- [ ] Expired sessions cleanup is scheduled
- [ ] All default/demo passwords are changed

### Code Review

- [ ] No secrets are hardcoded in source files
- [ ] No raw SQL queries (all through SQLAlchemy ORM)
- [ ] All endpoints have authentication dependencies
- [ ] All case-scoped endpoints check case membership
- [ ] File uploads validate type, size, and content
- [ ] Error messages do not leak internal details
- [ ] Audit logging covers all state-changing operations
