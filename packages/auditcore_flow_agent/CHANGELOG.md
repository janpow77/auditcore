# Änderungen

## 0.1.1 – 2026-12-22 – Release v0.22.0

Keine Verhaltensänderung; neue Version, weil sich Paketinhalte geändert haben.

- README: Installationszeilen auf den veröffentlichten Stand gebracht (#362).
- Exakte Bindungen angehoben: `auditcore_common==0.2.2`.

## 0.1.0 – 2026-10-03

- Eigenständige Bibliothek mit dauerhafter Auftragswarteschlange und atomarer Ressourcenvergabe.
- Bereichsgebundene Abhängigkeiten, Kapazitätsprüfung und Bevorzugung schneller freier Rechner.
- Trainingsreservierungen, kontrollierte Rechnerfreigabe und Fortschrittsfristen.
- Begrenzte Wiederholungen, isolierte fehlerhafte Aufträge und Schutz vor verspäteten Ergebnissen.
- POSIX-Prozesswächter mit Prozessgruppen, absoluter Frist und begrenztem Ausgabepuffer.
