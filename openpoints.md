# AutoPatch Manager — Open Points & Improvement Suggestions

**Version:** 0.5.0 — Mai 2026

---

## Inhaltsverzeichnis

1. [Erledigt / Implementiert](#erledigt--implementiert)
2. [Wichtige Punkte (P1)](#wichtige-punkte-p1)
3. [Empfohlene Punkte (P2)](#empfohlene-punkte-p2)
4. [Optionale Verbesserungen (P3)](#optionale-verbesserungen-p3)

---

## Erledigt / Implementiert

**Security & Konfiguration**
- [x] Secrets Management: `backend/app/config.py` (pydantic-settings), `.env.example`, keine hardcoded Keys mehr
- [x] Rate-Limiting & Brute-Force-Schutz (slowapi): Login 5/5min, Jobs 10/min, Account-Lockout 5× → 15min; `RATELIMIT_ENABLED`-Env-Var für Tests
- [x] LDAP / Active Directory Authentifizierung (optional): `backend/app/ldap_auth.py`, ldap3, Fallthrough auf lokale Auth
- [x] Input-Validation: Pydantic-Validatoren in `schemas.py` (Hostname-Regex, IP-Format, SSH-User, Port-Range, Passwort-Mindestlänge 8, Username-Regex, Feldlängen); `ChangePasswordRequest`-Model; `UserCreate`/`UserUpdate` mit Field-Constraints
- [x] Error-Handling: `backend/app/exceptions.py` mit zentralen FastAPI-Exception-Handlern (HTTPException, RequestValidationError, catch-all); standardisiertes JSON-Format `{error, status, message, details}`

**Beobachtbarkeit**
- [x] Strukturiertes Logging: `python-json-logger` + optionales `structlog` (`backend/app/logger.py`)
- [x] RSyslog-Weiterleitung: `RSYSLOG_HOST` / `RSYSLOG_PORT` / `RSYSLOG_PROTOCOL`
- [x] Monitoring: `/health`, `/health/db`, Prometheus-Hook (optional), Sentry-Integration

**Tests**
- [x] Basis-Scaffold: `conftest.py`, `test_health.py`, `test_auth.py`, `test_api.py`, `pytest.ini`
- [x] CRUD-Tests: Hosts, Settings, Playbooks, Scheduler, Reports
- [x] Coverage-Gate in CI (`--cov-fail-under=50`, realistisch ohne SSH-Mocks)
- [x] CI-Fixes: bcrypt auf `<4.0.0` gepinnt (passlib 1.7.4-Kompatibilität); `DATA_DIR` + `RATELIMIT_ENABLED` vor Imports in `conftest.py`

**Features**
- [x] CVE-Feed: OSV.dev Batch-API, dpkg-query, Schweregrade, Übersichtsseite, Modal
- [x] Playbook-Manager: CRUD + Ausführung, Dry-Run, Ziel-Auswahl
- [x] Wartungsfenster: Wochentag + Zeitbereich, Scheduler-Integration
- [x] SSH-Terminal: xterm.js + WebSocket + asyncssh
- [x] Facts-Collector: Kernel, CPU, RAM, Disk, Uptime per SSH
- [x] Globale Suche: Command Palette Ctrl+K, Hosts/Jobs/Audit
- [x] Dark Mode: Tailwind `darkMode: class`, Pinia Store, Toggle
- [x] Inline-Hilfe: F1-Panel, Markdown-Rendering, 13+ Routen

**Desktop UX (0.5.0)**
- [x] Globales Layout: feste linke Sidebar (kollapsibel 224 px / 56 px) ersetzt TopNavBar; WS-Status, Dark-Mode-Toggle, User-Info im Sidebar-Footer; `stores/sidebar.js` mit localStorage-Persistenz
- [x] HostsView: Kompakt-Tabelle mit Suche, Gruppen- + OS-Filter-Pills, sortierbare Spalten, Hover-Reveal-Aktionsbuttons, Host-Count-Footer; Dark Mode
- [x] DashboardView: Stat-Cards mit Icons, laufende-Jobs-Alert, „Zuletzt ausgeführt"-Tabelle, „Handlungsbedarf"-Hosts-Liste; kein HostCard-Grid mehr
- [x] JobsView: Spaltenfehler behoben (`triggered_by` jetzt gerendert), Suche + Status-Filter-Pills, Dark Mode; `JobRow`-Komponente inline aufgelöst
- [x] SettingsView: 2-Spalten-Desktop-Layout (SSH-Key links, Ansible + SMTP rechts, LDAP volle Breite), LDAP-Toggle in Sektions-Header, Dark Mode
- [x] Restliche Views Desktop-angepasst + Dark Mode: `ReportsView`, `UsersView`, `AuditLogView`, `PlaybooksView`, `MaintenanceView`, `SchedulerView`, `NotificationsView`, `CVEView` — einheitliche Tabellen-/Karten-Pattern, konsistente Badge-Dark-Varianten, Modal-Dark-Mode

**Infrastruktur (0.5.0)**
- [x] Multi-Stage Dockerfile: Node 20 Alpine baut Frontend (`npm install && npm run build`), Python-Stage kopiert `dist/` via `COPY --from=frontend`
- [x] `frontend/package-lock.json` erzeugt
- [x] `.dockerignore` hinzugefügt (node_modules, data/, __pycache__, tests)
- [x] Docker-Startfehler behoben: WORKDIR → `/app/backend`; CMD → `uvicorn main:app`
- [x] `python-json-logger` Format-String auf `%(field)s`-Syntax migriert (3.x-Kompatibilität); Pin `<4.0` in requirements.txt

**Dokumentation**
- [x] `docs/API.md`, `docs/ARCHITECTURE.md`, `docs/DEVELOPMENT.md`
- [x] `docs/handbuch.md` (13 Kapitel)
- [x] `README.md` vollständig überarbeitet
- [x] `docs/DEPLOYMENT.md`: Docker Prod-Setup, nginx + SSL, Backup/Restore, Upgrade-Prozedur, Runbook

---

## Wichtige Punkte (P1)

### 1. Versionierung & Release-Management

Vorschlag: Conventional Commits, `python-semantic-release`, automatisches Changelog/Tags in CI.

Effort: 3–4h | Impact: Releasequalität

---


### 2. Verteilter Lockout (Redis)

Aktuell: prozess-lokaler In-Memory-Lockout — verliert Zustand bei Container-Restart und skaliert nicht auf mehrere Replikas.

Lösung: Redis als Session-Store für Fehlversuche.

Effort: 2–3h + Redis-Integration | Impact: Sicherheit bei Scale-Out

---

## Empfohlene Punkte (P2)

### 4. PWA Offline-Banner

- Offline-Fallback UI („Keine Verbindung"-Banner)
- Caching-Strategie dokumentieren (Network-First vs. Cache-First)

Effort: 3–4h | Impact: UX

---

### 5. Database-Migrations (Alembic)

Aktuell: manuelle `ALTER TABLE`-Migration in `database.py`. Für komplexere Schemaänderungen empfehlenswert.

```bash
pip install alembic
alembic init backend/alembic
alembic revision --autogenerate -m "initial"
```

Effort: 4–5h | Impact: Wartbarkeit

---

### 6. Code-Formatierung standardisieren

- `black` + `isort` + `pre-commit`-Hooks
- Flake8-Regeln überprüfen (E301, E302 nicht blind ignorieren)

Effort: 2–3h | Impact: Code-Qualität

---

### 7. CI/CD ausbauen

- Coverage-Reports (Cobertura/HTML) als Artefakt publishen
- Docker-Image mit Version-Tag pushen
- Auto-Deploy zu Staging bei `main`-Push
- Frontend vitest einführen

Effort: 4–6h | Impact: Pipeline-Qualität

---

## Optionale Verbesserungen (P3)

| Punkt | Effort | Impact |
|-------|--------|--------|
| Frontend Unit-Tests (vitest) | 12–16h | Qualität |
| SQLite → PostgreSQL (Multi-Node) | 20+ h | Skalierung |
| Ansible Vault für Secrets | 4–5h | Sicherheit |
| Multi-Language Support (i18n) | 6+ h | Globalisierung |
| HTTP-Caching-Header + DB-Index-Analyse | 4–6h | Performance |

---

*Letzte Aktualisierung: 18. Mai 2026 — v0.5.1*
