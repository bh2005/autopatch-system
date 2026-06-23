# AutoPatch Manager — Benutzerhandbuch

**AutoPatch Manager**  
Version 0.11.0 · Stand: Juni 2026

---

## Inhaltsverzeichnis

1. [Übersicht](#1-übersicht)
2. [Anmeldung und Rollen](#2-anmeldung-und-rollen)
3. [Dashboard](#3-dashboard)
4. [Hosts verwalten](#4-hosts-verwalten)
5. [Patch-Jobs](#5-patch-jobs)
6. [Staged Rollouts](#6-staged-rollouts)
7. [Dry-Run](#7-dry-run)
8. [Reports](#8-reports)
9. [Cron-Scheduler](#9-cron-scheduler)
10. [Benachrichtigungen](#10-benachrichtigungen)
11. [Settings](#11-settings)
12. [Benutzerverwaltung](#12-benutzerverwaltung)
13. [Audit-Log](#13-audit-log)
14. [CVE-Feed & Compliance](#14-cve-feed--compliance)
15. [LDAP / Active Directory](#15-ldap--active-directory)
16. [Playbooks](#16-playbooks)
17. [Wartungsfenster](#17-wartungsfenster)
18. [System-Logs](#18-system-logs)
19. [Lynis Security Audit](#19-lynis-security-audit)
20. [Häufige Fragen](#20-häufige-fragen)

---

## 1. Übersicht

AutoPatch Manager ist ein webbasiertes Werkzeug zur zentralen Verwaltung und Automatisierung von Linux-Patches in der Company IT-Infrastruktur.

**Unterstützte Betriebssysteme:**
- Debian 11/12/13
- Ubuntu 20.04 / 22.04 / 24.04
- SUSE Linux Enterprise Server (SLES) 15.x

**Kernfunktionen auf einen Blick:**

| Funktion | Beschreibung |
|---|---|
| Hosts | Server-Inventar mit OS-Erkennung, Compliance-Score (A–F) und Statusanzeige |
| Host-Variablen | Pro Host beliebige Ansible-Variablen als JSON (Proxy, Become-User, …) |
| Jobs | Manuelle Patch-Ausführung, Log-Abruf, Rerun- und Cancel-Button |
| Lynis Audit | Automatischer Sicherheits-Audit pro Host mit Hardening-Score und Detail-Warnungen |
| Paket-Diff | Nach jedem Patch: welche Pakete von welcher auf welche Version geändert wurden |
| SBOM | Vollständiger Paketstand nach jedem Patch gespeichert (Versionsverlauf) |
| Staged Rollouts | Schrittweise Rollouts mit Freigabe-Gates und konfigurierbarer Pause |
| Dry-Run | Update-Prüfung ohne tatsächliche Installation |
| Scheduler | Zeitgesteuerte Patch-Jobs (Cron-Syntax) |
| Wartungsfenster | Scheduler nur in erlaubten Zeitfenstern ausführen |
| Reports | Übersicht aller vergangenen Patch-Läufe |
| CVE-Feed | Schwachstellen-Check via OSV.dev (Debian/Ubuntu/SUSE) mit täglichem Alert |
| Compliance Score | A–F-Bewertung pro Host basierend auf CVE-Schweregrad und Patch-Alter |
| Proxy-Konfiguration | HTTP/HTTPS-Proxy in der Admin-UI konfigurieren und testen |
| Playbooks | Eigene Ansible-Playbooks verwalten, lint-prüfen und ausführen |
| SSH-Terminal | Browser-Terminal direkt auf Ziel-Host |
| Facts | SSH-basierte Systeminfo (RAM, CPU, Disk, Uptime) |
| Alerts | E-Mail und Webhook bei Job-Abschluss und CVE-Findings |
| LDAP/AD | Optionale Active-Directory-Authentifizierung |
| Audit-Log | Unveränderliches Protokoll aller Aktionen |
| System-Logs | Backend-Log-Ringpuffer in Echtzeit (Admin) |

---

## 2. Anmeldung und Rollen

### Anmeldung

Rufen Sie die Anwendung im Browser auf (URL vom Administrator erfragen).  
Geben Sie Benutzername und Passwort ein und klicken Sie auf **Anmelden**.

### Rollen und Berechtigungen

| Berechtigung | Admin | User | Viewer |
|---|:---:|:---:|:---:|
| Dashboard lesen | ✓ | ✓ | ✓ |
| Hosts ansehen (alle) | ✓ | — | ✓ |
| Hosts ansehen (eigene) | ✓ | ✓ | — |
| Hosts anlegen/bearbeiten/löschen | ✓ | — | — |
| Jobs starten | ✓ | ✓ | — |
| Jobs für eigene Hosts | ✓ | ✓ | — |
| Dry-Run starten | ✓ | ✓ | — |
| Reports lesen | ✓ | ✓ | ✓ |
| Scheduler verwalten | ✓ | — | — |
| Benachrichtigungen verwalten | ✓ | — | — |
| Settings verwalten | ✓ | — | — |
| Benutzerverwaltung | ✓ | — | — |
| Audit-Log lesen | ✓ | — | — |
| System-Logs lesen | ✓ | — | — |

**Wichtig:** Der initiale Standard-Admin-Account lautet `admin` / `admin`.  
Das Passwort muss unmittelbar nach der ersten Anmeldung geändert werden.

---

## 3. Dashboard

Das Dashboard gibt einen sofortigen Überblick über den Zustand der Infrastruktur.

### Kennzahlen (obere Zeile)

| Kachel | Bedeutung |
|---|---|
| **Total Hosts** | Gesamtanzahl konfigurierter Server |
| **Up to date** | Server mit Status `ok` nach letztem Patch |
| **Reboot needed** | Server, die nach dem Patch einen Neustart erfordern |
| **Errors** | Server, bei denen der letzte Patch fehlgeschlagen ist |

### Laufende Jobs

Wenn gerade ein Patch-Job aktiv ist, erscheint ein blauer Hinweis-Banner.  
Klick auf **View Jobs →** öffnet die Jobs-Ansicht.

### Zuletzt ausgeführte Jobs

Die Tabelle zeigt die letzten 8 Patch-Jobs mit Status, Datum und Auslöser.

### Handlungsbedarf

Eine zweite Tabelle listet alle Hosts mit einem Status ungleich `ok` (Fehler, Reboot nötig, unbekannt).

### Lynis Hardening Score

Unterhalb der Handlungsbedarf-Tabelle werden alle Hosts mit abgeschlossenem Lynis-Audit angezeigt.  
Farbige Mini-Balken zeigen den Hardening Index (0–100) auf einen Blick:

| Farbe | Bereich |
|---|---|
| Grün | ≥ 80 |
| Gelb | 60–79 |
| Rot | < 60 |

Ein Klick auf **Lynis Audit →** öffnet die vollständige Lynis-Ansicht.

---

## 4. Hosts verwalten

*(Nur für Administratoren vollständig verfügbar)*

### Host manuell anlegen

1. Navigieren Sie zu **Hosts**.
2. Klicken Sie **+ Add Host**.
3. Füllen Sie das Formular aus:
   - **Hostname** — muss dem Ansible-Inventory-Namen entsprechen
   - **IP-Adresse** — für die SSH-Verbindung
   - **OS Type** — Debian, Ubuntu oder SUSE
   - **OS Version** (optional) — z. B. `12`, `22.04`, `15.5`
   - **SSH User** — Standard: `ansible`
   - **SSH Port** — Standard: `22`
   - **Group** (optional) — für gruppenbasiertes Patching
4. Klicken Sie **Save**.

### Inventory-Sync

Hosts können automatisch aus der Ansible-Inventory-Datei importiert werden:

1. Klicken Sie **Inventory-Sync**.
2. Klicken Sie **Vorschau laden** — die erkannten Hosts werden angezeigt.
3. Wählen Sie den Sync-Modus:
   - **Merge** — neue Hosts anlegen, bestehende aktualisieren (empfohlen)
   - **Replace** — alle Hosts löschen und neu anlegen (Vorsicht!)
4. Klicken Sie **Jetzt importieren**.

**OS-Erkennung aus Gruppen:**  
Der Import erkennt das Betriebssystem automatisch aus dem Ansible-Gruppenname. Gruppen mit `ubuntu` im Namen → Ubuntu, `suse`/`sles` → SUSE, sonst → Debian.

### Host-Status

| Status | Bedeutung |
|---|---|
| `unknown` | Noch kein Patch durchgeführt |
| `ok` | Letzter Patch erfolgreich |
| `updating` | Patch läuft gerade |
| `reboot_required` | Patch ok, Neustart erforderlich |
| `error` | Letzter Patch fehlgeschlagen |

### Compliance-Score-Badge

Jede Host-Zeile zeigt ein farbiges **A–F-Badge**:

| Score | Bedeutung |
|---|---|
| **A** (grün) | Kein HIGH/CRITICAL CVE, letzter Patch < 30 Tage |
| **B** (hellgrün) | Kein HIGH/CRITICAL CVE, letzter Patch 30–90 Tage |
| **C** (gelb) | Kein HIGH/CRITICAL CVE, letzter Patch > 90 Tage |
| **D** (orange) | HIGH CVEs offen |
| **F** (rot) | CRITICAL CVEs offen |
| **—** | Noch kein CVE-Check oder Patch durchgeführt |

### Host-Variablen (Ansible)

Im Bearbeitungs-Formular eines Hosts gibt es den Bereich **▸ Ansible Host-Variablen**.  
Hier können beliebige Ansible-Variablen als JSON eingetragen werden:

```json
{
  "proxy_env": { "http_proxy": "http://example.com:8080" },
  "ansible_become_user": "root",
  "ansible_python_interpreter": "/usr/bin/python3.11"
}
```

Diese Variablen werden bei jedem Ansible-Lauf direkt in `hosts.yml` eingebettet und überschreiben globale Einstellungen. Die Syntax wird beim Speichern validiert (Fehlermeldung bei ungültigem JSON).

### Aktionsbuttons auf einer Host-Zeile

| Button | Funktion |
|---|---|
| Chart-Symbol | Systeminfo (Facts) laden |
| Schild-Symbol | CVE-Check starten / Ergebnis anzeigen |
| Terminal-Symbol | SSH-Terminal im Browser öffnen |
| Stift | Host bearbeiten (Admin) |
| Papierkorb | Host löschen (Admin) |

---

## 5. Patch-Jobs

### Neuen Job starten

1. Navigieren Sie zu **Jobs**.
2. Klicken Sie **+ New Job**.
3. Geben Sie einen **Job-Namen** ein (optional — wird automatisch mit Datum befüllt).
4. Wählen Sie das **Ziel**:
   - **Alle Hosts** — patcht alle konfigurierten Server
   - **Gruppe** — patcht alle Server einer Ansible-Gruppe
   - **Einzelner Host** — patcht einen bestimmten Server
5. Klicken Sie **Jetzt ausführen**.

Der Job startet sofort. Die Tabelle aktualisiert sich automatisch sobald der Job abgeschlossen ist.

### Job-Tabelle

Die Tabelle zeigt die letzten 20 Jobs. Status-Badges:

| Status | Bedeutung |
|---|---|
| `pending` | Job wartet auf Ausführung |
| `running` | Job läuft gerade (Badge blinkt) |
| `success` | Alle Hosts erfolgreich gepatcht |
| `partial` | Manche Hosts nicht erreichbar, erreichbare Hosts wurden erfolgreich ausgeführt |
| `failed` | Mindestens ein Host mit Fehler oder Playbook-Fehler |

**Aktionsbuttons am rechten Rand jeder Zeile (erscheinen beim Hover):**

| Symbol | Funktion | Wann sichtbar |
|---|---|---|
| 📄 (Log) | Ansible-Log in einem Modal anzeigen | Immer |
| ■ Rot (Stopp) | Job abbrechen | Status `running` oder `pending` |
| ↺ Grün (Rerun) | Job mit gleichen Parametern neu starten | Job abgeschlossen |
| ≡ Lila (Diff) | Paket-Diff anzeigen | Status `success`, Typ `patch` |
| ✏ | Job umbenennen | Admin |
| 🗑 | Job löschen | Admin |

### Log-Modal

Ein Klick auf eine Job-Zeile oder das Log-Icon öffnet den gespeicherten Ansible-Log in einem Dialog:
- **Gelb** — PLAY / TASK Markierungen
- **Grün** — erfolgreiche Aktionen (`ok=`, `changed=`)
- **Rot** — Fehler (`FAILED`, `ERROR`)
- **Grau** — übersprungene Tasks

Klicken Sie **✕** oder außerhalb des Dialogs, um ihn zu schließen.

### Paket-Diff

Nach einem erfolgreichen Patch-Job kann über das **lila Diff-Symbol** eine Tabelle geöffnet werden, die zeigt welche Pakete geändert wurden:

| Spalte | Inhalt |
|---|---|
| Paket | Name des Pakets |
| Von | Version vor dem Patch |
| Auf | Version nach dem Patch |
| Aktion | `upgraded` / `added` / `removed` |

### Ergebnis-Rückfluss aus Ansible

Nach Abschluss eines Jobs liest AutoPatch strukturierte Ergebnisse aus der Ansible-Ausgabe aus (`AUTOPATCH_JSON`-Marker):

| Feld | Quelle |
|---|---|
| `packages_updated` | Anzahl aktualisierter Pakete (apt / zypper) |
| `reboot_required` | Neustart-Bedarf gemäß `/var/run/reboot-required` (apt) bzw. `zypper needs-rebooting` |
| `packages_diff` | Paketliste vor/nach dem Patch (für Diff-Anzeige und SBOM) |

Hosts mit `reboot_required = true` erhalten automatisch den Status `reboot_required`.

---

## 6. Staged Rollouts

*(Nur Administratoren)*

Staged Rollouts ermöglichen einen schrittweisen Patch-Rollout über mehrere Gruppen oder Hosts hinweg — mit optionalen Freigabe-Gates und Pausen zwischen den Stages.

### Rollout anlegen

1. Navigieren Sie zu **Rollouts** (Sidebar, nur Admins).
2. Klicken Sie **+ Neuer Rollout**.
3. **Name** eingeben.
4. Stages definieren — jede Stage hat:
   - **Name** — z. B. „Dev", „Staging", „Production"
   - **Ziel** — Alle Hosts / Gruppe / Einzelner Host (ID)
   - **Freigabe erforderlich** — wenn aktiviert, stoppt der Rollout nach dieser Stage und wartet auf manuellen Klick
   - **Pause** — Wartezeit in Minuten zwischen dieser Stage und der nächsten
5. Weitere Stages mit **+ Stage** hinzufügen.
6. **Erstellen** klicken.

### Rollout starten

1. Klicken Sie **▶ Starten** auf dem Rollout-Eintrag.
2. Stage 1 startet sofort als normaler Patch-Job.
3. Echtzeit-Fortschritt erscheint unterhalb des Rollout-Eintrags.

### Freigabe-Gate

Wenn eine Stage mit **Freigabe erforderlich** abgeschlossen ist, erscheint der Status **paused** und ein **✓ Freigeben**-Button. Erst nach dem Klick startet die nächste Stage.

> **Hinweis:** Das Freigabe-Timeout beträgt 24 Stunden. Wird nicht freigegeben, bricht der Rollout automatisch ab.

### Stage-Status

| Symbol | Bedeutung |
|---|---|
| Blau (pulsierend) | Läuft gerade |
| Grün | Abgeschlossen |
| Rot | Fehlgeschlagen |
| Grau | Ausstehend |
| Gestrichen | Übersprungen (keine Hosts) |

### Rollout-Status

| Status | Bedeutung |
|---|---|
| `draft` | Angelegt, noch nicht gestartet |
| `running` | Eine Stage läuft gerade |
| `paused` | Wartet auf Freigabe |
| `done` | Alle Stages erfolgreich |
| `failed` | Eine Stage fehlgeschlagen — Rollout stoppt |
| `cancelled` | Manuell abgebrochen oder Timeout |

### Abbrechen / Löschen

- **Abbrechen** — stoppt den Rollout sofort (kein laufender Job wird abgebrochen, aber der nächste startet nicht)
- **Löschen** — nur möglich wenn Rollout nicht `running` oder `paused` ist

---

## 7. Dry-Run

Der Dry-Run prüft, welche Updates verfügbar sind, **ohne sie zu installieren**.

1. Klicken Sie **Dry-Run** (nur für Nicht-Viewer sichtbar).
2. Wählen Sie Ziel (Alle / Gruppe / Host).
3. Klicken Sie **Dry-Run starten**.
4. Das Log-Panel **Dry-Run** erscheint mit der Ausgabe von `gather_updates.yml`.

Die Ausgabe zeigt pro Host die Anzahl ausstehender Updates (`pending_updates`).  
Der Dry-Run erzeugt keinen Eintrag in der Job-Tabelle und hat keinen Einfluss auf den Host-Status.

---

## 8. Reports

Die Reports-Seite zeigt alle vergangenen Patch-Jobs in tabellarischer Form:

| Spalte | Beschreibung |
|---|---|
| **#** | Job-ID |
| **Job Name** | Vergebener Name |
| **Hosts** | Anzahl betroffener Server |
| **Success** | Anzahl erfolgreich gepatchter Hosts (grün) |
| **Failed** | Anzahl fehlgeschlagener Hosts (rot) |
| **Status** | Gesamtstatus des Jobs |
| **Date** | Erstellungszeitpunkt |

Klick auf eine Zeile zeigt den Ansible-Log des jeweiligen Jobs.

---

## 9. Cron-Scheduler

*(Nur Administratoren)*

Der Scheduler ermöglicht zeitgesteuerte Patch-Jobs.

### Neuen Zeitplan anlegen

1. Navigieren Sie zu **Scheduler**.
2. Klicken Sie **+ Neuer Zeitplan**.
3. Füllen Sie aus:
   - **Name** — beschreibender Name, z. B. "Wöchentlicher Patch Prod"
   - **Cron-Ausdruck** — Zeitplan im Unix-Cron-Format
   - **Ziel** — Alle Hosts, Gruppe oder einzelner Host
4. Klicken Sie auf einen **Schnellauswahl-Button** oder geben Sie manuell ein.
5. Klicken Sie **Speichern**.

### Cron-Format

```
┌──────── Minute (0-59)
│ ┌────── Stunde (0-23)
│ │ ┌──── Tag des Monats (1-31)
│ │ │ ┌── Monat (1-12)
│ │ │ │ ┌ Wochentag (0=So, 1=Mo … 6=Sa)
│ │ │ │ │
* * * * *
```

**Beispiele:**

| Cron-Ausdruck | Bedeutung |
|---|---|
| `0 2 * * 0` | Jeden Sonntag um 02:00 Uhr |
| `0 3 * * *` | Täglich um 03:00 Uhr |
| `0 4 * * 1-5` | Montag–Freitag um 04:00 Uhr |
| `0 2 1 * *` | 1. jeden Monats um 02:00 Uhr |
| `0 1 * * 6,0` | Sa+So um 01:00 Uhr |

### Job pausieren / aktivieren

Klicken Sie in der Tabelle auf **Pause** oder **Aktivieren** — der Job behält seinen nächsten Lauf-Zeitpunkt.

---

## 10. Benachrichtigungen

*(Nur Administratoren)*

AutoPatch kann nach jedem Patch-Job automatisch benachrichtigen.

### Endpunkt anlegen

1. Navigieren Sie zu **Alerts**.
2. Klicken Sie **+ Neu**.
3. Füllen Sie aus:
   - **Name** — z. B. "IT-Ops E-Mail"
   - **Typ** — E-Mail oder Webhook
   - **Ziel** — E-Mail-Adresse oder Webhook-URL (Teams, Slack)
   - **Auslöser** — Bei Fehler / Bei Erfolg / Immer
4. Klicken Sie **Speichern**.

### Voraussetzungen für E-Mail

SMTP muss unter **Settings → SMTP** konfiguriert sein.

### Webhook-Format (JSON)

```json
{
  "job_id": 42,
  "status": "success",
  "message": "AutoPatch: Job #42 abgeschlossen — Status: success"
}
```

### Test-Funktion

Klicken Sie **Test** auf einer Benachrichtigungs-Karte, um sofort eine Test-Nachricht zu senden.

---

## 11. Settings

*(Nur Administratoren)*

### SSH-Key

| Aktion | Beschreibung |
|---|---|
| **Upload** | Privaten SSH-Key hochladen (PEM/RSA-Format) |
| **Generieren** | Neues SSH-Key-Paar erzeugen (ed25519 oder RSA-4096) |
| **Public Key** | Anzeige und Kopieren des zugehörigen Public Keys |
| **Download** | Public Key als Datei herunterladen (`autopatch_id.pub`) |
| **Konnektivitätstest** | Prüft die SSH-Verbindung zu ausgewählten Hosts |
| **Löschen** | Entfernt den Key vom Server |

**Wichtig:** Der hochgeladene Public Key muss auf allen Ziel-Servern in  
`~/.ssh/authorized_keys` des SSH-Users (`ansible` per Standard) eingetragen sein.

### Key auf Host einspielen

Über diesen Abschnitt kann der gespeicherte Public Key **automatisch per SSH-Passwort** auf einen Ziel-Host übertragen werden — ohne manuelles Editieren der `authorized_keys`.

1. **Host** aus dem Dropdown wählen (nur aktivierte Hosts werden angezeigt).
2. **Temporärer Benutzer** — Benutzername für die initiale Passwort-Verbindung (wird automatisch aus der Host-Konfiguration vorausgefüllt).
3. **Temporäres Passwort** — Passwort für diese einmalige Verbindung.
4. **Key einspielen** klicken.

AutoPatch verbindet sich einmalig mit den eingegebenen Zugangsdaten, fügt den Public Key in `~/.ssh/authorized_keys` ein und setzt die korrekten Berechtigungen (`700` für `~/.ssh`, `600` für `authorized_keys`). Der Key wird nicht doppelt eingetragen, falls er bereits vorhanden ist.

**Sicherheitshinweis:** Das Passwort wird nicht gespeichert. Die Verbindung erfolgt ohne Agent-Forwarding.

### Ansible

| Einstellung | Standard | Beschreibung |
|---|---|---|
| `ansible_inventory` | `/app/ansible/inventory/hosts.yml` | Pfad zum Inventory |
| `ansible_config` | `/app/ansible/ansible.cfg` | Pfad zur Ansible-Konfiguration |
| `ansible_ssh_key` | `/app/data/ansible_id_rsa` | Pfad zum SSH-Key im Container |
| `max_parallel_hosts` | `5` | Max. gleichzeitige Patch-Prozesse |
| `reboot_after_patch` | `false` | Automatischer Neustart nach Patch |

**Hinweis:** Das Inventory (`hosts.yml`) wird vor jedem Ansible-Lauf automatisch aus der Datenbank neu generiert. Host-spezifische Ansible-Variablen (z.B. Proxy, Become-User) werden direkt im Formular des Hosts unter **Ansible Host-Variablen** gepflegt — nicht in dieser Einstellung. Änderungen direkt in der Datei werden beim nächsten Lauf überschrieben. Hosts über die **Hosts**-Seite oder den **Inventory-Sync** pflegen.

### SMTP

| Einstellung | Beispiel | Beschreibung |
|---|---|---|
| `smtp_host` | `example.com` | SMTP-Server |
| `smtp_port` | `587` | Port (587 = STARTTLS, 465 = SSL) |
| `smtp_user` | `autopatch@example.com` | Benutzername |
| `smtp_password` | `••••••` | Passwort |
| `smtp_from` | `autopatch@example.com` | Absender |
| `smtp_tls` | `true` | STARTTLS aktivieren |

### Proxy

| Einstellung | Beispiel | Beschreibung |
|---|---|---|
| Proxy aktivieren | Toggle | Aktiviert/deaktiviert die Proxy-Übergabe an Ansible |
| `proxy_http` | `http://example.com:8080` | HTTP-Proxy-URL |
| `proxy_https` | `http://example.com:8080` | HTTPS-Proxy-URL |
| `proxy_no_proxy` | `localhost,127.0.0.1,10.0.0.0/8` | Kommagetrennte Ausnahmen |

Der Button **⚡ Verbindung testen** prüft die Erreichbarkeit von `security.debian.org` durch den konfigurierten Proxy und zeigt die Latenz oder den Fehler an.

> Wenn für einzelne Hosts ein abweichender Proxy benötigt wird, kann dieser im Host-Formular unter **Ansible Host-Variablen** als `proxy_env`-JSON gesetzt werden — dieser überschreibt die globale Einstellung für genau diesen Host.

### CVE-Alerting

| Einstellung | Standard | Beschreibung |
|---|---|---|
| CVE-Alerting aktivieren | Toggle | Schaltet täglichen Auto-Scan ein/aus |
| Schweregrad-Schwelle | `HIGH + CRITICAL` | Welche Schweregrade eine Benachrichtigung auslösen |

Ist das Alerting aktiviert, führt AutoPatch täglich automatisch einen CVE-Check für alle Hosts durch. Bei Findings über der Schwelle wird eine Benachrichtigung an alle konfigurierten E-Mail/Webhook-Empfänger gesendet (Empfänger mit Auslöser „Bei Fehler" oder „Immer" unter **Benachrichtigungen**).

> Der nächste automatische Scan findet frühestens 23 Stunden nach dem letzten statt.

### RSyslog / Log-Weiterleitung

Alle strukturierten JSON-Logs des Backends können zusätzlich an einen zentralen Syslog-Server weitergeleitet werden (z. B. Graylog, Elastic, rsyslogd).

| Einstellung | Standard | Beschreibung |
|---|---|---|
| `rsyslog_host` | *(leer)* | Hostname oder IP des Syslog-Servers — leer = deaktiviert |
| `rsyslog_port` | `514` | UDP/TCP-Port |
| `rsyslog_protocol` | `udp` | `udp` (Standard, kein Verbindungsaufbau) oder `tcp` (zuverlässig, bestätigt) |

**Wichtig:**
- Änderungen wirken **sofort ohne Container-Neustart** — der Handler wird live ausgetauscht.
- Die DB-Einstellung hat Vorrang vor der Umgebungsvariable `RSYSLOG_HOST`.
- Wenn der Host leer gespeichert wird, wird die Weiterleitung vollständig deaktiviert.
- Der Indikator unter dem Formular zeigt an, ob die Weiterleitung aktiv ist.

---

## 12. Benutzerverwaltung

*(Nur Administratoren)*

### Benutzer anlegen

1. Navigieren Sie zu **Benutzer**.
2. Klicken Sie **+ Benutzer anlegen**.
3. Füllen Sie Benutzername, vollständigen Namen, Rolle und Passwort aus.
4. Klicken Sie **Speichern**.

### Host-Berechtigungen (Rolle `user`)

Benutzer mit der Rolle `user` sehen und patchen nur explizit zugewiesene Hosts:

1. Klicken Sie in der Spalte **Hosts** auf **Bearbeiten** neben dem gewünschten Benutzer.
2. Setzen Sie Häkchen bei den erlaubten Hosts.
3. Klicken Sie **Speichern**.

### Passwort ändern

Klicken Sie **Edit** beim Benutzer und geben Sie ein neues Passwort ein.  
Lassen Sie das Passwort-Feld leer, um das aktuelle Passwort beizubehalten.

### Benutzer deaktivieren

Statt zu löschen können Accounts über **Edit → Account aktiv** deaktiviert werden.

---

## 13. Audit-Log

*(Nur Administratoren)*

Das Audit-Log protokolliert alle sicherheitsrelevanten Aktionen unveränderlich.

### Aufgezeichnete Ereignisse

| Aktion | Auslöser |
|---|---|
| `login` | Erfolgreiche Anmeldung |
| `login_failed` | Fehlgeschlagener Anmeldeversuch |
| `host_create` | Neuer Host angelegt |
| `host_update` | Host bearbeitet |
| `host_delete` | Host gelöscht |
| `job_create` | Patch-Job gestartet |
| `user_create` | Benutzer angelegt |
| `user_update` | Benutzer bearbeitet |
| `user_delete` | Benutzer gelöscht |
| `settings_change` | Einstellung geändert |
| `ssh_key_upload` | SSH-Key hochgeladen |
| `ssh_key_delete` | SSH-Key gelöscht |
| `inventory_sync` | Inventory-Sync durchgeführt |

### Filtern

- **Aktion** — Dropdown mit allen vorkommenden Aktionstypen
- **Benutzer** — Freitext-Filter (Suche nach Benutzername, 300 ms debounced)
- **Aktualisieren** — Manuelles Neu-Laden

### Farb-Codierung

| Farbe | Bedeutung |
|---|---|
| Grün (Zeile) | Erstell-Aktionen, erfolgreiche Anmeldungen |
| Rot (Zeile) | Lösch-Aktionen, fehlgeschlagene Anmeldungen |
| Neutral | Alle anderen Aktionen |

---

## 14. CVE-Feed & Compliance

*(Nur Administratoren)*

Der CVE-Feed prüft installierte Pakete eines Hosts gegen die öffentliche OSV.dev-Datenbank auf bekannte Schwachstellen.

### Check durchführen

1. Auf der **Hosts**-Seite das Schild-Symbol (🛡) auf einer Host-Zeile klicken.
2. Der Check verbindet sich per SSH, liest **alle** installierten Pakete (`dpkg-query` / `rpm`) und befragt OSV.dev in Batches (je 1.000 Pakete).
3. Ergebnisse werden persistent gespeichert und im Modal angezeigt.

### Übersichtsseite `/cve`

- Alle Hosts sortiert nach Anzahl kritischer CVEs
- Rotes Banner wenn ein Host CRITICAL-CVEs hat
- Klick auf einen Host öffnet das Detail-Modal mit der vollständigen Findings-Liste

### Schweregrade

| Farbe | Stufe | CVSS-Score |
|---|---|---|
| Rot | CRITICAL | ≥ 9.0 |
| Orange | HIGH | ≥ 7.0 |
| Gelb | MEDIUM | ≥ 4.0 |
| Grau | LOW | < 4.0 |

Die Schweregrad-Erkennung wertet CVSS-v3-Vektoren aus (z. B. `CVSS:3.1/AV:N/AC:L/…`) und zusätzlich die Debian-Dringlichkeit (`ecosystem_specific.urgency`). `UNIMPORTANT` wird als `LOW` eingestuft.

### Severity-Filter im Modal

Die Pill-Buttons **Critical / High / Medium / Low** am oberen Rand des Modals filtern die Findings-Liste. Jedes Ergebnis enthält einen Direktlink zu `cve.org`.

### Unterstützte Ökosysteme

Debian 10–13, Ubuntu 18.04 / 20.04 / 22.04 / 24.04, SUSE / openSUSE.

### Compliance-Score

Der **Compliance-Score** (A–F) erscheint als Badge in der Hosts-Liste und wird aus zwei Quellen berechnet:

1. **CVE-Schweregrad** (letzter Check): CRITICAL → F, HIGH → D
2. **Patch-Alter** (letzter erfolgreicher Patch-Job): < 30 Tage → A, 30–90 Tage → B, > 90 Tage → C

Sind keine CVE-Daten oder kein Patch vorhanden, erscheint **—** (kein Score).

### SBOM / Paketverlauf

Nach jedem erfolgreichen `apt`-Patch wird der komplette installierte Paketstand des Hosts in der Datenbank gespeichert. Die Paket-Diff-Ansicht in der Jobs-Tabelle zeigt auf Basis dieser Snapshots, welche Pakete geändert wurden.

---

## 15. LDAP / Active Directory

*(Nur Administratoren — Konfiguration)*

AutoPatch Manager unterstützt optionale Authentifizierung gegen ein Active Directory oder OpenLDAP **parallel zu lokalen Usern**.

### Einrichten

1. **Settings → LDAP** öffnen.
2. Toggle **LDAP aktivieren** einschalten.
3. Felder ausfüllen:
   - **ldap_url** — z. B. `ldap://dc.example.com:389` oder `ldaps://…:636`
   - **ldap_bind_dn** — DN des Service-Accounts (Leserechte im AD benötigt)
   - **ldap_base_dn** — Suchbasis, z. B. `OU=Users,DC=ks,DC=com`
   - **ldap_user_filter** — Suchfilter, Standard: `(sAMAccountName={username})`
   - **ldap_admin_group** / **ldap_user_group** — Gruppen-DN-Teilstring für Rollenzuweisung
   - **ldap_default_role** — Fallback-Rolle für User ohne passende Gruppe
4. **Bind-Passwort** muss als Umgebungsvariable `LDAP_BIND_PASSWORD` gesetzt werden — nie in der UI.

### Verhalten beim Login

1. Ist LDAP aktiviert, wird zuerst LDAP versucht.
2. **Gefunden + Passwort korrekt** → Login, User in DB angelegt / aktualisiert.
3. **Gefunden + Passwort falsch** → 401, kein Fallback.
4. **Nicht gefunden** → Fallback auf lokale Datenbank.
5. **LDAP nicht erreichbar** → Fallback auf lokale Datenbank.

Lokale Admins können sich **immer** anmelden, auch wenn LDAP nicht verfügbar ist.

### auth_source-Badge

In der **Benutzerverwaltung** zeigt das Badge **LDAP** (blau) bzw. **lokal** (grau) die Herkunft des Accounts. LDAP-User können ihr Passwort nicht im AutoPatch Manager ändern.

---

## 16. Playbooks

*(Nur Administratoren)*

Eigene Ansible-Playbooks anlegen und direkt aus der Oberfläche ausführen.

### Playbook anlegen

1. **Playbooks → + Neues Playbook**
2. Name, optionale Beschreibung und Tags eintragen.
3. YAML-Inhalt des Playbooks eingeben (Syntax-Highlighting).
4. **Speichern**.

### Playbook mit Ansible Lint prüfen

Klicken Sie **✓ Lint** auf einer Playbook-Karte. AutoPatch führt `ansible-lint` auf dem Server aus (Timeout 30 s) und zeigt das Ergebnis direkt unter der Karte an:
- **Grün** — keine Fehler gefunden
- **Rot** — Lint-Ausgabe mit Fehler-Details (Datei, Zeile, Regel)

### Playbook ausführen

1. Playbook auswählen → **▶ Ausführen**.
2. Ziel wählen: **Alle Hosts**, **Gruppe** oder **Einzelner Host**.
3. Optional: **Dry-Run** aktiviert `--check`-Modus.
4. Das Ergebnis erscheint als Job `[Playbook] <Name>` in der Jobs-Ansicht.

---

## 17. Wartungsfenster

*(Nur Administratoren)*

Wartungsfenster begrenzen, wann der Cron-Scheduler Patch-Jobs ausführen darf.

### Fenster anlegen

1. **Wartungsfenster → + Neues Fenster**
2. **Wochentage** per Pill-Buttons wählen (Mo–So, mehrere möglich).
3. **Zeitbereich** in UTC eintragen (z. B. 02:00–04:00).
4. **Geltungsbereich**: alle Hosts, eine Gruppe oder ein einzelner Host.

### Verhalten

- Der Scheduler prüft vor jeder Ausführung, ob ein aktives Fenster den aktuellen Zeitpunkt abdeckt.
- Liegt kein Fenster vor (kein Fenster angelegt oder keins passt), wird der Job **übersprungen** und auf den nächsten geplanten Zeitpunkt verschoben.
- Mehrere Fenster können parallel aktiv sein — es reicht, wenn eines passt.

---

## 18. System-Logs

*(Nur Administratoren)*

Die System-Logs-Ansicht zeigt die internen Backend-Logs in Echtzeit — direkt im Browser, ohne Server-Zugriff.

### Zugang

Sidebar → **System-Logs** (Terminal-Icon, nur für Admins sichtbar).

### Funktionen

| Funktion | Beschreibung |
|---|---|
| Level-Filter | Buttons ALL / DEBUG / INFO / WARNING / ERROR / CRITICAL filtern die Anzeige; Zähler zeigen wie viele Einträge pro Level vorliegen |
| Freitext-Suche | Durchsucht Logger-Name und Log-Nachricht |
| Auto-Refresh | Aktualisiert automatisch alle 5 Sekunden (Toggle oben rechts) |
| Auto-Scroll | Springt automatisch zum neuesten Eintrag (Toggle oben rechts) |
| Traceback | Klick auf eine Zeile mit Fehler klappt den vollständigen Traceback auf |
| Download | Exportiert alle sichtbaren Einträge als `.txt`-Datei |

### Ringpuffer

Die letzten **2.000 Log-Einträge** werden im Arbeitsspeicher des Backends gehalten. Der Puffer wird beim Container-Neustart geleert. Für persistente Logs RSyslog-Weiterleitung unter **Settings → RSyslog** konfigurieren.

### Log-Felder

| Feld | Inhalt |
|---|---|
| Zeitstempel | ISO-8601-Zeit des Log-Eintrags |
| Level | DEBUG / INFO / WARNING / ERROR / CRITICAL |
| Logger | Python-Logger-Name (z. B. `patch_runner`, `routers.cve`) |
| Nachricht | Log-Text inkl. strukturierter Felder |

---

## 19. Lynis Security Audit

*(Alle Benutzer: lesen; Starten: User und Admin)*

Lynis ist ein Open-Source-Sicherheits-Auditing-Tool, das direkt auf dem Ziel-Host ausgeführt wird und einen **Hardening Index** (0–100) sowie eine Liste von Warnungen und Verbesserungsvorschlägen liefert.

### Lynis-Übersicht aufrufen

Navigieren Sie zu **Lynis Audit** in der Seitenleiste.

Die Tabelle zeigt alle Hosts mit dem jeweils neuesten Audit-Ergebnis:

| Spalte | Bedeutung |
|---|---|
| Host | Hostname und IP |
| Score | Hardening Index als farbiger Balken |
| Warnungen | Anzahl aktiver Warnungen |
| Vorschläge | Anzahl offener Verbesserungsvorschläge |
| Version | Installierte Lynis-Version |
| Geprüft am | Zeitstempel des letzten Audits |

Hosts sind aufsteigend nach Score sortiert (niedrigster Score = höchster Handlungsbedarf oben).

### Audit-Details anzeigen

Ein Klick auf einen Host lädt die **Audit-Historie** (letzte 12 Läufe).  
Ein Klick auf eine Historien-Zeile öffnet das Detail-Panel darunter:

- **Warnungen** (rot): sicherheitskritische Befunde mit Test-ID und Beschreibung
- **Vorschläge** (gelb): Empfehlungen zur Härtung, nicht kritisch

Format je Eintrag: `TEST_ID | Beschreibung`

### Neuen Audit starten

1. Klicken Sie **Audit starten**.
2. Wählen Sie das Ziel (alle Hosts / Gruppe / Einzelner Host).
3. Klicken Sie **Jetzt ausführen**.

Der Audit läuft als Job (Typ `lynis`). Nach Abschluss stehen die neuen Ergebnisse sofort in der Übersicht zur Verfügung.

> **Hinweis:** Sind einzelne Hosts nicht erreichbar (z. B. ausgeschaltet), erscheint der Job-Status als `partial`. Die erreichbaren Hosts wurden trotzdem vollständig ausgewertet.

### Lynis-Version

Das Playbook aktualisiert Lynis bei jedem Audit automatisch auf die neueste verfügbare Version im Paket-Repository (`apt-get install --only-upgrade lynis`).

---

## 20. Häufige Fragen

**Q: Der Patch-Job startet, aber kein Log erscheint.**  
A: Die Live-Log-Anzeige benötigt eine WebSocket-Verbindung. Prüfen Sie, ob der Browser WebSockets unterstützt und kein Proxy die Verbindung unterbricht. Der Connection-Indikator in der Sidebar zeigt den Status.

**Q: Ein Host erhält den Status `error` nach dem Patch.**  
A: Häufige Ursachen: SSH-Key nicht hinterlegt, Netzwerk-Erreichbarkeit, sudo-Berechtigungen des Ansible-Users fehlen. Der vollständige Ansible-Log ist im Report verfügbar. Detailliertere Backend-Logs unter **System-Logs** einsehbar.

**Q: Wie wähle ich einzelne Hosts aus, statt alle zu patchen?**  
A: Beim Anlegen eines Jobs (oder Zeitplans) **Gruppe** oder **Einzelner Host** als Ziel wählen. Gruppen werden aus dem Ansible-Inventory-Gruppenname befüllt.

**Q: Kann ich mehrere Patch-Jobs gleichzeitig laufen lassen?**  
A: Ja, begrenzt durch **max_parallel_hosts** in den Settings (Standard: 5). Jobs, die das Limit überschreiten, warten in der Warteschlange.

**Q: Wie ändere ich mein Passwort?**  
A: Für lokale Accounts: Benutzerverwaltung → Edit → neues Passwort eingeben. LDAP-Accounts müssen das Passwort im Active Directory ändern.

**Q: LDAP-Login funktioniert nicht, lokale Admins aber schon — was tun?**  
A: Prüfen Sie `ldap_url`, `ldap_bind_dn` und ob `LDAP_BIND_PASSWORD` in der `.env` gesetzt ist. Unter **System-Logs** erscheinen LDAP-Warnungen mit Details.

**Q: Der Inventory-Sync erkennt das OS falsch.**  
A: Die OS-Erkennung basiert auf dem Ansible-Gruppenname. Alternativ kann im Inventory ein Host-Variablen-Override gesetzt werden: `autopatch_os: ubuntu` (oder `debian`, `suse`).

**Q: Das Key-Einspielen schlägt fehl.**  
A: Mögliche Ursachen: (1) Passwort-Authentifizierung am SSH-Server deaktiviert (`PasswordAuthentication no` in `sshd_config`), (2) Der temporäre Benutzer hat kein Schreibrecht auf `~/.ssh/`, (3) Die IP-Adresse des Hosts ist nicht erreichbar. Für Root-Zugriff `sshpass`-kompatible Konfiguration sicherstellen.

**Q: CVE-Check zeigt keine Schweregrade (alle UNKNOWN).**  
A: OSV.dev liefert vollständige Daten nur per Einzelabruf. Stellen Sie sicher, dass der Container ausgehende HTTPS-Verbindungen zu `api.osv.dev` aufbauen kann.

**Q: Die System-Logs sind nach einem Neustart leer.**  
A: Der Ringpuffer liegt im Arbeitsspeicher und wird nicht persistiert. Für dauerhafte Logs RSyslog-Weiterleitung konfigurieren.

**Q: Das Inventory wird bei jedem Patch-Lauf überschrieben — kann ich es manuell bearbeiten?**  
A: Die Datei `ansible/inventory/hosts.yml` wird vor jedem Ansible-Lauf aus der Datenbank neu generiert. Änderungen dort werden überschrieben. Hosts ausschließlich über die **Hosts**-Seite oder den **Inventory-Sync** pflegen.

**Q: apt update schlägt fehl, auf der Kommandozeile des Servers funktioniert es aber.**  
A: In Unternehmensnetzen sind oft HTTP-Proxys erforderlich, die in nicht-interaktiven SSH-Sessions fehlen. Unter **Settings → Proxy** den Proxy eintragen und aktivieren. Der **⚡ Verbindung testen**-Button prüft die Erreichbarkeit sofort.

**Q: Der Compliance-Score zeigt für alle Hosts „—".**  
A: Es wurde noch kein CVE-Check durchgeführt. Entweder manuell über das Schild-Symbol auf der Hosts-Seite starten oder CVE-Alerting unter **Settings → Alerting** aktivieren — dann läuft täglich ein automatischer Check.

**Q: Ein Rollout stoppt nach der ersten Stage und wartet — obwohl „Freigabe erforderlich" deaktiviert war.**  
A: Prüfen Sie ob unter der Stage eine **Pause (Minuten)** eingetragen ist. Die Pause läuft auch ohne Freigabe-Gate. Der Rollout setzt sich nach Ablauf der Zeit automatisch fort.

**Q: Der Lint-Button zeigt „ansible-lint nicht gefunden".**  
A: `ansible-lint` wurde in der aktuellen Docker-Image-Version hinzugefügt (`requirements.txt`). Stellen Sie sicher, dass das aktuellste Image auf dem Server läuft (`docker load` + `docker compose up -d`).

**Q: Paket-Diff und SBOM zeigen keine Daten, obwohl Jobs erfolgreich waren.**  
A: Die Diff-Erfassung ist erst ab Version 0.10.0 aktiv. Ältere Jobs enthalten keinen Diff. Führen Sie einen neuen Patch-Job durch — der nächste erfolgreiche Lauf speichert den Snapshot.

---

*Dieses Handbuch gilt für AutoPatch Manager v0.10.0. Änderungen vorbehalten.*  
*Support: IT-Infrastruktur Ihre Organisation*
