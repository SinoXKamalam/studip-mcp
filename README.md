# studip-mcp

Ein MCP-Server, mit dem Claude (oder ein anderer MCP-Client) **lesend** auf dein Stud.IP zugreift: Veranstaltungen, Dateien, neue Dateien finden und herunterladen, Ankündigungen.

*Inoffizielles Projekt, nicht verbunden mit Stud.IP e.V. oder einer Universität.*

> **English:** Read-only MCP server for the Stud.IP learning platform (JSON:API, Stud.IP ≥ 4.5). Run `studip-mcp --setup`, then install it as a Claude Code plugin or add it to any MCP client.

## Funktioniert das an meiner Uni?

Benötigt wird Stud.IP ab Version 4.5 mit freigeschalteter JSON:API und Login per Benutzername und Passwort. Schnelltest (ersetze die Adresse):

```bash
curl -i https://studip.deine-uni.de/jsonapi.php/v1/users/me
```

- `401` mit `WWW-Authenticate: Basic` → passt.
- `404` → die JSON:API ist an deiner Uni nicht freigeschaltet.
- Läuft der Login nur über Single Sign-On (Shibboleth), klappt die Anmeldung per Passwort meist nicht.

Getestet mit Stud.IP 6.0 (Universität Trier).

## Einrichtung

Voraussetzung: [uv](https://docs.astral.sh/uv/getting-started/installation/).

**1. Login speichern** (einmalig). Adresse, Benutzername und Passwort landen im Schlüsselbund des Betriebssystems (Windows-Anmeldeinformationsverwaltung, macOS-Schlüsselbund, Linux Secret Service), nicht in einer Datei:

```bash
uvx --from git+https://github.com/SinoXKamalam/studip-mcp studip-mcp --setup
```

**2a. Als Claude-Code-Plugin installieren:**

```
/plugin marketplace add SinoXKamalam/studip-mcp
/plugin install studip@studip-mcp
```

**2b. Oder in einen anderen MCP-Client eintragen** (z. B. Claude Desktop, `claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "studip": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/SinoXKamalam/studip-mcp", "studip-mcp"],
      "env": { "STUDIP_DOWNLOAD_DIR": "C:/Users/du/Studium" }
    }
  }
}
```

## Tools

| Tool | Was es macht |
|---|---|
| `list_courses` | Deine Veranstaltungen |
| `list_files(course_id)` | Alle Dateien einer Veranstaltung mit Ordner, Größe, Datum |
| `new_files(course_id, local_dir)` | Dateien, die lokal noch fehlen (Vergleich über die Dateigröße) |
| `download_file(file_id, target_dir)` | Lädt eine Datei herunter, überschreibt nie |
| `list_news(course_id)` | Ankündigungen einer Veranstaltung |

Beispiel: *„Schau, ob es in Betriebssysteme neue Dateien gibt, und sortier sie in `Semester_1/Betriebssysteme` ein.“*

## Sicherheit

- Nur lesend: Der Server schreibt nichts in dein Stud.IP.
- Downloads gehen nur in den Download-Ordner (`STUDIP_DOWNLOAD_DIR`, sonst das aktuelle Projektverzeichnis) und dessen Unterordner. Bestehende Dateien werden nie überschrieben.
- Das Passwort liegt nur im Schlüsselbund und wird nur per HTTPS an deine Stud.IP-Instanz geschickt.
- Bitte maßvoll abfragen, z. B. einmal am Tag. Beachte die Nutzungsbedingungen deiner Hochschule.

## Entwicklung

```bash
python studip_mcp.py --check   # Selbsttest ohne Netzwerk
```

Lizenz: MIT
