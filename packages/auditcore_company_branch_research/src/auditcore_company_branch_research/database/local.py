"""Eigene Funde, Suchläufe und Entscheidungen in der lokalen Datenbank."""

import json
from collections.abc import Iterable, Mapping, Sequence
from contextlib import nullcontext
from dataclasses import asdict
from pathlib import Path

from ..decisions import KeyIndex, Mark, split_name
from .file import LocalFile, now
from .findings import (
    Finding,
    Group,
    Row,
    field_values,
    matching,
    pack,
    stands,
    to_hit,
)
from .forget import Numbers, forget, stored_numbers
from .gaps import NOT_STORED, Unsaved
from .model import (
    DIRECT,
    LOCAL,
    Answer,
    CheckStep,
    Company,
    CompanyHit,
    CompanyQuery,
    Limitation,
    Origin,
    Proposal,
    Receipt,
    SourceRecord,
    SourceState,
)
from .records import proposal_rows, record
from .tables import (
    DECISIONS,
    Decision,
    conditions,
    decisions,
    groups,
    in_memory,
    load,
    load_by,
    related,
    save_delivery,
    stored_keys,
    without_words,
)
from .text import storable

_NOT_CHECKED = Limitation(
    "nicht_geprueft",
    "Eigene Funde haben das Analyseraster der Firmendatenbank nicht durchlaufen.",
    reduces=False,
)
_WITHOUT_WORDS = Limitation(
    "suchtext_ohne_woerter",
    "Der Suchtext enthält keine Wörter, eigene Funde sind nicht durchsucht.",
)


def _origin(findings: Iterable[Finding]) -> Origin:
    return Origin(LOCAL, retrieved_at=max((f.last_at for f in findings), default=""))


class LocalDatabase:
    """Lokale Datenbank am übergebenen Pfad; enthält nur Gefundenes und Eigenes.

    ``ranking`` nennt je Feld (firmenname, ort, region, webseite) die Quellsysteme vom
    höchsten zum niedrigsten Rang. Ohne Angabe entscheidet nur der Datenstand.
    """

    def __init__(
        self,
        path: Path,
        *,
        ranking: Mapping[str, Sequence[str]] | None = None,
        timeout: float = 10.0,
    ) -> None:
        self.file = LocalFile(path, timeout=timeout)
        self._ranking = dict(ranking or {})
        self.unsaved = Unsaved()

    def save_rows(self, rows: Iterable[Row], states: Iterable[SourceState] = ()) -> tuple[str, ...]:
        """Speichert Registerzeilen und Quellenstände; liefert die Kennungen der Zeilen.

        Eine unlesbare Zeile bricht ab, bevor etwas gespeichert ist.
        """
        known = tuple(states)
        dates = stands(known)
        return self.save_findings(
            [Finding.of(row, dates.get(str(row.get("Quellsystem")), "")) for row in rows], known
        )

    def save_findings(
        self, findings: Iterable[Finding], states: Sequence[SourceState] = ()
    ) -> tuple[str, ...]:
        """Speichert geprüfte Zeilen.

        Eine geänderte Fassung mit derselben Satz_ID ersetzt die frühere in der Anzeige, die
        frühere bleibt gespeichert. Fehlt eine Zeile in einer Lieferung, bleibt sie gültig.
        """
        entries = {entry.digest: entry for entry in findings}
        self.unsaved.expect(entries.values(), states)
        with self.file.write() as link:
            # Erst mit der Sperre, damit die Zeiten der Reihenfolge des Schreibens folgen.
            at = now()
            save_delivery(link, entries.values(), at)
            link.executemany(
                "INSERT INTO source_state (recorded_at, key, name, state, data_as_of, "
                "retrieved_at, rows, usage, note) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [(at, *asdict(storable(state)).values()) for state in states],
            )
        self.unsaved.saved(entries, states)
        return tuple(entries)

    def save_run(
        self, query: CompanyQuery, mode: str, version: str, answer: Answer[tuple[CompanyHit, ...]]
    ) -> int:
        """Hält einen Suchlauf mit Anfrage, Treffern und Einschränkungen fest."""
        with self.file.write() as link:
            run = link.execute(
                "INSERT INTO search_run (finished_at, programme_version, mode, query, complete, "
                "origins, limitations) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    now(),
                    version,
                    mode,
                    storable(pack(asdict(query))),
                    answer.complete,
                    storable(pack([asdict(origin) for origin in answer.origins])),
                    storable(pack([asdict(entry) for entry in answer.limitations])),
                ),
            ).lastrowid
            link.executemany(
                "INSERT INTO run_hit (run_id, position, keys, snapshot) VALUES (?, ?, ?, ?)",
                [
                    (run, position, storable(pack(hit.keys)), storable(pack(asdict(hit))))
                    for position, hit in enumerate(answer.data, 1)
                ],
            )
        return int(run or 0)

    def save_state(self, request: str, pages: Sequence[object], at: str) -> None:
        """Ersetzt den letzten Stand der Firmendatenbank für diese Anfrage."""
        with self.file.write() as link:
            link.execute(
                "INSERT INTO last_state (request, saved_at, pages) VALUES (?, ?, ?) "
                "ON CONFLICT (request) DO UPDATE SET saved_at = excluded.saved_at, "
                "pages = excluded.pages",
                (storable(request), at, storable(pack(pages))),
            )

    def load_state(self, request: str) -> tuple[str, list[object]] | None:
        """Letzter Stand der Firmendatenbank für diese Anfrage mit seinem Zeitpunkt."""
        with self.file.read() as link:
            found = link.execute(
                "SELECT saved_at, pages FROM last_state WHERE request = ?", (storable(request),)
            ).fetchone()
        return (str(found[0]), list(json.loads(found[1]))) if found else None

    def expire_states(self, before: str) -> dict[str, str]:
        """Löscht Stände der Firmendatenbank, die vor ``before`` abgerufen wurden."""
        with self.file.read() as link:
            query = "SELECT request, saved_at FROM last_state WHERE saved_at < ?"
            found = dict(link.execute(query, (before,)).fetchall())
        if found:
            with self.file.write() as link:
                link.execute("DELETE FROM last_state WHERE saved_at < ?", (before,))
        return found

    def state_numbers(self, stock: str, before: str) -> Numbers:
        """Firmen und Belege dieser Firmendatenbank, die lokal gespeichert sind."""
        with self.file.read() as link:
            return stored_numbers(link, stock, before)

    def forget_numbers(self, stock: str, gone: Numbers) -> None:
        """Entfernt Firmen und Belege, welche die Firmendatenbank nicht mehr ausgibt."""
        with self.file.write() as link:
            forget(link, stock, gone)

    def runs(self) -> tuple[dict[str, object], ...]:
        """Suchläufe mit Anfrage, Trefferzahl und Einschränkungen, der jüngste zuerst."""
        with self.file.read() as link:
            found = link.execute(
                "SELECT id, finished_at, programme_version, mode, query, complete, origins, "
                "limitations, (SELECT count(*) FROM run_hit WHERE run_id = search_run.id) "
                "FROM search_run ORDER BY id DESC"
            ).fetchall()
        return tuple(
            {
                "id": number,
                "finished_at": at,
                "programme_version": version,
                "mode": mode,
                "query": json.loads(query),
                "complete": bool(complete),
                "origins": json.loads(origins),
                "limitations": json.loads(limitations),
                "hits": hits,
            }
            for number, at, version, mode, query, complete, origins, limitations, hits in found
        )

    def known_keys(self) -> tuple[tuple[str, ...], ...]:
        """Schlüssel aller Treffer früherer Läufe, für ``previous`` in group_candidates."""
        with self.file.read() as link:
            return stored_keys(link)

    def decide(
        self, hit: CompanyHit, status: str, *, decided_by: str = "", reason: str = ""
    ) -> Decision:
        """Speichert eine Entscheidung: aufgenommen, abgelehnt, zurueckgestellt oder offen.

        Frühere Entscheidungen bleiben erhalten, die jüngste gilt.
        """
        if status not in DECISIONS:
            raise ValueError("Entscheidung ist " + ", ".join(DECISIONS) + ".")
        hit, decided_by, reason = storable((hit, decided_by, reason))
        for mark in hit.evidence:
            Mark.read(mark)
        keys = tuple(dict.fromkeys((hit.key, *hit.keys)))
        lists = (keys, hit.names or (hit.name,), hit.places, hit.evidence)
        with self.file.write() as link:
            link.execute(
                "INSERT INTO decision (key, status, decided_at, decided_by, reason, keys, names, "
                "places, evidence) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (hit.key, status, now(), decided_by, reason, *map(pack, lists)),
            )
            return decisions(link)[hit.key]

    def decisions(self) -> dict[str, Decision]:
        """Geltende Entscheidung je Schlüssel."""
        with self.file.read() as link:
            return decisions(link)

    def search(
        self,
        query: CompanyQuery,
        *,
        include: Iterable[str] = (),
        previous: tuple[tuple[str, ...], ...] | None = None,
        fetched: Iterable[Finding] = (),
        unsaved: bool = False,
    ) -> Answer[tuple[CompanyHit, ...]]:
        """Sucht in eigenen Funden.

        ``include`` nennt Zeilen aus save_rows, die unabhängig vom Suchtext dazugehören.
        ``previous`` ersetzt die Schlüssel früherer Läufe. ``fetched`` sind eben gespeicherte
        Zeilen; sie gehören dazu und werden nicht noch einmal ausgelesen.
        Mit ``unsaved`` ließen sie sich nicht speichern. Dann gilt für diese Antwort eine Kopie
        im Arbeitsspeicher, die sie nach denselben Regeln aufnimmt.
        """
        query = storable(query)
        known = {entry.digest: entry for entry in fetched}
        where, values = conditions(query)
        at = now()
        with (
            self.file.read() as stored,
            in_memory(stored, known.values(), at) if unsaved else nullcontext(stored) as link,
        ):
            found = load(link, where, values) + load_by(link, "digest", {*include, *known})
            wanted = {entry.digest for entry in found}
            rows = related(link, found)
            for finding in rows:
                same = known.get(finding.digest)
                # Inzwischen kann ein anderer Lauf andere Treffergründe gespeichert haben.
                if same and same.hits == finding.hits:
                    finding.reuse(same.item)
            matched = groups(link, rows, previous)
        hits = []
        for entry in matched:
            new = unsaved and all(f.first_at == at for f in entry.findings)
            hit = matching(to_hit(entry, DIRECT if new else LOCAL), query)
            if hit and not wanted.isdisjoint(f.digest for f in entry.findings):
                hits.append(hit)
        limits = [_NOT_CHECKED, *((_WITHOUT_WORDS,) if without_words(query) else ())]
        if not unsaved:
            limits += [*self.file.obstacle(), *self.unsaved.matching(query.text)]
        if len(hits) > query.limit:
            limits.append(
                Limitation("treffer_begrenzt", f"{len(hits)} eigene Funde, Höchstzahl erreicht.")
            )
        return Answer(tuple(hits[: query.limit]), (_origin(found),), tuple(limits))

    def groups(self) -> list[Group]:
        """Alle eigenen Funde je Einrichtung mit ihren Zeilen."""
        with self.file.read() as link:
            return groups(link, load(link))

    def _group(self, key: str) -> Group | None:
        """Findet eine Einrichtung auch, wenn ihr Hauptschlüssel inzwischen wechselte."""
        named = split_name(key)
        column = "name_key" if named else "organisation_key"
        with self.file.read() as link:
            rows = load_by(link, column, [named[0] if named else key])
            known = groups(link, related(link, rows), ())
        index = KeyIndex()
        for entry in known:
            if key in entry.candidate.keys:
                return entry
            index.add(entry.candidate.keys)
        found = index.find((key,), {named[0]: [named[1]]}) if named else []
        # Kommen mehrere in Frage, wird keine geraten.
        return known[found[0]] if len(found) == 1 else None

    def _limits(self, key: str, entry: Group | None) -> tuple[Limitation, ...]:
        """Ein unbekannter Schlüssel heißt nie „keine Firma“: Er stammt aus einem Treffer."""
        limits = (_NOT_CHECKED, *self.file.obstacle())
        if entry is None:
            return *limits, *(self.unsaved.about(key) or (NOT_STORED,))
        notes = (Limitation("andere_fassung", f"{n}.", reduces=False) for n in entry.notes)
        return *limits, *notes, *self.unsaved.about(key, entry.findings)

    def company(self, key: str) -> Answer[Company | None]:
        """Firma mit den Werten aus eigenen Funden."""
        entry = self._group(key)
        if entry is None:
            return Answer(None, (_origin(()),), self._limits(key, None))
        fields = field_values(entry.findings, self._ranking)
        found = Company(entry.candidate.key, entry.candidate.name, fields, candidate_only=True)
        return Answer(found, (_origin(entry.findings),), self._limits(key, entry))

    def records(self, key: str) -> Answer[tuple[SourceRecord, ...]]:
        """Belege aus eigenen Funden. Beträge stehen nur in der Originalzeile."""
        entry = self._group(key)
        findings = entry.findings if entry else ()
        return Answer(tuple(map(record, findings)), (_origin(findings),), self._limits(key, entry))

    def rows(self, key: str) -> tuple[dict[str, object], ...]:
        """Vollständige Originalzeilen einer Einrichtung."""
        entry = self._group(key)
        return tuple(finding.row() for finding in entry.findings) if entry else ()

    def checks(self, key: str) -> Answer[tuple[CheckStep, ...]]:
        """Eigene Entscheidungen; das Analyseraster läuft nur in der Firmendatenbank."""
        steps = [CheckStep("analyseraster", "noch_nicht_gelaufen")]
        with self.file.read() as link:
            rows = link.execute(
                "SELECT status, reason, decided_at, keys FROM decision ORDER BY id"
            ).fetchall()
        steps += [
            CheckStep("entscheidung_des_nutzers", status, rule=reason, decision="einzeln", at=at)
            for status, reason, at, keys in rows
            if key in json.loads(keys)
        ]
        limits = (_NOT_CHECKED, *self.file.obstacle(), *self.unsaved.about(key))
        return Answer(tuple(steps), (_origin(()),), limits)

    def source_states(self) -> Answer[tuple[SourceState, ...]]:
        """Letzter bekannter Stand je direkt abgerufener Quelle."""
        with self.file.read() as link:
            found = link.execute(
                "SELECT key, name, state, data_as_of, retrieved_at, rows, usage, note "
                "FROM source_state WHERE id IN (SELECT max(id) FROM source_state GROUP BY key) "
                "ORDER BY key"
            ).fetchall()
        limits = (*self.file.obstacle(), *self.unsaved.states())
        return Answer(tuple(SourceState(*row) for row in found), (_origin(()),), limits)

    def propose(self, proposals: Sequence[Proposal]) -> Answer[tuple[Receipt, ...]]:
        """Nimmt Vorschläge als eigene Funde auf; nichts verlässt den Rechner."""
        rows = {proposal.key: proposal_rows(proposal) for proposal in proposals}
        digests = {key: {Finding.of(row).digest for row in own} for key, own in rows.items()}
        with self.file.read() as link:
            known = {e.digest for e in load_by(link, "digest", set().union(*digests.values()))}
        self.save_rows(row for own in rows.values() for row in own)
        receipts = tuple(
            Receipt(key, "bekannt" if own <= known else "angenommen")
            for key, own in digests.items()
        )
        return Answer(receipts, (_origin(()),), (_NOT_CHECKED,))

    def transferred(self, target: str, *, declined: bool = False) -> set[str]:
        """Belege, die diese Firmendatenbank angenommen oder, mit declined, abgelehnt hat."""
        with self.file.read() as link:
            found = link.execute(
                "SELECT evidence FROM transfer WHERE target = ? AND (result = 'abgelehnt') = ?",
                (target, declined),
            )
            return {digest for (digest,) in found}

    def search_values(self) -> tuple[set[str], set[str]]:
        """Suchangaben aller Suchläufe und getrennt davon die Arten der gesuchten Kennungen."""
        with self.file.read() as link:
            rows = link.execute("SELECT DISTINCT query FROM search_run").fetchall()
        queries = [json.loads(query) for (query,) in rows]
        names = ("text", "place", "region", "identifier")
        values = {str(query[name]) for query in queries for name in names}
        return values, {str(query["identifier_kind"]) for query in queries}

    def save_transfer(
        self, target: str, sent: Iterable[tuple[Proposal, Receipt, Sequence[str]]]
    ) -> None:
        """Hält Quittungen je Beleg fest; nach einer Ablehnung zählt die spätere Antwort."""
        at = now()
        with self.file.write() as link:
            link.executemany(
                "INSERT INTO transfer (target, evidence, proposal, sent_at, result, note) "
                "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (target, evidence) DO UPDATE SET "
                "proposal = excluded.proposal, sent_at = excluded.sent_at, "
                "result = excluded.result, note = excluded.note WHERE result = 'abgelehnt'",
                [
                    (target, digest, proposal.key, at, receipt.result, receipt.note)
                    for proposal, receipt, digests in sent
                    for digest in digests
                ],
            )
