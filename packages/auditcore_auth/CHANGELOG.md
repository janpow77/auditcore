# Changelog – auditcore_auth

## 0.1.3 – 2026-12-22 – Release v0.22.0

Keine Verhaltensänderung; neue Version, weil sich Paketinhalte geändert haben.

- README: Installationszeilen auf den veröffentlichten Stand gebracht (#362).

## 0.1.2 – 2026-10-03

Gemeinsamer Release v0.6.0 mit aktuellem Paketstand, Dokumentation und
exakt gebundenen internen Abhängigkeiten.

## 0.1.1 – 2026-09-26 – Paketstand für Release v0.4.2

Keine Verhaltensänderung. README mit den Installationsangaben aus Release v0.4.1.

## 0.1.0 – 2026-09-25

- Passwort-Hashing mit den Profilen `bcrypt`, `bcrypt-passlib` und `argon2id`;
  Verifikation aller gespeicherten bcrypt- und argon2-Formate unabhängig vom
  Profil, Rehash-Signal (`check`, `verify_and_update`), strikte Formatprüfung vor
  dem Backend, Blindprüfung bei fehlendem Hash, 72-Byte-Regel auch unter bcrypt 5.
- JWT über PyJWT: Profile mit Algorithmus-Allowlist (kein `none`, keine
  HMAC/Public-Key-Mischung), Claim-Reihenfolge, festen Claims, Pflicht-Claims
  (`exp` immer), Leeway, Tokentypen, Schlüssel- und Tokenlängen; injizierbare,
  zeitzonenbewusste Uhr.
- Kompatibilitätsprofile für neun Anwendungen (byteweise identische Token,
  alle bisherigen Token und Hashes gültig); Charakterisierung mit 19
  ausgestellten Token, 153 Prüffällen und 90 Passwortfällen der Originale.
- Extra `fastapi`: Bearer-Dependency mit 401 und `WWW-Authenticate` nach RFC 6750.
- `constant_time_equals` für Geheimnisvergleiche.
