"""
Security regression tests: tiered rate limiting with exponential backoff,
strict input validation, magic-byte upload sniffing, and error-leak
prevention.
"""

import io
import uuid
import zipfile

from fastapi.testclient import TestClient

from app.core.config import settings
from tests.conftest import login_as


def _create_case(client: TestClient, number: str | None = None) -> str:
    resp = client.post(
        "/api/v1/cases",
        json={
            "title": "Security Test Case",
            "case_number": number or f"SEC-{uuid.uuid4().hex[:6]}",
            "description": "Security regression coverage.",
        },
    )
    assert resp.status_code == 201
    return resp.json()["id"]


class TestTieredRateLimiting:
    def test_account_backoff_is_exponential_not_permanent(
        self, client: TestClient, db_session, monkeypatch
    ):
        """Repeated failures on one account trigger 429 with a Retry-After
        header that doubles per violation (30s → 60s → 120s), capped —
        never a permanent lockout."""
        monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", True)
        monkeypatch.setattr(settings, "ENVIRONMENT", "development")
        monkeypatch.setattr(settings, "RATE_LIMIT_AUTH_PER_ACCOUNT", 2)

        email = f"lock-{uuid.uuid4().hex[:8]}@example.com"
        retries = []
        for _ in range(4):
            resp = client.post(
                "/api/v1/auth/login",
                json={
                    "email": email,
                    "password": "WrongPass@123",
                },
            )
            if resp.status_code == 429:
                retries.append(int(resp.headers.get("Retry-After", "0")))
        assert retries, "expected backoff 429s after repeated failures"
        assert len(retries) >= 2
        assert retries[1] >= retries[0], "backoff must grow with violations"
        assert all(r <= settings.RATE_LIMIT_AUTH_BACKOFF_MAX_SECONDS for r in retries)

    def test_per_ip_limit_on_login_flood(self, client: TestClient, db_session, monkeypatch):
        monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", True)
        monkeypatch.setattr(settings, "ENVIRONMENT", "development")
        monkeypatch.setattr(settings, "RATE_LIMIT_AUTH_PER_IP", 3)

        codes = [
            client.post(
                "/api/v1/auth/login",
                json={
                    "email": f"flood-{i}@example.com",
                    "password": "WrongPass@123",
                },
            ).status_code
            for i in range(5)
        ]
        assert 429 in codes, "per-IP flood must be throttled"

    def test_successful_login_clears_account_backoff(
        self, client: TestClient, investigator_user, monkeypatch
    ):
        """Once the backoff window expires, a valid login clears the violation
        counter — the next failure restarts at the base delay instead of
        escalating (30s again, not 60s)."""
        import app.core.rate_limit as rl

        monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", True)
        monkeypatch.setattr(settings, "ENVIRONMENT", "development")
        monkeypatch.setattr(settings, "RATE_LIMIT_AUTH_PER_ACCOUNT", 2)
        fake_now = [1000.0]
        monkeypatch.setattr(rl.time, "monotonic", lambda: fake_now[0])

        def attempt(password: str):
            return client.post(
                "/api/v1/auth/login",
                json={
                    "email": investigator_user.email,
                    "password": password,
                },
            )

        first = attempt("nope-nope-nope")
        assert first.status_code == 401
        assert "Retry-After" not in first.headers
        threshold_failure = attempt("nope-nope-nope")
        assert threshold_failure.status_code == 401
        base = int(threshold_failure.headers.get("Retry-After", "0"))
        assert base == settings.RATE_LIMIT_AUTH_BACKOFF_BASE_SECONDS

        fake_now[0] += settings.RATE_LIMIT_AUTH_BACKOFF_BASE_SECONDS + 1  # block expires
        assert attempt("TestInvest@123").status_code == 200  # clears the counter

        assert attempt("nope-nope-nope").status_code == 401
        second = attempt("nope-nope-nope")
        assert second.status_code == 401
        restarted = int(second.headers.get("Retry-After", "0"))
        assert restarted == settings.RATE_LIMIT_AUTH_BACKOFF_BASE_SECONDS, (
            "backoff must restart from base after a successful login, not escalate"
        )


class TestRequestSecurity:
    def test_authenticated_write_requires_csrf_outside_testing(
        self, client: TestClient, investigator_user, db_session, monkeypatch
    ):
        monkeypatch.setattr(settings, "ENVIRONMENT", "development")
        monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", False)
        login = client.post(
            "/api/v1/auth/login",
            json={
                "email": investigator_user.email,
                "password": "TestInvest@123",
            },
        )
        assert login.status_code == 200
        token = login.json()["csrf_token"]
        payload = {
            "title": "CSRF protected case",
            "case_number": f"CSRF-{uuid.uuid4().hex[:6]}",
        }
        assert client.post("/api/v1/cases", json=payload).status_code == 403
        created = client.post(
            "/api/v1/cases",
            json=payload,
            headers={"X-CSRF-Token": token},
        )
        assert created.status_code == 201

        from tests.integration.test_admin_features import _cleanup_case

        _cleanup_case(db_session, created.json()["id"])

    def test_security_headers_are_present(self, client: TestClient):
        response = client.get("/api/health")
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"
        assert "content-security-policy" in response.headers

    def test_case_viewer_assignment_restricts_global_investigator(
        self, client: TestClient, admin_user, investigator_user, db_session
    ):
        login_as(client, admin_user.email, "TestAdmin@123")
        case_id = _create_case(client)
        added = client.post(
            f"/api/v1/cases/{case_id}/members",
            json={
                "user_id": str(investigator_user.id),
                "membership_role": "viewer",
            },
        )
        assert added.status_code == 201

        login_as(client, investigator_user.email, "TestInvest@123")
        denied = client.patch(f"/api/v1/cases/{case_id}", json={"title": "Must not change"})
        assert denied.status_code == 403

        from tests.integration.test_admin_features import _cleanup_case

        _cleanup_case(db_session, case_id)


class TestStrictInputValidation:
    def test_case_number_rejects_path_tricks(self, client: TestClient, investigator_user):
        login_as(client, investigator_user.email, "TestInvest@123")
        for bad in ["../etc/passwd", "CASE 123", "CASE#1", "a"]:
            resp = client.post(
                "/api/v1/cases",
                json={
                    "title": "T",
                    "case_number": bad,
                },
            )
            assert resp.status_code == 422, f"{bad!r} should be rejected"

    def test_event_type_whitelisted_on_update(
        self, client: TestClient, investigator_user, db_session
    ):
        login_as(client, investigator_user.email, "TestInvest@123")
        case_id = _create_case(client)
        ev = client.post(
            f"/api/v1/cases/{case_id}/events",
            json={
                "description": "Type whitelist probe.",
            },
        ).json()
        bad = client.patch(
            f"/api/v1/events/{ev['id']}", json={"event_type": "<script>alert(1)</script>"}
        )
        assert bad.status_code == 422

        from tests.integration.test_admin_features import _cleanup_case

        _cleanup_case(db_session, case_id)

    def test_manual_event_type_whitelisted(self, client: TestClient, investigator_user, db_session):
        from tests.integration.test_admin_features import _cleanup_case

        login_as(client, investigator_user.email, "TestInvest@123")
        case_id = _create_case(client)
        try:
            resp = client.post(
                f"/api/v1/cases/{case_id}/events",
                json={
                    "description": "Whitelist probe.",
                    "event_type": "arbitrary_injection",
                },
            )
            assert resp.status_code == 422
        finally:
            _cleanup_case(db_session, case_id)


class TestUploadContentSniffing:
    def test_renamed_executable_rejected_as_txt(
        self, client: TestClient, investigator_user, db_session
    ):
        login_as(client, investigator_user.email, "TestInvest@123")
        case_id = _create_case(client)
        # MZ header (Windows PE) dressed as .txt
        resp = client.post(
            f"/api/v1/cases/{case_id}/evidence",
            files={"file": ("notes.txt", io.BytesIO(b"MZ\x90\x00" + b"\x00" * 64), "text/plain")},
        )
        assert resp.status_code == 400
        assert "binary" in resp.json()["detail"].lower()

        from tests.integration.test_admin_features import _cleanup_case

        _cleanup_case(db_session, case_id)

    def test_fake_pdf_rejected(self, client: TestClient, investigator_user, db_session):
        login_as(client, investigator_user.email, "TestInvest@123")
        case_id = _create_case(client)
        resp = client.post(
            f"/api/v1/cases/{case_id}/evidence",
            files={
                "file": ("report.pdf", io.BytesIO(b"<html>not a pdf</html>" * 8), "application/pdf")
            },
        )
        assert resp.status_code == 400
        assert "PDF" in resp.json()["detail"]

        from tests.integration.test_admin_features import _cleanup_case

        _cleanup_case(db_session, case_id)

    def test_arbitrary_zip_rejected_as_docx(
        self, client: TestClient, investigator_user, db_session
    ):
        login_as(client, investigator_user.email, "TestInvest@123")
        case_id = _create_case(client)
        payload = io.BytesIO()
        with zipfile.ZipFile(payload, "w") as archive:
            archive.writestr("payload.txt", "not a Word document")
        payload.seek(0)
        response = client.post(
            f"/api/v1/cases/{case_id}/evidence",
            files={
                "file": (
                    "renamed.docx",
                    payload,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
        )
        assert response.status_code == 400
        assert "DOCX" in response.json()["detail"]

        from tests.integration.test_admin_features import _cleanup_case

        _cleanup_case(db_session, case_id)

    def test_oversized_filename_rejected(self, client: TestClient, investigator_user, db_session):
        from tests.integration.test_admin_features import _cleanup_case

        login_as(client, investigator_user.email, "TestInvest@123")
        case_id = _create_case(client)
        try:
            resp = client.post(
                f"/api/v1/cases/{case_id}/evidence",
                files={"file": ("x" * 300 + ".txt", io.BytesIO(b"hello"), "text/plain")},
            )
            assert resp.status_code == 400
            assert resp.json()["detail"] == "Invalid file name."
        finally:
            _cleanup_case(db_session, case_id)


class TestErrorLeakPrevention:
    def test_processing_failure_returns_generic_message(
        self, client: TestClient, investigator_user, db_session, monkeypatch
    ):
        """When the pipeline throws, the client must get a generic message —
        never the exception text, file paths, or SQL."""
        login_as(client, investigator_user.email, "TestInvest@123")
        case_id = _create_case(client)
        up = client.post(
            f"/api/v1/cases/{case_id}/evidence",
            files={"file": ("ok.txt", io.BytesIO(b"Some evidence text."), "text/plain")},
        )
        assert up.status_code == 201
        evidence_id = up.json()["id"]

        from app.modules.evidence import service as ev_service

        def _boom(self, *a, **k):
            raise RuntimeError("psycopg connect failed at /var/lib/secret/db.sock")

        monkeypatch.setattr(ev_service.EvidenceService, "_execute_pipeline", _boom)

        resp = client.post(f"/api/v1/evidence/{evidence_id}/process")
        assert resp.status_code == 500
        body = resp.json()["detail"]
        assert "/var/lib" not in body and "psycopg" not in body
        assert (
            body == "Evidence processing failed. The error has been logged for the administrator."
        )

        from tests.integration.test_admin_features import _cleanup_case

        _cleanup_case(db_session, case_id)
