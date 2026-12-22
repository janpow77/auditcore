# Changelog – auditcore_llm_client

## 0.2.1 – 2026-12-22 – Release v0.22.0

Keine Verhaltensänderung; neue Version, weil sich Paketinhalte geändert haben.

- README: Installationszeilen auf den veröffentlichten Stand gebracht (#362).

## 0.2.0 – 2026-10-24

Additiv; bestehende Aufrufe verhalten sich unverändert.

- Neu `BackgroundDeferredError` mit `ErrorKind.DEFERRED` (`"deferred"`) für
  zurückgestellte Hintergrundarbeit des Flow-Agents (Vertrag 1.15,
  `docs/hintergrundarbeit.md`, main `fbfa3ef0`): erkannt im Flow-Agent-Modus
  am Header `X-Flow-Agent-Error: hintergrund-zurueckgestellt` zusammen mit
  HTTP 429; `retry_after` aus `Retry-After`. Kein Fehlschlag: `RetryPolicy`
  wiederholt nicht (der Aufrufer entscheidet), Circuit-Breaker und
  `RouterHealth` zählen nichts. Ein 429 ohne diesen Code bleibt
  `RouterHttpError` mit den bisherigen Regeln.
- Neu `WorkType` (`interaktiv`, `hintergrund`) und `ClientConfig.work`: setzt
  die Kopfzeile `X-Flow-Arbeit`; Standard `None` sendet keine Kopfzeile
  (bisheriges Verhalten). Rechner, Zeitfenster und Rangfolgen bleiben
  Gateway-Konfiguration (RUN-001).
- `errors.DEFERRED_KINDS` und `errors.UNCOUNTED_KINDS` (Richtlinie oder
  Zurückstellung, weder Breaker noch Health).
- Herkunftsnachweis: flow-agent-Quelle auf `fbfa3ef0` aktualisiert.

## 0.1.3 – 2026-10-03

Gemeinsamer Release v0.6.0 mit aktuellem Paketstand, Dokumentation und
exakt gebundenen internen Abhängigkeiten.

## 0.1.2 – 2026-09-26 – Paketstand für Release v0.4.2

Keine Verhaltensänderung. README mit den Installationsangaben aus Release v0.4.1.

## 0.1.1 – Stabiler Fehlercode des Flow-Agents

- `SensitivityRejectedError`/`EgressDeniedError` werden primär am Response-Header
  `X-Flow-Agent-Error` erkannt (`invalid-sensitivity` mit HTTP 400,
  `egress-denied` mit HTTP 403; flow-agent #56, main `873636a4`). Die
  Texterkennung („Sensitivität“/„Egress“ im `detail`) bleibt Rückfall für
  Gateways ohne Header. Ein Header-Code mit unpassendem Status ergibt einen
  gewöhnlichen `RouterHttpError`.

## 0.1.0 – Erste Fassung

- Client für ai-router und Flow-Agent-Gateway, synchron (`LlmClient`) und
  asynchron (`AsyncLlmClient`, ein httpx-Client je Event-Loop); Transport
  injizierbar, httpx nur im Extra `http`.
- Operationen: `generate`, `chat`, `stream_chat` (NDJSON/SSE), `embed`,
  `rerank`, `ocr`, `health` (Flow-Agent-Readiness je Capability),
  `list_models`/`model_snapshot` (cockpit-Cache).
- Profile `AUDIT_DESIGNER`, `FLOWINVOICE`, `AUDIT_PORTAL`, `COCKPIT`, `GENERIC`
  bilden die charakterisierten Unterschiede der Altclients ab;
  `config_from_env` liest die Umgebungsnamen der Apps, ohne Standard-URL und
  ohne Standardschlüssel.
- Strukturierte Fehler, Schwärzung aller Meldungen/Logs/Health-Einträge
  (konfigurierter Schlüssel, URLs, DSNs, Token), keine verketteten
  Transport-Exceptions.
- `RetryPolicy` (exponentielles Backoff, `Retry-After`), `CircuitBreaker`,
  `RouterHealth` (60 s/3 Fehler), `safe_call`/`async_safe_call`, `usage_hook`.
- Flow-Agent-Richtlinien: `SensitivityRejectedError` (HTTP 400) und
  `EgressDeniedError` (HTTP 403) als eigene Fehlerarten, ohne Wiederholung,
  Breaker- oder Health-Zählung (Vertrag flow-agent `1d49ec3c`).
- `reasoning_effort` für `generate`/`chat`/`stream_chat` (Ollama: `think`).
- `secret://`-Schlüssel über injizierten Resolver (`config_from_env(...,
  secret_resolver=...)`), ohne Abhängigkeit auf `flow_agent_client`.
- Profil `COCKPIT` als abgekündigt markiert (`Profile.deprecated`).
- Charakterisierung: 60 ausgeführte Fälle der vier Altclients, Parität für
  Anfragen und Antwortverarbeitung (sync und async), Abweichungen B1–B12.
