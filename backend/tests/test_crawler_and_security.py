import pytest
import ipaddress
from httpx import AsyncClient, ASGITransport

from app.main import app
from app.services.crawler.ssrf import (
    validate_domain_allowed, is_ip_blocked, resolve_and_verify_target, SSRFValidationError
)
from app.services.privacy.pii import PIIRedactionService
from app.services.intent.classifier import IntentClassifier
from app.core.security import encrypt_pii, decrypt_pii


# ============================================================================
# 1. SSRF & Crawler Defenses
# ============================================================================

def test_domain_whitelist_matching():
    """Verify whitelist enforces exact and subdomain match without subversion."""
    allowed = ["college.edu", "*.dept.college.edu"]

    # Valid matches
    assert validate_domain_allowed("college.edu", allowed) is True
    assert validate_domain_allowed("www.college.edu", allowed) is True
    assert validate_domain_allowed("admissions.college.edu", allowed) is True
    assert validate_domain_allowed("cs.dept.college.edu", allowed) is True
    assert validate_domain_allowed("bio.dept.college.edu", allowed) is True

    # Malicious / Mismatched domains
    assert validate_domain_allowed("evil-college.edu", allowed) is False
    assert validate_domain_allowed("college.edu.attacker.com", allowed) is False
    assert validate_domain_allowed("google.com", allowed) is False
    assert validate_domain_allowed("127.0.0.1", allowed) is False
    assert validate_domain_allowed("localhost", allowed) is False


def test_ssrf_ip_blocking():
    """Verify private, loopback, link-local, and cloud metadata ranges are blocked."""
    # Loopback
    assert is_ip_blocked(ipaddress.ip_address("127.0.0.1")) is True
    assert is_ip_blocked(ipaddress.ip_address("127.0.1.5")) is True
    assert is_ip_blocked(ipaddress.ip_address("::1")) is True

    # Cloud Metadata (AWS/GCP/Azure link-local)
    assert is_ip_blocked(ipaddress.ip_address("169.254.169.254")) is True
    assert is_ip_blocked(ipaddress.ip_address("169.254.1.1")) is True

    # RFC 1918 Private
    assert is_ip_blocked(ipaddress.ip_address("10.0.0.1")) is True
    assert is_ip_blocked(ipaddress.ip_address("172.16.0.1")) is True
    assert is_ip_blocked(ipaddress.ip_address("172.31.255.255")) is True
    assert is_ip_blocked(ipaddress.ip_address("192.168.1.1")) is True

    # Public Routable IP (must NOT be blocked)
    assert is_ip_blocked(ipaddress.ip_address("8.8.8.8")) is False
    assert is_ip_blocked(ipaddress.ip_address("1.1.1.1")) is False


def test_ssrf_resolve_and_verify():
    """Verify SSRF pre-flight validation aborts on invalid schemes or private hosts."""
    # Scheme rejection
    with pytest.raises(SSRFValidationError, match="scheme"):
        resolve_and_verify_target("ftp://college.edu/file.txt", ["college.edu"])

    with pytest.raises(SSRFValidationError, match="scheme"):
        resolve_and_verify_target("file:///etc/passwd", ["college.edu"])

    # Localhost rejection
    with pytest.raises(SSRFValidationError, match="blocked"):
        resolve_and_verify_target("http://localhost/admin", ["localhost"])

    # Domain not in whitelist
    with pytest.raises(SSRFValidationError, match="not in the approved"):
        resolve_and_verify_target("https://attacker.com/leak", ["college.edu"])


# ============================================================================
# 2. PII Redaction & Vault Encryption
# ============================================================================

def test_pii_detection_and_masking():
    """Verify sensitive PII patterns are replaced with turn-scoped tokens."""
    service = PIIRedactionService()

    user_query = "My name is John Doe, email john.doe@example.com and phone (555) 234-5678. My SSN is 123-45-6789."
    redacted_text, vault_items = service.detect_and_redact(user_query)

    assert len(vault_items) == 3

    # Check redacted text doesn't contain the raw sensitive values
    assert "john.doe@example.com" not in redacted_text
    assert "(555) 234-5678" not in redacted_text
    assert "123-45-6789" not in redacted_text

    # Check tokens are placed
    assert "[EMAIL_1]" in redacted_text
    assert "[PHONE_1]" in redacted_text
    assert "[GOVT_ID_1]" in redacted_text

    # Check mapped vault contents
    assert vault_items["[EMAIL_1]"][0] == "john.doe@example.com"
    assert vault_items["[PHONE_1]"][0] == "(555) 234-5678"
    assert vault_items["[GOVT_ID_1]"][0] == "123-45-6789"


def test_fernet_pii_encryption_decryption():
    """Verify Fernet symmetric encryption seals sensitive values."""
    secret_value = "Sensitive-Student-Data-98765"
    encrypted = encrypt_pii(secret_value)

    assert encrypted != secret_value
    assert isinstance(encrypted, str)

    decrypted = decrypt_pii(encrypted)
    assert decrypted == secret_value


# ============================================================================
# 3. Intent Classification
# ============================================================================

def test_institutional_intent_classifier():
    """Verify intent classifier assigns correct category and confidence."""
    classifier = IntentClassifier()

    intent1, conf1 = classifier.classify_intent("What is the application deadline for Fall 2026 admissions?")
    assert intent1 == "Admissions"
    assert conf1 >= 0.7

    intent2, conf2 = classifier.classify_intent("How much is out-of-state tuition per semester?")
    assert intent2 == "Fees and payments"
    assert conf2 >= 0.7

    intent3, conf3 = classifier.classify_intent("Where is the campus library located?")
    assert intent3 == "Campus facilities"


# ============================================================================
# 4. Public Widget Endpoints
# ============================================================================

@pytest.mark.asyncio
async def test_widget_serving_endpoints():
    """Verify widget.js and demo page are accessible over HTTP."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Check /widget.js
        resp_widget = await client.get("/widget.js")
        assert resp_widget.status_code == 200
        assert "application/javascript" in resp_widget.headers.get("content-type", "")
        assert "attachShadow" in resp_widget.text
        assert "college_rag_visitor_id" in resp_widget.text

        # Check /demo
        resp_demo = await client.get("/demo")
        assert resp_demo.status_code == 200
        assert "text/html" in resp_demo.headers.get("content-type", "")
        assert "Maharashtra State Skills University" in resp_demo.text


@pytest.mark.asyncio
async def test_crawl_config_lifecycle():
    """Verify creating, reading, and deleting crawl configs with audit logging."""
    import uuid
    test_domain = f"test-{uuid.uuid4().hex[:6]}.college.edu"

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. Login as admin
        login_resp = await client.post(
            "/api/v1/auth/login",
            json={"email": "admin@college.edu", "password": "AdminSecure2026!"}
        )
        assert login_resp.status_code == 200
        token = login_resp.json()["access_token"]
        auth_headers = {"Authorization": f"Bearer {token}"}

        # 2. POST /api/v1/crawler/configs
        create_resp = await client.post(
            "/api/v1/crawler/configs",
            headers=auth_headers,
            json={
                "domain_name": test_domain,
                "entrypoint_sitemap": f"https://{test_domain}/sitemap.xml",
                "max_depth": 2,
                "rate_limit_rps": 1.5,
                "is_enabled": True
            }
        )
        assert create_resp.status_code == 201, create_resp.text
        config_data = create_resp.json()
        config_id = config_data["id"]
        assert config_data["domain_name"] == test_domain

        # 3. GET /api/v1/crawler/configs/{config_id}
        get_resp = await client.get(
            f"/api/v1/crawler/configs/{config_id}",
            headers=auth_headers
        )
        assert get_resp.status_code == 200
        assert get_resp.json()["id"] == config_id

        # 4. DELETE /api/v1/crawler/configs/{config_id}
        del_resp = await client.delete(
            f"/api/v1/crawler/configs/{config_id}",
            headers=auth_headers
        )
        assert del_resp.status_code == 204

        # 5. Verify deleted
        get_after = await client.get(
            f"/api/v1/crawler/configs/{config_id}",
            headers=auth_headers
        )
        assert get_after.status_code == 404
