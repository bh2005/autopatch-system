"""Sendet Benachrichtigungen (E-Mail / Webhook) nach Abschluss eines Jobs."""

import asyncio
import smtplib
import sqlite3
from email.mime.text import MIMEText

import httpx

from database import DB_PATH


def _db():
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def _setting(conn: sqlite3.Connection, key: str, default: str = "") -> str:
    row = conn.execute("SELECT value FROM Settings WHERE key=?", (key,)).fetchone()
    return row["value"] if row else default


async def notify_job_finished(job_id: int, status: str):
    conn = _db()
    try:
        job = conn.execute("SELECT * FROM PatchJobs WHERE id=?", (job_id,)).fetchone()
        if not job:
            return

        notifications = conn.execute("SELECT * FROM Notifications WHERE enabled=1").fetchall()

        for n in notifications:
            should_send = (
                (n["on_always"])
                or (n["on_success"] and status == "success")
                or (n["on_failure"] and status in ("failed", "partial"))
            )
            if not should_send:
                continue

            subject = f"[AutoPatch] Job '{job['name']}' — {status.upper()}"
            body = (
                f"Job:    {job['name']} (#{job_id})\n"
                f"Status: {status}\n"
                f"Ziel:   {job['target_type']} / {job['target_value'] or 'alle'}\n"
                f"Start:  {job['started_at']}\n"
                f"Ende:   {job['finished_at']}\n"
            )

            if n["type"] == "email":
                await asyncio.get_event_loop().run_in_executor(None, _send_email, conn, n["target"], subject, body)
            elif n["type"] == "webhook":
                await _send_webhook(
                    n["target"],
                    {
                        "job_id": job_id,
                        "job_name": job["name"],
                        "status": status,
                        "started": job["started_at"],
                        "finished": job["finished_at"],
                    },
                )
    finally:
        conn.close()


async def notify_cve_alert(host_name: str, critical: int, high: int, findings: list):
    """Sendet CVE-Alert wenn kritische/hohe Findings gefunden wurden."""
    conn = _db()
    try:
        notifications = conn.execute("SELECT * FROM Notifications WHERE enabled=1").fetchall()
        severity_label = "CRITICAL" if critical > 0 else "HIGH"
        subject = f"[AutoPatch] CVE-Alert: {host_name} — {critical} CRITICAL, {high} HIGH"
        top = findings[:10]
        lines = "\n".join(
            f"  {f['severity']:<8} {f['cve_id']:<18} {f['package']} {f['version']}  {f['summary'][:80]}" for f in top
        )
        body = (
            f"Host:      {host_name}\n"
            f"CRITICAL:  {critical}\n"
            f"HIGH:      {high}\n\n"
            f"Top-Findings:\n{lines}\n" + (f"\n… und {len(findings) - 10} weitere\n" if len(findings) > 10 else "")
        )
        for n in notifications:
            if not (n["on_always"] or n["on_failure"]):
                continue
            if n["type"] == "email":
                await asyncio.get_event_loop().run_in_executor(None, _send_email, conn, n["target"], subject, body)
            elif n["type"] == "webhook":
                await _send_webhook(
                    n["target"],
                    {
                        "type": "cve_alert",
                        "host": host_name,
                        "severity": severity_label,
                        "critical": critical,
                        "high": high,
                        "top_findings": top,
                    },
                )
    finally:
        conn.close()


def _send_email(conn: sqlite3.Connection, to: str, subject: str, body: str):
    host = _setting(conn, "smtp_host")
    port = int(_setting(conn, "smtp_port", "587"))
    user = _setting(conn, "smtp_user")
    password = _setting(conn, "smtp_password")
    sender = _setting(conn, "smtp_from", "autopatch@example.com")
    use_tls = _setting(conn, "smtp_tls", "true").lower() == "true"

    if not host:
        return

    msg = MIMEText(body, "plain", "utf-8")
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = to

    try:
        if use_tls:
            with smtplib.SMTP(host, port) as s:
                s.starttls()
                if user:
                    s.login(user, password)
                s.send_message(msg)
        else:
            with smtplib.SMTP(host, port) as s:
                if user:
                    s.login(user, password)
                s.send_message(msg)
    except Exception as e:
        print(f"[notifier] E-Mail-Fehler: {e}")


async def _send_webhook(url: str, payload: dict):
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            await client.post(url, json=payload)
    except Exception as e:
        print(f"[notifier] Webhook-Fehler: {e}")
