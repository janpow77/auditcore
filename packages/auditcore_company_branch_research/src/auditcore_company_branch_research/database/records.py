"""Übersetzt zwischen gespeicherten Zeilen und den Belegen der Schnittstelle."""

from .findings import Finding, Row
from .model import Proposal, SourceRecord


def record(finding: Finding) -> SourceRecord:
    row = finding.row()

    def text(key: str) -> str:
        value = row.get(key)
        return value.strip() if isinstance(value, str) else str(value or "")

    return SourceRecord(
        key=finding.digest,
        source=text("Quellsystem") or text("Quelle"),
        reference=text("Fundstelle"),
        name=text("Name"),
        title=text("Projekt"),
        url=text("Quelle"),
        data_as_of=finding.data_as_of,
        retrieved_at=finding.last_at,
    )


def proposal_rows(proposal: Proposal) -> list[Row]:
    return [
        {
            "Name": proposal.name,
            "Ort": proposal.place,
            "NUTS": proposal.region,
            "Quellsystem": evidence.source,
            "Fundstelle": evidence.reference,
            "Quelle": evidence.url,
            "Datenstand": evidence.data_as_of,
        }
        for evidence in proposal.evidence
    ]
