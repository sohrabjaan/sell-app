# Sell-App

Test-App, die aus einer `item.json` pro Gegenstand Inserate für eBay, Tutti, Kleinanzeigen, Ricardo und Vinted erzeugt.

```
pip install -e ".[dev]"
python -m sellapp pruefen beispiele
python -m sellapp export beispiele --ziel export
```

Eigene Gegenstände kommen nach `daten/<id>/` mit `item.json`, `notiz.txt` und einem Ordner `fotos/`. Git ignoriert `daten/`, weil dieses Repo öffentlich ist.

Der Export schreibt pro Anbieter und Gegenstand einen Ordner mit `inserat.txt` zum Kopieren und nummerierten Fotos ohne Standortdaten. Für eBay entsteht zusätzlich `ebay/entwuerfe.csv`.

Fotos vom Handy nimmt ein Telegram-Bot an: [docs/BOT.md](docs/BOT.md)

Plan und offene Entscheidungen: [docs/PLAN.md](docs/PLAN.md)
