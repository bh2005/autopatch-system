export const helpTexts = {
  '/': `
## Dashboard

Einstiegsseite mit Live-Übersicht aller wichtigen Kennzahlen.

### Kacheln
- **Hosts**: Anzahl aktiver Hosts, aufgeteilt nach Status
- **Jobs**: Laufende und abgeschlossene Patch-Jobs
- **Fehler**: Hosts mit Status \`error\` oder \`reboot_required\`
- **Letzter Patch**: Zeitstempel des zuletzt abgeschlossenen Jobs

### Status-Badges
| Badge | Bedeutung |
|-------|-----------|
| \`ok\` | Host erfolgreich gepatcht |
| \`reboot_required\` | Neustart nach Patch notwendig |
| \`error\` | Letzter Patch fehlgeschlagen |
| \`updating\` | Patch läuft gerade |
| \`unknown\` | Noch kein Patch durchgeführt |

### WebSocket-Indikator
Der Punkt unten rechts zeigt die Live-Verbindung zum Backend. Grün = verbunden, Rot = getrennt (Seite neu laden).
`,

  '/hosts': `
## Hosts verwalten

Zentrale Verwaltung aller SSH-Zielsysteme.

### Host hinzufügen
Klick auf **+ Add Host** öffnet das Formular. Pflichtfelder: Hostname, IP, OS-Typ, SSH-User.

### Aktionen pro Host-Karte
- **📊** — System-Facts: CPU, RAM, Disk, Uptime, Paketanzahl live via SSH abrufen
- **⌨** — SSH-Terminal direkt im Browser öffnen (nur Admins)
- **Edit** — Host-Daten bearbeiten
- **Del** — Host löschen (mit Bestätigung)

### Inventory-Sync
Der Button **Inventory-Sync** importiert Hosts aus der Ansible \`hosts.yml\`. Modus:
- **Merge**: Neue anlegen, bestehende aktualisieren
- **Replace**: Alle Hosts löschen und neu importieren (Vorsicht!)

### SSH-Key
Hosts werden per SSH-Key (kein Passwort) verbunden. Den Key unter **Settings → SSH-Key** konfigurieren oder generieren.
`,

  '/jobs': `
## Patch-Jobs

**Jobs** sind **einmalige, sofort gestartete** Ausführungen — du klickst, der Job läuft.
Für **wiederkehrende, automatische** Ausführungen → **Scheduler** (Cron-Zeitplan).

### Job-Typen
| Typ | Beschreibung |
|-----|--------------|
| **Patching** | Installiert verfügbare Updates via Ansible (apt/yum) |
| **CVE-Check (OSV)** | Prüft installierte Pakete gegen OSV.dev-Datenbank |
| **CVE-Check (Trivy)** | Prüft installierte Pakete via Trivy (muss auf Ziel-Host installiert sein) |

### Job erstellen
1. **+ Neuer Job** → Job-Typ wählen (Patching oder CVE-Check)
2. Ziel: Einzelner Host, Gruppe oder alle Hosts
3. Optional: Playbook auswählen (nur Patching), Scan-Methode (nur CVE)
4. **Jetzt ausführen** → startet sofort

### Dry-Run
Simuliert den Patch ohne Änderungen (\`--check\`-Modus). Kein Schreiben auf den Ziel-Hosts.

### Job-Status
| Status | Bedeutung |
|--------|-----------|
| \`pending\` | Wartet auf Ausführung |
| \`running\` | Patch läuft gerade |
| \`success\` | Alle Hosts erfolgreich |
| \`partial\` | Teilerfolg (mind. 1 Host fehlgeschlagen) |
| \`failed\` | Fehlgeschlagen |

### Live-Log
Laufende Jobs zeigen den Ansible-Output in Echtzeit via WebSocket. Klick auf einen Job öffnet den Detail-Log.

### Parallelität
Maximale Anzahl gleichzeitig gepatchter Hosts: Einstellung \`max_parallel_hosts\` unter **Settings**.
`,

  '/reports': `
## Reports & Historie

Auswertung aller abgeschlossenen Patch-Vorgänge.

### Zusammenfassung
- Gesamtzahl gepatchter Hosts
- Erfolgsrate (success / total)
- Hosts mit ausstehenden Reboots

### Host-Report
Klick auf einen Host zeigt die komplette Patch-Historie dieses Systems: Datum, Pakete, Dauer, Ansible-Log.

### Export
Die Tabelle kann per Browser-Druck (Ctrl+P) als PDF gespeichert werden. CSV-Export ist in Planung.
`,

  '/playbooks': `
## Playbook-Manager

Ansible-Playbooks direkt aus der GUI verwalten und ausführen.

### Playbook erstellen
YAML-Inhalt direkt eintippen oder einfügen. Syntax-Fehler werden erst beim Ausführen durch Ansible gemeldet.

### Ausführen
1. Klick auf **▶ Ausführen**
2. Ziel wählen: Alle Hosts, Gruppe oder einzelner Host
3. Optional: **Dry-Run** aktiviert \`--check\` (keine Änderungen)
4. Nach dem Start → automatisch zur **Jobs**-Ansicht weitergeleitet

### Ergebnis
Das Ergebnis erscheint als Job vom Typ \`[Playbook] <Name>\` in der Jobs-Liste. Ansible-Output im Detail abrufbar.

### Best Practices
- Playbooks sollten **idempotent** sein (wiederholtes Ausführen ohne Nebenwirkungen)
- Immer erst mit Dry-Run testen
- Für Hosts-spezifische Tasks: \`hosts: all\` im YAML und Ziel bei der Ausführung einschränken
`,

  '/maintenance': `
## Wartungsfenster

Steuert, **wann** der Scheduler Patch-Jobs ausführen darf.

### Grundprinzip
- Ohne konfigurierte Fenster: Scheduler läuft **ohne** Zeiteinschränkung
- Mit Fenstern: Ein Job darf nur ausgeführt werden, wenn die aktuelle Zeit **innerhalb** eines zutreffenden Fensters liegt
- Jobs außerhalb des Fensters werden **übersprungen** und beim nächsten Cron-Termin erneut geprüft

### Geltungsbereich
| Zieltyp | Wirkung |
|---------|---------|
| **Alle Hosts** | Gilt für alle Scheduled Jobs |
| **Gruppe** | Gilt nur für Jobs dieser Gruppe |
| **Einzelner Host** | Gilt nur für Jobs dieses Hosts |

### Wochentage
0 = Montag, 6 = Sonntag. Blau = ausgewählt.

### Zeit
Alle Zeiten in **UTC**. Serverzeit prüfen: \`date -u\` im Terminal.

### Beispiel
Nacht-Patch Mo–Fr, 02:00–04:00 UTC: Wochentage 0,1,2,3,4 + Start 02:00 + Ende 04:00.
`,

  '/scheduler': `
## Scheduler

**Scheduler** = geplante, **wiederkehrende** Ausführungen per Cron-Zeitplan.
Für **einmalige, sofortige** Ausführungen → **Jobs** (manuell starten).

### Jobs vs. Scheduler – Kurzzusammenfassung
| | Jobs | Scheduler |
|--|------|-----------|
| Auslöser | Manuell per Klick | Automatisch per Cron |
| Wiederholung | Einmalig | Beliebig oft |
| Sofort starten | ✓ immer | ✓ per **▶ Jetzt**-Button |

### Sofort ausführen (▶ Jetzt)
Jeder geplante Job kann über den **▶ Jetzt**-Button unabhängig vom Cron-Zeitplan sofort gestartet werden. Der entstandene Job erscheint danach in der **Jobs**-Ansicht.

### Cron-Format
\`Minute Stunde Tag Monat Wochentag\`

| Beispiel | Bedeutung |
|----------|-----------|
| \`0 2 * * *\` | Täglich um 02:00 |
| \`0 3 * * 0\` | Sonntags um 03:00 |
| \`0 2 * * 1-5\` | Mo–Fr um 02:00 |
| \`0 4 1 * *\` | Jeden 1. des Monats um 04:00 |

### Zusammenspiel mit Wartungsfenstern
Ist für den Zielbereich ein Wartungsfenster konfiguriert, wird der Job nur ausgeführt, wenn die Cron-Zeit **innerhalb** des Fensters liegt. Der **▶ Jetzt**-Button ignoriert Wartungsfenster.

### next_run
Zeigt, wann der Job das nächste Mal ausgeführt wird. Wird nach jeder Ausführung automatisch neu berechnet.
`,

  '/notifications': `
## Benachrichtigungen

Automatische Alerts bei Job-Abschluss per E-Mail oder Webhook.

### Typen
- **E-Mail**: Erfordert SMTP-Konfiguration unter **Settings**
- **Webhook**: HTTP-POST mit JSON-Body an eine beliebige URL (Teams, Slack, Mattermost, etc.)

### Trigger
| Option | Wann |
|--------|------|
| \`on_success\` | Job erfolgreich abgeschlossen |
| \`on_failure\` | Job fehlgeschlagen oder Teilfehler |
| \`on_always\` | Bei jedem Abschluss |

### Test
Der **Test**-Button sendet eine Test-Nachricht sofort — ohne einen echten Job.

### Webhook-Format
\`\`\`json
{
  "job_id": 42,
  "status": "success",
  "name": "Patch Produktion",
  "finished_at": "2026-05-15T03:12:00Z"
}
\`\`\`
`,

  '/settings': `
## Einstellungen

Systemweite Konfiguration für Ansible und E-Mail.

### Ansible
| Schlüssel | Bedeutung |
|-----------|-----------|
| \`ansible_inventory\` | Pfad zur \`hosts.yml\` |
| \`ansible_config\` | Pfad zur \`ansible.cfg\` |
| \`ansible_ssh_key\` | Pfad zum privaten SSH-Key |
| \`max_parallel_hosts\` | Gleichzeitig gepatchte Hosts |
| \`reboot_after_patch\` | \`true\` = automatisch neu starten |

### SSH-Key
- **Hochladen**: Bestehenden privaten Key importieren
- **Generieren**: Neues ed25519- oder RSA-4096-Schlüsselpaar erstellen
- **Public Key herunterladen**: Für die Verteilung auf Ziel-Server (\`authorized_keys\`)
- **Verbindungstest**: SSH-Verbindung zu ausgewählten Hosts testen

### SMTP
Alle SMTP-Felder für E-Mail-Benachrichtigungen. TLS-Port üblicherweise 587, SSL-Port 465.

### LDAP / Active Directory
Optionale Authentifizierung gegen ein Active Directory oder OpenLDAP. Muss explizit aktiviert werden.

| Feld | Bedeutung |
|------|-----------|
| \`ldap_url\` | LDAP-Server, z. B. \`ldap://dc.example.com:389\` oder \`ldaps://…:636\` |
| \`ldap_bind_dn\` | DN des Service-Accounts für die Suche |
| \`ldap_base_dn\` | Such-Basis, z. B. \`OU=Users,DC=example,DC=com\` |
| \`ldap_user_filter\` | Suchfilter, \`{username}\` wird ersetzt, z. B. \`(sAMAccountName={username})\` |
| \`ldap_admin_group\` | Teilstring des Gruppen-DN → Rolle **admin** |
| \`ldap_user_group\` | Teilstring des Gruppen-DN → Rolle **user** |
| \`ldap_default_role\` | Fallback-Rolle wenn keine Gruppe passt |

> **Bind-Passwort**: Muss als Umgebungsvariable \`LDAP_BIND_PASSWORD\` gesetzt werden (nicht in der DB gespeichert).

Beim Login wird zuerst LDAP versucht. Wird der Benutzer nicht gefunden, greift die lokale Datenbank. Lokale Admins können sich immer einloggen.
`,

  '/users': `
## Benutzerverwaltung

Rollenbasierte Zugangskontrolle für das AutoPatch-System.

### Rollen
| Rolle | Rechte |
|-------|--------|
| **admin** | Vollzugriff: Hosts, Jobs, Settings, Users, Terminal |
| **user** | Jobs starten, Reports lesen (nur eigene Hosts per Berechtigung) |
| **viewer** | Nur lesen, keine Aktionen |

### Quelle (lokal / LDAP)
- **lokal**: Passwort in der AutoPatch-Datenbank — über "Passwort ändern" aktualisierbar
- **LDAP**: Authentifizierung über Active Directory; Rolle wird bei jedem Login aus den Gruppen neu gesetzt

### Benutzer anlegen
Benutzername + Passwort + Rolle. E-Mail optional (für Benachrichtigungen).

### Passwort ändern
Eigenes Passwort jederzeit änderbar. Admin kann andere User-Passwörter zurücksetzen.

### Standard-Admin
Initial: Benutzer \`admin\`, Passwort \`admin\`. **Sofort ändern!**
`,

  '/cve': `
## CVE-Feed

Automatischer Sicherheits-Check der installierten Pakete gegen bekannte CVEs.

### Datenquelle
Die Schwachstellendaten werden von **OSV.dev** (Open Source Vulnerabilities) abgerufen — einem gemeinsamen Standard von Google, GitHub und der Community.

### Unterstützte Systeme
| OS | Ecosystem |
|----|-----------|
| Debian 10–13 | Debian:10 … Debian:13 |
| Ubuntu 18.04–24.04 | Ubuntu:xx.xx LTS |
| SUSE/RHEL | ⚠ noch nicht unterstützt |

### Check starten
1. Klick auf **Prüfen** in der Zeile des Hosts
2. AutoPatch verbindet sich via SSH, liest die Paketliste
3. OSV API wird mit bis zu 500 Paketen abgefragt
4. Ergebnis wird gespeichert und angezeigt

### Schweregrade
| Badge | CVSS-Score | Bedeutung |
|-------|-----------|-----------|
| \`CRITICAL\` | ≥ 9.0 | Sofortiger Handlungsbedarf |
| \`HIGH\`     | ≥ 7.0 | Baldige Behebung notwendig |
| \`MEDIUM\`   | ≥ 4.0 | Im nächsten Patch-Zyklus |
| \`LOW\`      | < 4.0 | Beobachten |

### CVE-Details
Klick auf **↗** öffnet den offiziellen CVE-Eintrag auf cve.org.

### Hinweis
Der Check prüft nur **installierte Pakete** — nicht Applikations-CVEs (z.B. Java-Bibliotheken).
`,

  '/manuals': `
## Handbücher

Zentrale Ablage für interne Handbücher und Dokumentation als HTML-Dateien.

### Handbuch öffnen
Klick auf einen Eintrag lädt das Handbuch in den Anzeigebereich rechts.

### Handbuch hochladen (Admin)
Klick auf **+ Hochladen** öffnet den Datei-Dialog. Erlaubte Formate: \`.html\`, \`.htm\`.

### Handbuch löschen (Admin)
Hover über einen Eintrag → Papierkorb-Icon erscheint.
`,

  '/auditlog': `
## Audit-Log

Unveränderliches Protokoll aller sicherheitsrelevanten Aktionen.

### Was wird protokolliert?
- Anmeldungen (\`login\`)
- Job-Erstellung und Ausführung
- Host-Änderungen (anlegen, bearbeiten, löschen)
- Benutzer-Änderungen
- Settings-Änderungen
- SSH-Key-Operationen
- Inventory-Sync

### Suche
Ctrl+K öffnet die globale Suche — sie durchsucht auch den Audit-Log.

### Aufbewahrung
Einträge werden **nicht automatisch gelöscht**. Bei Bedarf manuell per SQL bereinigen:
\`DELETE FROM AuditLog WHERE ts < '2025-01-01';\`
`,
}

export function getHelp(path) {
  return helpTexts[path] ?? `## ${path}\n\nFür diese Seite ist noch kein Hilfetext hinterlegt.`
}
