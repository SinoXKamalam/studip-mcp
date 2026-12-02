"""studip-mcp: read-only MCP server for Stud.IP (JSON:API, Stud.IP >= 4.5).

Setup (once; stores URL, username and password in the OS keychain):
    studip-mcp --setup
"""
import base64, getpass, json, os, re, sys, urllib.error, urllib.parse, urllib.request
from pathlib import Path

import keyring
from mcp.server.fastmcp import FastMCP

SERVICE = "studip-mcp"
mcp = FastMCP("studip")


def _root():
    """Download-/Vergleichsordner: STUDIP_DOWNLOAD_DIR oder das aktuelle Projekt."""
    return Path(os.environ.get("STUDIP_DOWNLOAD_DIR") or Path.cwd()).resolve()


def _config():
    url, user = keyring.get_password(SERVICE, "_url"), keyring.get_password(SERVICE, "_username")
    pw = user and keyring.get_password(SERVICE, user)
    if not (url and pw):
        raise RuntimeError("Stud.IP-Login fehlt: einmal `studip-mcp --setup` im Terminal ausführen.")
    return url, "Basic " + base64.b64encode(f"{user}:{pw}".encode()).decode()


def _get(path, raw=False):
    base, header = _config()
    # Pfade aus links.next kommen vom Server (inkl. evtl. Unterpfad der Installation), eigene hängen wir an die Basis an.
    url = urllib.parse.urljoin(base + "/", path) if "jsonapi.php" in path else f"{base}/jsonapi.php/v1{path}"
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.api+json", "Authorization": header})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read() if raw else json.load(r)


def _all(path):
    """Alle Seiten einer JSON:API-Liste einsammeln."""
    doc = _get(path + ("&" if "?" in path else "?") + "page%5Blimit%5D=100")
    items = list(doc["data"])
    while (nxt := (doc.get("links") or {}).get("next")) and doc["data"]:
        doc = _get(nxt)
        items += doc["data"]
    return items


def _me():
    return _get("/users/me")["data"]["id"]


def _safe(d, root=None):
    """Ordner auflösen; nur innerhalb des Download-Ordners erlaubt."""
    root = root or _root()
    p = Path(d)
    p = (p if p.is_absolute() else root / p).resolve()
    if not p.is_relative_to(root):
        raise ValueError(f"Ordner muss in {root} liegen: {d}")
    return p


def _filename(name):
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")
    if not name:
        raise ValueError("Ungültiger Dateiname vom Server")
    return name


@mcp.tool()
def list_courses() -> list[dict]:
    """Meine Stud.IP-Veranstaltungen (id, Titel, Veranstaltungsnummer)."""
    return [
        {"id": c["id"], "title": c["attributes"].get("title"), "number": c["attributes"].get("course-number")}
        for c in _all(f"/users/{_me()}/courses")
    ]


@mcp.tool()
def list_files(course_id: str) -> list[dict]:
    """Alle Dateien einer Veranstaltung mit Ordnername, Größe (Bytes) und Änderungsdatum."""
    folders = {f["id"]: f["attributes"].get("name") for f in _all(f"/courses/{course_id}/folders")}
    out = []
    for f in _all(f"/courses/{course_id}/file-refs"):
        a = f["attributes"]
        parent = ((f.get("relationships") or {}).get("parent") or {}).get("data") or {}
        out.append({"id": f["id"], "name": a.get("name"), "folder": folders.get(parent.get("id"), ""),
                    "size": a.get("filesize"), "changed": a.get("chdate")})
    return out


@mcp.tool()
def new_files(course_id: str, local_dir: str = ".") -> list[dict]:
    """Dateien der Veranstaltung, von denen in local_dir (inkl. Unterordnern) noch keine Datei gleicher Größe liegt.
    local_dir ist relativ zum Download-Ordner."""
    # ponytail: Vergleich nur über Bytegröße, weil Stud.IP-Namen (Leerzeichen, Umlaute) beim Download zu Unterstrichen werden
    # und lokal oft umbenannt wird; zwei verschiedene Dateien exakt gleicher Größe würden übersehen. Upgrade: Hash nach Download.
    have = {p.stat().st_size for p in _safe(local_dir).rglob("*") if p.is_file()}
    return [f for f in list_files(course_id) if f["size"] not in have]


@mcp.tool()
def download_file(file_id: str, target_dir: str) -> str:
    """Lädt eine Datei (id aus list_files/new_files) nach target_dir (relativ zum Download-Ordner). Überschreibt nie."""
    dest = _safe(target_dir) / _filename(_get(f"/file-refs/{file_id}")["data"]["attributes"]["name"])
    if dest.exists():
        return f"Existiert schon, nicht überschrieben: {dest}"
    data = _get(f"/file-refs/{file_id}/content", raw=True)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with open(dest, "xb") as fh:
        fh.write(data)
    return str(dest)


@mcp.tool()
def list_news(course_id: str) -> list[dict]:
    """Ankündigungen einer Veranstaltung (Titel, Datum, Text ohne HTML)."""
    return [
        {"title": n["attributes"].get("title"), "date": n["attributes"].get("publication-start") or n["attributes"].get("mkdate"),
         "text": re.sub(r"<[^>]+>", " ", n["attributes"].get("content") or "").strip()}
        for n in _all(f"/courses/{course_id}/news")
    ]


def _setup():
    url = input("Stud.IP-Adresse (z. B. https://studip.uni-trier.de): ").strip().rstrip("/")
    if not url.startswith("https://"):
        sys.exit("Bitte eine https://-Adresse angeben.")
    user = input("Benutzername: ").strip()
    keyring.set_password(SERVICE, "_url", url)
    keyring.set_password(SERVICE, "_username", user)
    keyring.set_password(SERVICE, user, getpass.getpass("Passwort (wird nicht angezeigt): "))
    try:
        print("Login ok:", _get("/users/me")["data"]["attributes"].get("formatted-name"))
    except urllib.error.HTTPError as e:
        hint = " (JSON:API an dieser Uni evtl. nicht freigeschaltet)" if e.code == 404 else ""
        print(f"Login fehlgeschlagen: HTTP {e.code}{hint}. Mit richtigen Daten erneut `--setup` ausführen.")


def _check():
    root = Path("/tmp/x").resolve()
    assert _safe("sub", root) == root / "sub"
    for bad in ("..", "../..", "/etc"):
        try:
            _safe(bad, root); raise AssertionError(bad)
        except ValueError:
            pass
    assert _filename("..\\evil:x.pdf") == "_evil_x.pdf" and _filename("VL 01.pdf") == "VL 01.pdf"
    print("check ok")


def main():
    {"--setup": _setup, "--check": _check}.get(sys.argv[1] if len(sys.argv) > 1 else "", mcp.run)()


if __name__ == "__main__":
    main()
