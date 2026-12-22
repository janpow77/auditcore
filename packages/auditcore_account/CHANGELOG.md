# Änderungen

## 0.1.2 – 2026-12-22 – Release v0.22.0

Keine Verhaltensänderung; neue Version, weil sich Paketinhalte geändert haben.

- README: Installationszeilen auf den veröffentlichten Stand gebracht (#362).
- Exakte Bindungen angehoben: `auditcore_auth==0.1.3`.

## 0.1.1 – 2026-09-30

Zugangsformulare prüfen die beim Öffnen gelesene Kontorevision atomar in derselben
Transaktion wie Passwortzuweisung, Einladung und Passwort-Reset. Veraltete Formulare
werden mit einem Konflikt abgewiesen und verändern weder Zugangsdaten noch Einladungen.

## 0.1.0 – 2026-09-29

Erste Implementierung gemeinsamer Konten, Mandanten, Rollen, Zugangsabläufe,
Corporate Design, Begrüßung, Fach-Erweiterungen und Bildverwaltung. Gemeinsamer
Formularadapter für native Vue- und React-Oberflächen. Noch nicht veröffentlicht.
