#!/usr/bin/env python3
"""Script to test the API chat response for B.Tech branches."""

import json
import httpx

def main():
    url = "http://localhost:8010/api/chat/query"
    query = "Which branches of engineering (B.Tech) can one pursue at Dayalbagh Educational Institute?"
    
    payload = {
        "query": query,
        "session_id": "test-session-12345",
        "persona": "default"
    }
    
    print(f"Sending query to {url}...")
    print(f"Query: '{query}'\n")
    
    try:
        # We read the streaming response
        with httpx.stream("POST", url, json=payload, timeout=60.0) as r:
            if r.status_code != 200:
                print(f"Error status code: {r.status_code}")
                print(r.read().decode())
                return
                
            print("--- STREAM START ---")
            citations = []
            tokens = []
            
            for line in r.iter_lines():
                if not line:
                    continue
                if line.startswith("data:"):
                    data_str = line[5:].strip()
                    if data_str == "[DONE]":
                        break
                    
                    try:
                        data = json.loads(data_str)
                        if "citations" in data:
                            citations = data["citations"]
                        elif "token" in data:
                            token = data["token"]
                            print(token, end="", flush=True)
                            tokens.append(token)
                        elif "error" in data:
                            print(f"\n[Error from stream]: {data['error']}")
                    except Exception as e:
                        pass
                        
            print("\n--- STREAM END ---\n")
            print("Citations retrieved:")
            for idx, cit in enumerate(citations):
                print(f"[{idx+1}] File: {cit['filename']} | Page: {cit['page_num']} | Type: {cit['source_type']} | Score: {cit['score']:.4f}")
                
    except Exception as e:
        print("Exception:", e)

if __name__ == "__main__":
    main()
