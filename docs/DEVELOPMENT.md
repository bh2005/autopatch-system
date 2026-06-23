# AutoPatch Manager — Developer-Dokumentation

**Version:** 0.4.0  
**Stand:** Mai 2026  
**Zielgruppe:** Backend-, Frontend- und DevOps-Entwickler

---

## 📑 Inhaltsverzeichnis

1. [Umgebung Setup](#umgebung-setup)
2. [Projekt-Struktur](#projekt-struktur)
3. [Testing-Strategie](#testing-strategie)
4. [Branching & Git-Workflow](#branching--git-workflow)
5. [Commit-Konventionen](#commit-konventionen)
6. [Pre-Commit Hooks](#pre-commit-hooks)
7. [Debugging & Troubleshooting](#debugging--troubleshooting)
8. [Contributing Guidelines](#contributing-guidelines)

---

## 🚀 Umgebung Setup

### Voraussetzungen

- **Python:** 3.11+ (für Backend)
- **Node.js:** 18+ LTS (für Frontend)
- **Docker:** 24+ (optional, für Container-Entwicklung)
- **Git:** 2.30+

### 1. Repository klonen

```bash
git clone https://github.com/bh2005/autopatch-system.git
cd auto_patch
```

### 2. Backend Setup

#### A. Python Virtual Environment

```bash
# Windows (PowerShell)
python -m venv venv
.\venv\Scripts\Activate.ps1

# macOS/Linux (Bash)
python3 -m venv venv
source venv/bin/activate
```

#### B. Dependencies installieren

```bash
cd backend
pip install -r requirements.txt
pip install -r requirements-dev.txt  # Testing & Linting Tools
```

**requirements-dev.txt sollte enthalten:**
```
pytest>=7.4.0
pytest-asyncio>=0.21.0
pytest-cov>=4.1.0
black>=23.0.0
isort>=5.13.0
flake8>=6.0.0
mypy>=1.0.0
```

#### C. Datenbank initialisieren

```bash
python -c "import sqlite3; c=sqlite3.connect('../data/autopatch.db'); c.executescript(open('../schema.sql').read()); c.close()"
```

#### D. Backend starten

```bash
uvicorn backend.main:app --reload --port 8000
```

- API verfügbar unter: `http://localhost:8000`
- Swagger UI: `http://localhost:8000/api/docs`
- ReDoc: `http://localhost:8000/api/redoc`

---

### 3. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

- Frontend verfügbar unter: `http://localhost:5173`

---

### 4. Docker-Setup (optional)

Für Entwicklung mit Docker Compose:

```bash
docker-compose -f docker-compose.yml up -d
```

- API: `http://localhost:8000`
- Frontend: `http://localhost:8080`
- Datenbank wird in `./data/autopatch.db` persistiert
- SSH-Keys werden in `./data/` gespeichert

---

## 📁 Projekt-Struktur

```
auto_patch/
├── backend/
│   ├── main.py                      # FastAPI App Entrypoint
│   ├── config.py                    # Konfiguration (zentralisiert)
│   ├── requirements.txt             # Production Dependencies
│   ├── requirements-dev.txt         # Development Dependencies
│   ├── app/
│   │   ├── __init__.py
│   │   ├── auth.py                  # JWT & Authentifizierung
│   │   ├── database.py              # SQLite Connection Pool
│   │   ├── models/                  # Pydantic Models
│   │   │   ├── requests.py          # Request-Schemas
│   │   │   └── responses.py         # Response-Schemas
│   │   ├── routers/                 # API Endpoints
│   │   │   ├── hosts.py             # Host Management
│   │   │   ├── jobs.py              # Patch Jobs
│   │   │   ├── scheduler.py         # Cron Scheduling
│   │   │   ├── users.py             # User Management
│   │   │   ├── settings.py          # Application Settings
│   │   │   ├── alerts.py            # Notifications
│   │   │   ├── inventory.py         # Inventory Sync
│   │   │   ├── reports.py           # Job Reports
│   │   │   └── audit.py             # Audit-Log
│   │   ├── exceptions.py            # Custom Exceptions
│   │   ├── logger.py                # Structured Logging
│   │   ├── deps.py                  # Dependency Injection
│   │   ├── patch_runner.py          # Job Execution Engine
│   │   └── scheduler.py             # Cron Job Manager
│   └── tests/                       # Unit Tests
│       ├── conftest.py              # Pytest Fixtures
│       ├── test_auth.py
│       ├── test_hosts.py
│       ├── test_jobs.py
│       ├── test_scheduler.py
│       └── ...
│
├── frontend/
│   ├── package.json
│   ├── vite.config.js
│   ├── tsconfig.json
│   ├── src/
│   │   ├── main.ts                  # Vue App Entrypoint
│   │   ├── router/                  # Vue Router Config
│   │   ├── stores/                  # Pinia State Management
│   │   ├── components/              # Vue Components
│   │   ├── views/                   # Page Views
│   │   ├── services/                # API Client
│   │   ├── types/                   # TypeScript Interfaces
│   │   ├── assets/                  # Static Files
│   │   └── App.vue
│   ├── tests/                       # Unit Tests (vitest)
│   │   └── unit/
│   │       ├── components/
│   │       ├── stores/
│   │       └── services/
│   └── public/                      # PWA Icons, manifest.json
│
├── ansible/
│   ├── inventory/
│   │   ├── hosts.yml                # Host Inventory
│   │   └── group_vars/              # Group-specific Variables
│   ├── patch.yml                    # Main Patch Playbook
│   ├── gather_updates.yml           # Dry-Run Playbook
│   ├── roles/                       # Reusable Roles
│   │   ├── system_facts/
│   │   ├── update_check/
│   │   └── patch_system/
│   └── ansible.cfg
│
├── docs/
│   ├── handbuch.md                  # Benutzerhandbuch
│   ├── API.md                       # API-Dokumentation
│   ├── DEVELOPMENT.md               # Diese Datei
│   ├── ARCHITECTURE.md              # System-Architektur
│   ├── DEPLOYMENT.md                # Deployment-Guide
│   ├── BACKUP.md                    # Backup-Strategie
│   └── RUNBOOK.md                   # Operatives Runbook
│
├── docker/
│   ├── Dockerfile                   # Production Image
│   ├── Dockerfile.dev               # Development Image
│   └── entrypoint.sh
│
├── schema.sql                       # Database Schema
├── docker-compose.yml               # Local Dev Stack
├── Dockerfile                       # Production Image
├── .gitlab-ci.yml                   # CI/CD Pipeline
├── .gitignore
├── openpoints.md                    # Improvement Tracking
├── README.md                        # Project Overview
└── changelog.txt                    # Version History

```

---

## 🧪 Testing-Strategie

### Backend Testing

#### Setup

```bash
cd backend
pip install pytest pytest-asyncio pytest-cov
```

#### Tests schreiben

Ort: `backend/tests/`

**Beispiel: `test_auth.py`**
```python
import pytest
from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)

@pytest.mark.asyncio
async def test_login_success():
    response = client.post("/auth/login", json={
        "username": "admin",
        "password": "admin"
    })
    assert response.status_code == 200
    assert "access_token" in response.json()

@pytest.mark.asyncio
async def test_login_invalid_credentials():
    response = client.post("/auth/login", json={
        "username": "admin",
        "password": "wrong"
    })
    assert response.status_code == 401
```

#### Umgebungsvariablen für Tests

| Variable | Beschreibung | Standard |
|---|---|---|
| `DATA_DIR` | Verzeichnis für die SQLite-Datenbank | `/app/data` |
| `RATELIMIT_ENABLED` | Rate-Limiter aktivieren (`true`/`false`) | `true` |

`conftest.py` setzt beide Variablen automatisch vor dem ersten Import, sodass Tests
ein isoliertes Temp-Verzeichnis verwenden und nicht gegen Rate-Limits laufen.

#### Tests ausführen

```bash
# Alle Tests
pytest

# Mit Coverage
pytest --cov=. --cov-report=html

# Spezifische Test-Datei
pytest tests/test_auth.py

# Mit Verbose Output
pytest -v

# Watch-Mode (pytest-watch)
ptw
```

#### Coverage-Ziel: **Mindestens 50%** (realistisch ohne SSH/Ansible-Mocks)

```bash
pytest --cov=. --cov-report=term-missing --cov-fail-under=50
```

---

### Frontend Testing

#### Setup

```bash
cd frontend
npm install --save-dev vitest @vitest/ui @vitest/coverage-v8 @vue/test-utils happy-dom
```

#### Tests schreiben

Ort: `frontend/tests/unit/`

**Beispiel: `components/LoginForm.spec.ts`**
```typescript
import { describe, it, expect } from 'vitest';
import { mount } from '@vue/test-utils';
import LoginForm from '@/components/LoginForm.vue';

describe('LoginForm', () => {
  it('renders login form', () => {
    const wrapper = mount(LoginForm);
    expect(wrapper.find('input[type="text"]').exists()).toBe(true);
    expect(wrapper.find('input[type="password"]').exists()).toBe(true);
  });

  it('submits login on button click', async () => {
    const wrapper = mount(LoginForm);
    await wrapper.find('input[type="text"]').setValue('admin');
    await wrapper.find('input[type="password"]').setValue('password');
    await wrapper.find('button').trigger('click');
    
    expect(wrapper.emitted('login')).toBeTruthy();
  });
});
```

#### Tests ausführen

```bash
# Alle Tests
npm run test

# Watch-Mode
npm run test:watch

# Mit Coverage
npm run test:coverage

# UI (interaktiv)
npm run test:ui
```

---

### Ansible Testing

#### Mit Molecule

```bash
pip install molecule docker molecule-docker

cd ansible
molecule init scenario -d docker

# Tests ausführen
molecule test

# Einzelne Steps
molecule create
molecule converge
molecule verify
molecule destroy
```

---

## 🌳 Branching & Git-Workflow

### Strategie: Trunk-Based Development

Wir verwenden einen vereinfachten Trunk-Based Workflow für schnelle Iteration.

### Branches

```
main                    # Production-Ready Code
  ├─ feature/auth-2fa  # Feature-Branch
  ├─ bugfix/login-issue # Bugfix-Branch
  └─ docs/api-doc      # Documentation-Branch
```

### Workflow

#### 1. Feature starten

```bash
git checkout main
git pull origin main
git checkout -b feature/my-new-feature
```

#### 2. Code committen (Conventional Commits)

```bash
git add .
git commit -m "feat: add new endpoint /api/hosts/sync"
```

Oder mit Scope:

```bash
git commit -m "feat(hosts): add bulk import functionality"
git commit -m "fix(scheduler): fix timezone handling in cron"
git commit -m "docs(api): add authentication section"
git commit -m "test(jobs): add unit tests for job execution"
```

#### 3. Pull Request erstellen

```bash
git push origin feature/my-new-feature
```

**GitLab UI:** Klick auf "Create merge request"

#### 4. Code Review & Tests

- [ ] Mindestens 1 Reviewer
- [ ] CI/CD Pipeline grün
- [ ] Tests & Linting erfolgreich
- [ ] Code Coverage mindestens 70%

#### 5. Mergen

```bash
# Squash & Merge in UI empfohlen
# Falls lokal:
git checkout main
git pull origin main
git merge --no-ff feature/my-new-feature
git push origin main
```

#### 6. Branch löschen

```bash
git branch -d feature/my-new-feature
git push origin -d feature/my-new-feature
```

---

## 📝 Commit-Konventionen

Wir verwenden **Conventional Commits** für bessere Changelog-Generierung und Versioning.

### Format

```
<type>(<scope>): <subject>

<body>

<footer>
```

### Type

| Type | Beschreibung |
|------|-------------|
| `feat` | Neue Funktion |
| `fix` | Bug-Fix |
| `docs` | Dokumentation |
| `style` | Code-Stil (kein Logic-Change) |
| `refactor` | Code-Umstrukturierung |
| `perf` | Performance-Verbesserung |
| `test` | Test-Hinzufügung |
| `ci` | CI/CD-Änderung |
| `chore` | Dependencies, Build-Tools |

### Scope

Optional, aber empfohlen:
- `auth` — Authentifizierung
- `hosts` — Host-Management
- `jobs` — Patch-Job-Engine
- `scheduler` — Cron-Scheduler
- `ui` — Frontend/Vue
- `db` — Database
- `ansible` — Ansible-Integration
- `docker` — Containerization

### Beispiele

```bash
# Feature
git commit -m "feat(jobs): add support for partial job re-run"

# Bug-Fix
git commit -m "fix(scheduler): prevent race condition in job queue"

# Documentation
git commit -m "docs(api): add WebSocket section"

# Breaking Change
git commit -m "feat(auth)!: migrate to OAuth2 (breaking change)"
```

---

## 🔧 Pre-Commit Hooks

Automatische Code-Prüfung vor jedem Commit.

### Setup

```bash
# Installieren
pip install pre-commit

# In Repo-Root:
cat > .pre-commit-config.yaml << 'EOF'
repos:
  - repo: https://github.com/psf/black
    rev: 24.1.1
    hooks:
      - id: black
        language_version: python3

  - repo: https://github.com/PyCQA/isort
    rev: 5.13.2
    hooks:
      - id: isort

  - repo: https://github.com/PyCQA/flake8
    rev: 7.0.0
    hooks:
      - id: flake8
        args: ['--max-line-length=120']

  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v4.5.0
    hooks:
      - id: check-yaml
      - id: check-json
      - id: end-of-file-fixer
      - id: trailing-whitespace
EOF

# Aktivieren
pre-commit install

# Manuell testen
pre-commit run --all-files
```

### Was wird geprüft?

- ✅ Code-Formatierung (black)
- ✅ Import-Sortierung (isort)
- ✅ Linting-Regeln (flake8)
- ✅ YAML/JSON Syntax
- ✅ Datei-Endungen
- ✅ Trailing Whitespace

---

## 🐛 Debugging & Troubleshooting

### Backend Debugging

#### Mit VSCode Debugger

`.vscode/launch.json`:
```json
{
  "version": "0.2.0",
  "configurations": [
    {
      "name": "FastAPI Debug",
      "type": "python",
      "request": "launch",
      "module": "uvicorn",
      "args": ["backend.main:app", "--reload"],
      "jinja": true,
      "justMyCode": true
    }
  ]
}
```

Dann: `F5` oder "Run → Start Debugging"

#### Mit pdb (Breakpoints)

```python
# Im Code:
import pdb; pdb.set_trace()  # Pausiert bei Execution

# In Terminal:
# (Pdb) n      — Nächste Zeile
# (Pdb) c      — Continue
# (Pdb) p var  — Print Variable
```

#### Logs anschauen

```bash
# Development (Logs in Terminal)
uvicorn backend.main:app --reload --log-level=debug

# Production
tail -f /var/log/autopatch/app.log
```

---

### Frontend Debugging

#### Browser DevTools

- **Chrome:** `F12` → Sources, Console
- **Vue DevTools:** Browser-Extension installieren

#### Vite Debug

```bash
npm run dev  # Zeigt Source Maps
```

---

### Database Debugging

#### SQLite direkt

```bash
sqlite3 data/autopatch.db

# Queries
SELECT * FROM users;
SELECT * FROM jobs ORDER BY created_at DESC LIMIT 5;

# Schema anschauen
.schema hosts

# Backup
.dump > backup.sql
```

---

### Docker Debugging

```bash
# Logs anschauen
docker-compose logs -f app

# In Container gehen
docker-compose exec app bash

# Python REPL
docker-compose exec app python
```

---

## ✍️ Contributing Guidelines

### Vor dem Committen

1. **Tests schreiben** (für neue Features & Bug-Fixes)
   ```bash
   pytest tests/test_my_feature.py
   ```

2. **Linting** durchführen
   ```bash
   black backend/
   isort backend/
   flake8 backend/
   ```

3. **Coverage checken** (mindestens 70%)
   ```bash
   pytest --cov=backend --cov-fail-under=70
   ```

4. **Manuell testen** (lokale Datenbank)
   ```bash
   uvicorn backend.main:app --reload
   npm run dev  # Separates Terminal
   ```

### Code-Style Guidelines

#### Python

- **Line-Length:** 120 Zeichen (black standard)
- **Type Hints:** Alle Funktionen mit Typen annotieren
- **Docstrings:** Für alle Public Functions (Google-Style)

```python
def create_host(hostname: str, ip_address: str) -> Host:
    """Create a new host in the database.
    
    Args:
        hostname: The hostname of the server
        ip_address: IPv4 or IPv6 address
        
    Returns:
        The created Host object
        
    Raises:
        HostAlreadyExistsError: If hostname is duplicate
    """
    pass
```

#### TypeScript/Vue

- **Strict Mode:** `tsconfig.json` mit `strict: true`
- **Component Naming:** PascalCase (e.g., `HostForm.vue`)
- **Props Validation:** Immer mit `PropType<T>`

```typescript
import { defineComponent, PropType } from 'vue';

export default defineComponent({
  props: {
    host: {
      type: Object as PropType<Host>,
      required: true
    }
  }
});
```

---

### Commit-Message Best Practice

✅ **Gut:**
```
feat(jobs): add pause/resume functionality for jobs

Allows users to temporarily pause running patch jobs
and resume them later. Implements new endpoints:
- POST /api/jobs/{id}/pause
- POST /api/jobs/{id}/resume

Closes #123
```

❌ **Schlecht:**
```
fixed bugs
update stuff
work in progress
```

---

### Pull Request Checklist

Bevor du deinen PR einreichst:

- [ ] Branch ist up-to-date mit `main`
- [ ] Tests schreiben & alle Tests grün
- [ ] Code-Coverage mindestens 70%
- [ ] Linting erfolgreich (`black`, `flake8`, `isort`)
- [ ] Dokumentation aktualisiert (wenn nötig)
- [ ] Commits sind aussagekräftig (Conventional)
- [ ] Kein `console.log`, `print()`, oder `debugger` im Code
- [ ] Keine hartcodierten Secrets/Passwörter

---

**Weitere Ressourcen:**
- API-Dokumentation: `docs/API.md`
- System-Architektur: `docs/ARCHITECTURE.md`
- Deployment: `docs/DEPLOYMENT.md`
