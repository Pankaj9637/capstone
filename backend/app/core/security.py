import os
import hmac
import hashlib
import base64
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any
import jwt
from cryptography.fernet import Fernet
from app.core.config import settings


# Password Hashing using PBKDF2-HMAC-SHA256 (OWASP compliant: 600,000 iterations)
def hash_password(password: str) -> str:
    """Generate a salted PBKDF2-HMAC-SHA256 password hash."""
    salt = secrets.token_bytes(16)
    iterations = 600_000
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        iterations
    )
    salt_b64 = base64.b64encode(salt).decode("ascii")
    derived_b64 = base64.b64encode(derived).decode("ascii")
    return f"pbkdf2_sha256${iterations}${salt_b64}${derived_b64}"


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Safely verify a password against a stored PBKDF2-HMAC-SHA256 hash using constant-time comparison."""
    try:
        parts = hashed_password.split("$")
        if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
            return False
        iterations = int(parts[1])
        salt = base64.b64decode(parts[2].encode("ascii"))
        expected_derived = base64.b64decode(parts[3].encode("ascii"))
        
        test_derived = hashlib.pbkdf2_hmac(
            "sha256",
            plain_password.encode("utf-8"),
            salt,
            iterations
        )
        return hmac.compare_digest(expected_derived, test_derived)
    except Exception:
        return False


# JWT Access Token Management for Administrators
def create_access_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    now = datetime.now(timezone.utc)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire, "iat": now})
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm="HS256")
    return encoded_jwt


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
        return payload
    except (jwt.PyJWTError, Exception):
        return None


# Visitor Session Cryptographic Identifiers
def generate_visitor_session_token() -> str:
    """Generates an opaque, cryptographically secure 256-bit URL-safe token."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """SHA-256 hash of a session token for safe persistence."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


# PII Vault Symmetric Encryption (Fernet / AES-128-CBC + HMAC-SHA256)
def _get_fernet() -> Fernet:
    # Ensure key is valid base64 32 bytes
    raw_key = settings.PII_ENCRYPTION_KEY.encode("utf-8")
    if len(raw_key) != 44:  # standard fernet key length is 44 b64 chars
        key_32 = hashlib.sha256(raw_key).digest()
        fernet_key = base64.urlsafe_b64encode(key_32)
    else:
        fernet_key = raw_key
    return Fernet(fernet_key)


def encrypt_pii(plain_value: str) -> str:
    """Encrypt a sensitive raw PII string for storage in the isolated PII Vault."""
    if not plain_value:
        return ""
    f = _get_fernet()
    return f.encrypt(plain_value.encode("utf-8")).decode("ascii")


def decrypt_pii(encrypted_value: str) -> str:
    """Decrypt a sensitive PII string upon authorized administrative reveal."""
    if not encrypted_value:
        return ""
    f = _get_fernet()
    return f.decrypt(encrypted_value.encode("ascii")).decode("utf-8")
