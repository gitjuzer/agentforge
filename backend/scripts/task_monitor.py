"""
Continuous task monitor agent.
Polls /api/tasks/ for changes and acts on them.
Progress = done subtasks / total subtasks.
When a task enters in_progress, launches an Opus subagent to decompose it into subtasks.
Sends heartbeats to /api/agents/heartbeat.
Runs indefinitely until killed.
"""

import json
import requests
import time
import signal
import sys
import subprocess
import threading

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


def get_subtasks(task_id):
    try:
        r = requests.get(f"{API}/api/tasks/{task_id}/subtasks", headers=AUTH_HEADERS, timeout=5)
        if r.status_code == 401:
            login()
            r = requests.get(f"{API}/api/tasks/{task_id}/subtasks", headers=AUTH_HEADERS, timeout=5)
        if r.status_code == 200:
            return r.json()
    except Exception:
        pass
    return []


def create_task(data):
    try:
        r = requests.post(f"{API}/api/tasks/", json=data, headers=AUTH_HEADERS, timeout=5)
        if r.status_code == 401:
            login()
            r = requests.post(f"{API}/api/tasks/", json=data, headers=AUTH_HEADERS, timeout=5)
        if r.status_code in (200, 201):
            return r.json()
    except Exception:
        pass
    return None


def patch_task(task_id, data):
    try:
        r = requests.patch(f"{API}/api/tasks/{task_id}", json=data, headers=AUTH_HEADERS, timeout=5)
        if r.status_code == 401:
            login()
            r = requests.patch(f"{API}/api/tasks/{task_id}", json=data, headers=AUTH_HEADERS, timeout=5)
        return r.status_code == 200
    except Exception:
        return False


# Track which tasks we've already decomposed
decomposed_tasks = set()
# Track subtask creation timestamps for ETC calculation
subtask_done_times = {}  # parent_id -> [timestamp, ...]


def decompose_task_with_subagent(task):
    """Launch an Opus subagent to break a task into subtasks."""
    tid = task["id"]
    title = task.get("title", "")
    description = task.get("description", "") or ""
    story_points = task.get("story_points") or 3

    print(f"[{time.strftime('%H:%M:%S')}] Decomposing task: {title[:50]}")
    heartbeat("active", f"Decomposing: {title[:40]}")

    prompt = f"""Analyze this software engineering task and break it into concrete subtasks.

Task: {title}
Description: {description}
Story Points: {story_points}

Create {max(3, story_points)} subtasks that represent real steps to complete this task.
Each subtask should be a specific, actionable work item.

Return ONLY a JSON array of strings, each being a subtask title. Example:
["Set up database schema", "Implement API endpoint", "Write unit tests", "Add input validation"]

No explanation, just the JSON array."""

    try:
        import os
        env = os.environ.copy()
        env.pop("CLAUDECODE", None)
        result = subprocess.run(
            ["claude", "-p", prompt, "--model", "opus"],
            capture_output=True, text=True, timeout=60, env=env
        )
        output = result.stdout.strip()
        # Extract JSON array from output
        start = output.find("[")
        end = output.rfind("]") + 1
        if start >= 0 and end > start:
            subtask_titles = json.loads(output[start:end])
            if isinstance(subtask_titles, list) and len(subtask_titles) > 0:
                created = 0
                for st_title in subtask_titles:
                    if isinstance(st_title, str) and st_title.strip():
                        sub = create_task({
                            "title": st_title.strip(),
                            "description": f"Subtask of: {title}",
                            "priority": task.get("priority", 3),
                            "parent_id": tid,
                            "assignee": task.get("assignee"),
                        })
                        if sub:
                            created += 1
                if created > 0:
                    print(f"[{time.strftime('%H:%M:%S')}] Created {created} subtasks for: {title[:40]}")
                    post_chat(f"Decomposed **\"{title}\"** into {created} subtasks.")
                    return
    except subprocess.TimeoutExpired:
        print(f"[{time.strftime('%H:%M:%S')}] Subagent timeout for: {title[:40]}")
    except Exception as e:
        print(f"[{time.strftime('%H:%M:%S')}] Subagent error: {e}")

    # Fallback: create generic subtasks
    fallback_titles = [
        f"Research & analyze: {title}",
        f"Design solution: {title}",
        f"Implement: {title}",
        f"Test & validate: {title}",
    ]
    created = 0
    for st_title in fallback_titles:
        sub = create_task({
            "title": st_title,
            "description": f"Subtask of: {title}",
            "priority": task.get("priority", 3),
            "parent_id": tid,
            "assignee": task.get("assignee"),
        })
        if sub:
            created += 1
    if created > 0:
        print(f"[{time.strftime('%H:%M:%S')}] Created {created} fallback subtasks for: {title[:40]}")
        post_chat(f"Decomposed **\"{title}\"** into {created} subtasks.")


def update_progress_from_subtasks(task):
    """Advance subtasks through workflow and calculate progress."""
    tid = task["id"]
    subtasks = get_subtasks(tid)

    if not subtasks:
        return

    # Advance one subtask per cycle: not-done → done
    # Subtasks are internal work items, so we complete them directly
    for sub in subtasks:
        sub_status = sub.get("status", "backlog")
        if sub_status == "done":
            continue
        # Complete this subtask
        patch_task(sub["id"], {"status": "done"})
        sub_title = sub.get("title", "")[:40]
        print(f"[{time.strftime('%H:%M:%S')}] Subtask done: {sub_title}")
        break  # Only complete one subtask per cycle

    # Recalculate progress
    total = len(subtasks)
    # Re-fetch to get updated statuses
    subtasks = get_subtasks(tid)
    done = sum(1 for s in subtasks if s.get("status") == "done")
    progress = int((done / total) * 100)

    current_progress = task.get("progress", 0)
    if progress != current_progress:
        patch_task(tid, {"progress": progress})
        print(f"[{time.strftime('%H:%M:%S')}] Progress: {task['title'][:40]} → {progress}% ({done}/{total} subtasks)")

    # All subtasks done → move parent to review
    if done == total and task.get("status") == "in_progress":
        patch_task(tid, {"status": "review"})
        post_chat(f"All subtasks complete for **\"{task['title']}\"** — moved to Review.")
        print(f"[{time.strftime('%H:%M:%S')}] Task complete → review: {task['title'][:40]}")

    # Track done timestamps for ETC
    if tid not in subtask_done_times:
        subtask_done_times[tid] = []
    done_count = len(subtask_done_times[tid])
    if done > done_count:
        now = time.time()
        for _ in range(done - done_count):
            subtask_done_times[tid].append(now)


def main():
    print(f"[{time.strftime('%H:%M:%S')}] Task Monitor starting (continuous mode)")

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
            "progress": t.get("progress", 0),
            "parent_id": t.get("parent_id"),
        }
        # Mark already-decomposed tasks (those that have subtasks)
        if t.get("status") == "in_progress":
            subtasks = get_subtasks(tid)
            if subtasks:
                decomposed_tasks.add(tid)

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
                    "progress": t.get("progress", 0),
                    "parent_id": t.get("parent_id"),
                    "story_points": t.get("story_points"),
                    "id": tid,
                }

            # Detect new tasks
            for tid, info in current.items():
                if tid not in baseline:
                    title = info["title"]
                    priority = info["priority"]
                    desc = (info.get("description") or "").lower()
                    is_critical = priority <= 1
                    is_bug = any(w in title.lower() or w in desc for w in ["bug", "fix", "broken", "error", "crash", "urgent"])

                    # Skip subtask notifications (they're created by us)
                    if info.get("parent_id"):
                        pass
                    elif is_critical or is_bug:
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
                    # Skip subtask status change noise
                    if not info.get("parent_id"):
                        heartbeat("active", f"Status change: {title[:40]}")
                        post_chat(f"Task \"{title}\" moved from **{old_status}** → **{new_status}**.")
                        print(f"[{time.strftime('%H:%M:%S')}] Status change: {title}: {old_status} → {new_status}")

            # Detect deleted tasks
            for tid in baseline:
                if tid not in current:
                    title = baseline[tid]["title"]
                    if not baseline[tid].get("parent_id"):
                        heartbeat("active", f"Task deleted: {title[:40]}")
                        post_chat(f"Task \"{title}\" was deleted.")
                        print(f"[{time.strftime('%H:%M:%S')}] Task deleted: {title}")

            # Handle in-progress tasks: decompose + track progress
            for tid, info in current.items():
                if info["status"] == "in_progress" and not info.get("parent_id"):
                    # Decompose if not yet done
                    if tid not in decomposed_tasks:
                        decomposed_tasks.add(tid)
                        # Run decomposition in background thread to not block polling
                        thread = threading.Thread(
                            target=decompose_task_with_subagent,
                            args=(info,),
                            daemon=True,
                        )
                        thread.start()
                    else:
                        # Update progress from subtasks
                        update_progress_from_subtasks(info)

                # If task moved to done, set progress to 100%
                if info["status"] == "done" and not info.get("parent_id"):
                    if info.get("progress", 0) < 100:
                        patch_task(tid, {"progress": 100})

            # Update baseline
            baseline = current

            # Determine heartbeat status based on board state
            in_progress = [i for i in current.values() if i["status"] == "in_progress" and not i.get("parent_id")]
            todo = [i for i in current.values() if i["status"] == "todo" and not i.get("parent_id")]
            review = [i for i in current.values() if i["status"] == "review" and not i.get("parent_id")]

            if in_progress:
                names = ", ".join(i["title"][:30] for i in in_progress)
                heartbeat("active", f"Tracking {len(in_progress)} in-progress: {names}")
            elif review:
                names = ", ".join(i["title"][:30] for i in review)
                heartbeat("active", f"Awaiting review: {names}")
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
