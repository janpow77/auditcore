"""Eigene Funde einer Firmendatenbank vorschlagen: erst Vorschau, dann ausdrücklicher Aufruf.

Übertragen werden Name, Ort, Gebiet sowie je Beleg Quelle, Rechnername und Datenstand. Fundstelle
und vollständiger Link gehen nur bei Quellen hinaus, die der Aufrufer als feste Datensatzadressen
nennt. Suchangaben, Treffergründe, Entscheidungen, Suchläufe und Zeilen ohne öffentlichen Link
bleiben lokal; steckt eine Suchangabe im Rechnernamen, geht nur die Quelle hinaus.
"""

import re
from collections import Counter
from collections.abc import Collection
from dataclasses import dataclass
from hashlib import sha256
from html import unescape
from ipaddress import ip_address
from urllib.parse import urlsplit, urlunsplit

from .contract import ContractError, check
from .findings import Finding, Group
from .local import LocalDatabase
from .messages import proposal_message
from .model import Limitation, Proposal, ProposalEvidence, Receipt, SourceError
from .remote import DatabaseInfo, RemoteDatabase
from .terms import Terms
from .text import host_name

_BATCH = 100
_EVIDENCE = 500
_PRIVATE = (
    *("local", "localhost", "localdomain", "internal", "intern", "private", "lan", "home"),
    *("corp", "test", "invalid", "fritz.box", "home.arpa"),
)
# Nur Kennungen mit Ziffern: Längere Wörter könnten Suchbegriffe sein.
_NUMBER = re.compile(r"(?=.*\d)[\w ./:()\-]{1,64}")
_LETTERS = re.compile(r"[^\W\d_]{5}")
# Adresse mit oder ohne http davor. „BAnz.AT/2024“ ist keine: Das Länderkürzel ist groß.
_ADDRESS = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*://|(?://)?(?:[\w-]+\.)+[a-z]{2,}(?:[:/?#]|$)")
_HELD = ("abgelehnt", "zurueckgestellt", "neuer_beleg")
REJECTED = "abgelehnt oder zurückgestellt"
NOT_PUBLIC = "ohne öffentlichen Link"
UNSELECTED = "Quelle nicht ausgewählt"
HIDDEN = "Suchangabe in Quelle und Rechnername"
MERGED = "gleicher Beleg schon enthalten"
KNOWN = "schon übertragen"
UNFIT = "passt nicht zum Vertrag"


@dataclass(frozen=True)
class Item:
    """Ein Vorschlag mit den Kennungen der eigenen Belege, die er enthält."""

    proposal: Proposal
    findings: tuple[str, ...]


@dataclass(frozen=True)
class Preview:
    """Genau das, was send überträgt, dazu Umfang und Gründe für Ausgelassenes."""

    target: DatabaseInfo
    items: tuple[Item, ...]
    # Belege je Quelle, die übertragen würden.
    sources: tuple[tuple[str, int], ...]
    # Belege, die lokal bleiben, je Grund.
    kept: tuple[tuple[str, int], ...]
    # Vorschläge, die diese Firmendatenbank früher abgelehnt hat und die erneut dabei sind.
    declined: int = 0
    # Warum eigene Funde in der Vorschau fehlen können.
    limitations: tuple[Limitation, ...] = ()

    def summary(self) -> str:
        """Satz für die Rückfrage vor der Übertragung."""
        count = sum(number for _, number in self.sources)
        kept = "; ".join(f"{number} {reason}" for reason, number in self.kept)
        again = f"Früher abgelehnt und erneut dabei: {self.declined}. " if self.declined else ""
        return (
            f"{len(self.items)} Firmen mit {count} Belegen an „{self.target.name}“ vorschlagen. "
            f"{again}Lokal bleiben: {kept or 'keine Belege'}."
            + "".join(f" {entry.text}" for entry in self.limitations)
        )


def public_link(text: str) -> str:
    """Link ohne Anmeldung, Parameter und Anker; leer, wenn er nicht öffentlich aussieht.

    Parameter können Suchbegriffe enthalten und entfallen deshalb immer.
    """
    try:
        # Aus Webseiten übernommene Links können HTML-Maskierung enthalten.
        parts = urlsplit(unescape(text.strip()))
        host, port = host_name(parts.hostname or ""), parts.port
    except ValueError:
        return ""
    if parts.scheme not in ("http", "https") or "." not in host:
        return ""
    if f".{host}".endswith(tuple(f".{name}" for name in _PRIVATE)):
        return ""
    try:
        ip_address(host)
    except ValueError:
        return urlunsplit((parts.scheme, f"{host}:{port}" if port else host, parts.path, "", ""))
    return ""


def _source_name(text: str) -> str:
    """Name der Quelle; eine Adresse an dieser Stelle wird auf den Rechnernamen gekürzt."""
    name = text.strip()
    if _ADDRESS.match(name):
        link = name if "://" in name else "https://" + name.removeprefix("//")
        return urlsplit(public_link(link)).hostname or ""
    # Reste einer Adresse, etwa Parameter, gehören zu keinem Namen.
    return "" if any(sign in name for sign in ("://", "?", "&", "=")) else name


def _safe_reference(text: str, terms: Terms) -> str:
    """Fundstelle als kurze Kennung oder öffentlicher Link, sonst leer."""
    if "://" in text:
        text = public_link(text)
    elif not _NUMBER.fullmatch(text) or _LETTERS.search(text) or text.startswith(("www.", "/")):
        return ""
    return "" if terms.within(text) else text


@dataclass(frozen=True)
class _Rules:
    """Was hinausgehen darf. Links sind nur bei festen Datensatzadressen vollständig."""

    terms: Terms
    # Suchangaben ohne die Art der Kennung: Sie nennt selbst eine Quelle.
    source_terms: Terms
    record_sources: Collection[str]

    def evidence(self, finding: Finding, link: str) -> ProposalEvidence | None:
        """Beleg für die Übertragung oder None, wenn schon Quelle und Rechnername zu viel sagen."""
        row, hits = finding.row(), [hit.term for hit in finding.item.hits]
        terms, parts = self.terms.plus(hits), urlsplit(link)
        host, name = str(parts.hostname), str(row.get("Quellsystem") or "")
        hidden, reference = terms.within_host(host), ""
        full = name in self.record_sources
        if full:
            reference = _safe_reference(str(row.get("Fundstelle") or "").strip(), terms)
        if hidden:
            link = ""
        elif not full or terms.within(parts.path):
            link = urlunsplit((parts.scheme, parts.netloc, "/", "", ""))
        name = _source_name(name)
        if not name or self.source_terms.plus(hits).within(name):
            name = "" if hidden else host
        stand = finding.data_as_of[:10] if len(finding.data_as_of) >= 10 else ""
        return ProposalEvidence(name, link, reference, stand) if name else None


class _Collector:
    """Wählt je Einrichtung die übertragbaren Belege aus und zählt den Rest."""

    def __init__(
        self, sent: Collection[str], sources: Collection[str] | None, rules: _Rules
    ) -> None:
        self._sent = sent
        self._rules = rules
        self._chosen = sources
        self.items: list[Item] = []
        self.sources: Counter[str] = Counter()
        self.kept: Counter[str] = Counter()

    def _read(self, finding: Finding) -> ProposalEvidence | str:
        """Beleg oder der Grund, warum er lokal bleibt."""
        row = finding.row()
        link = public_link(str(row.get("Quelle") or ""))
        if finding.digest in self._sent:
            return KNOWN
        if not link:
            return NOT_PUBLIC
        # Ausgewählt wird nach dem Namen in der Zeile, auch wenn er nicht hinausgeht.
        if self._chosen is not None and row.get("Quellsystem") not in self._chosen:
            return UNSELECTED
        return self._rules.evidence(finding, link) or HIDDEN

    def add(self, entry: Group) -> None:
        if entry.candidate.status in _HELD:
            self.kept[REJECTED] += len(entry.findings)
            return
        # Gekürzt können mehrere Zeilen denselben Beleg ergeben; er geht einmal hinaus.
        chosen: dict[ProposalEvidence, list[str]] = {}
        for finding in entry.findings:
            found = self._read(finding)
            if isinstance(found, str):
                self.kept[found] += 1
            else:
                chosen.setdefault(found, []).append(finding.digest)
        evidence = list(chosen)
        for start in range(0, len(evidence), _EVIDENCE):
            part = evidence[start : start + _EVIDENCE]
            self._add_item(entry, part, sorted(d for found in part for d in chosen[found]))

    def _add_item(self, entry: Group, evidence: list[ProposalEvidence], digests: list[str]) -> None:
        found = entry.candidate
        proposal = Proposal(
            # Nur aus den Belegen gebildet: Eine Wiederholung trägt dieselbe Kennung.
            key=sha256("\x1f".join(digests).encode()).hexdigest(),
            name=found.name,
            evidence=tuple(evidence),
            place=found.places[0] if len(found.places) == 1 else "",
            region=found.regions[0] if len(found.regions) == 1 else "",
        )
        try:
            check("vorschlag", proposal_message(proposal))
        except ContractError:
            self.kept[UNFIT] += len(digests)
            return
        self.items.append(Item(proposal, tuple(digests)))
        self.sources.update(sent.source for sent in evidence)
        if len(digests) > len(evidence):
            self.kept[MERGED] += len(digests) - len(evidence)


def preview(
    local: LocalDatabase,
    remote: RemoteDatabase,
    *,
    sources: Collection[str] | None = None,
    record_sources: Collection[str] = (),
) -> Preview:
    """Stellt den Umfang zusammen und überträgt nichts außer der Anmeldung.

    ``sources`` beschränkt auf genannte Quellsysteme. ``record_sources`` nennt Quellsysteme,
    deren Links feste Adressen einzelner Datensätze sind. Nur von ihnen gehen Fundstelle und
    vollständiger Link hinaus, von allen anderen Quelle, Rechnername und Datenstand.
    """
    if isinstance(sources, str) or isinstance(record_sources, str):
        raise TypeError("Quellsysteme als Liste übergeben.")
    target = remote.info()
    values, kinds = local.search_values()
    rules = _Rules(Terms(values | kinds), Terms(values), record_sources)
    collector = _Collector(local.transferred(target.key), sources, rules)
    declined = local.transferred(target.key, declined=True)
    for entry in local.groups():
        collector.add(entry)
    return Preview(
        target,
        tuple(collector.items),
        tuple(sorted(collector.sources.items())),
        tuple(sorted(collector.kept.items())),
        sum(not declined.isdisjoint(item.findings) for item in collector.items),
        (*local.file.obstacle(), *local.unsaved.matching("")),
    )


def send(local: LocalDatabase, remote: RemoteDatabase, shown: Preview) -> tuple[Receipt, ...]:
    """Überträgt genau die gezeigte Vorschau und hält die Quittungen fest.

    Nach einem Abbruch genügt ein neuer Aufruf: Quittierte Belege werden übersprungen, und
    die Firmendatenbank erkennt einen wiederholten Vorschlag an seiner Kennung.
    """
    current = remote.info()
    if current.key != shown.target.key:
        raise SourceError(
            "andere_firmendatenbank",
            "Die Vorschau gilt für eine andere Firmendatenbank. Bitte neu erstellen.",
        )
    if not current.accepts_proposals:
        raise SourceError(
            "vorschlag_gesperrt", "Die Firmendatenbank nimmt mit diesem Zugang nichts an."
        )
    done = local.transferred(current.key)
    # Ist ein Teil inzwischen übertragen, erscheint der Rest in der nächsten Vorschau.
    waiting = [item for item in shown.items if done.isdisjoint(item.findings)]
    receipts: list[Receipt] = []
    for start in range(0, len(waiting), _BATCH):
        batch = waiting[start : start + _BATCH]
        found = {r.key: r for r in remote.propose([item.proposal for item in batch]).data}
        local.save_transfer(
            current.key,
            [(item.proposal, found[item.proposal.key], item.findings) for item in batch],
        )
        receipts += found.values()
    return tuple(receipts)
