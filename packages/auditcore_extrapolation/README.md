# auditcore_extrapolation

## Zweck

Hochrechnung von Stichprobenfehlern für Prüfbehörden nach dem KOM-Leitfaden zur Stichprobenziehung: Präzision, Fehlerobergrenze, Gesamtfehlerquote (TER) und getrennt davon die Restfehlerquote (RER).

Für Prüfbehörden aller ESI-Fonds (Art. 79 VO (EU) 2021/1060) und die
Anwendungen der FlowAudit-Familie, die Vorhabenprüfungen auswerten. Abgedeckt
sind einfache Zufallsstichprobe (Mittelwert- und Verhältnisschätzung),
Differenzenschätzung, MUS (Standardansatz, geschichtet, konservativer Ansatz,
Verhältnisschätzung bei systemischen Fehlern), nicht-statistische Stichproben,
die Hochwertschicht (Vollerhebung) sowie systemische und anomale Fehler,
außerdem Stichproben in mehreren Zeiträumen des Geschäftsjahres, zwei- und
dreistufige Stichproben (Teilstichproben in Vorhaben, auch ETC mit Lead-Partner),
die Neuberechnung des Konfidenzniveaus (7.7), Gruppen von Programmen (7.8) und
die Merkmalsstichprobe für Systemprüfungen (7.9, auch Discovery und Stop-or-go),
den Ausschluss von Einheiten nach verhältnismäßiger Kontrolle (7.10) und die
Trennung negativer Stichprobeneinheiten (4.6). Nicht enthalten:
Stichprobenumfang und Auswahl (das bleibt in `auditcore_sampling`); welche
Abschnitte des Leitfadens abgedeckt sind, steht in
[docs/abgrenzung.md](docs/abgrenzung.md).

## Installation

Aus dem Paketindex von auditcore (PEP 503, jede Datei mit SHA-256 verlinkt):

```bash
python -m pip install auditcore_extrapolation \
  --index-url https://janpow77.github.io/auditcore/simple/
```

Hashgebunden in einer `requirements.txt` (zuletzt veröffentlicht: 0.3.1 im
Release v0.20.0; weitere Versionen und Hashes unter
`https://janpow77.github.io/auditcore/simple/auditcore-extrapolation/`):

```text
auditcore_extrapolation @ https://github.com/janpow77/auditcore/releases/download/v0.20.0/auditcore_extrapolation-0.3.1-py3-none-any.whl#sha256=61a3b39c44552f139243a925b55ee9497e6af72af20d7d3d9a0b68a30314a4fd
```

Debian/Ubuntu über die signierte APT-Quelle eines Releases
([Einrichtung](../../docs/deployment/package-feed.md)):

```bash
sudo apt-get install python3-auditcore-extrapolation
```

Extras: `[web]` – REST-Vertrag `auditcore_extrapolation.web` als
Starlette-Routen (`starlette>=0.26`, Debian `python3-starlette`),
FastAPI-Router zusätzlich mit installiertem FastAPI; `[dev]` – Test- und
Prüfwerkzeuge (u. a. Hypothesis, `auditcore_sampling` für die Abgleichstests).

## Schnellstart

Beispiel 6.4.7 des Leitfadens (nicht-statistische Stichprobe mit
wertproportionaler Auswahl), aus synthetischen Einheiten nachgebaut:

```python
from decimal import Decimal

from auditcore_extrapolation import (
    KOM_TABLES,
    ResidualInputs,
    SampleUnit,
    Stratum,
    assess,
    residual_error_rate,
)

# 4 Einheiten der Vollerhebung (Fehler 80.028 €), 4 Einheiten der Stichprobe
vollerhebung = tuple(
    SampleUnit(f"H{i}", 12_411_965 / 4, fehler)
    for i, fehler in enumerate((50_000.0, 30_028.0, 0.0, 0.0))
)
stichprobe = tuple(
    SampleUnit(f"S{i}", 500_000.0, 500_000.0 * quote)
    for i, quote in enumerate((0.02, 0.0072, 0.0, 0.0))
)
schicht = Stratum("Programm", 22_031_228.0, stichprobe, vollerhebung, population_size=36)

ergebnis = assess("nonstatistical.pps", [schicht])
ter = ergebnis.total_error_rate
assert round(ter.total_error) == 145_439  # Leitfaden: 145.439 €
assert ter.upper_limit is None  # nicht-statistisch: keine Obergrenze
assert ter.conclusion == "not_material"

# Dieselbe Stichprobe statistisch (MUS-Standardansatz, 90 %)
mus = assess("mus.standard", [schicht], confidence_level=0.9, factor_profile=KOM_TABLES)
assert mus.total_error_rate.upper_limit > mus.total_error_rate.total_error

# Restfehlerquote getrennt davon: Beispiel B der Vorlage CPRE_23-0013-01 Annex 3
rer = residual_error_rate(ResidualInputs(1000, Decimal("0.025"), financial_corrections=2.1))
assert rer.rate_rounded == Decimal("0.0229") and rer.exceeds_materiality
assert abs(rer.rate_after_correction - Decimal("0.02")) < Decimal("1e-20")
```

Anomale Fehler werden nur mit Begründung aus der Hochrechnung genommen:

```pycon
>>> assess(
...     "nonstatistical.pps",
...     [Stratum("P", 1000.0, (SampleUnit("x", 100.0, anomalous_error=5.0),), population_size=5)],
... )
Traceback (most recent call last):
...
auditcore_extrapolation.errors.ExtrapolationInputError: Einheit 'x': Ein anomaler Fehler wird nur mit Begründung aus der Hochrechnung ausgenommen (Leitfaden, Anhang 6: nachweislich nicht repräsentativ).
```

## API-Überblick

<!-- api-overview:start (generiert: python scripts/docs/api_overview.py --write) -->
Öffentliche Namen aus `auditcore_extrapolation.__all__` (85):

| Name | Art | Kurzbeschreibung (erste Docstring-Zeile) | Modul |
|---|---|---|---|
| `EXACT` | Konstante | – | `factors` |
| `INCONCLUSIVE` | Konstante | – | `evaluation` |
| `KOM_TABLES` | Konstante | – | `factors` |
| `MATERIAL` | Konstante | – | `evaluation` |
| `MATERIALITY_RATE` | Konstante | Materiality threshold of 2 % of the expenditure (guidance section 4.9). | `evaluation` |
| `METHODS` | Konstante | – | `methods` |
| `MINIMUM_SAMPLE_UNITS` | Konstante | – | `limits` |
| `MINIMUM_STRATUM_UNITS` | Konstante | – | `limits` |
| `NOT_MATERIAL` | Konstante | – | `evaluation` |
| `PROFILES` | Konstante | – | `factors` |
| `RECOMMENDED_PROFILE` | Konstante | – | `factors` |
| `SUBSAMPLE_ESTIMATORS` | Konstante | Projection estimators for the sub-sample of a unit (section 7.6.3). | `subsampling` |
| `SYSTEM_ASSESSMENT_LEVELS` | Konstante | Table 1 of section 3.2.1: category of the system assessment → confidence level. | `confidence` |
| `Allowance` | Datenklasse | Incremental allowance of the error in position ``order`` (1-based). | `conservative` |
| `Assessment` | Datenklasse | Projection and total error rate of one audited sample. | `evaluation` |
| `AttributeEvaluation` | Datenklasse | Deviation rate, precision and upper deviation limit of an attribute sample. | `attributes` |
| `ConfidenceRecalculation` | Datenklasse | Result of section 7.7; ``applicable`` False names the ``reason``. | `confidence` |
| `DeclaredUnit` | Datenklasse | Amounts of one sampling unit in the reference period (all ≥ 0). | `negative` |
| `DifferenceFigures` | Datenklasse | Corrected book value view of difference estimation (section 6.2.1.5). | `evaluation` |
| `ErrorClasses` | Datenklasse | Sample totals of the error classes (for the TER breakdown). | `units` |
| `EstimatorCheck` | Datenklasse | Rule of section 6.1.1.3: ratio estimation if COV(E,BV)/VAR(BV) > ER/2. | `equal_probability` |
| `ExtrapolationInputError` | Ausnahme | Input, method or profile does not satisfy the documented contract. | `errors` |
| `FactorProfile` | Datenklasse | A named source of z values and reliability factors. | `factors` |
| `Group` | Datenklasse | One programme or fund of the group with its strata. | `groups` |
| `GroupResult` | Datenklasse | Evaluation of one programme; ``observations`` = sampled units. | `groups` |
| `GroupsAssessment` | Datenklasse | Evaluation of the whole group (top-down) and of each programme. | `groups` |
| `Method` | Datenklasse | A projection method of the guidance. | `methods` |
| `NegativeCheck` | Datenklasse | Audit of one negative unit: correction carried out versus decided (4.6). | `negative` |
| `NegativeReview` | Datenklasse | Shortfalls of corrections; ``disclose`` means report in the annual control report. | `negative` |
| `Period` | Datenklasse | One period of the reference year with its own strata and sample. | `periods` |
| `PopulationSplit` | Datenklasse | Positive and negative population with the reconciliation (guidance 4.6). | `negative` |
| `Projection` | Datenklasse | Projected random error (EE) and precision (SE) of one method. | `projection` |
| `ResidualErrorRate` | Datenklasse | Rows F–M of the template; ``rate`` is K (None if I = 0). | `residual` |
| `ResidualInputs` | Datenklasse | Rows A–H of the template (B and C are informational only). | `residual` |
| `SampleUnit` | Datenklasse | One audited sampling unit (operation or payment claim). | `units` |
| `SequentialEvaluation` | Datenklasse | Result of discovery or stop-or-go sampling. | `attribute_variants` |
| `Step` | Datenklasse | One retraceable line of a derivation: formula, value and source. | `sources` |
| `Stratum` | Datenklasse | One stratum: book value, sampled units, exhaustive units, systemic errors. | `design` |
| `StratumResult` | Datenklasse | Projection of one stratum (sampling part plus exhaustive units). | `projection` |
| `SubSample` | Datenklasse | Audited sub-sample of one unit: the unit id, estimator and sub-strata. | `subsampling` |
| `SubSampleResult` | Datenklasse | Projected error of one unit from its sub-sample (section 7.6.3). | `subsampling` |
| `TComparison` | Datenklasse | Precision with Student's t for n − 1 degrees of freedom instead of z. | `limits` |
| `TopStratum` | Datenklasse | Result of the iterative separation of the high-value stratum. | `design` |
| `TotalErrorRate` | Datenklasse | TER with its components, upper limit and conclusion (not the RER). | `evaluation` |
| `__version__` | Wert | – | `(Paketstamm)` |
| `assess` | Funktion | Project and evaluate in one step; BV is the sum of the strata book values. | `evaluation` |
| `assess_groups` | Funktion | Evaluate a group of programmes as a whole and per programme (guidance section 7.8). | `groups` |
| `assess_groups_over_periods` | Funktion | Group of programmes sampled in several periods (guidance sections 6.3.4, 7.3, 7.8). | `groups` |
| `assess_periods` | Funktion | :func:`project_periods` and the evaluation over BV = Σ_t BV_t (sections 6.1.3.5, 6.3.3.6). | `periods` |
| `basic_reliability_factor` | Funktion | Reliability factor for zero errors (basic precision, conservative MUS). | `factors` |
| `combined_precision` | Funktion | SE = √(Σ_t SE_t²) of independent period samples (sections 6.1.3.4, 6.3.3.5; Appendix 2). | `periods` |
| `conclude` | Funktion | Conclusion of guidance section 4.12, or 6.4.6 when ``upper`` is None (non-statistical). | `evaluation` |
| `estimator_check` | Funktion | Recommend mean-per-unit or ratio estimation from the sample (section 6.1.1.3). | `equal_probability` |
| `evaluate` | Funktion | TER, upper limit and conclusion for a projection over population ``book_value``. | `evaluation` |
| `evaluate_attributes` | Funktion | Evaluate a test of controls by attribute sampling (guidance sections 7.9.3–7.9.5). | `attributes` |
| `evaluate_discovery` | Funktion | Discovery sampling (guidance section 7.9.6): no deviation and p_u ≤ critical rate → met. | `attribute_variants` |
| `evaluate_stop_or_go` | Funktion | Stop-or-go sampling (guidance section 7.9.6): stop when p_u ≤ tolerable rate, else extend. | `attribute_variants` |
| `extension_factor` | Funktion | f = original / reduced (book values or numbers of units, guidance section 7.10.2). | `exclusion` |
| `general_stratified_precision` | Funktion | SE = z × √(Σ N_h² × s_h² / n_h) for any allocation (no finite population correction). | `equal_probability` |
| `incremental_allowances` | Funktion | IA_i for the positive taintings by decreasing projected error (guidance section 6.3.5.5). | `conservative` |
| `is_proportional` | Funktion | True if every n_h is within one unit of n × N_h / N (allocation up to rounding). | `equal_probability` |
| `mean_per_unit_error` | Funktion | EE₁ = N × ΣE_i / n (section 6.1.1.3, also 6.2.1.3 and 6.4.5.1). | `equal_probability` |
| `mus_precision` | Funktion | SE = z × √(Σ BV_hs² / n_hs × s_rh²) (section 6.3.2.5; H = 1: 6.3.1.5). | `mus` |
| `poisson_factor` | Funktion | Upper Poisson limit λ with P(X ≤ errors \| λ) = 1 − CL (exact Appendix 3 factor). | `factors` |
| `precision` | Funktion | SE = N × z × s / √n (sections 6.1.1.4 and 6.2.1.4). | `equal_probability` |
| `project` | Funktion | Project the random errors of an audited sample to the population. | `methods` |
| `project_periods` | Funktion | Project a sample drawn in several periods (guidance sections 6.1.3–6.4.9, 7.3). | `periods` |
| `project_subsample` | Funktion | Error of a unit projected from its sub-sample (guidance sections 7.6.3, 6.5.3.3.1). | `subsampling` |
| `ratio_error` | Funktion | EE₂ = BV × ΣE_i / ΣBV_i (section 6.1.1.3; Appendix 1, 2.3 with BV′). | `equal_probability` |
| `ratio_q_values` | Funktion | q_i = E_i − (ΣE / ΣBV) × BV_i (section 6.1.1.4). | `equal_probability` |
| `recalculate_confidence` | Funktion | Confidence level at which an inconclusive result becomes conclusive (section 7.7). | `confidence` |
| `recalculated_level` | Funktion | (z*, level*) with z* = z × (TE − EE) / SE and level* = 2Φ(z*) − 1 (section 7.7). | `confidence` |
| `reliability_factor` | Funktion | Reliability factor RF(k) for the k-th error (incremental allowance). | `factors` |
| `residual_error_rate` | Funktion | RER after financial corrections (template CPRE_23-0013-01 Annex 3, Art. 2 Nr. 36 CPR). | `residual` |
| `residual_from_total` | Funktion | RER with A = audited population and D = TER of an evaluation. | `residual` |
| `review_negative_units` | Funktion | Corrections below the decided amount are disclosed in the ACR (guidance section 4.6). | `negative` |
| `split_population` | Funktion | Separate the positive from the negative population (guidance section 4.6). | `negative` |
| `split_top_stratum` | Funktion | Separate the 100 % stratum for MUS (guidance section 6.3.1.3). | `design` |
| `split_top_stratum_for_plan` | Funktion | :func:`split_top_stratum` with the sample size of an ``auditcore_sampling`` plan. | `design` |
| `stratified_precision` | Funktion | SE = N × z × s_w / √n with s_w² = Σ N_h/N × s_h² (sections 6.1.2.4, 6.2.2.4). | `equal_probability` |
| `system_confidence_level` | Funktion | Confidence level for a system assessment category 1–4 (section 3.2.1, Table 1). | `confidence` |
| `tainting_projection` | Funktion | EE_s = SI × Σ E_i / BV_i with SI = BV_s / n_s (section 6.3.1.4). | `mus` |
| `unit_from_subsample` | Funktion | Sampling unit whose random error is projected from ``sub`` (section 7.6.3). | `subsampling` |
| `upper_deviation_limit` | Funktion | Exact one-sided upper limit p_u with P(X ≤ k \| n, p_u) = 1 − CL (section 7.9.6). | `attribute_variants` |
| `z_value` | Funktion | z coefficient of the precision formulas. | `factors` |

Öffentliche Module:

| Modul | Kurzbeschreibung |
|---|---|
| `auditcore_extrapolation.attribute_variants` | Discovery and stop-or-go sampling for tests of controls (guidance section 7.9.6). |
| `auditcore_extrapolation.attributes` | Attribute sampling for tests of controls in system audits (guidance section 7.9). |
| `auditcore_extrapolation.confidence` | Recalculation of the confidence level for inconclusive results (guidance section 7.7). |
| `auditcore_extrapolation.conservative` | Monetary unit sampling, conservative approach (guidance section 6.3.5). |
| `auditcore_extrapolation.design` | Population strata and the separation of the high-value (top) stratum. |
| `auditcore_extrapolation.equal_probability` | Equal-probability projection: mean-per-unit, ratio and difference estimation. |
| `auditcore_extrapolation.errors` | The single exception type of the package. |
| `auditcore_extrapolation.evaluation` | Total error rate (TER), upper limit of error and audit conclusion. |
| `auditcore_extrapolation.exclusion` | Units excluded under proportional control: extension to the original population. |
| `auditcore_extrapolation.factors` | Confidence coefficients: z values and Poisson reliability factors. |
| `auditcore_extrapolation.groups` | Groups of programmes and multi-fund programmes (guidance section 7.8). |
| `auditcore_extrapolation.limits` | Minimum sample sizes and the reliability of the precision of statistical samples. |
| `auditcore_extrapolation.methods` | Named projection methods and the single entry point :func:`project`. |
| `auditcore_extrapolation.mus` | Monetary unit sampling (MUS), standard approach, also stratified. |
| `auditcore_extrapolation.negative` | Negative sampling units: separate population and reconciliation (guidance section 4.6). |
| `auditcore_extrapolation.periods` | Sampling in several periods of the reference year (two-period and multi-period). |
| `auditcore_extrapolation.projection` | Result of a projection: projected random error, precision and derivation. |
| `auditcore_extrapolation.residual` | Residual error rate (RER) after financial corrections – Annex 3 template. |
| `auditcore_extrapolation.sources` | Source references and the derivation step shared by all estimators. |
| `auditcore_extrapolation.subsampling` | Two-stage and three-stage sampling: the error of a unit from a sub-sample. |
| `auditcore_extrapolation.units` | Audited sampling units, error classification and sample statistics. |
| `auditcore_extrapolation.web` | REST contract ``auditcore_extrapolation.evaluation/1`` (extra ``web``). |
<!-- api-overview:end -->

`auditcore_extrapolation.web` enthält den REST-Vertrag
`auditcore_extrapolation.evaluation/1` (`catalogue`, `evaluate`, `residual`,
`attributes`, `negative_units`, `export_evaluation`) für `<flowaudit-extrapolation>`; Vertrag:
[docs/ui/extrapolation-rest.md](../../docs/ui/extrapolation-rest.md).

## Profile und Konfiguration

Methoden (`METHODS`, immer ausdrücklich gewählt, keine Voreinstellung):

| Methode | Leitfaden | Schichtung | Präzision |
|---|---|---|---|
| `srs.mean_per_unit`, `srs.ratio` | 6.1.1, 6.1.2; Anhang 1, 2 | ja | N·z·s_w/√n |
| `difference` | 6.2.1, 6.2.2; Anhang 1, 3 | ja | N·z·s_w/√n, CBV und Untergrenze |
| `mus.standard` | 6.3.1, 6.3.2; Anhang 1, 4.1 | ja | z·√(Σ BV_hs²/n_hs·s_rh²) |
| `mus.ratio` | Anhang 1, 4.2 | nein | z·BV_s/√n_s·s_rq |
| `mus.conservative` | 6.3.5 | nein | SI·RF + Σ Zuschläge |
| `nonstatistical.mean_per_unit`, `.ratio`, `.pps` | 6.4.5 | ja | keine |

Aufbau der Stichprobe: ein Zeitraum (`assess`), mehrere Zeiträume
(`assess_periods`, Leitfaden 6.1.3, 6.2.3, 6.3.3, 6.3.4, 6.4.9, 7.3; nicht für
`mus.conservative` und `mus.ratio`) oder Gruppe von Programmen
(`assess_groups`, 7.8). Fehler einer Einheit aus einer Teilstichprobe:
`project_subsample`/`unit_from_subsample` (7.6, 6.5.3). Nicht schlüssige
Ergebnisse: `recalculate_confidence` (7.7). Programme über mehrere Zeiträume:
`assess_groups_over_periods`. Ausschluss (7.10): Felder `excluded_*` der
Schicht. Negative Einheiten (4.6): `split_population`.

Faktorprofile (`PROFILES`): `kom_2017_tables` (empfohlen, Werte wie gedruckt:
Tabelle 3 für z, Tabelle 4 für RF(0), Anhang 3 für RF(k); nur deren
Konfidenzniveaus) und `exact` (Normalquantil und Poisson-Obergrenze,
ungerundet, jedes Niveau). Signifikanzschwelle `MATERIALITY_RATE` = 2 %,
niedrigere Werte zulässig, höhere nicht. Formeln, Quellen je Formel und die
nachgerechneten Beispiele: [docs/referenzfaelle.md](docs/referenzfaelle.md).

## Herkunft und Charakterisierung

Neuimplementierung ohne Vorläufercode (`provenance.json`: `NEW_IMPLEMENTATION`).
Grundlage sind der KOM-Leitfaden EGESIF_16-0014-01 (20.01.2017; Fassung für
die Programmplanungszeiträume 2007–2013 und 2014–2020), für 2021–2027 die
Delegierte Verordnung (EU) 2023/67 (Art. 5 Abs. 5, Anhang II) und die
RER-Vorlage CPRE_23-0013-01 Annex 3; alle sind nur mit Fundstellen zitiert.
Nachweis: die Beispiele 6.1.1.6, 6.1.2.6, 6.2.1.6, 6.3.1.7, 6.3.2.7, 6.3.5.7
und 6.4.7 des Leitfadens sowie die Beispiele A, B, C.1, C.2 und „Negative
units“ der Vorlage sind als Tests nachgerechnet; alle 510 Faktoren aus Anhang 3
stimmen mit der exakten Poisson-Obergrenze auf zwei Stellen überein;
Eigenschaftstests (Hypothesis) prüfen die Invarianten. Die Abgrenzung zu den
Hochrechnungen in audit_designer und audit-portal steht in
[docs/abgrenzung.md](docs/abgrenzung.md).

## Bewusste Verhaltensabweichungen

Keine gegenüber einem Vorläufer (Neuimplementierung). Seit 0.3.0 prüft die
Bibliothek zusätzlich die Grenzen der Formeln: nicht proportionale Aufteilung
(allgemeine Formel statt Anhang II), Mindestumfang nach Art. 5 Abs. 5 DelVO (EU)
2023/67 mit t-Vergleichswert, Basispräzision SI × RF(0) beim MUS ohne Fehler;
Einschränkungen stehen in `limitations` (siehe CHANGELOG). Druckfehler und
Rundungen des Leitfadens sind in [docs/referenzfaelle.md](docs/referenzfaelle.md)
festgehalten.

## Abhängigkeiten

Python ≥ 3.11 und `auditcore_common==0.2.1` (gemeinsame REST-Schicht
`auditcore_common.rest` des Extras `[web]`; selbst nur Standardbibliothek). Der
Rechenkern nutzt nur die Standardbibliothek. Optional `starlette>=0.26` über
`[web]` (FastAPI nur, wenn der Consumer es installiert).
`auditcore_sampling` ist keine Laufzeitabhängigkeit: `split_top_stratum_for_plan`
nimmt jedes Objekt mit `sample_size` (z. B. dessen `SizePlan`).

## Sicherheit und Datenschutz

Rechnet nur mit übergebenen Beträgen; kein Netzwerk, keine Speicherung im
Kern. Kennungen der Einheiten sollten Vorgangsnummern sein, keine
personenbezogenen Daten. Die Routen von `[web]` validieren jede Eingabe,
begrenzen Anfragegröße und Umfang und neutralisieren Formeln im CSV-Export;
Authentisierung und Mandantentrennung liefert die einbindende Anwendung. Das
Ergebnis gibt die Entscheidungsregeln des Leitfadens wieder und ersetzt nicht
das fachliche Urteil der Prüfbehörde.

## Lizenz und Herkunftsnachweis

MIT (`LICENSE`). Freigabe des Rechteinhabers vom 22.09.2026 für die
Bibliotheken in auditcore (`USER_AUTHORIZED_MIT`); Details in `NOTICE` und
`provenance.json`.

## Änderungen

Siehe [CHANGELOG.md](CHANGELOG.md).
