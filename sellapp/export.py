"""Erzeugt aus geprüften Gegenständen die Dateien für jeden Anbieter."""

import csv
import html
import shutil
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from PIL import Image, ImageOps

from .anbieter import REGELN
from .modell import Anbieter, Item, Status, Versand, Zustand

EBAY_SPALTEN = [
    "Action(SiteID=Germany|Country=DE|Currency=EUR|Version=1193|CC=UTF-8)",
    "Custom label (SKU)",
    "Category ID",
    "Title",
    "UPC",
    "Price",
    "Quantity",
    "Item photo URL",
    "Condition ID",
    "Description",
    "Format",
]
VERSAND_TEXT = {
    Versand.ABHOLUNG: "Nur Abholung",
    Versand.VERSAND: "Nur Versand",
    Versand.BEIDES: "Abholung oder Versand",
}
# Nur Ordner mit dieser Datei werden beim nächsten Export geleert.
MARKER = ".sellapp-export"


class FotoDefekt(ValueError):
    pass


@dataclass
class Inserat:
    """Ein Gegenstand, übersetzt in die Regeln eines Anbieters."""

    item: Item
    anbieter: Anbieter
    titel: str = ""
    beschreibung: str = ""
    preis: Decimal | None = None
    zustand: str = ""
    kategorie_id: str | None = None
    fotos: list[str] = field(default_factory=list)
    hinweise: list[str] = field(default_factory=list)
    fehler: list[str] = field(default_factory=list)
    foto_defekt: bool = False


def _kuerze(text: str, laenge: int) -> str:
    if len(text) <= laenge:
        return text
    # Ein Zeichen mehr ansehen: Endet dort ein Wort, bleibt es ganz.
    kopf, leer, _ = text[: laenge + 1].rpartition(" ")
    return (kopf if leer else text[:laenge]).rstrip(" ,;-–")


def _beschreibung(item: Item) -> str:
    teile = [item.beschreibung]
    if item.merkmale:
        teile.append("\n".join(f"{m.name}: {m.wert}" for m in item.merkmale))
    return "\n\n".join(teile)


def erstelle_inserat(item: Item, anbieter: Anbieter) -> Inserat:
    """Übersetzt einen Gegenstand mit Status 'bereit'. Probleme stehen in `fehler`."""
    regeln = REGELN[anbieter]
    plattform = item.plattformen[anbieter]
    inserat = Inserat(item, anbieter, kategorie_id=plattform.kategorie_id)

    if item.kategorie in regeln.verboten:
        inserat.fehler.append(f"Kategorie '{item.kategorie}' ist bei {regeln.name} nicht vorgesehen")

    if item.standort != regeln.land:
        inserat.fehler.append(f"liegt in {item.standort}, {regeln.name} ist für {regeln.land} vorgesehen")
    if item.versand not in regeln.versandarten:
        inserat.fehler.append(f"'{VERSAND_TEXT[item.versand]}' geht bei {regeln.name} nicht")

    titel = plattform.titel or item.titel
    inserat.titel = _kuerze(titel, regeln.max_titel) if regeln.max_titel else titel
    if inserat.titel != titel:
        inserat.hinweise.append(
            f"Titel auf {regeln.max_titel} Zeichen gekürzt. "
            f"Eigenen Titel unter plattformen.{anbieter}.titel setzen."
        )

    inserat.beschreibung = _beschreibung(item)
    zu_lang = regeln.max_beschreibung and len(inserat.beschreibung) > regeln.max_beschreibung
    if zu_lang:
        inserat.fehler.append(f"Beschreibung länger als {regeln.max_beschreibung} Zeichen")

    preise = [plattform.preis] if plattform.preis else item.preis
    preis = next((p for p in preise if p.waehrung == regeln.waehrung), None)
    if preis is None:
        # Bewusst keine Umrechnung: Ein Preis ist eine Entscheidung, kein Kurs.
        inserat.fehler.append(
            f"Preis in {regeln.waehrung} fehlt"
        )
    else:
        inserat.preis = preis.betrag
        if preis.quelle == "ki_schaetzung":
            inserat.hinweise.append("Preis ist eine KI-Schätzung, bitte bestätigen.")
        if anbieter == Anbieter.RICARDO and (preis.betrag < 1 or preis.betrag * 20 % 1):
            inserat.fehler.append("Ricardo verlangt mindestens CHF 1.00 in 5-Rappen-Schritten")

    if item.zustand in regeln.zustand:
        inserat.zustand = regeln.zustand[item.zustand]
    else:
        inserat.fehler.append(f"Zustand '{item.zustand}' gibt es bei {regeln.name} nicht")

    inserat.fotos = item.fotos[: regeln.max_fotos]
    if weg := len(item.fotos) - len(inserat.fotos):
        inserat.hinweise.append(f"{weg} Foto(s) weggelassen, erlaubt sind {regeln.max_fotos}.")

    if anbieter == Anbieter.EBAY:
        if not (inserat.kategorie_id or "").isdecimal():
            inserat.fehler.append("eBay braucht eine Kategorienummer (plattformen.ebay.kategorie_id)")
        inserat.hinweise.append(
            f"Lieferung im Entwurf festlegen: {VERSAND_TEXT[item.versand]}."
        )
        inserat.hinweise.append("Fotos beim Fertigstellen des Entwurfs von Hand hochladen.")
        if item.zustand == Zustand.DEFEKT:
            inserat.hinweise.append("Zustand im Entwurf auf 'Als Ersatzteil / defekt' stellen.")
    if not regeln.grenzen_belegt:
        inserat.hinweise.append("Längen- und Fotogrenzen sind nicht vom Anbieter bestätigt.")
    inserat.hinweise += [f"Noch offen: {f.frage}" for f in item.offene_fragen]
    return inserat


def _schreibe_fotos(inserat: Inserat, quelle: Path, ziel: Path) -> None:
    """Kopiert Fotos nummeriert und ohne Metadaten, denn Handyfotos enthalten oft den Wohnort."""
    for nummer, name in enumerate(inserat.fotos, start=1):
        try:
            _schreibe_foto(quelle / name, ziel / f"{nummer:02}.jpg")
        except (OSError, SyntaxError) as fehler:
            # Pillow meldet je nach Format und Schaden das eine oder das andere.
            raise FotoDefekt(f"Foto nicht lesbar: fotos/{name}") from fehler


def _schreibe_foto(quelle: Path, ziel: Path) -> None:
    with Image.open(quelle) as original:
        icc = original.info.get("icc_profile") if original.mode == "RGB" else None
        bild = ImageOps.exif_transpose(original)
        if bild.has_transparency_data:
            # Ohne weissen Grund würden durchsichtige Stellen schwarz.
            bild = bild.convert("RGBA")
            grund = Image.new("RGBA", bild.size, "white")
            bild = Image.alpha_composite(grund, bild)
        bild = bild.convert("RGB")
    bild.info.clear()
    optionen = {"icc_profile": icc} if icc else {}
    bild.save(ziel, quality=92, **optionen)


def _vorlage(inserat: Inserat) -> str:
    regeln = REGELN[inserat.anbieter]
    kategorie = inserat.kategorie_id or f"{inserat.item.kategorie} (beim Anbieter auswählen)"
    hinweise = "\n".join(f"- {h}" for h in inserat.hinweise) or "- keine"
    return (
        f"TITEL\n{inserat.titel}\n\n"
        f"PREIS\n{regeln.waehrung} {inserat.preis:.2f}\n\n"
        f"ZUSTAND\n{inserat.zustand}\n\n"
        f"KATEGORIE\n{kategorie}\n\n"
        f"LIEFERUNG\n{VERSAND_TEXT[inserat.item.versand]}\n\n"
        f"BESCHREIBUNG\n{inserat.beschreibung}\n\n"
        f"--- NICHT KOPIEREN: HINWEISE ---\n{hinweise}\n"
    )


def _ebay_zeile(inserat: Inserat) -> list[str]:
    beschreibung = html.escape(inserat.beschreibung, quote=False).replace("\n", "<br>")
    return [
        "Draft",
        inserat.item.id,
        inserat.kategorie_id,
        inserat.titel,
        "",
        f"{inserat.preis:.2f}",
        "1",
        "",
        inserat.zustand,
        beschreibung,
        "FixedPrice",
    ]


def _leere_ziel(ziel: Path) -> None:
    if ziel.exists():
        if any(ziel.iterdir()) and not (ziel / MARKER).is_file():
            raise ValueError(f"{ziel} enthält fremde Dateien und wird nicht überschrieben")
        shutil.rmtree(ziel)
    ziel.mkdir(parents=True)
    (ziel / MARKER).touch()


def exportiere(gegenstaende: list[tuple[Path, Item]], ziel: Path) -> list[Inserat]:
    """Schreibt alle Exporte neu. Gibt auch die Inserate zurück, die Fehler haben."""
    _leere_ziel(ziel)
    inserate = []
    for ordner, item in gegenstaende:
        if item.status != Status.BEREIT:
            continue
        for anbieter, plattform in item.plattformen.items():
            if plattform.status != "geplant":
                continue
            inserat = erstelle_inserat(item, anbieter)
            inserate.append(inserat)
            if inserat.fehler:
                continue
            paket = ziel / anbieter / item.id
            paket.mkdir(parents=True)
            (paket / "inserat.txt").write_text(_vorlage(inserat), encoding="utf-8")
            try:
                _schreibe_fotos(inserat, ordner / "fotos", paket)
            except FotoDefekt as fehler:
                # Kein halbes Inserat liegen lassen, die übrigen trotzdem schreiben.
                inserat.fehler.append(str(fehler))
                inserat.foto_defekt = True
                shutil.rmtree(paket)

    entwuerfe = [i for i in inserate if i.anbieter == Anbieter.EBAY and not i.fehler]
    if entwuerfe:
        with (ziel / "ebay" / "entwuerfe.csv").open("w", encoding="utf-8", newline="") as datei:
            schreiber = csv.writer(datei)
            schreiber.writerow(EBAY_SPALTEN)
            schreiber.writerows(_ebay_zeile(i) for i in entwuerfe)
    return inserate
