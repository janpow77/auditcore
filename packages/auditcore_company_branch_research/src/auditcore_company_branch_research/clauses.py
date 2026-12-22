"""Wer handelt im Satz? Feste Wortregeln für Deutsch und Englisch, ohne Sprachmodell."""

import re
from dataclasses import dataclass

from .core import _words
from .self_reference import replace_own_names

# Längere Teilsätze werden zerlegt, damit der Aufwand nur linear mit der Textlänge wächst.
MAX_CLAUSE_WORDS = 60
_SPLIT = re.compile(
    r"[,;:()–—]|\s-\s|\b(?=(?:dass|und wir|aber wir|denn wir|and we|but we|that|which|who)\b)",
    re.IGNORECASE,
)
_NOT_ONLY = re.compile(r"\b(?:nicht nur|not only)\b", re.IGNORECASE)
_SUBORDINATE = re.compile(
    r"(?:(?:in|mit|aus|von|for|by|with) )?(?:dass|weil|wenn|da|ob|damit|die|der|das|den|dem|"
    r"denen|deren|dessen|welche\w*|waehrend|wo|wobei|womit|sodass|that|which|whom|who|whose|"
    r"where|because|if|when|while)\b"
)
_WE = re.compile(r"wir|we")
_OUR = re.compile(r"unsere?[mnrs]?|our")
# Die Einrichtung spricht von sich in der dritten Person.
_SELF = re.compile(
    r"\b(?:(?:das|unser|the|our) (?:unternehmen|company|team)|unsere (?:firma|forscher\w*|"
    r"entwickler\w*|wissenschaftler\w*)|our (?:scientists|researchers|engineers))$"
)
_FINITE_WE = re.compile(
    r"(?P<research>(?:er)?forschen|(?:weiter)?entwickeln|research|develop|developed)|"
    r"(?:produzieren|fertigen|zuechten|sequenzieren|synthetisieren|kultivieren|fermentieren|"
    r"isolieren|charakterisieren|analysieren|herstellen|manufacture[d]?|produce[d]?|"
    r"sequence[d]?|synthesi[sz]e[d]?|cultivate[d]?|characteri[sz]e[d]?|analy[sz]e[d]?)"
)
_FINITE_THIRD = re.compile(
    r"(?P<research>(?:er)?forscht?(?:en)?|(?:weiter)?entwickel[nt]|develops?|researches)|"
    r"(?:produzier|fertig|zuecht|sequenzier|synthetisier|kultivier|fermentier|isolier|"
    r"charakterisier|analysier)(?:t|en)|(?:manufactur|produc|sequenc|synthesi[sz]|cultivat|"
    r"characteri[sz]|analy[sz])es?"
)
_PARTICIPLE = re.compile(
    r"(?P<research>(?:er|ge)forscht|(?:weiter)?entwickelt|develop(?:ed|ing)|research(?:ed|ing))|"
    r"hergestellt|produziert|gefertigt|gezuechtet|sequenziert|synthetisiert|kultiviert|"
    r"fermentiert|isoliert|charakterisiert|analysiert|(?:manufactur|produc|sequenc|synthesi[sz]|"
    r"cultivat|characteri[sz]|analy[sz])(?:ed|ing)"
)
_HAVE = re.compile(r"haben|hat|have|has|are|is|been")
_MODAL = re.compile(r"koennen|kann|wollen|will|moechten|werden|wird|can|must|muessen")
_NOUN = re.compile(
    r"(?P<research>(?:auftrags)?forschung|(?:weiter)?entwicklung|research|development)|"
    r"(?:auftrags)?(?:produktion|herstellung|fertigung)|production|manufactur(?:e|ing)"
)
_PURSUE = re.compile(
    r"betreib\w*|spezialisiert|fokussier\w*|konzentrier\w*|focus\w*|speciali[sz]e\w*|engaged"
)
_ADVERB = re.compile(r"\w+ly|also|auch|selbst|heute|hier|zudem|now|both")
_TRADE = re.compile(
    r"vertreib\w*|vertrieben|verkauf\w*|liefer\w*|handeln|sell|sells|distribut\w*|supply"
)
_JOIN = re.compile(r",|und|sowie|oder|sondern|auch|and|or|but|also")
_OTHER = re.compile(
    r"kunde\w*|partner\w*|lieferant\w*|hersteller\w*|customers?|clients?|suppliers?|"
    r"manufacturers?|partners?"
)
_BECOME = re.compile(r"w(?:e|u)rden?|wird|worden")
_FILLING = re.compile(r",|und|sowie|oder|auch|selbst|heute|\d+|jahren|bereits|eigens")
# Mittelwörter anderer Handlungen: verkauft, geliefert, eingesetzt, angeboten.
_DONE = re.compile(r"(?:ge|ver|be|er|ent|ein|an|auf|aus|ab|zu|vor|unter)\w+(?:t|en)|\w+iert")
_ONLY = re.compile(r"ausschliesslich|nur|direkt|vollstaendig|komplett|auch|heute|selbst")
_MAKER = re.compile(
    r"(?P<research>entwickler|developers?)|hersteller|produzent(?:en)?|manufacturers?|producers?"
)
# Zwischen „wir sind“ und „Hersteller“ stehen nur diese Wörter. „Wir sind Händler führender
# Hersteller“ zählt dadurch nicht.
_DESCRIBING = re.compile(
    r"ein|eine[rsmn]?|der|die|the|an?|one|of|seit|since|\d+|jahren|years|auch|also|heute|"
    r"weltweit|global|world|(?:fuehrend|gross|groesst|klein|mittelstaendisch|international|"
    r"unabhaengig|innovativ|deutsch|europaeisch|hessisch|spezialisiert|erfahren|renommiert|"
    r"etabliert|bedeutend|jung|einzig)\w*|leading|largest|independent|international|german|"
    r"european|innovative|speciali[sz]ed"
)
_NOT = re.compile(r"nicht|kein\w*|weder|not|no|never")


@dataclass(frozen=True)
class Clause:
    """Ein Teilsatz; ``lead`` sind die Wörter, auf die sich ein Nebensatz bezieht."""

    words: list[str]
    lead: tuple[str, ...] = ()
    subordinate: bool = False


def clauses(sentence: str) -> list[Clause]:
    """Teilsätze als Wortlisten. Aufzählungen bleiben beim Hauptsatz, Nebensätze nicht."""
    result: list[Clause] = []
    main: list[str] = []
    for raw in _SPLIT.split(_NOT_ONLY.sub(" ", sentence)):
        words = _words(raw).split()
        if not words:
            continue
        if _SUBORDINATE.match(" ".join(words[:2])):
            result.append(Clause(words, tuple(main[-4:]), True))
        elif main and not any(_WE.fullmatch(word) for word in words):
            # Das Komma zählt wie ein Bindewort: „entwickeln, produzieren und vertreiben“.
            main += [",", *words]
        else:
            main = list(words)
            result.append(Clause(main))
    size = MAX_CLAUSE_WORDS
    return [
        Clause(clause.words[i : i + size], clause.lead, clause.subordinate)
        for clause in result
        for i in range(0, len(clause.words), size)
    ]


def _plain(words: list[str]) -> bool:
    """Nur Ort, Zeit, Bindewörter und Tätigkeiten: „in Kassel entwickelt und“."""
    k = 0
    while k < len(words):
        if words[k] in ("in", "im", "am", "an", "seit"):
            k += 2
        elif _FILLING.fullmatch(words[k]) or _PARTICIPLE.fullmatch(words[k]):
            k += 1
        else:
            return False
    return True


def _verb_end(words: list[str], i: int) -> bool:
    """Steht die Tätigkeit am Satzende und gehört zu keiner anderen Handlung davor?

    „Bei uns werden Enzyme verkauft und in Japan hergestellt“ beschreibt keine Herstellung.
    """
    tail = words[i + 1 :]
    if tail and not _JOIN.fullmatch(tail[0]) and tail[0] != "worden":
        return False
    # Direkt mit „und“ verbunden handelt derselbe: „geprüft und hergestellt“.
    return not any(
        _JOIN.fullmatch(words[n + 1])
        and _DONE.fullmatch(words[n])
        and not _PARTICIPLE.fullmatch(words[n])
        and words[n + 1 : i] != ["und"]
        for n in range(i - 1)
    )


def _agent(words: list[str], k: int, i: int) -> bool:
    """Handelt „bei uns“ oder „von uns“ an Stelle ``k`` in der Tätigkeit an Stelle ``i``?"""
    if i < k:
        return words[k] != "bei" and all(_BECOME.fullmatch(w) for w in words[i + 1 : k])
    between = words[k + 2 : i]
    become = next((n for n, word in enumerate(between) if _BECOME.fullmatch(word)), None)
    leading = k == 0 and become is not None and become <= 3 and _plain(between[:become])
    front = k - 1
    while front > 0 and _ONLY.fullmatch(words[front]):
        front -= 1
    if leading or (front >= 0 and _BECOME.fullmatch(words[front])):
        others = {"von", "durch"} & {*words[:k], *words[k + 1 :]}
        return not others and _verb_end(words, i)
    ending = words[i + 1 :]
    closed = bool(ending) and bool(_BECOME.fullmatch(ending[-1])) and _plain(ending[:-1])
    return closed and _plain(between)


def _passive(words: list[str], i: int) -> bool:
    """„von uns entwickelt“ und „bei uns werden … entwickelt“, nicht „Kunden von uns“."""
    for k in range(len(words) - 1):
        if words[k] not in ("von", "durch", "bei") or words[k + 1] != "uns":
            continue
        if not (k and _OTHER.fullmatch(words[k - 1])) and _agent(words, k, i):
            return True
    end = next((k for k in range(i, min(i + 6, len(words) - 1)) if words[k] == "by"), None)
    return (
        end is not None
        and words[end + 1] == "us"
        and all(_JOIN.fullmatch(w) or w.endswith("ed") or w == "sold" for w in words[i:end])
    )


def _by_us(words: list[str], i: int) -> bool:
    """„von uns entwickelt“, „wir haben … entwickelt“, „we are developing“."""
    if _passive(words, i):
        return True
    before = words[:i]
    if not any(_WE.fullmatch(word) for word in before) and not _SELF.search(" ".join(before[:2])):
        return False
    # „Wir haben Enzyme im Angebot, in Japan entwickelt“ meint einen anderen Hersteller.
    # Der Einschub „haben wir, in Zusammenarbeit mit …, entwickelt“ steht direkt hinter „wir“.
    if any(
        a not in ("wir", "we") and comma == "," and b in ("in", "im", "aus", "von")
        for a, comma, b in zip(before, before[1:], before[2:], strict=False)
    ):
        return False
    # Deutsch steht das Partizip am Ende, Englisch unmittelbar hinter dem Hilfsverb.
    joined = any(_HAVE.fullmatch(word) for word in before[-2:])
    return joined or i >= len(words) - 2 and any(word in ("haben", "hat") for word in before)


def _finite(words: list[str], i: int, subordinate: bool) -> bool:
    """Ist das Verb an dieser Stelle eine Aussage über „wir“?"""
    if i + 1 < len(words) and words[i + 1] == "wir":
        return True
    subject = max((k for k, word in enumerate(words[:i]) if _WE.fullmatch(word)), default=-1)
    if subject < 0:
        return False
    between = words[subject + 1 : i]
    if all(_ADVERB.fullmatch(word) for word in between) or _JOIN.fullmatch(between[-1]):
        return True
    # „Wir können Enzyme herstellen“ und „…, die wir in Kassel herstellen“.
    modal = any(_MODAL.fullmatch(word) for word in between[:2]) and between[-1] != "zu"
    return i == len(words) - 1 and (modal or subordinate)


def _separable(words: list[str], i: int) -> bool:
    """„Wir stellen … her“."""
    return words[i] in ("stellen", "stellt") and "her" in words[i + 1 :]


def _third(words: list[str], i: int) -> bool:
    if words[i + 1 : i + 3] == ["unser", "unternehmen"]:
        return True
    start = max(0, i - 4)
    return any(_SELF.search(" ".join(words[start:k])) for k in range(max(1, i - 2), i + 1))


def _noun(words: list[str], i: int) -> bool:
    """„Unsere Forschung …“ oder „Wir sind spezialisiert auf die Entwicklung …“."""
    near = words[max(0, i - (3 if words[i - 1] == "house" else 2)) : i]
    if any(_OUR.fullmatch(w) for w in near) and not any(_OTHER.fullmatch(w) for w in near):
        return True
    wide = words[max(0, i - 8) : i]
    return any(_PURSUE.fullmatch(w) for w in wide) and any(_WE.fullmatch(w) for w in words[:i])


def _maker(words: list[str], i: int) -> bool:
    """„Wir sind ein führender Hersteller von …“."""
    k = i - 1
    while k > 0 and _DESCRIBING.fullmatch(words[k]):
        k -= 1
    if k > 1 and words[k] == "wir":
        return words[k - 1] == "sind"
    if k < 1 or words[k] not in ("sind", "ist", "are", "is"):
        return False
    return bool(_WE.fullmatch(words[k - 1]) or _SELF.search(" ".join(words[max(0, k - 2) : k])))


_CHECKS = (
    (_FINITE_THIRD, _third),
    (_PARTICIPLE, _by_us),
    (_NOUN, _noun),
    (_MAKER, _maker),
)


def _activity(clause: Clause, i: int) -> tuple[bool, bool]:
    """Beschreibt das Wort eine eigene Tätigkeit, und ist es Forschung oder Entwicklung?"""
    words = clause.words
    word = words[i]
    finite = _FINITE_WE.fullmatch(word)
    if finite and _finite(words, i, clause.subordinate):
        return True, bool(finite["research"])
    for pattern, check in _CHECKS:
        match = pattern.fullmatch(word)
        if match and check(words, i):
            return True, bool(match["research"])
    own = _separable(words, i) and (_finite(words, i, clause.subordinate) or _third(words, i))
    return own, False


def _after_trade(words: list[str], i: int) -> int:
    """„Bei uns werden Enzyme vertrieben und Software entwickelt“ meint nur die Software."""
    sold = max((k for k in range(i) if _TRADE.fullmatch(words[k])), default=-1)
    return sold + 1 if any(not _JOIN.fullmatch(word) for word in words[sold + 1 : i]) else 0


def _scope(clause: Clause, i: int) -> str:
    """Wovon die Tätigkeit handelt: das Folgende, bei Endstellung auch das Vorangehende."""
    words = clause.words
    fronted = i <= 2 and words[i + 1 : i + 2] == ["wir"]
    start = _after_trade(words, i)
    whole = i == len(words) - 1 or fronted or _PARTICIPLE.fullmatch(words[i])
    end = len(words)
    joined = i + 1 < end and _JOIN.fullmatch(words[i + 1])
    # „Wir entwickeln Software und vertreiben Enzyme“ beschreibt keine Enzymentwicklung.
    if not joined and not _NOUN.fullmatch(words[i]):
        end = next((k for k in range(i + 1, end) if _TRADE.fullmatch(words[k])), end)
    lead = clause.lead if clause.subordinate else ()
    return " " + " ".join([*lead, *words[start if whole else i : end]]) + " "


def own_activity(
    sentence: str, terms: tuple[str, ...], names: tuple[str, ...] = ()
) -> tuple[bool, bool]:
    """Eigene Tätigkeit im Fachgebiet und ob es Forschung oder Entwicklung ist.

    ``terms`` sind Fachwörter in Vergleichsform, ``names`` die eigenen Namen.
    Verneinte Teilsätze zählen nicht.
    """
    own = develops = False
    for clause in clauses(replace_own_names(sentence, names, terms)):
        if any(_NOT.fullmatch(word) for word in clause.words):
            continue
        for i in range(len(clause.words)):
            active, research = _activity(clause, i)
            if active and any(f" {term} " in _scope(clause, i) for term in terms):
                own, develops = True, develops or research
    return own, develops
