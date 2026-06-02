#!/usr/bin/env python3
"""Script to verify that all DEI RAG local services (PostgreSQL, Qdrant, TEI, LLMs) are up and running."""

import sys
import socket
import json
import urllib.request
import urllib.error

# Port mapping
SERVICES = {
    "PostgreSQL": ("127.0.0.1", 5432, "Relational DB"),
    "Qdrant": ("127.0.0.1", 6333, "Vector DB API"),
    "TEI Embeddings": ("127.0.0.1", 8081, "Text to Vector"),
    "TEI Reranker": ("127.0.0.1", 8082, "Cross-Encoder Relevance"),
    "LLM Qwen (vLLM)": ("127.0.0.1", 8800, "Low-Latency Public LLM"),
    "LLM Llama 3.3 (vLLM)": ("127.0.0.1", 8801, "Deep Reasoning Academic LLM"),
}


def check_port(host: str, port: int) -> bool:
    """Check if a TCP port is open and listening."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(2.0)
        try:
            s.connect((host, port))
            return True
        except (socket.timeout, ConnectionRefusedError):
            return False


def test_http_endpoint(name: str, url: str, method: str = "GET", payload: dict = None, headers: dict = None, timeout: float = 5.0) -> tuple:
    """Test an HTTP service endpoint and return success and snippet of response."""
    data = None
    if payload:
        data = json.dumps(payload).encode("utf-8")
    
    req = urllib.request.Request(url, data=data, method=method)
    if headers:
        for k, v in headers.items():
            req.add_header(k, v)
    if payload and not (headers and "Content-Type" in headers):
        req.add_header("Content-Type", "application/json")

    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            res_data = response.read().decode("utf-8")
            # Parse or shorten response snippet
            try:
                parsed = json.loads(res_data)
                snippet = json.dumps(parsed)[:120] + "..."
            except json.JSONDecodeError:
                snippet = res_data[:120] + "..."
            return True, f"HTTP {response.status} - {snippet}"
    except urllib.error.HTTPError as e:
        try:
            err_body = e.read().decode("utf-8")
            return False, f"HTTP Error {e.code}: {e.reason} - {err_body[:100]}"
        except Exception:
            return False, f"HTTP Error {e.code}: {e.reason}"
    except urllib.error.URLError as e:
        return False, f"URL Connection Error: {e.reason}"
    except Exception as e:
        return False, f"Error: {str(e)}"


def main():
    print("=" * 65)
    print("      DEI CAMPUS PULSE RAG LOCAL SERVICES DIAGNOSTICS")
    print("=" * 65)
    
    failed_services = []

    # 1. Check socket ports
    print("\n--- 1. Port Availability Checks ---")
    for name, (host, port, desc) in SERVICES.items():
        is_open = check_port(host, port)
        status = "✅ OPEN" if is_open else "❌ CLOSED / UNREACHABLE"
        print(f"[{name:<20}] Port {port:>4} ({desc:<26}): {status}")
        if not is_open:
            failed_services.append(name)

    # 2. Check HTTP API details for Qdrant
    print("\n--- 2. Qdrant Vector DB Verification ---")
    if "Qdrant" not in failed_services:
        ok, res = test_http_endpoint("Qdrant Dashboard", "http://127.0.0.1:6333/dashboard")
        print(f"Qdrant Root Check: {'✅' if ok else '⚠️'} {res}")
        ok, res = test_http_endpoint("Qdrant Collections", "http://127.0.0.1:6333/collections")
        print(f"Collections Check: {'✅' if ok else '⚠️'} {res}")
    else:
        print("Skipping Qdrant checks since port is closed.")

    # 3. Check TEI Embeddings Server
    print("\n--- 3. TEI Embeddings Server Verification ---")
    if "TEI Embeddings" not in failed_services:
        # TEI expects list of strings in inputs payload
        payload = {"inputs": ["Test string for vector embeddings generation."]}
        ok, res = test_http_endpoint("TEI Embeddings", "http://127.0.0.1:8081/embed", "POST", payload)
        print(f"Embeddings Output Check: {'✅' if ok else '❌'} {res}")
    else:
        print("Skipping TEI Embeddings checks.")

    # 4. Check TEI Reranker Server
    print("\n--- 4. TEI Reranker Server Verification ---")
    if "TEI Reranker" not in failed_services:
        payload = {
            "query": "admission requirements",
            "texts": ["Dayalbagh Educational Institute prospectus details admission", "Class schedule rules and exams"]
        }
        ok, res = test_http_endpoint("TEI Reranker", "http://127.0.0.1:8082/rerank", "POST", payload)
        print(f"Reranker Relevance Check: {'✅' if ok else '❌'} {res}")
    else:
        print("Skipping TEI Reranker checks.")

    # 5. Check LLM Qwen (vLLM Port 8800)
    print("\n--- 5. LLM Qwen (Port 8800) Verification ---")
    if "LLM Qwen (vLLM)" not in failed_services:
        payload = {
            "model": "Qwen/Qwen2.5-14B-Instruct",
            "messages": [{"role": "user", "content": "Say 'DEI RAG Ready!'"}],
            "max_tokens": 10
        }
        ok, res = test_http_endpoint("Qwen Chat", "http://127.0.0.1:8800/v1/chat/completions", "POST", payload)
        print(f"Qwen Completion Check: {'✅' if ok else '❌'} {res}")
    else:
        print("Skipping LLM Qwen checks.")

    # 6. Check LLM Llama (vLLM Port 8801)
    print("\n--- 6. LLM Llama (Port 8801) Verification ---")
    if "LLM Llama 3.3 (vLLM)" not in failed_services:
        ok, model_res = test_http_endpoint("Llama Models", "http://127.0.0.1:8801/v1/models")
        print(f"Llama Model List Check: {'✅' if ok else '❌'} {model_res}")
        
        # Test completion using the correct model ID and a 30s timeout
        payload = {
            "model": "sha256-4824460d29f2058aaf6e1118a63a7a197a09bed509f0e7d4e2efb1ee273b447d",
            "messages": [{"role": "user", "content": "Say 'Llama Ready!'"}],
            "max_tokens": 10
        }
        ok, res = test_http_endpoint("Llama Chat", "http://127.0.0.1:8801/v1/chat/completions", "POST", payload, timeout=30.0)
        print(f"Llama Completion Check: {'✅' if ok else '❌'} {res}")
    else:
        print("Skipping LLM Llama checks.")

    print("\n" + "=" * 65)
    if failed_services:
        print(f"⚠️  DIAGNOSTICS COMPLETED with {len(failed_services)} unreachable services: {', '.join(failed_services)}")
        sys.exit(1)
    else:
        print("✅ ALL SERVICES ONLINE AND RESPONDING SUCCESSFULLY!")
        sys.exit(0)


if __name__ == "__main__":
    main()
