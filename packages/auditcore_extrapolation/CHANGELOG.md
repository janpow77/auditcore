# Changelog auditcore_extrapolation

## 0.3.2 – 2026-12-22 – Release v0.22.0

- **Erläuterung der Auswertung in amtlichen Begriffen:** Die Zeilen von
  `explanation` sprechen von „extrapoliertem Fehler“, „Genauigkeit der
  Stichprobe“, „oberer Fehlergrenze“, „systembedingten“ und „berichtigten“
  anomalen Fehlern (Art. 2 und 8 DelVO (EU) 2023/67). Das Konfidenzniveau
  steht in deutscher Schreibweise mit Leerzeichen („80 %“ statt „80%“).
  Feldnamen und Zahlen bleiben unverändert.
- README: Installationszeilen auf den veröffentlichten Stand gebracht (#362).
- Exakte Bindungen angehoben: `auditcore_common==0.2.2`.

## 0.3.1 – 2026-11-25

- **Export mit RER:** `POST /evaluate/export` (`export_evaluation`) nimmt
  optional `residual` mit dem Körper von `/residual` an und rechnet die
  Restfehlerquote daraus neu. Die CSV-Datei erhält den Abschnitt
  „Restfehlerquote (RER) nach Finanzkorrekturen“ mit Quelle, Fingerabdruck,
  Signifikanzschwelle, gerundeter RER, Überschreitung, bei „entfällt“ der
  Begründung (`not_applicable`) und dem Wortlaut der Vorlage, den Hinweisen
  (`notes`) und den Zeilen A–M; die JSON-Datei enthält die Antwort von
  `/residual` unter `residual` (`null` ohne RER, neues Feld). Bisher enthielt der
  Export weder die RER noch die Begründung. Weil Prüfpopulation und TER der RER
  frei eingegeben werden können, gleicht der Export die Zeilen A und D mit
  Buchwert und TER der Auswertung ab: CSV-Zeile „Abgleich mit der Hochrechnung“
  (bei Abweichung mit den Werten der Hochrechnung), JSON-Feld
  `residual_matches_evaluation` (neu). Ein fehlerhaftes `residual` lehnt die
  Anfrage mit Feldhinweis `residual: …` und dem Status und Code des
  ursprünglichen Fehlers ab. Der Fingerabdruck der Auswertung
  bleibt der von `/evaluate`; Anfragen ohne `residual` ergeben dieselbe CSV-Datei
  wie bisher. Vertragsname unverändert `evaluation/1`.
- UI-Fixtures (`tools/ui_fixtures.py`) neu erzeugt, dazu
  `extrapolation-residual-within.json` (RER unter der Schwelle, negatives J).

## 0.3.0 – 2026-11-23

Korrekturen nach der Prüfung vom 23.11.2026. Ergebnisse können sich ändern.
Der REST-Vertrag `evaluation/1` erhält neue Felder; geändert ist zudem der
Wert von `not_applicable` der RER (deutsche Begründung statt Vorlagenwortlaut,
dieser steht jetzt in `not_applicable_template`).

- **Geschichtete Präzision bei nicht proportionaler Aufteilung:** Die Formel
  N × z × s_w / √n (Anhang II DelVO (EU) 2023/67, Leitfaden 6.1.2.4/6.2.2.4)
  setzt n_h = n × N_h / N voraus. Weicht die Aufteilung ab (`is_proportional`),
  rechnet die Bibliothek mit SE = z × √(Σ N_h² s_h² / n_h)
  (`general_stratified_precision`), nennt den Wert der Anhang-Formel in einer
  Warnung und weist den Schritt „Präzision (nicht proportionale Aufteilung)“
  aus. Beispiel: 285 302 € → 637 955 €, Ergebnis „nicht schlüssig“ statt
  „nicht wesentlich“.
- **Mindestumfang (Art. 5 Abs. 5 DelVO (EU) 2023/67):** Unter 30 geprüften
  Einheiten (über alle Zeiträume) Warnung und Einschränkung, bei einer
  Zufallsschicht zusätzlich der Vergleichswert mit dem t-Quantil
  (`extra.minimum_sample`, `TComparison`); maßgeblich bleibt z. Unter 3
  Einheiten je Zufallsschicht Warnung und Einschränkung mit Fundstelle. Bei
  der Basispräzision SI × RF(0) (MUS ohne Fehler) entfällt der t-Vergleich,
  weil sie eine Poisson-Grenze ist und nicht auf z beruht.
- **MUS-Standardansatz ohne Fehler:** Statt SE = 0 gilt die Basispräzision
  SI × RF(0) (Leitfaden 6.3.5.5), ebenso bei MUS-Verhältnisschätzung ohne
  systemische Fehler; Formelwert in `extra.zero_errors`. In allen anderen
  Fällen mit Präzision 0 oder Schichten ohne Streuung wird die Einschränkung
  ausgewiesen.
- Neue Felder `Projection.limitations` und `TotalErrorRate.limitations`; die
  Erläuterung beginnt dann mit „Eingeschränkte Aussagekraft“.
- **Konservativer Ansatz:** Basispräzision und erster Zuschlag verwenden
  dasselbe RF(0) = 2,31 (Tabelle 4 des Leitfadens, 90 %); vorher nahm der
  erste Zuschlag 2,30 aus Anhang 3. Begründung: Der Text von 6.3.5.5 rechnet
  den ersten Zuschlag mit (RF(1) − RF(0) − 1) = (3,89 − 2,31 − 1) = 0,58, also
  mit dem Wert aus Tabelle 4, mit dem auch die Basispräzision SI × RF(0)
  gebildet wird. Ein RF(0) für beide Schritte hält die Rechnung in sich
  stimmig; 2,31 ist zudem die aufgerundete und damit vorsichtigere Fassung des
  Poisson-Werts −ln 0,10 = 2,3026, die Anhang 3 als 2,30 druckt. Das
  Rechenbeispiel 6.3.5.7 mischt beide Werte. Wirkung: Faktor des ersten
  Zuschlags 0,58 statt 0,59; die Basispräzision bleibt unverändert. Im
  Beispiel 6.3.5.7 (SI 30.881.485 €) sinkt der erste Zuschlag um
  0,01 × t₁ × SI, bei einem Fehleranteil t₁ ≤ 1 um höchstens 308.815 €
  (0,24 % der ULE 126.869.926 €); die Zeile ist im Leitfaden nicht gedruckt.
  Die Umstellung gilt für jedes Niveau der Tabelle 4: Wo sie von Anhang 3
  abweicht, ändert sich der erste Zuschlag ebenso (70 %: 1,21 statt 1,20;
  50 %: 0,70 statt 0,69). Niveaus, die Tabelle 4 nicht enthält, ergeben beim
  Profil `kom_2017_tables` einen Eingabefehler; dann das Profil `exact`
  wählen. `reliability_factor(0, …)` gibt weiterhin den gedruckten Wert von
  Anhang 3 zurück (2,30 bei 90 %).
- Herleitung: „Gesamtfehler / BV“, „ULE = Gesamtfehler + SE“, „CBV = BV −
  Gesamtfehler“ statt „TER“ für den Betrag.
- RER: deutsche Begründung in `not_applicable` („Entfällt: Restfehlerquote nicht
  über der Signifikanzschwelle von 2 %.“), Wortlaut der Vorlage in
  `not_applicable_template`; neues Feld `residual_negative` und Hinweis bei
  negativem J/K (nicht auf null begrenzt).
- Meldung zu leeren Schichten nennt die Schicht: „Schicht 'B': Mindestens eine
  geprüfte Einheit erforderlich.“
- Quellen: DelVO (EU) 2023/67 als Rechtsgrundlage 2021–2027; EGESIF_16-0014-01
  als Fassung für 2007–2013 und 2014–2020 gekennzeichnet.
- MUS-Verhältnisschätzung: Kennzahlen der Schicht auch bei Quote 0.
- Zielwerttests `tests/test_zielwerte_hochrechnung.py` (unabhängig nachgerechnet).

## 0.2.1 – 2026-10-17

- Extra `dev`: Testabhängigkeit `auditcore_sampling==0.2.5`.
- Begriff: Meldungen, Ergebnistexte, Herleitung (`TE = Signifikanzschwelle × BV`), RER-Zeile L und die Excel-/CSV-Zusammenfassung nennen die 2-%-Schwelle „Signifikanzschwelle“ statt „Wesentlichkeitsschwelle“ bzw. „Wesentlichkeit“ (DelVO (EU) 2023/67, Anhang I Nr. 1; VO (EU) 2021/1060, Anhang XX Nr. 5.9). Bezeichner (`materiality_rate`, `MATERIALITY_RATE`), Ergebniscodes (`material`, `not_material`, `inconclusive`) und REST-Vertrag bleiben unverändert; die englische Bezeichnung bleibt „materiality threshold“.

## 0.2.0 – 2026-10-03

- Ausschluss und Ersetzen von Einheiten nach verhältnismäßiger Kontrolle
  (Leitfaden 7.10): `Stratum.excluded_*`, Erweiterung auf die ursprüngliche
  Grundgesamtheit je Schicht, `extension_factor`; Referenzfälle 7.10.3.1 b–7.10.3.4.
- Negative Stichprobeneinheiten (4.6): `split_population`, `review_negative_units`,
  REST `POST /negative-units`.
- Discovery- und Stop-or-go-Stichprobe (7.9.6) mit exakter Binomialgrenze:
  `evaluate_discovery`, `evaluate_stop_or_go`, `upper_deviation_limit`;
  `POST /attributes` mit `approach`.
- Programme über mehrere Zeiträume (6.3.4 + 7.8): `assess_groups_over_periods`;
  REST erlaubt `group` zusammen mit `periods`.
- Stichprobe in mehreren Zeiträumen (Leitfaden 6.1.3, 6.2.3, 6.3.3, 6.3.4,
  6.4.9, 7.3, Anhang 2): `Period`, `project_periods`, `assess_periods`,
  `combined_precision`.
- Zwei- und dreistufige Stichprobe, ETC mit Lead-Partner und Partner-Stichprobe
  (7.6, 6.4.10, 6.5.3): `SubSample`, `project_subsample`, `unit_from_subsample`.
- Neuberechnung des Konfidenzniveaus (7.7) mit Tabelle 1 aus 3.2.1:
  `recalculate_confidence`, `system_confidence_level`.
- Gruppen von Programmen (7.8): `assess_groups`.
- Merkmalsstichprobe für Systemprüfungen (7.9.3–7.9.5): `evaluate_attributes`
  (mit Wurzel in der Präzision; Formelfehler des Leitfadens dokumentiert).
- REST `evaluation/1` abwärtskompatibel erweitert (`periods`, `group`,
  `subsample`, `system_assessment`, `required_confidence_level`,
  `population_units`; Antwort `design`, `subsamples`, `groups`,
  `confidence_recalculation`), neuer Endpunkt `POST /attributes`.
- Fehlerbehebung: Der konservative MUS-Ansatz scheiterte an Konfidenzniveaus aus
  Tabelle 4 ohne z-Wert in Tabelle 3 (50 %, 75 %, 85 %, 99 %).
- Referenzfälle 6.1.3.6, 6.2.3.6, 6.3.3.7, 6.3.4.7, 6.4.9.1, 6.4.9.2,
  6.5.3.3.2, 7.3.2.2, 7.6.5, 7.7, 7.8.2, 7.9.5; Abdeckungsliste in
  `docs/abgrenzung.md`.

Keine Verhaltensänderung: `web._contract.Reader` prüft das JSON-Objekt über
`auditcore_common.rest.json_object` (Meldung und Status unverändert).

## 0.1.0 – 2026-09-26 – Paketstand für Release v0.4.2 (erste Veröffentlichung)

Erste Fassung (Neuimplementierung nach EGESIF_16-0014-01 und CPRE_23-0013-01 Annex 3).

- Hochrechnung und Präzision: einfache Zufallsstichprobe (Mittelwert- und
  Verhältnisschätzung, geschichtet), Differenzenschätzung (mit korrigiertem
  Buchwert und Untergrenze), MUS-Standardansatz (geschichtet, Hochwertschicht),
  MUS-Verhältnisschätzung bei systemischen Fehlern, konservativer MUS-Ansatz
  (Basispräzision und Zuschläge), nicht-statistische Stichproben (gleiche
  Wahrscheinlichkeit, wertproportional) mit Prüfung nach Art. 79 Abs. 2 CPR.
- Trennung der Hochwertschicht (`split_top_stratum`, iterativ nach 6.3.1.3),
  auch mit einem Stichprobenplan aus `auditcore_sampling`.
- Fehlerklassen: zufällig, systemisch (abgegrenzt), anomal (nur mit
  Begründung; korrigiert nicht in der TER).
- Gesamtfehlerquote mit Wesentlichkeitsschwelle, Fehlerobergrenze und Ergebnis
  nach 4.12/6.4.6; Restfehlerquote getrennt nach Annex 3 (Decimal, ROUND(K; 4)).
- Faktorprofile `kom_2017_tables` und `exact`; jede Formel mit Fundstelle.
- REST-Vertrag `auditcore_extrapolation.evaluation/1` (`[web]`): `/profiles`,
  `/evaluate`, `/evaluate/export` (CSV/JSON), `/residual`; REST-Grundlage aus
  `auditcore_common.rest` (Pflichtabhängigkeit `auditcore_common==0.1.1`).
