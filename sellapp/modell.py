"""Datenformat der item.json, der einzigen Quelle pro Gegenstand."""

from decimal import Decimal
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator, model_validator

Text = Annotated[str, Field(min_length=1)]
Betrag = Annotated[Decimal, Field(ge=0, decimal_places=2)]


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


class Anbieter(StrEnum):
    EBAY = "ebay"
    TUTTI = "tutti"
    KLEINANZEIGEN = "kleinanzeigen"
    RICARDO = "ricardo"
    WILLHABEN = "willhaben"
    VINTED = "vinted"


class Basis(BaseModel):
    # Unbekannte Felder sind Fehler, damit Tippfehler nicht still verschwinden.
    model_config = ConfigDict(extra="forbid")


class Preis(Basis):
    betrag: Betrag | None
    waehrung: Literal["CHF", "EUR"]
    quelle: Literal["nutzer", "ki_schaetzung", "vergleichsangebote"] | None

    @model_validator(mode="after")
    def _quelle_zum_betrag(self):
        if (self.betrag is None) != (self.quelle is None):
            raise ValueError("betrag und quelle müssen beide gesetzt oder beide null sein")
        return self

    @field_serializer("betrag", when_used="json-unless-none")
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
    preis: Preis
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

    @model_validator(mode="after")
    def _bereit_heisst_vollstaendig(self):
        if self.status == Status.BEREIT and (fehlt := self.fehlende_angaben()):
            raise ValueError("status 'bereit' geht noch nicht, es fehlt: " + ", ".join(fehlt))
        return self

    def fehlende_angaben(self) -> list[str]:
        fehlt = [
            feld
            for feld in ("kategorie", "titel", "beschreibung", "zustand", "fotos")
            if not getattr(self, feld)
        ]
        if self.preis.betrag is None:
            fehlt.append("preis")
        fehlt += [f"Antwort zu '{f.feld}'" for f in self.offene_fragen if f.blockiert]
        return fehlt


def lade_item(ordner: Path) -> Item:
    """Lädt und prüft <ordner>/item.json samt Ordnername und Fotodateien."""
    item = Item.model_validate_json((ordner / "item.json").read_text(encoding="utf-8"))
    if item.id != ordner.name:
        raise ValueError(f"id '{item.id}' passt nicht zum Ordner '{ordner.name}'")
    for foto in item.fotos:
        if not (ordner / "fotos" / foto).is_file():
            raise ValueError(f"Foto fehlt: fotos/{foto}")
    return item
