# Telegram-Bot

Fotos vom Handy an den Bot schicken, ein Album ergibt einen Gegenstand. Auf dem PC läuft nichts.

```
Handy → Telegram → Bot bei Cloudflare → privates GitHub-Repo sell-app-daten
                                          gegenstaende/album-123/fotos/7.jpg
                                          gegenstaende/album-123/notiz.txt
```

Der Bot sammelt nur. Die `item.json` entsteht danach mit `python -m sellapp anlegen gegenstaende`, zuerst nur mit den Fotos. An dieser Stelle füllt später die Claude API den Entwurf aus.

## Einrichten (einmalig)

Voraussetzung: Der Ordner `bot/` ist auf dem Branch `main`. Zugangsdaten nie ins Repo und nie in einen Chat kopieren, sie gehören nur ins Cloudflare-Dashboard.

1. **Daten-Repo:** Auf [github.com/new](https://github.com/new) ein Repo `sell-app-daten` anlegen und **Private** wählen. Bei anderem Namen `DATEN_REPO` in `bot/wrangler.toml` anpassen.
2. **GitHub-Token:** [Neuen Token anlegen](https://github.com/settings/personal-access-tokens/new?name=sellapp-bot&expires_in=366&contents=write). Unter „Repository access“ nur `sell-app-daten` auswählen, unter „Permissions“ bei „Contents“ **Read and write**. Den Token kopieren, GitHub zeigt ihn nur einmal.
3. **Bot:** In Telegram [@BotFather](https://t.me/BotFather) öffnen, `/newbot` schicken, Namen vergeben, Token kopieren.
4. **Server:** Bei [Cloudflare](https://dash.cloudflare.com/sign-up) ein kostenloses Konto anlegen. Dann „Workers & Pages“ → „Create application“ → „GitHub“ → Repo `sell-app` wählen. Als Namen `sellapp-bot` eintragen, als „Root directory“ `bot`, den Rest lassen und „Save and Deploy“ drücken.
5. **Zugangsdaten:** Beim Worker unter „Settings“ → „Variables and Secrets“ zwei Einträge vom Typ **Secret** anlegen: `TELEGRAM_TOKEN` und `GITHUB_TOKEN`.
6. **Verbinden:** `https://sellapp-bot.<dein-name>.workers.dev/einrichten` im Browser öffnen. Die Seite zeigt, was noch fehlt. Nur `TELEGRAM_NUTZER_ID` darf jetzt noch fehlen.
7. **Nur für dich:** Dem Bot irgendetwas schreiben. Er antwortet mit deiner Telegram-ID. Sie als drittes Secret `TELEGRAM_NUTZER_ID` eintragen. Bis dahin speichert der Bot nichts, danach ignoriert er alle anderen.

Danach löst jede Änderung unter `main` eine neue Veröffentlichung aus.

## Phasen

1. **Test, jetzt:** Höchstens 5 Inserate im privaten GitHub-Repo. Der Bot prüft diese Grenze nicht, `/status` zeigt die Anzahl.
2. **Danach:** Sind die 5 erfolgreich durchgelaufen, zieht der Fotospeicher in einen besser passenden Dienst um. Kandidat ist Cloudflare R2.

## Benutzen

- Alle Fotos eines Gegenstands als ein Album schicken, die Notiz als Bildunterschrift.
- 👍 heisst gespeichert. 👎 heisst noch nicht gespeichert, Telegram versucht es eine Zeit lang erneut. `/status` nennt dann das Problem.
- Telegram erlaubt 10 Fotos pro Album. Weitere Fotos oder Text als Antwort auf ein Foto des Albums schicken.
- Als normales Foto schicken. HEIC-Dateien und Dateien über 5 MB lehnt der Bot ab.
- Löschen geht nur im Daten-Repo. Eine geänderte Bildunterschrift wird nicht übernommen.

## Warum so

Stand der Recherche: 26.12.2026.

| Angebot | Schläft ein | Fotos bleiben | Kreditkarte |
|---|---|---|---|
| **Cloudflare Workers** ([Grenzen](https://developers.cloudflare.com/workers/platform/limits/)) | nein | nur mit eigenem Speicher | laut [Drittquelle](https://programming.dev/post/60044097) nein, von Cloudflare nicht ausdrücklich bestätigt |
| Cloudflare R2 als Fotospeicher ([Start](https://developers.cloudflare.com/r2/get-started/)) | entfällt | ja, 10 GB frei | Abschluss eines Abos nötig |
| Render ([Free](https://render.com/docs/free)) | nach 15 Minuten | nein, bei jedem Neustart weg | nicht dokumentiert |
| Oracle Always Free ([FAQ](https://www.oracle.com/cloud/free/faq.html)) | nein, aber Konto nach 30 Tagen ohne Nutzung gefährdet | ja | ja |

- **Fotos im privaten GitHub-Repo, nur für Phase 1:** Kein weiteres Konto, dauerhaft, und Python sowie Claude kommen direkt daran. Git ist nicht für viele Bilder gedacht, und gelöschte Fotos bleiben in der Historie. GitHub [empfiehlt](https://docs.github.com/en/enterprise-server@3.23/repositories/creating-and-managing-repositories/repository-limits) höchstens 10 GB pro Repo. Bei angenommenen 0,5 MB pro Foto sind das rund 20 000 Fotos.
- **JavaScript statt Python:** Der kostenlose Tarif erlaubt 10 ms Rechenzeit pro Nachricht. Der Bot reicht nur Dateien weiter, alles andere bleibt in Python.
- **Der Token läuft nach einem Jahr ab.** Dann zeigt der Bot 👎 und `/status` nennt den Grund. Neuen Token anlegen und das Secret ersetzen.

## Entwickeln

```
cd bot
node --test
```
