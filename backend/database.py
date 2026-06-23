import pathlib
import sqlite3

import aiosqlite

from app.config import config

DB_PATH = pathlib.Path(config.data_dir) / "autopatch.db"
SCHEMA_PATH = pathlib.Path(__file__).parent.parent / "schema.sql"


async def get_db():
    async with aiosqlite.connect(str(DB_PATH)) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("PRAGMA foreign_keys=ON")
        yield db


def _migrate(conn: sqlite3.Connection) -> None:
    """Apply lightweight schema migrations for existing databases."""
    cols = {row[1] for row in conn.execute("PRAGMA table_info(Users)")}
    if "auth_source" not in cols:
        conn.execute("ALTER TABLE Users ADD COLUMN auth_source TEXT NOT NULL DEFAULT 'local'")
        conn.commit()

    host_cols = {row[1] for row in conn.execute("PRAGMA table_info(Hosts)")}
    if "comment" not in host_cols:
        conn.execute("ALTER TABLE Hosts ADD COLUMN comment TEXT")
        conn.commit()
    if "host_vars" not in host_cols:
        conn.execute("ALTER TABLE Hosts ADD COLUMN host_vars TEXT")
        conn.commit()

    pj_cols = {row[1] for row in conn.execute("PRAGMA table_info(PatchJobs)")}
    if "playbook_id" not in pj_cols:
        conn.execute("ALTER TABLE PatchJobs ADD COLUMN playbook_id INTEGER REFERENCES Playbooks(id) ON DELETE SET NULL")
        conn.commit()
    if "job_type" not in pj_cols:
        conn.execute("ALTER TABLE PatchJobs ADD COLUMN job_type TEXT NOT NULL DEFAULT 'patch'")
        conn.commit()
    if "scan_method" not in pj_cols:
        conn.execute("ALTER TABLE PatchJobs ADD COLUMN scan_method TEXT NOT NULL DEFAULT 'osv'")
        conn.commit()

    sj_cols = {row[1] for row in conn.execute("PRAGMA table_info(ScheduledJobs)")}
    if "playbook_id" not in sj_cols:
        conn.execute(
            "ALTER TABLE ScheduledJobs ADD COLUMN playbook_id INTEGER REFERENCES Playbooks(id) ON DELETE SET NULL"
        )
        conn.commit()
    if "job_type" not in sj_cols:
        conn.execute("ALTER TABLE ScheduledJobs ADD COLUMN job_type TEXT NOT NULL DEFAULT 'patch'")
        conn.commit()
    if "scan_method" not in sj_cols:
        conn.execute("ALTER TABLE ScheduledJobs ADD COLUMN scan_method TEXT NOT NULL DEFAULT 'osv'")
        conn.commit()


def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    sql = SCHEMA_PATH.read_text()
    conn = sqlite3.connect(str(DB_PATH))
    conn.executescript(sql)
    conn.commit()
    _migrate(conn)
    # HostPackageSnapshots
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if "HostPackageSnapshots" not in tables:
        conn.executescript(
            """
            CREATE TABLE HostPackageSnapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                host_id INTEGER NOT NULL REFERENCES Hosts(id) ON DELETE CASCADE,
                job_id INTEGER REFERENCES PatchJobs(id) ON DELETE SET NULL,
                packages TEXT NOT NULL,
                recorded_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
            );
            CREATE INDEX IF NOT EXISTS idx_pkg_snapshots ON HostPackageSnapshots(host_id, recorded_at DESC);
        """
        )
        conn.commit()
    if "Rollouts" not in tables:
        conn.executescript(
            """
            CREATE TABLE Rollouts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'draft',
                current_stage INTEGER NOT NULL DEFAULT 0,
                created_by TEXT,
                created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
                started_at TEXT,
                finished_at TEXT
            );
            CREATE TABLE RolloutStages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                rollout_id INTEGER NOT NULL REFERENCES Rollouts(id) ON DELETE CASCADE,
                stage_order INTEGER NOT NULL,
                name TEXT NOT NULL,
                target_type TEXT NOT NULL,
                target_value TEXT,
                delay_minutes INTEGER NOT NULL DEFAULT 0,
                require_approval INTEGER NOT NULL DEFAULT 1,
                job_id INTEGER REFERENCES PatchJobs(id) ON DELETE SET NULL,
                status TEXT NOT NULL DEFAULT 'pending'
            );
        """
        )
        conn.commit()

    # packages_diff in PatchResults
    pr_cols = {row[1] for row in conn.execute("PRAGMA table_info(PatchResults)")}
    if "packages_diff" not in pr_cols:
        conn.execute("ALTER TABLE PatchResults ADD COLUMN packages_diff TEXT")
        conn.commit()

    # LynisResults
    if "LynisResults" not in tables:
        conn.executescript(
            """
            CREATE TABLE LynisResults (
                id               INTEGER PRIMARY KEY AUTOINCREMENT,
                host_id          INTEGER NOT NULL REFERENCES Hosts(id) ON DELETE CASCADE,
                job_id           INTEGER REFERENCES PatchJobs(id) ON DELETE SET NULL,
                hardening_index  INTEGER NOT NULL DEFAULT 0,
                warnings         INTEGER NOT NULL DEFAULT 0,
                suggestions      INTEGER NOT NULL DEFAULT 0,
                lynis_version    TEXT,
                details_json     TEXT,
                checked_at       TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
            );
            CREATE INDEX IF NOT EXISTS idx_lynis_host ON LynisResults(host_id, checked_at DESC);
        """
        )
        conn.commit()
    else:
        lr_cols = {row[1] for row in conn.execute("PRAGMA table_info(LynisResults)")}
        if "details_json" not in lr_cols:
            conn.execute("ALTER TABLE LynisResults ADD COLUMN details_json TEXT")
            conn.commit()

    # Proxy-Settings in bestehende DBs einfügen
    for key, default in [
        ("proxy_enabled", "false"),
        ("proxy_http", ""),
        ("proxy_https", ""),
        ("proxy_no_proxy", "localhost,127.0.0.1"),
        ("cve_alert_enabled", "false"),
        ("cve_alert_severity", "HIGH"),
        ("cve_alert_last_run", ""),
    ]:
        conn.execute("INSERT OR IGNORE INTO Settings(key, value) VALUES (?,?)", (key, default))
    conn.commit()

    # Nach einem Neustart hängende Jobs bereinigen (Crash-Recovery)
    conn.execute(
        "UPDATE PatchJobs SET status='failed', finished_at=datetime('now') " "WHERE status IN ('running','pending')"
    )
    conn.commit()
    conn.close()

    # Standard-Admin anlegen (nur wenn noch kein User existiert)
    from auth import ensure_default_admin

    ensure_default_admin()
