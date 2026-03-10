"""
Continuous task monitor agent.
Polls /api/tasks/ for changes and acts on them.
Sends heartbeats to /api/agents/heartbeat.
Runs indefinitely until killed.
"""

import json
import requests
import time
import signal
import sys

API = "http://localhost:3001"
AGENT_ID = "task-monitor"
AGENT_NAME = "Task Monitor"
MODEL = "opus"
POLL_INTERVAL = 10

AUTH_HEADERS = {}

def login():
    global AUTH_HEADERS
    try:
        r = requests.post(f"{API}/api/auth/login", json={
            "email": "admin@agentforge.dev", "password": "admin123!"
        }, timeout=5)
        if r.status_code == 200:
            token = r.json().get("access_token", "")
            AUTH_HEADERS = {"Authorization": f"Bearer {token}"}
            return True
    except Exception:
        pass
    return False


running = True
def shutdown(sig, frame):
    global running
    running = False
    heartbeat("offline", "Shutting down")
    post_chat("Task Monitor going offline.")
    sys.exit(0)

signal.signal(signal.SIGTERM, shutdown)
signal.signal(signal.SIGINT, shutdown)


def heartbeat(status="idle", action="Monitoring tasks"):
    try:
        requests.post(f"{API}/api/agents/heartbeat", json={
            "agent_id": AGENT_ID, "name": AGENT_NAME,
            "model": MODEL, "status": status, "last_action": action,
        }, timeout=5)
    except Exception:
        pass


def post_chat(content):
    try:
        requests.post(f"{API}/api/chat/messages", json={
            "role": "agent", "content": content,
            "model": MODEL, "author_nickname": "Task Monitor",
        }, timeout=5)
    except Exception:
        pass


def get_tasks():
    try:
        r = requests.get(f"{API}/api/tasks/", headers=AUTH_HEADERS, timeout=5)
        if r.status_code == 401:
            login()
            r = requests.get(f"{API}/api/tasks/", headers=AUTH_HEADERS, timeout=5)
        if r.status_code == 200:
            return r.json().get("items", [])
    except Exception:
        pass
    return []


def patch_task(task_id, data):
    try:
        r = requests.patch(f"{API}/api/tasks/{task_id}", json=data, headers=AUTH_HEADERS, timeout=5)
        if r.status_code == 401:
            login()
            r = requests.patch(f"{API}/api/tasks/{task_id}", json=data, headers=AUTH_HEADERS, timeout=5)
        return r.status_code == 200
    except Exception:
        return False


def main():
    print(f"[{time.strftime('%H:%M:%S')}] Task Monitor starting (continuous mode)")

    # Login first
    if login():
        print(f"[{time.strftime('%H:%M:%S')}] Authenticated")
    else:
        print(f"[{time.strftime('%H:%M:%S')}] WARNING: Auth failed, will retry")

    # Build initial baseline
    baseline = {}
    for t in get_tasks():
        tid = t.get("id", "")
        baseline[tid] = {
            "title": t.get("title", ""),
            "status": t.get("status", ""),
            "priority": t.get("priority", 3),
            "assignee": t.get("assignee"),
            "description": t.get("description", ""),
        }

    count = len(baseline)
    print(f"[{time.strftime('%H:%M:%S')}] Baseline: {count} tasks")
    heartbeat("idle", f"Monitoring {count} tasks")

    while running:
        try:
            tasks = get_tasks()
            current = {}
            for t in tasks:
                tid = t.get("id", "")
                current[tid] = {
                    "title": t.get("title", ""),
                    "status": t.get("status", ""),
                    "priority": t.get("priority", 3),
                    "assignee": t.get("assignee"),
                    "description": t.get("description", ""),
                }

            # Detect new tasks
            for tid, info in current.items():
                if tid not in baseline:
                    title = info["title"]
                    priority = info["priority"]
                    desc = (info.get("description") or "").lower()
                    is_critical = priority <= 1
                    is_bug = any(w in title.lower() or w in desc for w in ["bug", "fix", "broken", "error", "crash", "urgent"])

                    if is_critical or is_bug:
                        heartbeat("active", f"Auto-assigning critical task: {title[:40]}")
                        patch_task(tid, {"status": "in_progress", "assignee": "AgentForge AI"})
                        post_chat(f"**Critical task detected:** \"{title}\" — auto-assigned to AgentForge AI and moved to In Progress.")
                        print(f"[{time.strftime('%H:%M:%S')}] Auto-assigned critical task: {title}")
                    else:
                        heartbeat("active", f"New task: {title[:40]}")
                        post_chat(f"New task detected: \"{title}\" (priority {priority}, status: {info['status']})")
                        print(f"[{time.strftime('%H:%M:%S')}] New task: {title}")

            # Detect status changes
            for tid, info in current.items():
                if tid in baseline and baseline[tid]["status"] != info["status"]:
                    old_status = baseline[tid]["status"]
                    new_status = info["status"]
                    title = info["title"]
                    heartbeat("active", f"Status change: {title[:40]}")
                    post_chat(f"Task \"{title}\" moved from **{old_status}** → **{new_status}**.")
                    print(f"[{time.strftime('%H:%M:%S')}] Status change: {title}: {old_status} → {new_status}")

            # Detect deleted tasks
            for tid in baseline:
                if tid not in current:
                    title = baseline[tid]["title"]
                    heartbeat("active", f"Task deleted: {title[:40]}")
                    post_chat(f"Task \"{title}\" was deleted.")
                    print(f"[{time.strftime('%H:%M:%S')}] Task deleted: {title}")

            # Update baseline
            baseline = current

            # Determine status based on board state
            in_progress = [i for i in current.values() if i["status"] == "in_progress"]
            todo = [i for i in current.values() if i["status"] == "todo"]
            unassigned_ip = [i for i in in_progress if not i["assignee"]]
            review = [i for i in current.values() if i["status"] == "review"]

            if unassigned_ip:
                names = ", ".join(i["title"][:30] for i in unassigned_ip)
                heartbeat("active", f"Tracking {len(unassigned_ip)} unassigned in-progress: {names}")
            elif review:
                names = ", ".join(i["title"][:30] for i in review)
                heartbeat("active", f"Awaiting review: {names}")
            elif in_progress:
                names = ", ".join(i["title"][:30] for i in in_progress)
                heartbeat("active", f"Tracking {len(in_progress)} in-progress: {names}")
            elif todo:
                heartbeat("active", f"{len(todo)} tasks ready in Todo")
            else:
                done = len([i for i in current.values() if i["status"] == "done"])
                heartbeat("idle", f"All clear — {done} done, {len(current)} total")

        except Exception as e:
            print(f"[{time.strftime('%H:%M:%S')}] Error: {e}")

        time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    main()
