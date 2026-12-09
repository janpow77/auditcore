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
   verwirft jede Zustellung, deren `X-GitHub-Delivery` er schon kennt.
3. Gezählt werden nur Jobs eines beobachteten Repositories, deren Labels eine
   Profilklasse vollständig erfüllen (`github.class_of`). Der Zustand führt die
   wartenden Jobs einzeln (Job-ID, Repository, Klasse): `queued` nimmt einen
   Job auf, `in_progress` und `completed` entfernen ihn und setzen eine
   Erledigt-Marke, damit eine verspätete `queued`-Meldung keinen Phantom-Job
   erzeugt. `waiting` (Umgebungsfreigabe) zählt nicht als Nachfrage.
4. Bei einem neuen passenden Job schreibt der Empfänger die Auslöser-Datei
   `~/.local/state/auditcore-runner/webhook/ausloeser`. Jeder Supervisor mit
   einer freien Registrierung prüft sie alle 2 Sekunden und fragt dann sofort
   `auditcore-runner ziel`; wechselt das gewünschte Repository, wird die freie
   Registrierung umgehängt. Ohne Auslöser bleibt es beim Takt von 20 Sekunden.
5. `ziel` und `runner status` lesen den Webhook-Zustand, solange in den
   letzten `frisch_s` Sekunden (Standard 6 Stunden) eine Zustellung ankam. Dann
   braucht `ziel` keinen GitHub-Aufruf und kein Token. Der Abfrage-Durchlauf
   läuft nur, wenn sein Ergebnis älter als `abgleich_s` ist (Standard 900 s),
   und ersetzt dabei die Jobliste. Was während des Durchlaufs per Webhook kam
   oder erledigt wurde, bleibt erhalten. Die Zahl der Korrekturen steht in
   `korrekturen_letzter_abgleich`. Scheitert der Abgleich, gilt der
   Webhook-Zustand weiter; der nächste Versuch folgt nach 5 Minuten.
6. Kommen keine Zustellungen mehr (Empfänger oder Tunnel aus), gilt nach
   `frisch_s` wieder das bisherige Verhalten mit kurzem Abfragetakt.

Die Verteilung auf die Instanzen einer Klasse gilt mit und ohne Webhook:
Instanz *n* (`<klasse>-<n>`) nimmt den *n*-ten Job der nach Warteschlangenlänge
geordneten Liste, überzählige Instanzen reihum dieselbe Liste. Warten Jobs in
mehreren Repositories, teilen sich die freien Runner auf, statt geschlossen zum
längsten Stau zu wechseln. Wartet kein Job der Klasse, bleibt eine freie
Registrierung, wo sie ist (`ziel … --aktuell <basis>`, vom Supervisor
übergeben); bisher wanderte sie auf eine feste Streuposition zurück.

Ein Job, der länger als 24 Stunden wartet, wird von GitHub abgebrochen. Der
Zustand vergisst solche Jobs, Erledigt-Marken und Zustellungs-IDs nach dieser
Frist (Zustellungen und Marken eine Stunde später). Ältere `queued`-Meldungen
werden ignoriert, damit auch eine wiederholte alte Zustellung nichts zählt.

## Dateien

| Datei | Inhalt | Rechte |
|---|---|---|
| `~/.config/auditcore-runner/webhook-secret` | gemeinsames Secret (64 Hex-Zeichen), nie im Profil oder Repository | 0600, sonst verweigert der Empfänger |
| `~/.config/auditcore-runner/webhook.json` | optionale Einstellungen: `adresse`, `port`, `pfad`, `abgleich_s` (≥ 60), `frisch_s` (≥ 300) | 0644 |
| `~/.local/state/auditcore-runner/webhook/zustand.json` | Schema `auditcore-runner/webhook/1`: `letztes_ereignis_unix`, `abgleich_unix`, `korrekturen_letzter_abgleich`, `jobs`, `erledigt`, `zustellungen` | 0600 |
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

Läuft cloudflared auf einem anderen Rechner und erreicht den Empfänger über
ein privates Netz, `--adresse` auf die Adresse in diesem Netz setzen. Der
Empfänger nimmt nur `POST <pfad>` mit gültiger Signatur an und beantwortet
`GET <pfad>` mit `{"bereit": true}` (ohne Inhalt, für Tunnel-Prüfungen).
Alles andere ergibt 404.

## Grenzen

- Zustellungen, die GitHub nicht loswird (Empfänger oder Tunnel aus), holt der
  Abgleich spätestens nach `abgleich_s` nach. Eine erneute Zustellung über
  „Redeliver“ in den App-Einstellungen behält ihre `X-GitHub-Delivery` und wird
  deshalb als doppelt verworfen, der Abgleich korrigiert den Zustand.
- Der Webhook-Zustand ersetzt nicht die Zählung belegter Runner. `runner
  status` liest weiterhin die Runner-Liste über die API.
- Organisationsziele (`ziel.art = org`) brauchen keine Repo-Auswahl; der
  Empfänger hilft dort nur bei der Statusanzeige.
