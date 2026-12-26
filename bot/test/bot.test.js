import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";

import bot from "../src/index.js";

const ICH = 42;
let env, dateien, aufrufe, repoPrivat, githubDefekt;

/** Spielt Telegram und GitHub nach. `dateien` ist der Inhalt des Daten-Repos. */
globalThis.fetch = async (url, { method = "GET", body } = {}) => {
  const { hostname, pathname } = new URL(url);
  const daten = body ? JSON.parse(body) : undefined;

  if (hostname === "api.telegram.org") {
    if (pathname.startsWith("/file/")) return new Response(`bild:${pathname.split("/").at(-1)}`);
    const methode = pathname.split("/").at(-1);
    aufrufe.push([methode, daten]);
    return Response.json({ ok: true, result: { file_path: `photos/${daten.file_id}` } });
  }

  assert.equal(hostname, "api.github.com");
  const pfad = pathname.replace("/repos/ich/daten", "");
  if (pfad === "") return Response.json({ private: repoPrivat });
  if (githubDefekt) return new Response("", { status: 503 });
  if (pfad.startsWith("/git/trees/")) {
    if (!dateien.size) return new Response("", { status: 409 });
    return Response.json({ tree: [...dateien.keys()].map((path) => ({ path, type: "blob" })) });
  }
  const name = pfad.replace("/contents/", "");
  const alt = dateien.get(name);
  if (method === "GET") {
    if (alt === undefined) return new Response("", { status: 404 });
    return Response.json({ content: Buffer.from(alt).toString("base64"), sha: `sha-${alt}` });
  }
  if (alt !== undefined && daten.sha !== `sha-${alt}`) return new Response("", { status: 422 });
  dateien.set(name, Buffer.from(daten.content, "base64").toString());
  return Response.json({}, { status: 201 });
};

beforeEach(() => {
  env = {
    TELEGRAM_TOKEN: "1:abc",
    GITHUB_TOKEN: "gh",
    TELEGRAM_NUTZER_ID: String(ICH),
    DATEN_REPO: "ich/daten",
  };
  dateien = new Map();
  aufrufe = [];
  repoPrivat = true;
  githubDefekt = false;
  console.error = () => {};
});

async function einrichten() {
  const antwort = await bot.fetch(new Request("https://bot.example/einrichten"), env);
  return antwort.text();
}

async function sende(nachricht) {
  const geheimnis = await (async () => {
    const vorher = aufrufe;
    aufrufe = [];
    await einrichten();
    const [, daten] = aufrufe.find(([methode]) => methode === "setWebhook");
    aufrufe = vorher;
    return daten.secret_token;
  })();
  const message = { from: { id: ICH }, chat: { id: ICH, type: "private" }, ...nachricht };
  return bot.fetch(
    new Request("https://bot.example/telegram", {
      method: "POST",
      headers: { "x-telegram-bot-api-secret-token": geheimnis },
      body: JSON.stringify({ update_id: 1, message }),
    }),
    env,
  );
}

const foto = (message_id, rest = {}) => ({
  message_id,
  photo: [{ file_id: "klein" }, { file_id: `gross${message_id}` }],
  ...rest,
});
const reaktion = () => aufrufe.findLast(([m]) => m === "setMessageReaction")?.[1].reaction[0].emoji;
const antwort = () => aufrufe.findLast(([m]) => m === "sendMessage")?.[1].text;

test("Album wird ein Ordner mit Fotos und Notiz", async () => {
  await sende(foto(7, { media_group_id: "99", caption: "Jacke, Grösse M" }));
  await sende(foto(8, { media_group_id: "99" }));
  assert.deepEqual(Object.fromEntries(dateien), {
    "gegenstaende/album-99/fotos/7.jpg": "bild:gross7",
    "gegenstaende/album-99/notiz.txt": "Jacke, Grösse M\n",
    "gegenstaende/album-99/fotos/8.jpg": "bild:gross8",
  });
  assert.equal(reaktion(), "👍");
});

test("Erneute Zustellung ändert nichts", async () => {
  const nachricht = foto(7, { caption: "Lampe" });
  await sende(nachricht);
  const vorher = new Map(dateien);
  assert.equal((await sende(nachricht)).status, 200);
  assert.deepEqual(dateien, vorher);
});

test("Antwort auf ein Foto ergänzt denselben Gegenstand", async () => {
  const erstes = foto(7, { media_group_id: "99", caption: "Jacke" });
  await sende(erstes);
  await sende({ message_id: 9, text: "Reissverschluss klemmt", reply_to_message: erstes });
  await sende(foto(10, { media_group_id: "100", reply_to_message: erstes }));
  assert.equal(dateien.get("gegenstaende/album-99/notiz.txt"), "Jacke\nReissverschluss klemmt\n");
  assert.ok(dateien.has("gegenstaende/album-99/fotos/10.jpg"));
});

test("Fehler bei GitHub: 👎 und Telegram soll es erneut versuchen", async () => {
  githubDefekt = true;
  assert.equal((await sende(foto(7))).status, 500);
  assert.equal(reaktion(), "👎");
  githubDefekt = false;
  assert.equal((await sende(foto(7))).status, 200);
  assert.equal(reaktion(), "👍");
});

test("In ein öffentliches Repo wird nie geschrieben", async () => {
  repoPrivat = false;
  assert.equal((await sende(foto(7))).status, 500);
  assert.equal(dateien.size, 0);
  assert.match(await einrichten(), /FEHLER .*öffentlich/);
});

test("Fremde werden ignoriert, falsche Aufrufe abgelehnt", async () => {
  await sende(foto(7, { from: { id: 13 } }));
  assert.equal(dateien.size, 0);
  assert.equal(aufrufe.length, 0);
  const ohneGeheimnis = new Request("https://bot.example/telegram", { method: "POST", body: "{}" });
  assert.equal((await bot.fetch(ohneGeheimnis, env)).status, 403);
});

test("Ohne eingetragene ID nennt der Bot die ID und speichert nichts", async () => {
  delete env.TELEGRAM_NUTZER_ID;
  await sende(foto(7));
  assert.match(antwort(), /42/);
  assert.equal(dateien.size, 0);
});

test("Dateien: Bilder ja, HEIC und zu grosse nein", async () => {
  const datei = (mime_type, file_size) => ({ message_id: 5, document: { file_id: "d", mime_type, file_size } });
  await sende(datei("image/heic", 100));
  assert.match(antwort(), /JPG/);
  await sende(datei("image/png", 6 * 1024 * 1024));
  assert.match(antwort(), /5 MB/);
  assert.equal(dateien.size, 0);
  await sende(datei("image/png", 100));
  assert.ok(dateien.has("gegenstaende/foto-5/fotos/5.png"));
});

test("/status zählt, anderer Text zeigt die Hilfe", async () => {
  await sende({ message_id: 1, text: "/status" });
  assert.equal(antwort(), "Noch nichts gespeichert.");
  await sende(foto(7, { media_group_id: "99", caption: "Jacke" }));
  await sende({ message_id: 2, text: "/status" });
  assert.match(antwort(), /album-99: 1 Foto\(s\), mit Notiz/);
  await sende({ message_id: 3, text: "hallo" });
  assert.match(antwort(), /Album/);
});

test("Antwort auf ein nachgereichtes Foto landet beim ursprünglichen Gegenstand", async () => {
  const erstes = foto(7, { media_group_id: "99", caption: "Jacke" });
  await sende(erstes);
  await sende(foto(10, { reply_to_message: erstes }));
  // Telegram liefert in reply_to_message keine weitere Ebene mit.
  await sende({ message_id: 11, text: "Grösse L", reply_to_message: foto(10) });
  assert.equal(dateien.get("gegenstaende/album-99/notiz.txt"), "Jacke\nGrösse L\n");
  assert.ok(![...dateien.keys()].some((pfad) => pfad.includes("foto-10")));
});

test("/status als Antwort auf ein Foto wird keine Notiz", async () => {
  await sende(foto(7));
  await sende({ message_id: 8, text: "/status", reply_to_message: foto(7) });
  assert.match(antwort(), /foto-7: 1 Foto\(s\), ohne Notiz/);
});

test("Abgelehnte Datei: Der Bot sagt, dass auch die Notiz fehlt", async () => {
  await sende({ message_id: 5, caption: "Lampe", document: { file_id: "d", mime_type: "image/heic" } });
  assert.match(antwort(), /Notiz dazu ist auch nicht gespeichert/);
});
