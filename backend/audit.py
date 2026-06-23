"""Zentrales Audit-Logging: schreibt jeden sicherheitsrelevanten Vorgang in AuditLog."""

import sqlite3

from database import DB_PATH


def log_action(
    action: str,
    *,
    user_id: int | None = None,
    username: str = "system",
    resource_type: str | None = None,
    resource_id: str | None = None,
    detail: str | None = None,
):
    """Synchron – safe aus async und sync Kontext aufrufbar."""
    try:
        conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
        conn.execute(
            """INSERT INTO AuditLog (user_id, username, action, resource_type, resource_id, detail)
               VALUES (?,?,?,?,?,?)""",
            (user_id, username, action, resource_type, str(resource_id) if resource_id is not None else None, detail),
        )
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[audit] Fehler beim Schreiben: {e}")
