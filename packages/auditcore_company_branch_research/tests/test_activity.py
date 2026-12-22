"""Eigene Tätigkeit gegen Erwähnung, Vertrieb und Stellenanzeige."""

from time import process_time

import pytest

from auditcore_company_branch_research import (
    Branch,
    Paragraph,
    activity_intensity,
    innovation_signals,
)
from auditcore_company_branch_research.activity import MAX_CHARS, WEBSITE_STATES, classify

BRANCH = Branch(("Enzyme", "enzymes", "Antikörper"), ("Apotheke",))
WITH_FORMS = Branch(("Enzyme", "Enzymen", "enzymes"))
URL = "https://example.org/technologie"


@pytest.mark.parametrize(
    "text,kind,develops",
    [
        ("Wir entwickeln Enzyme für die Lebensmittelindustrie.", "eigene_taetigkeit", True),
        ("Seit 1990 produzieren wir Antikörper für Labore.", "eigene_taetigkeit", False),
        ("Wir stellen seit Jahren Enzyme in Kassel her.", "eigene_taetigkeit", False),
        ("Das Unternehmen erforscht neue Antikörper am Standort.", "eigene_taetigkeit", True),
        ("Our own research covers enzymes for textiles.", "eigene_taetigkeit", True),
        ("We manufacture enzymes for customers worldwide.", "eigene_taetigkeit", False),
        ("Unsere eigene Herstellung liefert Enzyme nach Maß.", "eigene_taetigkeit", False),
        ("Wir entwickeln und vertreiben Enzyme aus einer Hand.", "eigene_taetigkeit", True),
        ("Wir vertreiben nicht nur, sondern entwickeln auch Enzyme.", "eigene_taetigkeit", True),
        ("Wir beliefern Kunden und wir entwickeln Enzyme.", "eigene_taetigkeit", True),
        ("Mit Enzymen, die wir in Kassel herstellen: Enzyme pur.", "erwaehnung", False),
        ("Wir liefern Enzyme, die wir in Kassel herstellen.", "eigene_taetigkeit", False),
        ("Wir können Enzyme in großen Mengen herstellen.", "eigene_taetigkeit", False),
        ("Diese Enzyme haben wir in Kassel entwickelt.", "eigene_taetigkeit", True),
        ("Die Enzyme wurden von uns in Kassel entwickelt.", "eigene_taetigkeit", True),
        ("These enzymes were developed by us in Kassel.", "eigene_taetigkeit", True),
        ("Wir sind auf die Entwicklung neuer Enzyme spezialisiert.", "erwaehnung", False),
        ("Wir sind spezialisiert auf die Entwicklung neuer Enzyme.", "eigene_taetigkeit", True),
        # Andere handeln, die Aussage ist verneint oder die Einrichtung handelt nicht.
        ("Unsere Kunden entwickeln Enzyme für viele Zwecke.", "erwaehnung", False),
        ("Unsere Enzyme werden von Partnern entwickelt und geprüft.", "erwaehnung", False),
        ("Wir entwickeln keine Enzyme, sondern Software dafür.", "erwaehnung", False),
        ("Unsere Enzyme werden in der Forschung eingesetzt.", "erwaehnung", False),
        ("Enzyme sind Proteine, die Reaktionen beschleunigen.", "erwaehnung", False),
        ("Wir entwickeln Software. Enzyme kennt jeder aus der Schule.", "erwaehnung", False),
        ("Wir vertreiben Enzyme, die in Japan hergestellt werden.", "vertrieb", False),
        ("Wir freuen uns, dass die Beispiel AG neue Enzyme entwickelt.", "erwaehnung", False),
        ("Wir helfen Partnern entwickeln Enzyme für viele Zwecke.", "erwaehnung", False),
        ("Wir entwickeln Software und vertreiben Enzyme aller Marken.", "vertrieb", False),
        ("Wir vertreiben Enzyme namhafter Marken im Fachhandel.", "vertrieb", False),
        ("Wir suchen eine Laborkraft (m/w/d) für Enzyme.", "stellenanzeige", False),
        ("Wir entwickeln Software für Behörden und Verbände.", "ohne_bezug", False),
    ],
)
def test_classes(text: str, kind: str, develops: bool) -> None:
    found = classify(Paragraph(text, URL), BRANCH)
    assert (found.kind, bool(found.research)) == (kind, develops)


def test_job_page() -> None:
    text = "Wir entwickeln Enzyme und freuen uns auf Verstärkung."
    page = "https://example.org/karriere/labor"
    assert classify(Paragraph(text, page), BRANCH).kind == "stellenanzeige"


def test_intensity() -> None:
    own = "Wir entwickeln Enzyme für die Industrie. Das ist der zweite Satz."
    paragraphs = [
        Paragraph(own, URL),
        Paragraph(own.upper(), "https://example.org/zweite"),
        Paragraph("Enzyme", URL),
        Paragraph("Enzyme sind Proteine, die Reaktionen beschleunigen.", URL),
        Paragraph("Unsere Anfahrt führt über die Autobahn.", "https://example.org/kontakt"),
        Paragraph("Wir produzieren Antikörper auch für die Apotheke nebenan.", URL),
    ]
    found = activity_intensity(paragraphs, BRANCH)
    assert (found.wert, found.zaehler, found.nenner) == (0.5, 2, 4)
    assert dict(found.einzelwerte) == {
        "eigene_taetigkeit": 2,
        "vertrieb": 0,
        "stellenanzeige": 0,
        "erwaehnung": 1,
        "ohne_bezug": 1,
        "gelesene_seiten": 2,
    }
    assert found.hinweis == "kleine Fallzahl: 4"
    texts = {entry.auszug: entry.fundstelle for entry in found.belege}
    assert texts["Wir entwickeln Enzyme für die Industrie."] == "Enzyme"
    assert "Antikörper (Ausschlussbegriff: Apotheke)" in texts.values()
    assert activity_intensity(reversed(paragraphs), BRANCH) == found


def test_nothing_read_is_not_zero() -> None:
    found = activity_intensity([], BRANCH)
    assert found.wert is None
    assert found.hinweis == "nicht belegt; Webseite ohne auswertbaren Text"


def test_three_states_of_a_website() -> None:
    for state in ("keine_webseite_bekannt", "nicht_abrufbar"):
        found = activity_intensity([], BRANCH, website=state)
        assert found.wert is None and WEBSITE_STATES[state] in found.hinweis
        assert found.zaehler is None and found.nenner is None
        assert {value for _, value in found.einzelwerte} == {None}
        signal = innovation_signals(BRANCH, website=state)[2]
        assert signal.wert is None and WEBSITE_STATES[state] in signal.hinweis
    page = [Paragraph("Unsere Anfahrt führt über die Autobahn.", URL)]
    read = activity_intensity(page, BRANCH)
    assert read.wert == 0 and "gelesen, nichts gefunden" in read.hinweis
    for state in ("nicht_abrufbar", "offline"):
        with pytest.raises(ValueError, match="Zustand der Webseite"):
            activity_intensity(page, BRANCH, website=state)


def test_long_text_takes_linear_time() -> None:
    """Früher wuchs der Aufwand kubisch: 8.000 Wiederholungen brauchten 18 Sekunden."""
    started = process_time()
    found = classify(Paragraph("wir " * 8000 + "Enzyme", URL), BRANCH)
    hard = "wir " * 4000 + "Enzyme"
    classify(Paragraph(hard, URL), BRANCH)
    assert process_time() - started < 2
    assert found.kind == "ohne_bezug"
    measured = activity_intensity([Paragraph("Enzyme " * MAX_CHARS, URL)], BRANCH)
    assert f"1 Absätze nur bis {MAX_CHARS} Zeichen gelesen" in measured.hinweis


OWN = (
    "Die Muster GmbH entwickelt und produziert Enzyme.",
    "Müller-Bio entwickelt Enzyme für die Industrie.",
    "Seit 1990 entwickelt die Muster GmbH Enzyme für Labore.",
    "Muster GmbH stellt Enzyme in Kassel her.",
    "Bei uns werden Enzyme entwickelt und hergestellt.",
    "Bei uns in Kassel werden seit 1990 neue Enzyme entwickelt und hergestellt.",
    "Enzyme, die bei uns entwickelt und hergestellt werden, sind rein.",
    "Wir sind ein führender Hersteller von Enzymen.",
    "Wir sind Hersteller von Enzymen für Labore.",
    "Seit 1990 sind wir ein Hersteller von Enzymen.",
    "We are a leading manufacturer of enzymes worldwide.",
    "Die Muster GmbH ist ein führender Entwickler von Enzymen.",
    "Diese Enzyme wurden von der Muster GmbH entwickelt.",
    "Die Muster GmbH hat neue Enzyme entwickelt.",
    "Enzyme werden bei der Muster GmbH in Kassel hergestellt.",
    "Bei der Müller-Bio GmbH & Co. KG werden Enzyme hergestellt.",
    "Enzymes are produced by Muster GmbH in Kassel.",
    "Enzymes are developed and sold by us worldwide.",
    "Seit 1990 entwickelt die Muster GmbH neue Enzyme.",
    "Enzyme werden bei uns in Kassel hergestellt.",
    "Bei uns werden Enzyme und Antikörper hergestellt und vertrieben.",
    "Diese Enzyme sind von uns entwickelt und hergestellt worden.",
    "Neue Enzyme, entwickelt von uns für Labore.",
    "Bei uns werden Enzyme geprüft und hergestellt.",
    "Alle Enzyme werden ausschließlich bei uns in Kassel hergestellt.",
    "Seit 1990 haben wir, in enger Zusammenarbeit mit Hochschulen, Enzyme entwickelt.",
)
FOREIGN = (
    "Die Beispiel AG entwickelt und produziert Enzyme.",
    "Die Muster Pharma AG entwickelt Enzyme für Labore.",
    "Muster AG entwickelt Enzyme für viele Labore.",
    "Kunden der Muster GmbH entwickeln Enzyme für Labore.",
    "Kunden von Muster haben neue Enzyme entwickelt.",
    "Die Beispiel AG hat für die Muster GmbH Enzyme entwickelt.",
    "Unser Partner Beispiel AG entwickelt Enzyme für Labore.",
    "Wir sind Händler führender Hersteller von Enzymen.",
    "Wir sind ein Partner führender Hersteller von Enzymen.",
    "Wir vertreten einen führenden Hersteller von Enzymen.",
    "Bei uns werden Enzyme vertrieben und Software entwickelt.",
    "Bei uns finden Sie Enzyme, die in Japan hergestellt werden.",
    "Bei uns werden Enzyme eingesetzt, die von Partnern entwickelt wurden.",
    "Bei uns werden von Partnern entwickelte und hergestellte Enzyme genutzt.",
    "Die Muster GmbH vertreibt Enzyme, die die Beispiel AG entwickelt.",
    "Die Muster GmbH freut sich, dass die Beispiel AG Enzyme entwickelt.",
    "Die Muster GmbH beliefert die Beispiel AG, die Enzyme entwickelt.",
    "Die Muster GmbH entwickelt Software und vertreibt Enzyme.",
    "Die bei uns erhältlichen Enzyme werden in Japan hergestellt.",
    "Bei uns erhältliche Enzyme werden in Japan hergestellt.",
    "Bei uns werden Enzyme verkauft, hergestellt in Japan.",
    "Bei uns werden Enzyme verkauft und in Japan hergestellt.",
    "Bei uns werden Enzyme angeboten, in Japan hergestellt.",
    "Die von uns gelieferten Enzyme werden in Japan hergestellt.",
    "Enzyme, die von uns geliefert und in Japan hergestellt werden.",
    "Enzyme werden bei uns gelagert und in Japan hergestellt.",
    "Enzyme werden von uns aus Japan importiert und dort hergestellt.",
    "Wir haben Enzyme im Angebot, in Japan entwickelt.",
    "Bei uns werden Enzyme zugekauft und Antikörper hergestellt.",
    "Bei uns werden Enzyme eingekauft, geprüft und in Japan hergestellt.",
    "Bei uns werden Enzyme geprüft und hergestellt in Japan.",
    "Bei uns werden Enzyme zugekauft und Verbindungen hergestellt.",
    "Enzyme werden ausschließlich bei uns verkauft und in Japan hergestellt.",
    "Alle ausschließlich bei uns erhältlichen Enzyme werden in Japan hergestellt.",
    "Enzymes sold by us are manufactured in Japan.",
    "Enzyme von Muster werden in Japan hergestellt.",
    "Enzyme von der Muster GmbH werden in Japan hergestellt.",
    "Muster entwickelt Enzyme für die Industrie.",
    "Die Muster gGmbH entwickelt Enzyme für Labore.",
    "Die Muster 2 GmbH entwickelt Enzyme für Labore.",
    "Die Muster GmbH Österreich entwickelt Enzyme für Labore.",
    "Seit 1990 entwickelt die Muster GmbH Österreich Enzyme.",
    "Der Muster GmbH-Partner Beispiel entwickelt Enzyme für Labore.",
    "Muster GmbH-Partner Beispiel entwickelt Enzyme für Labore.",
    "Muster und Beispiel entwickeln Enzyme für Labore.",
    "Muster GmbH und Beispiel AG entwickelt Enzyme für Labore.",
    "Müller-Bio 2 entwickelt Enzyme für Labore.",
    "Die Muster GmbH & Co. KG entwickelt Enzyme für Labore.",
)
NAMES = ("Muster GmbH", "MUELLER-BIO GmbH & Co. KG")


@pytest.mark.parametrize("text", OWN)
def test_own_activity_with_own_name(text: str) -> None:
    assert classify(Paragraph(text, URL), WITH_FORMS, NAMES).kind == "eigene_taetigkeit"


@pytest.mark.parametrize("text", FOREIGN)
def test_other_companies_never_count(text: str) -> None:
    assert classify(Paragraph(text, URL), WITH_FORMS, NAMES).kind != "eigene_taetigkeit"


def test_name_with_leading_legal_form_counts_only_in_full() -> None:
    text = "Die GmbH Muster Bio entwickelt Enzyme für Labore."
    assert classify(Paragraph(text, URL), BRANCH, ("GmbH Muster Bio",)).kind == "eigene_taetigkeit"
    text = "Die GmbH Muster entwickelt Enzyme für Labore."
    assert classify(Paragraph(text, URL), BRANCH, ("GmbH Muster Bio",)).kind == "erwaehnung"


def test_many_terms_and_names_stay_fast() -> None:
    branch = Branch(tuple(f"Fachwort{i}" for i in range(200)) + ("Enzyme",))
    names = tuple(f"Muster {word} GmbH" for word in ("Nord", "Ost", "West", "Mitte", "Bio"))
    text = "Seit 1990 entwickelt die Muster Bio GmbH Enzyme. " + "Weitere Angaben stehen hier. " * 5
    started = process_time()
    for number in range(300):
        found = classify(Paragraph(f"{text}{number}", URL), branch, names)
        assert found.kind == "eigene_taetigkeit"
    # Viele Einrichtungen mit je eigenen Namen, die im Absatz nicht vorkommen.
    for number in range(2000):
        other = tuple(f"{name} {number}" for name in names)
        assert classify(Paragraph(text, URL), BRANCH, other).kind == "erwaehnung"
    # Grenze mit Abstand: Ausgelastete Rechner brauchen ein Mehrfaches der üblichen Zeit.
    assert process_time() - started < 12


def test_own_name_is_optional() -> None:
    page = [Paragraph("Die Muster GmbH entwickelt und produziert Enzyme.", URL)]
    assert activity_intensity(page, BRANCH).wert == 0
    assert activity_intensity(page, BRANCH, own_names=["Muster GmbH"]).wert == 1
    assert innovation_signals(BRANCH, paragraphs=page, own_names=["Muster GmbH"])[2].wert == 1
    with pytest.raises(TypeError, match="Liste"):
        activity_intensity(page, BRANCH, own_names="Muster GmbH")


@pytest.mark.parametrize("word", ["Natur", "Zelle", "Hefe", "Labor", "Industrie"])
def test_everyday_word_is_no_company(word: str) -> None:
    text = f"Die {word} produziert Enzyme in großer Menge."
    assert classify(Paragraph(text, URL), BRANCH, (f"{word} GmbH",)).kind == "erwaehnung"
    own = f"Die {word} GmbH produziert Enzyme in großer Menge."
    assert classify(Paragraph(own, URL), BRANCH, (f"{word} GmbH",)).kind == "eigene_taetigkeit"


def test_short_or_technical_name_needs_the_legal_form() -> None:
    text = "Enzyme entwickelt AB für viele Zwecke."
    assert classify(Paragraph(text, URL), BRANCH, ("AB",)).kind == "erwaehnung"
    generic = "Enzyme produziert Enzyme in jeder lebenden Zelle."
    assert classify(Paragraph(generic, URL), BRANCH, ("Enzyme GmbH",)).kind == "erwaehnung"
