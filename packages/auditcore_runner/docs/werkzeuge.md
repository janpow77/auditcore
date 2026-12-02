# Prüfbank: Werkzeuge, Prüfprofile, Befunde

## Ablauf

1. **Autofix** ohne Modell (`lokal <profil> --beheben`): die Fixer der
   Werkzeuge im Profil (ruff, eslint, prettier, stylelint, markdownlint,
   codespell, typos, prek …).
2. **Codemods** ohne Modell: `ast-grep scan --update-all` (Regeln aus
   `sgconfig.yml`), dazu die Codemods aus `[codemods]` der Repo-Datei
   (libcst-Klassen, beliebige Befehle). Sie laufen nach den Autofixern.
3. **Prüfen**: `auditcore-runner lokal <profil>` führt die Werkzeuge im
   Runner-Image aus (`--host`: mit den Werkzeugen des Rechners). Cache je
   Werkzeug über `(werkzeug, version, konfigurations-hash, git-inhalt des pfads)`
   – identischer Inhalt wird nicht erneut geprüft. Ein Werkzeug mit
   Dateimuster (`applies_to`) entfällt, wenn das Repository keine passende
   Datei hat. Ohne Netz (`--network none`) laufen alle Werkzeuge außer
   osv-scanner, grype, trivy (Schwachstellen-Datenbanken), lychee-online und prek.
4. **Befunde**: `auditcore-runner befunde` – einheitliches Modell (Werkzeug,
   Regel, Datei:Zeile, Schwere, Fingerabdruck, Autofix ja/nein), dedupliziert,
   Pfade relativ zum Repository; `--baseline` zeigt nur neue Befunde
   (Fingerabdruck ohne Zeilennummer), `--sarif` für Code Scanning, `--budget`
   begrenzt den Bericht.
5. **Aufgabenpaket**: `befunde --aufgabenpaket datei.md` – nur Befunde, die
   kein Fixer lösen konnte; je Befund Datei:Zeile, Regel, Auszug und
   Fix-Hinweis (je Regel oder je Werkzeug); dazu der empfohlene headless-Aufruf
   (`claude -p … --max-budget-usd …` bzw. `codex exec --json`) mit Budget und
   Runden. Kopfzeile `# Aufgabenpaket <id> (<typ>)`, höchstens 60 000 Zeichen
   (Rest folgt im nächsten Paket) – passend zu Vorlagen wie `befunde-beheben`
   einer Steuerung. Ausgeführt wird nichts.

Vor dem Push: `auditcore-runner hook --schreiben` legt eine prek/pre-commit-
Konfiguration an (`prek install --hook-type pre-push`).

## Verifizierte Codemods

Strukturelle Änderungen laufen zuerst in einer temporären Kopie des sauberen
Git-Arbeitsbaums. Erst wenn alle in `auditcore-verification.json` hinterlegten
Kategorien durch `auditcore-refactor verify` mit `PASS` enden, übernimmt die
Prüfbank die geänderten Dateien in den Arbeitsbaum. Ein fehlendes Werkzeug,
eine erfolglose Transformation oder eine unvollständige Verifikation lässt das
Original unverändert.

```bash
# YAML-Regel liegt zur Review im Repository
auditcore-runner codemod ast-grep codemods/print-zu-logger.yml --pfad .

# Voll qualifizierter LibCST-Codemod; das Modul muss installiert/importierbar sein
auditcore-runner codemod libcst mein_projekt.codemods.RenameApi --pfad .
```

ast-grep, LibCST und `auditcore-refactor` werden als getrennte Programme
aufgerufen. Rezepte gehören versioniert ins Ziel-Repository; LibCST-Module sind
ausführbarer Code und müssen vor dem Lauf geprüft werden. Der Befehl lehnt einen
bereits veränderten oder unversionierte Dateien enthaltenden Arbeitsbaum ab,
damit er keine Arbeit des Benutzers überschreiben kann.

## Katalog

Alle Programme liegen fest gepinnt im Runner-Image (`data/werkzeuge/`:
Binärdateien mit SHA-256, Python- und Node-Werkzeuge mit Lockfile; Dependabot
hält pip und npm aktuell). Lizenzen: `THIRD_PARTY.md`.

| Werkzeug | Bereich | Parser | Autofix/Stufe | Netz |
|---|---|---|---|---|
| ruff (mit S- und D-Regeln) | python | ruff-json | ja | – |
| mypy, pyrefly | python | mypy-text, pyrefly-json | – | – |
| pytest, pytest-testmon, pytest-split-1v2/2v2 | python | junit-xml | – | – |
| pytest-gpu (`-m gpu`, Kosten: GPU) | gpu | junit-xml | – | – |
| vulture, deptry | python | vulture-text, deptry-json | – | – |
| mutmut | python | mutmut-text (überlebende Mutanten) | – | – |
| diff-cover | python | diff-cover-json (ungetestete Änderungen) | – | – |
| import-linter | struktur | import-linter-text | – | – |
| codegate | struktur | codegate-json (nur in auditcore-Repos) | – | – |
| jscpd | struktur | jscpd-json | – | – |
| ast-grep | struktur | ast-grep-json | Codemod | – |
| prek | struktur | – (nur Hooks) | Autofix | ja |
| gitleaks, betterleaks | sicherheit | gitleaks-Format (Geheimnis wird nie übernommen) | – | – |
| Opengrep (Regeln aus `.opengrep/`) | sicherheit | SARIF | – | – |
| osv-scanner, grype, trivy | sicherheit | SARIF | – | ja |
| syft | sicherheit | – (SBOM `sbom.spdx.json`) | – | – |
| zizmor, actionlint | sicherheit | SARIF, actionlint-json | – | – |
| codespell, typos | doku | codespell-text, typos-json | Autofix | – |
| markdownlint | doku | markdownlint-json | Autofix | – |
| lychee / lychee-online | doku | lychee-json | – | – / ja |
| eslint, prettier, stylelint | js | eslint-json, prettier-text, stylelint-json | ja / Autofix | – |
| tsc, vitest, knip, size-limit | js | tsc-text, vitest-junit, knip-json, size-limit-json | – | – |
| playwright, axe, lighthouse | gui | playwright-junit, axe-junit, lighthouse-json | – | – |

Befehle, die Projektabhängigkeiten brauchen (tsc, vitest, Playwright,
pytest-Plugins), nutzen die Installation des Projekts und fallen sonst auf die
Kopie im Image zurück. Weitere Werkzeuge werden als `Tool` (Befehl, Parser,
Autofix, Stufe, Kosten, Netz, Installation) registriert. Ein
Sammel-Orchestrator lässt sich als **ein** Werkzeug mit SARIF-Ausgabe einbinden
(`external_orchestrator`). reviewdog liegt im Image, um SARIF-Berichte als
Review-Kommentare zu posten; es ist kein Prüfwerkzeug.

## GUI-Prüfungen

Die Szenarien gehören ins geprüfte Repository, nicht ins Paket:

- **playwright**: `npx playwright test` mit der `playwright.config.*` des
  Projekts; Bildvergleiche über `toHaveScreenshot` mit Baselines im Repo.
  Baselines im Runner-Image erzeugen (feste Browser, Noto-/DejaVu-Schriften),
  sonst weichen Pixel zwischen Rechnern ab. Für Parität mehrerer
  Implementierungen (etwa Vue und React) vergleichen beide Fassungen gegen
  **denselben** Baseline-Namen.
- **axe**: dieselben Szenarien mit `@axe-core/playwright`, markiert mit `@axe`.
- **lighthouse**: `lhci autorun` mit der `lighthouserc.json` des Projekts;
  Befunde sind die fehlgeschlagenen Zusicherungen. Upload-Ziel `filesystem`
  setzen – ohne Netz gibt es keinen öffentlichen Upload.

## Prüfprofile

| Profil | Auslöser | Inhalt |
|---|---|---|
| `schnell` | lokal | ruff, typos, prettier, gitleaks; Autofix an |
| `pr` | lokal, pr | Linter, Typen, Tests, Geheimnisse, Workflows, Doku, Struktur, JS – ohne Netz |
| `voll` | nacht | `pr` plus pyrefly, vulture, jscpd, diff-cover, Sicherheit und GUI |
| `gui` | lokal, pr | playwright, axe, lighthouse, stylelint, eslint, tsc |
| `sicherheit` | pr, nacht | gitleaks, betterleaks, Opengrep, osv-scanner, grype, trivy, syft, zizmor, actionlint, ruff |
| `gpu` | fuell | pytest-gpu |
| `fuell` | fuell, nacht | mutmut, pytest-split, vulture, jscpd, lychee-online, codegate |

Werkzeuge ohne passende Dateien entfallen, die Auswahl ist daher für jedes
Repository neutral. Je Repo überschreibbar in `.auditcore-runner.toml`
(Schema: `data/schemas/repo-konfiguration.schema.json`):

```toml
[pruefprofile.pr]
werkzeuge = ["ruff", "mypy", "pytest", "gitleaks"]
ausloeser = ["lokal", "pr"]        # lokal, pr, nacht, fuell
zeitlimit_s = 1800
max_befunde = 200
autofix = false

[pruefprofile.pr.werkzeug.mypy]
zeitlimit_s = 900
prioritaet = 10                    # kleiner = früher
aktiv = true
befehl = ["mypy", "--strict", "src", "tests"]

[pruefprofile.schnell.werkzeug.ruff]
autofix_befehl = ["ruff", "check", "--fix", "src", "tests"]

[codemods]
libcst = ["projekt.codemods.AlteApiErsetzen"]
befehle = [["python", "-m", "projekt.umschreiben"]]
```

`befehl` und `autofix_befehl` sind Argumentlisten und werden ohne Shell
ausgeführt. Damit lassen sich Ziele und Optionen je Repository ändern, ohne den
globalen Katalog oder das Runner-Image anzupassen. Bei Parsern mit Ausgabedatei
muss `befehl` den Platzhalter `{ausgabe}` weiterhin enthalten.

Ein Werkzeug, das nicht im Katalog steht, darf ein Profil mit eigenem `befehl`
deklarieren (Bereich `eigen`):

```toml
[pruefprofile.pr]
werkzeuge = ["ruff", "compose"]

[pruefprofile.pr.werkzeug.compose]
befehl = ["docker", "compose", "config", "--quiet"]
```

Ohne `{ausgabe}` entscheidet der Exitcode: 0 ergibt keinen Befund, jeder andere
Exitcode einen Befund `exitcode` mit dem Ende der Ausgabe. Enthält `befehl` den
Platzhalter `{ausgabe}`, muss das Programm dort einen JUnit-Bericht
(`<name>.xml`) schreiben; Exitcode 0 und 1 gelten dann als gelaufen. Eigene
Werkzeuge werden nicht zwischengespeichert, weil ihr Ergebnis von Zuständen
außerhalb von Git abhängen kann (`.env`, laufende Container). Im Runner-Image
laufen sie ohne Netz; Befehle, die den Docker-Daemon oder Netz brauchen, gehören
in einen Lauf mit `--host`. Ein unbekanntes Werkzeug ohne `befehl` erscheint mit
Status `unbekannt`, und `lokal` endet mit Exitcode 2. Auch Katalogwerkzeuge mit
überschriebenem `befehl` werden nicht zwischengespeichert.

### Nichts geprüft ist rot

Ein Werkzeug, das nichts geprüft hat, meldet nie „ok“. Bei JUnit-Berichten
(pytest, vitest, Playwright, axe und eigene Werkzeuge mit `{ausgabe}`) gilt als
nichts geprüft: kein Bericht, kein Testfall oder nur übersprungene Testfälle.
Das Werkzeug erhält dann den Status `nichts_geprueft` und einen Befund
`nichts_geprueft` mit der Skip-Meldung („nichts geprüft – Kein lokaler
Backend-Container“). Eine Baseline blendet diesen Befund nicht aus. Werkzeuge,
die nur Befunde ausgeben (ruff, mypy, Linter), können „nichts geprüft“ nicht von
„nichts gefunden“ unterscheiden; dort bleiben 0 Befunde ein gültiges Ergebnis.

Das Ergebnisdokument trägt `gesamt` (`gruen`/`rot`) und `probleme` (je Werkzeug
eine Zeile). Rot ist es bei jedem Befund und bei den Status `nichts_geprueft`,
`fehlt`, `fehler`, `zeitlimit`, `unlesbar` und `unbekannt`; `entfaellt` (keine
passenden Dateien) bleibt grün. `lokal` und `befunde` enden bei Rot mit
Exitcode 1 (bei `unbekannt` mit 2) und nennen die Probleme auf stderr. Die
Oberfläche liefert das letzte Ergebnis unter `GET /api/ergebnis`.

Wer einen leeren Lauf bewusst zulassen will, setzt je Werkzeug:

```toml
[pruefprofile.pr.werkzeug.pytest]
leer_erlaubt = true   # Standard: false
```

Je Rechner schaltet die Oberfläche bzw. `~/.config/auditcore-runner/werkzeuge.json`
(`auditcore-runner/werkzeuge/1`) Werkzeuge je Profil an/aus, setzt Zeitlimit und
Priorität; das gilt vor der Repo-Datei.

## Messen

`auditcore-runner messen --repo <owner>/<repo> --tage 14` – CI-Dauern (Median,
p90, Anteil rot) und Token-Verbrauch aus Claude-Code- und Codex-Protokollen je
Arbeitsverzeichnis; `--otel-datei` wertet OTel-Metriken
(`claude_code.token.usage`, `claude_code.cost.usage`) nach `task_type` aus.

## Datenbank im Job

Das Image enthält PostgreSQL 16 mit TimescaleDB, PostGIS und pgvector sowie
Redis (Versionen in [THIRD_PARTY.md](../THIRD_PARTY.md)). Jobs, die bisher
einen Docker-Dienstcontainer (`services: postgres`) brauchten und deshalb
gehostet liefen, starten die Datenbank im eigenen Container, ohne Docker und
ohne sudo:

```yaml
- name: Testdatenbank
  if: runner.environment == 'self-hosted'
  run: auditcore-pg start --port 5432 --user app --password test --db app_test --redis
```

- Der Cluster liegt unter `$RUNNER_TEMP/pg` (`--dir`), lauscht nur auf
  127.0.0.1 und gehört dem Runner-Nutzer. Er lädt TimescaleDB vor und schreibt
  ohne fsync, ist also nur für Tests geeignet.
- Pflicht ist `--password` (TCP mit `scram-sha-256`) oder ausdrücklich
  `--ohne-passwort` (`trust`); ein leeres Passwort wird abgewiesen. Über den
  Unix-Socket im selben Verzeichnis gilt immer `trust`.
- Die Sortierregel ist `C.UTF-8`. Mit `--locale en_US.UTF-8` (oder
  `de_DE.UTF-8`) entspricht sie dem offiziellen `postgres`-Docker-Image.
- Ist ein Port schon belegt, bricht der Start ab; zählt nur, wenn der eigene
  Redis-Prozess antwortet. Bei einem Startfehler zeigt das Skript das Log und
  entfernt den Cluster, sodass ein neuer Versuch möglich ist.
- Die Erweiterungen legt der Job selbst an (`CREATE EXTENSION timescaledb`,
  `postgis`, `vector`), etwa über die eigenen Migrationen.
- Gibt es `--redis` (Port mit `--redis-port`), läuft Redis ohne Persistenz auf
  127.0.0.1.
- `auditcore-pg stop` beendet beide. Nötig ist das nicht, weil der Container
  nach dem Job verworfen wird.
- `psql`, `pg_dump` und `pg_restore` liegen als Version 16 im `PATH`, `initdb`
  und `pg_ctl` unter `/usr/lib/postgresql/16/bin`.
- poppler-utils (`pdftotext`, `pdftocairo`), ghostscript (`gs`) und
  tesseract-ocr mit deutschen Sprachdaten (`tesseract … -l deu`) sind
  ebenfalls im Image.

Gehostete Runner haben `auditcore-pg` nicht. Workflows, die beide Wege
kennen, unterscheiden über `runner.environment` und behalten für
`github-hosted` den Dienstcontainer.
