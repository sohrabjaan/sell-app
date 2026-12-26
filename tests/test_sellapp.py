import csv
import json
import shutil
from pathlib import Path

import pytest
from PIL import Image
from pydantic import ValidationError

from sellapp.__main__ import main
from sellapp.anbieter import REGELN
from sellapp.export import _kuerze, erstelle_inserat, exportiere
from sellapp.modell import Anbieter, Item, Versand, Zustand, lade_item

BEISPIELE = Path(__file__).parent.parent / "beispiele"


@pytest.fixture
def jacke() -> dict:
    return json.loads((BEISPIELE / "winterjacke-blau" / "item.json").read_text(encoding="utf-8"))


def _fuer(jacke: dict, anbieter: Anbieter) -> Item:
    """Die Jacke, geplant für diesen Anbieter und in dessen Land."""
    plattformen = {anbieter: {"kategorie_id": "57988"}} | jacke["plattformen"]
    return Item.model_validate(
        jacke | {"standort": REGELN[anbieter].land, "plattformen": plattformen}
    )


def _alle():
    return [(d.parent, lade_item(d.parent)) for d in sorted(BEISPIELE.glob("*/item.json"))]


def test_json_rundreise(jacke):
    item = Item.model_validate(jacke)
    assert Item.model_validate_json(item.model_dump_json()) == item
    assert item.model_dump(mode="json")["preis"][0]["betrag"] == 60


@pytest.mark.parametrize(
    "aenderung",
    [
        {"zustand": None},
        {"preis": []},
        {"standort": None},
        {"versand": None},
        {"fotos": []},
        {"offene_fragen": [{"feld": "groesse", "frage": "Welche Grösse?", "blockiert": True}]},
    ],
)
def test_bereit_nur_wenn_vollstaendig(jacke, aenderung):
    with pytest.raises(ValidationError, match="bereit"):
        Item.model_validate(jacke | aenderung)
    Item.model_validate(jacke | aenderung | {"status": "entwurf"})


@pytest.mark.parametrize(
    "aenderung",
    [
        {"merkmale": [{"name": "Marke", "wert": "Unbekannt"}]},
        {"preis": [{"betrag": 60, "waehrung": "CHF"}]},
        {"preis": [{"betrag": b, "waehrung": "CHF", "quelle": "nutzer"} for b in (60, 70)]},
        {"fotos": ["../../geheim.jpg"]},
        {"tippfehler": 1},
    ],
)
def test_ungueltige_daten_werden_abgelehnt(jacke, aenderung):
    with pytest.raises(ValidationError):
        Item.model_validate(jacke | aenderung)


def test_kuerzen_an_wortgrenze():
    assert _kuerze("Rote Jacke Damen", 10) == "Rote Jacke"
    assert _kuerze("Rote Jacke Damen", 9) == "Rote"
    assert _kuerze("Donaudampfschiff", 5) == "Donau"


@pytest.mark.parametrize("anbieter", Anbieter)
def test_grenzen_werden_eingehalten(jacke, anbieter):
    jacke["titel"] = "Sehr langer Titel " * 10
    jacke["fotos"] = [f"{n}.jpg" for n in range(30)]
    regeln = REGELN[anbieter]
    inserat = erstelle_inserat(_fuer(jacke, anbieter), anbieter)
    assert not inserat.fehler
    assert len(inserat.titel) <= (regeln.max_titel or 999)
    assert len(inserat.fotos) <= (regeln.max_fotos or 999)


def test_waehrung_wird_nicht_umgerechnet(jacke):
    jacke["preis"] = jacke["preis"][:1]
    inserat = erstelle_inserat(Item.model_validate(jacke), Anbieter.KLEINANZEIGEN)
    assert inserat.preis is None
    assert "Preis in EUR fehlt" in inserat.fehler[0]


def test_preis_nach_waehrung_und_abweichung_pro_anbieter(jacke):
    jacke["plattformen"]["vinted"] = {
        "preis": {"betrag": 70, "waehrung": "EUR", "quelle": "nutzer"}
    }
    preise = {a: erstelle_inserat(_fuer(jacke, a), a).preis for a in Anbieter}
    assert preise == {"ebay": 65, "tutti": 60, "kleinanzeigen": 65, "ricardo": 60, "vinted": 70}


def test_ricardo_nur_fuenf_rappen(jacke):
    jacke["preis"][0]["betrag"] = 60.03
    assert erstelle_inserat(_fuer(jacke, Anbieter.RICARDO), Anbieter.RICARDO).fehler
    jacke["preis"][0]["betrag"] = 60.05
    assert not erstelle_inserat(_fuer(jacke, Anbieter.RICARDO), Anbieter.RICARDO).fehler


def test_falsches_land_blockiert(jacke):
    jacke["standort"] = "CH"
    for anbieter in jacke["plattformen"]:
        assert "liegt in CH" in erstelle_inserat(Item.model_validate(jacke), anbieter).fehler[0]


@pytest.mark.parametrize(
    ("anbieter", "versand", "erlaubt"),
    [
        (Anbieter.VINTED, Versand.ABHOLUNG, False),
        (Anbieter.VINTED, Versand.VERSAND, True),
        (Anbieter.KLEINANZEIGEN, Versand.VERSAND, False),
        (Anbieter.KLEINANZEIGEN, Versand.ABHOLUNG, True),
    ],
)
def test_versandart_je_anbieter(jacke, anbieter, versand, erlaubt):
    jacke["versand"] = versand
    assert (not erstelle_inserat(_fuer(jacke, anbieter), anbieter).fehler) == erlaubt


def test_defektes_nicht_auf_vinted(jacke):
    jacke["zustand"] = Zustand.DEFEKT
    assert erstelle_inserat(Item.model_validate(jacke), Anbieter.VINTED).fehler


def test_export_der_beispiele(tmp_path):
    ziel = tmp_path / "export"
    exportiere(_alle(), ziel)
    pakete = {str(p.parent.relative_to(ziel)) for p in ziel.glob("*/*/inserat.txt")}
    assert pakete == {
        "ebay/winterjacke-blau",
        "kleinanzeigen/winterjacke-blau",
        "vinted/winterjacke-blau",
        "tutti/holzregal",
        "ricardo/holzregal",
    }
    with (ziel / "ebay" / "entwuerfe.csv").open(encoding="utf-8", newline="") as datei:
        kopf, zeile = csv.reader(datei)
    assert len(kopf) == len(zeile) == 11
    assert zeile[:4] == [
        "Draft",
        "winterjacke-blau",
        "57988",
        "Herren Winterjacke dunkelblau mit Kapuze, Grösse L",
    ]
    assert zeile[5] == "65.00"
    assert "<br>" in zeile[9] and "\n" not in zeile[9]


def test_bereits_online_wird_nicht_erneut_exportiert(jacke, tmp_path):
    jacke["plattformen"] = {"tutti": {"status": "online"}}
    ordner = BEISPIELE / "winterjacke-blau"
    assert exportiere([(ordner, Item.model_validate(jacke))], tmp_path / "x") == []


def test_fotos_ohne_standortdaten_und_richtig_gedreht(tmp_path):
    ordner = tmp_path / "winterjacke-blau"
    shutil.copytree(BEISPIELE / ordner.name, ordner)
    exif = Image.Exif()
    exif[0x0112] = 6  # um 90 Grad gedreht
    exif[0x8825] = {2: (47.0, 22.0, 0.0)}  # GPS
    Image.new("RGB", (40, 20), "red").save(ordner / "fotos" / "vorne.jpg", exif=exif)
    exportiere([(ordner, lade_item(ordner))], tmp_path / "export")
    with Image.open(tmp_path / "export" / "ebay" / ordner.name / "01.jpg") as bild:
        assert bild.size == (20, 40)
        assert not bild.getexif()


def test_fremder_zielordner_bleibt_unberuehrt(tmp_path):
    (tmp_path / "wichtig.txt").write_text("behalten")
    assert main(["export", str(BEISPIELE), "--ziel", str(tmp_path)]) == 1
    assert (tmp_path / "wichtig.txt").exists()


def test_cli_meldet_kaputte_datei_und_exportiert_den_rest(tmp_path, capsys):
    daten = tmp_path / "daten"
    shutil.copytree(BEISPIELE, daten)
    (daten / "holzregal" / "item.json").write_text("{}")
    assert main(["export", str(daten), "--ziel", str(tmp_path / "export")]) == 1
    assert "FEHLER  holzregal" in capsys.readouterr().out
    assert (tmp_path / "export" / "ebay" / "winterjacke-blau" / "inserat.txt").exists()


def test_anlegen_macht_leeren_entwurf_und_ueberschreibt_nichts(tmp_path, capsys):
    ordner = tmp_path / "album-99"
    (ordner / "fotos").mkdir(parents=True)
    for name in ("10.jpg", "9.jpg", "notiz.md"):
        (ordner / "fotos" / name).touch()

    assert main(["anlegen", str(tmp_path)]) == 0
    item = lade_item(ordner)
    assert item.fotos == ["9.jpg", "10.jpg"]
    assert item.status == "entwurf"
    assert item.titel is None and item.preis == []

    vorher = (ordner / "item.json").read_text(encoding="utf-8")
    assert main(["anlegen", str(tmp_path)]) == 0
    assert (ordner / "item.json").read_text(encoding="utf-8") == vorher
    assert main(["pruefen", str(tmp_path)]) == 0
    assert "fehlt: titel" in capsys.readouterr().out


@pytest.mark.parametrize("schaden", [b"", b"halb"])
def test_kaputtes_foto_blockiert_nur_diesen_gegenstand(tmp_path, capsys, schaden):
    daten = tmp_path / "daten"
    shutil.copytree(BEISPIELE, daten)
    foto = daten / "holzregal" / "fotos" / "wasserfleck.jpg"
    foto.write_bytes(schaden and foto.read_bytes()[:9000])
    assert main(["export", str(daten), "--ziel", str(tmp_path / "export")]) == 1
    assert "holzregal bei tutti: Foto nicht lesbar: fotos/wasserfleck.jpg" in capsys.readouterr().out
    assert not (tmp_path / "export" / "tutti" / "holzregal").exists()
    assert (tmp_path / "export" / "ebay" / "entwuerfe.csv").exists()


def test_durchsichtiges_png_wird_weiss(tmp_path, jacke):
    ordner = tmp_path / "winterjacke-blau"
    (ordner / "fotos").mkdir(parents=True)
    Image.new("RGBA", (8, 8), (0, 0, 0, 0)).save(ordner / "fotos" / "a.png")
    exportiere([(ordner, Item.model_validate(jacke | {"fotos": ["a.png"]}))], tmp_path / "export")
    with Image.open(tmp_path / "export" / "vinted" / ordner.name / "01.jpg") as bild:
        assert bild.getpixel((4, 4)) == (255, 255, 255)


def test_export_meldet_bereit_ohne_anbieter(tmp_path, capsys, jacke):
    ordner = tmp_path / "daten" / "winterjacke-blau"
    shutil.copytree(BEISPIELE / ordner.name, ordner)
    # Mit BOM, wie es manche Windows-Programme speichern.
    (ordner / "item.json").write_text(json.dumps(jacke | {"plattformen": {}}), encoding="utf-8-sig")
    assert main(["export", str(tmp_path / "daten"), "--ziel", str(tmp_path / "export")]) == 0
    assert "ÜBERSPRUNGEN  winterjacke-blau: kein Anbieter" in capsys.readouterr().out


def test_nur_leerzeichen_ist_kein_titel(jacke):
    with pytest.raises(ValidationError):
        Item.model_validate(jacke | {"titel": "  "})


def test_spaetere_fotos_und_notiz_ohne_fotos_werden_gemeldet(tmp_path, capsys):
    ordner = tmp_path / "winterjacke-blau"
    shutil.copytree(BEISPIELE / ordner.name, ordner)
    (ordner / "fotos" / "12.jpg").touch()
    main(["pruefen", str(tmp_path)])
    assert "nicht in item.json: fotos/12.jpg" in capsys.readouterr().out
    (tmp_path / "foto-3").mkdir()
    (tmp_path / "foto-3" / "notiz.txt").write_text("Lampe")
    assert main(["anlegen", str(tmp_path)]) == 1
    assert "FEHLER  foto-3: Notiz ohne Fotos" in capsys.readouterr().out
