"""Kommandozeile: python -m sellapp anlegen|pruefen|export <ordner>"""

import argparse
import sys
from pathlib import Path

from pydantic import ValidationError

from .export import exportiere
from .modell import Item, Status, lade_item, lege_entwurf_an, nicht_erfasste_fotos


def _meldung(fehler: Exception) -> str:
    if isinstance(fehler, ValidationError):
        return "; ".join(
            ": ".join(filter(None, [".".join(map(str, e["loc"])), e["msg"]]))
            for e in fehler.errors()
        )
    return str(fehler)


def _lade_alle(wurzel: Path) -> tuple[list[tuple[Path, Item]], bool]:
    geladen, alles_ok = [], True
    for datei in sorted(wurzel.glob("*/item.json")):
        try:
            item = lade_item(datei.parent)
        except (ValueError, OSError) as fehler:
            print(f"FEHLER  {datei.parent.name}: {_meldung(fehler)}")
            alles_ok = False
            continue
        geladen.append((datei.parent, item))
    if not geladen and alles_ok:
        print(f"FEHLER  keine item.json unter {wurzel} gefunden")
        alles_ok = False
    return geladen, alles_ok


def _anlegen(wurzel: Path) -> int:
    """Legt für jeden Eingang ohne item.json einen leeren Entwurf an."""
    alles_ok = True
    for fotos in sorted(wurzel.glob("*/fotos")):
        ordner = fotos.parent
        if (ordner / "item.json").exists():
            continue
        try:
            item = lege_entwurf_an(ordner)
        except (ValueError, OSError) as fehler:
            print(f"FEHLER  {ordner.name}: {_meldung(fehler)}")
            alles_ok = False
            continue
        print(f"NEU     {item.id}: {len(item.fotos)} Foto(s)")
    for notiz in sorted(wurzel.glob("*/notiz.txt")):
        if not (notiz.parent / "fotos").exists():
            print(f"FEHLER  {notiz.parent.name}: Notiz ohne Fotos")
            alles_ok = False
    return 0 if alles_ok else 1


def _pruefen(gegenstaende: list[tuple[Path, Item]]) -> None:
    for ordner, item in gegenstaende:
        print(f"OK      {item.id} ({item.status})")
        if item.status == Status.ENTWURF:
            for angabe in item.fehlende_angaben():
                print(f"        fehlt: {angabe}")
        for frage in item.offene_fragen:
            print(f"        offen: {frage.frage}")
        for foto in nicht_erfasste_fotos(ordner, item):
            print(f"        nicht in item.json: fotos/{foto}")


def main(argumente: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sellapp")
    befehle = parser.add_subparsers(dest="befehl", required=True)
    for name, hilfe in (
        ("anlegen", "leere item.json für neue Fotos schreiben"),
        ("pruefen", "item.json prüfen"),
        ("export", "Export-Dateien schreiben"),
    ):
        befehl = befehle.add_parser(name, help=hilfe)
        befehl.add_argument("ordner", type=Path, help="Ordner mit einem Unterordner pro Gegenstand")
        if name == "export":
            befehl.add_argument("--ziel", type=Path, default=Path("export"))
    args = parser.parse_args(argumente)

    if args.befehl == "anlegen":
        return _anlegen(args.ordner)

    gegenstaende, alles_ok = _lade_alle(args.ordner)
    if args.befehl == "pruefen":
        _pruefen(gegenstaende)
        return 0 if alles_ok else 1

    try:
        inserate = exportiere(gegenstaende, args.ziel)
    except (ValueError, OSError) as fehler:
        print(f"FEHLER  {fehler}")
        return 1
    for _, item in gegenstaende:
        if item.status != Status.BEREIT:
            print(f"ÜBERSPRUNGEN  {item.id}: Status ist '{item.status}'")
        elif not any(p.status == "geplant" for p in item.plattformen.values()):
            print(f"ÜBERSPRUNGEN  {item.id}: kein Anbieter mit Stand 'geplant' unter plattformen")
    for inserat in inserate:
        name = f"{inserat.item.id} bei {inserat.anbieter}"
        if inserat.fehler:
            print(f"BLOCKIERT     {name}: {'; '.join(inserat.fehler)}")
            # Anders als eine Anbieterregel ist ein kaputtes Foto ein Fehler in den Daten.
            alles_ok = alles_ok and not inserat.foto_defekt
        else:
            print(f"EXPORTIERT    {name}")
    return 0 if alles_ok else 1


if __name__ == "__main__":
    sys.exit(main())
