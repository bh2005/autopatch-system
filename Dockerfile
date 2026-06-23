# ── Stage 1: Frontend ────────────────────────────────────────────────────────
FROM node:20-alpine AS frontend
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm install
COPY frontend/ ./
RUN npm run build

# ── Stage 2: Backend (runtime image) ─────────────────────────────────────────
FROM python:3.12-slim

# System deps: Ansible + SSH
RUN apt-get update && apt-get install -y --no-install-recommends \
        ansible \
        openssh-client \
        sshpass \
    && rm -rf /var/lib/apt/lists/*

# Ansible community collection (für zypper-Module)
RUN ansible-galaxy collection install community.general

WORKDIR /app

COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/      ./backend/
COPY ansible/      ./ansible/
COPY docs/         ./docs/
COPY schema.sql    .

# Swagger UI + ReDoc: beim Build-Zeit runterladen → kein CDN-Zugriff zur Laufzeit nötig
RUN python3 -c "import urllib.request,pathlib; d=pathlib.Path('/app/backend/static/swagger'); d.mkdir(parents=True,exist_ok=True); [urllib.request.urlretrieve(u,str(d/n)) for u,n in [('https://cdn.jsdelivr.net/npm/swagger-ui-dist@5.17.14/swagger-ui-bundle.js','swagger-ui-bundle.js'),('https://cdn.jsdelivr.net/npm/swagger-ui-dist@5.17.14/swagger-ui.css','swagger-ui.css'),('https://cdn.jsdelivr.net/npm/redoc@2.1.5/bundles/redoc.standalone.js','redoc.standalone.js')]]" \
    || echo "WARN: Swagger/ReDoc assets konnten nicht geladen werden – CDN-Fallback aktiv"

# Frontend-Build aus Stage 1 übernehmen
COPY --from=frontend /app/frontend/dist ./frontend/dist

# Backend-Module verwenden flache Imports (keine Package-Präfixe),
# daher muss das CWD auf das backend/-Verzeichnis zeigen.
WORKDIR /app/backend

EXPOSE 8080

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
