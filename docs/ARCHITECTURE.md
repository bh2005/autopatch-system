# AutoPatch Manager — System-Architektur

**Version:** 0.5.0  
**Stand:** Mai 2026  
**Zielgruppe:** Architekten, Lead Developers, DevOps

---

## 📑 Inhaltsverzeichnis

1. [Übersicht](#übersicht)
2. [Komponenten](#komponenten)
3. [Datenfluss](#datenfluss)
4. [Authentication & Authorization](#authentication--authorization)
5. [Patch-Job Execution](#patch-job-execution)
6. [WebSocket & Live Streaming](#websocket--live-streaming)
7. [Datenbank-Design](#datenbank-design)
8. [Scheduler & Cron Jobs](#scheduler--cron-jobs)
9. [Fehlerbehandlung](#fehlerbehandlung)
10. [Sicherheits-Architektur](#sicherheits-architektur)
11. [Scalability & Performance](#scalability--performance)

---

## 🏗️ Übersicht

AutoPatch Manager ist eine **Web-basierte Patch-Management-Plattform** mit:

- **Frontend:** Vue 3 SPA mit Vite
- **Backend:** FastAPI mit async/await
- **Automation:** Ansible für Patch-Execution
- **Persistenz:** SQLite mit WAL-Mode für Concurrency
- **Real-Time:** WebSocket für Live-Log-Streaming
- **Scheduling:** Cron-basierte Job-Automatisierung

### High-Level Architecture

```
┌──────────────────────────────────────────────────────────┐
│                     User Browser                         │
│             (Vue 3 SPA @ localhost:5173)                 │
└────────────────────────┬─────────────────────────────────┘
                         │ HTTP/WebSocket
                         │
        ┌────────────────▼──────────────────┐
        │     nginx Reverse Proxy (Prod)    │
        │     OR Python ASGI (Dev)          │
        └────────────────┬──────────────────┘
                         │
        ┌────────────────▼──────────────────────────────┐
        │        FastAPI Backend                       │
        │   (uvicorn @ localhost:8000)                 │
        │                                              │
        │  ┌──────────────────────────────────────┐   │
        │  │ Routers (endpoints)                  │   │
        │  │ ├─ /api/hosts                        │   │
        │  │ ├─ /api/jobs                         │   │
        │  │ ├─ /api/scheduler                    │   │
        │  │ ├─ /api/cve                          │   │
        │  │ ├─ /api/facts                        │   │
        │  │ ├─ /api/users                        │   │
        │  │ └─ /ws/* (WebSocket)                 │   │
        │  └──────────────────────────────────────┘   │
        │                                              │
        │  ┌──────────────────────────────────────┐   │
        │  │ Services / Engines                   │   │
        │  │ ├─ patch_runner.py (Job Executor)   │   │
        │  │ ├─ cve_runner.py (CVE Job Executor) │   │
        │  │ ├─ scheduler.py (Cron Manager)      │   │
        │  │ ├─ auth.py (JWT Auth)               │   │
        │  │ ├─ notifier.py (Alerts)             │   │
        │  │ └─ logger.py (Logging)              │   │
        │  └──────────────────────────────────────┘   │
        │                                              │
        │  ┌──────────────────────────────────────┐   │
        │  │ Database (async aiosqlite)           │   │
        │  │ └─ SQLite @ /app/data/db.sqlite      │   │
        │  └──────────────────────────────────────┘   │
        └──────────────┬──────────────────────────────┘
                       │ SSH via asyncssh
        ┌──────────────▼──────────────────┐
        │   Ansible Playbooks Executor    │
        │   (patch.yml, gather_updates)   │
        │                                 │
        └────────────────┬────────────────┘
                         │ SSH
        ┌────────────────▼──────────────────┐
        │  Target Servers (Debian/Ubuntu)   │
        │  ├─ apt/apt-get Updates           │
        │  └─ systemctl reboot (optional)   │
        └───────────────────────────────────┘
```

---

## 🧩 Komponenten

### 1. Frontend (Vue 3 + Vite)

**Pfad:** `frontend/`

**Zweck:** Benutzer-Interface für Patch-Management

**Stack:**
- Vue 3 (Composition API)
- Vue Router 4 (SPA Routing)
- Pinia 2.1.7 (State Management)
- TailwindCSS 3.4.4 (Styling)
- xterm.js 5.5.0 (Terminal Emulation für Live-Logs)
- PWA Plugin (Offline-Support)

**Struktur:**
```
frontend/src/
├── main.ts                      # App Init
├── router/                      # Page Routes
│   └── index.ts                 # /dashboard, /hosts, /jobs, etc.
├── stores/                      # Pinia Stores
│   ├── auth.ts                  # Auth State (User, Token)
│   ├── hosts.ts                 # Hosts List State
│   ├── jobs.ts                  # Jobs List State
│   └── ui.ts                    # UI State (Modals, etc.)
├── services/                    # API Client
│   └── api.ts                   # Axios/Fetch Wrapper
├── components/                  # Reusable Components
│   ├── Header.vue
│   ├── Sidebar.vue
│   ├── HostCard.vue
│   ├── JobTable.vue
│   └── ...
├── views/                       # Page Components
│   ├── Dashboard.vue
│   ├── HostsView.vue
│   ├── JobsView.vue
│   └── ...
└── assets/                      # Static Files
```

**Wichtige Features:**
- ✅ Real-Time Log-Streaming via WebSocket (xterm.js)
- ✅ State Management mit Pinia (automatisches Caching)
- ✅ Form Validation (vee-validate, zod)
- ✅ PWA für Offline-Unterstützung

---

### 2. Backend (FastAPI)

**Pfad:** `backend/`

**Zweck:** REST API + WebSocket Server + Job Execution Engine

**Stack:**
- FastAPI 0.111.0 (Modern async web framework)
- uvicorn (ASGI server)
- aiosqlite (Async SQLite client)
- asyncssh (Async SSH für parallel connections)
- croniter (Cron expression parsing)
- python-jose + bcrypt (JWT authentication)

**Struktur:**
```
backend/app/
├── main.py                      # App Startup
├── config.py                    # Settings (env-based, Pydantic)
├── database.py                  # SQLite Connection Pool
├── auth.py                      # JWT Token Generation & Validation
├── exceptions.py                # Custom Exception Classes
├── logger.py                    # Structured Logging (JSON)
├── deps.py                      # Dependency Injection (get_current_user, get_db, etc.)
│
├── models/                      # Pydantic Models
│   ├── requests.py              # Request Schemas (Input Validation)
│   └── responses.py             # Response Schemas (Output Serialization)
│
├── routers/                     # API Endpoints (Organized by Feature)
│   ├── hosts.py                 # GET/POST/PUT/DELETE /api/hosts
│   ├── jobs.py                  # GET/POST /api/jobs + WebSocket
│   ├── scheduler.py             # GET/POST/PUT /api/scheduler
│   ├── users.py                 # User Management (Admin only)
│   ├── settings.py              # System Settings (Admin only)
│   ├── alerts.py                # Notification Configuration
│   ├── inventory.py             # Ansible Inventory Sync
│   ├── reports.py               # Historical Job Reports
│   ├── audit.py                 # Audit-Log (Admin only)
│   └── cve.py                   # CVE Tracking (Planned)
│
├── engines/                     # Business Logic (Service Layer)
│   ├── patch_runner.py          # Job Execution Engine
│   │   ├── execute_patch_job()  # Main execution loop
│   │   ├── _run_ansible()       # Ansible playbook runner
│   │   ├── _stream_logs()       # Log streaming to WebSocket
│   │   └── _update_host_status()# DB status updates
│   │
│   ├── scheduler.py             # Cron Job Manager
│   │   ├── start()              # Scheduler startup
│   │   ├── _tick()              # Check for scheduled jobs
│   │   └── _enqueue_job()       # Queue to executor
│   │
│   ├── notifier.py              # Alert/Notification Engine
│   │   ├── send_email()
│   │   └── send_webhook()
│   │
│   └── inventory_sync.py        # Ansible Inventory Parser
│       ├── parse_inventory()
│       └── detect_os_type()
│
└── tests/                       # Unit Tests (pytest)
    ├── conftest.py              # Pytest Fixtures & DB Setup
    ├── test_auth.py
    ├── test_hosts.py
    ├── test_jobs.py
    ├── test_scheduler.py
    └── ...
```

**Wichtige Features:**
- ✅ Async/Await durchgehend (Concurrency ohne Threads)
- ✅ Dependency Injection (FastAPI `Depends`)
- ✅ Role-Based Access Control (RBAC)
- ✅ WebSocket für Live-Streaming
- ✅ Structured Logging (JSON für Aggregation)
- ✅ Error Handling mit Custom Exceptions
- ✅ Pydantic Models für Input/Output Validation

---

### 3. Ansible Integration

**Pfad:** `ansible/`

**Zweck:** Ausführung von Patch-Playbooks auf Target-Servern

**Playbooks:**
```
ansible/
├── inventory/
│   ├── hosts.yml                # Static Inventory (YAML)
│   │   └── [ubuntu], [debian], [suse] Groups
│   └── group_vars/
│       ├── all.yml              # Global variables
│       ├── ubuntu.yml           # Ubuntu-specific vars
│       └── debian.yml           # Debian-specific vars
│
├── patch.yml                    # Main Playbook
│   ├── PLAY: Gather System Facts
│   │   └─ community.general.setup module
│   │
│   ├── PLAY: Pre-Patch Validation
│   │   ├─ SSH key verification
│   │   └─ Sudo permissions check
│   │
│   ├── PLAY: Update Package Cache
│   │   ├─ apt update (Debian/Ubuntu)
│   │   ├─ zypper refresh (SUSE)
│   │
│   ├── PLAY: Apply Security Patches
│   │   ├─ apt dist-upgrade (Debian/Ubuntu)
│   │   ├─ zypper update (SUSE)
│   │
│   ├── PLAY: Check Reboot Requirement
│   │   └─ Check for /var/run/reboot-required
│   │
│   └── PLAY: Reboot (if configured)
│       └─ systemctl reboot (optional)
│
├── gather_updates.yml           # Dry-Run Playbook
│   ├─ Query available updates
│   ├─ Count packages
│   └─ Report without installing
│
└── roles/                       # Reusable Roles
    ├── system_facts/            # OS Detection & Facts
    ├── update_check/            # Available Updates Check
    ├── patch_system/            # Actual Patching
    ├── reboot_check/            # Reboot Requirement
    └── monitoring/              # Health Checks (Planned)
```

**Execution Flow:**
1. Backend `.execute_patch_job()` wird aufgerufen
2. Ansible wird via `asyncssh` ausgeführt
3. Playbook-Output wird live zu WebSocket gestreamt
4. Host-Status wird nach Completion aktualisiert

---

### 4. Datenbank (SQLite)

**Pfad:** `data/autopatch.db`

**Zweck:** Persistente Speicherung von Hosts, Jobs, Users, Logs, etc.

**Features:**
- WAL-Mode (Write-Ahead Logging) für bessere Concurrency
- Foreign Keys aktiviert
- Async Client (aiosqlite)

**Schema-Übersicht:**
```sql
-- Benutzer-Management
Users (id, username, password_hash, full_name, role, created_at, active)

-- Host-Verzeichnis
Hosts (id, hostname, ip_address, os_type, os_version, status, last_patch,
       ssh_user, ssh_port, group_name, comment, created_at)

-- Playbooks (benutzerdefinierte Ansible-Skripte)
Playbooks (id, name, description, content, created_at, updated_at)

-- Patch-Jobs (Patching und CVE-Checks)
PatchJobs (id, name, job_type, target_type, target_value, triggered_by,
           status, playbook_id, created_at, started_at, completed_at)

-- Job-Ergebnisse pro Host
PatchResults (id, job_id, host_id, status, log, started_at, completed_at)

-- Geplante Jobs (Cron)
ScheduledJobs (id, name, job_type, cron_expr, target_type, target_value,
               playbook_id, enabled, next_run, last_run, created_at)

-- CVE-Scan-Ergebnisse
CVEChecks (id, host_id, checked_at, ecosystem, total_packages,
           critical_count, high_count, medium_count, low_count, results_json)

-- Benachrichtigungen
Notifications (id, name, type, url, enabled, created_at)

-- Audit-Log
AuditLog (id, timestamp, action, username, details)

-- Settings
Settings (key, value, updated_at)

-- Wartungsfenster
MaintenanceWindows (id, name, start_time, end_time, target_type, target_value, enabled)
```

**Weitere Details:** Siehe `schema.sql` im Root

---

## 🔄 Datenfluss

### User-Flow: Patch-Job starten

```
┌─────────────────────────────────────────────────────────────┐
│ 1. User klickt "Start Job" im Frontend                      │
└──────────────────────┬──────────────────────────────────────┘
                       │
        ┌──────────────▼──────────────┐
        │ 2. POST /api/jobs           │
        │ Body: {target: "all"}       │
        └──────────────┬──────────────┘
                       │
        ┌──────────────▼──────────────────────────┐
        │ 3. Backend: Validierung & Auth Check    │
        │ - User logged in?                       │
        │ - Permissions check (not viewer)        │
        │ - Job params valid?                     │
        └──────────────┬──────────────────────────┘
                       │
        ┌──────────────▼──────────────────────────┐
        │ 4. Job in DB erstellen                  │
        │ INSERT INTO jobs (name, status, ...)    │
        │ status = "pending"                      │
        │ RETURN job_id = 43                      │
        └──────────────┬──────────────────────────┘
                       │
        ┌──────────────▼──────────────────────────┐
        │ 5. Response (202 Accepted) zum Client   │
        │ {job_id: 43, status: "pending"}         │
        └──────────────┬──────────────────────────┘
                       │
        ┌──────────────▼──────────────────────────┐
        │ 6. Frontend abonniert WebSocket         │
        │ ws://localhost:8000/ws/jobs/43/log      │
        └──────────────┬──────────────────────────┘
                       │
        ┌──────────────▼──────────────────────────────────┐
        │ 7. Backend: Job aus Queue nehmen                │
        │ _get_semaphore().acquire()   (max 5 parallel)   │
        │ UPDATE jobs SET status='running'                │
        └──────────────┬──────────────────────────────────┘
                       │
        ┌──────────────▼──────────────────────────────────┐
        │ 8. Ansible Playbook ausführen                   │
        │ $ ansible-playbook patch.yml \                  │
        │   -i inventory/hosts.yml \                      │
        │   -e "target_hosts=all"                         │
        └──────────────┬──────────────────────────────────┘
                       │
        ┌──────────────▼──────────────────────────────────┐
        │ 9. Output Real-Time zu WebSocket streamen       │
        │ ws.send_json({                                  │
        │   "log_line": "PLAY [Patch...]\n",              │
        │   "timestamp": "2026-05-15T10:30:00Z"           │
        │ })                                              │
        └──────────────┬──────────────────────────────────┘
                       │
        ┌──────────────▼──────────────────────────────────┐
        │ 10. Frontend empfängt Logs & zeigt im Terminal   │
        │ (xterm.js) an                                    │
        └──────────────┬──────────────────────────────────┘
                       │
        ┌──────────────▼──────────────────────────────────┐
        │ 11. Ansible completion → Backend parst Result    │
        │ - Success/Failed Count                           │
        │ - Host-Status aktualisieren                      │
        │ UPDATE hosts SET status='ok' WHERE ...           │
        │ UPDATE jobs SET status='success', completed_at   │
        └──────────────┬──────────────────────────────────┘
                       │
        ┌──────────────▼──────────────────────────────────┐
        │ 12. Alert/Notification versenden (if configured) │
        │ Email oder Webhook (Teams, Slack)               │
        └──────────────┬──────────────────────────────────┘
                       │
        ┌──────────────▼──────────────────────────────────┐
        │ 13. Audit-Log eintrag erstellen                  │
        │ INSERT INTO audit_logs (action, user, details)   │
        └──────────────┬──────────────────────────────────┘
                       │
        ┌──────────────▼──────────────────────────────────┐
        │ 14. Frontend erhält letztes Log & zeigt Status   │
        │ Benutzer sieht "Job #43: Success ✓"             │
        └──────────────────────────────────────────────────┘
```

---

## 🔐 Authentication & Authorization

### JWT-basierte Auth

```
┌──────────────────────────────────────┐
│ 1. Login Request                     │
│ POST /auth/login                     │
│ {username, password}                 │
└─────────────────┬────────────────────┘
                  │
     ┌────────────▼────────────┐
     │ 2. Backend Validierung  │
     │ - User in DB?           │
     │ - Password korrekt?     │
     │ (bcrypt.verify)         │
     └────────────┬────────────┘
                  │
     ┌────────────▼────────────────────────────┐
     │ 3. JWT-Token generieren                 │
     │ payload = {                             │
     │   "sub": "admin",   # subject (user_id) │
     │   "role": "admin",  # RBAC role         │
     │   "exp": ...        # 1 hour expiry     │
     │ }                                        │
     │ token = jose.sign(payload, SECRET_KEY)  │
     └────────────┬────────────────────────────┘
                  │
     ┌────────────▼────────────┐
     │ 4. Return to Client     │
     │ {access_token, expires} │
     └────────────┬────────────┘
                  │
     ┌────────────▼────────────────────────────┐
     │ 5. Frontend speichert Token in:          │
     │ - localStorage ("access_token")          │
     │ OR SessionStorage (sicherer)             │
     └────────────┬────────────────────────────┘
                  │
     ┌────────────▼────────────────────────────┐
     │ 6. Subsequente Requests                  │
     │ Authorization: Bearer <token>            │
     │                                          │
     │ Header an Backend gesendet               │
     └────────────┬────────────────────────────┘
                  │
     ┌────────────▼────────────────────────────┐
     │ 7. Backend: Token Validation (Dependency)│
     │ - Token syntaktisch valid?               │
     │ - Signatur korrekt (SECRET_KEY)?         │
     │ - Nicht expired?                         │
     │ - Role für Endpoint required?            │
     │                                          │
     │ async def get_current_user(              │
     │   token: str = Depends(oauth2_scheme)    │
     │ ):                                       │
     │   payload = jose.get_unverified_claims() │
     │   user_id = payload.get("sub")           │
     │   user = db.get_user(user_id)            │
     │   return user  # Injected in Endpoint   │
     └────────────┬────────────────────────────┘
                  │
     ┌────────────▼────────────────────────────┐
     │ 8. Endpoint-Handler mit User Context     │
     │ async def list_hosts(                    │
     │   user: CurrentUser = Depends(...)       │
     │ ):                                       │
     │   # User ist nun authenticated & known   │
     │   # Role-Check durchführen               │
     │   if user.role == "viewer":              │
     │     raise HTTPException(403)             │
     └────────────────────────────────────────┘
```

### RBAC (Role-Based Access Control)

| Endpoint | Admin | User | Viewer |
|----------|:-----:|:----:|:------:|
| GET /api/hosts | ✓ | ✓ (own) | ✓ |
| POST /api/hosts | ✓ | — | — |
| POST /api/jobs | ✓ | ✓ (own hosts) | — |
| GET /api/scheduler | ✓ | — | — |
| POST /api/users | ✓ | — | — |
| GET /api/audit | ✓ | — | — |

---

## 🔨 Patch-Job Execution

### Job-Typ-System

Jeder `PatchJob` und `ScheduledJob` hat ein Feld `job_type`:

| Wert | Ausführung | Beschreibung |
|------|-----------|-------------|
| `patch` | `patch_runner.run_patch_job()` | Ansible-Playbook auf Ziel-Hosts |
| `cve_check` | `cve_runner.run_cve_job()` | CVE-Scan per SSH + OSV.dev API |

Die Entscheidung, welche Funktion aufgerufen wird, findet in `routers/jobs.py`, `scheduler.py` und `patch_runner.py` (Auto-Post-Patch) statt:

```python
if job_type == "cve_check":
    asyncio.create_task(run_cve_job(job_id, hosts))
else:
    asyncio.create_task(run_patch_job(job_id, hosts, playbook_id))
```

### Patch Execution Engine (patch_runner.py)

**Playbook-Auswahl:**
- Ist `playbook_id` gesetzt → Inhalt aus `Playbooks`-Tabelle laden, in temporäre Datei schreiben, `ansible-playbook <tempfile>` ausführen.
- Ist `playbook_id` nicht gesetzt → OS-basiertes Standard-Playbook aus dem `PLAYBOOKS`-Dictionary verwenden.

**Automatischer Post-Patch CVE-Check:**  
Nach dem erfolgreichen Abschluss eines Patch-Jobs wird automatisch ein neuer `cve_check`-Job angelegt und über `asyncio.create_task(run_cve_job(...))` asynchron gestartet. Der Job trägt `triggered_by='auto-post-patch'` und prüft dieselben Hosts.

```
Patch-Job #42 abgeschlossen
  └─▶ Auto-CVE-Job #43 angelegt (triggered_by='auto-post-patch')
        └─▶ run_cve_job(43, hosts) als asyncio.Task
```

### CVE Execution Engine (cve_runner.py)

Eigenständiges Modul ohne Abhängigkeit von `routers/` (vermeidet zirkuläre Imports).

```
run_cve_job(job_id, hosts)
  ├─ PatchJob → status = 'running'
  ├─ für jeden Host:
  │    ├─ SSH-Verbindung aufbauen (asyncssh)
  │    ├─ dpkg / rpm Pakete auslesen
  │    ├─ OSV.dev Batch-API abfragen
  │    ├─ Severity berechnen (CVSS3-Score → CRITICAL/HIGH/MEDIUM/LOW)
  │    ├─ Ergebnis in CVEChecks speichern
  │    └─ PatchResult aktualisieren
  └─ PatchJob → status = 'success' / 'failed'
```

---

## 🔗 WebSocket & Live Streaming

### WebSocket Verbindung für Job-Logs

```python
# Backend
@app.websocket("/ws/jobs/{job_id}/log")
async def websocket_endpoint(ws: WebSocket, job_id: int):
    await ws.accept()
    
    try:
        # Alte Logs (falls noch im Buffer) senden
        old_logs = db.get_job_logs(job_id)
        for log_line in old_logs:
            await ws.send_json({
                "log": log_line.content,
                "timestamp": log_line.created_at
            })
        
        # Live-Stream subscriben
        job_stream = LOG_STREAMS.get(job_id)
        if job_stream:
            async for line in job_stream:
                await ws.send_json({
                    "log": line,
                    "timestamp": datetime.now().isoformat()
                })
        
        # Connection halten bis Job komplett
        while True:
            job = db.get_job(job_id)
            if job.status in ["success", "failed", "partial"]:
                await ws.send_json({
                    "status": "completed",
                    "final_status": job.status,
                    "completed_at": job.completed_at
                })
                break
            await asyncio.sleep(1)
    
    except Exception as e:
        await ws.send_json({
            "error": str(e)
        })
    finally:
        await ws.close()
```

```typescript
// Frontend (Vue 3)
const streamJobLog = (jobId: number) => {
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  const ws = new WebSocket(`${protocol}//${window.location.host}/ws/jobs/${jobId}/log`);
  
  const term = new Terminal();
  term.open(document.getElementById("terminal"));
  
  ws.onmessage = (event) => {
    const data = JSON.parse(event.data);
    
    if (data.log) {
      term.write(data.log);  // xterm.js output
    } else if (data.status === "completed") {
      term.write(`\r\n[${data.final_status.toUpperCase()}]`);
      ws.close();
    }
  };
  
  ws.onerror = (error) => {
    term.write(`\r\n[ERROR] ${error}`);
  };
};
```

---

## 🗄️ Datenbank-Design

### Wichtige Relationen

```
        ┌──────────────┐
        │    users     │
        │ (admin, user,│
        │   viewer)    │
        └──────┬───────┘
               │ 1:N
        ┌──────▼───────────────┐
        │  jobs                │
        │  (running, success,  │
        │   failed, partial)   │
        └──────┬───────────────┘
               │ 1:N (Log für jeden Host + Job)
        ┌──────▼───────────┐
        │  job_logs        │
        │  (per host)      │
        │  (status, output)│
        └──────────────────┘

        ┌──────────────────┐
        │  hosts           │
        │  (all servers)   │
        │  (status, os)    │
        └────────┬─────────┘
                 │ N:N (Viele Jobs pro Host)
                 │ (über job_logs)

        ┌──────────────────┐
        │  schedules       │
        │  (cron jobs)     │
        │  (enabled/pause) │
        └──────────────────┘

        ┌──────────────────┐
        │  alerts          │
        │  (email, webhook)│
        │  (trigger type)  │
        └──────────────────┘

        ┌──────────────────┐
        │  audit_logs      │
        │  (all actions)   │
        │  (immutable)     │
        └──────────────────┘
```

### Concurrency & Locking

SQLite WAL-Mode ermöglicht **Concurrent Reads & Single Writer**:

```sql
-- Sehr wichtig!
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;
PRAGMA synchronous=NORMAL;  -- Balance zwischen Safety & Speed
```

**Implication:**
- Viele Reader können gleichzeitig lesen
- Nur Ein Writer gleichzeitig (keine DB-Level Locks nötig)
- aiosqlite nutzt Connection Pool für async queries

---

## 📅 Scheduler & Cron Jobs

### Scheduler Architecture

```python
# Backend: Scheduler Daemon läuft permanent

class CronScheduler:
    def __init__(self):
        self.running = False
        self.job_task = None
    
    async def start(self):
        """Scheduler daemon starten"""
        self.running = True
        self.job_task = asyncio.create_task(self._tick())
    
    async def _tick(self):
        """Alle 60 Sekunden checken"""
        while self.running:
            # Alle Schedules checken
            schedules = db.get_enabled_schedules()
            for schedule in schedules:
                # next_run bereits?
                if schedule.next_run <= datetime.now():
                    # Job in Queue enqueuen
                    await self.enqueue_job(schedule)
                    
                    # next_run aktualisieren
                    cron = croniter(schedule.cron_expression)
                    schedule.next_run = cron.get_next(datetime)
                    schedule.last_run = datetime.now()
                    db.save(schedule)
            
            await asyncio.sleep(60)  # Nächster Tick
    
    async def enqueue_job(self, schedule):
        """Job zur Execution Queue hinzufügen"""
        job = db.create_job(
            name=f"Scheduled: {schedule.name}",
            target=schedule.target,
            scheduled_id=schedule.id
        )
        
        # Queue (via asyncio Task)
        asyncio.create_task(
            execute_patch_job(job.id)
        )
```

---

## ❌ Fehlerbehandlung

### Exception Hierarchy

```python
# backend/app/exceptions.py

class AutoPatchException(Exception):
    """Base exception"""
    pass

class AuthenticationError(AutoPatchException):
    """Login/Token Fehler"""
    pass

class AuthorizationError(AutoPatchException):
    """Permission Fehler"""
    pass

class HostNotFoundError(AutoPatchException):
    """Host nicht in DB"""
    pass

class JobAlreadyRunningError(AutoPatchException):
    """Job läuft bereits"""
    pass

class AnsibleExecutionError(AutoPatchException):
    """Ansible Playbook Fehler"""
    pass

class SSHConnectionError(AutoPatchException):
    """SSH zu Host fehlgeschlagen"""
    pass
```

### Error Response Format

```json
{
  "error": "HostNotFoundError",
  "message": "Host with ID 999 not found",
  "status_code": 404,
  "timestamp": "2026-05-15T10:30:00Z",
  "request_id": "req_abc123"  // For debugging
}
```

---

## 🔒 Sicherheits-Architektur

### Bedrohungsmodell

```
1. Authentication/Authorization
   ✓ JWT mit expiration
   ✓ Password hashing (bcrypt)
   ✓ RBAC (Role-Based Access Control)
   ✗ Rate-Limiting (TODO #4)
   ✗ Account Lockout (TODO #4)

2. Data Protection
   ✓ HTTPS in Production (TLS 1.3)
   ✓ DB Foreign Keys
   ✓ SQL Injection Prevention (aiosqlite parameterized queries)
   ✗ Input Validation (TODO #3 - Pydantic)
   ✗ CSRF Protection (TODO)

3. Secret Management
   ✗ SECRET_KEY hardcoded (TODO #1)
   ✗ SSH Keys im /app/data unverschlüsselt (TODO)
   ✗ SMTP password im plaintext (TODO)

4. Audit & Monitoring
   ✓ Audit-Log (unveränderlich)
   ✗ Structured Logging (TODO #5)
   ✗ Sentry/Error-Tracking (TODO #9)
   ✗ Prometheus Metrics (TODO #9)

5. Network Security
   ✓ SSH für Ansible (kein plaintext)
   ✓ Reverse Proxy (nginx) in Prod
   ✗ CORS (TODO - restrict to localhost)
   ✗ Rate-Limiting (TODO)
```

---

## 📈 Scalability & Performance

### Current State

**Single-Node Deployment:**
```
┌─ SQLite DB (Single file)
│  └─ WAL-Mode (max ~5 concurrent writes)
│
└─ Max Parallel Hosts: 5 (via semaphore)
   └─ Throughput: ~50-100 hosts/hour
```

**Limitations:**
- SQLite nicht für High-Concurrency geeignet
- Single-Node SPOF (Single Point of Failure)
- No clustering/redundancy

### Future Scalability (P3)

**Multi-Node Setup:**
```
┌─ PostgreSQL (Clustered, HA)
├─ Redis (Session Store, Job Queue)
├─ Kubernetes Pods (Auto-Scaling)
├─ Prometheus + Grafana (Monitoring)
└─ ELK Stack (Log Aggregation)
```

**Improvements:**
- [ ] PostgreSQL für Multi-Node Concurrency
- [ ] Redis für Job Queue & Session Store
- [ ] Kubernetes für Stateless Scaling
- [ ] Load Balancing (Round-Robin)
- [ ] Database Replication & Backups

---

## 📚 Referenzen

- **API-Dokumentation:** `docs/API.md`
- **Changelog:** `docs/CHANGELOG.md`
- **Developer Guide:** `docs/DEVELOPMENT.md`
- **Deployment:** `docs/DEPLOYMENT.md`
- **OpenPoints:** `openpoints.md`

---

*Letzte Überprüfung: 21. Mai 2026*
