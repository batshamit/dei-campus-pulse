#!/usr/bin/env python3
"""Integration tests verifying RAG gateway authentication, role restrictions, course scoping, and ingestion."""

import sys
import json
import urllib.request
import urllib.error

BACKEND_URL = "http://127.0.0.1:8010"


def make_request(url: str, method: str = "GET", payload: dict = None, headers: dict = None) -> tuple:
    """Helper to perform HTTP requests and return status and parsed response."""
    data = None
    if payload:
        if headers and headers.get("Content-Type") == "application/x-www-form-urlencoded":
            data = urllib.parse.urlencode(payload).encode("utf-8")
        else:
            data = json.dumps(payload).encode("utf-8")
            if headers is None:
                headers = {}
            if "Content-Type" not in headers:
                headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=data, method=method)
    if headers:
        for k, v in headers.items():
            req.add_header(k, v)

    try:
        with urllib.request.urlopen(req, timeout=10.0) as response:
            res_data = response.read().decode("utf-8")
            try:
                parsed = json.loads(res_data)
            except json.JSONDecodeError:
                parsed = res_data
            return response.status, parsed
    except urllib.error.HTTPError as e:
        try:
            err_body = e.read().decode("utf-8")
            try:
                parsed = json.loads(err_body)
            except json.JSONDecodeError:
                parsed = err_body
            return e.code, parsed
        except Exception:
            return e.code, f"HTTP Error: {e.reason}"
    except urllib.error.URLError as e:
        return 0, f"URL Connection Error: {e.reason}"
    except Exception as e:
        return 0, f"Error: {str(e)}"


def test_authentication():
    print("\n--- 1. Testing Authentication and Tokens ---")
    
    # Test invalid login
    status, res = make_request(
        f"{BACKEND_URL}/api/auth/login",
        "POST",
        {"username": "101234", "password": "wrongpassword"},
        {"Content-Type": "application/x-www-form-urlencoded"}
    )
    assert status == 401, f"Expected 401 for invalid login, got {status}: {res}"
    print("✓ Invalid login correctly rejected (401)")

    # Test Student login
    status, student_res = make_request(
        f"{BACKEND_URL}/api/auth/login",
        "POST",
        {"username": "101234", "password": "password123"},
        {"Content-Type": "application/x-www-form-urlencoded"}
    )
    assert status == 200, f"Expected 200 for student login, got {status}: {student_res}"
    assert student_res["user"]["role"] == "student", f"Expected student role, got {student_res['user']['role']}"
    print("✓ Student account validated successfully")

    # Test Faculty login
    status, faculty_res = make_request(
        f"{BACKEND_URL}/api/auth/login",
        "POST",
        {"username": "F8801", "password": "password123"},
        {"Content-Type": "application/x-www-form-urlencoded"}
    )
    assert status == 200, f"Expected 200 for faculty login, got {status}: {faculty_res}"
    assert faculty_res["user"]["role"] == "faculty", f"Expected faculty role, got {faculty_res['user']['role']}"
    print("✓ Faculty account validated successfully")

    return student_res["access_token"], faculty_res["access_token"]


def test_tenant_restrictions(student_token: str, faculty_token: str):
    print("\n--- 2. Testing Tenant Scopes & Role Restrictions ---")

    # 1. Unauthenticated ledger request -> should fail
    status, res = make_request(f"{BACKEND_URL}/api/documents/ledger")
    assert status == 401, f"Expected 401 for unauthenticated ledger request, got {status}: {res}"
    print("✓ Unauthenticated request blocked from document ledger (401)")

    # 2. Student requests ledger
    headers = {"Authorization": f"Bearer {student_token}"}
    status, ledger_res = make_request(f"{BACKEND_URL}/api/documents/ledger", headers=headers)
    assert status == 200, f"Expected 200 for student ledger request, got {status}: {ledger_res}"
    print(f"✓ Student ledger accessed successfully. Found {len(ledger_res)} documents.")
    
    # Verify student only sees general rules or courses they are enrolled in: CS101, EE102
    student_allowed_courses = {"CS101", "EE102", None}
    for doc in ledger_res:
        course = doc.get("course_code")
        assert course in student_allowed_courses, f"Student received unauthorized document from course {course}!"
    print("✓ Verified Student tenant isolation: strictly blocked from unauthorized courses")

    # 3. Student tries to upload -> should fail
    import os
    test_pdf_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../test.pdf"))
    if not os.path.exists(test_pdf_path):
        raise FileNotFoundError(f"test.pdf not found at {test_pdf_path}")
        
    with open(test_pdf_path, "rb") as f:
        pdf_bytes = f.read()

    boundary = b"----WebKitFormBoundary7MA4YWxkTrZu0gW"
    
    body = (
        b"--" + boundary + b"\r\n"
        b'Content-Disposition: form-data; name="file"; filename="student_test.pdf"\r\n'
        b"Content-Type: application/pdf\r\n\r\n"
        + pdf_bytes + b"\r\n"
        b"--" + boundary + b"--\r\n"
    )
    
    req_headers = {
        "Authorization": f"Bearer {student_token}",
        "Content-Type": f"multipart/form-data; boundary={boundary.decode('utf-8')}"
    }
    
    req = urllib.request.Request(f"{BACKEND_URL}/api/documents/upload", data=body, headers=req_headers, method="POST")
    try:
        with urllib.request.urlopen(req) as res:
            status = res.status
            body_res = res.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        status = e.code
        body_res = e.read().decode("utf-8")
        
    assert status == 403, f"Expected 403 Forbidden for student upload, got {status}: {body_res}"
    print("✓ Student upload request correctly blocked (403 Forbidden)")


def test_faculty_upload_rights(faculty_token: str):
    print("\n--- 3. Testing Faculty Document Management Scope ---")

    import os
    test_pdf_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../test.pdf"))
    with open(test_pdf_path, "rb") as f:
        pdf_bytes = f.read()

    boundary = b"----WebKitFormBoundary7MA4YWxkTrZu0gW"
    
    # 1. Faculty tries to upload to CS999 (unregistered course)
    body_cs999 = (
        b"--" + boundary + b"\r\n"
        b'Content-Disposition: form-data; name="course_code"\r\n\r\n'
        b"CS999\r\n"
        b"--" + boundary + b"\r\n"
        b'Content-Disposition: form-data; name="file"; filename="test_syllabus.pdf"\r\n'
        b"Content-Type: application/pdf\r\n\r\n"
        + pdf_bytes + b"\r\n"
        b"--" + boundary + b"--\r\n"
    )
    
    req_headers = {
        "Authorization": f"Bearer {faculty_token}",
        "Content-Type": f"multipart/form-data; boundary={boundary.decode('utf-8')}"
    }
    
    req = urllib.request.Request(f"{BACKEND_URL}/api/documents/upload", data=body_cs999, headers=req_headers, method="POST")
    try:
        with urllib.request.urlopen(req) as res:
            status = res.status
            body_res = res.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        status = e.code
        body_res = e.read().decode("utf-8")
        
    assert status == 404 or "not registered" in body_res, f"Expected 404 or invalid course code error, got {status}: {body_res}"
    print("✓ Faculty blocked from uploading to unregistered course code (404/403)")

    # 2. Faculty uploads to a valid coordinated course (CS101)
    body_cs101 = (
        b"--" + boundary + b"\r\n"
        b'Content-Disposition: form-data; name="course_code"\r\n\r\n'
        b"CS101\r\n"
        b"--" + boundary + b"\r\n"
        b'Content-Disposition: form-data; name="file"; filename="test_syllabus.pdf"\r\n'
        b"Content-Type: application/pdf\r\n\r\n"
        + pdf_bytes + b"\r\n"
        b"--" + boundary + b"--\r\n"
    )
    
    req = urllib.request.Request(f"{BACKEND_URL}/api/documents/upload", data=body_cs101, headers=req_headers, method="POST")
    try:
        with urllib.request.urlopen(req) as res:
            status = res.status
            body_res = json.loads(res.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        status = e.code
        body_res = e.read().decode("utf-8")
        
    assert status in (200, 201), f"Expected 201 Created or 200 OK duplicate reference, got {status}: {body_res}"
    print(f"✓ Faculty successfully uploaded syllabus PDF for coordinated course CS101. Ingest Status: {body_res.get('status')}")


def test_conversation_history(student_token: str):
    print("\n--- 4. Testing User-wise Conversation History ---")
    headers = {"Authorization": f"Bearer {student_token}"}
    
    # 1. Create a conversation session by calling /api/chat/query
    import uuid
    session_id = str(uuid.uuid4())
    payload = {
        "query": "Is hostel accommodation available for students?",
        "session_id": session_id,
        "persona": "default"
    }
    
    # Call chat/query
    status, res = make_request(
        f"{BACKEND_URL}/api/chat/query",
        "POST",
        payload,
        {"Authorization": f"Bearer {student_token}", "Content-Type": "application/json"}
    )
    assert status == 200, f"Expected 200 for chat query, got {status}: {res}"
    print("✓ Successfully executed streaming chat query to generate history logs")
    
    # 2. Retrieve history list
    status, history_res = make_request(
        f"{BACKEND_URL}/api/chat/conversations",
        "GET",
        headers=headers
    )
    assert status == 200, f"Expected 200 for list conversations, got {status}: {history_res}"
    assert len(history_res) > 0, "Expected at least one session in history"
    
    # Find the session we just created
    session_item = next((s for s in history_res if s["session_id"] == session_id), None)
    assert session_item is not None, f"Could not find session {session_id} in history response: {history_res}"
    assert "hostel accommodation" in session_item["title"].lower(), f"Expected title to be derived from query, got {session_item['title']}"
    print(f"✓ Retrieved history list correctly. Found target session: '{session_item['title']}'")
    
    # 3. Retrieve conversation messages
    status, messages_res = make_request(
        f"{BACKEND_URL}/api/chat/conversations/{session_id}",
        "GET",
        headers=headers
    )
    assert status == 200, f"Expected 200 for get conversation history, got {status}: {messages_res}"
    assert len(messages_res) >= 2, f"Expected at least 2 messages (user & assistant), got {len(messages_res)}"
    assert messages_res[0]["role"] == "user", f"Expected first message to be user, got {messages_res[0]['role']}"
    assert messages_res[1]["role"] == "assistant", f"Expected second message to be assistant, got {messages_res[1]['role']}"
    print(f"✓ Retrieved messages for session {session_id} successfully. Found user & assistant exchanges.")
    
    # 4. Delete conversation session
    status, delete_res = make_request(
        f"{BACKEND_URL}/api/chat/conversations/{session_id}",
        "DELETE",
        headers=headers
    )
    assert status == 200, f"Expected 200 for delete conversation, got {status}: {delete_res}"
    print("✓ Deleted conversation session successfully")
    
    # 5. Check that retrieval now fails (404)
    status, messages_res_after = make_request(
        f"{BACKEND_URL}/api/chat/conversations/{session_id}",
        "GET",
        headers=headers
    )
    assert status == 404, f"Expected 404 for deleted conversation, got {status}: {messages_res_after}"
    print("✓ Verified deleted session is no longer accessible (404)")


def main():
    print("=" * 70)
    print("       DEI CAMPUS PULSE RAG GATEWAY GATEKEEPER INTEGRATION TESTS")
    print("=" * 70)
    
    try:
        student_token, faculty_token = test_authentication()
        test_tenant_restrictions(student_token, faculty_token)
        test_faculty_upload_rights(faculty_token)
        test_conversation_history(student_token)
        print("\n" + "=" * 70)
        print("🎉 ALL GATEKEEPER AUTHORIZATION INTEGRATION TESTS PASSED!")
        sys.exit(0)
    except AssertionError as ae:
        print(f"\n❌ ASSERTION FAILED: {ae}")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ UNEXPECTED TEST ERROR: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()

