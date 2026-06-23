# AutoPatch Manager — API-Dokumentation

**Version:** 0.5.0  
**Stand:** Mai 2026  
**Framework:** FastAPI 0.111.0

---

## 📖 Übersicht

Die API des AutoPatch Manager wird automatisch von **FastAPI** generiert und ist interaktiv dokumentiert.

### Swagger UI (OpenAPI Interactive)

**URL:** `http://localhost:8000/api/docs` (Entwicklung) oder `https://autopatch.example.com/api/docs` (Produktion)

Diese Seite zeigt:
- ✅ Alle Endpoints mit HTTP-Methoden
- ✅ Request-/Response-Schemas (JSON)
- ✅ Try-it-out Funktionalität (Requests direkt testen)
- ✅ Authentifizierung (JWT-Token eingeben)
- ✅ Error-Codes & Status-Meanings

### ReDoc (Lesbare Dokumentation)

**URL:** `http://localhost:8000/api/redoc`

Alternative, lesbarere Dokumentation.

---

## 🔐 Authentifizierung

### JWT-Token

Alle Endpoints außer `/auth/login` benötigen ein gültiges JWT-Token im Header:

```bash
Authorization: Bearer <your_jwt_token>
```

### Token beziehen (Login)

**Request:**
```bash
POST /auth/login
Content-Type: application/json

{
  "username": "admin",
  "password": "admin"
}
```

**Response (201 Created):**
```json
{
  "access_token": "eyJhbGc...",
  "token_type": "bearer",
  "expires_in": 3600
}
```

### Token nutzen

```bash
curl -H "Authorization: Bearer eyJhbGc..." http://localhost:8000/api/hosts
```

---

## 📋 Wichtigste Endpoints

### **Dashboard & Status**

#### `GET /api/dashboard`
Gibt Übersicht mit Kennzahlen zurück.

**Response:**
```json
{
  "total_hosts": 42,
  "up_to_date": 38,
  "reboot_needed": 2,
  "errors": 2,
  "running_jobs": 1
}
```

#### `GET /health`
Basis Health-Check (keine Auth erforderlich).

**Response:**
```json
{
  "status": "ok",
  "timestamp": "2026-05-15T10:30:00Z"
}
```

#### `GET /health/db`
Detaillierter Health-Check mit DB-Status.

---

### **Hosts verwalten**

#### `GET /api/hosts`
Alle Hosts auflisten (Viewer+ können sehen).

**Query-Parameter:**
- `skip`: Offset (default: 0)
- `limit`: Limit (default: 100)
- `status`: Filter nach Status (z.B. `ok`, `error`, `updating`)

**Response:**
```json
[
  {
    "id": 1,
    "hostname": "web-01.example.com",
    "ip_address": "192.168.1.100",
    "os_type": "ubuntu",
    "os_version": "22.04",
    "status": "ok",
    "last_patch": "2026-05-14T02:30:00Z",
    "ssh_user": "ansible",
    "ssh_port": 22,
    "comment": "Produktions-Webserver"
  }
]
```

#### `POST /api/hosts`
Neuen Host anlegen (Admin only).

**Request:**
```json
{
  "hostname": "new-server.example.com",
  "ip_address": "192.168.1.101",
  "os_type": "debian",
  "ssh_user": "ansible",
  "ssh_port": 22,
  "comment": "Optionaler Freitext-Kommentar"
}
```

#### `GET /api/hosts/{host_id}`
Einzelnen Host abrufen.

#### `PUT /api/hosts/{host_id}`
Host bearbeiten (Admin only).

#### `DELETE /api/hosts/{host_id}`
Host löschen (Admin only).

---

### **Patch-Jobs**

#### `GET /api/jobs`
Alle Jobs auflisten.

**Response:**
```json
[
  {
    "id": 42,
    "name": "Weekly Patch - 2026-05-15",
    "status": "success",
    "hosts_count": 10,
    "success_count": 10,
    "failed_count": 0,
    "created_at": "2026-05-15T02:00:00Z",
    "completed_at": "2026-05-15T02:45:30Z"
  }
]
```

#### `POST /api/jobs`
Neuen Job starten.

**Request-Felder:**

| Feld | Typ | Pflicht | Beschreibung |
|------|-----|:-------:|-------------|
| `name` | string | ja | Job-Name (1–200 Zeichen) |
| `job_type` | `"patch"` \| `"cve_check"` | nein | Standard: `"patch"` |
| `target_type` | `"all"` \| `"group"` \| `"host"` | ja | Ziel-Auswahl |
| `target_value` | string | nein | Gruppen-Name oder Host-ID |
| `playbook_id` | integer | nein | ID eines gespeicherten Playbooks (nur bei `job_type=patch`) |
| `triggered_by` | string | nein | Standard: `"manual"` |

**Beispiel — Patch aller Hosts mit Standard-Playbook:**
```json
{
  "name": "Emergency Patch",
  "job_type": "patch",
  "target_type": "all"
}
```

**Beispiel — Patch mit benutzerdefiniertem Playbook:**
```json
{
  "name": "Custom Patch",
  "job_type": "patch",
  "target_type": "group",
  "target_value": "production",
  "playbook_id": 3
}
```

**Beispiel — CVE-Check:**
```json
{
  "name": "Wöchentlicher CVE-Scan",
  "job_type": "cve_check",
  "target_type": "all"
}
```

**Response (202 Accepted):**
```json
{
  "id": 43,
  "status": "pending"
}
```

#### `GET /api/jobs/{job_id}`
Job-Details abrufen.

#### `GET /api/jobs/{job_id}/log`
Job-Log abrufen (wenn noch im Speicher).

**Response:**
```json
{
  "job_id": 42,
  "log_content": "PLAY [Patch Linux Systems] ***\n...",
  "status": "completed"
}
```

#### `WebSocket /ws/jobs/{job_id}/log`
Live-Log-Streaming (WebSocket).

**Beispiel (JavaScript):**
```javascript
const ws = new WebSocket("ws://localhost:8000/ws/jobs/43/log");
ws.onmessage = (event) => {
  console.log("Log:", event.data);
};
```

---

### **Dry-Run**

#### `POST /api/dry-run`
Dry-Run starten (prüft Updates ohne Installation).

**Request:**
```json
{
  "target": "all",
  "group_name": null,
  "host_id": null
}
```

**Response (202 Accepted):**
```json
{
  "dry_run_id": "dr_20260515_001",
  "status": "running"
}
```

#### `WebSocket /ws/dry-run/{dry_run_id}`
Live-Streaming des Dry-Run-Logs.

---

### **Scheduler (Cron-Jobs)**

#### `GET /api/scheduler`
Alle Zeitpläne auflisten (Admin only).

**Response:**
```json
[
  {
    "id": 1,
    "name": "Wöchentlicher CVE-Scan",
    "job_type": "cve_check",
    "cron_expr": "0 2 * * 0",
    "target_type": "all",
    "target_value": null,
    "playbook_id": null,
    "enabled": 1,
    "last_run": "2026-05-12T02:00:00Z",
    "next_run": "2026-05-19T02:00:00Z"
  }
]
```

#### `POST /api/scheduler`
Neuen Zeitplan anlegen (Admin only).

**Request-Felder:**

| Feld | Typ | Pflicht | Beschreibung |
|------|-----|:-------:|-------------|
| `name` | string | ja | Zeitplan-Name |
| `job_type` | `"patch"` \| `"cve_check"` | nein | Standard: `"patch"` |
| `cron_expr` | string | ja | Cron-Ausdruck (5 Felder) |
| `target_type` | `"all"` \| `"group"` \| `"host"` | ja | Ziel-Auswahl |
| `target_value` | string | nein | Gruppen-Name oder Host-ID |
| `enabled` | integer | nein | `1` = aktiv, `0` = pausiert |
| `playbook_id` | integer | nein | Playbook-Referenz (nur bei `patch`) |

**Beispiel — Patch-Zeitplan:**
```json
{
  "name": "Wöchentliches Patching",
  "job_type": "patch",
  "cron_expr": "0 2 * * 0",
  "target_type": "all",
  "enabled": 1,
  "playbook_id": null
}
```

**Beispiel — CVE-Check-Zeitplan:**
```json
{
  "name": "Monatlicher CVE-Scan",
  "job_type": "cve_check",
  "cron_expr": "0 3 1 * *",
  "target_type": "all",
  "enabled": 1
}
```

#### `PUT /api/scheduler/{schedule_id}`
Zeitplan bearbeiten (Admin only). Nur übermittelte Felder werden aktualisiert; `playbook_id: null` entfernt die Playbook-Referenz explizit.

#### `DELETE /api/scheduler/{schedule_id}`
Zeitplan löschen (Admin only).

---

### **Benachrichtigungen (Alerts)**

#### `GET /api/alerts`
Alle Benachrichtigungen auflisten (Admin only).

**Response:**
```json
[
  {
    "id": 1,
    "name": "IT-Ops Email",
    "type": "email",
    "target": "it-ops@example.com",
    "trigger": "on_failure",
    "enabled": true
  }
]
```

#### `POST /api/alerts`
Neue Benachrichtigung erstellen (Admin only).

**Request:**
```json
{
  "name": "Slack Notification",
  "type": "webhook",
  "target": "https://hooks.slack.com/services/...",
  "trigger": "always"
}
```

#### `POST /api/alerts/{alert_id}/test`
Test-Nachricht versenden (Admin only).

---

### **Einstellungen (Settings)**

#### `GET /api/settings`
Alle Einstellungen abrufen (Admin only).

**Response:**
```json
{
  "app_title": "AutoPatch Manager",
  "max_parallel_hosts": 5,
  "reboot_after_patch": false,
  "ansible_inventory": "/app/ansible/inventory/hosts.yml",
  "smtp_host": "mail.example.com",
  "smtp_port": 587
}
```

#### `PUT /api/settings`
Einstellungen aktualisieren (Admin only).

#### `POST /api/settings/ssh-key`
SSH-Key hochladen (Admin only).

**Request (multipart/form-data):**
```
file: <private_key.pem>
```

#### `GET /api/settings/ssh-key/public`
Öffentlichen SSH-Key abrufen (Admin only).

#### `POST /api/settings/connectivity-test`
Konnektivitätstest durchführen (Admin only).

**Request:**
```json
{
  "host_ids": [1, 2, 3]
}
```

**Response:**
```json
{
  "successful": [1, 2],
  "failed": [3],
  "details": {
    "1": "ok",
    "3": "Connection refused"
  }
}
```

---

### **Benutzerverwaltung**

#### `GET /api/users`
Alle Benutzer auflisten (Admin only).

#### `POST /api/users`
Neuen Benutzer erstellen (Admin only).

**Request:**
```json
{
  "username": "john.doe",
  "full_name": "John Doe",
  "password": "secure_password",
  "role": "user"
}
```

#### `PUT /api/users/{user_id}`
Benutzer bearbeiten (Admin only).

#### `DELETE /api/users/{user_id}`
Benutzer löschen (Admin only).

#### `PUT /api/users/{user_id}/hosts`
Host-Berechtigungen für User setzen (Admin only).

**Request:**
```json
{
  "allowed_host_ids": [1, 2, 5]
}
```

#### `GET /api/users/{user_id}/hosts`
Erlaubte Hosts für User abrufen (Admin only).

---

### **Inventory-Sync**

#### `POST /api/inventory/sync`
Inventory-Sync durchführen (Admin only).

**Request:**
```json
{
  "mode": "merge",
  "preview": false
}
```

Modi:
- `merge`: Neue Hosts anlegen, bestehende aktualisieren
- `replace`: Alle Hosts löschen und neu anlegen

**Response:**
```json
{
  "synced_count": 8,
  "created_count": 3,
  "updated_count": 5,
  "deleted_count": 0,
  "message": "Inventory synced successfully"
}
```

#### `POST /api/inventory/sync/preview`
Vorschau-Sync durchführen (Admin only).

**Response:**
```json
{
  "to_create": ["web-02", "api-02"],
  "to_update": ["web-01"],
  "to_delete": []
}
```

---

### **CVE-Feed**

#### `POST /api/cve/check/{host_id}`
CVE-Check via OSV.dev für einen Host durchführen (Admin only).  
Verbindet sich per SSH, liest installierte Pakete und befragt die OSV.dev Batch-API.

**Response:**
```json
{
  "id": 12,
  "host_id": 1,
  "checked_at": "2026-05-15T10:00:00Z",
  "ecosystem": "Debian:12",
  "total_packages": 312,
  "critical_count": 2,
  "high_count": 5,
  "medium_count": 12,
  "low_count": 8,
  "findings": [
    {
      "osv_id": "GHSA-xxxx-xxxx-xxxx",
      "cve_id": "CVE-2024-0727",
      "package": "openssl",
      "version": "3.0.2-1",
      "fixed_version": null,
      "severity": "CRITICAL",
      "score": 9.1,
      "summary": "PKCS12 Denial of Service"
    }
  ]
}
```

#### `POST /api/cve/trivy/{host_id}`
CVE-Check via Trivy für einen Host durchführen (Admin only).  
Führt `trivy rootfs --scanners vuln --vuln-type os --format json --quiet /` per SSH auf dem Ziel-Host aus. Erfordert, dass Trivy auf dem Ziel-Host installiert ist. Timeout: 6 Minuten.

**Response:** identisch zu `POST /api/cve/check/{host_id}`, jedoch:
- `ecosystem` = `"trivy"`
- `fixed_version` enthält die korrigierte Paketversion, sofern bekannt

#### `GET /api/cve/check/{host_id}`
Letztes gespeichertes Ergebnis abrufen (inkl. vollständiger `findings`-Liste).

#### `GET /api/cve/history/{host_id}`
Letzte 5 Scan-Zusammenfassungen abrufen (ohne `findings`-Details).

**Response:**
```json
[
  {
    "id": 12,
    "checked_at": "2026-05-21T03:00:00Z",
    "ecosystem": "Debian:12",
    "total_packages": 312,
    "critical_count": 2,
    "high_count": 5,
    "medium_count": 12,
    "low_count": 8
  }
]
```

#### `GET /api/cve/summary`
Übersicht aller Hosts mit letztem Check-Ergebnis (Admin only).

---

### **Facts**

#### `POST /api/facts/{host_id}`
Systeminfo per SSH ermitteln (Admin only).  
Schreibt `os_version` (aus `VERSION_ID` in `/etc/os-release`) automatisch in die Host-Datenbank zurück.

**Response:**
```json
{
  "hostname": "web-01",
  "os_version": "22.04",
  "kernel": "6.1.0-21-amd64",
  "cpu_count": 4,
  "ram_total_mb": 8192,
  "ram_used_mb": 3400,
  "disk_total_gb": 100,
  "disk_used_gb": 42,
  "uptime_hours": 128,
  "load_avg": [0.5, 0.7, 0.6],
  "package_count": 312
}
```

---

### **Suche**

#### `GET /api/search?q={query}`
Globale Suche über Hosts, Jobs und Audit-Log.

**Response:**
```json
{
  "hosts": [...],
  "jobs": [...],
  "audit": [...]
}
```

---

### **Playbooks**

#### `GET /api/playbooks` — Alle Playbooks auflisten (Admin only)
#### `POST /api/playbooks` — Neues Playbook anlegen (Admin only)
#### `PUT /api/playbooks/{id}` — Playbook bearbeiten (Admin only)
#### `DELETE /api/playbooks/{id}` — Playbook löschen (Admin only)
#### `POST /api/playbooks/{id}/run` — Playbook ausführen (Admin only)

---

### **Wartungsfenster**

#### `GET /api/maintenance` — Alle Wartungsfenster auflisten (Admin only)
#### `POST /api/maintenance` — Neues Fenster anlegen (Admin only)
#### `PUT /api/maintenance/{id}` — Fenster bearbeiten (Admin only)
#### `DELETE /api/maintenance/{id}` — Fenster löschen (Admin only)

---

### **Terminal (WebSocket)**

#### `WS /ws/terminal/{host_id}`
SSH-Terminal-Session im Browser (Admin only).  
Verbindet xterm.js-Frontend direkt mit dem Ziel-Host per asyncssh.

---

### **Reports**

#### `GET /api/reports`
Alle Job-Reports auflisten.

**Query-Parameter:**
- `start_date`: Von (ISO 8601)
- `end_date`: Bis (ISO 8601)
- `status`: Filter nach Status

**Response:**
```json
[
  {
    "job_id": 42,
    "name": "Weekly Patch",
    "hosts_count": 10,
    "success_count": 9,
    "failed_count": 1,
    "success_rate": 90,
    "duration_seconds": 2730,
    "created_at": "2026-05-15T02:00:00Z",
    "completed_at": "2026-05-15T02:45:30Z"
  }
]
```

#### `GET /api/reports/{job_id}`
Detaillierter Report für einen Job.

---

### **Audit-Log**

#### `GET /api/audit`
Audit-Log auflisten (Admin only).

**Query-Parameter:**
- `action`: Filter nach Aktion (z.B. `login`, `host_create`, `job_create`)
- `user`: Filter nach Benutzer
- `limit`: Limit (default: 100)

**Response:**
```json
[
  {
    "id": 1,
    "timestamp": "2026-05-15T10:30:00Z",
    "action": "job_create",
    "user": "admin",
    "details": "Job #42 started (all hosts)",
    "status": "success"
  }
]
```

---

### /api/lynis — Lynis Security Audit

#### `GET /api/lynis/summary`

Neuester Lynis-Audit-Eintrag je Host (alle Hosts, auch ohne Audit).

**Antwort:**
```json
[
  {
    "id": 3,
    "hostname": "server01",
    "ip": "192.0.2.81",
    "group": "monitoring",
    "hardening_index": 63,
    "warnings": 4,
    "suggestions": 64,
    "lynis_version": "3.1.1",
    "checked_at": "2026-06-23T08:15:00Z",
    "job_id": 64
  }
]
```

Hosts ohne Audit liefern `hardening_index: null`.

---

#### `GET /api/lynis/host/{host_id}`

Letzte 12 Audit-Einträge für einen Host inkl. Warnungs- und Vorschlags-Details.

**Antwort:**
```json
[
  {
    "id": 12,
    "hardening_index": 63,
    "warnings": 4,
    "suggestions": 64,
    "lynis_version": "3.1.1",
    "checked_at": "2026-06-23T08:15:00Z",
    "job_id": 64,
    "details": {
      "warnings": [
        "BOOT-5122 | Set a password on GRUB bootloader",
        "SSH-7408 | Consider hardening SSH configuration"
      ],
      "suggestions": [
        "AUTH-9286 | Configure minimum password age",
        "KRNL-6000 | Enable sysrq accounting"
      ]
    }
  }
]
```

---

## 🔄 Request/Response Format

### Erfolgreiche Requests (2xx)

```json
{
  "data": { ... },
  "message": "Operation successful"
}
```

### Fehler-Responses (4xx, 5xx)

```json
{
  "error": "Not Found",
  "details": "Host with ID 999 does not exist",
  "status_code": 404
}
```

---

## 🔗 HTTP-Status-Codes

| Code | Bedeutung | Beispiel |
|------|-----------|----------|
| `200` | OK | GET /api/hosts |
| `201` | Created | POST /api/hosts |
| `202` | Accepted | POST /api/jobs (Async) |
| `204` | No Content | DELETE /api/hosts/1 |
| `400` | Bad Request | Invalid JSON |
| `401` | Unauthorized | Fehlender Token |
| `403` | Forbidden | Keine Permission |
| `404` | Not Found | Host nicht existent |
| `409` | Conflict | Job läuft bereits |
| `422` | Unprocessable Entity | Validierungsfehler |
| `500` | Internal Server Error | Backend-Fehler |

---

## 🛠️ Häufige Use-Cases

### 1. Job starten & Log streamen

```javascript
// Job starten
const jobRes = await fetch('/api/jobs', {
  method: 'POST',
  headers: {
    'Authorization': `Bearer ${token}`,
    'Content-Type': 'application/json'
  },
  body: JSON.stringify({
    name: 'Emergency Patch',
    target: 'all'
  })
});

const { job_id } = await jobRes.json();

// WebSocket für Live-Log
const ws = new WebSocket(`ws://localhost:8000/ws/jobs/${job_id}/log`);
ws.onmessage = (event) => {
  console.log(event.data);
};
```

### 2. Alle Hosts einer Gruppe patchen

```javascript
const res = await fetch('/api/jobs', {
  method: 'POST',
  headers: {
    'Authorization': `Bearer ${token}`,
    'Content-Type': 'application/json'
  },
  body: JSON.stringify({
    name: 'Patch Production',
    target: 'group',
    group_name: 'production'
  })
});
```

### 3. Scheduler anlegen (täglich um 03:00 Uhr)

```javascript
const res = await fetch('/api/scheduler/schedules', {
  method: 'POST',
  headers: {
    'Authorization': `Bearer ${token}`,
    'Content-Type': 'application/json'
  },
  body: JSON.stringify({
    name: 'Daily Patch',
    cron_expression: '0 3 * * *',
    target: 'all'
  })
});
```

### 4. Dry-Run & Log abrufen

```javascript
const res = await fetch('/api/dry-run', {
  method: 'POST',
  headers: {
    'Authorization': `Bearer ${token}`,
    'Content-Type': 'application/json'
  },
  body: JSON.stringify({ target: 'all' })
});

// WebSocket für Streaming
const { dry_run_id } = await res.json();
const ws = new WebSocket(`ws://localhost:8000/ws/dry-run/${dry_run_id}`);
```

---

## 📝 Anmerkungen

- **WebSocket URLs:** Im Browser automatisch auf `wss://` (SSL) upgraden, wenn HTTPS verwendet
- **CORS:** Nur Origin `http://localhost:8080` (Frontend) in Dev. Muss in Prod konfiguriert werden
- **Token-Gültigkeitsdauer:** Standard 1 Stunde (in Settings konfigurierbar)
- **Rate-Limiting:** Geplant (siehe openpoints.md #4)

---

**Weitere Details:** Siehe `docs/ARCHITECTURE.md` für Datenfluss und `docs/DEVELOPMENT.md` für Backend-Extension.
