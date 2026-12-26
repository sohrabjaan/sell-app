# Plan

Stand: 26.12.2026

## Etappen

1. **Datenformat und Export** (erledigt): `item.json` mit Prüfung, drei Beispiele, Export für fünf Anbieter.
2. **Praxistest**: Einen echten Gegenstand von Hand erfassen und bei zwei Anbietern einstellen. Zeigt, welche Felder fehlen, bevor die Oberfläche darauf aufbaut.
3. **Review-Oberfläche**, lokal im Browser: Fotos ansehen, offene Fragen beantworten, Preis bestätigen, Status auf `bereit` setzen, Texte pro Anbieter kopieren. Von Anfang an für das Handy gestaltet.
4. **Claude API**: Fotos und `notiz.txt` ergeben einen Entwurf im selben Format. Die Prüfung aus Etappe 1 lehnt ungültige Antworten ab.
5. **Hosting** der Review-Oberfläche mit Login.

Vorgezogen: Ein **Telegram-Bot** auf einem kostenlosen Server nimmt Fotos und Notizen vom Handy an und legt sie in einem privaten Repo ab. Einrichtung und Begründung: [BOT.md](BOT.md).

## Hinterfragte Annahmen

**„Export-Dateien für die Anbieter“ passt nur bei eBay.** Für Private habe ich bei den anderen keinen Datei-Import gefunden. Ricardo nimmt Feeds nur nach manueller Freischaltung an, die Vinted-Schnittstelle ist nur für freigeschaltete Pro-Konten. Darum erzeugt der Export dort Ordner mit kopierfertigem Text und Fotos. Der Zeitgewinn entsteht vor allem beim Schreiben, das Einstellen bleibt Handarbeit.

**Nicht jeder Gegenstand passt in beide Länder.** Vinted ist in der Schweiz nicht verfügbar. Kleinanzeigen verlangt, dass der Artikel am angegebenen Ort liegt und Abholung möglich ist. Entscheidend ist also, wo der Gegenstand gerade liegt. Verkauf über die Grenze bringt ausserdem Zoll und teureren Versand.

**Tutti und Ricardo müssen nicht beide bedient werden.** Tutti kann Inserate selbst auf Ricardo veröffentlichen. Wer beides von Hand einstellt, hat dort doppelte Inserate.

**Mehrere Anbieter heisst Risiko für Doppelverkauf.** `plattformen` hält deshalb pro Anbieter den Stand (`geplant`, `online`, `beendet`) fest. Nach einem Verkauf muss man die übrigen Inserate selbst beenden. Die Review-Oberfläche soll daran erinnern.

**Eine `item.json` als einzige Quelle reicht für die Test-App.** Sobald Handy und PC gleichzeitig schreiben, braucht es vor dem Hosting eine Lösung gegen Überschreiben.

**„Nie erfinden“ lässt sich nur teilweise erzwingen.** Jedes Merkmal braucht eine Herkunft (`foto`, `notiz`, `antwort`), und blockierende Fragen verhindern den Status `bereit`. Ob der Beschreibungstext stimmt, muss ein Mensch prüfen.

## Entscheidungen im Datenformat

- `offene_fragen` unterscheidet blockierende und nur nützliche Fragen. Sonst würde jede fehlende Kleinigkeit ein Inserat aufhalten.
- Preise werden nie umgerechnet. `preis` ist eine Liste mit höchstens einem Eintrag pro Währung. Fehlt der Preis in CHF oder EUR, sind nur die Anbieter dieser Währung blockiert. Ein abweichender Preis für einen einzelnen Anbieter steht unter `plattformen.<anbieter>.preis`.
- `notiz.txt` ist Eingabe für die KI und keine zweite Quelle für Inserate.
- Fotos werden beim Export ohne Metadaten gespeichert, weil Handyfotos oft den Wohnort enthalten.

## Getroffene Entscheidungen

- 26.12.2026: Schwerpunkt Schweiz mit Tutti und Ricardo, dazu Deutschland mit eBay, Kleinanzeigen und Vinted. Willhaben ist vorerst ausgelassen.
- 26.12.2026: Neue Felder `standort` (CH oder DE) und `versand` (`abholung`, `versand`, `beides`), beide nötig für `bereit`. Der Export blockiert Anbieter des anderen Landes, Vinted ohne Versand und Kleinanzeigen ohne Abholung. eBay aus der Schweiz ist damit bewusst ausgeschlossen, obwohl es technisch möglich sein kann.
- 26.12.2026: Fotos kommen per Telegram-Bot, ein Album ist ein Gegenstand. Nichts läuft auf dem PC, was dort nicht laufen muss.
- 26.12.2026: Der Fotospeicher kommt in zwei Phasen. Phase 1: höchstens 5 Inserate zum Testen im privaten GitHub-Repo `sell-app-daten`. Phase 2: Sind diese erfolgreich durchgelaufen, zieht der Speicher in einen besser passenden Dienst um. Welcher, ist offen, Kandidat ist Cloudflare R2. Vorher wird nichts umgebaut.

## Offene Entscheidungen

- **Öffentliches Repo**: Der Code darf öffentlich sein, echte Fotos und Adressen nicht. Einfacher wäre ein privates Repo.

## Anbieterregeln

| Anbieter | Titel | Beschreibung | Fotos | Stand der Belege |
|---|---|---|---|---|
| eBay | 80 | keine Grenze gesetzt | 24 | [eBay-Hilfe zur Entwurfsvorlage](https://pages.ebay.com/sh/reports/help/uploadable-file-feeds) |
| Ricardo | 60 | 5000 | 10 | [Ricardo-Hilfe zum Feed](https://help.ricardo.ch/hc/en-ch/articles/20263328525084), beim Einstellen von Hand vermutlich gleich |
| Tutti | 50 | 5000 | 10 | Titel und Fotos von einem [Drittanbieter](https://automation.blitzfa.st/tutti); Beschreibung und Fotos passend zur [Übernahme auf Ricardo](https://www.tutti.help/hc/de/articles/22901414630674-Automatische-Ver%C3%B6ffentlichung-deiner-Inserate-auf-Ricardo) |
| Vinted | 100 | 2000 | 20 | Texte aus der [Pro-Schnittstelle](https://pro-docs.svc.vinted.com), Fotos unbelegt |
| Kleinanzeigen | 65 | 4000 | 20 | unbelegt, Erfahrungswerte |

Die Zustandsstufen sind nur für eBay und [Ricardo](https://help.ricardo.ch/hc/de/articles/20585482632476-Wie-erstelle-ich-mein-erstes-Angebot) belegt. Weitere Quellen: [Vinted in der Schweiz](https://importcalculator.ch/vinted-switzerland-customs-fees/), [Kategorien bei Vinted](https://www.desired.de/lifestyle/bei-vinted-gibt-es-jetzt-nicht-mehr-nur-kleidung-ich-habe-die-neuen-kategorien-getestet--01KFGM7MK3H6Z2DCEA0CV6CS3F), [Ort bei Kleinanzeigen](https://hilfe.kleinanzeigen.de/hc/de/articles/17089202962588-An-welchem-Ort-darf-ich-meine-Produkte-Dienstleistungen-oder-Jobangebote-einstellen).

**eBay-Datei:** Private brauchen laut [eBay](https://www.ebay.de/help/selling/selling-tools/seller-hub-reports?id=4096) mindestens einen Verkauf, bevor sie Dateien hochladen können. Die Spaltennamen stammen aus der amerikanischen Hilfe. Der Zusatz in der ersten Spalte (`SiteID=Germany…`) ist nicht belegt und die Datei wurde noch nicht hochgeladen. Vor der ersten Nutzung mit der Entwurfsvorlage aus dem eigenen Verkäufer-Cockpit vergleichen.
