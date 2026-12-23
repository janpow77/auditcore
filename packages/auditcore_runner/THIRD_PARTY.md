# Fremde Programme und Abhängigkeiten

## Python-Abhängigkeiten des Pakets

| Paket | Verwendung | Lizenz |
|---|---|---|
| PyYAML ≥ 6.0 | Workflow-Prüfung (Extra `workflows`) | MIT |
| PyJWT[crypto] ≥ 2.8 | GitHub-App-Anmeldung (Extra `github-app`) | MIT; cryptography: Apache-2.0 oder BSD-3-Clause |

Pflichtabhängigkeiten gibt es keine. Der Test `tests/test_lizenzen.py` prüft
die Lizenzen der installierten Extras `github-app` und `workflows` auf
MIT-Verträglichkeit.

## Protokoll-Referenz

| Quelle | Verwendung | Lizenz |
|---|---|---|
| github.com/actions/scaleset (Commit `e6daac7`) | Vorlage für das Protokoll des Backends `scaleset`; in Python nachgebaut, kein Code übernommen | MIT, Text in `LICENSES/actions-scaleset-MIT.txt` |

## Übernommene Daten

| Quelle | Verwendung | Lizenz |
|---|---|---|
| github.com/moby/profiles, `seccomp/default.json` (Modul `seccomp` v0.1.0, wie in Docker 29.1.3) | `data/buildkit/seccomp.json`: Docker-Standardprofil, geändert: `clone`, `mount`, `umount2`, `unshare`, `setns`, `pivot_root`, `keyctl`, die neuen Mount-Aufrufe sowie `sethostname`/`setdomainname` sind ohne `CAP_SYS_ADMIN` erlaubt (letzter Eintrag, Feld `comment`) | Apache-2.0, Text in `data/LICENSES/moby-profiles-Apache-2.0.txt` |

## Programme im Runner-Image (`data/Dockerfile`)

Separate Programme, die nur als eigener Prozess aufgerufen werden; nichts
davon ist in den Paketcode übernommen oder damit verlinkt. Pins:
`data/werkzeuge/binaer.json` (Binärdateien mit SHA-256), `requirements.txt`
und `requirements-libcst.txt` (Python, je eigene Umgebung), `package.json`
mit `package-lock.json` (Node). Dependabot hält pip und npm aktuell; die
Binärdateien werden mit Version und Prüfsumme gemeinsam angehoben.

### Basis

| Programm | Version | Lizenz | Quelle |
|---|---|---|---|
| GitHub Actions Runner (Basis-Image) | 2.337.0 (Digest gepinnt) | MIT | github.com/actions/runner |
| uv | 0.12.19 (Digest gepinnt) | MIT oder Apache-2.0 | github.com/astral-sh/uv |
| Rust-Toolchain (rustc, cargo, rustup, clippy, rustfmt) | 1.98.1 (Digest gepinnt) | MIT oder Apache-2.0 | github.com/rust-lang/rust |
| Node.js | 24.21.0 (SHA-256) | MIT (enthaltene Bibliotheken: siehe LICENSE im Archiv) | github.com/nodejs/node |
| Ubuntu-Pakete (Compiler, Pango, Cairo, DejaVu, Liberation, Noto …) | aus dem Basis-Image | jeweilige Paketlizenzen (Schriften u. a. OFL-1.1) | Ubuntu |
| Chrome for Testing (über Playwright) | zu Playwright 1.66.1 | BSD-3-Clause und enthaltene Lizenzen | chromium.googlesource.com |

### Datenbank für CI-Jobs (APT, Versionen fest)

Aus den signierten Paketquellen von PGDG (apt.postgresql.org und
apt-archive.postgresql.org) und Timescale (packagecloud.io); die Schlüssel
liegen unter `data/werkzeuge/*.asc` und werden beim Bau gegen ihren
Fingerabdruck geprüft. Separate Programme, die nur als eigener Prozess laufen;
die Copyright-Dateien der Pakete liegen im Image unter `/usr/share/doc/<paket>/`.

| Programm | Version | Lizenz | Quelle |
|---|---|---|---|
| PostgreSQL (Server und Client) | 16.15 | PostgreSQL License | postgresql.org |
| **PostGIS** | 3.6.4 | **GPL-2.0-or-later** (Paketlizenz unter `/usr/share/doc/postgresql-16-postgis-3/`) | postgis.net |
| pgvector | 0.8.7 | PostgreSQL License | github.com/pgvector/pgvector |
| **TimescaleDB** | 2.30.1 | Apache-2.0 (Kern) und **Timescale License (TSL, keine OSI-Lizenz)** für die Community-Funktionen (u. a. Continuous Aggregates, Kompression) | github.com/timescale/timescaledb |
| GEOS, PROJ (Abhängigkeiten von PostGIS) | 3.15.1, 9.9.0 (PGDG, fest) | LGPL-2.1-or-later, MIT | libgeos.org, proj.org |
| libpq5, postgresql-common | 19.0, 297 (PGDG, fest) | PostgreSQL License, GPL-2.0-or-later | postgresql.org |
| Redis | aus Ubuntu 24.04 (7.0) | BSD-3-Clause | Ubuntu |
| poppler-utils | aus Ubuntu 24.04 | GPL-2.0-or-later | Ubuntu |
| tesseract-ocr, tesseract-ocr-deu (Texterkennung, deutsche Sprachdaten) | aus Ubuntu 24.04 | Apache-2.0 | Ubuntu |
| **ghostscript** samt libgs10, libgs10-common, libgs-common, libjbig2dec0 | aus Ubuntu 24.04 | **AGPL-3.0-or-later** (einzige AGPL-Ausnahme, siehe unten) | Ubuntu |
| fonts-urw-base35 (Schriften für ghostscript) | aus Ubuntu 24.04 | AGPL-3.0 mit Font-Ausnahme | Ubuntu |

Zur TSL: Sie ist kostenfrei und der Quelltext offen, aber keine
OSI-Lizenz und damit keine freie Lizenz im engeren Sinn; sie untersagt,
TimescaleDB als Datenbankdienst für Dritte anzubieten. Sie ist bewusst gewählt
(Entscheidung vom 02.12.2026), weil Projekte Continuous Aggregates testen. Das Image nutzt TimescaleDB nur für Tests im eigenen Job. Wer nur
Apache-2.0 will, ersetzt das Paket durch `timescaledb-2-oss-postgresql-16`
(ohne Continuous Aggregates).

ghostscript samt Abhängigkeiten (libgs*, jbig2dec, URW-Schriften) steht unter
AGPL-3.0. Das ist die einzige AGPL-Ausnahme im Image (Entscheidung vom
02.12.2026): unveränderte Ubuntu-Pakete, das Tests nur als eigenen Prozess aufrufen
(PDF-Rendern); es wird weder angeboten noch über ein Netz bereitgestellt.
Projekte wie regulierung werten übersprungene Tests als Fehler, deshalb muss
`gs` im Image liegen, wenn ihre Abnahme lokal laufen soll. Die eigene Schicht
im Dockerfile lässt sich entfernen; solche Tests laufen dann wieder gehostet.
Das Image wird nur lokal gebaut und nicht in eine Registry veröffentlicht.

Die Lizenztexte aller APT-Pakete (PostgreSQL, PostGIS, TimescaleDB samt TSL,
ghostscript, Redis, poppler, tesseract) liegen im Image unter
`/usr/share/doc/<paket>/copyright`; `data/LICENSES/` enthält nur die
Lizenztexte der übrigen Werkzeuge. Redis, poppler-utils, tesseract-ocr und
ghostscript werden bewusst nicht gepinnt, sondern kommen wie die übrigen
Distributionspakete aus dem Ubuntu-Stand beim Bau.

### Binärdateien (SHA-256 geprüft)

| Programm | Version | Lizenz | Quelle |
|---|---|---|---|
| gitleaks | 8.30.1 | MIT | github.com/gitleaks/gitleaks |
| betterleaks | 1.8.1 | MIT | github.com/betterleaks/betterleaks |
| actionlint | 1.7.12 | MIT | github.com/rhysd/actionlint |
| osv-scanner | 2.6.0 | Apache-2.0 | github.com/google/osv-scanner |
| grype | 0.119.0 | Apache-2.0 | github.com/anchore/grype |
| syft | 1.52.0 | Apache-2.0 | github.com/anchore/syft |
| trivy | 0.74.0 (nur per SHA-256, siehe unten) | Apache-2.0 | github.com/aquasecurity/trivy |
| **Opengrep** | 1.30.0 | **LGPL-2.1** – Lizenztext und Quelle unter `LICENSES/` | github.com/opengrep/opengrep |
| lychee | 0.24.2 | Apache-2.0 oder MIT | github.com/lycheeverse/lychee |
| reviewdog | 0.21.2 | MIT | github.com/reviewdog/reviewdog |
| prek | 0.5.3 | MIT | github.com/j178/prek |

trivy wird ausschließlich über die Prüfsumme einer geprüften Release-Datei
eingebunden, nicht über Tags oder Installationsskripte (Lieferketten-Vorfall
GHSA-69fq-xp46-6x23 / CVE-2026-33634 mit manipulierten Tags und Images).
Opengrep ersetzt Semgrep; das Image enthält keine Semgrep-Regeln, Regeln
kommen aus `.opengrep/` des geprüften Projekts.

### Python-Werkzeuge (je eigene Umgebung)

| Programm | Version | Lizenz |
|---|---|---|
| ruff | 0.17.8 | MIT |
| mypy | 2.5.0 | MIT |
| zizmor | 1.33.1 | MIT |
| pyrefly | 1.5.3 | MIT |
| vulture | 2.16 | MIT |
| deptry | 0.25.1 | MIT |
| import-linter | 2.18 | BSD-2-Clause |
| **codespell** | 2.4.3 | **GPL-2.0-only** – Lizenztext und Quelle unter `LICENSES/` |
| typos | 1.53.0 | MIT oder Apache-2.0 |
| mutmut | 3.10.0 | BSD-3-Clause |
| diff-cover | 10.6.0 | Apache-2.0 |
| ast-grep-cli | 0.51.4 | MIT |
| libcst | 1.10.0 | MIT (Teile PSF-2.0 und Apache-2.0) |

pytest-testmon und pytest-split (beide MIT) gehören in die Testumgebung des
geprüften Projekts und sind nicht im Image.

### Node-Werkzeuge (`/opt/node-tools`)

| Programm | Version | Lizenz |
|---|---|---|
| @playwright/test | 1.66.1 | Apache-2.0 |
| **@axe-core/playwright** (mit axe-core 4.14.1) | 4.14.1 | **MPL-2.0** – Lizenztext und Quelle unter `LICENSES/` |
| @lhci/cli | 0.18.0 | Apache-2.0 |
| typescript | 7.1.2 | Apache-2.0 |
| vitest | 5.1.2 | MIT (Abhängigkeit lightningcss: MPL-2.0, siehe `LICENSES/`) |
| prettier | 3.10.3 | MIT |
| stylelint | 17.15.0 | MIT |
| jscpd | 5.4.4 | MIT |
| knip | 6.57.0 | ISC |
| size-limit, @size-limit/file | 14.3.0 | MIT |
| markdownlint-cli | 0.50.1 | MIT |

Alle übrigen Pakete im Lockfile stehen unter MIT, ISC, Apache-2.0,
BSD-2/3-Clause, 0BSD, MIT-0, BlueOak-1.0.0, CC0-1.0, der Wahl
„MIT OR CC0-1.0“ (type-fest) oder Python-2.0 beziehungsweise PSF-2.0 (argparse). Ohne Lizenzfeld im Lockfile und von Hand geprüft:
parse-cache-control 1.0.1 (BSD-3-Clause), svg-tags 1.0.0 (MIT). Der Test
`tests/test_image_lizenzen.py` prüft Lockfile, Pins, die APT-Pakete und diese Tabelle.

## Copyleft-Programme

GPL-, LGPL- und MPL-lizenzierte Werkzeuge liegen nur als separate,
unveränderte Programme im Image; AGPL-Werkzeuge sind nicht enthalten, mit
einer Ausnahme: ghostscript samt Abhängigkeiten aus Ubuntu (siehe „Datenbank
für CI-Jobs“). Lizenztexte und Quellverweise der Werkzeuge:
`src/auditcore_runner/data/LICENSES/`, im Image unter
`/usr/share/doc/auditcore-runner/LICENSES/`; die der APT-Pakete unter
`/usr/share/doc/<paket>/copyright`. Keine kommerziellen Werkzeuge im
Standard-Image; einzige nicht OSI-lizenzierte Komponente ist der TSL-Teil von
TimescaleDB (siehe oben).
