"""Unplausible Eingaben der Golden-Fälle, unabhängig vom Rechenkern nachgerechnet.

Gegenstück zu `src/model/plausibility.ts`: Die Webfassung lässt jede Zelle
offen, die von einer unplausiblen Eingabe abhängt (negativer Buchwert, Fehler
über dem Buchwert, Umfang über der Grundgesamtheit, Konfidenzniveau außerhalb
der Liste). Die Tabelle hier nennt die Regeln je Zelle der Vorlage; sie ist von
Hand nach den Beschriftungen der Vorlage angelegt und nicht aus den
Felddefinitionen des Rechenkerns erzeugt. Vergleichsgrößen, die die Vorlage
rechnet (Einheiten der Zufallsschicht, N in Blatt 14 und 16), stammen aus den
Excel-Sollwerten des Falls.

Grundlagen: Fehler sind regelwidrige Ausgaben (Art. 2 Nr. 31 VO (EU) 2021/1060)
und nicht negativ, negative Einheiten gehören in eine eigene Grundgesamtheit
(KOM-Leitfaden EGESIF_16-0014-01 (Leitfaden 2014–2020, für 2021–2027
entsprechend angewandt), Nr. 4.6); ein Fehler übersteigt nicht den Buchwert, in
dem er gefunden wurde; die Stichprobe nicht die Grundgesamtheit; Auswahlwerte
stehen in der Liste der Vorlage (Blatt 01, z-Tabelle).
"""

from __future__ import annotations

STRATA = [*"DEFGHIJ", *(f"A{c}" for c in "ABCDEFGHIJKLM")]
STRATA_X3 = [*"EFGHIJK", *(f"A{c}" for c in "ABCDEFGHIJKLM")]

LISTS = {
    "reliability": ["hoch", "mittel", "gering"],
    "confidence": [0.6, 0.7, 0.8, 0.9, 0.95],
    "testType": ["zweiseitig", "einseitig"],
    "yesNo": ["Ja", "Nein"],
    "category": [1, 2, 3, 4],
    "recalculation": [
        "Standard (Art. 5 Abs. 6 Buchst. a)",
        "Global (Art. 5 Abs. 6 Buchst. b)",
        "Erhöhung bei begrenztem Umfang (Art. 5 Abs. 7 UAbs. 4 Buchst. a)",
        "keine Neuberechnung",
    ],
    "article80": [
        "keine betroffenen Einheiten",
        "Ausschluss (Art. 3 Abs. 6 Buchst. b)",
        "Ersetzung (Anh. III)",
    ],
    "negativePopulation": [
        "Prüfung im Rahmen der Prüfung der Rechnungslegung",
        "gesondertes Stichprobenverfahren",
    ],
    "methodStratum": ["Zufallsschicht", "hochwertige Einheit"],
    "variant": ["Variante 1", "Variante 2"],
}

# Je Blatt: nicht negativ, größer 0, höchstens 100 %, ganzzahlig, Auswahllisten,
# Vergleiche (Regel, Zelle, Vergleichszellen; die erste verletzte zählt).
# „r45“ steht für alle Schichtspalten der Zeile 45 (Vergleich spaltenweise).
RULES: dict[str, dict] = {
    "02_Grundgesamtheit": {
        # C15, C16 (Zahlungsanträge) und C27 (Summe negativer Datensätze) dürfen negativ sein.
        "nonneg": "C20 C23 C24 C25 C26 C32 C33 C34 C35 C40 C41 C42 C43 C44 C45 C46",
        "integer": "C23 C24 C26 C32 C34 C41 C42 C44 C45",
        "lists": {"C21": "yesNo", "C36": "yesNo", "C49": "article80", "C57": "negativePopulation"},
    },
    "03_MUS_1Z": {
        "nonneg": "C7 C8 C14 C17 C20 C29 C30 C35 C37 C38 C39 C44 C45",
        "positive": "C7",
        "rates": "C14 C17",
        "integer": "C8 C29 C35",
        "lists": {
            "C9": "reliability",
            "C10": "confidence",
            "C11": "testType",
            "C22": "category",
            "C23": "yesNo",
            "C24": "yesNo",
        },
        "pairs": [
            ("aboveBookValue", "C37", ["C30"]),
            ("aboveUnits", "C38", ["C32"]),
            ("abovePopulation", "C29", ["C8"]),
        ],
    },
    "04_MUS_1Z_S": {
        "nonneg": "r9 r10 r24 r37 r38 r43 r45 r46 r47 C17 C20 C55 C56",
        "rates": "C17 C20",
        "integer": "r10 r37 r43",
        "lists": {
            "C12": "reliability",
            "C13": "confidence",
            "C14": "testType",
            "C28": "category",
            "C29": "yesNo",
            "C30": "yesNo",
        },
        "pairs": [("aboveBookValue", "r45", ["r38"]), ("aboveUnits", "r46", ["r40"])],
    },
    "05_MUS_2Z": {
        "nonneg": (
            "C7 C8 C9 C10 C17 C20 C23 C24 C37 C38 C43 C45 C46 C47 C48 C49 C50 C51 C71 C72 "
            "C77 C80 C81 C82 C87 C88"
        ),
        "positive": "C7",
        "rates": "C17 C20 C51",
        "integer": "C9 C10 C37 C43 C49 C71 C77",
        "lists": {
            "C12": "reliability",
            "C13": "confidence",
            "C14": "testType",
            "C26": "recalculation",
            "C28": "category",
            "C29": "yesNo",
            "C30": "yesNo",
        },
        "pairs": [
            ("aboveBookValue", "C45", ["C38"]),
            ("aboveBookValue", "C80", ["C72"]),
            ("aboveUnits", "C46", ["C40", "C79"]),
            ("aboveUnits", "C81", ["C74"]),
            ("abovePopulation", "C37", ["C9"]),
            ("abovePopulation", "C71", ["C49"]),
        ],
    },
    "06_MUS_2Z_S": {
        "nonneg": (
            "r8 r9 r10 r24 r25 r41 r42 r47 r48 r49 r51 r52 r53 r75 r76 r81 r82 r83 C17 C20 "
            "C54 C91 C92"
        ),
        "rates": "C17 C20 C54",
        "integer": "r10 r41 r52 r75",
        "lists": {
            "C12": "reliability",
            "C13": "confidence",
            "C14": "testType",
            "C28": "recalculation",
            "C30": "category",
            "C31": "yesNo",
            "C32": "yesNo",
        },
        "pairs": [
            ("aboveBookValue", "r47", ["r42"]),
            ("aboveBookValue", "r81", ["r76"]),
            ("aboveUnits", "r48", ["r44", "r84"]),
            ("aboveUnits", "r82", ["r78"]),
        ],
    },
    "07_MUS_3Z": {
        "nonneg": (
            "C7 C8 C9 C10 C11 C18 C21 C24 C25 C26 C40 C41 C46 C48 C49 C50 C51 C52 C53 C54 "
            "C55 C56 C57 "
            "C79 C80 C85 C87 C88 C89 C90 C91 C92 C93 C113 C114 C119 C121 C122 C123 C130 C131"
        ),
        "positive": "C7",
        "rates": "C18 C21 C57 C93",
        "integer": "C10 C11 C40 C46 C52 C54 C79 C85 C91 C113 C119",
        "lists": {
            "C13": "reliability",
            "C14": "confidence",
            "C15": "testType",
            "C28": "recalculation",
            "C30": "category",
            "C31": "yesNo",
            "C32": "yesNo",
        },
        "pairs": [
            ("aboveBookValue", "C48", ["C41"]),
            ("aboveBookValue", "C87", ["C80"]),
            ("aboveBookValue", "C121", ["C114"]),
            ("aboveUnits", "C49", ["C43", "C124"]),
            ("aboveUnits", "C88", ["C82", "C125"]),
            ("aboveUnits", "C122", ["C116"]),
            ("abovePopulation", "C79", ["C52"]),
            ("abovePopulation", "C113", ["C91"]),
        ],
    },
    "08_SRS_1Z": {
        "nonneg": "C7 C8 C9 C10 C11 C19 C22 C25 C36 C37 C38 C39 C40 C45 C46",
        "positive": "C7",
        "rates": "C19 C22",
        "integer": "C8 C10 C11",
        "lists": {
            "C14": "reliability",
            "C15": "confidence",
            "C16": "testType",
            "C27": "category",
            "C28": "yesNo",
            "C29": "yesNo",
        },
        "pairs": [
            ("aboveBookValue", "C40", ["C9"]),
            ("aboveBookValue", "C37", ["C36"]),
            ("abovePopulation", "C10", ["C8"]),
        ],
    },
    "09_SRS_1Z_S": {
        "nonneg": "C8 C9 C10 r12 r13 r28 C21 C24 C43 r45 r46 r47 C54 C55",
        "rates": "C21 C24",
        "integer": "C9 C10 r12",
        "lists": {
            "C16": "reliability",
            "C17": "confidence",
            "C18": "testType",
            "C32": "category",
            "C33": "yesNo",
            "C34": "yesNo",
        },
        "pairs": [("aboveBookValue", "C43", ["C8"]), ("aboveBookValue", "r46", ["r45"])],
    },
    "10_SRS_2Z": {
        "nonneg": (
            "C7 C8 C9 C10 C11 C14 C15 C23 C26 C29 C30 C44 C45 C46 C47 C48 C49 C50 C51 C52 "
            "C53 C56 C57 C77 C78 C79 C80 C81 C86 C87"
        ),
        "positive": "C7",
        "rates": "C23 C26 C57",
        "integer": "C8 C10 C11 C15 C50 C52 C53",
        "lists": {
            "C18": "reliability",
            "C19": "confidence",
            "C20": "testType",
            "C32": "recalculation",
            "C34": "category",
            "C35": "yesNo",
            "C36": "yesNo",
        },
        "pairs": [
            ("aboveBookValue", "C48", ["C9"]),
            ("aboveBookValue", "C45", ["C44"]),
            ("aboveBookValue", "C81", ["C51"]),
            ("aboveBookValue", "C78", ["C77"]),
            ("abovePopulation", "C10", ["C8"]),
            ("abovePopulation", "C52", ["C50"]),
        ],
    },
    "11_SRS_2Z_S": {
        "nonneg": (
            "C7 C8 C9 r11 r12 r13 r14 r29 r30 C22 C25 C47 r49 r50 r51 r52 C53 C54 C55 r57 "
            "r58 r59 C60 C82 r84 r85 r86 r87 C94 C95"
        ),
        "rates": "C22 C25 C60",
        "integer": "C8 C9 r11 r13 r57 C54 C55",
        "lists": {
            "C17": "reliability",
            "C18": "confidence",
            "C19": "testType",
            "C33": "recalculation",
            "C35": "category",
            "C36": "yesNo",
            "C37": "yesNo",
        },
        "pairs": [
            ("aboveBookValue", "C47", ["C7"]),
            ("aboveBookValue", "C82", ["C53"]),
            ("aboveBookValue", "r50", ["r49"]),
            ("aboveBookValue", "r85", ["r84"]),
        ],
    },
    "12_SRS_3Z": {
        "nonneg": (
            "C7 C8 C9 C10 C11 C14 C15 C16 C17 C25 C28 C31 C32 C33 C48 C49 C50 C51 C52 C53 "
            "C54 C55 C56 C57 C60 C61 "
            "C62 C63 C64 C87 C88 C89 C90 C91 C92 C93 C94 C95 C96 C99 C100 C121 C122 C123 C124 "
            "C125 C130 C131"
        ),
        "positive": "C7",
        "rates": "C25 C28 C64 C100",
        "integer": "C8 C10 C11 C15 C17 C54 C56 C57 C61 C93 C95 C96",
        "lists": {
            "C20": "reliability",
            "C21": "confidence",
            "C22": "testType",
            "C35": "recalculation",
            "C37": "category",
            "C38": "yesNo",
            "C39": "yesNo",
        },
        "pairs": [
            ("aboveBookValue", "C52", ["C9"]),
            ("aboveBookValue", "C49", ["C48"]),
            ("aboveBookValue", "C91", ["C55"]),
            ("aboveBookValue", "C88", ["C87"]),
            ("aboveBookValue", "C125", ["C94"]),
            ("aboveBookValue", "C122", ["C121"]),
            ("abovePopulation", "C10", ["C8"]),
            ("abovePopulation", "C56", ["C54"]),
            ("abovePopulation", "C95", ["C93"]),
        ],
    },
    "13_NS_GW": {
        "nonneg": "C7 C8 C10 C11 C13 C17 C18 C19 C23 C24 C27",
        "positive": "C7",
        "rates": "C27",
        "integer": "C8 C11 C13",
        "pairs": [
            ("aboveBookValue", "C19", ["C10"]),
            ("aboveBookValue", "C18", ["C17"]),
            ("abovePopulation", "C11", ["C8"]),
            ("abovePopulation", "C13", ["C8"]),
        ],
    },
    "14_NS_GW_S": {
        "nonneg": "C8 C9 r11 r12 C16 C22 r24 r25 C30 C31 C34",
        "rates": "C34",
        "integer": "C9 r11 C16",
        "pairs": [
            ("aboveBookValue", "C22", ["C8"]),
            ("aboveBookValue", "r25", ["r24"]),
            ("abovePopulation", "C9", ["C14"]),
            ("abovePopulation", "C16", ["C14"]),
        ],
    },
    "15_NS_PPS": {
        "nonneg": "C7 C8 C10 C14 C15 C20 C22 C23 C27 C28 C31",
        "positive": "C7",
        "rates": "C31",
        "integer": "C8 C10 C14 C20",
        "pairs": [
            ("aboveBookValue", "C22", ["C15"]),
            ("aboveUnits", "C23", ["C17"]),
            ("abovePopulation", "C10", ["C8"]),
            ("abovePopulation", "C14", ["C8"]),
        ],
    },
    "16_NS_PPS_S": {
        "nonneg": "r9 r10 C13 r19 r20 r25 r26 C31 C32 C35",
        "rates": "C35",
        "integer": "r10 C13 r19",
        "pairs": [
            ("aboveBookValue", "r25", ["r20"]),
            ("aboveUnits", "r26", ["r22"]),
            ("abovePopulation", "C13", ["C11"]),
        ],
    },
    "17_Unterstichprobe": {
        "nonneg": "C6 C7 C8 C9 C10 C11 C12 C15 C17 C18 C19 C21 W9 W10",
        "integer": "C7 C10 C15 C17 W9 W10",
        "lists": {"W5": "methodStratum", "W6": "variant"},
        "pairs": [
            ("aboveBookValue", "C9", ["C8"]),
            ("aboveBookValue", "C12", ["C11"]),
            ("aboveBookValue", "C19", ["C18"]),
            ("aboveUnits", "C21", ["C15"]),
            ("abovePopulation", "C10", ["C7"]),
        ],
    },
    "18_GFQ_AnhIII": {
        "nonneg": "C21 C22 C29 C31 C32 C33 C34",
        "rates": "C29",
        "integer": "C31 C33",
        "lists": {"C20": "yesNo"},
    },
    "20_Druck_KOM": {
        "nonneg": "J6 J7 J8 " + " ".join(f"C{row} D{row}" for row in range(20, 28)),
        "pairs": [("aboveBookValue", f"D{row}", [f"C{row}"]) for row in range(20, 28)],
    },
    "X1_KonsMUS_2017": {
        "nonneg": "C1 C3 C7 C13 C14 C16",
        "positive": "C1",
        "rates": "C7",
        "integer": "C3",
        "lists": {"C4": "confidence"},
    },
    "X2_DiffSch_2017": {
        "nonneg": "C1 C3 C4 C7 C12 C13 C15",
        "positive": "C1",
        "rates": "C7",
        "integer": "C3",
        "lists": {"C5": "confidence"},
        "pairs": [("aboveBookValue", "C13", ["C12"])],
    },
    "X3_DiffSch_S_2017": {
        "strata": STRATA_X3,
        "nonneg": "r6 r7 r8 D11 r18 r19 r21",
        "rates": "D11",
        "integer": "r7",
        "lists": {"D9": "confidence"},
        "pairs": [("aboveBookValue", "r19", ["r18"])],
    },
    "X4_DiffSch_2Z_2017": {
        "nonneg": "C3 C4 C5 C6 C7 C8 C12 C20 C21 C22 C23 C25 C26 C27 C33 C34 C35",
        "positive": "C3",
        "rates": "C12",
        "integer": "C5 C6 C26",
        "lists": {"C10": "confidence"},
        "pairs": [("aboveBookValue", "C21", ["C20"]), ("aboveBookValue", "C34", ["C33"])],
    },
}

# Vergleichsgrößen, die die Vorlage rechnet: Außerhalb des eigenen Blatts liegen
# dafür keine Sollwerte vor (Blatt 18 und 20 lesen das Methodenblatt).
COMPUTED = {
    "03_MUS_1Z": {"C32"},
    "04_MUS_1Z_S": {"r40"},
    "05_MUS_2Z": {"C40", "C79", "C74"},
    "06_MUS_2Z_S": {"r44", "r84", "r78"},
    "07_MUS_3Z": {"C43", "C124", "C82", "C125", "C116"},
    "14_NS_GW_S": {"C14"},
    "15_NS_PPS": {"C17"},
    "16_NS_PPS_S": {"r22", "C11"},
}


# Berechnete Anzahl N der Schichtblätter: Die Webfassung kennt sie nur, wenn jede
# Schicht mit Buchwert auch ihre Anzahl trägt (sonst „Angabe fehlt“; Excel zeigt
# die Teilsumme). Zelle: (Zeile der Anzahl, Zeile des Buchwerts).
COMPLETE_STRATA = {"14_NS_GW_S": {"C14": ("r11", "r12")}, "16_NS_PPS_S": {"C11": ("r10", "r9")}}


# Berechnete Einheiten je Zeitraum beruhen auf den Buchwerten aller Zeiträume
# (n_i = n · BV_i / BV). Fehlt einer, hat die Zahl der Vorlage keine Grundlage
# und ist keine Vergleichsgröße.
BASIS = {
    "05_MUS_2Z": ({"C40", "C74"}, ("C7", "C8")),
    "07_MUS_3Z": ({"C43", "C82", "C116"}, ("C7", "C8", "C9")),
}


def r15(value: float) -> float:
    return float(f"{value:.14e}") if value else 0.0


def number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def expand(sheet: str, token: str) -> list[str]:
    if not token.startswith("r"):
        return [token]
    columns = RULES[sheet].get("strata", STRATA)
    return [f"{column}{token[1:]}" for column in columns]


def column(cell: str) -> str:
    return cell.rstrip("0123456789")


def cells_of(sheet: str, key: str) -> set[str]:
    return {cell for token in RULES[sheet].get(key, "").split() for cell in expand(sheet, token)}


def in_list(value: object, choices: list) -> bool:
    if number(value):
        return any(number(choice) and abs(choice - value) < 1e-12 for choice in choices)  # type: ignore[operator]
    if isinstance(value, str):
        return any(
            value.lower() == choice.lower() if isinstance(choice, str) else str(choice) == value
            for choice in choices
        )
    return False


def own_rule(sheet: str, cell: str, value: object) -> str | None:
    lists = RULES[sheet].get("lists", {})
    if cell in lists:
        return None if in_list(value, LISTS[lists[cell]]) else "notInList"
    if not number(value):
        return None
    if cell in cells_of(sheet, "nonneg") and r15(value) < 0:  # type: ignore[arg-type]
        return "negative"
    if cell in cells_of(sheet, "positive") and not r15(value) > 0:  # type: ignore[arg-type]
        return "notPositive"
    if cell in cells_of(sheet, "rates") and r15(value) > 1:  # type: ignore[arg-type]
        return "aboveHundredPercent"
    if cell in cells_of(sheet, "integer") and float(value) != int(value):  # type: ignore[arg-type]
        return "notInteger"
    return None


def compared_rule(sheet: str, cell: str, value: float, get, own: bool) -> str | None:
    computed = COMPUTED.get(sheet, set())
    for rule, source, limits in RULES[sheet].get("pairs", []):
        sources = expand(sheet, source)
        if cell not in sources:
            continue
        for limit_token in limits:
            if not own and limit_token in computed:
                continue
            targets = expand(sheet, limit_token)
            target = (
                next((t for t in targets if column(t) == column(cell)), None)
                if len(targets) > 1
                else targets[0]
            )
            limit = get(target) if target else None
            based, inputs = BASIS.get(sheet, (set(), ()))
            if target in based and not all(number(get(entry)) for entry in inputs):
                continue
            strata = COMPLETE_STRATA.get(sheet, {}).get(target or "")
            if strata and not complete_strata(sheet, strata, get):
                continue
            if not number(limit) or (rule == "aboveUnits" and not r15(limit) > 0):
                continue
            if r15(value) > r15(limit):
                return rule
    return None


def complete_strata(sheet: str, rows: tuple[str, str], get) -> bool:
    units, book_values = (expand(sheet, row) for row in rows)
    given = [number(get(unit)) for unit in units]
    return any(given) and all(
        has or not number(get(book)) for has, book in zip(given, book_values, strict=True)
    )


def implausible(sheet: str, get, own: bool) -> dict[str, str]:
    """Unplausible Eingaben eines Blatts.

    `get(Zelle)` liefert den Wert (Eingabe oder Excel-Sollwert).
    """
    rules = RULES.get(sheet)
    if not rules:
        return {}
    candidates = set()
    for key in ("nonneg", "positive", "rates", "integer"):
        candidates |= cells_of(sheet, key)
    candidates |= set(rules.get("lists", {}))
    for _, source, _ in rules.get("pairs", []):
        candidates |= set(expand(sheet, source))
    found = {}
    for cell in sorted(candidates):
        value = get(cell)
        if value is None or value == "":
            continue
        rule = own_rule(sheet, cell, value)
        if rule is None and number(value):
            rule = compared_rule(sheet, cell, float(value), get, own)
        if rule:
            found[cell] = rule
    return found
