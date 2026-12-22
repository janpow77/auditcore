# CI-Automatisierung: was ohne Menschen läuft

Prüfungen und Routinekorrekturen laufen in auditcore weitgehend automatisch in
GitHub Actions (überwiegend auf den eigenen Runnern, siehe
[self-hosted-runner.md](self-hosted-runner.md)). Diese Seite beschreibt, was
automatisch passiert, wo weiterhin ein Mensch oder Claude gebraucht wird und wie
man einzelne Teile abschaltet.

## Überblick

| Baustein | Datei | Auslöser | Ergebnis |
|---|---|---|---|
| Sammel-Check `ci-ok` | `.github/workflows/code-quality-gate.yml` | jeder PR | grün, wenn alle Jobs in seinem Abhängigkeitsgraphen (`needs`) wie erforderlich bestanden oder zu Recht übersprungen sind |
| Autofix | `.github/workflows/autofix.yml` | PR aus diesem Repository | Commit „chore(autofix): …“ |
| Branches aktuell halten | `.github/workflows/update-pr-branches.yml` | Push auf main | Merge von main in offene PR-Branches, Label „konflikt“ |
| Dependabot | `.github/dependabot.yml` | montags 05:00 | gruppierte Update-PRs für pip, npm, GitHub Actions |
| Dependabot-Auto-Merge | `.github/workflows/dependabot-automerge.yml` | Dependabot-PR | Auto-Merge für Patch/Minor von Entwicklungswerkzeugen |
| Nächtliche Vollprüfung | `.github/workflows/nightly.yml` | täglich 01:17 UTC, manuell | Issue „Nightly rot“ anlegen/kommentieren/schließen |
| Auto-Merge (Repo) | Repo-Einstellung | `gh pr merge --auto` | Squash-Merge nach grünen Required Checks, Branch wird gelöscht |

## Required Checks und `ci-ok`

Branch-Protection auf main verlangt `code-quality-gate` und `ci-ok`.

Der Workflow `code-quality-gate.yml` startet die PR-Prüfungen gemeinsam.
`quality` und das Qualitätsgate sind immer erforderlich. Der Job `changes`
prüft den vollständigen Git-Diff ab dem gemeinsamen Vorfahren. Bei einer
Umbenennung berücksichtigt er beide Pfade. Er bestimmt, ob die Prüfungen
für Fachpakete, JavaScript und das Donut-Image erforderlich sind.

GitHub startet `ci-ok` erst nach Abschluss dieser Jobs. Während der Wartezeit
bleiben die Runner frei. `changes` und `ci-ok` führen keinen PR-Code aus und laufen
deshalb immer auf `ubuntu-latest`, nicht auf den eigenen Runnern. Außerhalb von PRs
heißt der Sammeljob „ci-ok (kein PR)“, damit ein Notfall- oder Push-Lauf keinen
übersprungenen Pflichtcheck `ci-ok` auf den Commit setzt. Im Notfalllauf
(`workflow_dispatch`) endet er zusätzlich rot, statt übersprungen zu werden. Ein fehlender Pfadentscheid, eine abgebrochene
Prüfung oder ein übersprungener Pflichtjob lässt den Sammelcheck scheitern.
Neue PR-Prüfungen in den Abhängigkeitsgraphen (`needs`) aufnehmen; die Auswertung
verlangt jeden Job daraus, außer `changes` nennt ihn als pfadabhängig.
Bei einem Fehler die fehlgeschlagenen Jobs im gemeinsamen Lauf erneut starten.

### Umfang von `js-packages`

- **PR:** Typprüfung und Tests laufen für die geänderten npm-Pakete und alle, die
  mittelbar von ihnen abhängen (`scripts/js/affected-packages.mjs --base HEAD^1`).
  Lockfile-Änderungen an Fremdpaketen, gemeinsame Konfiguration, `scripts/js/`,
  der Workflow und jeder nicht zugeordnete Pfad wählen alle Pakete. Welche Pakete
  geprüft wurden, steht in der Step-Summary. Bau, Lint, Paritäts-Gate, README-Prüfung
  und Installationsbeispiele laufen immer für alle.
- **main, nightly, Handstart:** alle Pakete.
- **Node 20 und 22:** Tests, Bau, README-Schnellstarts und Beispiele laufen auf beiden
  Versionen. Typprüfung, Lint, Lizenzen, Paritäts-Gate und API-Überblick hängen nicht
  von der Node-Version ab und laufen nur mit Node 22.
- Liest ein Paket neue Dateien außerhalb von `packages-js/`, gehören sie in
  `EXTERNAL_INPUTS`; `scripts/js/test/affected-packages.test.mjs` schlägt sonst fehl.

## Auto-Merge

Repo-Einstellungen: `allow_auto_merge=true`, `delete_branch_on_merge=true`.
PRs werden direkt nach dem Öffnen angemeldet, statt auf die CI zu warten:

```bash
gh pr merge <nr> --auto --squash
```

Auto-Merge gibt es nur über GraphQL (`enablePullRequestAutoMerge`), nicht über
REST. Ist das GraphQL-Kontingent erschöpft, die Anmeldung nach dem Reset nachholen.

## Autofix

Läuft bei jedem PR aus diesem Repository (nie bei Forks, nie bei Dependabot,
nicht bei Entwürfen) und nur für die im PR geänderten Dateien:

1. `ruff check --fix` (nur sichere Korrekturen) und `ruff format` für geänderte
   `.py`-Dateien. ruff nimmt je Datei die Konfiguration des nächstgelegenen
   `pyproject.toml`, also die des jeweiligen Pakets.
2. `eslint --fix` für geänderte Dateien in `packages-js/` und `scripts/js/`.
3. `auditcore-codegate check --update-baseline`, wenn `src/`, `packages/` oder
   `packages-js/` betroffen sind. `scripts/ci_baseline_lower_only.py` übernimmt
   davon **nur Absenkungen**. Anhebungen, neue oder entfernte Pakete, neue
   Begründungen und Werkzeugversionen bleiben unverändert; eine mypy-Metrik wird
   nur abgesenkt, wenn die mypy-Version der Baseline entspricht.

Ergibt das Änderungen, entsteht ein Commit „chore(autofix): ruff, eslint,
Baseline abgesenkt“ (je nach Inhalt) auf dem PR-Branch – vorausgesetzt, der
Deploy-Key ist eingerichtet (siehe unten).

Sicherheitsmodell:

- Kein `pull_request_target`. Der Job `fix` führt den PR-Code aus (pip-Installation,
  ESLint-Konfiguration), hat aber nur Leserechte und keine Secrets. Er erzeugt
  nur einen Patch.
- Der Job `push` führt keinen PR-Code aus. Er prüft, dass der Patch nur
  Python-Dateien, JS/TS/Vue-Dateien unter `packages-js/`/`scripts/js/` und
  `quality/baseline.json` berührt, wendet ihn an und pusht. Git-Hooks sind dabei
  abgeschaltet.
- Endlosschleife: Ist der letzte Commit ein „chore(autofix)“-Commit, läuft nichts.
  Die Korrekturen sind außerdem idempotent.

Wer lokal weiterarbeitet, holt den Autofix-Commit vor dem nächsten Push:
`git pull --no-rebase`.

## Branches aktuell halten

Nach jedem Push auf main mergt `update-pr-branches` (mit Deploy-Key) main in alle offenen PRs aus
diesem Repository (keine Entwürfe, keine Dependabot-PRs). Merge statt Rebase,
kein Force-Push. Pro Lauf höchstens 25 Aktualisierungen mit 15 Sekunden Pause.
Bei einem Konflikt bleibt der Branch unverändert, und der PR bekommt das Label
**„konflikt“**. Das Label verschwindet beim nächsten konfliktfreien Lauf.

## Deploy-Key `AUTOMATION_DEPLOY_KEY` (einmalig vom Maintainer einzurichten)

GitHub startet für Pushes mit dem `GITHUB_TOKEN` keine Workflows. Ein
Autofix-Commit oder ein aktualisierter Branch hätte dann keine CI, die Required
Checks blieben aus, und der PR hinge. Deshalb pushen `autofix` und
`update-pr-branches` nur per SSH mit einem Deploy-Key (Schreibrecht), dessen
privater Schlüssel als Actions-Secret `AUTOMATION_DEPLOY_KEY` hinterlegt ist.

**Ohne das Secret** pushen beide Workflows nichts: `autofix` legt die Korrekturen
nur als Artefakt `autofix-patch` ab (Hinweis im Lauf), `update-pr-branches`
markiert nur Konflikte mit dem Label „konflikt“ (über `mergeable_state`).

- Das Secret steht nur den Jobs `autofix/push` und `update-pr-branches/update`
  zur Verfügung. Beide führen keinen PR-Code aus. Fork-PRs erhalten keine Secrets.
- Direkte Pushes auf main verhindert die Branch-Protection auch für den Deploy-Key.
- Einrichten oder erneuern (lokal, als Maintainer):
  ```bash
  ssh-keygen -t ed25519 -N '' -C auditcore-automation -f /tmp/automation_key
  gh api -X POST repos/janpow77/auditcore/keys -f title='auditcore-automation' \
    -f key="$(cat /tmp/automation_key.pub)" -F read_only=false
  gh secret set AUTOMATION_DEPLOY_KEY --repo janpow77/auditcore < /tmp/automation_key
  shred -u /tmp/automation_key /tmp/automation_key.pub
  # alten Schlüssel entfernen: gh api repos/janpow77/auditcore/keys, dann DELETE …/keys/<id>
  ```

## Dependabot

Wöchentlich (montags 05:00 Europe/Berlin), gruppiert:

- **pip**: Root und jedes `packages/*`-Verzeichnis. Gruppen `python-dev-tools`
  (ruff, mypy, pytest*, bandit, pip-audit, build, twine, setuptools, wheel,
  coverage, types-*, cyclonedx-*) und `python-runtime` (alles andere).
- **npm**: Root-Workspace. Gruppen `npm-buendel` (Vite, Rolldown, Vue und
  weitere Bausteine des Runner-Bündels), `npm-dev-tools` (übrige
  devDependencies) und `npm-runtime` (dependencies).
- **github-actions**: Workflows und `.github/actions/*`, Gruppe `github-actions`.
  Actions bleiben per SHA gepinnt; Dependabot aktualisiert SHA und Versionskommentar.
- **Werkzeuge des Runner-Images**: `runner-python-werkzeuge` und
  `runner-node-werkzeuge`.

Sicherheitsupdates kommen unabhängig vom Wochentermin und sind je
Eintrag in `dependabot.yml` gebündelt: `python-sicherheit`, `npm-buendel-sicherheit`,
`npm-sicherheit`, `github-actions-sicherheit`, `donut-train-sicherheit` (ohne
torch), `node-helfer-sicherheit`, `runner-python-sicherheit` und `runner-node-sicherheit`. Diese
Gruppen werden nicht automatisch gemergt.

Gruppen enthalten nur Patch- und Minor-Updates. Major-Updates kommen als
Einzel-PRs; im npm-Root-Workspace schlägt Dependabot sie nur bei
Sicherheitslücken vor.

`dependabot-automerge` meldet einen Dependabot-PR zum Auto-Merge an, wenn das
Update Patch oder Minor ist **und** zu `python-dev-tools`, `npm-dev-tools` oder
`github-actions` gehört (bzw. bei Einzel-PRs eine npm-devDependency oder eine
Action ist). Gemergt wird erst nach grünem `code-quality-gate` und `ci-ok`.
Laufzeitabhängigkeiten und Major-Updates bleiben offen und brauchen eine
Prüfung durch einen Menschen.

Einschränkung: Weil die Auto-Merge-Anmeldung mit dem `GITHUB_TOKEN` erfolgt,
löst der Merge-Commit auf main keine Workflows aus (kein `update-pr-branches`,
keine main-CI). Die nächtliche Vollprüfung deckt das ab.

### Rotes „Runner-Bündel … aktuell“ bei Dependabot

`runner-elements.js` liegt gebaut im Python-Paket `auditcore_runner`, und
`js-packages` vergleicht es Byte für Byte mit einem frischen Bau. Neue Versionen
von Vite, Rolldown oder Vue erzeugen anderen Code, ohne dass sich eine Quelle
ändert. Dependabot aktualisiert nur Manifest und Lockfile, und `autofix` läuft
bei Dependabot-PRs bewusst nicht. Das Bündel deshalb von Hand erneuern:

```bash
gh pr checkout <nummer>
npm ci --ignore-scripts
npm run runner:bundle
git add packages/auditcore_runner/src/auditcore_runner/data/web/runner-elements.js
git commit -m 'build(runner): Bündel mit neuer Werkzeugversion erneuert'
git push
```

Vorher das Lockfile durchsehen: Nach dem eigenen Push gilt der Lauf nicht mehr
als Dependabot-Lauf und kann auf den eigenen Runnern starten. Dependabot
aktualisiert den PR danach nicht mehr selbst; ein `@dependabot recreate`
verwirft den Commit.

## Nächtliche Vollprüfung

`nightly.yml` läuft täglich um 01:17 UTC auf main und manuell
(`gh workflow run nightly.yml --repo janpow77/auditcore`):

- `quality.yml` (volle Python-Matrix 3.11–3.13, Plattform-Lebenszyklus mit APT),
- `domain-packages.yml` (alle Fachpakete, pip und APT, optionale Renderer),
- JS-Gesamtlauf (Node 20/22: Lizenzprüfung, Lint, Typecheck, Tests, Build),
- Installation aller Pakete aus dem Paketindex
  `https://janpow77.github.io/auditcore/simple/` (nur `--index-url`), `pip check`
  und Import je Paket unter Python 3.11–3.13.

Schlägt ein Teil fehl, legt der Job `report` das Issue **„Nightly rot“** (Label
`nightly`) an oder kommentiert das offene. Ist die nächste Nacht grün, wird das
Issue mit Link auf den Lauf geschlossen.

## Was weiterhin Menschen oder Claude braucht

- Inhaltliche Fehler: rote Tests, mypy-Fehler, Lint-Regeln ohne sichere
  Autokorrektur, Komplexität und Modulgröße (Refaktorierung).
- Baseline-Anhebungen mit `ausnahme_begruendung`, neue Pakete in der Baseline,
  Werkzeugwechsel (neue ruff- oder mypy-Version in der Baseline).
- PRs mit Label „konflikt“: Konflikt lokal mit `git merge origin/main` lösen.
- Dependabot: Laufzeitabhängigkeiten, Major-Updates, rot gewordene Update-PRs.
- Issue „Nightly rot“: Ursache finden und beheben.
- Releases, Veröffentlichung auf PyPI und im Paketindex, Deploys.
- Fork-PRs: Freigabe der Workflow-Läufe und Review.

## Abschalten

Einzelne Workflows abschalten, ohne Code zu ändern:

```bash
gh workflow disable autofix.yml --repo janpow77/auditcore
gh workflow disable update-pr-branches.yml --repo janpow77/auditcore
gh workflow disable dependabot-automerge.yml --repo janpow77/auditcore
gh workflow disable nightly.yml --repo janpow77/auditcore
gh workflow enable <datei> --repo janpow77/auditcore   # wieder an
```

`code-quality-gate.yml` nicht abschalten, solange `code-quality-gate` und `ci-ok`
Required Checks sind: Beide entstehen in diesem Workflow. Sonst wartet jeder PR
für immer. Vorher die Branch-Protection zurücksetzen:

```bash
gh api -X PATCH repos/janpow77/auditcore/branches/main/protection/required_status_checks \
  -F strict=false -f 'contexts[]=code-quality-gate'
```

Weitere Schalter:

- Auto-Merge im Repository: `gh api -X PATCH repos/janpow77/auditcore -F allow_auto_merge=false`.
- Dependabot-Versions-Updates: `.github/dependabot.yml` entfernen oder
  `open-pull-requests-limit: 0` setzen.
- Autofix-Pushes und Branch-Aktualisierung stoppen, Prüfungen behalten:
  `gh secret delete AUTOMATION_DEPLOY_KEY --repo janpow77/auditcore` und den
  Schlüssel unter `repos/janpow77/auditcore/keys` löschen. Die Workflows liefern
  dann nur noch Patch-Artefakte bzw. Konflikt-Labels.
