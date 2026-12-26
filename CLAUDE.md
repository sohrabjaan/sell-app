# Sell-App

Test-App zum Verkaufen gebrauchter Sachen (Kleider, Elektronik, Möbel, alles Mögliche).
Ziel ist Lernen und Ausprobieren, Effizienz ist zweitrangig. Claude übernimmt die Umsetzung.

## Arbeitsweise
- Auf Deutsch antworten.
- Sohrabs Annahmen hinterfragen, bevor sie zu Code werden.

## Umfang
- Fotos und kurze Notiz pro Gegenstand, KI erzeugt daraus die Inseratsdaten.
- Eine `item.json` pro Gegenstand ist die einzige Quelle. Exporte werden daraus erzeugt und nie von Hand bearbeitet oder zurückgelesen.
- Export-Dateien für eBay, Tutti, Kleinanzeigen, Ricardo und Vinted. Willhaben (Österreich) ist vorerst ausgelassen.
- Schwerpunkt Schweiz mit Tutti und Ricardo (CHF), dazu Deutschland mit eBay, Kleinanzeigen und Vinted (EUR).
- Einfache Review-Oberfläche, später Hosting für die Nutzung am Handy.

## item.json
Felder: `id`, `status`, `kategorie`, `titel`, `beschreibung`, `zustand`, `preis` (Liste mit Betrag, Währung, Quelle, höchstens ein Eintrag pro Währung), `standort` (CH oder DE, wo der Gegenstand liegt), `versand` (abholung, versand, beides), `merkmale`, `offene_fragen`, `fotos`, `plattformen`.
Verbindliche Definition: `sellapp/modell.py`.

**Nie erfinden.** Was auf dem Foto nicht erkennbar ist und nicht in der Notiz steht, kommt in `offene_fragen`. Unbekannte Werte bleiben `null`.

## Technik
- Python, Inserate auf Deutsch.
- Die Claude API kommt später, zuerst wird mit Beispieldaten gearbeitet.
- API-Keys nie ins Repo. Sie gehören in `.env` (steht in `.gitignore`).
- Das Repo ist öffentlich: Echte Gegenstände und Fotos liegen in `daten/`, das git ignoriert. Ins Repo kommen nur die Beispiele.
- Der Telegram-Bot in `bot/` ist JavaScript auf Cloudflare Workers und legt Fotos im privaten Repo `sell-app-daten` ab. Gründe in `docs/BOT.md`.

## Befehle
- Einrichten: `pip install -e ".[dev]"`
- Entwürfe für neue Fotos anlegen: `python -m sellapp anlegen <ordner>`
- Prüfen: `python -m sellapp pruefen beispiele`
- Exportieren: `python -m sellapp export beispiele --ziel export`
- Tests: `python -m pytest`, Bot: `cd bot && node --test`

Der Plan mit offenen Entscheidungen steht in `docs/PLAN.md`.
