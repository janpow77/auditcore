# Webhook-Empfänger (sofortige Nachfrage im Repo-Pool)

Im Repo-Pool (`ziel.art = repo` mit `ziel.repos_beobachten`, Backend `jit`)
muss jeder Runner beim richtigen Repository registriert sein, bevor GitHub ihm
einen Job gibt. Ohne Webhook fragt `auditcore-runner ziel` dazu alle
beobachteten Repositories reihum ab (Runs, Jobs je Run) und hält das Ergebnis
`max(15, 10 × Anzahl Repositories)` Sekunden vor. Bei 57 Repositories sind das
knapp 10 Minuten, ein voller Durchlauf dauert rund 100 Sekunden und kostet
viele API-Aufrufe. Neue Jobs warteten deshalb bis zu 10 Minuten, während freie
Runner in ruhigen Repositories hingen.

Mit dem Webhook-Empfänger meldet GitHub jeden `workflow_job` sofort. Der
Abfrage-Durchlauf bleibt als Rückfallebene und Abgleich bestehen, läuft aber
nur noch alle 15 Minuten.

## Ablauf

1. Die GitHub App des Pools sendet `workflow_job`-Ereignisse an eine
   öffentliche HTTPS-URL (Tunnel), die auf den lokalen Empfänger
   `auditcore-runner webhook lauschen` zeigt (Unit
   `auditcore-runner-webhook.service`, Standard `127.0.0.1:8471`, Pfad
   `/github/webhook`).
2. Der Empfänger prüft `X-Hub-Signature-256` (HMAC-SHA256 mit dem Secret) und
   verwirft jede Zustellung, deren `X-GitHub-Delivery` er schon kennt, ebenso
   dieselbe Aktion desselben Jobs unter neuer Zustellungs-ID.
3. Gezählt werden nur Jobs eines beobachteten Repositories, deren Labels eine
   Profilklasse vollständig erfüllen (`github.class_of`). Der Zustand führt die
   wartenden Jobs einzeln (Job-ID, Repository, Klasse): `queued` nimmt einen
   Job auf und merkt sich neben `created_at` den Eingang (`empfangen_unix`),
   `in_progress` und `completed` entfernen ihn und setzen eine
   Erledigt-Marke, damit eine verspätete `queued`-Meldung keinen Phantom-Job
   erzeugt. `waiting` (Umgebungsfreigabe) zählt nicht als Nachfrage; nach der
   Freigabe zählt das erneute `queued`.
4. Bei einem neuen passenden Job schreibt der Empfänger die Auslöser-Datei
   `~/.local/state/auditcore-runner/webhook/ausloeser`. Jeder Supervisor mit
   einer freien Registrierung prüft sie alle 2 Sekunden und fragt dann sofort
   `auditcore-runner ziel`; wechselt das gewünschte Repository, wird die freie
   Registrierung umgehängt. Ohne Auslöser bleibt es beim Takt von 20 Sekunden.
   Belegte Runner fragen nicht nach dem Ziel.
   Ob ein Runner belegt ist, liest der Supervisor am Container ab (`docker top`
   zeigt während eines Auftrags `Runner.Worker`). GitHub fragt er vor jedem
   Umzug und jeder Abmeldung, wenn Docker nicht antwortet, und bei freiem Runner
   alle 15 Minuten, um eine verschwundene Registrierung zu bemerken. Bleibt GitHub
   ohne Antwort, wächst der Abstand auf höchstens 5 Minuten.
5. `ziel` und `runner status` lesen den Webhook-Zustand, solange in den
   letzten `frisch_s` Sekunden (Standard 30 Minuten) eine Zustellung ankam. Dann
   braucht `ziel` keinen GitHub-Aufruf und kein Token. Der Abfrage-Durchlauf
   startet nur, wenn sein Ergebnis älter als `abgleich_s` ist (Standard 900 s).
   Er läuft in einem eigenen Prozess, kein Platz wartet auf ihn, und korrigiert
   die Jobliste:
   - Gefundene Jobs, die der Zustand nicht kennt, kommen hinzu. Wurden sie mehr
     als 120 Sekunden vor dem Durchlauf erstellt, hätte der Webhook sie melden
     müssen (`verpasst_letzter_abgleich`); bereits gemeldete Jobs zählen nicht
     dazu. Bis zum nächsten Abgleich ohne Lücke wird dann öfter abgeglichen
     (10 s je Repository, mindestens 15 s, höchstens `abgleich_s`). Der
     Webhook-Zustand gilt weiter.
   - Ein per Webhook gemeldeter Job, den der Durchlauf nicht sieht, bleibt,
     wenn er ab 120 Sekunden vor dem Durchlauf eingegangen ist (die REST-API
     zeigt neue Jobs verzögert, Uhren weichen ab). Ältere fallen erst nach zwei
     Durchläufen ohne Treffer weg und erhalten eine Erledigt-Marke.
   - Was während des Durchlaufs erledigt wurde, bleibt erledigt.
   - Antwortet GitHub für ein Repository auch beim zweiten Versuch nicht oder
     reicht die Zeit nicht (540 s je Durchlauf), gilt es als nicht gelesen:
     Seine Jobs bleiben unverändert, die übrigen Ergebnisse zählen. Nach acht
     Fehlern in Folge oder einer Ablehnung (HTTP 401, 403, 429) endet der
     Durchlauf. Der nächste fragt nur die fehlenden Repositories ab.
   - Ein Repository, das GitHub nicht zeigt (HTTP 404), gilt als erledigt und
     steht im Status unter `abgleich.repos_ohne_zugriff`.

   Die Zahl der Korrekturen steht in `korrekturen_letzter_abgleich`. Scheitert
   der Abgleich oder bleibt er unvollständig, gilt der Webhook-Zustand weiter;
   der nächste Versuch folgt nach 2 Minuten, wenn er vorankam, sonst nach 5
   bis 60 Minuten (jeweils verdoppelt; `Retry-After` geht vor). Den Grund nennt
   der Status unter `abgleich.grund`. Sind alle Plätze belegt, gleicht der
   Status-Dienst ab, nachdem er seine Datei geschrieben hat. Wurde noch nie vollständig
   abgeglichen und ist kein Job gemeldet, gilt die Schlange als unbekannt.
6. Kommen keine Zustellungen mehr (Empfänger oder Tunnel aus), gilt nach
   `frisch_s` wieder das bisherige Verhalten mit kurzem Abfragetakt. Bleibt ein
   Durchlauf dabei unvollständig, zählen die Jobs, die er gefunden hat; der
   nächste Versuch folgt nach höchstens 5 Minuten.

Während ein Prozess GitHub abfragt, warten andere Slots nicht auf die
Abfragesperre. Sie nutzen frische Webhook-Daten oder den letzten vollständigen
Zwischenstand desselben Profils bis höchstens fünf Minuten nach dessen
regulärem Ablauf. Fehlt beides, bleibt die Nachfrage unbekannt und die
Zielauswahl wird erneut versucht. Pools ab acht Repositories fragen höchstens
vier Repositories gleichzeitig ab. Erst der vollständige Durchlauf ersetzt
den bisherigen Zwischenstand.

Der Routing-Schlüssel umfasst Rechner, Ziel, Authentifizierung, Backend,
Scale-Set-Einstellungen und Klassen mit Typ, Aktivierung und Labels. Änderungen
der CPU-Quote oder der GPU-Diensteliste lösen keinen Kaltstart aus. Beim
Upgrade kann nur der zum vollständigen bisherigen Konfigurationshash passende
Zwischenstand mit ursprünglicher Frist und Ankunftszeiten übernommen werden.
Ohne gültigen Zwischenstand während des Abgleichs meldet `ziel` den
Rückgabewert 75 und der Supervisor versucht es nach fünf Sekunden erneut.

Die Verteilung auf die Instanzen einer Klasse gilt mit und ohne Webhook. Jede
freie Registrierung meldet bei `ziel` ihren Platz (Dateien unter
`~/.local/state/auditcore-runner/routing/<routing-schlüssel>.plaetze/<klasse>/`,
gültig 25 Sekunden). Sobald der Supervisor seinen Runner als belegt erkennt
oder ein Wechsel scheitert, meldet er den Platz sofort ab
(`ziel <klasse> <slot> --belegt`). Wartet dort, wo sie sitzt, ein Job und sitzen dort nicht
mehr freie Registrierungen als Jobs warten, bleibt sie; nur die überzähligen
ziehen um, sodass zwei Instanzen nie die Repositories tauschen. Die
umziehenden nehmen die verbleibenden Jobs der nach Warteschlangenlänge
geordneten Liste; ist sie schon durch vorrangige Wechsler gedeckt, bleiben die
übrigen, wo sie sind. Warten Jobs in
mehreren Repositories, teilen sich die freien Runner auf, statt geschlossen zum
längsten Stau zu wechseln. Wartet kein Job der Klasse, bleibt eine freie
Registrierung, wo sie ist (`ziel … --aktuell <basis>`, vom Supervisor
übergeben); bisher wanderte sie auf eine feste Streuposition zurück.

Warten Aufträge länger als 15 Minuten, wechseln sich die Repositories ab: Jede zweite
Zuteilung geht an das Repository mit überfälligen Aufträgen, das am längsten nicht bedient
wurde (maßgeblich ist der spätere Zeitpunkt aus ältestem Auftrag und letzter Zuteilung),
die übrigen nach Länge der Warteschlange, geteilt durch die Zuteilungen der letzten
halben Stunde. Bei `n` solchen Repositories ist jedes nach höchstens `2 n` Zuteilungen
an der Reihe. Den Verlauf führt jeder Rechner für sich in
`~/.local/state/auditcore-runner/routing/<routing-schlüssel>.verteilung`.

Zwei Regeln verhindern, dass längst erledigte Aufträge Plätze anziehen:

- Hat ein Auftrag nie eine `queued`-Meldung geschickt, stammt er aus dem Abgleich, und
  auch sein Ende bleibt unbemerkt. Jede Zuteilung an sein Repository seit dem Abgleich
  zählt deshalb als ein bearbeiteter Auftrag, die ältesten zuerst; ein gescheiterter
  Umzug zählt nicht.
- Bekommt ein freier Runner drei Minuten lang keinen der Aufträge, die währenddessen dort
  warten sollen, zählen sie bis zum nächsten Abgleich nicht mehr, höchstens 30 Minuten.

Beides ist nur ein Ersatz: Jedes beobachtete Repository sollte `workflow_job` melden,
über die GitHub App (*Subscribe to events*) oder einen eigenen Webhook. Welche es nicht tun,
zeigt `zustand.json`: Zu ihren Einträgen in `jobs` fehlt `job:<id>:queued` in
`zustellungen_bis`.

Ein Job, der länger als 24 Stunden wartet, wird von GitHub abgebrochen. Der
Zustand vergisst solche Jobs nach dieser Frist, Erledigt-Marken und
Zustellungs-IDs eine Stunde später. Zustellungen ohne Wirkung (fremde
Repositories, gehostete Runner, andere Ereignisse) merkt er sich nur eine
Stunde, höchstens 20 000 Einträge insgesamt. Ältere `queued`-Meldungen
werden ignoriert, damit auch eine wiederholte alte Zustellung nichts zählt.


### Neue Fassung auf laufende Plätze bringen

`auditcore-runner ziel`, `status` und die übrigen Befehle gelten sofort nach der
Installation. Die Schleife eines Platzes (`supervisor.sh`) vergleicht ab 0.1.28 vor
jeder neuen Anmeldung die Prüfsumme ihrer Datei mit der beim Start. Weicht sie ab,
endet die Schleife, und systemd startet nach 15 Sekunden die neue Fassung. Ein
laufender Auftrag ist davon nie betroffen; ein freier Runner nimmt vorher noch einen
Auftrag an. Fehlt die Datei während der Installation, ändert sich nichts. Liegt sie
danach dauerhaft unter einem anderen Pfad (etwa nach einem Wechsel der
Python-Version), ist ein Neustart von Hand nötig.

Schleifen bis 0.1.27 vergleichen nicht und müssen einmalig neu gestartet werden. Ein
Neustart beendet den laufenden Container. Deshalb das Ende des Containers abwarten und
den Platz direkt danach neu starten, bevor er sich wieder anmeldet:

```bash
klasse=cpu nummer=1
container="$(docker ps -q --filter "label=auditcore-runner.platz=$klasse-$nummer")"
if [ -z "$container" ] || docker wait "$container"; then
  systemctl --user restart "auditcore-runner-$klasse@$nummer.service"
fi
```

Findet sich kein Container, meldet sich der Platz womöglich gerade an: nach einigen
Sekunden noch einmal suchen. Vor dem Wechsel GPU-Aufträge auslaufen lassen, denn
Schleifen bis 0.1.27 werten ein kurz fehlendes Programm als Räumung der Karte.

Jeder Platz braucht seinen eigenen Aufruf; ein freier Runner wartet dabei bis zu
seinem nächsten Auftrag oder Umzug.

## Dateien

| Datei | Inhalt | Rechte |
|---|---|---|
| `~/.config/auditcore-runner/webhook-secret` | gemeinsames Secret (64 Hex-Zeichen), nie im Profil oder Repository | 0600, sonst verweigert der Empfänger |
| `~/.config/auditcore-runner/webhook.json` | optionale Einstellungen: `adresse`, `port`, `pfad`, `abgleich_s` (≥ 60), `frisch_s` (≥ 300) | 0644 |
| `~/.local/state/auditcore-runner/webhook/zustand.json` | Schema `auditcore-runner/webhook/1`: `letztes_ereignis_unix`, `abgleich_unix`, `korrekturen_letzter_abgleich`, `verpasst_letzter_abgleich`, `jobs` (mit `seit_unix`, `empfangen_unix`, `fehlt_im_abgleich`), `erledigt`, `zustellungen_bis` (Ablaufzeit je Zustellungs-ID bzw. `job:<id>:<aktion>`) | 0600 |
| `~/.local/state/auditcore-runner/webhook/ausloeser` | Zeitstempel des letzten neuen Jobs (Weckruf der Supervisoren; Pfad über `AUDITCORE_RUNNER_TRIGGER` änderbar) | 0600 |

`webhook.json` und das Secret gehören bewusst nicht ins Profil: Das Profil wird
zentral verteilt (flow-agent), Empfänger und Tunnel gehören zu genau einem
Rechner.

## Einrichtung

```bash
# 1. Plan ansehen (ändert nichts)
auditcore-runner webhook einrichten --url https://<host>/github/webhook
# 2. Secret und webhook.json anlegen, App-Webhook setzen (PATCH /app/hook/config mit App-JWT)
auditcore-runner webhook einrichten --url https://<host>/github/webhook --anwenden
# 3. Unit schreiben und starten (die Unit entsteht, sobald das Secret existiert)
auditcore-runner runner install
# 4. Prüfen (nur lesend)
auditcore-runner webhook pruefen --github
```

`einrichten` ist wiederholbar: Ein vorhandenes Secret bleibt, URL und Secret
werden erneut gesetzt. `--neues-secret` erzeugt ein neues Secret (Rotation).
Ein neues Secret und `webhook.json` werden erst gespeichert, wenn GitHub den
PATCH angenommen hat; scheitert er, bleibt alles beim alten Stand.
Der Empfänger liest das Secret bei jeder Anfrage neu, ein Neustart ist nicht
nötig. `--adresse`, `--port` und `--pfad` ändern die lokalen Einstellungen;
der Pfad der öffentlichen URL muss zu `pfad` passen.

Nicht per REST-API möglich sind das Abonnieren von Ereignissen und das
Einschalten des Webhooks. `einrichten --anwenden` und `pruefen --github`
nennen die fehlenden Schritte in den App-Einstellungen
(`https://github.com/settings/apps/<app>`):

- *Permissions & events → Repository permissions → Actions: Read-only*
  (Voraussetzung für das Ereignis; vorhandene Installationen müssen neue Rechte
  bestätigen),
- *Subscribe to events → Workflow job* ankreuzen,
- *Webhook → Active* ankreuzen,
- unter *Advanced → Recent Deliveries* prüfen, dass Zustellungen 200 liefern.

Der Tunnel ist nicht Teil des Pakets. Er muss `https://<host>/github/webhook`
unverändert (gleicher Pfad) an `http://<adresse>:<port>` weiterreichen,
zum Beispiel als Ingress-Regel von cloudflared:

```yaml
- hostname: <host>
  path: /github/webhook
  service: http://127.0.0.1:8471
```

Empfohlen ist `adresse = 127.0.0.1` mit cloudflared auf demselben Rechner:
Dann ist der Empfänger nur über den Tunnel erreichbar. Eine andere Adresse
(cloudflared auf einem anderen Rechner, privates Netz) öffnet den Port für
dieses Netz; dann den Zugriff per Firewall auf den Tunnel-Rechner beschränken.
Der Empfänger nimmt nur `POST <pfad>` mit gültiger Signatur an und beantwortet
`GET <pfad>` mit `{"bereit": true}` (ohne Inhalt, für Tunnel-Prüfungen).
Alles andere ergibt 404. Schutzgrenzen: höchstens 256 KiB je Zustellung,
20 Sekunden Gesamtfrist je Verbindung (ein einziger Überwachungs-Thread
schließt sie danach, auch wenn noch Daten tröpfeln), 32 gleichzeitige
Verbindungen (darüber sofort 503); die Unit begrenzt zusätzlich
Dateideskriptoren, Speicher und Threads (`TasksMax=48`). Abgebrochene
Verbindungen erscheinen im Journal nur mit dem Fehlertyp.

## Grenzen

- Zustellungen, die GitHub nicht loswird (Empfänger oder Tunnel aus), holt der
  Abgleich spätestens nach `abgleich_s` nach. Eine erneute Zustellung über
  „Redeliver“ in den App-Einstellungen behält ihre `X-GitHub-Delivery` und wird
  deshalb als doppelt verworfen, der Abgleich korrigiert den Zustand.
- Der Webhook-Zustand ersetzt nicht die Zählung belegter Runner. `runner
  status` liest weiterhin die Runner-Liste über die API.
- Organisationsziele (`ziel.art = org`) brauchen keine Repo-Auswahl; der
  Empfänger hilft dort nur bei der Statusanzeige.
