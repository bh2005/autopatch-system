# AutoPatch Manager — Deployment Guide

**Version:** 0.4.0  
**Stand:** Mai 2026  
**Zielgruppe:** Systemadministratoren / DevOps

---

## Inhaltsverzeichnis

1. [Voraussetzungen](#1-voraussetzungen)
2. [Schnellstart (HTTP)](#2-schnellstart-http)
3. [Produktiv-Deployment mit nginx + SSL](#3-produktiv-deployment-mit-nginx--ssl)
4. [Environment-Variablen](#4-environment-variablen)
5. [Datenpersistenz & Verzeichnisstruktur](#5-datenpersistenz--verzeichnisstruktur)
6. [Backup & Restore](#6-backup--restore)
7. [Upgrade-Prozedur](#7-upgrade-prozedur)
8. [Health-Monitoring](#8-health-monitoring)
9. [Runbook — häufige Operationen](#9-runbook--häufige-operationen)
10. [Troubleshooting](#10-troubleshooting)

---

## 1. Voraussetzungen

| Komponente | Mindestversion |
|------------|----------------|
| Docker Engine | 24.0+ |
| Docker Compose | v2.20+ |
| CPU | 2 vCPU |
| RAM | 1 GB |
| Disk | 10 GB (ohne Logs) |
| OS | Linux (Ubuntu 22.04 / Debian 12 empfohlen) |

Die Ziel-Server (Hosts) müssen per SSH erreichbar sein. Der AutoPatch-Container benötigt Netzwerkzugang zu den verwalteten Hosts auf Port 22.

---

## 2. Schnellstart (HTTP)

```bash
git clone <repo-url> autopatch
cd autopatch

# Konfiguration anlegen
cp .env.example .env
# .env anpassen: SECRET_KEY setzen (PFLICHT)
python3 -c "import secrets; print(secrets.token_hex(32))"

# Datenpfad vorbereiten
mkdir -p data

# Starten
docker compose up -d --build
```

Erreichbar unter `http://<server-ip>:8080`

**Standard-Login:** `admin` / `admin` — Passwort sofort ändern!

---

## 3. Produktiv-Deployment mit nginx + SSL

### 3.1 Verzeichnisstruktur

```
autopatch/
├── docker-compose.yml
├── docker-compose.prod.yml   ← production overrides
├── nginx/
│   ├── nginx.conf
│   └── certs/
│       ├── autopatch.crt     ← eigenes Zertifikat
│       └── autopatch.key
├── data/                     ← persistent (DB + SSH-Keys)
└── .env
```

### 3.2 docker-compose.prod.yml

```yaml
services:
  autopatch:
    restart: always
    environment:
      - LOG_LEVEL=INFO
    # Port nicht nach außen exposen — nginx übernimmt
    ports: !reset []

  nginx:
    image: nginx:1.25-alpine
    restart: always
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf:ro
      - ./nginx/certs:/etc/nginx/certs:ro
    depends_on:
      - autopatch
```

Starten mit beiden Compose-Dateien:

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

### 3.3 nginx.conf (HTTPS + WebSocket)

```nginx
events { worker_connections 1024; }

http {
    upstream autopatch {
        server autopatch:8080;
    }

    # HTTP → HTTPS Redirect
    server {
        listen 80;
        server_name autopatch.example.com;
        return 301 https://$host$request_uri;
    }

    server {
        listen 443 ssl;
        server_name autopatch.example.com;

        ssl_certificate     /etc/nginx/certs/autopatch.crt;
        ssl_certificate_key /etc/nginx/certs/autopatch.key;
        ssl_protocols       TLSv1.2 TLSv1.3;
        ssl_ciphers         HIGH:!aNULL:!MD5;

        # Security Headers
        add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
        add_header X-Frame-Options DENY always;
        add_header X-Content-Type-Options nosniff always;

        client_max_body_size 10M;

        # REST API + Static Files
        location / {
            proxy_pass         http://autopatch;
            proxy_set_header   Host $host;
            proxy_set_header   X-Real-IP $remote_addr;
            proxy_set_header   X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header   X-Forwarded-Proto $scheme;
        }

        # WebSocket (Live-Log, Terminal)
        location /ws {
            proxy_pass         http://autopatch;
            proxy_http_version 1.1;
            proxy_set_header   Upgrade $http_upgrade;
            proxy_set_header   Connection "upgrade";
            proxy_set_header   Host $host;
            proxy_read_timeout 3600s;
        }
    }
}
```

### 3.4 Self-signed Zertifikat erzeugen (intern / Test)

```bash
mkdir -p nginx/certs
openssl req -x509 -nodes -days 365 -newkey rsa:4096 \
  -keyout nginx/certs/autopatch.key \
  -out    nginx/certs/autopatch.crt \
  -subj "/CN=autopatch.example.com"
```

### 3.5 Let's Encrypt (öffentlich erreichbar)

Certbot mit nginx-Plugin:

```bash
apt install certbot python3-certbot-nginx
certbot --nginx -d autopatch.example.com
# Zertifikat-Pfade in nginx.conf anpassen:
#   /etc/letsencrypt/live/autopatch.example.com/fullchain.pem
#   /etc/letsencrypt/live/autopatch.example.com/privkey.pem
```

---

## 4. Environment-Variablen

Alle Variablen in `.env` (wird nicht commitet, siehe `.gitignore`).

| Variable | Pflicht | Standard | Beschreibung |
|----------|---------|----------|--------------|
| `SECRET_KEY` | **Ja** | — | JWT-Signing-Secret (≥32 Zeichen, zufällig) |
| `DATA_DIR` | Nein | `/app/data` | Pfad für SQLite-DB + SSH-Keys |
| `LOG_LEVEL` | Nein | `INFO` | `DEBUG` / `INFO` / `WARNING` / `ERROR` |
| `TOKEN_TTL_HOURS` | Nein | `12` | JWT-Gültigkeit in Stunden |
| `LDAP_BIND_PASSWORD` | Nein | — | LDAP Service-Account-Passwort |
| `SENTRY_DSN` | Nein | — | Sentry-Fehlertracking-DSN |
| `RSYSLOG_HOST` | Nein | — | RSyslog-Ziel-Host |
| `RSYSLOG_PORT` | Nein | `514` | RSyslog-Port |
| `RSYSLOG_PROTOCOL` | Nein | `udp` | `udp` oder `tcp` |
| `RATELIMIT_ENABLED` | Nein | `true` | Rate-Limiting deaktivieren (nur Tests) |
| `CHECKMK_TOKEN` | Nein | — | Lese-Token für die [Checkmk-Anbindung](CHECKMK.md) |
| `KEV_CA_FILE` | Nein | — | CA-Bündel für den Abruf der CISA-KEV-Liste (TLS-aufbrechender Proxy) |

> **Update:** Ältere `docker-compose.yml` reichen `SECRET_KEY` nicht in den Container durch — Tokens wurden dann mit dem Entwickler-Standard signiert. Compose-Datei aktualisieren und Container neu erstellen; alle müssen sich neu anmelden.

**SECRET_KEY generieren:**

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

---

## 5. Datenpersistenz & Verzeichnisstruktur

Das `data/`-Verzeichnis wird als Docker-Volume gemountet und enthält:

```
data/
├── autopatch.db          ← SQLite-Datenbank (Hosts, Jobs, Users, Settings)
├── id_ed25519            ← SSH Private Key (nur wenn per UI generiert)
└── id_ed25519.pub        ← SSH Public Key
```

Das `ansible/`-Verzeichnis ist ebenfalls als Volume gemountet (live editierbar ohne Rebuild):

```
ansible/
├── ansible.cfg
├── inventory/
│   └── hosts.yml         ← wird durch Inventory-Sync überschrieben
└── playbooks/
    └── *.yml
```

---

## 6. Backup & Restore

### 6.1 Backup erstellen

```bash
#!/bin/bash
# backup-autopatch.sh
BACKUP_DIR="/opt/backups/autopatch"
DATE=$(date +%Y%m%d_%H%M%S)
TARGET="$BACKUP_DIR/autopatch_$DATE"

mkdir -p "$TARGET"

# Datenbank (konsistentes Backup während Container läuft)
docker compose exec autopatch \
  sqlite3 /app/data/autopatch.db ".backup '/app/data/autopatch_backup.db'"
cp data/autopatch_backup.db "$TARGET/"
rm -f data/autopatch_backup.db

# SSH-Keys + Ansible
cp -r data/id_* "$TARGET/" 2>/dev/null || true
cp -r ansible/  "$TARGET/ansible/"

# Konfiguration
cp .env "$TARGET/.env.backup"

# Aufräumen: Backups älter als 30 Tage löschen
find "$BACKUP_DIR" -name "autopatch_*" -mtime +30 -exec rm -rf {} +

echo "Backup abgeschlossen: $TARGET"
```

Tägliche Ausführung via Cron:

```cron
0 2 * * * /opt/scripts/backup-autopatch.sh >> /var/log/autopatch-backup.log 2>&1
```

### 6.2 Restore

```bash
# Container stoppen
docker compose down

# DB wiederherstellen
cp /opt/backups/autopatch/autopatch_20260518_020000/autopatch_backup.db data/autopatch.db

# SSH-Keys wiederherstellen (optional)
cp /opt/backups/autopatch/autopatch_20260518_020000/id_* data/

# Neu starten
docker compose up -d
```

---

## 7. Upgrade-Prozedur

```bash
# 1. Backup erstellen (siehe Abschnitt 6.1)
./backup-autopatch.sh

# 2. Neuen Code holen
git pull origin main

# 3. Image neu bauen und Container ersetzen (Zero-Downtime nicht garantiert)
docker compose up -d --build

# 4. Health-Check abwarten
watch -n2 'docker compose ps && curl -sf http://localhost:8080/health | python3 -m json.tool'
```

**Rollback:**

```bash
git checkout <previous-tag>
docker compose up -d --build
# DB-Restore aus Backup, falls Schema-Migration rückgängig gemacht werden muss
```

---

## 8. Health-Monitoring

### Endpoints

| Endpoint | Beschreibung |
|----------|--------------|
| `GET /health` | App-Status + Version |
| `GET /health/db` | DB-Erreichbarkeit + Tabellen-Check |

```bash
curl http://localhost:8080/health
# {"status":"ok","version":"0.4.0"}

curl http://localhost:8080/health/db
# {"status":"ok","tables":["Hosts","Users","PatchJobs",...]}
```

### Docker Healthcheck

Bereits im `docker-compose.yml` konfiguriert:

```yaml
healthcheck:
  test: ["CMD", "python3", "-c",
         "import urllib.request; urllib.request.urlopen('http://localhost:8080/health')"]
  interval: 30s
  timeout: 5s
  retries: 3
  start_period: 15s
```

Status prüfen:

```bash
docker compose ps          # HEALTH-Spalte: healthy / unhealthy / starting
docker inspect autopatch-autopatch-1 | grep -A5 Health
```

### Prometheus (optional)

Falls Prometheus-Endpunkt aktiviert (`/metrics`), in `prometheus.yml` eintragen:

```yaml
scrape_configs:
  - job_name: autopatch
    static_configs:
      - targets: ['autopatch.example.com:8080']
    metrics_path: /metrics
```

---

## 9. Runbook — häufige Operationen

### Container-Logs ansehen

```bash
docker compose logs -f --tail=100
docker compose logs -f --tail=100 | grep -i error
```

### Admin-Passwort zurücksetzen

```bash
docker compose exec autopatch python3 - <<'EOF'
import asyncio, sys
sys.path.insert(0, '/app/backend')
from database import get_db_sync
from auth import pwd_ctx

async def reset():
    import aiosqlite
    async with aiosqlite.connect('/app/data/autopatch.db') as db:
        new_hash = pwd_ctx.hash('NeuesPasswort123!')
        await db.execute("UPDATE Users SET password_hash=? WHERE username='admin'", (new_hash,))
        await db.commit()
    print('Passwort zurückgesetzt.')

asyncio.run(reset())
EOF
```

### Datenbank-Inhalt prüfen (read-only)

```bash
docker compose exec autopatch sqlite3 /app/data/autopatch.db
sqlite> .tables
sqlite> SELECT id, hostname, status FROM Hosts;
sqlite> SELECT id, name, status, created_at FROM PatchJobs ORDER BY id DESC LIMIT 10;
sqlite> .quit
```

### Rate-Limit-Lockout manuell aufheben

```bash
# Lockout-Tabelle leeren (alle gesperrten IPs/User)
docker compose exec autopatch sqlite3 /app/data/autopatch.db \
  "DELETE FROM LoginAttempts WHERE locked_until > datetime('now');"
```

### Ansible-Konfiguration live bearbeiten

Das `ansible/`-Verzeichnis ist direkt gemountet — Änderungen sind sofort wirksam:

```bash
vim ansible/ansible.cfg
vim ansible/inventory/hosts.yml
# Kein Rebuild notwendig
```

### Container komplett neu aufsetzen (ohne Datenverlust)

```bash
docker compose down
docker compose up -d --build
# data/ und ansible/ bleiben erhalten (Volumes)
```

### Alle Daten löschen (Factory Reset)

```bash
docker compose down -v
rm -rf data/
mkdir data/
docker compose up -d
```

---

## 10. Troubleshooting

| Symptom | Ursache | Lösung |
|---------|---------|--------|
| Container startet nicht | `SECRET_KEY` fehlt in `.env` | `.env` anlegen, `SECRET_KEY` setzen |
| `ModuleNotFoundError` beim Start | Python-Imports-Problem | `docker compose build --no-cache` |
| WebSocket verbindet nicht | nginx `Upgrade`-Header fehlt | nginx.conf: `/ws`-Block mit `proxy_http_version 1.1` prüfen |
| SSH-Test schlägt fehl | Public Key nicht auf Zielserver | Public Key aus UI kopieren → in `~/.ssh/authorized_keys` des Ziel-Hosts eintragen |
| `sqlite3.OperationalError: database is locked` | Gleichzeitiger Schreibzugriff | Nur eine Container-Instanz betreiben; kein externes Tool gleichzeitig auf DB |
| Login funktioniert nicht (429) | Rate-Limit ausgelöst | 5 Minuten warten oder `LoginAttempts`-Tabelle leeren (siehe Runbook) |
| Ansible-Jobs schlagen fehl | SSH-Key nicht konfiguriert | Settings → SSH-Key generieren oder hochladen |
| `Invalid format` Logger-Fehler | `python-json-logger` >= 3.x | Format-String auf `%(field)s`-Syntax aktualisieren (behoben ab 0.4.0) |

---

*Letzte Aktualisierung: Mai 2026 — v0.4.0*
