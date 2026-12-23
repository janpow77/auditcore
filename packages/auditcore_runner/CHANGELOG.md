# Changelog – auditcore_runner

## 0.1.31 – 2026-12-23

- Neue Profileinstellung `npm_cache_volume` je Klasse (Standard aus): Alle Plätze teilen sich den npm-Paketvorrat `~/.npm/_cacache`, statt ihn je Platz zu wiederholen. `_npx` und `_prebuilds` bleiben je Platz. Bedingungen in `docs/sicherheit.md`.

## 0.1.30 – 2026-12-22 – Release v0.22.0

Veröffentlicht werden mit dieser Version auch die Änderungen aus 0.1.19 bis 0.1.29, die nicht einzeln erschienen sind.

Umstieg von 0.1.18: Laufende Plätze einmalig von Hand neu starten und GPU-Aufträge vorher auslaufen lassen, denn Schleifen bis 0.1.27 werten ein kurz fehlendes Programm als Räumung der Karte (Ablauf in `docs/webhook.md`, „Neue Fassung auf laufende Plätze bringen“). Im Status-JSON können `registriert`, `belegt` und `unbekannte_runner` `null` sein, ohne `--schreiben` auch die Warteschlange; neu sind `abgleich`, `verwaiste_runner` und `verwaiste_geloescht`.

- Die gebündelte Oberfläche (`data/web/runner-elements.js`) enthält die Stile von `@auditcore/ui-core` 0.8.0 (Standardbewegungen, #399).
- Ein gescheiterter Umzug zählt nicht mehr als bearbeiteter Auftrag. Bisher galt der einzige Auftrag eines Repositories ohne `workflow_job`-Meldungen danach bis zum nächsten Abgleich als erledigt.
- Der Vermerk, dass ein freier Runner keinen der wartenden Aufträge bekam, gilt höchstens 30 Minuten und nicht, wenn er nach einem Uhrsprung in der Zukunft liegt. Auch Platzdateien freier Runner aus der Zukunft gelten nicht mehr. Ein stehender Abgleich blendet damit kein Repository mehr dauerhaft aus.
- Die Testnamen von `test_orphan_cleanup.py` hängen nicht mehr von Uhrzeit und Rechnernamen ab; `pytest-xdist` brach deshalb die Sammlung ab.

## 0.1.29 – 2026-12-22 – nicht einzeln veröffentlicht

- Kein Repository geht mehr leer aus, wenn anderswo ein alter Auftrag liegen bleibt. Bisher ging jeder frei werdende Platz an das Repository des ältesten Auftrags; welchen Auftrag der Runner erhält, entscheidet aber GitHub, oft einen jüngeren. Dasselbe Repository gewann deshalb immer wieder. Jetzt geht jede zweite Zuteilung an das Repository mit überfälligen Aufträgen, das am längsten nicht bedient wurde, die übrigen richten sich nach der Länge der Warteschlangen. Bei `n` solchen Repositories kommt jedes nach höchstens `2 n` Zuteilungen eines Rechners dran.
- Der Verlauf der Zuteilungen steht je Rechner in `routing/<routing-schlüssel>.verteilung` und wird unter der Vergabesperre geschrieben. Mehrere Rechner brauchen keine Absprache.
- Aufträge aus Repositories, die keine `workflow_job`-Meldungen schicken, kennt der Rechner nur aus dem Abgleich; ihr Ende blieb bis zum nächsten unbemerkt. Jede Zuteilung seit dem Abgleich zählt jetzt als ein bearbeiteter Auftrag, die ältesten zuerst. Bekommt ein freier Runner drei Minuten lang keinen der wartenden Aufträge, zählen sie bis zum nächsten Abgleich nicht mehr, und der Platz zieht um.
- Eine neue Registrierung hält sich an das Ziel des eben entschiedenen Umzugs, auch wenn er länger als 25 Sekunden dauert. Nach einem Auftrag wird das Ziel immer neu gewählt.

## 0.1.28 – 2026-12-22 – nicht einzeln veröffentlicht

- Jeder laufende Platz fragte bisher alle 20 Sekunden GitHub, ob sein Runner belegt ist (bis 180 Anfragen je Stunde). Das zeigt jetzt der Container selbst: Während eines Auftrags läuft dort `Runner.Worker`. Ein belegter Platz stellt keine Anfrage mehr, ein freier vier je Stunde, um eine verschwundene Registrierung zu bemerken.
- Vor jedem Umzug und jeder Abmeldung wird GitHub weiterhin gefragt, weil zwischen Zuteilung und Start von `Runner.Worker` Zeit vergeht. Gestoppt wird erst, wenn die Registrierung gelöscht ist und im Container auch 5 Sekunden später kein Auftrag läuft. Antwortet `docker top` nicht (Frist 10 Sekunden), entscheidet GitHub über „belegt“, und der Container bleibt stehen. Zeigt Docker nach dem Löschen fünf Minuten lang weder Listener noch Worker, wird der Container beendet.
- Antwortet GitHub nicht oder scheitert das Löschen, fragt der Platz in wachsendem Abstand (20 Sekunden bis 5 Minuten).
- Der Nutzer-Vorrang räumt eine GPU weiterhin auch mitten im Auftrag, aber nur noch beim Exit-Code 10 von `gpu pruefen` (bisher 1). Jeder andere Fehler, etwa ein während der Installation fehlendes Programm, wird protokolliert und lässt den Auftrag weiterlaufen.
- Ist die Registrierung eines freien Runners bei GitHub verschwunden (zwei Antworten im Abstand von mindestens 20 Sekunden), wird sein Container beendet und der Platz meldet sich neu an. Ein HTTP 404 zählt nur, wenn die Runner-Liste des Repositorys lesbar ist.
- Runner-Container tragen das Label `auditcore-runner.name`. Verwaiste Registrierungen werden am Namen erkannt; bei Containern ohne Label gilt weiter der Vergleich von Platz und ID.
- Neue Profileinstellung `verwaiste_loeschen` (Standard aus): `runner status --schreiben` löscht eigene Registrierungen, die seit mindestens einer Stunde verwaist sind, höchstens fünf je Lauf und erst nach erneuter Prüfung bei Docker und GitHub. Fremde oder nicht eindeutig zuzuordnende Runner werden weiterhin nur gemeldet. Neues Statusfeld `verwaiste_geloescht`; Bedingungen in `docs/sicherheit.md`.
- Ein Supervisor bemerkt eine neu installierte Fassung und beendet sich zwischen zwei Aufträgen; systemd startet ihn neu. Supervisoren bis 0.1.27 können das noch nicht und brauchen einmalig einen Neustart ihrer Unit, siehe `docs/webhook.md`.

## 0.1.27 – 2026-12-22 – nicht einzeln veröffentlicht

- `runner status` fragt nicht mehr bei jedem Lauf die Runner-Liste jedes Repositories ab. `registriert` und `belegt` zählen die Runner-Container dieses Rechners (belegt: im Container läuft `Runner.Worker`) und brauchen keine GitHub-Anfrage; antwortet Docker nicht, sind sie `null`. Fremde und verwaiste Registrierungen sucht der Status reihum, jedes Repository einmal je Stunde. Bei 80 Repositories und einem Lauf alle fünf Minuten sinkt der Bedarf von 960 auf 80 Anfragen je Stunde.
- `unbekannte_runner` ist erst nach einem vollständigen Umlauf eine leere Liste, vorher `null`. Eine neue fremde Registrierung fällt in der Regel binnen gut einer Stunde auf statt beim nächsten Lauf; besteht sie kürzer, kann sie unbemerkt bleiben. Repositories mit Befund werden bei jedem Lauf erneut gelesen (höchstens fünf).
- Neues Statusfeld `verwaiste_runner` und Metrik `auditcore_runner_orphaned_registered`: eigene Registrierungen, die offline sind und zu keinem Container mehr gehören.

## 0.1.26 – 2026-12-22 – nicht einzeln veröffentlicht

- Freie Plätze stehen nicht mehr still, wenn der Abgleich der Warteschlange hängt oder scheitert. Solange Webhook-Zustellungen ankommen, wählt jeder Platz sein Ziel sofort aus dem Webhook-Zustand; der Abgleich läuft in einem eigenen, kurzlebigen Prozess (höchstens 9 Minuten Lesezeit, nach 10,5 Minuten beendet ihn das Betriebssystem und gibt die Abfragesperre frei). Bisher schaltete schon ein verpasster Job den Webhook-Zustand ab: Ein Platz fragte minutenlang alle Repositories ab, die anderen warteten auf ihn. Verpasste Jobs verkürzen jetzt nur den Abstand zum nächsten Abgleich.
- Ein Fehler bei einem Repository beendet den Durchlauf nicht mehr. Es wird einmal wiederholt und gilt danach als nicht gelesen, nie als leer: Seine Jobs bleiben im Webhook-Zustand unverändert, die übrigen Ergebnisse werden übernommen. Der nächste Durchlauf fragt nur noch die fehlenden Repositories ab, nach 2 Minuten oder, wenn er nicht vorankam, nach 5 bis 60 Minuten (jeweils verdoppelt; `Retry-After` geht vor). War GitHub nicht erreichbar, bleibt es bei 5 Minuten. Nach acht Fehlern in Folge oder einer Ablehnung (HTTP 401, 403, 429) endet der Durchlauf.
- Ohne aktuelle Webhook-Zustellungen bekommt ein Platz auch aus einem unvollständigen Durchlauf ein Ziel, wenn darin Jobs seiner Klasse warten. Die Wartezeit nach einem Fehlversuch gilt auch hier, höchstens 5 Minuten, sofern GitHub keine längere verlangt.
- Repositories, die GitHub nicht zeigt (HTTP 404), machen den Durchlauf nicht unvollständig. Der Status nennt sie und den Grund des letzten unvollständigen Durchlaufs im neuen Feld `abgleich`.
- `runner status --schreiben` schreibt zuerst die Status-Datei und gleicht danach ab, wenn es fällig ist (30 s Lesezeit je Lauf, spätestens nach 2 Minuten beendet). `runner status` ohne `--schreiben` fragt die Warteschlange nicht mehr selbst ab; ohne Zwischenstand ist sie `null`.
- Jobs, die der Webhook gemeldet hatte und die inzwischen erledigt oder verworfen sind, zählen nicht mehr als verpasst, wenn GitHub sie noch kurz als wartend zeigt.
- Wurde noch nie vollständig abgeglichen und ist kein Job gemeldet, gilt die Warteschlange als unbekannt statt als leer.

## 0.1.25 – 2026-12-22 – nicht einzeln veröffentlicht

- Neue Profilangabe `netz.mtu` für die Paketgröße im Runner-Netz (Standard 0 = Docker-Standard). Anlass: Auf einem Rechner mit VPN-Tunnel (MTU 1320) schickten die Runner-Container Pakete für 1500 Byte; `git fetch` und das Laden von Actions brachen mit „Connection reset by peer“ ab. Im Vergleich gelangen dort mit 1500 Byte 0 von 8 Downloads, mit 1280 Byte 10 von 10. Die Angabe wirkt beim Anlegen des Netzes; weicht ein vorhandenes ab, weisen `runner install` und „Anwenden“ (`hinweise`) darauf hin. Profile ohne sie behalten Inhalt und Hash.
- Der Abgleich der Warteschlange fragt Jobs, die der Durchlauf nicht mehr als wartend sieht, einzeln bei GitHub nach (höchstens 50 und rund 20 Sekunden je Abgleich, die ältesten zuerst; Ende beim ersten Netz- oder Ratenfehler) und entfernt begonnene oder fertige sofort. Als wartend bestätigte bleiben erhalten. Bisher blieben sie nach einer verlorenen Zustellung bis zum zweiten Durchlauf ohne Treffer stehen und zogen als älteste Jobs freie Runner an, während in anderen Repositories Jobs warteten. Ohne klare Antwort gilt weiter die Zählung der Durchläufe.
- Das Runner-Image enthält die Buildabhängigkeiten für GTK4-/libadwaita-Desktop-Apps: `libgtk-4-dev`, `libadwaita-1-dev`, `libasound2-dev` und `cmake` (`pkg-config` war schon enthalten). Die Pakete stehen in der vorhandenen APT-Systemschicht, es kommt keine Schicht hinzu. Anlass: Der CI-Job `linux-app` in janpow77/bildklang brach mit „fehlend: gtk4 libadwaita-1 alsa cmake“ ab; im Runner gibt es kein `sudo`. Die Systemschicht wächst um rund 160 MB (1,17 auf 1,33 GB, unkomprimiert).

## 0.1.24 – 2026-12-20 – nicht einzeln veröffentlicht

- Für die Zielauswahl bleibt die Warteschlange bei Ressourcenänderungen gültig. Ein laufender Erstabgleich führt nach fünf Sekunden zur erneuten Zielauswahl.

## 0.1.23 – 2026-12-20 – nicht einzeln veröffentlicht

- Für gemeinsame GPU-Dienste akzeptiert das Profil exakte Docker-Containernamen.
- Der Supervisor prüft vor der Registrierung nur das gewählte Ziel. Der Statusdienst erfasst weiter alle Ziele, bei großen Pools in Vierergruppen.

## 0.1.22 – 2026-12-20 – nicht einzeln veröffentlicht

- Der Supervisor begrenzt die automatische Workerzahl von pytest-xdist auf die CPU-Quote des Runner-Containers.

## 0.1.21 – 2026-12-20 – nicht einzeln veröffentlicht

- Während einer laufenden GitHub-Abfrage verwenden freie Slots aktuelle Webhooks oder einen zeitlich begrenzten vollständigen Zwischenstand. Große Pools prüfen höchstens vier Repositories gleichzeitig.

## 0.1.20 – 2026-12-20 – nicht einzeln veröffentlicht

- Optionaler Zugang zum FlowAgent-Paketserver über Unix-Socket für JIT-Repo-Ziele je Runnerklasse.

## 0.1.19 – 2026-12-20 – nicht einzeln veröffentlicht

- Neu zu verteilende Plätze berücksichtigen ab 15 Minuten zuerst den ältesten passenden Job. Bereits passend registrierte Runner bleiben am bisherigen Repository. Der Polling-Cache hält die GitHub-Erstellungszeiten separat vor. Webhooks liefern die Zeiten direkt. Ohne Zeitdaten gilt die bisherige Verteilung nach Warteschlangenlänge. Die Schwelle garantiert keine Startzeit.

## 0.1.18 – 2026-12-09

- Docker-Abbilder lassen sich auf den eigenen Runnern bauen und nach GHCR schieben, ohne den Docker-Socket in die Runner-Container zu geben. Neuer, optionaler Profilblock `buildkit` (`aktiv`, `version`, `cache_gb`, `adresse`, `port`, `label`, `egress_hosts` und weitere; Standard aus): Das Paket betreibt dann einen rootless BuildKit-Dienst (`moby/buildkit:v0.35.1-rootless`, per Digest gepinnt) als systemd-User-Unit `auditcore-runner-buildkit.service` mit fester Adresse im Runner-Netz und dauerhaftem Cache-Volume mit Garbage Collection (Standard 60 GB). Zugang nur per mTLS; `auditcore-runner buildkit zertifikate` erzeugt CA, Server- und Client-Zertifikat und erneuert sie bei Bedarf (Zeitgeber wöchentlich, Neustart des Dienstes nur bei neuem Server-Zertifikat). Klassen mit dem Label `docker-build` bekommen die Client-Zertifikate read-only eingehängt sowie `AUDITCORE_BUILDKIT_ENDPOINT` und `AUDITCORE_BUILDKIT_CERTS`. Die Netzsperre lässt Runner auf den Dienst-Port zu und gibt dem Dienst bei Egress „allowlist“ eine eigene Zielliste (Registries, PyPI, npm, Debian, Rust, GitHub). Workflow-Muster mit `docker/setup-buildx-action` (Treiber `remote`), `docker/login-action` und `docker/build-push-action`: `docs/buildkit.md`. Das Schema bleibt `auditcore-runner/profil/3`; Profile ohne Block lesen sich unverändert; das Paket schreibt den Block nur, wenn er vom Standard abweicht, Inhalt und `profil_hash` bisheriger Profile bleiben gleich.
- Härtung des BuildKit-Dienstes: buildkitd läuft unter eigener UID (`buildkit.uid`, Standard 61000) mit eigenem Subuid-Bereich (`buildkit.subuid`, Standard 400000) statt UID 1000 und mit eigenem seccomp-Profil (Docker-Standard plus die Namensraum-, Mount- und Keyring-Aufrufe für rootless BuildKit) statt `seccomp=unconfined`. Die erzeugte `buildkitd.toml` schaltet den Build-Verlauf ab (`maxEntries = 0`), damit Repositories keine fremden Build-Datensätze abrufen, und leitet DNS der Build-Schritte über den Docker-Resolver (`127.0.0.11`); ohne das schrieb buildkitd `8.8.8.8` in die Schritte, was bei Egress „allowlist“ an der Netzsperre scheiterte. Neue Runner-Netze bekommen mit aktivem Dienst `--ip-range` auf die untere Hälfte des Subnetzes, die Dienstadresse muss außerhalb liegen; für vorhandene Netze gibt `runner install` einen Hinweis. Blattzertifikate gelten 30 Tage und werden unter 14 Tagen Rest erneuert, unter Dateisperre und mit eindeutigen Zwischennamen; SAN-Einträge werden exakt verglichen. `buildkit dienst` und `buildkit zertifikate` prüfen zuerst das Profil und melden Fehler ohne Traceback. Ein eigenes Abbild braucht einen Digest, Versionen ohne Digest im Paket ebenfalls ein eigenes Abbild mit Digest; der Dienstname muss ein Hostname-Label sein. Schlüssel, Zertifikat und CA werden als Paar über einen Symlink `aktuell` gemeinsam getauscht. `runner install` lädt das BuildKit-Abbild vorab und meldet Überschneidungen von UID, GID und Subuid-Bereich mit Nutzern und Gruppen des Hosts. Das seccomp-Profil erlaubt `add_key` und `request_key` nicht (nicht nötig).

## 0.1.17 – 2026-12-09

- Webhook-Empfänger für den Repo-Pool: `auditcore-runner webhook lauschen` (Unit `auditcore-runner-webhook.service`, Standard `127.0.0.1:8471/github/webhook`) nimmt `workflow_job`-Ereignisse der GitHub App an, prüft `X-Hub-Signature-256` mit dem Secret aus `~/.config/auditcore-runner/webhook-secret` (0600, nie im Profil) und verwirft wiederholte `X-GitHub-Delivery` und dieselbe Job-Aktion unter neuer ID. Grenzen: 256 KiB je Zustellung, 20 s Gesamtfrist je Verbindung, 32 gleichzeitige Verbindungen, Unit mit `LimitNOFILE`/`MemoryMax`/`TasksMax`; empfohlen ist `127.0.0.1` hinter dem Tunnel. Gezählt werden nur Jobs beobachteter Repositories, deren Labels eine Profilklasse erfüllen, einzeln nach Job-ID: `queued` nimmt auf, `in_progress`/`completed` entfernen, verspätete oder über 24 Stunden alte `queued`-Meldungen zählen nicht. Bisher bemerkte der Pool neue Jobs erst nach Ablauf des Abfrage-Zwischenspeichers (bei 57 Repositories knapp 10 Minuten; am 09.12.2026 warteten Jobs in audit_designer so lange, während freie Runner in ruhigen Repositories hingen).
- `ziel` und `runner status` lesen diesen Zustand, solange in den letzten 30 Minuten (`frisch_s`) eine Zustellung ankam. `ziel` braucht dann weder GitHub-Aufruf noch Token (das Token wird erst bei Bedarf geholt). Der Abfrage-Durchlauf läuft nur noch alle 15 Minuten (`abgleich_s`) als Abgleich: Er ergänzt fehlende Jobs und zählt die Korrekturen. Per Webhook gemeldete Jobs, die er nicht sieht, bleiben, wenn sie ab 120 Sekunden vor dem Durchlauf eingegangen sind (`empfangen_unix`, die REST-API zeigt neue Jobs verzögert); ältere fallen erst nach zwei Durchläufen ohne Treffer weg. Findet er Jobs, die der Webhook hätte melden müssen, gilt bis zum nächsten lückenlosen Abgleich wieder der kurze Abfragetakt. Scheitert er, gilt der Webhook-Zustand weiter, der nächste Versuch folgt nach 5 Minuten. Ohne Zustellungen bleibt alles wie bisher.
- Der Supervisor einer freien Registrierung prüft alle 2 Sekunden die Auslöser-Datei des Empfängers (`AUDITCORE_RUNNER_TRIGGER`) und hängt bei einem neuen Job sofort um, statt bis zu 20 Sekunden zu warten.
- Instanzen `<klasse>-<n>` verteilen sich auf die wartenden Jobs: Instanz *n* nimmt den *n*-ten Job der nach Warteschlangenlänge geordneten Liste, überzählige reihum. Warten Jobs in mehreren Repositories, wechseln die freien Runner nicht mehr geschlossen zum längsten Stau. Freie Registrierungen melden ihren Platz (25 s gültig, beim Belegen oder gescheiterten Wechsel per `ziel … --belegt` sofort abgemeldet); wo Jobs warten, bleiben so viele freie Registrierungen, wie dort Jobs warten; nur überzählige ziehen um (kein Tausch zweier Instanzen). Wartet kein Job, bleibt eine freie Registrierung, wo sie ist (`ziel … --aktuell <basis>`, vom Supervisor übergeben), statt auf ihre Streuposition zurückzuwandern. Belegte Runner fragen nicht mehr nach dem Ziel.
- `auditcore-runner webhook einrichten --url … [--anwenden]` (ohne `--anwenden` nur Plan) legt Secret und `webhook.json` an und setzt URL und Secret des App-Webhooks per App-JWT (`PATCH /app/hook/config`); wiederholbar, `--neues-secret` rotiert; ein neues Secret wird erst nach erfolgreichem PATCH gespeichert. Das Abonnieren von `workflow_job` und das Einschalten des Webhooks bietet GitHub nicht per REST an; `einrichten` und `webhook pruefen --github` nennen die Schritte in den App-Einstellungen. `runner install` schreibt die Empfänger-Unit, sobald das Secret existiert. Status-Feld `webhook`, Beschreibung in `docs/webhook.md`.
- Aufteilung ohne Verhaltensänderung: Zielauswahl, Warteschlangen-Zwischenspeicher und Platzierung stehen in `routing` (bisher `github`: `registration_base`, `cached_registration_base`, `cached_queued_by_repo`), Webhook-Zustand und Abgleich in `webhook_state` (über `webhook` weiter erreichbar).

## 0.1.16 – 2026-12-02

- Der Supervisor erneuert das GitHub-Token, solange ein Runner auf einen Job wartet: nach 30 Minuten (`AUDITCORE_RUNNER_TOKEN_MAX_AGE`) und sofort nach drei gescheiterten Statusabfragen in Folge, außerdem vor dem Abmelden. Bisher galt das Token vom Start der Registrierung. Mit einer GitHub App läuft es nach einer Stunde ab; danach scheiterte jede `busy`-Abfrage, und eine freie Registrierung blieb dauerhaft beim falschen Repository, weder Umzug zum nachgefragten Repository noch Abmeldung bei sinkendem Soll griffen (Stillstand am 02.12.2026: eine von zwei Instanzen zwei Stunden lang für ein Repository ohne Jobs registriert). Auch vor der Registrierung wird ein zu altes Token erneuert, damit eine lange ruhende Instanz nicht an `generate-jitconfig` scheitert. Scheitert die Erneuerung, bleibt das bisherige Token gesetzt; die erste Zeile der Fehlermeldung steht im Log. Ungültige Werte für `AUDITCORE_RUNNER_TOKEN_MAX_AGE` (nicht ganzzahlig, unter 60 s oder ab 3600 s) fallen mit Hinweis auf 1800 s zurück.

## 0.1.15 – 2026-12-02

- Das Linux-Image enthält eine Datenbank für CI-Jobs, die bisher einen Docker-Dienstcontainer und damit einen gehosteten Runner brauchten: PostgreSQL 16.15 mit TimescaleDB 2.30.1, PostGIS 3.6.4 und pgvector 0.8.7, dazu Redis, poppler-utils, tesseract-ocr mit deutschen Sprachdaten und ghostscript (als einzige AGPL-Ausnahme, eigene Schicht). `auditcore-pg start` legt im Job einen Wegwerf-Cluster unter `$RUNNER_TEMP/pg` an (nur 127.0.0.1, ohne sudo); Optionen für Port, Nutzer, Passwort (Pflicht oder ausdrücklich `--ohne-passwort`), Datenbank, Locale und Redis. GEOS, PROJ, libpq und postgresql-common sind mitgepinnt; die Paketquellen werden nach der Installation entfernt. Die APT-Schlüssel von PGDG und Timescale liegen im Paket und werden beim Bau gegen ihren Fingerabdruck geprüft.

## 0.1.14 – 2026-12-02

- Die Warteschlangenabfrage braucht für ruhige Repositories zwei statt drei GitHub-Anfragen: Reicht die ungefilterte Run-Liste über alle Läufe oder über sieben Tage zurück, entfällt die Liste `status=in_progress`. `status=queued` bleibt immer, damit neu angestoßene alte Läufe (Re-run) gefunden werden; alle 30 Minuten läuft die volle Abfrage. Das gilt für den zwischengespeicherten Weg (`runner status`, Zuteilung der JIT-Slots); `queued_by_class` im Autoscaler fragt weiter voll ab. GitHub rechnet auch Antworten 304 (ETag unverändert) auf das Kontingent an (gemessen 02.12.2026), ein ETag-Zwischenspeicher hätte deshalb nichts gespart.

## 0.1.13 – 2026-11-29

- Die gebündelte Oberfläche (`data/web/runner-elements.js`) enthält die Stile von `@auditcore/ui-core` 0.7.0 (gesperrtes Häkchen „Bereinigen“ in „PDF schwärzen“).

## 0.1.12 – 2026-11-26

- Die gebündelte Oberfläche (`data/web/runner-elements.js`) enthält die Stile von `@auditcore/ui-core` 0.6.0 (Prüfpunkt-Baum des Datenschutz-Assistenten, bereitgestellte Datei in „PDF schwärzen“).
- Laufende und wartende PR-Läufe aus der jüngsten ungefilterten Run-Liste ergänzen die GitHub-Statusabfrage.

## 0.1.11 – 2026-11-25

- CUDA-Prozesse eines laufenden GPU-Runners werden anhand der Host-PID dem Container zugeordnet.
- Die gebündelte Oberfläche (`data/web/runner-elements.js`) enthält die Stile von `@auditcore/ui-core` 0.5.0 (zusätzlich „PDF schwärzen“).

## 0.1.10 – 2026-11-25

- Überwachung der Runner beginnt auch dann, wenn Docker den Container beim ersten Abruf noch anlegt.

## 0.1.9 – 2026-11-25

- Das Linux-Image enthält FFmpeg und FFprobe für Medienprüfungen im lokalen Pool.

## 0.1.8 – 2026-11-25

- Bei externem Sollwert meldet der JIT-Status die wartenden Jobs pro Klasse aus demselben Cache wie die Repo-Auswahl an FlowAgent.

## 0.1.7 – 2026-11-25

- Repo-Routing erfasst wartende Jobs in laufenden Workflows. Alle Runnerklassen teilen sich einen nach Repoanzahl bemessenen Queue-Cache.

## 0.1.6 – 2026-11-25

- Das JIT-Registrierungsziel bleibt für die Überwachung und Abmeldung eines Runner-Slots erhalten. Freie Runner können dadurch das Repository wechseln und FlowAgent-Sollwerte umsetzen.

## 0.1.5 – 2026-11-16

- Runner-Image enthält die Tauri-v2-Buildabhängigkeiten und `en_US.UTF-8`;
  dadurch laufen der Desktop-Build und Bash-Integrationstests ohne
  Paketinstallation mit `sudo` im ephemeren Jobcontainer.
- Installiert Rust 1.98.1 mit `clippy` und `rustfmt` aus einem Digest-gepinnten
  Image und speichert Cargo-Abhängigkeiten in einem NVMe-Volume je Runner-Instanz.
- Exitcode 127 in einem Shell-Befehl (`sh`, `bash`, `dash`, auch `/bin/sh`,
  `bash -lc`, `sh -euc`) meldet „Programm im Befehl nicht gefunden
  (Exitcode 127)“, statt die Shell als fehlend zu melden, mit der
  aussagekräftigsten Zeile: einer mit „not found“, „no such file“ oder „nicht
  gefunden“, sonst der letzten; Docker-Zeilen „Run '…“ werden übersprungen,
  ohne stderr gilt stdout (#330).
- Runner-Image: Playwright lädt Chromium und FFmpeg beim Bau über einen
  lokalen Proxy (`werkzeuge/playwright_download_proxy.py`), der nur die
  Playwright-Pfade auf die offiziellen Downloadquellen umschreibt; der Bau
  wartet, bis der Proxy erreichbar ist (#335).

## 0.1.4 – 2026-11-16

- Supervisor-CLI-Aufruf auf Hosts ohne `~/.local/bin` im systemd-PATH korrigiert;
  installiertes Console-Script wird relativ zum aktiven Python-Interpreter gesucht.
- Regressionstests für explizite und nicht verfügbare Console-Script-Pfade ergänzt.

## 0.1.3 – 2026-11-16

- Repo-Runner-Pools können mehrere persönliche Repositories bedienen. JIT-Slots
  wählen anhand passender wartender Jobs ein Ziel, freie Slots verteilen sich
  stabil und wechseln bei Bedarf ohne laufende Jobs abzubrechen.
- Runner-Status und Warteschlangen werden über alle Repo-Ziele zusammengeführt;
  das Scale-Set-Backend weist Mehrrepo-Profile zurück.

## 0.1.2 – 2026-11-04

- `befunde`: Der Pfad des letzten Laufs wird beidseitig mit `resolve()`
  verglichen; ein Lauf über einen Symlink oder relativen Pfad wird nicht mehr
  als fremdes Repository abgewiesen.

## 0.1.1 – 2026-10-11

- Nichts geprüft ist rot: Ein JUnit-Bericht ohne ausgeführten Testfall (fehlt,
  leer oder alles übersprungen) ergibt Status und Befund `nichts_geprueft` mit
  der Skip-Meldung statt „ok“; die Baseline blendet ihn nicht aus. Das
  Ergebnisdokument trägt `gesamt` (`gruen`/`rot`) und `probleme`; `lokal` und
  `befunde` enden bei Rot (auch bei `fehlt`, `fehler`, `zeitlimit`, `unlesbar`)
  mit Exitcode 1. Neuer Profilschalter `leer_erlaubt` (Standard aus), neue Route
  `GET /api/ergebnis`. Alte Berichtsdateien werden vor jedem Lauf gelöscht,
  überschriebene `befehl` nicht mehr zwischengespeichert, unlesbares JUnit-XML
  ergibt `unlesbar` statt eines Tracebacks.
- Prüfprofile dürfen Werkzeuge ohne Katalogeintrag mit eigenem `befehl` deklarieren
  (etwa `compose` mit `docker compose config --quiet`): Exitcode als Befund, mit
  `{ausgabe}` JUnit-Bericht, ohne Cache. Unbekannte Werkzeuge ohne `befehl` melden
  Status `unbekannt` und Exitcode 2 statt eines Tracebacks oder stillen Auslassens.
- Oberfläche: Klassen hinzufügen/umbenennen, Art je Klasse, Anmeldeart im Status (Bündel neu gebaut).
- Oberfläche enthalten: `auditcore-runner ui` liefert die Runner-Konsole aus `@auditcore/ui` (Gruppe `runner`) als `data/web/runner-elements.js` aus; Paketseite ohne Platzhaltertext.
- Vollständiger Werkzeugkatalog im Runner-Image, fest gepinnt (Binärdateien mit
  SHA-256, Python und Node mit Lockfile, Dependabot pip/npm): pyrefly, Opengrep,
  osv-scanner v2, syft, grype, trivy (nur per Prüfsumme), vulture, deptry,
  import-linter, codespell, typos, mutmut, diff-cover, pytest-testmon/-split,
  jscpd, ast-grep, libcst, tsc, prettier, stylelint, vitest, knip, size-limit,
  Playwright mit Chromium und festen Schriften, axe, Lighthouse CI,
  markdownlint, lychee, betterleaks, reviewdog, prek.
- Parser je Werkzeug auf das einheitliche Befundmodell, getestet mit echten
  Ausgaben; Pfade relativ zum Repository; Netz nur für Werkzeuge, die es brauchen.
- Kette Autofix → Codemods (ast-grep, libcst, `[codemods]`) → Befunde;
  Aufgabenpaket mit Fix-Hinweisen je Werkzeug, geprüfter Kennung und
  Größengrenze.
- Prüfprofile mit neutraler Standardauswahl, Schema für `.auditcore-runner.toml`.
- Copyleft-Programme (Opengrep, codespell, axe-core, lightningcss) nur als
  separate Programme mit Lizenztext und Quellverweis unter `data/LICENSES/`.

## 0.1.0 – Erste Fassung

- Versioniertes Runner-Profil (Schema 2, Migration aus Version 1) mit gemeinsamer
  Validierung für CLI und Oberfläche; neutrale Vorlagen `workstation-2gpu`,
  `server-cpu`; `profil erkennen|pruefen|anwenden|schema`, Konflikterkennung über
  `--erwartete-version`.
- Runner-Verwaltung: systemd-User-Units je Klasse, Supervisor mit JIT-Registrierung
  je Job (Backend `jit` hinter `RunnerBackend`), eigenes Docker-Netz mit
  root-Skript zur Netzsperre, Runner-Image mit gepinnten Werkzeugen,
  `image pruefen|aktualisieren` (Mindestversion, 30-Tage-Frist), vollständiges
  `uninstall`.
- Dynamik: Soll-Quellen `statisch`, `lokal` (Autoskalierer) und `datei` (externer
  Regler, JSON-Schema); reine Regeln in `regeln` mit Hysterese, Speichernot über
  Einlagerungsrate, Thermik-Quelle mit Feldzuordnung, Vorrang interaktiver
  Nutzung, Prioritäten; GPU-Karte je Job nach freiem VRAM, sofortiges Räumen bei
  Nutzer-Vorrang.
- Status-JSON, Prometheus-Metriken, Warnung bei unbekannten registrierten
  Runnern; lokale JSON-API (`ui`).
- Prüfbank: Werkzeugkatalog (ruff, mypy, pytest, gitleaks, eslint, zizmor,
  actionlint, codegate), einheitliche Befunde mit SARIF, Fingerabdruck und
  Baseline, Cache je Werkzeug nach Git-Inhalt, Prüfprofile mit
  `.auditcore-runner.toml`, Aufgabenpaket für headless-Agentenläufe,
  `workflows pruefen`, `messen`, prek-Hook.
- Backend `scaleset`: Python-Umsetzung des Protokolls von `actions/scaleset`
  (API-Version `6.0-preview`), Listener je Klasse mit Long-Poll und
  `DeleteMessage`, Soll = min(Kapazität, Minimum + zugewiesene Jobs),
  Nachfrage-Datei `nachfrage.json`; `scaleset lauschen|jit|entfernen|anzeigen|loeschen`.
- Warteschlange je Klasse im Status-JSON; der lokale Regler nutzt sie statt
  der REST-API, wenn der Listener läuft.
- GPU-Zugriff per CDI (`gpu_zugriff`), Reservierung der Karte beim Wählen.
- Egress-Allowlist im Runner-Netz (`netz.egress`), als erzeugtes root-Skript
  mit ipset und Zeitgeber.
- Überwachung unbekannter Runner: alle Seiten, Details mit passender Klasse,
  einmalige Warnung je neuer Registrierung, `runner status --streng`.
- Wiederverwendbarer Entscheidungs-Job (`workflow_call`) als Vorlage:
  `workflows vorlage runner-wahl`.
- `AUDITCORE_RUNNER_PROFILE` wird von allen Befehlen beachtet.
- Frei benennbare Klassen (RUN-011): Feld `klassen.<k>.art` (`cpu`/`gpu`)
  bestimmt das GPU-Verhalten; Profil-Schema 3 mit Migration aus Version 2;
  Soll-Datei und Schemas akzeptieren jeden gültigen Klassennamen.
- Anmeldung nach RUN-022: `profil erkennen` schlägt eine konfigurierte GitHub
  App vor, sonst ein Token, `gh` nur als Rückfall (`auth_begruendung`);
  Status-Feld `auth_art`.
- Zeitgeber `auditcore-runner-image.timer`: Runner-Image täglich prüfen und bei
  Bedarf neu bauen.
