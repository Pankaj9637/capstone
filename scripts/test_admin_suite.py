import urllib.request
import urllib.parse
import json
import sys

BACKEND_BASE = "http://127.0.0.1:8000"
FRONTEND_BASE = "http://localhost:3000"

def request_json(url, method="GET", data=None, headers=None):
    if headers is None:
        headers = {}
    req_data = None
    if data is not None:
        req_data = json.dumps(data).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=req_data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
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

def test_suite():
    print("==================================================")
    print("    ADMIN PANEL COMPREHENSIVE OPERATIONAL TEST    ")
    print("==================================================")
    results = []

    # 1. Login
    print("\n[1] Testing Admin Authentication...")
    login_payload = {
        "email": "admin@college.edu",
        "password": "AdminSecure2026!"
    }
    status, body, err = request_json(f"{BACKEND_BASE}/api/v1/auth/login", method="POST", data=login_payload)
    if status == 200 and "access_token" in body:
        token = body["access_token"]
        print(f"  ✓ Login Successful (HTTP 200). Received Bearer token.")
        results.append(("POST /api/v1/auth/login", True, "Status 200"))
    else:
        print(f"  ✗ Login Failed! Status: {status}, Error: {body or err}")
        results.append(("POST /api/v1/auth/login", False, f"Status {status}: {body}"))
        return results

    auth_headers = {
        "Authorization": f"Bearer {token}",
        "x-request-id": "test-suite-req-1"
    }

    # 2. Auth /me
    print("\n[2] Testing Auth Me Endpoint...")
    status, body, err = request_json(f"{BACKEND_BASE}/api/v1/auth/me", headers=auth_headers)
    if status == 200 and "email" in body:
        print(f"  ✓ Auth Me OK (HTTP 200). User: {body.get('email')}, Role: {body.get('role', 'admin')}")
        results.append(("GET /api/v1/auth/me", True, f"User: {body.get('email')}"))
    else:
        print(f"  ✗ Auth Me Failed! Status: {status}, Error: {body or err}")
        results.append(("GET /api/v1/auth/me", False, f"Status {status}: {body}"))

    # 3. Overview Analytics
    print("\n[3] Testing Analytics Overview...")
    status, body, err = request_json(f"{BACKEND_BASE}/api/v1/analytics/overview", headers=auth_headers)
    if status == 200:
        total_convs = body.get("total_conversations", 0)
        total_messages = body.get("total_messages", 0)
        total_docs = body.get("total_indexed_documents", 0)
        total_chunks = body.get("total_indexed_chunks", 0)
        print(f"  ✓ Analytics Overview OK (HTTP 200). Convs: {total_convs}, Messages: {total_messages}, Docs: {total_docs}, Chunks: {total_chunks}")
        results.append(("GET /api/v1/analytics/overview", True, f"Convs: {total_convs}, Msgs: {total_messages}, Docs: {total_docs}, Chunks: {total_chunks}"))
    else:
        print(f"  ✗ Analytics Overview Failed! Status: {status}, Error: {body or err}")
        results.append(("GET /api/v1/analytics/overview", False, f"Status {status}: {body}"))

    # 4. Intent Analytics
    print("\n[4] Testing Intent Analytics...")
    status, body, err = request_json(f"{BACKEND_BASE}/api/v1/analytics/intents", headers=auth_headers)
    if status == 200:
        total_classified = body.get("total_classified", 0)
        unclear_count = body.get("unclear_count", 0)
        dist = body.get("distribution", [])
        print(f"  ✓ Intent Analytics OK (HTTP 200). Total Classified: {total_classified}, Unclear: {unclear_count}, Categories: {len(dist)}")
        results.append(("GET /api/v1/analytics/intents", True, f"Classified: {total_classified}, Unclear: {unclear_count}, Categories: {len(dist)}"))
    else:
        print(f"  ✗ Intent Analytics Failed! Status: {status}, Error: {body or err}")
        results.append(("GET /api/v1/analytics/intents", False, f"Status {status}: {body}"))

    # 5. Conversations List
    print("\n[5] Testing Conversations List...")
    status, body, err = request_json(f"{BACKEND_BASE}/api/v1/analytics/conversations", headers=auth_headers)
    sample_conv_id = None
    if status == 200:
        items = body if isinstance(body, list) else body.get("conversations", [])
        print(f"  ✓ Conversations OK (HTTP 200). Total: {len(items)}")
        results.append(("GET /api/v1/analytics/conversations", True, f"Total: {len(items)}"))
        if len(items) > 0 and isinstance(items[0], dict) and "id" in items[0]:
            sample_conv_id = items[0]["id"]
    else:
        print(f"  ✗ Conversations Failed! Status: {status}, Error: {body or err}")
        results.append(("GET /api/v1/analytics/conversations", False, f"Status {status}: {body}"))

    # 6. Conversation Detail
    if sample_conv_id:
        print(f"\n[6] Testing Conversation Detail for ID: {sample_conv_id}...")
        status, body, err = request_json(f"{BACKEND_BASE}/api/v1/analytics/conversations/{sample_conv_id}", headers=auth_headers)
        if status == 200:
            msg_count = len(body.get("messages", []))
            print(f"  ✓ Conversation Detail (/analytics) OK (HTTP 200). Messages: {msg_count}")
            results.append((f"GET /api/v1/analytics/conversations/{sample_conv_id}", True, f"Messages: {msg_count}"))
        else:
            print(f"  ✗ Conversation Detail (/analytics) Failed! Status: {status}, Error: {body or err}")
            results.append((f"GET /api/v1/analytics/conversations/{sample_conv_id}", False, f"Status {status}: {body}"))

        # Also test /chat/conversations/{id}
        status2, body2, err2 = request_json(f"{BACKEND_BASE}/api/v1/chat/conversations/{sample_conv_id}", headers=auth_headers)
        if status2 == 200:
            print(f"  ✓ Conversation Detail (/chat) OK (HTTP 200).")
            results.append((f"GET /api/v1/chat/conversations/{sample_conv_id}", True, "Status 200"))
        else:
            print(f"  ✗ Conversation Detail (/chat) Failed! Status: {status2}, Error: {body2 or err2}")
            results.append((f"GET /api/v1/chat/conversations/{sample_conv_id}", False, f"Status {status2}: {body2}"))

    # 7. Audit Logs
    print("\n[7] Testing Audit Logs...")
    status, body, err = request_json(f"{BACKEND_BASE}/api/v1/analytics/audit-logs", headers=auth_headers)
    if status == 200:
        logs_count = len(body if isinstance(body, list) else body.get("logs", []))
        print(f"  ✓ Audit Logs OK (HTTP 200). Entries: {logs_count}")
        results.append(("GET /api/v1/analytics/audit-logs", True, f"Entries: {logs_count}"))
    else:
        print(f"  ✗ Audit Logs Failed! Status: {status}, Error: {body or err}")
        results.append(("GET /api/v1/analytics/audit-logs", False, f"Status {status}: {body}"))

    # 8. Document Management
    print("\n[8] Testing Document Knowledge Ingestion List...")
    status, body, err = request_json(f"{BACKEND_BASE}/api/v1/documents", headers=auth_headers)
    if status == 200:
        docs = body if isinstance(body, list) else body.get("documents", [])
        print(f"  ✓ Documents List OK (HTTP 200). Documents indexed: {len(docs)}")
        results.append(("GET /api/v1/documents", True, f"Documents: {len(docs)}"))
    else:
        print(f"  ✗ Documents List Failed! Status: {status}, Error: {body or err}")
        results.append(("GET /api/v1/documents", False, f"Status {status}: {body}"))

    # 9. Crawler Configs & Runs
    print("\n[9] Testing Web Crawler Configs & Runs...")
    status, body, err = request_json(f"{BACKEND_BASE}/api/v1/crawler/configs", headers=auth_headers)
    if status == 200:
        configs = body if isinstance(body, list) else body.get("configs", [])
        print(f"  ✓ Crawler Configs OK (HTTP 200). Configs: {len(configs)}")
        results.append(("GET /api/v1/crawler/configs", True, f"Configs: {len(configs)}"))
    else:
        print(f"  ✗ Crawler Configs Failed! Status: {status}, Error: {body or err}")
        results.append(("GET /api/v1/crawler/configs", False, f"Status {status}: {body}"))

    status, body, err = request_json(f"{BACKEND_BASE}/api/v1/crawler/runs", headers=auth_headers)
    if status == 200:
        runs = body if isinstance(body, list) else body.get("runs", [])
        print(f"  ✓ Crawler Runs OK (HTTP 200). Historical runs: {len(runs)}")
        results.append(("GET /api/v1/crawler/runs", True, f"Runs: {len(runs)}"))
    else:
        print(f"  ✗ Crawler Runs Failed! Status: {status}, Error: {body or err}")
        results.append(("GET /api/v1/crawler/runs", False, f"Status {status}: {body}"))

    # 10. Widget Settings (GET public, PUT authenticated)
    print("\n[10] Testing Widget Customization Settings...")
    status, body, err = request_json(f"{BACKEND_BASE}/api/v1/settings/widget")
    if status == 200 and "bot_title" in body:
        print(f"  ✓ GET /api/v1/settings/widget OK (HTTP 200). Title: '{body.get('bot_title')}', Color: {body.get('primary_color')}")
        results.append(("GET /api/v1/settings/widget", True, f"Title: {body.get('bot_title')}"))
    else:
        print(f"  ✗ GET /api/v1/settings/widget Failed! Status: {status}, Error: {body or err}")
        results.append(("GET /api/v1/settings/widget", False, f"Status {status}: {body}"))

    update_payload = {
        "bot_title": "RT-MSSU University Assistant",
        "bot_subtitle": "Official Campus Admissions Helpdesk",
        "primary_color": "#0f2b5c",
        "accent_color": "#2563eb",
        "bot_avatar_url": "https://mssu.ac.in/assets/images/logo.png",
        "welcome_message": "Welcome to Ratan Tata MSSU. How can I assist you with your degree, syllabus, or admission questions?",
        "placeholder_text": "Ask about admissions, campus, fees...",
        "position": "bottom-right",
        "theme_mode": "light"
    }
    status, body, err = request_json(f"{BACKEND_BASE}/api/v1/settings/widget", method="PUT", data=update_payload, headers=auth_headers)
    if status == 200 and body.get("bot_title") == "RT-MSSU University Assistant":
        print(f"  ✓ PUT /api/v1/settings/widget OK (HTTP 200). Successfully saved customized widget configuration.")
        results.append(("PUT /api/v1/settings/widget", True, "Saved configuration"))
    else:
        print(f"  ✗ PUT /api/v1/settings/widget Failed! Status: {status}, Error: {body or err}")
        results.append(("PUT /api/v1/settings/widget", False, f"Status {status}: {body}"))

    # 11. Next.js Frontend Rewrites (Proxy to backend)
    print("\n[11] Testing Next.js Frontend API Proxy (http://localhost:3000/api/v1/analytics/overview)...")
    status, body, err = request_json(f"{FRONTEND_BASE}/api/v1/analytics/overview", headers=auth_headers)
    if status == 200:
        print(f"  ✓ Frontend Proxy OK (HTTP 200). Next.js successfully routes API traffic to FastAPI.")
        results.append(("Proxy GET localhost:3000/api/v1/analytics/overview", True, "Proxy 200 OK"))
    else:
        print(f"  ✗ Frontend Proxy Failed! Status: {status}, Error: {body or err}")
        results.append(("Proxy GET localhost:3000/api/v1/analytics/overview", False, f"Status {status}: {body}"))

    # 11. Frontend Pages Rendering (SSR HTML check)
    print("\n[11] Testing Frontend Admin Pages...")
    pages = [
        ("/", "Workspace / Dashboard"),
        ("/login", "Login Page"),
        ("/conversations", "Conversations & PII"),
        ("/documents", "Document Management"),
        ("/crawler", "Web Crawler"),
        ("/intents", "Intent Analytics"),
        ("/audit", "Security Audit Logs"),
        ("/settings", "Widget Customization")
    ]
    for page, label in pages:
        req = urllib.request.Request(f"{FRONTEND_BASE}{page}")
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                status = resp.status
                html = resp.read().decode("utf-8")
                is_valid = status == 200 and "<html" in html and "RT-MSSU RAG Admin Console" in html
                if is_valid:
                    print(f"  ✓ {label} ({page}) OK (HTTP 200, HTML valid)")
                    results.append((f"Page {page} ({label})", True, "Status 200 OK"))
                else:
                    print(f"  ✗ {label} ({page}) Unexpected response! Status: {status}")
                    results.append((f"Page {page} ({label})", False, f"Status {status}"))
        except Exception as e:
            print(f"  ✗ {label} ({page}) Failed: {e}")
            results.append((f"Page {page} ({label})", False, str(e)))

    print("\n==================================================")
    print("                 SUMMARY RESULTS                  ")
    print("==================================================")
    passed = sum(1 for _, ok, _ in results if ok)
    total = len(results)
    for name, ok, note in results:
        symbol = "✓" if ok else "✗"
        print(f" {symbol} {name.ljust(50)}: {note}")
    print(f"\nFinal Score: {passed}/{total} checks passed ({passed/total*100:.1f}%)")

if __name__ == "__main__":
    test_suite()
