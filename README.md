# AutoPatch Manager

A web-based Linux patch management tool — FastAPI backend + Vue 3 frontend, deployed as a single Docker container.

**Version:** 0.11.0

---

## Features

- **Patch Jobs** — manual or scheduled (cron), Ansible-based, live log via WebSocket
- **Dry-Run** — check available updates without installing
- **Staged Rollouts** — configurable release gates with automatic pauses
- **Package Diff** — before/after comparison per patch job
- **SBOM / Package History** — full package state after every patch
- **Compliance Score** — A–F badge per host (CVE severity + patch age)
- **CVE Feed** — via OSV.dev (Debian, Ubuntu, SUSE), CVSS v3, automatic daily scans
- **CVE Alerting** — e-mail / webhook for CRITICAL / HIGH findings
- **Lynis Security Audit** — hardening score, warnings, suggestions per host
- **RBAC** — roles: `admin`, `user`, `viewer`
- **LDAP / Active Directory** — optional, alongside local users
- **SSH Terminal** — browser terminal via xterm.js + WebSocket
- **Playbook Manager** — custom Ansible playbooks with ansible-lint
- **Maintenance Windows** — scheduler respects configured time windows
- **Dark Mode** — system preference or manual toggle
- **PWA** — installable as a Progressive Web App
- **Audit Log** — immutable log of all security-relevant actions

---

## Architecture

```
┌─────────────────────────────────────────────────────┐
│  Docker Container                                   │
│                                                     │
│  ┌──────────────┐    ┌───────────────────────────┐  │
│  │  FastAPI     │    │  Vue 3 + Vite (dist/)     │  │
│  │  (uvicorn)   │◄───│  Tailwind / Pinia         │  │
│  │  Port 8080   │    │  PWA                      │  │
│  └──────┬───────┘    └───────────────────────────┘  │
│         │                                           │
│  ┌──────▼───────┐    ┌───────────────────────────┐  │
│  │  SQLite      │    │  Ansible                  │  │
│  │  (WAL mode)  │    │  Playbooks / Roles        │  │
│  └──────────────┘    └───────────────────────────┘  │
│                                                     │
│  Optional: LDAP/AD ──► routers/auth.py              │
└─────────────────────────────────────────────────────┘
```

| Component | Technology |
|---|---|
| Backend | Python 3.12, FastAPI, aiosqlite, python-jose, passlib, pydantic-settings |
| Frontend | Vue 3, Vite, TailwindCSS, Pinia |
| Automation | Ansible (patch_apt, patch_zypper, gather_updates, reboot, lynis) |
| Database | SQLite (WAL mode) |
| Deployment | Docker / docker-compose |
| Auth (optional) | LDAP / Active Directory via ldap3 |

---

## Quick Start

### Prerequisites

- Docker >= 24
- docker-compose >= 2.x
- SSH key for Ansible access to target servers

### 1. Clone

```bash
git clone https://github.com/bh2005/autopatch-system.git
cd autopatch-system
```

### 2. Start

```bash
cp .env.example .env
# edit .env: set SECRET_KEY at minimum
docker compose up -d
```

The app is available at **http://\<server\>:8080**

Default login: `admin` / `admin` — **change immediately!**

---

## Configuration

### Environment Variables

```bash
cp .env.example .env
```

| Variable | Description |
|---|---|
| `SECRET_KEY` | Random string for JWT signing — required |
| `DATA_DIR` | Path to SQLite DB and SSH key (default: `/app/data`) |
| `LOG_LEVEL` | `DEBUG` / `INFO` / `WARNING` (default: `INFO`) |
| `LDAP_BIND_PASSWORD` | LDAP bind password — only if LDAP is enabled |
| `CHECKMK_TOKEN` | Read token for the [Checkmk integration](docs/CHECKMK.md) — optional |
| `KEV_CA_FILE` | CA bundle for the CISA KEV download behind a TLS-intercepting proxy — optional |

> **Upgrading:** earlier versions of `docker-compose.yml` did not pass `SECRET_KEY` into the container, so tokens were signed with the built-in development default. Update the compose file and recreate the container; all users have to log in again.

Generate a secret key:
```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

`.env` is in `.gitignore` — never commit it.

### Ansible Inventory

The inventory (`ansible/inventory/hosts.yml`) is **auto-generated from the database** before each Ansible run. Use the UI or the **Inventory Sync** feature to manage hosts.

Group naming convention for OS auto-detection:

| Group name contains | Detected OS |
|---|---|
| `ubuntu` | ubuntu |
| `suse`, `sles` | suse |
| (default) | debian |

### SSH Key

Upload or generate an SSH key under **Settings -> SSH Key**. Deploy the public key to target servers:
- **Manual:** Add to `~/.ssh/authorized_keys` on each host.
- **Via UI:** Under **Settings -> Deploy Key to Host** — AutoPatch transfers the key via SSH.

### Ansible Variables (`ansible/inventory/group_vars/all.yml`)

```yaml
apt_upgrade_type: dist-upgrade     # upgrade | dist-upgrade | full-upgrade
patch_reboot_enabled: true         # allow reboot after patch
zypper_update_type: patch          # patch | update | dup
patch_log_dir: /var/log/autopatch  # log directory on target hosts
```

### SMTP (Email Notifications)

Configure under **Settings -> SMTP**: `smtp_host`, `smtp_port`, `smtp_user`, `smtp_password`, `smtp_from`, `smtp_tls`.

### LDAP / Active Directory (optional)

Configure under **Settings -> LDAP**: `ldap_url`, `ldap_bind_dn`, `ldap_base_dn`, `ldap_user_filter`, `ldap_admin_group`, `ldap_user_group`.

Bind password only via `LDAP_BIND_PASSWORD` in `.env` — never stored in DB.

### Branding / Colors

The primary color palette is defined in `frontend/tailwind.config.js` under the `ks` key (a blue scale). Rename and adjust to your organization's branding. The font defaults to **Inter** (loaded via Google Fonts).

---

## Directory Structure

```
autopatch-system/
├── ansible/
│   ├── inventory/hosts.yml        # auto-generated; see example in file
│   ├── playbooks/
│   │   ├── patch_debian_ubuntu.yml
│   │   ├── patch_suse.yml
│   │   ├── gather_updates.yml
│   │   ├── reboot.yml
│   │   └── lynis_audit.yml
│   └── roles/
├── backend/
│   ├── main.py
│   ├── patch_runner.py
│   ├── database.py
│   ├── requirements.txt
│   └── routers/
├── frontend/
│   ├── src/
│   └── public/
├── schema.sql
├── Dockerfile
├── docker-compose.yml
├── .env.example
└── docs/
    ├── handbuch.md    # User manual (DE)
    ├── API.md         # REST API reference
    ├── CHANGELOG.md
    └── DEVELOPMENT.md
```

---

## Development

```bash
# Backend
cd backend
pip install -r requirements.txt -r requirements-dev.txt
cp ../.env.example ../.env
python -c "from database import init_db; init_db()"
uvicorn main:app --reload --port 8080

# Frontend
cd frontend && npm install && npm run dev
```

---

## License

MIT — see [LICENSE](LICENSE)
