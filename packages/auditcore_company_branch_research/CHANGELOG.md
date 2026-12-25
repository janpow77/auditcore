# Änderungen

## 0.3.1 – 2026-12-25 – Release v0.23.1
Kommt eine Trefferart bei einer Einrichtung in mehreren Stärken vor, zählt jetzt immer die höchste. Bisher hing es vom Zufall des jeweiligen Prozesses ab, welche zählte; Punkte und Reihenfolge der Kandidaten konnten sich deshalb bei gleichen Daten unterscheiden. Betroffen sind Zeilen, deren Treffergründe nicht nur aus `match_row` stammen. Die Methode `belegstaerke` trägt die Fassung 1.2.
Löst eine Entscheidung mehrere frühere ab, stehen deren Belege in fester Reihenfolge. Verstößt eine Nachricht mehrfach gegen den Vertrag der Firmendatenbank, nennt die Meldung immer denselben Verstoß.

## 0.3.0 – 2026-12-25 – Release v0.23.0
Neues Unterpaket `database`: Suche und Firmendatenbank sind getrennt. `CompanySearch` sucht je nach Einstellung ohne Firmendatenbank, mit einer Firmendatenbank auf demselben Rechner oder im Netz. Jede Antwort nennt Herkunft, Datenstand, Fassung der Schnittstelle und Einschränkungen.
Ohne Firmendatenbank entsteht beim ersten Gebrauch eine lokale SQLite-Datei für Funde, Suchläufe, Belege und Entscheidungen. Vor jeder Aktualisierung wird sie gesichert; beschädigte, fremde und neuere Dateien werden gemeldet und nicht verändert.
Fällt die Firmendatenbank aus, sucht der Baustein mit eigenen Funden und direktem Abruf weiter und meldet das. Lässt sich die lokale Datei nicht beschreiben, gelten eigene Funde und Entscheidungen weiter; die Antwort meldet, dass Neues nicht gespeichert ist. Der Vertrag steht als JSON-Schema in `data/company_database_contract.json`.
Antworten der Firmendatenbank bleiben je Anfrage als letzter Stand lokal gespeichert. Stärker geminderte ersetzen einen besseren Stand nicht; die Antwort meldet das. Fällt sie aus, nutzt die Suche diesen Stand, nennt sein Datum und ruft zusätzlich direkt ab. Verweigert sie die Anmeldung, bleibt auch der letzte Stand verschlossen.
`CompanySearch.branches` liest die Branchensuche der Firmendatenbank (Vertrag 1.1) mit Gruppe, Code, Stand, Herkunft und Begründung je Treffer. Das Bundesland ist Pflicht, leer heißt alle Länder. Gegenstellen mit Vertrag 1.0 funktionieren weiter.
Der letzte Stand verfällt nach einstellbarer Frist, Vorgabe 90 Tage. In der Firmendatenbank gelöschte Firmen und Belege verschwinden beim ersten Kontakt und danach höchstens stündlich auch lokal, bei einem Ausfall erst nach dem nächsten Kontakt oder mit dem Verfall. Ein gekürzter Stand ist gekennzeichnet. Ein gescheiterter Abgleich gilt nicht als Ausfall. Suchläufe speichern von Firmen der Firmendatenbank nur die Kennung.
Ungültige Webadressen und unbekannte Angaben zur Weitergabe verwerfen nicht mehr die ganze Antwort. Einträge mit untersagter Weitergabe gibt der Baustein nie aus. `CompanySearch.still_there` fragt für selbst gespeicherte Firmen und Belege, ob die Firmendatenbank sie noch ausgibt: vorhanden, nicht mehr vorhanden oder nicht geprüft. Fehlt auffällig viel auf einmal, gilt es erst nach einer späteren Bestätigung, ebenso beim Abgleich des letzten Stands. Belege nennen, ob sie weitergegeben werden dürfen und ob ihre Adresse den einzelnen Satz oder nur die Quellseite öffnet. Suchwörter mit bis zu vier Zeichen treffen nur ganze Wörter.
Eigene Funde gehen nur über `preview` und `send` als Vorschlag an die Firmendatenbank. Suchbegriffe und Projektdaten bleiben lokal. Vollständige Links gehen nur bei ausdrücklich genannten Quellen hinaus.
Zeilen bleiben gültig, bis eine neuere Fassung mit derselben `Satz_ID` kommt. Ohne `Satz_ID` bleiben abweichende Fassungen nebeneinander und gekennzeichnet. Einzelne nicht speicherbare Zeichen werden ersetzt und gemeldet.
`group_candidates` liefert dasselbe Ergebnis in kürzerer Zeit.
Die bisherigen Funktionen sind unverändert und weiterhin ohne Netz und Datenbank.

## 0.2.0 – 2026-12-22 – Release v0.22.0
Erste Veröffentlichung im Paketindex, als Wheel und als Debian-Paket. Das Extra `funding` bindet auditcore_funding_sources 0.1.8 und auditcore_harvest 0.1.6.

Trefferregeln je Registerzeile (load_rules, match_row) mit den Stärken stark, mittel und schwach: Fachwort, Förderbereich, Patentklasse, Projektziel, Fachklassifikation, Wortstamm und Namensbestandteil.
group_candidates bildet eine Zeile je Einrichtung mit Originalnamen, Belegen, Sortierpunkten und Stand (neu, bekannt, im Bestand, abgelehnt, zurückgestellt, neuer Beleg). company_key vergleicht Namen ohne Rechtsform und Abteilungszusatz, similar_names nennt ähnliche Bestandsnamen. name_key bleibt unverändert.
Profil biotech_recall 1.3.0 mit den neuen Regelfeldern, Begriffe unverändert.
Methodenverzeichnis (methods, method) und Messwerte mit Methode, Fassung und Belegen: activity_intensity, evidence_strength, innovation_signals, sector_summary, network_summary und period_compare, dazu der Steckbrief über profile. Fehlende Belege ergeben „nicht belegt“ und nie 0.
Entscheidungen brauchen Zeitpunkt, Namen, Schlüssel und Belege; die jüngste gilt. Sie wirken nicht auf gleiche Namen an anderen Orten. Ein Bestandsname an anderem Ort wird zur Klärung vorgelegt.
Kreiswerte mit Vertrauensbereich und geglätteter zweiter Ansicht, Rollen und eigene Forschung, drei Zustände der Webseite, Gründe je Veränderung im Zeitvergleich, Stichproben mit Obergrenze (sample_result), Güte je Schritt (step_quality) und Trichter je Lauf (run_funnel). Methoden nennen Zweck und ungeeignete Verwendung.
activity_intensity und innovation_signals nehmen über own_names die Namen der Einrichtung auf. Frühere Kandidaten (previous) werden je Tupel Candidate.keys übergeben. Passt ein Kandidat ohne Ort nur über den Namen zum Bestand, steht das als Hinweis da.
Verzeichniseinträge sind ein eigener, schwacher Treffergrund und kein Tätigkeitsbeleg.
assess normalisiert Suchbegriffe nur noch einmal; die Ergebnisse sind unverändert.

## 0.1.5 – nicht einzeln veröffentlicht
Einrichtungsart je Treffer (Unternehmen, Forschung, Hochschule, Behörde, Verband, Klärung) über organisation. load_candidates übernimmt Typ, Ort und ausführende Stelle. missing meldet erwartete Einrichtungen, die im Ergebnis fehlen.

## 0.1.4
Optionales Suchprofil biotech_recall und lokaler Namensabgleich öffentlicher Beihilfemeldungen über state_aid_candidates.

## 0.1.3
Strengere Referenzschlüssel, getrennte Verbundkennungen, Prüfung von Leerwerten und optionaler Import öffentlicher Förderlisten.
Abdeckung gegen amtliche Zählungen, zufällige Prüfstichprobe mit Übereinstimmungsintervall, Netzwerksuche über gemeinsame Verbünde und Veränderungssuche zwischen zwei Ständen.

## 0.1.2
Versionierte Branchenprofile und tabellarische Kandidatenimporte für Verzeichnisse und Fördervorhaben.

## 0.1.1
Profilvalidierung, mehrdeutige Impressen, strukturierte Adressen, WZ-Prüfgründe, originale Textauszüge und gemeinsame Wortgrenzen.

## 0.1.0
Erster lokaler Prüfstand für Branchensuche und Belegabgleich.
