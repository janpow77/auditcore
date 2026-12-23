# Sicherheitsmodell

Ein self-hosted Runner führt fremden Code aus (PR-Inhalte). Das Paket geht davon
aus, dass jeder Job feindlich sein kann, und begrenzt, was er erreicht.

## Container

- Ephemer: je Job eine Einmal-Registrierung (JIT) und ein frischer Container
  (`docker run --rm`); nach dem Job wird die Registrierung gelöscht.
- `--cap-drop ALL`, `--security-opt no-new-privileges`, `--pids-limit 4096`,
  CPU-, RAM- und CPU-Anteil-Grenzen aus dem Profil. Der Runner-Nutzer im Image
  ist weder in `sudo` noch in `docker`; kein Docker-Socket, keine Host-Verzeichnisse
  (nur benannte Cache-Volumes).
- Die Testdatenbank (`auditcore-pg`) läuft als Runner-Nutzer im selben
  Container und lauscht nur auf 127.0.0.1. Weil jeder Container ein eigenes
  Netz-Namespace hat, sehen andere Jobs sie nicht.
- Die JIT-Konfiguration liegt als Datei auf tmpfs (`$XDG_RUNTIME_DIR`, Verzeichnis
  0700) und wird eingebunden – sie steht nicht in `docker inspect`.

**Ausnahme `npm_cache_volume` (Standard aus):** Eingeschaltet lesen und schreiben alle
Plätze denselben npm-Vorrat; jeder Auftrag kann dort auch private Pakete anderer
Repositories lesen und den Vorrat leeren. Geschützt sind Installationen mit `npm ci`,
soweit der Lockfile-Eintrag eine Prüfsumme (`integrity`) trägt: Ein ausgetauschtes Paket
wird dann verworfen. Nicht geschützt sind Lockfile-Einträge ohne `integrity`,
Installationen ohne Lockfile und `npx`, denn das Paketverzeichnis (Version und
Prüfsumme) liegt ebenfalls im Vorrat. Nur für gleich vertrauenswürdige Repositories
verwenden und Fork-PRs von diesen Runnern ausschließen. pip-, Cargo- und Werkzeugvorräte
enthalten Dateien ohne diese Prüfung und bleiben je Platz, der uv-Vorrat ebenso, solange
`uv_cache_volume` leer ist.

**Ausnahme `pip_lan_cache` (Standard aus):** Eingeschaltet bindet die Option das
Socket-Verzeichnis des Paketservers und die Relay-Datei schreibgeschützt ein. Jeder
Auftrag, auch fremder PR-Code, erreicht den Paketserver dann direkt und an Netzsperre
und Egress-Allowlist vorbei. Der Dienst dahinter darf deshalb nur lesen lassen: Nähme
er Uploads an, könnte ein Auftrag Pakete für spätere Aufträge austauschen.

## Netz

Das eigene Docker-Netz (`netz.name`, eigenes Subnetz und eigene Brücke) wird per
root-Skript gesperrt (`~/.config/auditcore-runner/root/firewall-installieren.sh`,
das Paket führt nichts mit root aus): keine Verbindungen in private Netze
(RFC 1918), CGNAT/Tailscale (100.64.0.0/10), Link-Local und zum Host selbst;
Internet bleibt erlaubt. Ist `sperre_pflicht` gesetzt, registriert der Supervisor
erst, wenn die Sperre aktiv ist.

**Egress-Allowlist** (`netz.egress: allowlist`): zusätzlich sind nur die Ziele
aus `egress_hosts` (per DNS aufgelöst) und die GitHub-Bereiche aus
`api.github.com/meta` auf den Ports `egress_ports` erreichbar; alles andere wird
abgelehnt. Das erzeugte root-Skript füllt ein ipset (`auditcore-ci-egress`),
ein root-Zeitgeber (`auditcore-ci-egress.timer`, alle 30 Minuten) löst neu auf;
eine leere Auflösung ersetzt die alte Liste nicht. Braucht `ipset`, `jq` und
`curl` auf dem Host. Grenzen: CDN-Adressen wechseln (bis zur nächsten
Auflösung kann ein Download scheitern); Ziele, die sich eine Adresse mit
erlaubten Hosts teilen, sind mit erreichbar. DNS läuft über den Docker-Resolver
auf dem Host und ist nicht eingeschränkt.

**BuildKit-Dienst** (optional, `buildkit.aktiv`): Image-Builds laufen in einem
eigenen rootless BuildKit-Container im Runner-Netz statt über den Docker-Socket.
Zugang nur per mTLS mit Client-Zertifikat der paketeigenen CA (Blätter 30 Tage),
das nur Klassen mit dem Label `buildkit.label` read-only erhalten. Der Dienst
läuft unter eigener UID (nicht 1000) mit eigenem seccomp-Profil statt
`unconfined`; das AppArmor-Profil `rootlesskit` ist allerdings selbst
unbeschränkt, und `systempaths=unconfined` bleibt nötig. Die Netzsperre erlaubt
allen Runnern zusätzlich Adresse und Port des Dienstes; mit Egress „allowlist“
hat der Dienst eine eigene Zielliste (ipset `auditcore-ci-buildkit`), DNS der
Build-Schritte läuft über den Docker-Resolver. Alle Label-Jobs teilen Dienst und
Cache: nur für gleich vertrauenswürdige private Repositories, nie für Forks oder
Dependabot. Rechte, Grenzen und Vorgehen bei abgeflossenem Schlüssel:
[buildkit.md](buildkit.md#sicherheit).

## GPUs

GPU-Runner bekommen je Job genau eine Karte per CDI
(`--device nvidia.com/gpu=<UUID>`, einmalig `nvidia-ctk cdi generate`). Die Wahl
(`gpu waehlen --platz <klasse-n>`) reserviert die Karte, bis der Container läuft;
mehrere Runner teilen eine Karte nach VRAM. Nutzt ein Mensch die Karte oder
setzt ein Regler `nutzer_vorrang`/`karten_gesperrt`, wird der Container sofort
gestoppt (einzige Ausnahme von „laufende Jobs bleiben“).

## Verwaiste Registrierungen löschen (`verwaiste_loeschen`)

Mit `"verwaiste_loeschen": true` auf oberster Ebene des Profils löscht
`runner status --schreiben` eigene Runner-Registrierungen, zu denen kein
Container mehr gehört. Standard ist aus; dann werden sie nur gemeldet
(`verwaiste_runner`). Gelöscht wird nur, wenn alles zutrifft:

- Der Name entspricht genau `<rechner>-<hostname>-<klasse>-<nummer>-<zeit>` mit
  Profilname, Hostname und einer Klasse dieses Rechners. Alles andere wird nur
  gemeldet. Zwei Rechner mit gleichem `rechner` und gleichem Hostnamen
  sind nicht unterscheidbar; dort darf die Einstellung nicht aktiv sein.
- Die Registrierung war mindestens eine Stunde und in mindestens drei Läufen
  verwaist. Ein passender Container, ein nicht antwortendes Docker oder ein
  Neustart des Rechners setzen die Frist zurück; Sprünge der Uhr verkürzen sie nicht.
- Unmittelbar vorher meldet GitHub genau diesen Runner als `offline` und nicht
  belegt, und eine frische Containerliste enthält ihn nicht.

Verweigert GitHub den Zugriff auf ein Repository (HTTP 403), wird es übersprungen, und seine
Frist beginnt neu. Je Lauf sind es höchstens fünf Versuche, bei gleichzeitigen Läufen arbeitet nur einer.
Jede Löschung steht im Journal von `auditcore-runner-status.service` und ab dem
nächsten Lauf im Status (`verwaiste_geloescht`). Das Recht
„Administration: write“, das die Registrierung ohnehin braucht, genügt.
Nur das Backend `jit` wird bereinigt.

## Zugangsdaten

Das Profil enthält nur Pfade (`auth.token_datei`, `auth.app_schluessel_datei`).
Empfohlen ist eine GitHub App mit minimalen Rechten (Repository
„Administration: write“ nur für Runner-Registrierung, „Actions: read“); sie ist
Standard, sobald `~/.config/auditcore-runner/github-app.json` existiert
(`app_id`, `installation_id`, `schluessel_datei` – der Schlüssel bleibt in
seiner eigenen Datei, Rechte 0600). Sonst ein fein granulares Token für genau
ein Repository (`~/.config/auditcore-runner/github-token`). `gh` (persönliche
Anmeldung mit breiten Rechten) nur als Rückfall für einen Einzelrechner;
`profil erkennen` wählt in dieser Reihenfolge und nennt den Grund
(`auth_begruendung`). Das Token bleibt auf dem Host;
Container sehen es nie. Beim Backend `scaleset` gehen Tokens nur per TLS an
`api.github.com` und Hosts unter `actions.githubusercontent.com`; andere
Adressen in Antworten werden abgelehnt.

## Webhook-Empfänger

Der optionale Empfänger (`webhook lauschen`) ist ein eigener Prozess, getrennt
von der lokalen Oberfläche, weil nur er über einen öffentlichen Tunnel
erreichbar sein soll. Er nimmt ausschließlich `POST <pfad>` an (höchstens
256 KiB, `application/json`, 20 s Gesamtfrist je Verbindung, höchstens 32
gleichzeitige Verbindungen, darüber sofort 503) und verwirft jede
Anfrage ohne gültige Signatur `X-Hub-Signature-256` (HMAC-SHA256, Vergleich in
konstanter Zeit). Das Secret liegt in
`~/.config/auditcore-runner/webhook-secret` mit Rechten 0600; bei anderen
Rechten verweigert der Empfänger. Es steht nie im Profil, in Logs oder in
Ausgaben von `webhook einrichten`; Fehler werden nur mit ihrem Typ
protokolliert und als allgemeine 500 beantwortet. Zustellungs-IDs werden 25
Stunden gespeichert (ohne Wirkung eine Stunde, höchstens 20 000), Wiederholungen
und dieselbe Job-Aktion unter neuer ID ignoriert; `queued`-Meldungen älter als 24 Stunden
und Ereignisse einer fremden App-Installation zählen nicht. Selbst eine
gefälschte Nachfrage könnte nur bewirken, dass freie Runner das Repository
wechseln. Jobs erhält ein Runner weiterhin nur von GitHub. Der Empfänger
soll nur auf 127.0.0.1 lauschen und über den Tunnel erreichbar sein; die Unit
begrenzt `LimitNOFILE`, `MemoryMax` und `TasksMax`.

## Überwachung

`runner status` liest reihum jedes Repository einmal je Stunde (alle Seiten der
API) und nennt die registrierten Runner, deren Name keinem eigenen Rechner
gehört (`unbekannte_runner`, Details mit Labels und
passender Klasse in `unbekannte_runner_details`, Metriken
`auditcore_runner_unknown_registered` und `…_unknown_matching_class`) – ein
bekanntes Angriffsmuster ist das Registrieren fremder Runner mit gestohlenen
Tokens, die dann eigene Jobs abgreifen. Jede neu auftauchende Registrierung
meldet der Status-Zeitgeber einmal als `WARNUNG` im Journal;
`runner status --streng` endet dann mit Exit 4 (für Überwachung). Ein fremder
Runner, der weniger als etwa eine Stunde besteht, kann ganz unbemerkt bleiben. Die Runner-Version im Image prüft `image pruefen` (Mindestversion,
30-Tage-Frist nach einem neuen Release).

## Workflows

`auditcore-runner workflows pruefen` ruft zizmor und actionlint auf (wenn
installiert) und prüft zusätzlich: Jobs, die auf einem self-hosted Runner landen
können, brauchen in PR-Workflows einen Fork-Schutz; Secrets (außer
`GITHUB_TOKEN`) und Dependabot-PRs nur auf gehosteten Runnern.

## Lokale Oberfläche

Bindet an 127.0.0.1. Änderungen nur von Loopback, mit Kopfzeile
`X-Auditcore-Runner: 1` und Loopback-`Host` (Schutz vor DNS-Rebinding); eine
zusätzliche Adresse (`ui --lesend-an`) ist ausschließlich lesend. CSP ohne
fremde Quellen.
