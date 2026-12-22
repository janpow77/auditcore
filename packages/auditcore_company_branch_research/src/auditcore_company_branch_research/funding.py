"""Begünstigtenlisten aus freigegebenen Downloads lokal mit Auditcore auswerten."""

from base64 import b64encode
from collections.abc import Mapping
from hashlib import sha256
from importlib import import_module
from urllib.parse import urlsplit

from .core import _region


def _records(content: bytes, config: dict[str, object], digest: str) -> list[dict[str, object]]:
    try:
        harvest = import_module("auditcore_harvest")
        memory = import_module("auditcore_harvest.memory")
        adapter = import_module("auditcore_funding_sources.adapters").WorkshopBeneficiaryAdapter()
    except ImportError as exc:
        raise RuntimeError(
            "Förderimport benötigt auditcore_funding_sources[xlsx] und auditcore_harvest."
        ) from exc
    # Genau eine freigegebene Datei. Die Quellenadresse löst keinen Netzwerkzugriff aus.
    fixture = {
        "request": {"url": config["url"]},
        "response": {"status": 200, "body_b64": b64encode(content).decode("ascii")},
    }
    clock = memory.FixedClock()
    engine = harvest.HarvestEngine(
        transport=harvest.ReplayTransport((fixture,)),
        credentials=memory.StaticCredentials({}),
        state=memory.MemoryStateStore(),
        clock=clock,
        sleeper=memory.ClockSleeper(clock),
    )
    sink = memory.ListSink()
    request = harvest.HarvestRequest(adapter.source.source_id, run_id=digest)
    result = engine.run(adapter, request, sink, config=config)
    if not result.source_exhausted or result.status.value not in {"complete", "partial"}:
        raise ValueError(f"Förderimport gescheitert. {str(result.errors)[:400]}")
    return [
        {
            **dict(record.normalized),
            "Quellkennung": record.record_id,
            "Einlesestatus": result.status.value,
            "Einlesehinweise": len(result.issues),
        }
        for record in sink.records.values()
    ]


def _project(record: dict[str, object]) -> dict[str, object]:
    return {
        "Name": record["beneficiary_name"],
        "Projekt": record["project_name"],
        "Projekt_ID": record["project_aktenzeichen"],
        "Suchtext": record["project_description"],
        "Projektort": record["location"],
        "Projekt_NUTS": record["nuts_code"],
        "Betrag": record["cost_total"],
        "Betrag_original": record["cost_total_raw"],
        "Währung": record["currency"],
        "Quellkennung": record["Quellkennung"],
        "Einlesestatus": record["Einlesestatus"],
        "Einlesehinweise": record["Einlesehinweise"],
    }


def harvest_funding(
    content: bytes,
    *,
    source: str,
    file_name: str,
    source_key: str,
    fund: str,
    period: str,
    region: str,
    amount_kind: str,
    country: str = "DE",
    header_row: int = 0,
    field_mapping: Mapping[str, str] | None = None,
) -> list[dict[str, object]]:
    """Importiert offene Hinweise aus öffentlichen CSV- oder XLSX-Begünstigtenlisten.

    NUTS bezeichnet das Fördergebiet der Datei, keinen nachgewiesenen Firmensitz.
    Betrag stammt aus der Kostenspalte, deren Originalbezeichnung in amount_kind gehört.
    Die Excel-Kopfzeile zählt ab eins, null wählt die automatische Erkennung.
    Bei Einlesestatus partial nur die Hinweise prüfen, keinen Bestand ersetzen.
    """
    parsed = urlsplit(source)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username is not None:
        raise ValueError("Öffentliche HTTPS-Quelle ohne Zugangsdaten erforderlich.")
    if not isinstance(content, bytes) or not 0 < len(content) <= 32 * 1024 * 1024:
        raise ValueError("Leere oder zu große Fördertabelle (max. 32 MiB).")
    if not file_name.lower().endswith((".xlsx", ".csv")) or header_row < 0:
        raise ValueError("CSV oder XLSX mit gültiger Kopfzeile erforderlich.")
    area = _region(region)
    if not all(x.strip() for x in (area, source_key, fund, period, country, amount_kind)):
        raise ValueError("Funding-Metadaten fehlen.")
    digest = sha256(content).hexdigest()
    config: dict[str, object] = {
        "url": source,
        "file_name": file_name,
        "source_key": source_key,
        "fonds": fund,
        "periode": period,
        "country_code": country,
        "header_row": max(0, header_row - 1),
        "field_mapping": dict(field_mapping or {}),
        "typing": "text",
        "header_detection": "strict",
    }
    return [
        {
            **_project(row),
            "Quelle": source,
            "Quelle_ID": source_key,
            "Dateihash": digest,
            "NUTS": area,
            "Gebietsbezug": "Fördergebiet",
            "Fondsfilter": fund,
            "Periode": period,
            "Betragsart": amount_kind,
        }
        for row in _records(content, config, digest)
    ]
