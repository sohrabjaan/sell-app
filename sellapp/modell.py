"""Datenformat der item.json, der einzigen Quelle pro Gegenstand."""

from decimal import Decimal
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator, model_validator

# Mindestens ein sichtbares Zeichen, sonst gälte ein Titel aus Leerzeichen als vorhanden.
Text = Annotated[str, Field(pattern=r"\S")]
Betrag = Annotated[Decimal, Field(ge=0, decimal_places=2)]
FOTO_ENDUNGEN = {".jpg", ".jpeg", ".png", ".webp"}


class Status(StrEnum):
    ENTWURF = "entwurf"
    BEREIT = "bereit"
    VERKAUFT = "verkauft"
    ARCHIVIERT = "archiviert"


class Kategorie(StrEnum):
    KLEIDUNG = "kleidung"
    ELEKTRONIK = "elektronik"
    MOEBEL = "moebel"
    HAUSHALT = "haushalt"
    SPORT = "sport"
    SPIELZEUG = "spielzeug"
    MEDIEN = "medien"
    SONSTIGES = "sonstiges"


class Zustand(StrEnum):
    NEU_OVP = "neu_ovp"  # mit Etikett oder originalverpackt
    NEU = "neu"
    SEHR_GUT = "sehr_gut"
    GUT = "gut"
    AKZEPTABEL = "akzeptabel"
    DEFEKT = "defekt"


class Land(StrEnum):
    CH = "CH"
    DE = "DE"


class Versand(StrEnum):
    ABHOLUNG = "abholung"  # nur Abholung
    VERSAND = "versand"  # nur Versand
    BEIDES = "beides"


class Anbieter(StrEnum):
    EBAY = "ebay"
    TUTTI = "tutti"
    KLEINANZEIGEN = "kleinanzeigen"
    RICARDO = "ricardo"
    VINTED = "vinted"


class Basis(BaseModel):
    # Unbekannte Felder sind Fehler, damit Tippfehler nicht still verschwinden.
    model_config = ConfigDict(extra="forbid")


class Preis(Basis):
    betrag: Betrag
    waehrung: Literal["CHF", "EUR"]
    quelle: Literal["nutzer", "ki_schaetzung", "vergleichsangebote"]

    @field_serializer("betrag", when_used="json")
    def _als_zahl(self, wert: Decimal) -> float:
        return float(wert)


class Merkmal(Basis):
    name: Text
    wert: Text
    # Pflicht: Ein Merkmal ohne Herkunft wäre möglicherweise erfunden.
    quelle: Literal["foto", "notiz", "antwort"]


class OffeneFrage(Basis):
    feld: Text
    frage: Text
    # Eine blockierende Frage verhindert den Status "bereit".
    blockiert: bool


class Plattform(Basis):
    """Abweichungen und Stand für einen Anbieter. Leere Felder erben vom Gegenstand."""

    status: Literal["geplant", "online", "beendet"] = "geplant"
    titel: Text | None = None
    preis: Preis | None = None
    kategorie_id: Text | None = None
    url: Text | None = None


class Item(Basis):
    id: Annotated[str, Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=50)]
    status: Status
    kategorie: Kategorie | None
    titel: Text | None
    beschreibung: Text | None
    zustand: Zustand | None
    # Höchstens ein Preis pro Währung, leer solange unbekannt.
    preis: list[Preis]
    # Wo der Gegenstand gerade liegt, nicht wo der Verkäufer wohnt.
    standort: Land | None
    versand: Versand | None
    merkmale: list[Merkmal]
    offene_fragen: list[OffeneFrage]
    fotos: list[Text]
    plattformen: dict[Anbieter, Plattform]

    @field_validator("fotos")
    @classmethod
    def _nur_dateinamen(cls, fotos: list[str]) -> list[str]:
        for foto in fotos:
            if "/" in foto or "\\" in foto or foto in {".", ".."}:
                raise ValueError(f"nur Dateinamen aus dem Ordner fotos/ erlaubt: {foto}")
        if len(set(fotos)) != len(fotos):
            raise ValueError("Foto doppelt aufgeführt")
        return fotos

    @field_validator("preis")
    @classmethod
    def _eine_angabe_pro_waehrung(cls, preise: list[Preis]) -> list[Preis]:
        if len({p.waehrung for p in preise}) != len(preise):
            raise ValueError("höchstens ein Preis pro Währung")
        return preise

    @model_validator(mode="after")
    def _bereit_heisst_vollstaendig(self):
        if self.status == Status.BEREIT and (fehlt := self.fehlende_angaben()):
            raise ValueError("status 'bereit' geht noch nicht, es fehlt: " + ", ".join(fehlt))
        return self

    def fehlende_angaben(self) -> list[str]:
        fehlt = [
            feld
            for feld in (
                "kategorie",
                "titel",
                "beschreibung",
                "zustand",
                "preis",
                "standort",
                "versand",
                "fotos",
            )
            if not getattr(self, feld)
        ]
        fehlt += [f"Antwort zu '{f.feld}'" for f in self.offene_fragen if f.blockiert]
        return fehlt


def lade_item(ordner: Path) -> Item:
    """Lädt und prüft <ordner>/item.json samt Ordnername und Fotodateien."""
    # utf-8-sig: Manche Windows-Programme setzen beim Speichern ein BOM an den Anfang.
    item = Item.model_validate_json((ordner / "item.json").read_text(encoding="utf-8-sig"))
    if item.id != ordner.name:
        raise ValueError(f"id '{item.id}' passt nicht zum Ordner '{ordner.name}'")
    for foto in item.fotos:
        if not (ordner / "fotos" / foto).is_file():
            raise ValueError(f"Foto fehlt: fotos/{foto}")
    return item


def nicht_erfasste_fotos(ordner: Path, item: Item) -> list[str]:
    """Bilder in fotos/, die nicht in der item.json stehen, etwa weil sie später dazukamen."""
    endungen = FOTO_ENDUNGEN | {".heic", ".heif"}
    return sorted(
        f.name
        for f in (ordner / "fotos").glob("*")
        if f.suffix.lower() in endungen and f.name not in item.fotos
    )


def lege_entwurf_an(ordner: Path) -> Item:
    """Schreibt eine item.json, in der nur die Fotos stehen. Alles andere ist noch unbekannt."""
    leer = dict.fromkeys(("kategorie", "titel", "beschreibung", "zustand", "standort", "versand"))
    fotos = sorted((ordner / "fotos").glob("*"), key=lambda f: (len(f.stem), f.name))
    item = Item(
        id=ordner.name,
        status=Status.ENTWURF,
        preis=[],
        merkmale=[],
        offene_fragen=[],
        fotos=[f.name for f in fotos if f.suffix.lower() in FOTO_ENDUNGEN],
        plattformen={},
        **leer,
    )
    # "x" überschreibt nie eine vorhandene item.json.
    with (ordner / "item.json").open("x", encoding="utf-8") as datei:
        datei.write(item.model_dump_json(indent=2) + "\n")
    return item
