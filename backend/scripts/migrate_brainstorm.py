"""Migration script to add new brainstorm columns via ALTER TABLE.

Safe to run multiple times — checks if columns exist before adding.
NEVER drops tables or deletes data.
"""

import sqlite3
import sys
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "dev.db")


def column_exists(cursor: sqlite3.Cursor, table: str, column: str) -> bool:
    cursor.execute(f"PRAGMA table_info({table})")
    return any(row[1] == column for row in cursor.fetchall())


def migrate():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # --- brainstorm_sessions ---
    if not column_exists(cur, "brainstorm_sessions", "method"):
        cur.execute("ALTER TABLE brainstorm_sessions ADD COLUMN method VARCHAR(50) DEFAULT 'brainwriting'")
        print("Added brainstorm_sessions.method")

    # --- brainstorm_ideas ---
    new_columns = [
        ("idea_type", "VARCHAR(20) DEFAULT 'new'"),
        ("impact_score", "FLOAT"),
        ("feasibility_score", "FLOAT"),
        ("novelty_score", "FLOAT"),
        ("score_count", "INTEGER DEFAULT 0"),
    ]
    for col_name, col_def in new_columns:
        if not column_exists(cur, "brainstorm_ideas", col_name):
            cur.execute(f"ALTER TABLE brainstorm_ideas ADD COLUMN {col_name} {col_def}")
            print(f"Added brainstorm_ideas.{col_name}")

    # --- Migrate old phase values to new enum values ---
    phase_map = {
        "DIVERGE": "diverge",
        "CLUSTER": "cluster",
        "VOTE": "evaluate",
        "COMBINE": "synthesize",
        "DONE": "done",
        "vote": "evaluate",
        "combine": "synthesize",
    }
    cur.execute("SELECT id, phase FROM brainstorm_sessions")
    for row in cur.fetchall():
        old_phase = row[1]
        new_phase = phase_map.get(old_phase)
        if new_phase and new_phase != old_phase:
            cur.execute("UPDATE brainstorm_sessions SET phase = ? WHERE id = ?", (new_phase, row[0]))
            print(f"Migrated session {row[0]} phase: {old_phase} -> {new_phase}")

    conn.commit()
    conn.close()
    print("Migration complete.")


if __name__ == "__main__":
    migrate()
