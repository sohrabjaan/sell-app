"""Regeln der Anbieter. Quellen und Prüfstand stehen in docs/PLAN.md."""

from dataclasses import dataclass, field

from .modell import Anbieter, Kategorie, Land, Versand, Zustand


@dataclass(frozen=True)
class Regeln:
    name: str
    land: Land
    waehrung: str
    zustand: dict[Zustand, str]
    # None heisst: Grenze nicht bekannt, es wird nichts gekürzt.
    max_titel: int | None = None
    max_beschreibung: int | None = None
    max_fotos: int | None = None
    # Grenzen, die nicht aus einer Seite des Anbieters stammen, erzeugen einen Hinweis.
    grenzen_belegt: bool = False
    verboten: frozenset[Kategorie] = field(default_factory=frozenset)
    versandarten: frozenset[Versand] = frozenset(Versand)


def _zustand(ovp, neu, sehr_gut, gut, akzeptabel, defekt=None) -> dict[Zustand, str]:
    texte = zip(Zustand, (ovp, neu, sehr_gut, gut, akzeptabel, defekt), strict=True)
    return {zustand: text for zustand, text in texte if text}


REGELN: dict[Anbieter, Regeln] = {
    Anbieter.EBAY: Regeln(
        name="eBay",
        land=Land.DE,
        waehrung="EUR",
        # Die Entwurfsvorlage kennt nur NEW und USED.
        zustand=_zustand("NEW", "NEW", "USED", "USED", "USED", "USED"),
        max_titel=80,
        max_fotos=24,
        grenzen_belegt=True,
    ),
    Anbieter.TUTTI: Regeln(
        name="Tutti",
        land=Land.CH,
        waehrung="CHF",
        zustand=_zustand("Neu", "Neu", "Neuwertig", "Gebraucht", "Gebraucht", "Defekt"),
        max_titel=50,
        max_beschreibung=5000,
        max_fotos=10,
    ),
    Anbieter.KLEINANZEIGEN: Regeln(
        name="Kleinanzeigen",
        land=Land.DE,
        waehrung="EUR",
        zustand=_zustand("Neu", "Neu", "Sehr Gut", "Gut", "In Ordnung", "Defekt"),
        max_titel=65,
        max_beschreibung=4000,
        max_fotos=20,
        # Abholung oder Übergabe muss möglich sein.
        versandarten=frozenset({Versand.ABHOLUNG, Versand.BEIDES}),
    ),
    Anbieter.RICARDO: Regeln(
        name="Ricardo",
        land=Land.CH,
        waehrung="CHF",
        zustand=_zustand(
            "Neu & originalverpackt",
            "Neu (gemäss Beschreibung)",
            "Gebraucht",
            "Gebraucht",
            "Gebraucht",
            "Defekt",
        ),
        max_titel=60,
        max_beschreibung=5000,
        max_fotos=10,
        grenzen_belegt=True,
    ),
    Anbieter.VINTED: Regeln(
        name="Vinted",
        land=Land.DE,
        waehrung="EUR",
        # Defektes hat bei Vinted keine passende Stufe.
        zustand=_zustand(
            "Neu mit Etikett", "Neu ohne Etikett", "Sehr gut", "Gut", "Zufriedenstellend"
        ),
        max_titel=100,
        max_beschreibung=2000,
        max_fotos=20,
        verboten=frozenset({Kategorie.MOEBEL}),
        versandarten=frozenset({Versand.VERSAND, Versand.BEIDES}),
    ),
}
