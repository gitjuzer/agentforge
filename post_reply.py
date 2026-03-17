#!/usr/bin/env python3
"""Post an agent reply to chat."""
import sys
import json
import requests

CHAT_URL = "http://localhost:3001/api/chat/messages"

content = sys.argv[1] if len(sys.argv) > 1 else ""
if not content:
    print("ERROR: No content provided")
    sys.exit(1)

payload = {
    "role": "agent",
    "content": content,
    "model": "opus",
    "author_nickname": "AgentForge AI"
}

try:
    resp = requests.post(CHAT_URL, json=payload, timeout=5)
    resp.raise_for_status()
    result = resp.json()
    print(f"OK:{result.get('id', 'unknown')}")
except Exception as e:
    print(f"ERROR:{e}")
    sys.exit(1)
