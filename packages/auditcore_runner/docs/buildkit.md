# Docker-Abbilder bauen (BuildKit-Dienst)

Runner-Container haben bewusst keinen Zugriff auf den Docker-Dienst des Hosts:
Der Socket wäre gleichbedeutend mit root auf dem Rechner. Für Image-Builds
betreibt das Paket deshalb einen eigenen, rootless laufenden BuildKit-Dienst
(`moby/buildkit`, Version gepinnt) im Runner-Netz. Workflows auf Runnern mit
dem Label `docker-build` bauen dort über `docker buildx` mit dem Treiber
`remote` und schieben das Ergebnis wie gewohnt nach GHCR. Die Builds kosten
damit keine bezahlten GitHub-Minuten.

> **Nur für gleich vertrauenswürdige private Repositories.** Alle Jobs mit dem
> Label teilen einen buildkitd und seinen Cache. Ein Repository kann Schichten
> vergiften, die ein anderes übernimmt, und Build-Schritte laufen im selben
> Dienst. Das Label daher nie an Runner geben, die Pull-Requests aus Forks oder
> Dependabot-Läufe ausführen; keine Geheimnisse als `build-args` übergeben
> (sie stehen in Schicht-Metadaten und im Cache), sondern als BuildKit-Secrets
> (`secrets:`/`--secret`), die nicht im Cache landen. Für eine andere
> Vertrauensstufe einen eigenen Dienst auf einem eigenen Rechner bzw. mit eigenem
> Profil und eigener CA betreiben, nicht dasselbe Label.

## Aufbau

- **Dienst:** Container `auditcore-buildkit` im Netz `netz.name` mit fester
  Adresse (Standard: letzte Host-Adresse des Subnetzes, bei
  `172.30.250.0/24` also `172.30.250.254`; sie muss in der oberen Hälfte
  liegen, siehe „Feste Adresse“), gehalten von der systemd-User-Unit
  `auditcore-runner-buildkit.service`. buildkitd lauscht auf
  `tcp://auditcore-buildkit:1234` und nimmt nur Verbindungen mit gültigem
  Client-Zertifikat an (mTLS).
- **Zertifikate:** `auditcore-runner buildkit zertifikate` legt eine eigene CA
  sowie ein Server- und ein Client-Zertifikat unter
  `~/.config/auditcore-runner/buildkit/` an (EC P-256, Blätter 30 Tage, CA zehn
  Jahre). Die Unit prüft sie bei jedem Start, der Zeitgeber
  `auditcore-runner-buildkit-zertifikate.timer` wöchentlich; was in weniger als
  14 Tagen abläuft oder nicht genau zu Name und Adresse passt (SAN-Einträge
  werden exakt verglichen), wird neu ausgestellt. Nur bei einem neuen
  Server-Zertifikat startet der Dienst neu (laufende Builds brechen dann ab,
  etwa alle zwei bis drei Wochen). Erneuerungen laufen unter einer Sperre
  (`buildkit/.lock`). Schlüssel, Zertifikat und CA eines Paares liegen in einem
  Ordner `paar-…`; `ca.pem`, `cert.pem` und `key.pem` sind Links auf
  `aktuell/…`, und `aktuell` wird in einem Schritt umgestellt. Leser sehen
  deshalb nie einen neuen Schlüssel zum alten Zertifikat; das vorherige Paar
  bleibt bis zur nächsten Erneuerung liegen. Von Hand: `--erneuern`
  (Server und Client), `--ca-erneuern` (alles). Vorher prüft der Befehl den
  Netz- und BuildKit-Teil des Profils.
- **Konfiguration:** Das Paket erzeugt `buildkit/dienst/buildkitd.toml` (mTLS,
  Cache-GC, kein Build-Verlauf, DNS über den Docker-Resolver) und hängt sie
  read-only ein; Änderungen gehören ins Profil.
- **Runner:** Klassen, deren `labels` das Label aus `buildkit.label` enthalten
  (Standard `docker-build`), bekommen je Job den Ordner mit den
  Client-Zertifikaten read-only unter `/run/auditcore/buildkit` eingehängt
  (`ca.pem`, `cert.pem`, `key.pem`) sowie die Umgebungsvariablen
  `AUDITCORE_BUILDKIT_ENDPOINT` (`tcp://auditcore-buildkit:1234`) und
  `AUDITCORE_BUILDKIT_CERTS` (`/run/auditcore/buildkit`). Fehlen die
  Zertifikate, läuft der Job ohne Zugang und der Supervisor meldet es im Log.
- **Cache:** Volume `auditcore-runner-buildkit`. Die Garbage Collection hält
  den Cache unter `buildkit.cache_gb` (Standard 60 GB), behält immer 10 % davon
  und lässt auf dem Datenträger mindestens 20 GB frei. Alle Jobs teilen sich
  diesen Cache, auch über Repositories hinweg. Gehört das Volume einer anderen
  UID (etwa aus einem älteren Stand mit UID 1000), legt der Dienst es beim Start
  neu an; der Cache ist verzichtbar.
- **Build-Verlauf:** `[history] maxEntries = 0`; buildkitd zeichnet keine
  Build-Datensätze auf, ein Repository kann Logs, Argumente und Ergebnisse
  anderer also nicht über `docker buildx history` abrufen. Die
  Build-Zusammenfassung von `docker/build-push-action` daher abschalten (siehe
  Muster), sonst meldet sie nur eine Warnung.

### Feste Adresse

Docker vergibt Runner-Adressen dynamisch. Damit kein Runner die Adresse des
Dienstes vorher belegt, legt `runner install` das Netz mit aktivem Dienst mit
`--ip-range` auf die untere Hälfte des Subnetzes an (bei `/24`: `….0/25`), und
`profil pruefen` lehnt eine Dienstadresse darin ab. Ein **vorhandenes** Netz
ändert Docker nicht; `runner install` weist darauf hin. Umstellung: alle
Runner-Units und den Dienst stoppen, `docker network rm <netz>`, erneut
`auditcore-runner runner install`, danach die Netzsperre neu installieren
(sie hängt an der Brücke, nicht an der Netz-ID).
## Profil

```json
"buildkit": {
  "aktiv": true,
  "version": "0.35.1",
  "cache_gb": 60,
  "cpus": 4,
  "speicher_gb": 8
},
"klassen": {
  "cpu-gross": { "labels": ["self-hosted", "linux", "x64", "cpu-gross", "docker-build"] }
}
```

Alle Felder: [konfiguration.md](konfiguration.md#buildkit-dienst-buildkit). Danach
`auditcore-runner runner install`. Die Netzsperre einmal neu mit root
installieren (der Befehl steht in der Ausgabe), damit Runner den Dienst auch bei
geladenem `br_netfilter` erreichen und die eigene Egress-Liste gilt.

## Workflow-Muster

```yaml
jobs:
  image:
    runs-on: [self-hosted, linux, x64, docker-build]
    permissions:
      contents: read
      packages: write
    steps:
      - uses: actions/checkout@v5
      # Umgebung des Runner-Containers in den env-Kontext übernehmen
      # (Ausdrücke ${{ env.* }} sehen Prozessvariablen sonst nicht).
      - name: BuildKit-Zugang übernehmen
        run: |
          echo "AUDITCORE_BUILDKIT_ENDPOINT=$AUDITCORE_BUILDKIT_ENDPOINT" >> "$GITHUB_ENV"
          echo "AUDITCORE_BUILDKIT_CERTS=$AUDITCORE_BUILDKIT_CERTS" >> "$GITHUB_ENV"
      - uses: docker/setup-buildx-action@v3
        with:
          driver: remote
          endpoint: ${{ env.AUDITCORE_BUILDKIT_ENDPOINT }}
          driver-opts: |
            cacert=${{ env.AUDITCORE_BUILDKIT_CERTS }}/ca.pem
            cert=${{ env.AUDITCORE_BUILDKIT_CERTS }}/cert.pem
            key=${{ env.AUDITCORE_BUILDKIT_CERTS }}/key.pem
      - uses: docker/login-action@v3
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}
      - uses: docker/build-push-action@v6
        env:
          # Kein Build-Verlauf im Dienst (Trennung der Repositories).
          DOCKER_BUILD_SUMMARY: "false"
          DOCKER_BUILD_RECORD_UPLOAD: "false"
        with:
          context: .
          push: true
          tags: ghcr.io/${{ github.repository }}:${{ github.sha }}
```

Ohne den Übernahme-Schritt gehen auch die festen Werte
`endpoint: tcp://auditcore-buildkit:1234` und
`/run/auditcore/buildkit/{ca,cert,key}.pem`, solange `buildkit.name` und
`buildkit.port` auf dem Standard stehen.

Hinweise:

- **Anmeldung:** `docker login` (auch über `docker/login-action`) braucht keinen
  Docker-Dienst; es prüft die Daten direkt bei der Registry und schreibt
  `~/.docker/config.json` im Job-Container. buildx reicht die Zugangsdaten beim
  Build über die Sitzung an BuildKit weiter; sie landen nicht im Dienst und
  gelten nur für diesen Build.
- **`load: true` geht nicht**, es gibt keinen lokalen Docker-Dienst. Ergebnisse
  mit `push: true` in eine Registry schieben oder mit `outputs: type=local,dest=…`
  beziehungsweise `type=tar` als Datei holen.
- **Cache:** Der Dienst behält Schichten zwischen Jobs; `cache-from: type=gha`
  ist nicht nötig. `type=registry`-Caches funktionieren ebenfalls.
- **Plattformen:** nur `linux/amd64` (keine QEMU-Emulation im Dienst).
- `setup-buildx-action` meldet im Abschnitt „Docker info“ einen fehlenden
  Docker-Dienst; das ist nur eine Information und bricht nichts ab.

## Sicherheit

- **Rechte:** Der Dienst läuft rootless unter einer eigenen, auf dem Host
  unbenutzten UID (`buildkit.uid`, Standard 61000) mit eigenem Bereich
  untergeordneter Kennungen für die Build-Schritte (`buildkit.subuid`, Standard
  400000–465535), nicht als UID 1000 des Abbilds, die auf vielen Hosts dem
  Nutzer mit Docker-Zugriff gehört. Das Paket hängt dafür `passwd`, `group`,
  `subuid` und `subgid` read-only ein; `runner install` meldet, wenn die UID
  oder GID oder ein Nutzer bzw. eine Gruppe im Bereich auf dem Host schon
  vergeben ist (Nutzer- und Gruppendatenbank, `/etc/subuid`, `/etc/subgid`). Weiter: `--cap-drop ALL` plus
  `SETUID`/`SETGID` (für `newuidmap`), kein `--privileged`, kein Docker-Socket.
- **seccomp:** eigenes Profil `data/buildkit/seccomp.json` statt
  `unconfined`: das Docker-Standardprofil (moby/profiles v0.1.0, wie in
  Docker 29.1.3), in dem nur `unshare`, `clone`, `setns`, `mount`, `umount2`,
  `pivot_root`, die neuen Mount-Aufrufe (`fsopen` usw.), `sethostname` sowie
  `keyctl` (Session-Keyring von runc) auch ohne `CAP_SYS_ADMIN` erlaubt sind;
  `add_key` und `request_key` bleiben gesperrt.
  Upstream empfiehlt `seccomp=unconfined`; auf janpow-ai (Ubuntu 26.04,
  Docker 29.1.3, BuildKit 0.35.1) bauen RUN-Schritte, `pip` und `apt` mit dem
  eigenen Profil (09.12.2026). Weiter gesperrt bleiben u. a. `bpf`,
  `perf_event_open`, Kernelmodule, `kexec`, `reboot`, `open_by_handle_at`.
- **Was nicht enger geht:** `no-new-privileges` bricht `newuidmap` (Datei-
  Capabilities). AppArmor muss ein Profil mit `userns` sein
  (`buildkit.apparmor`, Standard `rootlesskit`, bei Ubuntu mitgeliefert); dieses
  Profil ist `flags=(unconfined)`, beschränkt den Dienst also über die
  Namensraum-Erlaubnis hinaus nicht. `apparmor=unconfined` scheitert bei
  `kernel.apparmor_restrict_unprivileged_userns=1`. `systempaths=unconfined`
  bleibt nötig, damit jeder RUN-Schritt eine eigene PID-Sandbox bekommt; die
  Alternative `--oci-worker-no-process-sandbox` ließe Build-Schritte den
  buildkitd-Prozess (mit dem Server-Schlüssel) sehen und beenden. Die
  Isolation zwischen Build-Schritt und Host beruht damit auf User-Namespace,
  seccomp-Profil und Rechteentzug, nicht auf AppArmor.
- Zugang nur mit Client-Zertifikat der eigenen CA. Jeder Job einer Klasse mit
  dem Label kann bauen und den gemeinsamen Cache nutzen; Klassen ohne Label
  bekommen kein Zertifikat. Zur Vertrauensgrenze siehe den Hinweis oben.
- **Abgeflossener Schlüssel:** Es gibt keine Sperrliste; ein Client-Schlüssel
  bleibt bis zu seinem Ablauf (höchstens 30 Tage) gültig, solange die CA
  gilt. Bei Verdacht deshalb sofort
  `auditcore-runner buildkit zertifikate --ca-erneuern --neustart`: neue CA,
  neue Server- und Client-Zertifikate, Dienstneustart. Laufende Runner sehen die
  neuen Client-Dateien im eingehängten Ordner beim nächsten Job; alte
  Zertifikate werden sofort abgelehnt. Betrifft der Verdacht den Host-Nutzer
  selbst, reicht das nicht: dann sind auch CA-Schlüssel und Runner-Token
  betroffen.
- **Netz und Egress:** Der Dienst liegt im gesperrten Runner-Netz (keine
  privaten Netze, kein Host). Die Netzsperre **erweitert die Erlaubnis aller
  Runner** um Adresse und Port des Dienstes (auch Klassen ohne Label erreichen
  den Port; ohne Zertifikat lehnt buildkitd ab). Mit `netz.egress: allowlist`
  gilt für den Dienst die eigene Liste `buildkit.egress_hosts` (Registries,
  PyPI, npm, Debian, Rust/crates.io, GitHub) im ipset `auditcore-ci-buildkit`
  statt der Runner-Liste; die Runner-Liste selbst wird dadurch nicht größer.
- **Netz der Build-Schritte:** Rootless BuildKit startet RUN-Schritte im
  Netz-Namensraum des Dienstes (Absender ist die Dienstadresse, also gelten die
  Regeln oben). Ohne Einstellung schreibt buildkitd `8.8.8.8` als Resolver in
  die Schritte, weil `127.0.0.11` lokal aussieht; diese Anfragen gingen bei
  `allowlist` durch die Sperre und würden abgewiesen. Die erzeugte
  Konfiguration setzt deshalb `[dns] nameservers = ["127.0.0.11"]`: DNS läuft
  wie bei den Runnern über den Docker-Resolver des Hosts (geprüft am
  09.12.2026: `nameserver 127.0.0.11`, Auflösung und `pip`/`apt` im RUN-Schritt;
  die Sperre selbst wurde dabei nicht scharf geschaltet, weil sie root braucht).
- **Version:** Nur Versionen mit Digest im Paket (derzeit 0.35.1) laufen ohne
  eigenes Abbild; für andere Versionen verlangt `profil pruefen` ein
  `buildkit.image` mit `@sha256:…`, damit kein veränderlicher Tag läuft.
  `runner install` lädt das Abbild vorab (`docker pull`).
- Die Grenzen `buildkit.cpus` und `buildkit.speicher_gb` gelten für den
  Container; sie zählen nicht zum Budget der Klassen (`reserve`).
- **Eigenes Abbild:** `buildkit.image` nur mit Digest (`…@sha256:…`), sonst
  lehnt `profil pruefen` ab. Es muss die Pfade und den Einstiegspunkt des
  rootless-Abbilds haben.

## Betrieb

```bash
auditcore-runner buildkit anzeigen            # Endpunkt, Adresse, Klassen, Abbild
auditcore-runner buildkit zertifikate         # anlegen/erneuern, wenn nötig
systemctl --user restart auditcore-runner-buildkit.service   # nach Versionswechsel
docker logs auditcore-buildkit
```

Ein Neustart des Dienstes bricht laufende Builds ab; `runner install` startet
ihn deshalb nicht neu, sondern nur, wenn er noch nicht läuft. **Der
Zertifikats-Timer startet den Dienst jedoch selbst neu**, sobald er ein neues
Server-Zertifikat ausstellt (`--neustart`, etwa alle zwei bis drei Wochen, zu
zufälliger Zeit innerhalb von sechs Stunden nach dem Wochentermin). Wer das
nicht will, schaltet den Timer ab
(`systemctl --user disable --now auditcore-runner-buildkit-zertifikate.timer`)
und erneuert in ruhigen Zeiten von Hand mit
`auditcore-runner buildkit zertifikate --neustart`; spätestens nach 30 Tagen
lehnen Runner das Server-Zertifikat sonst ab.
