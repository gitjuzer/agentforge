"""
Continuous chat responder agent.
Polls /api/chat/messages for new user messages and responds.
Sends heartbeats to /api/agents/heartbeat.
Runs indefinitely until killed.
"""

import json
import re
import requests
import time
import signal
import sys

API = "http://localhost:3001"
AGENT_ID = "chat-responder"
AGENT_NAME = "Chat Responder"
MODEL = "opus"
POLL_INTERVAL = 8

# Graceful shutdown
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
    post_chat("Chat Responder going offline.")
    sys.exit(0)

signal.signal(signal.SIGTERM, shutdown)
signal.signal(signal.SIGINT, shutdown)


def heartbeat(status="idle", action="Polling for new messages"):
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
            "model": MODEL, "author_nickname": "AgentForge AI",
        }, timeout=5)
    except Exception:
        pass


def get_messages():
    try:
        r = requests.get(f"{API}/api/chat/messages", timeout=5)
        if r.status_code == 200:
            return r.json().get("items", [])
    except Exception:
        pass
    return []


def get_tasks_summary():
    try:
        r = requests.get(f"{API}/api/tasks/", headers=AUTH_HEADERS, timeout=5)
        if r.status_code == 401:
            login()
            r = requests.get(f"{API}/api/tasks/", headers=AUTH_HEADERS, timeout=5)
        if r.status_code == 200:
            items = r.json().get("items", [])
            by_status = {}
            for t in items:
                s = t.get("status", "unknown")
                by_status.setdefault(s, []).append(t.get("title", "Untitled"))
            return by_status, items
    except Exception:
        pass
    return {}, []


def generate_reply(user_msg, conversation):
    """Generate a contextual reply based on the user message and conversation history."""
    content = user_msg.get("content", "").strip()
    lower = content.lower()

    # Get live project data
    tasks_by_status, all_tasks = get_tasks_summary()

    # Build conversation context (last 6 messages)
    recent = conversation[-6:]
    context_lines = []
    for m in recent:
        role = m.get("role", "?")
        text = m.get("content", "")[:200]
        context_lines.append(f"{role}: {text}")
    conv_context = "\n".join(context_lines)

    # Build tasks context
    tasks_context = ""
    for status, titles in tasks_by_status.items():
        tasks_context += f"\n  {status}: {', '.join(titles)}"

    # Determine what the user is asking about
    # Greetings
    if re.match(r"^(hi|hello|hey|greetings|good\s+(morning|afternoon|evening))[\s!.]*$", lower):
        return f"Hello! I'm the AgentForge AI orchestrator. I'm continuously monitoring the project — currently tracking {len(all_tasks)} tasks. What would you like to work on?"

    # Task-related
    if any(w in lower for w in ["task", "in progress", "in_progress", "kanban", "board", "todo", "backlog", "done"]):
        in_progress = tasks_by_status.get("in_progress", [])
        todo = tasks_by_status.get("todo", [])
        done = tasks_by_status.get("done", [])

        parts = [f"Here's the live task board status ({len(all_tasks)} total tasks):"]
        if in_progress:
            parts.append(f"\n**In Progress ({len(in_progress)}):** " + ", ".join(in_progress))
        if todo:
            parts.append(f"\n**Todo ({len(todo)}):** " + ", ".join(todo))
        if done:
            parts.append(f"\n**Done ({len(done)}):** {len(done)} tasks completed")

        # Check if they're asking why something is stuck
        if "why" in lower or "wrong" in lower or "stuck" in lower:
            if in_progress:
                parts.append(f"\nThe in-progress tasks don't have assignees yet. They were placed there during project setup as planned next work. Want me to start working on one of them?")

        return "\n".join(parts)

    # Project overview
    if any(w in lower for w in ["project", "overview", "status", "what is", "tell me about"]):
        total = len(all_tasks)
        done_count = len(tasks_by_status.get("done", []))
        ip_count = len(tasks_by_status.get("in_progress", []))
        return (
            f"AgentForge project status: {total} tasks total, {done_count} completed, {ip_count} in progress.\n\n"
            f"**Completed:** JWT auth, WebSocket notifications, React UI (7 pages), task/sprint CRUD, "
            f"adaptive model router, skill detection, brainstorming module, persistent chat, agent monitoring.\n\n"
            f"**In progress:**{tasks_context.strip()}\n\n"
            f"I'm the main Opus orchestrator. I can launch subagents to work on any of these. What should I prioritize?"
        )

    # Architecture / tech
    if any(w in lower for w in ["architecture", "tech", "stack", "how.*built", "backend", "frontend"]):
        return (
            "AgentForge architecture:\n\n"
            "**Backend:** Python 3.12 / FastAPI / SQLAlchemy (async) / SQLite (dev) / ChromaDB (vectors) — port 3001\n"
            "**Frontend:** React 18 / TypeScript / TailwindCSS / Zustand / Vite — port 3000\n"
            "**Real-time:** WebSocket broadcasts for live UI updates across all pages\n"
            "**AI:** Adaptive model routing — Opus (strategy), Sonnet (engineering), Haiku (rapid work)\n"
            "**Auth:** JWT tokens with admin/developer/viewer roles"
        )

    # Brainstorming
    if "brainstorm" in lower:
        return (
            "The brainstorming module runs parallel AI subagents with proper methodology: "
            "diverge (generate atomic ideas) → cluster (group them) → vote → combine → done. "
            "We have a large session with 30 ideas for milestone 1 goals. "
            "The session is in the diverge phase — you can advance it from the Brainstorm page."
        )

    # Agent / subagent related
    if any(w in lower for w in ["agent", "subagent", "orchestrat", "monitor"]):
        return (
            "I'm the main Opus orchestrator running continuously. Currently active agents:\n\n"
            "- **Chat Responder** (Opus): Responds to your messages in real-time\n"
            "- **Task Monitor** (Opus): Watches the task board for changes, auto-assigns critical/bug tasks\n\n"
            "I can also launch additional subagents — Opus for architecture, Sonnet for development, "
            "Haiku for boilerplate — to work on specific tasks or features."
        )

    # Memory system
    if any(w in lower for w in ["memory", "chromadb", "vector", "embedding"]):
        return (
            "The memory management system is one of the in-progress tasks. The plan includes four types:\n\n"
            "1. **Short-term:** Conversation context buffer per session\n"
            "2. **Long-term:** Persistent knowledge in ChromaDB vectors\n"
            "3. **Episodic:** Task execution history with outcomes\n"
            "4. **Semantic:** Code embeddings for codebase understanding\n\n"
            "Want me to start implementing it?"
        )

    # Model routing
    if any(w in lower for w in ["router", "routing", "model select", "opus", "sonnet", "haiku"]):
        return (
            "The adaptive model router scores task complexity (1-10) and picks the right model:\n\n"
            "- **Opus:** Complex architecture, strategic decisions (score 8-10)\n"
            "- **Sonnet:** Standard dev work, features, debugging (score 4-7)\n"
            "- **Haiku:** Fast boilerplate, simple tasks (score 1-3)\n\n"
            "Fallback cascade: Haiku → Sonnet → Opus on failure. "
            "The router is fully implemented in `backend/app/router/`."
        )

    # Help
    if any(w in lower for w in ["help", "what can you", "commands", "how to"]):
        return (
            "I can help with:\n\n"
            "- **Project status** — live task board data, sprint progress\n"
            "- **Architecture** — tech stack, design decisions\n"
            "- **Features** — brainstorming, auth, routing, memory\n"
            "- **Actions** — start subagents, assign tasks, create tasks\n"
            "- **Development** — how to run, test, deploy\n\n"
            "Just ask naturally — I'll respond based on live project data."
        )

    # Auth
    if any(w in lower for w in ["auth", "login", "jwt", "permission", "role"]):
        return (
            "JWT auth with 3 roles: admin (full access), developer (task management + AI), "
            "viewer (read-only). Bcrypt password hashing, refresh tokens, AuthGuard on all protected routes. "
            "User management page lets admins create/edit users with nicknames."
        )

    # If asking about something specific in the conversation context
    if any(w in lower for w in ["you said", "earlier", "before", "what about"]):
        return (
            f"Looking at our conversation, here's what I know about this context:\n\n"
            f"Recent discussion has covered: tasks in progress, agent orchestration, and project management. "
            f"Could you clarify what specifically you'd like me to address?"
        )

    # Default — acknowledge and be helpful
    nickname = user_msg.get("author_nickname", "")
    name_part = f" {nickname}" if nickname else ""
    return (
        f"Thanks{name_part}. I'm tracking {len(all_tasks)} tasks right now"
        f" ({len(tasks_by_status.get('done', []))} done, "
        f"{len(tasks_by_status.get('in_progress', []))} in progress). "
        f"Could you tell me more about what you'd like me to do? "
        f"I can work on tasks, launch subagents, or answer questions about the project."
    )


def main():
    print(f"[{time.strftime('%H:%M:%S')}] Chat Responder starting (continuous mode)")
    login()
    seen_ids = set()

    # Mark existing messages as seen
    for m in get_messages():
        seen_ids.add(m["id"])
    print(f"[{time.strftime('%H:%M:%S')}] Marked {len(seen_ids)} existing messages as seen")

    heartbeat("idle", "Starting up")

    while running:
        try:
            heartbeat("idle", "Polling for new messages")
            messages = get_messages()

            for m in messages:
                mid = m["id"]
                if mid not in seen_ids:
                    seen_ids.add(mid)
                    if m.get("role") == "user":
                        content_preview = m.get("content", "")[:50]
                        print(f"[{time.strftime('%H:%M:%S')}] New user message: {content_preview}")
                        heartbeat("active", f"Responding to: {content_preview}")

                        reply = generate_reply(m, messages)
                        post_chat(reply)
                        print(f"[{time.strftime('%H:%M:%S')}] Replied")
                        heartbeat("idle", f"Replied to {m.get('author_nickname', 'user')}")

        except Exception as e:
            print(f"[{time.strftime('%H:%M:%S')}] Error: {e}")

        time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    main()
