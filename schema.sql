PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS Hosts (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    hostname     TEXT NOT NULL UNIQUE,
    ip           TEXT NOT NULL,
    os_type      TEXT NOT NULL CHECK(os_type IN ('debian','ubuntu','suse')),
    os_version   TEXT,
    ssh_user     TEXT NOT NULL DEFAULT 'ansible',
    ssh_port     INTEGER NOT NULL DEFAULT 22,
    group_name   TEXT,
    enabled      INTEGER NOT NULL DEFAULT 1,
    status       TEXT NOT NULL DEFAULT 'unknown'
                   CHECK(status IN ('unknown','ok','updating','error','reboot_required')),
    last_seen    TEXT,
    comment      TEXT,
    host_vars    TEXT,
    created_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

CREATE TABLE IF NOT EXISTS PatchJobs (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    job_type      TEXT NOT NULL DEFAULT 'patch' CHECK(job_type IN ('patch','cve_check')),
    scan_method   TEXT NOT NULL DEFAULT 'osv',
    target_type   TEXT NOT NULL CHECK(target_type IN ('host','group','all')),
    target_value  TEXT,
    triggered_by  TEXT NOT NULL DEFAULT 'manual',
    status        TEXT NOT NULL DEFAULT 'pending'
                    CHECK(status IN ('pending','running','success','failed','partial')),
    started_at    TEXT,
    finished_at   TEXT,
    playbook_id   INTEGER REFERENCES Playbooks(id) ON DELETE SET NULL,
    created_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

CREATE TABLE IF NOT EXISTS PatchResults (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id            INTEGER NOT NULL REFERENCES PatchJobs(id) ON DELETE CASCADE,
    host_id           INTEGER NOT NULL REFERENCES Hosts(id) ON DELETE CASCADE,
    status            TEXT NOT NULL DEFAULT 'pending'
                        CHECK(status IN ('pending','running','success','failed','skipped')),
    packages_updated  INTEGER DEFAULT 0,
    reboot_required   INTEGER DEFAULT 0,
    duration_s        REAL,
    error_msg         TEXT,
    ansible_log       TEXT,
    packages_diff     TEXT,
    finished_at       TEXT
);

CREATE TABLE IF NOT EXISTS HostPackageSnapshots (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    host_id     INTEGER NOT NULL REFERENCES Hosts(id) ON DELETE CASCADE,
    job_id      INTEGER REFERENCES PatchJobs(id) ON DELETE SET NULL,
    packages    TEXT NOT NULL,
    recorded_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
CREATE INDEX IF NOT EXISTS idx_pkg_snapshots ON HostPackageSnapshots(host_id, recorded_at DESC);

CREATE TABLE IF NOT EXISTS Rollouts (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    status        TEXT NOT NULL DEFAULT 'draft'
                    CHECK(status IN ('draft','running','paused','done','failed','cancelled')),
    current_stage INTEGER NOT NULL DEFAULT 0,
    created_by    TEXT,
    created_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
    started_at    TEXT,
    finished_at   TEXT
);

CREATE TABLE IF NOT EXISTS RolloutStages (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    rollout_id       INTEGER NOT NULL REFERENCES Rollouts(id) ON DELETE CASCADE,
    stage_order      INTEGER NOT NULL,
    name             TEXT NOT NULL,
    target_type      TEXT NOT NULL,
    target_value     TEXT,
    delay_minutes    INTEGER NOT NULL DEFAULT 0,
    require_approval INTEGER NOT NULL DEFAULT 1,
    job_id           INTEGER REFERENCES PatchJobs(id) ON DELETE SET NULL,
    status           TEXT NOT NULL DEFAULT 'pending'
                       CHECK(status IN ('pending','running','done','failed','skipped'))
);

CREATE TABLE IF NOT EXISTS Settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

INSERT OR IGNORE INTO Settings(key, value) VALUES
    ('ansible_inventory',  '/app/ansible/inventory/hosts.yml'),
    ('ansible_config',     '/app/ansible/ansible.cfg'),
    ('ansible_ssh_key',    '/app/data/ansible_id_rsa'),
    ('max_parallel_hosts', '5'),
    ('reboot_after_patch', 'false'),
    ('proxy_enabled',        'false'),
    ('proxy_http',           ''),
    ('proxy_https',          ''),
    ('proxy_no_proxy',       'localhost,127.0.0.1'),
    ('cve_alert_enabled',    'false'),
    ('cve_alert_severity',   'HIGH'),
    ('cve_alert_last_run',   '');

-- ── Rollen-basierte Zugangskontrolle ───────────────────────────────────────
-- Rollen: admin | user | viewer
--   admin  → alles
--   user   → Jobs starten + Reports nur für eigene Hosts (UserHostPermissions)
--   viewer → nur lesen, alle Hosts

CREATE TABLE IF NOT EXISTS Users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE,
    full_name     TEXT,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL DEFAULT 'viewer'
                    CHECK(role IN ('admin','user','viewer')),
    enabled       INTEGER NOT NULL DEFAULT 1,
    auth_source   TEXT NOT NULL DEFAULT 'local',
    created_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

-- Welche Hosts darf ein 'user' patchen / sehen?
-- Admin und Viewer brauchen keinen Eintrag → Zugriff auf alle Hosts
CREATE TABLE IF NOT EXISTS UserHostPermissions (
    user_id  INTEGER NOT NULL REFERENCES Users(id) ON DELETE CASCADE,
    host_id  INTEGER NOT NULL REFERENCES Hosts(id) ON DELETE CASCADE,
    PRIMARY KEY (user_id, host_id)
);

-- Standard-Admin wird in database.py angelegt (Passwort: admin – sofort ändern!)

-- ── Geplante Patch-Jobs (Cron-Scheduler) ──────────────────────────────────
CREATE TABLE IF NOT EXISTS ScheduledJobs (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    job_type      TEXT NOT NULL DEFAULT 'patch' CHECK(job_type IN ('patch','cve_check')),
    scan_method   TEXT NOT NULL DEFAULT 'osv',
    cron_expr     TEXT NOT NULL,        -- z.B. "0 2 * * 0" = Sonntag 02:00
    target_type   TEXT NOT NULL CHECK(target_type IN ('host','group','all')),
    target_value  TEXT,
    enabled       INTEGER NOT NULL DEFAULT 1,
    last_run      TEXT,
    next_run      TEXT,
    playbook_id   INTEGER REFERENCES Playbooks(id) ON DELETE SET NULL,
    created_by    INTEGER REFERENCES Users(id) ON DELETE SET NULL,
    created_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

-- ── Benachrichtigungen (E-Mail / Webhook) ─────────────────────────────────
CREATE TABLE IF NOT EXISTS Notifications (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL,
    type       TEXT NOT NULL CHECK(type IN ('email','webhook')),
    target     TEXT NOT NULL,           -- E-Mail-Adresse oder Webhook-URL
    on_success INTEGER NOT NULL DEFAULT 0,
    on_failure INTEGER NOT NULL DEFAULT 1,
    on_always  INTEGER NOT NULL DEFAULT 0,
    enabled    INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

-- SMTP-Konfiguration als Settings-Einträge
INSERT OR IGNORE INTO Settings(key, value) VALUES
    ('smtp_host',     ''),
    ('smtp_port',     '587'),
    ('smtp_user',     ''),
    ('smtp_password', ''),
    ('smtp_from',     'autopatch@example.com'),
    ('smtp_tls',      'true');

-- RSyslog (Log-Weiterleitung — kann auch via UI konfiguriert werden)
INSERT OR IGNORE INTO Settings(key, value) VALUES
    ('rsyslog_host',     ''),
    ('rsyslog_port',     '514'),
    ('rsyslog_protocol', 'udp');

-- LDAP / Active Directory (optional — bind password via env LDAP_BIND_PASSWORD)
INSERT OR IGNORE INTO Settings(key, value) VALUES
    ('ldap_enabled',      'false'),
    ('ldap_url',          ''),
    ('ldap_bind_dn',      ''),
    ('ldap_base_dn',      ''),
    ('ldap_user_filter',  '(sAMAccountName={username})'),
    ('ldap_default_role', 'viewer'),
    ('ldap_admin_group',  ''),
    ('ldap_user_group',   '');

-- ── Playbooks ─────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS Playbooks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL UNIQUE,
    description TEXT,
    content     TEXT NOT NULL,
    tags        TEXT,
    created_by  INTEGER REFERENCES Users(id) ON DELETE SET NULL,
    created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
    updated_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

-- ── Wartungsfenster ────────────────────────────────────────────────────────
-- weekdays: kommagetrennt, 0=Montag … 6=Sonntag (Python weekday()-Konvention)
-- start_time / end_time: "HH:MM" UTC
CREATE TABLE IF NOT EXISTS MaintenanceWindows (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT NOT NULL,
    target_type  TEXT NOT NULL CHECK(target_type IN ('host','group','all')),
    target_value TEXT,
    weekdays     TEXT NOT NULL DEFAULT '0,1,2,3,4,5,6',
    start_time   TEXT NOT NULL DEFAULT '02:00',
    end_time     TEXT NOT NULL DEFAULT '04:00',
    enabled      INTEGER NOT NULL DEFAULT 1,
    created_by   INTEGER REFERENCES Users(id) ON DELETE SET NULL,
    created_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

-- ── CVE-Checks ────────────────────────────────────────────────────────────
-- Ergebnis eines OSV-API-Checks pro Host (letzter Stand bleibt erhalten)
CREATE TABLE IF NOT EXISTS CVEChecks (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    host_id         INTEGER NOT NULL REFERENCES Hosts(id) ON DELETE CASCADE,
    checked_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
    ecosystem       TEXT NOT NULL DEFAULT '',
    total_packages  INTEGER NOT NULL DEFAULT 0,
    critical_count  INTEGER NOT NULL DEFAULT 0,
    high_count      INTEGER NOT NULL DEFAULT 0,
    medium_count    INTEGER NOT NULL DEFAULT 0,
    low_count       INTEGER NOT NULL DEFAULT 0,
    results_json    TEXT NOT NULL DEFAULT '[]'
);

-- ── Audit-Log ──────────────────────────────────────────────────────────────
-- Unveränderliches Protokoll: Wer hat wann was getan?
CREATE TABLE IF NOT EXISTS AuditLog (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    ts            TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
    user_id       INTEGER,
    username      TEXT NOT NULL DEFAULT 'system',
    action        TEXT NOT NULL,   -- login | job_create | host_create | host_delete |
                                   -- user_create | user_delete | settings_change |
                                   -- ssh_key_upload | ssh_key_delete | inventory_sync
    resource_type TEXT,            -- host | job | user | setting | sshkey
    resource_id   TEXT,            -- ID oder Name der betroffenen Ressource
    detail        TEXT             -- Freitext, z.B. geänderte Felder
);
