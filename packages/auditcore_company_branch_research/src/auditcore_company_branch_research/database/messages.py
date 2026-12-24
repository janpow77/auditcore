"""Übersetzt Nachrichten des Vertrags in die gemeinsamen Typen und zurück."""

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from urllib.parse import quote

from .contract import ContractError, Fields, check, endpoint
from .model import (
    DATABASE,
    INTERFACE_VERSION,
    Amount,
    BranchHit,
    BranchQuery,
    CheckStep,
    CompanyHit,
    CompanyQuery,
    FieldValue,
    Limitation,
    Origin,
    OtherValue,
    Proposal,
    SourceError,
    SourceRecord,
    SourceState,
    Withheld,
)
from .notes import OWN, TEXTS, UNCLEAR, forbidden, tidy
from .text import foreign, storable

_REPLACED = Limitation(
    "zeichen_ersetzt",
    "Die Firmendatenbank liefert unlesbare Zeichen; sie sind durch \ufffd ersetzt.",
    reduces=False,
)
# Stand eines Treffers der Firmendatenbank, solange keine eigene Entscheidung vorliegt.
IN_DATABASE = "in_firmendatenbank"
_PREFIX = "db|"
# Längste Kennung und längster Quellenname, die der Baustein weitergibt.
_MARK = 300
# Dauerhafte Regeln der Gegenstelle. Sie stehen in jeder Antwort und verhindern das Speichern
# des letzten Stands deshalb nicht.
STANDING = frozenset(("personen_ausgenommen", UNCLEAR, "treffer_begrenzt", "liste_gekuerzt"))


@dataclass(frozen=True)
class Reply:
    """Geprüfter Umschlag einer Antwort."""

    stock: str
    data_as_of: str
    data: object
    limitations: tuple[Limitation, ...]
    cursor: str
    # Der bereinigte Umschlag, wie ihn der letzte Stand speichert.
    page: object
    # Entfernte Einträge mit untersagter Weitergabe; in einer Belegliste fehlt der Schlüssel.
    withheld: tuple[Withheld, ...] = ()


def invalid(text: str) -> SourceError:
    return SourceError("antwort_ungueltig", f"Antwort der Firmendatenbank ungültig: {text}.")


def _check_version(raw: object) -> None:
    """Prüft die Fassung zuerst: Andere Fassungen dürfen anders aufgebaut sein."""
    values = raw if isinstance(raw, dict) else {}
    found = values.get("fassung")
    if values.get("schnittstelle") != DATABASE or not isinstance(found, str):
        raise invalid("keine Schnittstelle einer Firmendatenbank")
    if found.partition(".")[0] != INTERFACE_VERSION.partition(".")[0]:
        shown = found if len(found) <= 10 and found.isascii() and found.isprintable() else "?"
        raise SourceError(
            "fassung_unpassend",
            f"Die Firmendatenbank spricht Fassung {shown} der Schnittstelle, "
            f"der Baustein {INTERFACE_VERSION}. Bitte den älteren Teil aktualisieren.",
        )


def _code(note: Fields) -> str:
    found = note.text("code")
    return found if found in STANDING | OWN else "hinweis_firmendatenbank"


def _said(text: str) -> str:
    return text if text in TEXTS else foreign(text)


def _mark(value: object) -> str:
    """Kennung aus einem ungeprüften Eintrag, leer, wenn sie keine sein kann."""
    return value if isinstance(value, str) and len(value) <= _MARK else ""


def read_withheld(value: Mapping[str, object], stock: str, definition: str) -> Withheld:
    """Nur Schlüssel, Quelle und Kennungen; Namen und Texte bleiben hier zurück."""
    number, source = _mark(value.get("id")), _mark(value.get("quelle"))
    reference = _mark(value.get("original_id"))
    if definition == "belegliste":
        return Withheld("", source, number, reference)
    key = database_key(stock, number) if number else ""
    return Withheld(key, source, _mark(value.get("beleg_id")), reference)


def read_reply(answer: object, definition: str) -> Reply:
    readable = storable(answer)
    _check_version(readable)
    raw = tidy(readable, definition) if isinstance(readable, dict) else readable
    try:
        check("huelle", raw)
        envelope = Fields(raw)
        data = raw["daten"] if isinstance(raw, dict) else None
        check(definition, data)
    except ContractError as exc:
        raise invalid(str(exc)) from None
    # Die Zugangsdaten sind hier schon ausgeschlossen, siehe Transport.request.
    notes = [
        Limitation(_code(n), _said(n.text("text")), n.flag("mindert", True))
        for n in map(Fields, envelope.entries("hinweise"))
    ]
    stock = envelope.text("bestand")
    removed = forbidden(readable, definition) if isinstance(readable, dict) else ()
    return Reply(
        stock=stock,
        data_as_of=envelope.text("datenstand"),
        data=data,
        limitations=(*notes, *(() if readable is answer else (_REPLACED,))),
        cursor=envelope.text("weiter"),
        page=raw,
        withheld=tuple(read_withheld(entry, stock, definition) for entry in removed),
    )


def read_hit(value: object, reply: Reply) -> CompanyHit:
    entry = Fields(value)
    key, name, place = (
        database_key(reply.stock, entry.text("id")),
        entry.text("name"),
        entry.text("ort"),
    )
    region = entry.text("region")
    notes = ("Nur vorgeschlagen, nicht aufgenommen",) if entry.flag("nur_kandidat") else ()
    return CompanyHit(
        key=key,
        name=name,
        origin=Origin(DATABASE, reply.stock, reply.data_as_of),
        names=tuple(dict.fromkeys((name, *entry.texts("weitere_namen")))),
        places=(place,) if place else (),
        regions=(region,) if region else (),
        kind=entry.text("art"),
        status=IN_DATABASE,
        evidence_count=entry.number("belegzahl") or 0,
        notes=(*notes, *map(foreign, entry.texts("hinweise"))),
        keys=(key,),
    )


def read_field(value: object, _: Reply) -> FieldValue:
    entry = Fields(value)
    result, name = entry.text("ergebnis"), entry.text("feld")
    others = (Fields(other) for other in entry.entries("andere_werte"))
    found = entry.optional("wert")
    if found is not None and result == "widerspruechlich":
        raise invalid(f"{name} ist widersprüchlich und hat trotzdem einen Wert")
    return FieldValue(
        field=name,
        value=found,
        result=result,
        source=entry.text("quelle"),
        data_as_of=entry.text("datenstand"),
        independent_sources=entry.number("unabhaengige_quellen"),
        others=tuple(
            OtherValue(o.text("wert"), o.text("quelle"), o.text("datenstand")) for o in others
        ),
        note=entry.text("hinweis"),
    )


def _amount(entry: Fields | None) -> Amount | None:
    if entry is None:
        return None
    return Amount(
        Decimal(entry.text("wert")),
        entry.text("einheit"),
        entry.text("art"),
        entry.flag("gemeinsam"),
    )


def read_record(value: object, _: Reply) -> SourceRecord:
    entry = Fields(value)
    return SourceRecord(
        key=entry.text("id"),
        source=entry.text("quelle"),
        reference=entry.text("original_id"),
        role=entry.text("rolle"),
        name=entry.text("name_in_quelle"),
        title=entry.text("titel"),
        date=entry.text("datum"),
        amount=_amount(entry.child("betrag")),
        url=entry.text("link"),
        data_as_of=entry.text("datenstand"),
        retrieved_at=entry.text("abgerufen"),
        usage=entry.text("nutzung"),
        url_kind=entry.text("link_art"),
        sharing=entry.text("weitergabe"),
    )


def read_branch_hit(value: object, reply: Reply) -> BranchHit:
    entry = Fields(value)
    key, name = database_key(reply.stock, entry.text("id")), entry.text("name")
    others = (database_key(reply.stock, number) for number in entry.texts("weitere_ids"))
    return BranchHit(
        key=key,
        name=name,
        origin=Origin(DATABASE, reply.stock, reply.data_as_of),
        group=int(entry.text("gruppe")),
        group_name=entry.text("gruppe_name"),
        certainty=entry.text("stand"),
        basis=entry.text("herkunft"),
        basis_name=entry.text("herkunft_name"),
        unit=entry.text("stelle"),
        place=entry.text("ort"),
        district=entry.text("kreis"),
        place_basis=entry.text("ortsbezug"),
        segment=entry.text("segment"),
        system=entry.text("system"),
        code=entry.text("code"),
        title=entry.text("titel"),
        level=entry.text("stufe"),
        reason=entry.text("begruendung"),
        excerpt=entry.text("textstelle"),
        source=entry.text("quelle"),
        sharing=entry.text("weitergabe"),
        record=entry.text("beleg_id"),
        reference=entry.text("original_id"),
        url=entry.text("link"),
        url_kind=entry.text("link_art"),
        data_as_of=entry.text("datenstand"),
        usage=entry.text("nutzung"),
        website=entry.text("webadresse"),
        status=entry.text("status"),
        kind=entry.text("art"),
        note=entry.text("hinweis"),
        more_reasons=entry.texts("weitere_gruende"),
        names=tuple(dict.fromkeys((name, *entry.texts("weitere_namen")))),
        keys=tuple(dict.fromkeys((key, *others))),
    )


def read_step(value: object, _: Reply) -> CheckStep:
    entry = Fields(value)
    return CheckStep(
        field=entry.text("feld"),
        result=entry.text("ergebnis"),
        rule=entry.text("regel"),
        value=entry.text("wert"),
        source=entry.text("quelle"),
        reference=entry.text("original_id"),
        data_as_of=entry.text("datenstand"),
        decision=entry.text("entscheidung"),
        at=entry.text("zeitpunkt"),
        rules_version=entry.text("rasterfassung"),
    )


def read_state(value: object, _: Reply) -> SourceState:
    entry = Fields(value)
    return SourceState(
        key=entry.text("id"),
        name=entry.text("name"),
        state=entry.text("zustand"),
        data_as_of=entry.text("datenstand"),
        retrieved_at=entry.text("abgerufen"),
        rows=entry.number("zeilen"),
        usage=entry.text("nutzung"),
        note=entry.text("hinweis"),
    )


def database_key(stock: str, number: str) -> str:
    return f"{_PREFIX}{stock}|{number}"


def is_database_key(key: str) -> bool:
    """Gehört der Schlüssel zu einer Firmendatenbank?"""
    return key.startswith(_PREFIX)


def proposal_message(proposal: Proposal) -> dict[str, object]:
    """Vorschlag im Format des Vertrags; leere Angaben entfallen."""

    def filled(**values: str) -> dict[str, object]:
        return {key: value for key, value in values.items() if value}

    evidence = [
        filled(quelle=e.source, original_id=e.reference, link=e.url, datenstand=e.data_as_of)
        for e in proposal.evidence
    ]
    head = filled(id=proposal.key, name=proposal.name, ort=proposal.place, region=proposal.region)
    return {**head, "belege": evidence}


def search_message(query: CompanyQuery) -> dict[str, object]:
    values = {
        "text": query.text,
        "ort": query.place,
        "region": query.region,
        "kennung": query.identifier,
        "kennung_art": query.identifier_kind,
    }
    return {key: value.strip() for key, value in values.items() if value.strip()}


def branch_message(query: BranchQuery) -> dict[str, object]:
    values = {
        "suche": query.text,
        "bundesland": query.state,
        "kreis": query.district,
        "mindeststand": query.minimum,
    }
    return {key: value.strip() for key, value in values.items() if value.strip()}


def values_of(reply: Reply) -> list[object]:
    return reply.data if isinstance(reply.data, list) else []


def same_stock(reply: Reply, stock: str) -> None:
    if stock and reply.stock != stock:
        raise SourceError(
            "andere_firmendatenbank",
            "Die Firma stammt aus einer anderen Firmendatenbank als der verknüpften.",
        )


def path_of(name: str, key: str) -> tuple[str, str]:
    """Pfad eines Endpunkts für eine Firma und die Kennung ihres Bestands."""
    stock, _, number = key.removeprefix(_PREFIX).partition("|")
    if not is_database_key(key) or not number:
        raise ValueError("Kein Schlüssel einer Firmendatenbank.")
    return str(endpoint(name)["pfad"]).replace("{id}", quote(number, safe="")), stock
