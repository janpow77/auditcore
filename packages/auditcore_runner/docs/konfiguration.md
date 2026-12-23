# Konfigurationsreferenz

Das Profil liegt unter `~/.config/auditcore-runner/profil.json` (JSON). Maßgeblich
ist das Schema aus `auditcore-runner profil schema`; ältere Fassungen werden beim
Lesen migriert (`schema: auditcore-runner/profil/<version>`, derzeit 3; Version 3 hat frei
benennbare Klassen mit `art`, die Migration leitet `art` aus dem alten Namen,
`vram_mb` und den zugeordneten Karten ab).
Änderungen immer über `auditcore-runner profil anwenden` oder die Oberfläche –
beide validieren gleich, erhöhen `version` und schreiben `aenderung`.

Bei `art: repo` kann `repos_beobachten` weitere Repositories desselben Eigentümers
enthalten. JIT-Slots wählen anhand der passenden wartenden Jobs ein Ziel; freie
Slots verteilen sich bei leerer Warteschlange stabil auf die Ziele und wechseln
bei neuer Nachfrage, sofern sie gerade keinen Job ausführen. Dafür müssen die
gewählte GitHub-App oder der Token auf jedes Zielrepo zugreifen können. Das
Scale-Set-Backend unterstützt diese Mehrfachregistrierung nicht.

Neue Jobs erkennt der Pool ohne weitere Einstellung durch Abfrage aller
Repositories (Ergebnis `max(15, 10 × Anzahl)` Sekunden zwischengespeichert).
Sofort und mit weniger API-Aufrufen geht es mit dem optionalen
Webhook-Empfänger. Seine Einstellungen stehen außerhalb des Profils in
`~/.config/auditcore-runner/webhook.json` (`adresse`, `port`, `pfad`,
`abgleich_s`, `frisch_s`), das Secret in `webhook-secret`, siehe
[webhook.md](webhook.md).

| Bereich | Feld | Bedeutung | Standard |
|---|---|---|---|
| Kopf | `version`, `aenderung.{zeit,quelle,wer}` | fortlaufende Version, letzte Änderung (`lokal` oder `flow-agent`) | 0 |
| | `sync` | nur Anzeige: `aus` oder `flow-agent` (zentral mitgepflegt) | `aus` |
| | `verwaiste_loeschen` | eigene, seit einer Stunde verwaiste Runner-Registrierungen löschen (`sicherheit.md`) | aus |
| | `rechner` | Name; Präfix der Runner-Namen | Hostname |
| `ziel` | `art`, `name` | `repo` (`<owner>/<repo>`) oder `org` | – |
| | `runner_gruppe`, `repos_beobachten`, `bekannte_runner` | Runner-Gruppe; bei `org` Repos für die Warteschlange, bei `repo` zusätzliche Registrierungsziele im selben Pool; Namenspräfixe anderer eigener Rechner | 1, [], [] |
| `auth` | `art` | `app` (GitHub App, empfohlen), `pat` (fein granulares Token) oder `gh` (gh-Anmeldung, nur Einzelrechner) | Vorschlag: `app`, wenn `github-app.json` im Konfigurationsverzeichnis liegt, sonst `pat`, wenn `github-token` dort liegt, sonst `gh` |
| | `token_datei`, `app_id`, `app_schluessel_datei`, `installation_id` | nur Pfade und IDs, nie Geheimnisse | – |
| | `image`, `backend` | Runner-Image; Backend `jit` (REST-JIT je Job) oder `scaleset` (Runner-Scale-Set, siehe [backends.md](backends.md)) | `auditcore-runner:local`, `jit` |
| | `gpu_zugriff` | `cdi` (`--device nvidia.com/gpu=<UUID>`) oder `gpus` (`--gpus device=<UUID>`, ältere Docker) | `cdi` |
| `scale_set` | `name_praefix`, `runner_gruppe` | nur Backend `scaleset`: Scale-Set je Klasse `<praefix>-<klasse>` (leer = Rechnername); Runner-Gruppe (Repositories: `default`) | `""`, `default` |
| `reserve` | `cpus`, `speicher_gb` | für den Rechner freigehalten; Summe aller Klassen × max muss darunter bleiben | 4, 12 |
| `netz` | `name`, `subnetz`, `bruecke`, `aktiv`, `sperre_pflicht` | eigenes Docker-Netz; Supervisor wartet auf die Netzsperre, wenn Pflicht | `auditcore-ci`, `172.30.250.0/24` |
| | `mtu` | Paketgröße im Runner-Netz: 0 = Docker-Standard (1500), sonst 1280 bis 9000. Läuft der Rechner über ein VPN, höchstens die MTU des Tunnels eintragen (`ip link`), sonst brechen Downloads in den Runnern ab. Wirkt nur beim Anlegen des Netzes; weicht ein vorhandenes ab, melden das `runner install` und „Anwenden“. Umstellung wie unter „Feste Adresse“ in [buildkit.md](buildkit.md): Runner-Units und BuildKit-Dienst stoppen, Netz entfernen, erneut installieren | 0 |
| | `egress` | `aus` (Internet offen, nur private Netze gesperrt) oder `allowlist` (nur die Ziele unten) | `aus` |
| | `egress_hosts`, `egress_github_meta`, `egress_ports` | Hostnamen (GitHub, PyPI, npm, Container-Registrys), Bereiche aus `api.github.com/meta` (`api`, `web`, `git`, `packages`, `actions` …), erlaubte TCP-Ports | siehe `profil schema`, 80/443 |
| `buildkit` | siehe unten | gemeinsamer BuildKit-Dienst für Docker-Builds ([buildkit.md](buildkit.md)) | aus |
| `soll_quelle` | `art`, `datei` | `statisch`, `lokal` oder `datei` (externer Regler) | `statisch`, `~/.config/auditcore-runner/soll.json` |
| `klassen.<k>` | `art`, `aktiv`, `cpus`, `speicher_gb`, `min_instanzen`, `max_instanzen` | Grenzen je Klasse; Name frei (a–z, 0–9, Bindestrich, ≤ 31 Zeichen), Vorlage `cpu`, `cpu-gross`, `gpu-16gb`, `gpu-8gb`; `art` `cpu` oder `gpu` (GPU-Runner bekommen je Job eine Karte) | – |
| | `leise_max`, `vram_mb`, `labels`, `cpu_shares`, `nice`, `io_gewicht`, `uv_cache_volume`, `npm_cache_volume` | Maximum im Leise-Modus (-1 = wie max), VRAM-Bedarf je GPU-Runner, Runner-Labels, Priorität | – |
| `gpus[]` | `index`, `uuid`, `name`, `vram_mb`, `erlaubt`, `klasse` | erlaubte Karten; welche genutzt wird, entscheidet sich je Job | erkannt |
| `prioritaeten[]` | `klasse`, `rang`, `verdraengbar`, `min` | Rangfolge (1 = höchste) von Klassen und Prüfprofilen; bei knapper Kapazität werden verdrängbare Klassen mit hohem Rang zuerst bis `min` gesenkt | [] |

## Prüfung der Registrierungsziele

Vor jeder Registrierung prüft der Supervisor das ausgewählte Ziel gegen das
aktuelle Rechnerprofil und fragt seine Erreichbarkeit mit dem GitHub-Token ab.
Scheitert die Prüfung, startet für dieses Ziel kein Runner. Die eigentliche
Registrierung erfordert weiterhin die Berechtigungen des gewählten Backends.
Der Statusdienst prüft alle Ziele und liest sämtliche Seiten der Runnerlisten.
Ab acht Zielen laufen höchstens vier Abfragen gleichzeitig.

## Parallelität der Tests

Der Supervisor setzt `PYTEST_XDIST_AUTO_NUM_WORKERS` nur im Runner-Container.
Bei `pytest -n auto` richtet sich die Workerzahl nach der abgerundeten
CPU-Quote von Docker und beträgt mindestens eins. Eine explizite Workerzahl
im Testbefehl bleibt wirksam.


### Gemeinsamer npm-Vorrat

Mit `"npm_cache_volume": "auditcore-runner-npm"` teilen sich alle Plätze einer Klasse
den npm-Paketvorrat (`~/.npm/_cacache`); Klassen mit demselben Namen teilen ihn
ebenfalls. Ohne die Angabe hat jeder Platz seinen eigenen. Vor jedem Auftrag stellt der
Supervisor die Rechte des Volumes her. Gelingt das in 30 Sekunden nicht, nutzt der
Auftrag den eigenen Vorrat des Platzes. Dessen bisheriger Inhalt bleibt liegen, bis er
gelöscht wird. Eine Größengrenze gibt es nicht.

Zuerst alle Rechner auf 0.1.31 bringen, dann einschalten: Ältere Fassungen beachten die
Angabe nicht und entfernen sie beim Speichern des Profils. Wer in Workflows den
npm-Cache zusätzlich zu GitHub sichert (`setup-node` mit `cache: npm`), sichert den
gemeinsamen Vorrat mit. Grenzen: [sicherheit.md](sicherheit.md).

## Lokaler pip-Paketserver

Mit `"pip_lan_cache": true` in einer Runnerklasse können JIT-Runner mit
Repo-Ziel den FlowAgent-Paketserver nutzen. Standardmäßig ist der Schalter
aus. Nur das Verzeichnis `~/.local/share/flow-agent/pypi/run/` mit
`proxy.sock` und die Relay-Datei werden schreibgeschützt eingebunden.
Der Socket selbst benötigt Verbindungsrechte für den Container-Benutzer.
FlowAgent muss die Zugriffe auf lesende Paketabrufe beschränken.

Das Relay prüft `GET /health` vor Jobstart. Bei Erfolg setzt es
`PIP_INDEX_URL=http://127.0.0.1:13141/root/pypi/+simple/` und
`PIP_CACHE_DIR=/tmp/pip-cache-<Zufallssuffix>` je Runner-Container. Bei fehlendem Socket
oder fehlgeschlagener Startprüfung bleibt der pip-Standard aktiv und der
Runner protokolliert den Grund. Bei späterem Ausfall greifen die regulären
Wiederholungen von pip. Docker-Builds und explizite Indexoptionen können
abweichen. Das Runner-Image muss wie das mitgelieferte Image Python 3
und `/home/runner/run.sh` bereitstellen.

## BuildKit-Dienst (`buildkit`)

Optional; fehlt der Block (Profile vor 0.1.18), ist der Dienst aus. Das Paket
schreibt ihn nur, wenn er vom Standard abweicht; Profile ohne BuildKit behalten
Inhalt und `profil_hash`. Das Schema bleibt `auditcore-runner/profil/3`; ältere
Paketversionen lesen das Profil weiter (ihr Leser übergeht unbekannte
Schlüssel), die JSON-Schema-Datei älterer Versionen würde den Block aber als
unbekannt ablehnen. Das Schema prüft Typen und Wertebereiche, Bezüge prüft
`profil pruefen`. Aufbau, Workflow-Muster und Sicherheit:
[buildkit.md](buildkit.md).

| Feld | Bedeutung | Standard |
|---|---|---|
| `aktiv` | Dienst betreiben; verlangt ein aktives Runner-Netz und mindestens eine Klasse mit `label` | `false` |
| `version` | BuildKit-Version, Abbild `moby/buildkit:v<version>-rootless` (bekannte Versionen mit Digest gepinnt) | `0.35.1` |
| `image` | eigenes Abbild statt `version`, nur mit Digest (`…@sha256:…`) | `""` |
| `name`, `port` | Container- und DNS-Name im Runner-Netz (Hostname-Label: a–z, 0–9, Bindestrich), TCP-Port (Endpunkt `tcp://<name>:<port>`) | `auditcore-buildkit`, 1234 |
| `adresse` | feste IPv4-Adresse im Runner-Subnetz (nicht Netz, Gateway, Broadcast, nicht in der unteren Hälfte, aus der Docker Runner-Adressen vergibt); leer = letzte Host-Adresse | `""` |
| `cache_gb` | Obergrenze des Build-Caches (GC; 10 % bleiben immer, mindestens 20 GB des Datenträgers frei) | 60 |
| `cpus`, `speicher_gb` | Grenzen des Dienst-Containers (nicht im Budget der Klassen) | 4, 8 |
| `label` | Runner-Label der Klassen mit Zugang; in `klassen.<k>.labels` eintragen | `docker-build` |
| `apparmor` | AppArmor-Profil mit Recht auf User-Namespaces; leer = `unconfined` | `rootlesskit` |
| `uid`, `subuid` | eigene, auf dem Host unbenutzte UID/GID des Dienstes (ab 10000) und Beginn ihrer 65536 untergeordneten Kennungen (ab 100000, ohne die UID); dürfen keine Host-Bereiche überschneiden | 61000, 400000 |
| `egress_hosts` | Ziele des Dienstes bei `netz.egress: allowlist` (eigenes ipset) | Registries, PyPI, npm, Debian, Rust, GitHub |

Ein Label ohne aktiven Dienst gilt als Fehler (Jobs fänden sonst keinen Builder).

## Skalierung (`skalierung`, Soll-Quelle `lokal`)

| Feld | Bedeutung | Standard |
|---|---|---|
| `vorrang_interaktiv` | interaktive Nutzung (Eingaben, gesperrt/entsperrt, GameMode) hat Vorrang | aus |
| `leerlauf_minuten`, `anteil_bei_nutzung` | ab wann „untätig“; Anteil der Instanzen bei Nutzung (mindestens 1) | 10, 0,25 |
| `interaktive_karten`, `interaktive_karten_leerlauf_minuten` | Kartenindizes, die bei Nutzung nicht vergeben werden | [], 15 |
| `ram_frei_min_gb`, `swap_einlagerung_max_s`, `swap_sperre_gb` | Speichernot: wenig freier RAM oder aktives Einlagern (Seiten/s); belegter Swap nur optional (0 = aus) | 4, 256, 0 |
| `last_je_kern_max`, `temperatur_max_c` | Last- und Temperaturgrenze | 0,8, 85 |
| `volllast_von`, `volllast_bis` | Zeitfenster ohne Nutzungsbegrenzung; gleiche Werte = kein Fenster | 0, 0 |
| `freie_reserve`, `haltezeit_s`, `intervall_s` | freie Runner über dem Bedarf; Haltezeit vor dem Absenken; Messintervall | 1, 300, 30 |
| `thermik.{aktiv,url,felder,leise_wert,abstand_c}` | optionale HTTP-JSON-Quelle; `felder.drosselung_aktiv`/`temperatur`/`grenze` sind Pfadlisten (`a.b`, `liste[*].feld`), `felder.modus` ein Pfad | aus |
| `gpu_dienste_teilen` | Prozessnamen-Muster oder `docker:<exakter-name>` für gemeinsam nutzbare Dienste. Nur über die vollständige Container-ID bestätigte Host-PIDs zählen für eine Docker-Freigabe. Unbekannte Prozesse behalten Vorrang. | [] |

Druck-, Thermik- und Nutzer-Vorrang-Grenzen wirken sofort; alle anderen
Absenkungen erst nach der Haltezeit. Mindestzahlen (`min_instanzen`,
`prioritaeten[].min`) gelten nur, solange kein dringender Grund dagegen spricht.
