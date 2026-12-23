"""Eigene Funde einer Firmendatenbank vorschlagen: erst Vorschau, dann ausdrücklicher Aufruf.

Übertragen werden Name, Ort, Gebiet und öffentliche Fundstellen. Suchbegriffe, Treffergründe,
Entscheidungen, Suchläufe und Zeilen ohne öffentlichen Link bleiben lokal. Könnte ein Link
einen Suchbegriff enthalten, geht nur der Rechnername hinaus, eine solche Fundstelle gar nicht.
"""

import re
from collections import Counter
from collections.abc import Collection, Iterable
from dataclasses import dataclass
from hashlib import sha256
from ipaddress import ip_address
from urllib.parse import unquote, urlsplit, urlunsplit

from ..core import _words
from .contract import ContractError, check
from .findings import Finding, Group
from .local import LocalDatabase
from .messages import proposal_message
from .model import Proposal, ProposalEvidence, Receipt, SourceError
from .remote import DatabaseInfo, RemoteDatabase
from .text import host_name

_BATCH = 100
_EVIDENCE = 500
_PRIVATE = (
    *("local", "localhost", "localdomain", "internal", "intern", "private", "lan", "home"),
    *("corp", "test", "invalid", "fritz.box", "home.arpa"),
)
# Pfadteile, hinter denen üblicherweise Suchbegriffe stehen; „research“ gehört nicht dazu.
_SEARCH = re.compile(
    r"suchen?(?![a-z])|suchergebnis|(?<!re)search|recherche|query|find(?![a-z])|ergebnis|result"
    r"|treffer|filter|(?<![a-z\d])(?:q|s|tag|keyword)s?(?![a-z\d])"
)
# Nur Kennungen mit Ziffern: Längere Wörter könnten Suchbegriffe sein.
_NUMBER = re.compile(r"(?=.*\d)[\w ./:()\-]{1,64}")
_LETTERS = re.compile(r"[^\W\d_]{5}")
# Fundstelle wie www.example.org/t/1, also ein Link ohne http.
_BARE_LINK = re.compile(r"(?://)?((?:[\w-]+\.)+[^\W\d_]{2,}(?::\d+)?(?:[/?#].*)?)")
_HELD = ("abgelehnt", "zurueckgestellt", "neuer_beleg")
REJECTED = "abgelehnt oder zurückgestellt"
NOT_PUBLIC = "ohne öffentlichen Link"
UNSELECTED = "Quelle nicht ausgewählt"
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

    def summary(self) -> str:
        """Satz für die Rückfrage vor der Übertragung."""
        count = sum(number for _, number in self.sources)
        kept = "; ".join(f"{number} {reason}" for reason, number in self.kept)
        again = f"Früher abgelehnt und erneut dabei: {self.declined}. " if self.declined else ""
        return (
            f"{len(self.items)} Firmen mit {count} Belegen an „{self.target.name}“ vorschlagen. "
            f"{again}Lokal bleiben: {kept or 'keine Belege'}."
        )


def public_link(text: str) -> str:
    """Link ohne Anmeldung, Parameter und Anker; leer, wenn er nicht öffentlich aussieht.

    Parameter können Suchbegriffe enthalten und entfallen deshalb immer.
    """
    try:
        parts = urlsplit(text.strip())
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


class _Terms:
    """Suchbegriffe, die in keiner übertragenen Angabe vorkommen dürfen."""

    def __init__(self, texts: Iterable[str]) -> None:
        self._words = {word for text in texts for word in _words(text).split()}

    def plus(self, texts: Iterable[str]) -> "_Terms":
        return _Terms((*self._words, *texts))

    def within(self, text: str) -> bool:
        found = _words(text)
        single = set(found.split())
        # Kurze Wörter stecken in fast jedem Text und zählen nur für sich allein.
        return any(word in (found if len(word) > 3 else single) for word in self._words)

    def suspicious(self, text: str) -> bool:
        """Enthält der Text einen Suchbegriff oder sieht er nach einer Suchadresse aus?"""
        return bool(_SEARCH.search(text)) or self.within(text)


def _safe_link(text: str, terms: _Terms) -> tuple[str, bool]:
    """Öffentlicher Link und ob er vollständig ist; im Zweifel bleibt nur der Rechnername."""
    link = public_link(text)
    parts = urlsplit(link)
    if not link or not terms.suspicious(unquote(unquote(parts.path)).casefold()):
        return link, bool(link)
    return urlunsplit((parts.scheme, parts.netloc, "/", "", "")), False


def _safe_reference(text: str, terms: _Terms) -> str:
    """Fundstelle als Kennung oder öffentlicher Link, sonst leer."""
    bare = _BARE_LINK.fullmatch(text)
    if bare or "://" in text:
        link, complete = _safe_link(f"https://{bare[1]}" if bare else text, terms)
        return link if complete else ""
    if not _NUMBER.fullmatch(text) or _LETTERS.search(text) or terms.suspicious(text):
        return ""
    return text


def _evidence(finding: Finding, known: _Terms) -> ProposalEvidence | None:
    row, terms = finding.row(), known.plus(hit.term for hit in finding.item.hits)
    link, _ = _safe_link(str(row.get("Quelle") or ""), terms)
    if not link:
        return None
    source = str(row.get("Quellsystem") or "")
    return ProposalEvidence(
        source if source and not terms.within(source) else str(urlsplit(link).hostname),
        link,
        _safe_reference(str(row.get("Fundstelle") or "").strip(), terms),
        finding.data_as_of[:10] if len(finding.data_as_of) >= 10 else "",
    )


class _Collector:
    """Wählt je Einrichtung die übertragbaren Belege aus und zählt den Rest."""

    def __init__(
        self, sent: Collection[str], sources: Collection[str] | None, terms: _Terms
    ) -> None:
        self._sent = sent
        self._terms = terms
        self._chosen = sources
        self.items: list[Item] = []
        self.sources: Counter[str] = Counter()
        self.kept: Counter[str] = Counter()

    def _reason(self, finding: Finding, found: ProposalEvidence | None) -> str:
        if finding.digest in self._sent:
            return KNOWN
        if found is None:
            return NOT_PUBLIC
        # Ausgewählt wird nach dem Namen in der Zeile, auch wenn er nicht hinausgeht.
        name = str(finding.row().get("Quellsystem") or found.source)
        if self._chosen is not None and name not in self._chosen:
            return UNSELECTED
        return ""

    def add(self, entry: Group) -> None:
        if entry.candidate.status in _HELD:
            self.kept[REJECTED] += len(entry.findings)
            return
        chosen: list[tuple[str, ProposalEvidence]] = []
        for finding in entry.findings:
            found = _evidence(finding, self._terms)
            reason = self._reason(finding, found)
            if found is None or reason:
                self.kept[reason] += 1
            else:
                chosen.append((finding.digest, found))
        for start in range(0, len(chosen), _EVIDENCE):
            self._add_item(entry, chosen[start : start + _EVIDENCE])

    def _add_item(self, entry: Group, chosen: list[tuple[str, ProposalEvidence]]) -> None:
        digests = tuple(sorted(digest for digest, _ in chosen))
        found = entry.candidate
        proposal = Proposal(
            # Nur aus den Belegen gebildet: Eine Wiederholung trägt dieselbe Kennung.
            key=sha256("\x1f".join(digests).encode()).hexdigest(),
            name=found.name,
            evidence=tuple(dict.fromkeys(evidence for _, evidence in chosen)),
            place=found.places[0] if len(found.places) == 1 else "",
            region=found.regions[0] if len(found.regions) == 1 else "",
        )
        try:
            check("vorschlag", proposal_message(proposal))
        except ContractError:
            self.kept[UNFIT] += len(chosen)
            return
        self.items.append(Item(proposal, digests))
        self.sources.update(evidence.source for _, evidence in chosen)


def preview(
    local: LocalDatabase, remote: RemoteDatabase, *, sources: Collection[str] | None = None
) -> Preview:
    """Stellt den Umfang zusammen und überträgt nichts außer der Anmeldung.

    ``sources`` beschränkt auf genannte Quellsysteme.
    """
    target = remote.info()
    collector = _Collector(local.transferred(target.key), sources, _Terms(local.search_terms()))
    declined = local.transferred(target.key, declined=True)
    for entry in local.groups():
        collector.add(entry)
    return Preview(
        target,
        tuple(collector.items),
        tuple(sorted(collector.sources.items())),
        tuple(sorted(collector.kept.items())),
        sum(not declined.isdisjoint(item.findings) for item in collector.items),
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
