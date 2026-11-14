import pytest
from httpx import AsyncClient
from app.core.security import (
    hash_password, verify_password,
    generate_visitor_session_token, hash_token,
    encrypt_pii, decrypt_pii,
    create_access_token, decode_access_token
)


def test_password_hashing():
    pw = "SuperSecurePassword2026!"
    hashed = hash_password(pw)
    assert hashed.startswith("pbkdf2_sha256$600000$")
    assert verify_password(pw, hashed) is True
    assert verify_password("WrongPassword", hashed) is False


def test_pii_encryption_roundtrip():
    sensitive_ssn = "123-45-6789"
    sensitive_phone = "+1-555-867-5309"
    
    enc_ssn = encrypt_pii(sensitive_ssn)
    enc_phone = encrypt_pii(sensitive_phone)
    
    assert enc_ssn != sensitive_ssn
    assert enc_phone != sensitive_phone
    
    assert decrypt_pii(enc_ssn) == sensitive_ssn
    assert decrypt_pii(enc_phone) == sensitive_phone


def test_visitor_token_generation():
    token1 = generate_visitor_session_token()
    token2 = generate_visitor_session_token()
    assert token1 != token2
    assert len(token1) >= 32
    hash1 = hash_token(token1)
    assert len(hash1) == 64  # SHA-256 hex string


def test_jwt_token_creation_and_decode():
    payload = {"sub": "user-uuid-123", "email": "test@college.edu"}
    token = create_access_token(payload)
    decoded = decode_access_token(token)
    assert decoded is not None
    assert decoded["sub"] == "user-uuid-123"
    assert decoded["email"] == "test@college.edu"


@pytest.mark.asyncio
async def test_health_endpoints(client: AsyncClient):
    res_live = await client.get("/health/live")
    assert res_live.status_code == 200
    assert res_live.json()["status"] == "ok"

    res_ready = await client.get("/api/v1/health/ready")
    assert res_ready.status_code == 200
    data = res_ready.json()
    assert "checks" in data
    assert data["checks"]["database"] == "healthy"


@pytest.mark.asyncio
async def test_admin_auth_flow(client: AsyncClient):
    # 1. Invalid login attempt
    bad_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "admin@college.edu", "password": "WrongPassword123!"}
    )
    assert bad_login.status_code == 401
    assert bad_login.json()["detail"] == "Invalid credentials"

    # 2. Valid login attempt
    valid_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "admin@college.edu", "password": "AdminSecure2026!"}
    )
    assert valid_login.status_code == 200
    token_data = valid_login.json()
    assert "access_token" in token_data
    token = token_data["access_token"]

    # 3. Access /api/v1/auth/me with Bearer token
    me_res = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert me_res.status_code == 200
    me_data = me_res.json()
    assert me_data["email"] == "admin@college.edu"
    assert "super_admin" in me_data["roles"]
    assert "documents:write" in me_data["permissions"]
