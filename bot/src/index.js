// Telegram-Bot: legt Fotos und Notizen im privaten Daten-Repo ab.
// Ein Album ergibt einen Ordner gegenstaende/<id>/ mit fotos/ und notiz.txt.
//
// Der Bot merkt sich nichts. Ordner- und Dateinamen folgen aus den Telegram-Nummern,
// darum darf Telegram jede Nachricht nach einem Fehler gefahrlos erneut zustellen.

import { Buffer } from "node:buffer";

// Der kostenlose Tarif erlaubt 10 ms Rechenzeit pro Nachricht, grosse Dateien sprengen das.
const MAX_BYTES = 5 * 1024 * 1024;
const ENDUNGEN = { "image/jpeg": "jpg", "image/png": "png", "image/webp": "webp" };
const SECRETS = ["TELEGRAM_TOKEN", "GITHUB_TOKEN", "TELEGRAM_NUTZER_ID"];

const HILFE = `So geht es:
1. Schick mir alle Fotos eines Gegenstands zusammen als ein Album (höchstens 10).
2. Schreib die Notiz als Bildunterschrift dazu, zum Beispiel "Winterjacke, Grösse M, 60 Franken".
3. Ein 👍 heisst: gespeichert. Ein 👎 heisst: noch nicht gespeichert, Telegram versucht es erneut.

Etwas vergessen? Antworte auf ein Foto mit Text oder weiteren Fotos, dann kommt es zum selben Gegenstand.
/status zeigt, was gespeichert ist.`;

async function telegram(env, methode, daten) {
  const antwort = await fetch(`https://api.telegram.org/bot${env.TELEGRAM_TOKEN}/${methode}`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(daten),
  });
  const ergebnis = await antwort.json();
  if (!ergebnis.ok) throw new Error(`Telegram ${methode}: ${ergebnis.description}`);
  return ergebnis.result;
}

function github(env, pfad, optionen = {}) {
  return fetch(`https://api.github.com/repos/${env.DATEN_REPO}${pfad}`, {
    ...optionen,
    headers: {
      authorization: `Bearer ${env.GITHUB_TOKEN}`,
      accept: "application/vnd.github+json",
      "user-agent": "sellapp-bot",
    },
  });
}

async function pruefeRepo(env) {
  const antwort = await github(env, "");
  if (antwort.status === 401) throw new Error("GitHub-Token ist ungültig oder abgelaufen");
  if (!antwort.ok) throw new Error(`Daten-Repo nicht erreichbar (GitHub ${antwort.status})`);
  if (!(await antwort.json()).private) throw new Error("Daten-Repo ist öffentlich, es wird nichts gespeichert");
}

function schreibe(env, pfad, inhalt, sha) {
  // Base64 braucht in JSON keine Maskierung. Angehängt statt durch JSON.stringify geschickt
  // kostet ein Foto deutlich weniger Rechenzeit.
  const kopf = JSON.stringify({ message: `${pfad} speichern`, sha });
  const base64 = Buffer.from(inhalt).toString("base64");
  return github(env, `/contents/${pfad}`, {
    method: "PUT",
    body: `${kopf.slice(0, -1)},"content":"${base64}"}`,
  });
}

async function lies(env, pfad) {
  const antwort = await github(env, `/contents/${pfad}`);
  if (antwort.status === 404) return null;
  if (!antwort.ok) throw new Error(`GitHub ${antwort.status} beim Lesen von ${pfad}`);
  return antwort.json();
}

async function alleDateien(env) {
  const antwort = await github(env, "/git/trees/HEAD?recursive=1");
  // Ein frisch angelegtes Repo hat noch keinen Stand.
  if (antwort.status === 404 || antwort.status === 409) return [];
  if (!antwort.ok) throw new Error(`GitHub ${antwort.status} beim Lesen der Liste`);
  return (await antwort.json()).tree;
}

async function speichereFoto(env, ordner, nummer, foto) {
  const datei = await telegram(env, "getFile", { file_id: foto.file_id });
  const download = await fetch(`https://api.telegram.org/file/bot${env.TELEGRAM_TOKEN}/${datei.file_path}`);
  if (!download.ok) throw new Error(`Foto-Download: Telegram ${download.status}`);

  const pfad = `${ordner}/fotos/${nummer}.${foto.endung}`;
  const antwort = await schreibe(env, pfad, await download.arrayBuffer());
  if (antwort.ok) return;
  // 422 kommt auch, wenn die Datei von einem früheren Versuch schon da ist.
  if (antwort.status === 422 && (await lies(env, pfad))) return;
  throw new Error(`GitHub ${antwort.status} beim Speichern von ${pfad}`);
}

async function speichereNotiz(env, ordner, text) {
  const pfad = `${ordner}/notiz.txt`;
  const vorhanden = await lies(env, pfad);
  const bisher = vorhanden ? Buffer.from(vorhanden.content, "base64").toString("utf8") : "";
  // Bei erneuter Zustellung steht der Text schon drin.
  if (`\n${bisher}`.includes(`\n${text}\n`)) return;
  const antwort = await schreibe(env, pfad, `${bisher}${text}\n`, vorhanden?.sha);
  if (!antwort.ok) throw new Error(`GitHub ${antwort.status} beim Speichern von ${pfad}`);
}

/** Das Foto einer Nachricht, null ohne Bild, oder { problem } wenn es nicht gespeichert werden kann. */
function fotoAus(nachricht) {
  if (nachricht.photo) {
    // Telegram liefert mehrere Grössen, die letzte ist die grösste.
    return { file_id: nachricht.photo.at(-1).file_id, endung: "jpg" };
  }
  const dokument = nachricht.document;
  if (!dokument) return null;
  const endung = ENDUNGEN[dokument.mime_type];
  if (!endung) return { problem: "Ich kann nur Fotos speichern. Als Datei gehen JPG, PNG und WebP." };
  if (dokument.file_size > MAX_BYTES) {
    return { problem: "Die Datei ist grösser als 5 MB. Schick sie bitte als normales Foto." };
  }
  return { file_id: dokument.file_id, endung };
}

async function ordnerFuer(env, nachricht) {
  // Eine Antwort auf ein Foto gehört zu dessen Gegenstand.
  const bezug = nachricht.reply_to_message;
  const quelle = bezug && fotoAus(bezug) ? bezug : nachricht;
  if (quelle === bezug) {
    // Kam das Foto selbst als Antwort, liegt es bei einem anderen Gegenstand. Telegram
    // verrät das nicht, darum zählt, wo es gespeichert ist.
    const datei = (await alleDateien(env)).find(({ path }) =>
      path.startsWith("gegenstaende/") && path.includes(`/fotos/${bezug.message_id}.`));
    if (datei) return datei.path.split("/").slice(0, 2).join("/");
  }
  const id = quelle.media_group_id ? `album-${quelle.media_group_id}` : `foto-${quelle.message_id}`;
  return `gegenstaende/${id}`;
}

async function status(env) {
  await pruefeRepo(env);
  const gegenstaende = new Map();
  for (const { path, type } of await alleDateien(env)) {
    const [wurzel, id, ...rest] = path.split("/");
    if (type !== "blob" || wurzel !== "gegenstaende" || !rest.length) continue;
    const stand = gegenstaende.get(id) ?? { fotos: 0, notiz: false };
    if (rest[0] === "fotos") stand.fotos += 1;
    if (rest[0] === "notiz.txt") stand.notiz = true;
    gegenstaende.set(id, stand);
  }
  if (!gegenstaende.size) return "Noch nichts gespeichert.";
  const zeilen = [...gegenstaende]
    .slice(-20)
    .map(([id, s]) => `${id}: ${s.fotos} Foto(s), ${s.notiz ? "mit Notiz" : "ohne Notiz"}`);
  return `${gegenstaende.size} Gegenstände gespeichert:\n${zeilen.join("\n")}`;
}

async function verarbeite(env, nachricht) {
  const antworte = (text) => telegram(env, "sendMessage", { chat_id: nachricht.chat.id, text });

  if (!env.TELEGRAM_NUTZER_ID) {
    return antworte(`Deine Telegram-ID ist ${nachricht.from.id}. Trag sie bei Cloudflare als TELEGRAM_NUTZER_ID ein.`);
  }
  // Fremde bekommen keine Antwort.
  if (String(nachricht.from.id) !== env.TELEGRAM_NUTZER_ID.trim()) return;

  const foto = fotoAus(nachricht);
  const text = (nachricht.caption ?? nachricht.text ?? "").trim();
  if (foto?.problem) {
    return antworte(foto.problem + (text ? " Die Notiz dazu ist auch nicht gespeichert." : ""));
  }

  const istNotiz = text && text !== "/status" && nachricht.reply_to_message && fotoAus(nachricht.reply_to_message);
  if (!foto && !istNotiz) {
    if (text !== "/status") return antworte(HILFE);
    return antworte(await status(env).catch((fehler) => `Problem: ${fehler.message}`));
  }

  // Eine Reaktion statt einer Nachricht: Sie wird bei einem neuen Versuch ersetzt.
  const reagiere = (emoji) =>
    telegram(env, "setMessageReaction", {
      chat_id: nachricht.chat.id,
      message_id: nachricht.message_id,
      reaction: [{ type: "emoji", emoji }],
    }).catch((fehler) => console.error(fehler.message));

  try {
    await pruefeRepo(env);
    const ordner = await ordnerFuer(env, nachricht);
    if (foto) await speichereFoto(env, ordner, nachricht.message_id, foto);
    if (text) await speichereNotiz(env, ordner, text);
  } catch (fehler) {
    await reagiere("👎");
    throw fehler;
  }
  await reagiere("👍");
}

/** Beweist, dass ein Aufruf von Telegram kommt. Aus dem Token abgeleitet, spart ein Secret. */
async function webhookGeheimnis(env) {
  const daten = new TextEncoder().encode(`webhook:${env.TELEGRAM_TOKEN}`);
  return Buffer.from(await crypto.subtle.digest("SHA-256", daten)).toString("hex");
}

/** Prüft die Zugangsdaten und verbindet Telegram mit dieser Adresse. */
async function einrichten(env, herkunft) {
  const zeilen = SECRETS.map((name) => `${env[name] ? "OK     " : "FEHLT  "} ${name}`);
  const pruefe = async (name, schritt) => {
    try {
      zeilen.push(`OK      ${name}${(await schritt()) ?? ""}`);
    } catch (fehler) {
      zeilen.push(`FEHLER  ${name}: ${fehler.message}`);
    }
  };
  if (env.GITHUB_TOKEN) await pruefe("Daten-Repo ist erreichbar und privat", () => pruefeRepo(env));
  if (env.TELEGRAM_TOKEN) {
    await pruefe("Telegram ist verbunden", async () => {
      await telegram(env, "setWebhook", {
        url: `${herkunft}/telegram`,
        secret_token: await webhookGeheimnis(env),
        allowed_updates: ["message"],
        // Nacheinander, weil gleichzeitige Commits bei GitHub kollidieren.
        max_connections: 1,
      });
    });
  }
  return zeilen.join("\n") + "\n";
}

export default {
  async fetch(anfrage, env) {
    const { pathname, origin } = new URL(anfrage.url);

    if (anfrage.method === "GET" && pathname === "/einrichten") {
      return new Response(await einrichten(env, origin), {
        headers: { "content-type": "text/plain; charset=utf-8" },
      });
    }
    if (anfrage.method !== "POST" || pathname !== "/telegram") {
      return new Response("Nicht gefunden", { status: 404 });
    }
    if (
      !env.TELEGRAM_TOKEN ||
      anfrage.headers.get("x-telegram-bot-api-secret-token") !== (await webhookGeheimnis(env))
    ) {
      return new Response("Verboten", { status: 403 });
    }

    const { message } = await anfrage.json();
    try {
      if (message?.from && message.chat.type === "private") await verarbeite(env, message);
    } catch (fehler) {
      console.error(fehler.message);
      // Telegram stellt die Nachricht bei einem Fehlercode erneut zu.
      return new Response("Fehler", { status: 500 });
    }
    return new Response("OK");
  },
};
