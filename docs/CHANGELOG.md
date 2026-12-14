# AutoPatch Manager — Changelog

Alle wesentlichen Änderungen werden in dieser Datei dokumentiert.  
Format orientiert sich an [Keep a Changelog](https://keepachangelog.com/de/1.0.0/).

---

## [0.12.0] — 11.12.2026

### Geändert
- Neues Erscheinungsbild: graues helles Design, kompakte Seitenleiste, dunkles Design folgt der Systemeinstellung

### Behoben
- Fehlerhafte Zeilen in `style.css`

---

## [0.11.2] — 04.12.2026

### Geändert
- Von Debian als „unimportant“ geführte CVEs zählen nicht mehr als Critical/High/KEV, sondern als eigene Kategorie `UNIMPORTANT`

---

## [0.11.1] — 04.12.2026

### Sicherheit
- `docker-compose.yml` reicht `SECRET_KEY` in den Container durch (vorher galt der Entwickler-Standard); nach dem Update müssen sich alle neu anmelden

### Neu
- Checkmk: `GET /api/cve/checkmk` (Lese-Token `CHECKMK_TOKEN`) mit CISA-KEV-Abgleich, Agent- und Check-Plugin, siehe `docs/CHECKMK.md`

### Behoben
- CVE-Check (Debian/Ubuntu) fragt OSV mit Quellpaket-Name und -Version ab (vorher Binärpakete, Funde fehlten)
- Beim Kernel zählt nur die laufende Version
- OSV-Folgeseiten werden gelesen; nicht geladene Details werden markiert

---

## [0.11.0] — Juni 2026

### Neu

#### Lynis Security Audit (`/lynis`)
- Neues Ansible-Playbook `lynis_audit.yml`: installiert bzw. aktualisiert Lynis (`apt-get install --only-upgrade`), führt `lynis audit system` aus und gibt Score, Warnungen und Vorschläge als `LYNIS_JSON`-Marker aus
- Neue DB-Tabelle `LynisResults`: `hardening_index`, `warnings`, `suggestions`, `lynis_version`, `details_json` (Warnungs- und Vorschlagstexte als JSON-Array), Index auf `(host_id, checked_at DESC)`
- Backend-Router `routers/lynis.py`: `GET /api/lynis/summary` (neuester Eintrag je Host) und `GET /api/lynis/host/{id}` (letzte 12 Audits mit Details)
- Neuer View `LynisView` (`/lynis`): Host-Tabelle mit farbigen Score-Balken (grün ≥ 80, gelb ≥ 60, rot < 60), aufsteigend nach Score sortiert; Klick auf Host lädt Audit-Historie; Klick auf Historien-Zeile zeigt Detail-Panel mit Warnungen (rot) und Vorschlägen (gelb) im Format `TEST_ID | Beschreibung`
- Dashboard: neues Widget „Lynis Hardening Score" mit Mini-Fortschrittsbalken je Host (nur Hosts mit vorhandenem Audit)
- Sidebar: neuer Eintrag „Lynis Audit" mit Schloss-Icon
- Job-Typ `lynis` ergänzt (`schemas.py`, `routers/jobs.py`): beim Anlegen wird das Playbook „Lynis Audit" automatisch aus der Datenbank aufgelöst

#### Job-Status `partial`
- Ansible Exit-Code 4 (nur nicht erreichbare Hosts, keine Task-Fehler) ergibt jetzt `partial` statt `failed`
- `PatchResults.status` erhält `success` für erreichbare Hosts bei `partial`-Job
- `Hosts.status` erhält `ok` bei `partial`-Job
- `PatchJobs.status`-CHECK-Constraint um `partial` erweitert

### Geändert
- **Jobs-Ansicht**: Live-Log-Panel entfernt → Log-Modal (Klick auf Job-Zeile oder Log-Icon öffnet Ansible-Log in einem Dialog)
- **Jobs-Ansicht**: Nur letzte 20 Jobs werden geladen (Backend-Limit war 100)
- **Jobs-Ansicht**: Neues Log-Icon (Dokument) in jeder Zeile — erscheint beim Hover neben den übrigen Aktions-Buttons
- **Lynis-Playbook**: `printf` durch `echo` ersetzt (robustere Ausgabe in `stdout_lines[0]` auf allen Shells)

### Behoben
- `_status_map` in `patch_runner.py` kannte keinen Eintrag für `partial` → `Hosts.status`-UPDATE schlug mit IntegrityError fehl und ließ den Job im Status `running` hängen
- `PatchResults`-UPDATE mit `status='partial'` schlug wegen CHECK-Constraint fehl (erlaubt: `pending/running/success/failed/skipped`)
- `h.group` in `/api/lynis/summary`-Query war reserviertes SQL-Schlüsselwort → leere Ergebnisliste; korrigiert auf `h.group_name AS 'group'`

### Schema-Änderungen
- Neu: `LynisResults (id, host_id, job_id, hardening_index, warnings, suggestions, lynis_version, details_json, checked_at)`
- `PatchJobs.status`: CHECK-Constraint ergänzt um `partial`
- `PatchJobs.job_type`: CHECK-Constraint ergänzt um `lynis`
- `ScheduledJobs.job_type`: CHECK-Constraint ergänzt um `lynis`

---

## [0.10.0] — Mai 2026

### Neu

#### Staged Rollouts (`/rollouts`)
- Neuer View und Backend-Router `routers/rollouts.py` + `rollout_runner.py`
- Rollout-Plan mit N Stages anlegen: Ziel (alle / Gruppe / Host-ID), Pause (Minuten), Freigabe-Gate
- Stage-Ausführung sequenziell mit `asyncio.Event`-basiertem Approval-Mechanismus (24 h Timeout)
- Echtzeit-Fortschritt via WebSocket (`rollout_update`); Stage-Fortschrittsbalken im Frontend
- Freigeben / Abbrechen / Löschen per Button; Statusampel (draft → running → paused → done / failed)
- DB: neue Tabellen `Rollouts` + `RolloutStages` mit automatischer Migration

#### Compliance Score
- A–F-Badge pro Host in der Hosts-Übersicht (A = aktuell + kein HIGH/CRITICAL CVE, F = CRITICAL offen)
- Score-Berechnung aus CVEChecks (critical_count, high_count) + letztem erfolgreichem Patch-Datum
- Neuer Endpoint `GET /api/compliance/summary` — alle Hosts mit Score, CVE-Zählern, letztem Patch-Datum
- Score wird beim Laden der Hosts-Seite automatisch im Hintergrund abgerufen

#### CVE-Alerting
- Täglich automatischer CVE-Check aller Hosts (via `scheduler.py`, 23-h-Cooldown)
- Schweregrad-Schwelle konfigurierbar: `HIGH + CRITICAL` oder `CRITICAL only`
- Bei Treffer: Notification an alle konfigurierten E-Mail/Webhook-Empfänger mit Top-Findings
- Neue Settings: `cve_alert_enabled`, `cve_alert_severity`, `cve_alert_last_run`
- Neuer Tab „Alerting" in den Einstellungen

#### Before/After Paket-Diff
- `patch_apt`-Role erfasst Paketliste vor und nach dem Patching (`AUTOPATCH_DIFF`-Marker)
- `patch_runner.py` parst Diff (upgraded / added / removed) und speichert ihn als JSON in `PatchResults.packages_diff`
- Lila Diff-Icon in der Jobs-Tabelle (nur bei erfolgreichen Patch-Jobs) → aufklappbare Diff-Tabelle

#### SBOM / Paketverlauf
- Nach jedem erfolgreichen Patch wird der vollständige Paketstand in `HostPackageSnapshots` gespeichert
- Endpoint `GET /api/compliance/host/{id}/packages` liefert neuesten Snapshot (Name + Version)
- Endpoint `GET /api/compliance/host/{id}/diff` liefert letzte 10 Paket-Diffs mit Job-Referenz
- DB: neue Tabelle `HostPackageSnapshots` mit Index auf `(host_id, recorded_at DESC)`

#### Ansible Lint
- `✓ Lint`-Button auf jeder Playbook-Karte
- Backend: `POST /api/playbooks/{id}/lint` führt `ansible-lint --nocolor -p` in einem Temp-File aus (30 s Timeout)
- Ergebnis wird inline unter der Karte angezeigt: grün (sauber) oder rot mit vollständiger Lint-Ausgabe
- `ansible-lint>=6.0.0` in `requirements.txt` ergänzt

#### Host-Variablen (JSON)
- Jeder Host kann beliebige Ansible-Variablen als JSON bekommen (z.B. `proxy_env`, `ansible_become_user`)
- Feld `host_vars TEXT` in der `Hosts`-Tabelle (automatische Migration)
- `inventory_export.py` mergt host_vars direkt in den Inventory-Eintrag — überschreiben globale Einstellungen
- Aufklappbarer JSON-Editor im Host-Formular mit Syntax-Validierung

#### Proxy-Konfiguration
- Neuer Tab „Proxy" in den Einstellungen: Toggle, http_proxy, https_proxy, no_proxy
- Proxy wird als Ansible `proxy_env` extra-vars an alle Patch-Playbooks übergeben
- Test-Button `⚡ Verbindung testen` — Backend testet Erreichbarkeit von `security.debian.org` durch den Proxy; zeigt Latenz oder Fehler
- Settings: `proxy_enabled`, `proxy_http`, `proxy_https`, `proxy_no_proxy`

### Geändert
- **Jobs-UI**: Rerun-Button (grün) für abgeschlossene Jobs; Stop/Cancel-Button (rot) für laufende/ausstehende Jobs
- **Jobs-UI**: WS-Reconnect löst automatisches `fetchAll()` aus — Status bleibt nach Verbindungsunterbrechung aktuell
- **Startup**: hängende Jobs (`running`/`pending`) werden beim Start auf `failed` gesetzt (Crash-Recovery)
- **patch_apt-Role**: `become: true` explizit im Playbook gesetzt (verhindert Permission-Denied bei `/var/log/autopatch`)
- **apt_upgrade_type**: Korrektur `dist-upgrade` → `dist` in `group_vars/all.yml` und `roles/patch_apt/vars/main.yml`
- **Ansible Roles Path**: `roles_path = /app/ansible/roles` absolut in `ansible.cfg` gesetzt + relativer Symlink

### Schema-Änderungen
- `Hosts`: + `host_vars TEXT`
- `PatchResults`: + `packages_diff TEXT`
- Neu: `HostPackageSnapshots (id, host_id, job_id, packages, recorded_at)`
- Neu: `Rollouts (id, name, status, current_stage, created_by, created_at, started_at, finished_at)`
- Neu: `RolloutStages (id, rollout_id, stage_order, name, target_type, target_value, delay_minutes, require_approval, job_id, status)`
- Settings: `proxy_enabled`, `proxy_http`, `proxy_https`, `proxy_no_proxy`, `cve_alert_enabled`, `cve_alert_severity`, `cve_alert_last_run`

---

## [0.9.0] — Mai 2026

### Neu
- **Swagger UI / ReDoc self-hosted**: API-Dokumentation unter `/api/docs` und `/api/redoc` wird offline ausgeliefert — keine CDN-Abhängigkeit im Browser; Assets werden beim Docker-Build heruntergeladen; automatischer CDN-Fallback in der Entwicklungsumgebung
- **Company-Schriften**: `AvenirNextLTPro-Regular.otf`, `-Medium.ttf` und `-Bold.ttf` aus dem Corporate Design Manual extrahiert und in `frontend/public/fonts/` abgelegt — keine Font-404-Fehler mehr

### Geändert
- **Handbücher-iframe**: `srcdoc`-Sandbox ersetzt durch Blob-URL (`URL.createObjectURL`) — TOC-Anker-Links und `↑`-Back-to-Top-Links funktionieren jetzt korrekt innerhalb des iframes, ohne die Elternseite zu beeinflussen
- **Swagger/ReDoc-URLs**: `/docs` → `/api/docs`, `/redoc` → `/api/redoc`; `API.md` und `DEVELOPMENT.md` entsprechend aktualisiert
- HTML-Handbücher neu generiert: alle TOC-Links geprüft, 0 broken links

### Behoben
- CI/CD `backend-format`-Stage: `black`/`isort`-Formatierungsfehler in `manuals.py` und `main.py` behoben
- `ARCHITECTURE.md`: kaputten TOC-Link repariert (Kapitelüberschrift „Job Execution" → „Patch-Job Execution")

---

## [0.8.0] — Mai 2026

### Neu
- **CVE-Export**: ↓ CSV- und ↓ JSON-Download im CVE-Modal — sichtbar wenn Findings vorhanden; clientseitiger Download via Blob
- **System-Log- und Audit-Log-Export**: ↓ CSV und ↓ JSON in SystemLogsView und AuditLogView (Admin)
- **Handbücher-Seite** (`/manuals`, Admin): HTML-Dateien aus `docs/` werden automatisch eingelesen und im iframe angezeigt; eigene HTML-Dateien zusätzlich hochladbar
- **Scheduler: Jetzt ausführen** (`POST /api/scheduler/{id}/run`): startet einen geplanten Job sofort, unabhängig vom Cron-Zeitplan; leitet anschließend zur Jobs-Ansicht weiter

### Geändert
- `JobTargetForm`: Schaltfläche „CVE-Check (OSV)" → „CVE-Check" (Scan-Methode ist ein separater Toggle)
- Hilfe-Texte für `/jobs` und `/scheduler` überarbeitet: Vergleichstabelle Jobs vs. Scheduler, Dry-Run-Beschreibung

### Behoben
- `JobsView`: Formular wird beim Öffnen von „+ Neuer Job" jetzt immer zurückgesetzt
- Dry-Run-Modal: Job-Typ-Toggle ausgeblendet — Dry-Run unterstützt nur Patching, kein CVE-Check

---

## [0.7.0] — Mai 2026

### Neu

#### CVE-Check via Trivy
- Neuer Endpoint `POST /api/cve/trivy/{host_id}`: führt `trivy rootfs --scanners vuln --vuln-type os --format json` per SSH auf dem Ziel-Host aus (Timeout 6 Minuten)
- Ergebnis wird mit `ecosystem='trivy'` in `CVEChecks` gespeichert; `fixed_version` je Paket grün im Modal angezeigt

#### CVE-Scan-Verlauf
- `GET /api/cve/history/{host_id}`: letzte 5 Scan-Zusammenfassungen (ohne `results_json`)
- CVE-Modal: kompakte History-Tabelle mit Datum, Ecosystem und Schweregrad-Zählern; aktueller Scan hervorgehoben

#### CVE als Job-Typ
- Neues Feld `job_type TEXT DEFAULT 'patch' CHECK(job_type IN ('patch','cve_check'))` in `PatchJobs` und `ScheduledJobs`
- CVE-Check (OSV) als vollwertiger Job-Typ: manuell startbar und als Zeitplan einplanbar
- Neues Modul `backend/cve_runner.py`: eigenständiger async CVE-Runner (`run_cve_job`) ohne zirkuläre Abhängigkeiten zu `routers/`

#### Automatischer CVE-Check nach dem Patchen
- Nach jedem abgeschlossenen Patch-Job wird automatisch ein neuer `cve_check`-Job angelegt (`triggered_by='auto-post-patch'`) und asynchron ausgeführt

#### Playbook-Auswahl für Jobs und Zeitpläne
- `PatchJobs` und `ScheduledJobs`: neues Feld `playbook_id` (FK → `Playbooks`)
- Bei gesetzter `playbook_id`: Inhalt aus DB laden, in Tempfile schreiben, `ansible-playbook <tempfile>` aufrufen
- Ohne `playbook_id`: OS-basiertes Standard-Playbook (bisheriges Verhalten)
- Jobs-Ansicht und Scheduler-Ansicht: Playbook-Auswahl in den Formularen; entfällt automatisch bei `job_type='cve_check'`

#### Weitere Ergänzungen
- `POST /api/facts/{host_id}` liest `VERSION_ID` aus `/etc/os-release` und schreibt den Wert in `Hosts.os_version`
- Hosts: optionales Freitextfeld `comment`, im Host-Modal bearbeitbar

### Geändert
- CVE-Modal: OSV/Trivy-Umschalter (inline `MethodToggle`-Komponente); Footer zeigt OSV.dev-Link oder „Trivy" je nach aktiver Methode
- Host-Modal: `max-h-[92vh]` + `overflow-y-auto` für kleinere Bildschirme
- Jobs- und Scheduler-Ansicht: Job-Typ-Umschalter (Patching / CVE-Check) und Playbook-Auswahl; lila CVE-Badge in der Tabelle

### Datenbank-Migrationen (automatisch beim Start)

| Tabelle | Neue Spalte |
|---------|-------------|
| `Hosts` | `comment TEXT` |
| `PatchJobs` | `playbook_id INTEGER REFERENCES Playbooks(id)` |
| `PatchJobs` | `job_type TEXT NOT NULL DEFAULT 'patch'` |
| `ScheduledJobs` | `playbook_id INTEGER REFERENCES Playbooks(id)` |
| `ScheduledJobs` | `job_type TEXT NOT NULL DEFAULT 'patch'` |

---

## [0.6.2] — Mai 2026

### Neu
- Code-Formatierung standardisiert: `pyproject.toml` mit black (line-length=120) und isort (profile=black); `.pre-commit-config.yaml` für lokale Git-Hooks
- CI/CD: `backend-format`-Job (black --check + isort --check bei jedem Push/MR)
- CI/CD: Coverage-Report als Cobertura-Artefakt; GitLab rendert Zeilenabdeckung in MR-Diffs
- CI/CD: Docker-Image zusätzlich mit Versionsnummer aus `VERSION`-Datei getaggt (`:0.6.2` neben `:latest` und `:<sha>`)
- CI/CD: `deploy-staging`-Job bei Push auf `main`
- CI/CD: `frontend-test`-Job (vitest, 7 Unit-Tests für `useAuthStore` und `useJobsStore`)
- `VERSION`-Datei als Single Source of Truth für die Versionsnummer

### Geändert
- Flake8 ignore-Liste von 15 auf 5 Codes reduziert (E203, E265, E401, W503, W504)

---

## [0.6.1] — Mai 2026

### Neu
- `DELETE /api/jobs/{id}?force=true`: Admin-Override zum Löschen laufender/ausstehender Jobs; Frontend zeigt explizite Warnung vor dem Erzwingen

### Behoben
- Rate-Limiter: `RATELIMIT_ENABLED=false` wurde als truthy String `'false'` gelesen → Variable zu `RATELIMIT_DISABLED=1` umbenannt; `SlowAPIMiddleware` wird nur noch registriert wenn Rate-Limiting aktiv ist
- Account-Lockout: `_failed.pop()` wurde bei `locked_until=0` aufgerufen und setzte den Zähler vor jedem Versuch zurück — `pop()` greift jetzt nur noch beim echten Ablauf der Sperre
- Playbooks: `UNIQUE`-Verletzung bei doppeltem Namen gab 500 → 409 Conflict
- Scheduler: `POST /api/scheduler`-Antwort enthielt kein `cron_expr`-Feld

---

## [0.6.0] — Mai 2026

### Neu
- **SSH-Key-Einspielen per Passwort** (`POST /api/sshkeys/deploy`): einmaliger Passwort-Login, Public Key in `~/.ssh/authorized_keys` des Ziel-Hosts schreiben; Frontend mit Host-/User-/Passwort-Auswahl und Status-Toast
- **System-Logs-Ansicht** (`/syslogs`, nur Admin): In-Memory-Ringpuffer (2000 Einträge, `RingBufferHandler`); Level-Filter (ALL/DEBUG/INFO/WARNING/ERROR/CRITICAL), Freitextsuche, Auto-Refresh (5 s), Auto-Scroll, Traceback-Expand, TXT-Download
- **Ansible: strukturierter Ergebnis-Rückfluss**: `AUTOPATCH_JSON`-Marker in Ansible-Rollen (`patch_apt`, `patch_zypper`, `gather_updates`); `packages_updated` und `reboot_required` werden automatisch in `PatchResults` und `Hosts` geschrieben; `inventory_export.py` generiert `hosts.yml` aus der DB vor jedem Lauf

### Geändert
- CVE-Schweregrad-Erkennung vollständig überarbeitet: vollständiger CVSS-v3-Score-Rechner; Zwei-Phasen-OSV-Abfrage (Batch-IDs per `querybatch` + parallele Einzelabrufe `/v1/vulns/{id}` mit Semaphore 30); Paketlimit aufgehoben (Chunk-Größe 1000)
- CVE-Modal: lädt vollständige Findings automatisch nach, wenn nur Summary-Daten (`initialResult` ohne `findings`-Array) vorliegen

### Behoben
- CVE: „Invalid Date" im Modal — `_store()` gibt jetzt `checked_at` im Return-Dict zurück
- CVE: Alle Schweregrade zeigten UNKNOWN — OSV `querybatch` liefert nur Stubs; vollständige Daten kommen jetzt per Einzelabruf
- Ansible: selbstreferenzielle Vars-Ausdrücke (`{{ zypper_update_type }}`) führten zu Rekursion — durch direkte Defaultwerte ersetzt

---

## [0.5.2] — Mai 2026

### Neu
- SettingsView: RSyslog-Sektion (Host, Port, Protokoll UDP/TCP) mit Status-Indikator
- `logger.py`: `reconfigure_syslog()` für Live-Austausch des `SysLogHandler` ohne Neustart; `apply_db_rsyslog_settings()` liest DB-Werte beim Startup
- Änderung eines `rsyslog_*`-Settings löst sofortiges `reconfigure_syslog()` aus

---

## [0.5.1] — Mai 2026

### Geändert
- Vollständiger Dark Mode für: ReportsView, UsersView (Modal + Host-Permissions), AuditLogView, SchedulerView, NotificationsView (Card-Grid 3-spaltig auf xl)
- PlaybooksView, MaintenanceView, CVEView: `h1`-Größe auf `text-xl` vereinheitlicht

---

## [0.5.0] — Mai 2026

### Neu
- **Desktop-Sidebar** (`AppSidebar.vue`): ersetzt TopNavBar; kollapsibel 224 px / 56 px (localStorage-Persistenz); WS-Status-Indikator, Dark-Mode-Toggle, Benutzerinfo + Logout im Footer; Admin-Links nur für Admin-Rolle; `stores/sidebar.js` (Pinia)
- **HostsView**: Kompakt-Tabelle ersetzt HostCard-Grid; Suche, Gruppen-/OS-Filter-Pills, sortierbare Spalten, Hover-Reveal-Aktionen (Facts, CVE, Terminal, Edit, Delete)
- **DashboardView**: 4 Stat-Cards mit Icons, Laufende-Jobs-Alert-Banner, „Zuletzt ausgeführt"- und „Handlungsbedarf"-Tabellen
- **JobsView**: Suchfeld + Status-Filter-Pills, `triggered_by`-Spalte, vollständiger Dark Mode
- **SettingsView**: 2-Spalten-Grid (xl), LDAP-Toggle im Sektions-Header, „Gespeichert"-Toast mit Fade-Animation
- **Multi-Stage Dockerfile**: Node-Build-Stage + Python-Runtime-Stage — kein manuelles `npm run build` mehr nötig
- `docs/DEPLOYMENT.md`: vollständige Produktionsdokumentation (Docker-Schnellstart, nginx + SSL, Backup, Restore, Upgrade, Monitoring, Runbook)

### Geändert
- `App.vue`: Layout auf `flex h-screen` umgestellt (Sidebar + scrollbarer Hauptbereich)
- `docker-compose.yml`: `frontend/dist`-Volume entfernt (jetzt im Docker-Image enthalten)

### Behoben
- `backend/app/logger.py`: `JsonFormatter`-Format-String auf `%(field)s`-Syntax migriert (python-json-logger ≥ 3.x)
- `requirements.txt`: `python-json-logger` auf `<4.0` gepinnt

---

## [0.4.0] — Mai 2026

### Neu
- **CVE-Feed via OSV.dev**: SSH-basierte Paketerfassung (`dpkg-query` / `rpm`); Batch-Abfrage gegen OSV.dev API; Schweregrade CRITICAL/HIGH/MEDIUM/LOW mit CVSS-Mapping; CVE-Übersichtsseite `/cve`, CVEModal mit Severity-Filter und cve.org-Links; Backend: `routers/cve.py`
- **LDAP / Active Directory**: optionale Authentifizierung via ldap3; Auto-Provisioning beim ersten Login; Rollen-Mapping über `memberOf`-Gruppen; Fallthrough auf lokale Auth bei NOT_FOUND; Bind-Passwort nur via `LDAP_BIND_PASSWORD`-Umgebungsvariable
- **Secrets-Management**: `backend/app/config.py` (pydantic-settings, `.env`-Datei, Warnung bei Dev-Fallback)
- **Pydantic-Validierung** in `schemas.py`: HostCreate/Update (RFC-1123-Hostname, IP, SSH-User, Port-Bereich), JobCreate, SettingUpdate, Passwörter, Benutzer
- **Zentrales Error-Handling** (`app/exceptions.py`): strukturiertes JSON `{error, status, message}` für HTTP-Fehler, Validierungsfehler und unbehandelte Exceptions
- **Tests**: `test_playbooks.py`, `test_scheduler.py`, `test_reports.py` mit Auth-Prüfungen

### Geändert
- HostCard: Shield-Button für direkten CVE-Check; SettingsView: LDAP-Sektion; UsersView: `auth_source`-Badge (lokal / LDAP)

### Behoben
- `bcrypt` auf `>=3.2.0,<4.0.0` gepinnt (passlib-Kompatibilität)
- Rate-Limiting in Tests: `RATELIMIT_ENABLED=false` per `conftest.py` vor allen Imports gesetzt
- CVE: `awk`-Quoting-Bug durch `dpkg-query --format` ersetzt

---

## [0.3.0] — Mai 2026

### Neu
- **Dark Mode**: Sonne/Mond-Toggle in NavBar; `dark:`-Varianten in allen Komponenten; `stores/theme.js` (Pinia)
- **Globale Suche** (Ctrl+K): `CommandPalette.vue` mit debounced Suche (280 ms) über Hosts, Jobs und Audit-Log; Tastaturnavigation, Esc zum Schließen; Backend: `GET /api/search`
- **Hilfe-Panel** (F1): `HelpPanel.vue` als Slide-over von rechts; kontextsensitiv (routenspezifische Texte in `helpTexts.js`); Markdown-Rendering via `marked`
- **Facts-Collector**: `FactsModal.vue` mit Kernel, CPU, RAM, Disk, Uptime, Load, Paketanzahl; RAM/Disk-Fortschrittsbalken; `POST /api/facts/{host_id}` via asyncssh
- **Playbook-Manager** (`/playbooks`, Admin): CRUD + Ausführen mit Ziel (alle / Gruppe / Host) und Dry-Run; Ergebnis erscheint als `[Playbook] <Name>`-Job
- **Wartungsfenster** (`/maintenance`, Admin): Zeitfenster für Scheduler (Wochentage + UTC-Bereich, Geltungsbereich: alle / Gruppe / Host); `_in_window()`-Prüfung vor jeder Ausführung
- **SSH-Terminal im Browser** (`TerminalModal.vue`, xterm.js, WebSocket `/ws/terminal/{host_id}`)
- **SSH-Key-Generierung**: ed25519 / RSA-4096, Public-Key-Download als `autopatch_id.pub`

---

## [0.2.0] — Mai 2026

### Neu
- Company-Branding: Logo in NavBar, Login-Seite im Company-Design (marineblauer Hintergrund)
- **Inventory-Sync**: Hosts aus `ansible/inventory/hosts.yml` importieren (Modus: merge / replace + Vorschau-Dialog)
- **Audit-Log**: unveränderliches Protokoll sicherheitsrelevanter Aktionen (Login, Job, Host, User, Settings, SSH-Key, Inventory-Sync)
- **Benachrichtigungen**: E-Mail (SMTP) + Webhook (Teams/Slack/Mattermost); Trigger: on_success / on_failure / on_always; Test-Button
- **Cron-Scheduler**: zeitgesteuerte Patch-Jobs via croniter; automatische `next_run`-Berechnung nach jeder Ausführung
- **SSH-Key-Verwaltung**: Upload, Fingerprint-Anzeige, Konnektivitätstest
- **Dry-Run**: Ansible-Lauf im `--check`-Modus ohne Änderungen
- **RBAC**: 3 Rollen (admin / user / viewer) mit `UserHostPermissions`
- **Strukturiertes Logging** (JSON): python-json-logger + structlog; RSyslog-Weiterleitung
- **Rate-Limiting** (slowapi): Login 5/5 min, Jobs 10/min; Account-Lockout (5 Fehlversuche → 15 min Sperre)
- **GitLab CI/CD**: lint (flake8), frontend-build, docker-build, deploy
- Monitoring: `/health`, `/health/db`, Prometheus (optional), Sentry (optional)
- `docs/handbuch.md`: Benutzerhandbuch (13 Kapitel)

---

## [0.1.0] — April 2026

### Neu
- Grundgerüst: FastAPI Backend + Vue 3 / Vite / TailwindCSS Frontend
- SQLite-Datenbank (WAL-Modus) mit vollständigem Schema
- Docker + docker-compose (Single-Container-Deployment)
- Ansible-Rollen: `patch_apt`, `patch_zypper`, `gather_updates`, `reboot`
- WebSocket-Live-Logging (`ConnectionManager` Broadcast)
- JWT-Authentifizierung mit passlib/bcrypt
- Hosts CRUD (Debian / Ubuntu / SUSE)
- Patch-Jobs mit OS-gruppierten Ansible-Playbook-Ausführungen
- Reports-Ansicht mit Job-Historie und Host-Einzelreport
