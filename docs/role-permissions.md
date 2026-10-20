# TraceLine — Role & Permission Matrix

> Detailed RBAC permission mapping for all system roles.

---

## 1. Role Definitions

| Role | Description | Typical User |
|---|---|---|
| **Admin** | Full system access. Manages users, roles, and system configuration. Can access all cases. | System administrator, project lead |
| **Investigator** | Creates and manages cases. Uploads evidence, triggers processing, manages events. Access restricted to assigned cases. | Digital forensics analyst, case investigator |
| **Reviewer** | Reviews and validates NLP-extracted events. Can accept, reject, or request corrections. Access restricted to assigned cases. | Supervising investigator, quality reviewer |
| **Viewer** | Read-only access to assigned cases. Can view timelines and download reports. | Legal counsel, external auditor, stakeholder |

---

## 2. Permission Matrix

### Legend

| Symbol | Meaning |
|---|---|
| ✅ | Allowed — unrestricted access |
| 🔒 | Allowed — only for cases the user is assigned to (case membership enforced) |
| ❌ | Denied — action is not permitted for this role |

---

### 2.1 Authentication

| Permission | Admin | Investigator | Reviewer | Viewer |
|---|---|---|---|---|
| `login` | ✅ | ✅ | ✅ | ✅ |
| `logout` | ✅ | ✅ | ✅ | ✅ |
| `view_profile` | ✅ | ✅ | ✅ | ✅ |
| `change_password` | ✅ | ✅ | ✅ | ✅ |

---

### 2.2 User Management

| Permission | Admin | Investigator | Reviewer | Viewer |
|---|---|---|---|---|
| `list_users` | ✅ | ❌ | ❌ | ❌ |
| `create_user` | ✅ | ❌ | ❌ | ❌ |
| `update_user` | ✅ | ❌ | ❌ | ❌ |
| `deactivate_user` | ✅ | ❌ | ❌ | ❌ |
| `assign_roles` | ✅ | ❌ | ❌ | ❌ |

---

### 2.3 Case Management

| Permission | Admin | Investigator | Reviewer | Viewer |
|---|---|---|---|---|
| `create_case` | ✅ | ✅ | ❌ | ❌ |
| `list_own_cases` | ✅ | 🔒 | 🔒 | 🔒 |
| `view_case` | ✅ | 🔒 | 🔒 | 🔒 |
| `update_case` | ✅ | 🔒 | ❌ | ❌ |
| `close_case` | ✅ | 🔒 | ❌ | ❌ |
| `assign_members` | ✅ | 🔒 | ❌ | ❌ |

> **Note**: When an Investigator creates a case, they are automatically added as a member with the `lead` membership role.

---

### 2.4 Evidence Management

| Permission | Admin | Investigator | Reviewer | Viewer |
|---|---|---|---|---|
| `upload_evidence` | ✅ | 🔒 | ❌ | ❌ |
| `list_evidence` | ✅ | 🔒 | 🔒 | 🔒 |
| `view_evidence` | ✅ | 🔒 | 🔒 | 🔒 |
| `download_evidence` | ✅ | 🔒 | 🔒 | ❌ |
| `delete_evidence` | ✅ | 🔒 | ❌ | ❌ |
| `verify_integrity` | ✅ | 🔒 | 🔒 | ❌ |
| `trigger_processing` | ✅ | 🔒 | ❌ | ❌ |

---

### 2.5 Events & Timeline

| Permission | Admin | Investigator | Reviewer | Viewer |
|---|---|---|---|---|
| `list_events` | ✅ | 🔒 | 🔒 | 🔒 |
| `view_event` | ✅ | 🔒 | 🔒 | 🔒 |
| `view_event_sources` | ✅ | 🔒 | 🔒 | 🔒 |
| `edit_event` | ✅ | 🔒 | ❌ | ❌ |
| `accept_event` | ✅ | ❌ | 🔒 | ❌ |
| `reject_event` | ✅ | ❌ | 🔒 | ❌ |
| `request_correction` | ✅ | ❌ | 🔒 | ❌ |

> **Note**: Investigators can **edit** events (modify description, type, etc.) but cannot accept/reject them. Reviewers can accept/reject/request corrections but cannot edit the event content. This separation of duties ensures independent review.

---

### 2.6 Timeline

| Permission | Admin | Investigator | Reviewer | Viewer |
|---|---|---|---|---|
| `view_timeline` | ✅ | 🔒 | 🔒 | 🔒 |
| `filter_timeline` | ✅ | 🔒 | 🔒 | 🔒 |
| `export_timeline` | ✅ | 🔒 | 🔒 | ❌ |

---

### 2.7 Audit

| Permission | Admin | Investigator | Reviewer | Viewer |
|---|---|---|---|---|
| `view_case_audit` | ✅ | 🔒 | 🔒 | ❌ |
| `view_system_audit` | ✅ | ❌ | ❌ | ❌ |

---

### 2.8 Reports

| Permission | Admin | Investigator | Reviewer | Viewer |
|---|---|---|---|---|
| `generate_report` | ✅ | 🔒 | ❌ | ❌ |
| `download_report` | ✅ | 🔒 | 🔒 | 🔒 |
| `list_reports` | ✅ | 🔒 | 🔒 | 🔒 |

---

### 2.9 System Administration

| Permission | Admin | Investigator | Reviewer | Viewer |
|---|---|---|---|---|
| `view_system_health` | ✅ | ❌ | ❌ | ❌ |
| `view_processing_jobs` | ✅ | 🔒 | ❌ | ❌ |
| `manage_config` | ✅ | ❌ | ❌ | ❌ |

> **Note**: Investigators can view processing jobs only for evidence in their assigned cases.

---

## 3. Case Membership Enforcement

### 3.1 How It Works

Case membership is the primary access control mechanism for case-scoped resources. The authorization flow for any case-scoped request is:

```mermaid
flowchart TD
    A["Incoming Request"] --> B{"Is user\nauthenticated?"}
    B -- No --> C["401 Unauthorized"]
    B -- Yes --> D{"Does user have\nrequired role?"}
    D -- No --> E["403 Forbidden"]
    D -- Yes --> F{"Is user\nan Admin?"}
    F -- Yes --> G["✅ Access Granted"]
    F -- No --> H{"Is resource\ncase-scoped?"}
    H -- No --> I["Check role\npermission only"]
    I --> G
    H -- Yes --> J{"Is user a member\nof this case?"}
    J -- No --> K["403 Forbidden\n(Not a case member)"]
    J -- Yes --> L{"Does membership + role\nallow this action?"}
    L -- No --> E
    L -- Yes --> G
```

### 3.2 Key Rules

1. **Admins bypass case membership** — Admin users can access any case without being a member.
2. **Non-admin users must be case members** — For any case-scoped resource (evidence, events, timeline, etc.), the user must have an active entry in `case_memberships`.
3. **Case creator is auto-enrolled** — When an Investigator creates a case, a `case_memberships` record is automatically created with `membership_role = 'lead'`.
4. **Membership is additive** — A user's system role (Investigator, Reviewer, Viewer) determines *what actions* they can perform; membership determines *which cases* they can perform them on.
5. **The 🔒 symbol means both** — The user must have the appropriate system role AND be a member of the specific case.

### 3.3 Membership Roles

The `membership_role` field in `case_memberships` provides additional context but does **not** replace the system-level RBAC:

| Membership Role | Description |
|---|---|
| `lead` | Case lead — typically the Investigator who created the case |
| `member` | Standard case member — can perform role-appropriate actions |
| `viewer` | Case-level viewer — additional restriction even for users with higher system roles |

---

## 4. Security Boundary Principle

> **The backend is the only security boundary.**

The frontend may hide UI elements based on the user's role for better UX, but **all authorization decisions are enforced server-side** in the FastAPI backend.

### What This Means

| Layer | Responsibility |
|---|---|
| **Frontend** | Hides buttons/links the user shouldn't need. This is a **UX convenience**, not a security measure. |
| **Backend API** | Validates session, checks role, checks case membership, returns `401` / `403` if unauthorized. This is the **actual security enforcement**. |
| **Database** | Foreign keys and constraints enforce data integrity but do not enforce authorization. |

### Why This Matters

- A user who manipulates the frontend or calls the API directly still cannot bypass authorization.
- Every API endpoint independently verifies the caller's identity, role, and case membership.
- Frontend role checks are **duplicated from** the backend, never the other way around.

---

## 5. Permission Enforcement Implementation

Permissions are enforced using FastAPI dependency injection:

```python
# Example: Endpoint that requires Investigator role + case membership
@router.post("/cases/{case_id}/evidence")
async def upload_evidence(
    case_id: UUID,
    file: UploadFile,
    current_user: User = Depends(get_current_user),        # Session validation
    _: None = Depends(require_role("investigator")),        # Role check
    case: Case = Depends(get_case_with_membership),         # Membership check
):
    ...
```

Each dependency in the chain can independently return a `401` or `403` error, ensuring defense-in-depth.
