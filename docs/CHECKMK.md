# Checkmk-Anbindung (CVE-Ergebnisse als Services)

Der AutoPatch Manager liefert den letzten CVE-Check jedes aktiven Hosts an Checkmk 2.5.

| Service | Host | Inhalt |
|---|---|---|
| **CVE Scan** | jeder geprüfte Host (Piggyback) | aktiv ausgenutzte CVEs (CISA KEV), Critical, High, Alter des Checks |
| **CVE Scanner Run** | Host mit dem Agent-Plugin | Anzahl Hosts, Fehler, nie geprüfte und nicht unterstützte Hosts |

## Einrichtung

1. In `.env` ein Lese-Token setzen und den Container neu erstellen:
   ```bash
   echo "CHECKMK_TOKEN=$(openssl rand -hex 32)" >> .env
   docker compose up -d
   ```
2. Agent-Plugin auf dem Server mit Checkmk-Agent ablegen (stündlich genügt):
   ```bash
   install -D -m 755 scripts/check_mk_agent/autopatch_cve /usr/lib/check_mk_agent/plugins/3600/autopatch_cve
   ```
   Dazu `/etc/check_mk/autopatch_cve.cfg` (`chmod 600`):
   ```
   URL=http://127.0.0.1:8080
   TOKEN=<CHECKMK_TOKEN>
   # CA_FILE=/etc/ssl/certs/ca-certificates.crt
   ```
3. Check-Plugin als Site-User installieren:
   ```bash
   cp -r scripts/check_mk_plugin/cmk_addons ~/local/lib/python3/
   omd restart automation-helper && omd restart apache
   ```
4. Service-Erkennung auf den Hosts ausführen und aktivieren.

## Zu beachten

- Die Hostnamen im AutoPatch Manager und in Checkmk müssen übereinstimmen.
- Für die Alters-Überwachung (Standard 36/54 Stunden) braucht jeder Host einen täglichen CVE-Check.
- Debian und Ubuntu werden über den Quellpaket-Namen geprüft; beim Kernel zählt nur die laufende Version.
- CVEs, die Debian für das Paket als *unimportant* führt, zählen nicht als Critical, High oder KEV.
  Sie werden als eigene Zahl angezeigt.
- Schwellen lassen sich über die Regel „CVE scan results“ anpassen.
