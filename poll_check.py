#!/usr/bin/env python3
"""Check for new user messages since a given message ID."""
import sys
import json
import requests

CHAT_URL = "http://localhost:3001/api/chat/messages"
last_seen_id = sys.argv[1] if len(sys.argv) > 1 else ""

try:
    resp = requests.get(CHAT_URL, timeout=5)
    resp.raise_for_status()
    items = resp.json().get("items", [])

    if not items:
        print("NONE")
        sys.exit(0)

    if not last_seen_id:
        # First run - just return the last ID
        print(f"LAST_ID:{items[-1]['id']}")
        sys.exit(0)

    # Find messages after last_seen_id that are from users
    found = False
    new_messages = []
    for item in items:
        if found and item["role"] == "user":
            new_messages.append(item)
        if item["id"] == last_seen_id:
            found = True

    if new_messages:
        for msg in new_messages:
            nick = msg.get("author_nickname", "Unknown")
            print(f"NEW:{msg['id']}|{nick}|{msg['content']}")
    else:
        # Return the latest ID we've seen
        print(f"LAST_ID:{items[-1]['id']}")

except Exception as e:
    print(f"ERROR:{e}", file=sys.stderr)
    print("NONE")
