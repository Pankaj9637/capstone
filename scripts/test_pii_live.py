import urllib.request
import urllib.parse
import json
import sys

BACKEND_BASE = "http://127.0.0.1:8000"

def request_json(url, method="GET", data=None, headers=None):
    if headers is None:
        headers = {}
    req_data = None
    if data is not None:
        req_data = json.dumps(data).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=req_data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            status = resp.status
            body = resp.read().decode("utf-8")
            try:
                parsed = json.loads(body)
            except Exception:
                parsed = body
            return status, parsed, None
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8")
        try:
            parsed = json.loads(body)
        except Exception:
            parsed = body
        return e.code, parsed, e
    except Exception as e:
        return 0, None, e

def test_pii_pipeline():
    print("==================================================")
    print("      PII DETECTION & REDACTION TEST SUITE        ")
    print("==================================================")

    # 1. Test Unit Patterns in Memory
    print("\n[Step 1] Verifying Supported PII Categories & Patterns...")
    sys.path.append("backend")
    from app.services.privacy.pii import pii_service

    test_cases = [
        ("Email Address", "Contact me at priya.deshmukh@gmail.com for details.", "[EMAIL_1]", "priya.deshmukh@gmail.com"),
        ("Indian Mobile (+91)", "My mobile is +91 9876543210 please call.", "[PHONE_1]", "+91 9876543210"),
        ("Indian Mobile (Standard)", "Call on 9822012345 regarding admission.", "[PHONE_1]", "9822012345"),
        ("Indian Mobile (0-prefixed)", "Reach me at 09822012345 today.", "[PHONE_1]", "09822012345"),
        ("Indian Aadhaar Card", "My Aadhaar number is 5432 1098 7654 for verification.", "[GOVT_ID_1]", "5432 1098 7654"),
        ("Indian PAN Card", "My PAN number is ABCDE1234F submitted yesterday.", "[GOVT_ID_1]", "ABCDE1234F"),
        ("Student Application ID", "My application is APP-20261024.", "[STUDENT_ID_1]", "APP-20261024"),
        ("Student PRN Number", "Enrolled with PRN-202612345678.", "[STUDENT_ID_1]", "PRN-202612345678"),
        ("Student Roll Number", "My class roll is ROLL_45892.", "[STUDENT_ID_1]", "ROLL_45892"),
    ]

    all_unit_passed = True
    for label, raw_text, expected_token, raw_val in test_cases:
        redacted, vault = pii_service.detect_and_redact(raw_text)
        is_redacted = expected_token in redacted and raw_val not in redacted
        is_vaulted = expected_token in vault and vault[expected_token][0] == raw_val
        if is_redacted and is_vaulted:
            print(f"  ✓ {label.ljust(26)}: Detected & Vaulted -> {expected_token}")
        else:
            print(f"  ✗ {label.ljust(26)}: FAILED! Redacted: '{redacted}', Vault: {vault}")
            all_unit_passed = False

    if not all_unit_passed:
        print("\nUnit test pattern detection had failures!")

    # 2. Live Chat API Ingestion Test with Complex Multi-PII Query
    print("\n[Step 2] Sending Live Visitor Chat Query with Multiple PII Entities...")
    test_query = (
        "Hello, my name is Rohit Sharma. My email is rohit.test@gmail.com and phone is +91 9876543210. "
        "My Aadhaar is 5432 1098 7654 and my application id is APP-987654. "
        "What are the postgraduate courses offered in Pune campus?"
    )

    chat_payload = {
        "message": test_query
    }
    chat_status, chat_body, chat_err = request_json(f"{BACKEND_BASE}/api/v1/chat/message", method="POST", data=chat_payload)
    if chat_status != 200:
        print(f"  ✗ Chat API request failed! Status: {chat_status}, Error: {chat_body or chat_err}")
        return

    conv_id = chat_body.get("conversation_id")
    answer = chat_body.get("answer")
    print(f"  ✓ Chat Message successfully handled (HTTP 200).")
    print(f"    Conversation ID: {conv_id}")
    print(f"    Answer snippet : {answer[:120]}...")

    # 3. Verify Database Storage (Message Table must be REDACTED)
    print("\n[Step 3] Inspecting PostgreSQL Database for Data Redaction...")
    import asyncio
    from app.core.database import async_session_factory
    from sqlalchemy.future import select
    from app.models.db import Message, PIIVaultEntry

    async def verify_db():
        async with async_session_factory() as session:
            # Query messages for this conversation
            res = await session.execute(
                select(Message).where(Message.conversation_id == conv_id).order_by(Message.created_at.asc())
            )
            messages = res.scalars().all()
            visitor_msg = messages[0] if messages else None
            
            print(f"  Visitor message in DB content:")
            print(f"    '{visitor_msg.content}'")

            # Check leakages
            has_leak = any([
                "rohit.test@gmail.com" in visitor_msg.content,
                "9876543210" in visitor_msg.content,
                "5432 1098 7654" in visitor_msg.content,
                "APP-987654" in visitor_msg.content
            ])

            has_tokens = all([
                "[EMAIL_1]" in visitor_msg.content,
                "[PHONE_1]" in visitor_msg.content,
                "[GOVT_ID_1]" in visitor_msg.content,
                "[STUDENT_ID_1]" in visitor_msg.content
            ])

            if not has_leak and has_tokens:
                print("  ✓ Zero PII Leakage in database messages table! Masked with tokens.")
            else:
                print("  ✗ Warning: PII leakage detected or tokens missing!")

            # Check PIIVaultEntry table
            vres = await session.execute(
                select(PIIVaultEntry).where(PIIVaultEntry.message_id == visitor_msg.id)
            )
            vault_records = vres.scalars().all()
            print(f"  ✓ PIIVaultEntry count in vault: {len(vault_records)}")
            for vr in vault_records:
                print(f"    - Token: {vr.placeholder_token.ljust(16)} Type: {vr.entity_type.ljust(12)} Encrypted: {vr.encrypted_value[:24]}...")

            return visitor_msg.id

    msg_id = asyncio.run(verify_db())

    # 4. Test Authorized Admin Reveal Endpoint
    print("\n[Step 4] Testing Admin Authorized PII Reveal Endpoint...")
    # Login as admin
    login_status, login_body, _ = request_json(
        f"{BACKEND_BASE}/api/v1/auth/login",
        method="POST",
        data={"email": "admin@college.edu", "password": "AdminPassword2026!"}
    )
    admin_token = login_body["access_token"]
    auth_headers = {"Authorization": f"Bearer {admin_token}"}

    reveal_payload = {
        "message_id": msg_id,
        "reason": "Administrative inquiry verification for Pune campus admission ticket #9102"
    }

    reveal_status, reveal_body, reveal_err = request_json(
        f"{BACKEND_BASE}/api/v1/analytics/reveal-pii",
        method="POST",
        data=reveal_payload,
        headers=auth_headers
    )

    if reveal_status == 200:
        print(f"  ✓ PII Reveal Authorized (HTTP 200).")
        print(f"    Audit Log ID : {reveal_body.get('audit_log_id')}")
        print(f"    Revealed Map : {reveal_body.get('revealed_items')}")
        print(f"    Unredacted   : '{reveal_body.get('unredacted_content')}'")
    else:
        print(f"  ✗ Reveal failed! Status: {reveal_status}, Error: {reveal_body or reveal_err}")

    # 5. Verify Security Audit Trail
    print("\n[Step 5] Checking Tamper-Evident Audit Ledger for Reveal Action...")
    audit_status, audit_body, _ = request_json(
        f"{BACKEND_BASE}/api/v1/analytics/audit-logs",
        headers=auth_headers
    )
    logs = audit_body if isinstance(audit_body, list) else audit_body.get("logs", [])
    reveal_log = next((l for l in logs if l.get("action") == "pii:reveal" and msg_id in l.get("target_resource", "")), None)

    if reveal_log:
        print(f"  ✓ Tamper-evident Audit Event Recorded!")
        print(f"    Action : {reveal_log.get('action')}")
        print(f"    Actor  : {reveal_log.get('actor_email')}")
        print(f"    Target : {reveal_log.get('target_resource')}")
        print(f"    Reason : {reveal_log.get('reason')}")
        print(f"    Outcome: {reveal_log.get('outcome')}")
        
        # Ensure raw PII is NOT leaked in the audit log
        audit_str = json.dumps(reveal_log)
        if "rohit.test@gmail.com" not in audit_str and "5432 1098 7654" not in audit_str:
            print(f"  ✓ Compliance Confirmed: Secret raw PII is NOT stored in the audit ledger.")
        else:
            print(f"  ✗ Warning: Raw PII leaked inside audit log reason/resource!")
    else:
        print(f"  ✗ No matching pii:reveal audit log found in ledger!")

    print("\n==================================================")
    print("      PII DETECTION & REDACTION TEST COMPLETE     ")
    print("==================================================")

if __name__ == "__main__":
    test_pii_pipeline()
