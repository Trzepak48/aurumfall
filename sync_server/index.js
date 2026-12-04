// Serwer kont dla Aurumfall.
// Trzyma: nazwe konta, hash hasla (PBKDF2) do logowania, zaszyfrowana kopie hasla
// (AES-GCM, klucz z ADMIN_KEY) na potrzeby panelu admina, tokeny urzadzen i kopie zapisu.
// W bazie nie ma hasla w czystej postaci - kopie da sie odczytac tylko z ADMIN_KEY.

const SERVER_VERSION = 20;
// odznaki, ktore mozna nadac z panelu admina
const BADGES = ["owner", "og", "partner", "beta"];
const BOARD_CACHE_MS = 45_000;
let boardCache = { key: "", at: 0, payload: null };
const SAVE_LIMIT = 96 * 1024;
const SNAPSHOT_KEEP = 3;
// Nagroda dzienna w minutach dochodu - ta sama tabela co DAILY_MINUTES w main.py.
const DAILY_MINUTES = [1, 1.5, 2, 2.5, 3, 4, 6];
// Kopia tabeli UPGRADES z main.py: cena bazowa i dochód na sekundę.
// Pozwala policzyć, ile gracz mógł zainwestować i ile mógł zarobić.
const UPGRADES = {
  click: { base: 10, cps: 0 },
  auto: { base: 60, cps: 0.5 },
  double: { base: 150, cps: 0 },
  mine: { base: 800, cps: 4 },
  factory: { base: 5000, cps: 25 },
  bank: { base: 20000, cps: 70 },
  exchange: { base: 80000, cps: 220 },
  farm: { base: 400000, cps: 900 },
  server: { base: 2500000, cps: 5000 },
  port: { base: 16800000, cps: 28000 },
  printer: { base: 104000000, cps: 160000 },
  fusion: { base: 630000000, cps: 900000 },
  orbit: { base: 1500000000, cps: 5000000 },
  blackhole: { base: 6000000000, cps: 30000000 },
  universe: { base: 25000000000, cps: 200000000 },
  constellation: { base: 150000000000, cps: 1200000000 },
  network: { base: 900000000000, cps: 8000000000 },
  multiverse: { base: 5000000000000, cps: 60000000000 },
  quantum: { base: 40000000000000, cps: 400000000000 },
  cathedral: { base: 300000000000000, cps: 2500000000000 },
  starengine: { base: 2500000000000000, cps: 15000000000000 },
  photosphere: { base: 2000000000000000000, cps: 100000000000000 },
  aurumcore: { base: 1500000000000000000000, cps: 600000000000000 },
};
const UPGRADE_GROWTH = 1.15;
const WORLD_MULTIPLIER = {
  earth: 1, moon: 2, mars: 5, saturn: 12, galaxy: 30, nebula: 75, quasar: 180,
  void: 450, singularity: 1100, dream: 2600, aurum: 6000,
};
// Workerd nie pozwala na wiecej niz 100 000 iteracji PBKDF2.
const PBKDF2_ITERATIONS = 100_000;
const LOCK_AFTER = 8;
const LOCK_SECONDS = 300;
const TOKEN_TTL = 60 * 60 * 24 * 400;
// Krótszy klucz admina traktujemy jak brak klucza - panel zostaje zamknięty.
const ADMIN_MIN_KEY_LENGTH = 16;

let schemaReady = false;

function json(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": "no-store",
      "referrer-policy": "no-referrer",
      "x-content-type-options": "nosniff",
    },
  });
}

function html(body) {
  return new Response(body, {
    headers: {
      "content-type": "text/html; charset=utf-8",
      "cache-control": "no-store",
      "referrer-policy": "no-referrer",
      "x-content-type-options": "nosniff",
      // panel nie może być wstawiony w obcą stronę ani zaindeksowany
      "x-frame-options": "DENY",
      "x-robots-tag": "noindex, nofollow",
      "content-security-policy":
        "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; " +
        "connect-src 'self'; img-src 'self' data:; form-action 'none'; " +
        "base-uri 'none'; frame-ancestors 'none'",
    },
  });
}

async function ensureSchema(env) {
  if (schemaReady) return;
  await env.DB.batch([
    env.DB.prepare(
      `CREATE TABLE IF NOT EXISTS users (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL UNIQUE,
        display TEXT NOT NULL,
        pass TEXT NOT NULL,
        secret TEXT,
        created INTEGER NOT NULL,
        last_seen INTEGER NOT NULL,
        fails INTEGER NOT NULL DEFAULT 0,
        locked_until INTEGER NOT NULL DEFAULT 0
      )`,
    ),
    env.DB.prepare(
      `CREATE TABLE IF NOT EXISTS tokens (
        hash TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        created INTEGER NOT NULL,
        last_used INTEGER NOT NULL
      )`,
    ),
    env.DB.prepare(
      `CREATE TABLE IF NOT EXISTS saves (
        user_id TEXT PRIMARY KEY,
        data TEXT NOT NULL,
        saved_at REAL NOT NULL,
        rev INTEGER NOT NULL,
        updated INTEGER NOT NULL
      )`,
    ),
    env.DB.prepare(
      `CREATE TABLE IF NOT EXISTS badges (
        user_id TEXT NOT NULL,
        badge TEXT NOT NULL,
        granted INTEGER NOT NULL,
        PRIMARY KEY (user_id, badge)
      )`,
    ),
    env.DB.prepare(
      `CREATE TABLE IF NOT EXISTS reports (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        created INTEGER NOT NULL,
        version TEXT NOT NULL,
        platform TEXT NOT NULL,
        message TEXT NOT NULL,
        actions TEXT NOT NULL,
        sig TEXT
      )`,
    ),
    env.DB.prepare(
      `CREATE TABLE IF NOT EXISTS report_limits (
        key TEXT PRIMARY KEY,
        count INTEGER NOT NULL,
        reset INTEGER NOT NULL
      )`,
    ),
    env.DB.prepare(
      `CREATE TABLE IF NOT EXISTS snapshots (
        user_id TEXT NOT NULL,
        rev INTEGER NOT NULL,
        data TEXT NOT NULL,
        saved_at REAL NOT NULL,
        coins REAL NOT NULL DEFAULT 0,
        created INTEGER NOT NULL,
        PRIMARY KEY (user_id, rev)
      )`,
    ),
    // kody twórców: kod, opis, bonus w procentach i czas trwania w minutach
    env.DB.prepare(
      `CREATE TABLE IF NOT EXISTS creator_codes (
        code TEXT PRIMARY KEY,
        note TEXT NOT NULL DEFAULT '',
        discount INTEGER NOT NULL DEFAULT 10,
        minutes REAL NOT NULL DEFAULT 10,
        active INTEGER NOT NULL DEFAULT 1,
        created INTEGER NOT NULL
      )`,
    ),
    // kto i kiedy użył kodu - panel admina pokazuje to na bieżąco
    env.DB.prepare(
      `CREATE TABLE IF NOT EXISTS creator_uses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT NOT NULL,
        user_id TEXT NOT NULL,
        name TEXT NOT NULL,
        display TEXT NOT NULL,
        created INTEGER NOT NULL,
        version TEXT NOT NULL DEFAULT '',
        UNIQUE (code, user_id)
      )`,
    ),
    // limit prób wpisywania kodów na IP - kod ma 3+ znaki, więc bez limitu
    // dałoby się go zgadnąć brute force
    env.DB.prepare(
      `CREATE TABLE IF NOT EXISTS creator_limits (
        key TEXT PRIMARY KEY,
        count INTEGER NOT NULL,
        reset INTEGER NOT NULL
      )`,
    ),
  ]);
  // migracje starszych baz - każda kolumna osobno, bo brak kolumny to nie błąd
  for (const statement of [
    "ALTER TABLE users ADD COLUMN secret TEXT",
    "ALTER TABLE users ADD COLUMN coins REAL NOT NULL DEFAULT 0",
    "ALTER TABLE users ADD COLUMN rebirths INTEGER NOT NULL DEFAULT 0",
    "ALTER TABLE users ADD COLUMN updated INTEGER NOT NULL DEFAULT 0",
    "ALTER TABLE users ADD COLUMN daily_day INTEGER NOT NULL DEFAULT 0",
    "ALTER TABLE users ADD COLUMN daily_streak INTEGER NOT NULL DEFAULT 0",
    "ALTER TABLE users ADD COLUMN recover TEXT",
    "ALTER TABLE reports ADD COLUMN sig TEXT",
  ]) {
    try {
      await env.DB.prepare(statement).run();
    } catch (error) {
      // kolumna już jest - to normalne przy każdym kolejnym wdrożeniu
    }
  }
  // indeks dopiero po migracji kolumny sig - na starych bazach kolumny
  // jeszcze nie ma i CREATE INDEX przerwałby cały start serwera
  try {
    await env.DB.prepare("CREATE INDEX IF NOT EXISTS reports_sig ON reports (sig, created)").run();
  } catch (error) {
    // bez indeksu szukanie duplikatów działa, tylko wolniej
  }
  schemaReady = true;
}

// --- pomocnicze ---

function enc(text) {
  return new TextEncoder().encode(text);
}

function b64(bytes) {
  let out = "";
  for (const byte of bytes) out += String.fromCharCode(byte);
  return btoa(out);
}

function unb64(text) {
  const raw = atob(text);
  const bytes = new Uint8Array(raw.length);
  for (let i = 0; i < raw.length; i += 1) bytes[i] = raw.charCodeAt(i);
  return bytes;
}

function b64url(bytes) {
  return b64(bytes).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

function sameText(left, right) {
  if (left.length !== right.length) return false;
  let diff = 0;
  for (let i = 0; i < left.length; i += 1) diff |= left.charCodeAt(i) ^ right.charCodeAt(i);
  return diff === 0;
}

async function sha256Hex(text) {
  const digest = await crypto.subtle.digest("SHA-256", enc(text));
  return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

async function derive(password, saltText, iterations) {
  const key = await crypto.subtle.importKey("raw", enc(password), "PBKDF2", false, ["deriveBits"]);
  const bits = await crypto.subtle.deriveBits(
    { name: "PBKDF2", salt: unb64(saltText), iterations, hash: "SHA-256" },
    key,
    256,
  );
  return b64(new Uint8Array(bits));
}

async function makePassword(password) {
  const salt = b64(crypto.getRandomValues(new Uint8Array(16)));
  const hash = await derive(password, salt, PBKDF2_ITERATIONS);
  return `pbkdf2$${PBKDF2_ITERATIONS}$${salt}$${hash}`;
}

async function verifyPassword(stored, password) {
  const parts = String(stored).split("$");
  if (parts.length !== 4 || parts[0] !== "pbkdf2") return false;
  const iterations = Number(parts[1]) || PBKDF2_ITERATIONS;
  const check = await derive(password, parts[2], iterations);
  return sameText(check, parts[3]);
}

// --- sejf na hasła dla panelu admina ---

async function vaultKeyFrom(passphrase) {
  if (!passphrase) return null;
  const digest = await crypto.subtle.digest("SHA-256", enc("klikacz-vault:" + passphrase));
  return crypto.subtle.importKey("raw", digest, "AES-GCM", false, ["encrypt", "decrypt"]);
}

async function vaultKey(env) {
  return vaultKeyFrom(String(env.ADMIN_KEY || ""));
}

// Klucz sprzed ostatniej wymiany: odszyfrowuje stare kopie hasel, ktore zaraz
// zostana przepisane nowym kluczem. Pusta albo krotka wartosc wylacza te sciezke.
async function previousVaultKey(env) {
  const previous = String(env.ADMIN_KEY_PREVIOUS || "");
  if (previous.length < ADMIN_MIN_KEY_LENGTH) return null;
  return vaultKeyFrom(previous);
}

async function sealPassword(env, password) {
  const key = await vaultKey(env);
  if (!key) return "";
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const cipher = await crypto.subtle.encrypt({ name: "AES-GCM", iv }, key, enc(password));
  const joined = new Uint8Array(iv.length + cipher.byteLength);
  joined.set(iv, 0);
  joined.set(new Uint8Array(cipher), iv.length);
  return "aesgcm$" + b64(joined);
}

async function decryptPassword(key, text) {
  if (!key) return "";
  try {
    const bytes = unb64(text.slice(7));
    const plain = await crypto.subtle.decrypt(
      { name: "AES-GCM", iv: bytes.slice(0, 12) },
      key,
      bytes.slice(12),
    );
    return new TextDecoder().decode(plain);
  } catch (error) {
    // inny klucz albo uszkodzona kopia
    return "";
  }
}

async function openPassword(env, sealed, userId) {
  const text = String(sealed || "");
  if (!text.startsWith("aesgcm$")) return "";
  const current = await decryptPassword(await vaultKey(env), text);
  if (current) return current;
  const stale = await decryptPassword(await previousVaultKey(env), text);
  if (!stale) return "";
  // kopia z czasów starego klucza - od razu przepisujemy ją nowym, żeby po
  // wyłączeniu starego klucza hasło nadal było widoczne
  if (userId) {
    try {
      await env.DB.prepare("UPDATE users SET secret = ? WHERE id = ?")
        .bind(await sealPassword(env, stale), userId)
        .run();
    } catch (error) {
      // bez zapisu panel i tak pokaże hasło, a logowanie przepisze kopię
    }
  }
  return stale;
}

function normalizeName(text) {
  const clean = String(text || "").normalize("NFKC").trim().toLowerCase();
  if (clean.length < 3 || clean.length > 20) return "";
  if (!/^[\p{L}\p{N}][\p{L}\p{N}._-]*$/u.test(clean)) return "";
  return clean;
}

// Kod odzyskiwania: 12 znaków hex w trzech grupach. W bazie trzymamy tylko hash,
// więc kod widać dokładnie raz - przy rejestracji albo po wygenerowaniu nowego.
function newRecoveryCode() {
  const bytes = crypto.getRandomValues(new Uint8Array(6));
  const hex = Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0"))
    .join("")
    .toUpperCase();
  return `${hex.slice(0, 4)}-${hex.slice(4, 8)}-${hex.slice(8, 12)}`;
}

function normalizeRecovery(text) {
  return String(text || "")
    .toUpperCase()
    .replace(/[^0-9A-F]/g, "");
}

async function readJson(request) {
  const declared = Number(request.headers.get("content-length") || 0);
  if (declared > SAVE_LIMIT * 2) throw new Error("too_large");
  const text = await request.text();
  if (text.length > SAVE_LIMIT * 2) throw new Error("too_large");
  if (!text) return {};
  let data;
  try {
    data = JSON.parse(text);
  } catch (error) {
    throw new Error("bad_json");
  }
  if (!data || typeof data !== "object" || Array.isArray(data)) throw new Error("bad_json");
  return data;
}

async function issueToken(env, userId) {
  const raw = b64url(crypto.getRandomValues(new Uint8Array(32)));
  const now = Math.floor(Date.now() / 1000);
  await env.DB.batch([
    env.DB.prepare("INSERT INTO tokens (hash, user_id, created, last_used) VALUES (?, ?, ?, ?)").bind(
      await sha256Hex(raw),
      userId,
      now,
      now,
    ),
    env.DB.prepare("DELETE FROM tokens WHERE created < ?").bind(now - TOKEN_TTL),
  ]);
  return raw;
}

async function authUser(request, env) {
  const header = request.headers.get("authorization") || "";
  if (!header.toLowerCase().startsWith("bearer ")) return null;
  const token = header.slice(7).trim();
  if (token.length < 20 || token.length > 200) return null;
  const hash = await sha256Hex(token);
  const row = await env.DB.prepare(
    "SELECT u.id, u.name, u.display FROM tokens t JOIN users u ON u.id = t.user_id WHERE t.hash = ?",
  )
    .bind(hash)
    .first();
  if (!row) return null;
  await env.DB.batch([
    env.DB.prepare("UPDATE tokens SET last_used = ? WHERE hash = ?").bind(Math.floor(Date.now() / 1000), hash),
    env.DB.prepare("UPDATE users SET last_seen = ? WHERE id = ?").bind(Math.floor(Date.now() / 1000), row.id),
  ]);
  return row;
}

// --- konto ---

async function handleRegister(request, env) {
  const body = await readJson(request);
  const display = String(body.name || "").trim().slice(0, 24);
  const password = String(body.password || "");
  const name = normalizeName(display);
  if (!name) return json({ error: "bad_name" }, 400);
  if (password.length < 6 || password.length > 72) return json({ error: "bad_password" }, 400);

  const existing = await env.DB.prepare("SELECT id FROM users WHERE name = ?").bind(name).first();
  if (existing) return json({ error: "name_taken" }, 409);

  const now = Math.floor(Date.now() / 1000);
  const id = crypto.randomUUID();
  const recovery = newRecoveryCode();
  try {
    await env.DB.prepare(
      "INSERT INTO users (id, name, display, pass, secret, recover, created, last_seen, fails, locked_until) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, 0)",
    )
      .bind(
        id,
        name,
        display,
        await makePassword(password),
        await sealPassword(env, password),
        await sha256Hex(normalizeRecovery(recovery)),
        now,
        now,
      )
      .run();
  } catch (error) {
    if (String(error && error.message).includes("UNIQUE")) return json({ error: "name_taken" }, 409);
    throw error;
  }
  return json(
    { token: await issueToken(env, id), name: display, save: null, saved_at: 0, rev: 0, recovery },
    201,
  );
}

async function handleLogin(request, env) {
  const body = await readJson(request);
  const name = normalizeName(String(body.name || ""));
  const password = String(body.password || "");
  if (!name) return json({ error: "bad_name" }, 400);

  const user = await env.DB.prepare(
    "SELECT id, name, display, pass, fails, locked_until FROM users WHERE name = ?",
  )
    .bind(name)
    .first();
  if (!user) return json({ error: "bad_login" }, 401);

  const now = Math.floor(Date.now() / 1000);
  if (Number(user.locked_until || 0) > now) return json({ error: "locked" }, 429);
  if (!(await verifyPassword(user.pass, password))) {
    const fails = Number(user.fails || 0) + 1;
    const lockedUntil = fails >= LOCK_AFTER ? now + LOCK_SECONDS : 0;
    await env.DB.prepare("UPDATE users SET fails = ?, locked_until = ? WHERE id = ?")
      .bind(lockedUntil ? 0 : fails, lockedUntil, user.id)
      .run();
    return json({ error: lockedUntil ? "locked" : "bad_login" }, lockedUntil ? 429 : 401);
  }

  // przy okazji logowania uzupełniamy kopię hasła dla kont sprzed tej zmiany
  await env.DB.prepare("UPDATE users SET fails = 0, locked_until = 0, last_seen = ?, secret = ? WHERE id = ?")
    .bind(now, await sealPassword(env, password), user.id)
    .run();
  const save = await env.DB.prepare("SELECT data, saved_at, rev FROM saves WHERE user_id = ?").bind(user.id).first();
  let payload = null;
  if (save) {
    try {
      payload = JSON.parse(save.data);
    } catch (error) {
      payload = null;
    }
  }
  return json({
    token: await issueToken(env, user.id),
    name: user.display,
    save: payload,
    saved_at: save ? save.saved_at : 0,
    rev: save ? save.rev : 0,
  });
}

async function handleNewRecovery(request, env) {
  // Nowy kod odzyskiwania dla zalogowanego konta - poprzedni przestaje działać.
  const user = await authUser(request, env);
  if (!user) return json({ error: "bad_token" }, 401);
  const recovery = newRecoveryCode();
  await env.DB.prepare("UPDATE users SET recover = ? WHERE id = ?")
    .bind(await sha256Hex(normalizeRecovery(recovery)), user.id)
    .run();
  return json({ ok: true, recovery });
}

async function handleRecover(request, env) {
  // Zmiana hasła kodem odzyskiwania - bez logowania, z wylogowaniem urządzeń.
  const body = await readJson(request);
  const name = normalizeName(String(body.name || ""));
  const password = String(body.password || "");
  const code = normalizeRecovery(body.code);
  if (!name) return json({ error: "bad_name" }, 400);
  if (password.length < 6 || password.length > 72) return json({ error: "bad_password" }, 400);
  if (code.length !== 12) return json({ error: "bad_code" }, 401);

  const now = Math.floor(Date.now() / 1000);
  const user = await env.DB.prepare(
    "SELECT id, display, recover, fails, locked_until FROM users WHERE name = ?",
  )
    .bind(name)
    .first();
  if (!user) return json({ error: "bad_code" }, 401);
  if (Number(user.locked_until || 0) > now) return json({ error: "too_many" }, 429);
  if (!user.recover) return json({ error: "no_recovery" }, 409);

  if ((await sha256Hex(code)) !== String(user.recover)) {
    const fails = Number(user.fails || 0) + 1;
    const lockedUntil = fails >= LOCK_AFTER ? now + LOCK_SECONDS : 0;
    await env.DB.prepare("UPDATE users SET fails = ?, locked_until = ? WHERE id = ?")
      .bind(lockedUntil ? 0 : fails, lockedUntil, user.id)
      .run();
    return json({ error: lockedUntil ? "too_many" : "bad_code" }, lockedUntil ? 429 : 401);
  }

  // nowe hasło i nowy kod; wszystkie tokeny urządzeń przestają działać
  const recovery = newRecoveryCode();
  await env.DB.batch([
    env.DB.prepare(
      "UPDATE users SET pass = ?, secret = ?, recover = ?, fails = 0, locked_until = 0, last_seen = ? WHERE id = ?",
    ).bind(
      await makePassword(password),
      await sealPassword(env, password),
      await sha256Hex(normalizeRecovery(recovery)),
      now,
      user.id,
    ),
    env.DB.prepare("DELETE FROM tokens WHERE user_id = ?").bind(user.id),
  ]);
  return json({ token: await issueToken(env, user.id), name: user.display, recovery });
}

// --- raporty błędów: limit na IP ------------------------------------------
// Każdy raport to zapis w D1, a miesięczny limit zapisów konta dzielimy
// z zapisywaniem postępu graczy. Dlatego publiczny /api/report ma limit:
// liczniki trzymamy w tabeli report_limits (jeden wiersz na IP), bo pamięć
// izolatu nie wystarcza - kolejne żądania mogą trafić do różnych izolatów.
// Odrzucony raport kosztuje tylko odczyt, bez żadnego zapisu.
// Fala crashów po złej aktualizacji to zwykle ten sam traceback z wielu maszyn,
// więc raport o sygnaturze, która już jest w bazie, dostaje 200 z "duplicate"
// i nie zajmuje miejsca w budżecie ani nie robi zapisu.
const REPORT_DEDUPE_SECONDS = 1800;
const REPORT_PER_IP = 5;
// Globalny budżet musi przetrwać falę crashów po złej aktualizacji: 40 raportów
// na 10 minut to 8 x limit jednego IP, czyli ok. 40 równocześnie padających
// klientów. Przy 20 gracze za jednym NAT-em zjadali cały budżet i prawdziwe
// raporty z różnych maszyn były wycinane. Górna granica zapisów w najgorszym
// razie (atak z wielu IP): 40 x 2 zapisy na 10 minut, czyli ok. 11,5 tys. na dobę.
const REPORT_GLOBAL = 40;
const REPORT_WINDOW_SECONDS = 600;
// Sprzątanie tabeli najwyżej raz na godzinę, nie przy każdym żądaniu.
const REPORT_CLEANUP_SECONDS = 3600;
const REPORT_KEEP = 500;
const REPORT_IP_PREFIX = "ip:";
const REPORT_TRIM_KEY = "trim";

function reportClientKey(request) {
  const direct = (request.headers.get("cf-connecting-ip") || "").trim();
  if (direct) return direct;
  const real = (request.headers.get("x-real-ip") || "").trim();
  if (real) return real;
  const forwarded = (request.headers.get("x-forwarded-for") || "").split(",")[0].trim();
  return forwarded || "unknown";
}

// Sygnatura błędu: ten sam crash z innej maszyny ma inne ścieżki i adresy
// obiektów, więc ujednolicamy je przed hashowaniem.
async function reportSignature(version, message) {
  const normalized = String(message)
    .replace(/[A-Za-z]:\\[^\r\n"')]+/g, "<path>")
    .replace(/\/(?:home|Users|root|tmp|var)\/[^\s"')]+/g, "<path>")
    .replace(/0x[0-9a-fA-F]+/g, "<hex>")
    .replace(/\s+/g, " ")
    .trim()
    .slice(0, 1500);
  return sha256Hex(version + "\n" + normalized);
}

function tooManyReport(retry) {
  const seconds = Math.max(1, retry);
  const response = json({ error: "too_many", retry_after: seconds }, 429);
  response.headers.set("retry-after", String(seconds));
  return response;
}

// Zostaw 500 najnowszych raportów, usuń wygasłe liczniki, ustaw następne sprzątanie.
function trimStatements(env, now) {
  const next = now + REPORT_CLEANUP_SECONDS;
  return [
    env.DB.prepare(
      "DELETE FROM reports WHERE id <= (SELECT id FROM reports ORDER BY id DESC LIMIT 1 OFFSET ?)",
    ).bind(REPORT_KEEP),
    env.DB.prepare("DELETE FROM report_limits WHERE key <> ? AND reset <= ?").bind(
      REPORT_TRIM_KEY,
      now,
    ),
    env.DB.prepare(
      "INSERT INTO report_limits (key, count, reset) VALUES (?, 0, ?) " +
        "ON CONFLICT(key) DO UPDATE SET count = 0, reset = ?",
    ).bind(REPORT_TRIM_KEY, next, next),
  ];
}

async function handleReport(request, env) {
  // Raporty błędów z klienta: bez logowania, z twardymi limitami długości,
  // limitem na IP i deduplikacją sygnatury, żeby publiczny endpoint nie robił
  // zapisów bez końca.
  const now = Math.floor(Date.now() / 1000);
  const body = await readJson(request);
  const cut = (value, limit) => String(value == null ? "" : value).slice(0, limit);
  const message = cut(body.message, 4000);
  if (!message) return json({ error: "bad_report" }, 400);
  const version = cut(body.version, 24);
  const sig = await reportSignature(version, message);
  const key = REPORT_IP_PREFIX + reportClientKey(request);

  // Liczniki i sprawdzenie duplikatu w jednym obiegu do bazy.
  const [active, duplicate] = await env.DB.batch([
    env.DB.prepare("SELECT key, count, reset FROM report_limits WHERE reset > ?").bind(now),
    env.DB.prepare("SELECT id FROM reports WHERE sig = ? AND created >= ? LIMIT 1").bind(
      sig,
      now - REPORT_DEDUPE_SECONDS,
    ),
  ]);
  if ((duplicate.results || []).length) {
    // Ten sam błąd jest już w bazie: bez zapisu i bez zajmowania budżetu.
    return json({ ok: true, duplicate: true });
  }

  let total = 0;
  let mine = 0;
  let mineReset = 0;
  // Najwcześniej wygasający licznik wyznacza pierwszą chwilę, w której
  // zwolni się miejsce w globalnym budżecie.
  let firstRelief = 0;
  let trimDue = true;
  for (const row of active.results || []) {
    if (String(row.key) === REPORT_TRIM_KEY) {
      trimDue = false;
      continue;
    }
    const count = Number(row.count || 0);
    const reset = Number(row.reset || 0);
    total += count;
    if (!firstRelief || reset < firstRelief) firstRelief = reset;
    if (String(row.key) === key) {
      mine = count;
      mineReset = reset;
    }
  }
  if (total >= REPORT_GLOBAL) return tooManyReport(firstRelief - now);
  // Limit na IP: dokładnie tyle, ile zostało do końca okna tego licznika.
  if (mine >= REPORT_PER_IP) return tooManyReport(mineReset - now);

  const windowEnd = now + REPORT_WINDOW_SECONDS;
  const statements = [
    env.DB.prepare(
      "INSERT INTO report_limits (key, count, reset) VALUES (?, 1, ?) " +
        "ON CONFLICT(key) DO UPDATE SET " +
        "count = CASE WHEN report_limits.reset <= ? THEN 1 ELSE report_limits.count + 1 END, " +
        "reset = CASE WHEN report_limits.reset <= ? THEN ? ELSE report_limits.reset END",
    ).bind(key, windowEnd, now, now, windowEnd),
    env.DB.prepare(
      "INSERT INTO reports (created, version, platform, message, actions, sig) " +
        "VALUES (?, ?, ?, ?, ?, ?)",
    ).bind(now, version, cut(body.platform, 80), message, cut(body.actions, 2000), sig),
  ];
  if (trimDue) statements.push(...trimStatements(env, now));
  await env.DB.batch(statements);
  return json({ ok: true });
}

function handleEvents() {
  return json({ now: Math.floor(Date.now() / 1000), events: currentEvents() });
}

async function handleLogout(request, env) {
  const header = request.headers.get("authorization") || "";
  const token = header.toLowerCase().startsWith("bearer ") ? header.slice(7).trim() : "";
  if (token) {
    await env.DB.prepare("DELETE FROM tokens WHERE hash = ?").bind(await sha256Hex(token)).run();
  }
  return json({ ok: true });
}

// --- zapis ---

// --- wydarzenia czasowe ---------------------------------------------------
// Wszystko liczone w czasie warszawskim, żeby weekend zaczynał się w piątek
// wieczorem, a nie w środku nocy u gracza.
const BOSS_WORLDS = ["moon", "mars", "saturn", "galaxy", "nebula", "quasar"];
const WEEKEND_MULTIPLIER = 2;
const BOSS_MULTIPLIER = 1.5;
const EVENT_SPECS = [
  { stat: "clicks", target: 800, minutes: 5, name: "Weekendowy klik", desc: "Kliknij monetę 800 razy" },
  { stat: "purchases", target: 120, minutes: 5, name: "Weekendowe zakupy", desc: "Kup 120 ulepszeń" },
  { stat: "golden", target: 4, minutes: 6, name: "Weekendowe złoto", desc: "Zbierz 4 złote monety" },
];

function warsawClock(nowMs) {
  const fmt = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Europe/Warsaw",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    hour12: false,
  });
  const parts = {};
  for (const part of fmt.formatToParts(new Date(nowMs))) parts[part.type] = part.value;
  const year = Number(parts.year);
  const month = Number(parts.month);
  const day = Number(parts.day);
  const hour = Number(parts.hour) % 24;
  const dateMs = Date.UTC(year, month - 1, day);
  return { dateMs, hour, dow: new Date(dateMs).getUTCDay() };
}

function currentEvents(nowMs = Date.now()) {
  const { dateMs, hour, dow } = warsawClock(nowMs);
  const day = dateMs / 1000;
  const events = [];
  // weekend: piątek 18:00 -> poniedziałek 00:00
  if (dow === 5 && hour >= 18) {
    events.push({ kind: "weekend", multiplier: WEEKEND_MULTIPLIER, ends_at: day + 3 * 86400 });
  } else if (dow === 6) {
    events.push({ kind: "weekend", multiplier: WEEKEND_MULTIPLIER, ends_at: day + 2 * 86400 });
  } else if (dow === 0) {
    events.push({ kind: "weekend", multiplier: WEEKEND_MULTIPLIER, ends_at: day + 86400 });
  }
  // boss-świat: środa 00:00 -> piątek 00:00 (48 h), świat zmienia się co tydzień
  if (dow === 3 || dow === 4) {
    const startDay = dow === 4 ? day - 86400 : day;
    const world = BOSS_WORLDS[Math.floor(startDay / (7 * 86400)) % BOSS_WORLDS.length];
    events.push({ kind: "boss", world, multiplier: BOSS_MULTIPLIER, ends_at: startDay + 2 * 86400 });
  }
  // quest eventowy trwa razem z weekendem i ma własny klucz tygodnia
  const weekend = events.find((event) => event.kind === "weekend");
  if (weekend) {
    const key = Math.floor(day / (7 * 86400));
    const spec = EVENT_SPECS[Math.floor(day / 86400) % EVENT_SPECS.length];
    events.push({
      kind: "quest",
      id: "event_" + key + "_" + spec.stat,
      key,
      stat: spec.stat,
      target: spec.target,
      minutes: spec.minutes,
      name: spec.name,
      desc: spec.desc,
      ends_at: weekend.ends_at,
    });
  }
  return events;
}

function eventCoinMultiplier(nowMs) {
  const weekend = currentEvents(nowMs).find((event) => event.kind === "weekend");
  return weekend ? weekend.multiplier : 1;
}

function bossEvent(nowMs) {
  return currentEvents(nowMs).find((event) => event.kind === "boss") || null;
}

function levelOf(raw) {
  return Math.max(0, Math.min(100000, Math.floor(Number(raw) || 0)));
}

function estimateIncome(data) {
  const levels = data.levels && typeof data.levels === "object" ? data.levels : {};
  let base = 0;
  for (const [id, raw] of Object.entries(levels)) {
    const upgrade = UPGRADES[id];
    if (!upgrade || !upgrade.cps) continue;
    base += upgrade.cps * levelOf(raw);
  }
  const prestige = Math.max(0, Math.floor(Number(data.prestige) || 0));
  const achievements = Array.isArray(data.achievements) ? data.achievements.length : 0;
  const quests = Array.isArray(data.quests) ? data.quests.length : 0;
  const world = WORLD_MULTIPLIER[data.world_id] || 1;
  // te same mnożniki co w grze, inaczej weekend ×2 wyglądałby jak oszustwo
  const boss = bossEvent(Date.now());
  const bossBonus = boss && data.world_id === boss.world ? boss.multiplier : 1;
  return base * (1 + 0.1 * prestige) * (1 + 0.02 * achievements) * (1 + 0.01 * quests)
    * world * eventCoinMultiplier(Date.now()) * bossBonus;
}

// Ile monet gracz musiał wydać na poziomy widoczne w zapisie (cena rośnie 1,15×).
function investedValue(data) {
  const levels = data.levels && typeof data.levels === "object" ? data.levels : {};
  let spent = 0;
  for (const [id, raw] of Object.entries(levels)) {
    const upgrade = UPGRADES[id];
    const level = levelOf(raw);
    if (!upgrade || level <= 0) continue;
    spent += (upgrade.base * (Math.pow(UPGRADE_GROWTH, level) - 1)) / (UPGRADE_GROWTH - 1);
  }
  return spent;
}

// Sprawdza, czy skok monet jest w ogóle możliwy. Widełki są celowo szerokie:
// lepiej przepuścić podejrzany zapis niż zablokować uczciwego gracza.
function checkSave(data, previous, elapsedSeconds) {
  const coins = Number(data.coins);
  if (!Number.isFinite(coins) || coins < 0) return "bad_save";
  if (!previous) return "";

  const prevCoins = Math.max(0, Number(previous.coins) || 0);
  // Pusty zapis (świeże konto albo konto, któremu wcześniejsze próby odbiły się
  // od tych widełek) nie może blokować pierwszego prawdziwego wgrania postępu:
  // bez tego gracz z 21 mld monet nigdy nie wysłałby zapisu, bo "poprzednio"
  // było zero.
  const wasEmpty =
    prevCoins <= 0 &&
    (Number(previous.total_earned) || 0) <= 0 &&
    (Number(previous.prestige) || 0) <= 0 &&
    investedValue(previous) <= 0;
  if (wasEmpty) return "";
  // tempo liczymy z POPRZEDNIEJ kopii: nowe poziomy nie mogły zarabiać wcześniej,
  // więc podrobione poziomy nie usprawiedliwią skoku monet
  const rate = estimateIncome(previous);
  const elapsed = Math.max(60, Math.min(7 * 86400, Number(elapsedSeconds) || 0));
  const slack = rate * (elapsed * 3 + 3600) + 250000;
  if (coins > prevCoins * 1.35 + slack) return "implausible";

  const total = Number(data.total_earned);
  const prevTotal = Math.max(0, Number(previous.total_earned) || 0);
  if (Number.isFinite(total)) {
    if (total > prevTotal * 1.35 + slack) return "implausible";
    // poziomy muszą być opłacone z tego, co gracz kiedykolwiek zarobił
    if (total > 0 && investedValue(data) > total * 1.3 + 1000000) return "implausible";
  }

  const prevPrestige = Math.max(0, Math.floor(Number(previous.prestige) || 0));
  const prestige = Math.max(0, Math.floor(Number(data.prestige) || 0));
  if (prestige > prevPrestige + 3 * (1 + Math.floor(elapsed / 600))) return "implausible";
  return "";
}

async function handlePull(request, env) {
  const user = await authUser(request, env);
  if (!user) return json({ error: "bad_token" }, 401);
  const row = await env.DB.prepare("SELECT data, saved_at, rev FROM saves WHERE user_id = ?").bind(user.id).first();
  let payload = null;
  if (row) {
    try {
      payload = JSON.parse(row.data);
    } catch (error) {
      payload = null;
    }
  }
  return json({
    name: user.display,
    save: payload,
    saved_at: row ? row.saved_at : 0,
    rev: row ? row.rev : 0,
  });
}

async function handlePush(request, env) {
  const user = await authUser(request, env);
  if (!user) return json({ error: "bad_token" }, 401);

  const body = await readJson(request);
  const data = body.data;
  if (!data || typeof data !== "object" || Array.isArray(data)) return json({ error: "bad_save" }, 400);

  const now = Math.floor(Date.now() / 1000);
  let savedAt = Number(body.saved_at);
  if (!Number.isFinite(savedAt) || savedAt <= 0) savedAt = now;
  if (savedAt > now + 600) savedAt = now;

  const text = JSON.stringify(data);
  if (enc(text).length > SAVE_LIMIT) return json({ error: "too_large" }, 413);

  const existing = await env.DB.prepare("SELECT data, saved_at, rev FROM saves WHERE user_id = ?")
    .bind(user.id)
    .first();
  // anty-cheat: zapis musi być możliwy do osiągnięcia od poprzedniej kopii
  if (existing) {
    let previous = null;
    try {
      previous = JSON.parse(existing.data);
    } catch (error) {
      previous = null;
    }
    const elapsed = now - Number(existing.updated || now);
    const problem = checkSave(data, previous, elapsed);
    if (problem) return json({ error: problem }, 400);
  }

  const force = body.force === true;
  if (existing && !force && Number(existing.saved_at) > savedAt + 1) {
    let payload = null;
    try {
      payload = JSON.parse(existing.data);
    } catch (error) {
      payload = null;
    }
    return json({ stored: false, save: payload, saved_at: existing.saved_at, rev: existing.rev });
  }

  const rev = existing ? Number(existing.rev) + 1 : 1;
  const coins = Math.max(0, Number(data.coins) || 0);
  const rebirths = Math.max(0, Math.floor(Number(data.prestige) || 0));
  const statements = [];
  if (existing) {
    // poprzednia kopia ląduje jako migawka, z której gracz może wrócić
    let previousCoins = 0;
    try {
      previousCoins = Math.max(0, Number(JSON.parse(existing.data).coins) || 0);
    } catch (error) {
      previousCoins = 0;
    }
    statements.push(
      env.DB.prepare(
        `INSERT OR REPLACE INTO snapshots (user_id, rev, data, saved_at, coins, created)
         VALUES (?, ?, ?, ?, ?, ?)`,
      ).bind(
        user.id,
        Number(existing.rev) || 0,
        existing.data,
        Number(existing.saved_at) || 0,
        previousCoins,
        now,
      ),
      env.DB.prepare(
        `DELETE FROM snapshots WHERE user_id = ? AND rev NOT IN (
           SELECT rev FROM snapshots WHERE user_id = ? ORDER BY rev DESC LIMIT ` + SNAPSHOT_KEEP + `
         )`,
      ).bind(user.id, user.id),
    );
  }
  statements.push(
    env.DB.prepare(
      `INSERT INTO saves (user_id, data, saved_at, rev, updated) VALUES (?, ?, ?, ?, ?)
       ON CONFLICT(user_id) DO UPDATE SET
         data = excluded.data, saved_at = excluded.saved_at,
         rev = excluded.rev, updated = excluded.updated`,
    ).bind(user.id, text, savedAt, rev, now),
    // ranking czyta te kolumny, więc trzymamy je w kroku z zapisem
    env.DB.prepare("UPDATE users SET coins = ?, rebirths = ?, updated = ? WHERE id = ?").bind(
      Number.isFinite(coins) ? coins : 0,
      Number.isFinite(rebirths) ? rebirths : 0,
      now,
      user.id,
    ),
  );
  await env.DB.batch(statements);
  boardCache = { key: "", at: 0, payload: null };
  return json({ stored: true, saved_at: savedAt, rev, coins, rebirths });
}

// --- nagroda dzienna ---

// Dzień liczony w czasie warszawskim, żeby reset wypadał o północy gracza.
function dayKey(epochSeconds) {
  const text = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Europe/Warsaw",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date(epochSeconds * 1000));
  return Number(text.replaceAll("-", ""));
}

function dayBefore(day) {
  const year = Math.floor(day / 10000);
  const month = Math.floor(day / 100) % 100;
  const number = day % 100;
  const stamp = Date.UTC(year, month - 1, number) - 86400000;
  const date = new Date(stamp);
  return date.getUTCFullYear() * 10000 + (date.getUTCMonth() + 1) * 100 + date.getUTCDate();
}

async function handleDaily(request, env) {
  const user = await authUser(request, env);
  if (!user) return json({ error: "bad_token" }, 401);

  const now = Math.floor(Date.now() / 1000);
  const today = dayKey(now);
  const row = await env.DB.prepare("SELECT daily_day, daily_streak FROM users WHERE id = ?")
    .bind(user.id)
    .first();
  const lastDay = Number(row?.daily_day) || 0;
  const lastStreak = Number(row?.daily_streak) || 0;

  if (lastDay === today) {
    return json({
      claimed: false,
      day: today,
      streak: lastStreak,
      minutes: 0,
      server_now: now,
    });
  }

  const streak = lastDay === dayBefore(today) ? lastStreak + 1 : 1;
  const minutes = DAILY_MINUTES[Math.min(DAILY_MINUTES.length - 1, streak - 1)];
  await env.DB.prepare("UPDATE users SET daily_day = ?, daily_streak = ? WHERE id = ?")
    .bind(today, streak, user.id)
    .run();
  return json({ claimed: true, day: today, streak, minutes, server_now: now });
}

// --- migawki zapisu ---

async function handleSnapshots(request, env) {
  const user = await authUser(request, env);
  if (!user) return json({ error: "bad_token" }, 401);

  if (request.method === "GET") {
    const result = await env.DB.prepare(
      `SELECT rev, saved_at, coins, length(data) AS size FROM snapshots
       WHERE user_id = ? ORDER BY rev DESC LIMIT ` + SNAPSHOT_KEEP,
    )
      .bind(user.id)
      .all();
    const snapshots = (result.results || []).map((row) => ({
      rev: Number(row.rev) || 0,
      saved_at: Number(row.saved_at) || 0,
      coins: Number(row.coins) || 0,
      size: Number(row.size) || 0,
    }));
    return json({ snapshots });
  }

  const body = await readJson(request);
  const rev = Math.floor(Number(body.rev));
  if (!Number.isFinite(rev) || rev <= 0) return json({ error: "bad_rev" }, 400);

  const row = await env.DB.prepare(
    "SELECT data, saved_at FROM snapshots WHERE user_id = ? AND rev = ?",
  )
    .bind(user.id, rev)
    .first();
  if (!row) return json({ error: "snapshot_missing" }, 404);

  let payload = null;
  try {
    payload = JSON.parse(row.data);
  } catch (error) {
    payload = null;
  }
  if (!payload || typeof payload !== "object" || Array.isArray(payload)) {
    return json({ error: "snapshot_missing" }, 404);
  }

  const now = Math.floor(Date.now() / 1000);
  const current = await env.DB.prepare("SELECT rev FROM saves WHERE user_id = ?")
    .bind(user.id)
    .first();
  const nextRev = (Number(current?.rev) || 0) + 1;
  const savedAt = Number(row.saved_at) || now;
  await env.DB.batch([
    env.DB.prepare(
      `INSERT INTO saves (user_id, data, saved_at, rev, updated) VALUES (?, ?, ?, ?, ?)
       ON CONFLICT(user_id) DO UPDATE SET
         data = excluded.data, saved_at = excluded.saved_at,
         rev = excluded.rev, updated = excluded.updated`,
    ).bind(user.id, row.data, savedAt, nextRev, now),
    env.DB.prepare("UPDATE users SET coins = ?, rebirths = ?, updated = ? WHERE id = ?").bind(
      Math.max(0, Number(payload.coins) || 0),
      Math.max(0, Math.floor(Number(payload.prestige) || 0)),
      now,
      user.id,
    ),
  ]);
  boardCache = { key: "", at: 0, payload: null };
  return json({ restored: true, save: payload, saved_at: savedAt, rev: nextRev });
}

// --- ranking i profile ---

async function badgeMap(env) {
  const result = await env.DB.prepare(
    "SELECT u.name AS name, b.badge AS badge FROM badges b JOIN users u ON u.id = b.user_id",
  ).all();
  const map = new Map();
  for (const row of result.results || []) {
    if (!map.has(row.name)) map.set(row.name, []);
    map.get(row.name).push(row.badge);
  }
  return map;
}

// Kopia listy kosmetyków z main.py: tylko te id mogą trafić do profilu i rankingu.
const AVATAR_IDS = [
  "explorer", "comet", "fox", "owl", "bot", "slime", "panda", "queen", "alien", "knight", "wizard", "dragon",
  "bee", "phantom", "ninja", "yeti", "pirate", "vampire", "pharaoh", "unicorn",
  "hacker", "glitch",
];
const OVERLAY_IDS = [
  "flower", "cat", "party", "horns", "phones", "halo", "antenna", "laurel", "crown", "visor", "hat", "tiara",
  "glasses", "mustache", "beanie", "chef", "bunny", "santa", "tophat", "antlers", "flamecrown", "thorncrown",
  "headset", "vr",
];
const HELD_IDS = [
  "bouquet", "balloon", "coin", "lantern", "wand", "rocket", "crystal", "sword",
  "key", "cocoa", "lollipop", "pizza", "flag", "umbrella", "orb", "hammer", "fishbowl", "saber",
  "terminal", "usb",
];
const AURA_IDS = [
  "sparks", "hearts", "sunbeam", "butterflies", "frost", "blaze", "shadow", "thunder",
  "code", "scan",
];
const PET_IDS = ["star", "kitty", "parrot", "spirit", "microbot", "drakeling", "drone", "byte"];
const BG_IDS = [
  "stars", "aurora", "candy", "fire", "ice", "nebula", "ocean", "gold", "storm",
  "blizzard", "rainbow", "meteor", "amber", "lava", "blackhole",
  "matrix", "cyber",
];
const COSMETIC_IDS = new Set([...AVATAR_IDS, ...OVERLAY_IDS, ...HELD_IDS, ...AURA_IDS, ...PET_IDS, ...BG_IDS]);
// przedmioty sezonowe/okolicznościowe: poza swoją kategorią pokazujemy je też
// w zakładce «Limitowane» panelu admina
// kazdy event to osobna zakladka w widoku "Limitowane" panelu admina:
// { id: "zima2026", label: "Zima 2026", items: ["santa", "cocoa"] }
// Lista jest celowo pusta - wpisz eventy, gdy beda gotowe.
const LIMITED_EVENTS = [
  {
    id: "beta",
    label: "Beta testy",
    items: [
      "hacker", "glitch", // portrety
      "headset", "vr", // nakladki
      "terminal", "usb", // trzymane
      "code", "scan", // aury
      "drone", "byte", // maskotki
      "matrix", "cyber", // tla awatara
    ],
  },
];
const LIMITED_IDS = LIMITED_EVENTS.reduce(
  (list, event) => list.concat((event.items || []).filter((id) => COSMETIC_IDS.has(id))),
  [],
);
// panel admina pokazuje listę przedmiotów do nadania w podziale na kategorie
const COSMETIC_GROUPS = [
  { kind: "avatar", label: "Portrety", items: AVATAR_IDS },
  { kind: "overlay", label: "Nakładki", items: OVERLAY_IDS },
  { kind: "held", label: "Trzymane", items: HELD_IDS },
  { kind: "aura", label: "Aury", items: AURA_IDS },
  { kind: "pet", label: "Maskotki", items: PET_IDS },
  { kind: "bg", label: "Tła awatara", items: BG_IDS },
  { kind: "limited", label: "Limitowane", events: LIMITED_EVENTS, items: LIMITED_IDS },
];

// Zapis przychodzi od klienta, więc wygląd bierzemy tylko wtedy, gdy gracz
// naprawdę kupił przedmiot. Bez tego każdy mógłby wpisać w plik obcą koronę.
function ownedCosmetics(data) {
  const list = data && Array.isArray(data.owned_cosmetics) ? data.owned_cosmetics : [];
  return new Set(list.filter((id) => typeof id === "string" && COSMETIC_IDS.has(id)));
}

function cleanLook(look, owned) {
  const source = look && typeof look === "object" ? look : {};
  const has = (kind, value) => {
    if (typeof value !== "string") return false;
    if (kind === "avatar" && value === "explorer") return true;
    return owned.has(value);
  };
  return {
    avatar: AVATAR_IDS.includes(source.avatar) && has("avatar", source.avatar)
      ? source.avatar
      : "explorer",
    overlay: OVERLAY_IDS.includes(source.overlay) && has("overlay", source.overlay)
      ? source.overlay
      : "",
    bg: BG_IDS.includes(source.bg) && has("bg", source.bg) ? source.bg : "",
    held: HELD_IDS.includes(source.held) && has("held", source.held) ? source.held : "",
    aura: AURA_IDS.includes(source.aura) && has("aura", source.aura) ? source.aura : "",
    pet: PET_IDS.includes(source.pet) && has("pet", source.pet) ? source.pet : "",
  };
}

// Monety i rebirthy trzymamy w kolumnach `users`, ale stare wpisy mają tam zera
// (kolumny doszły póżniej). Wtedy bierzemy wartości z zapisu, żeby ranking nie
// pokazywał 0 graczom z postępem.
function statsFromSave(raw) {
  try {
    const data = raw ? JSON.parse(raw) : null;
    if (!data || typeof data !== "object") {
      return { coins: 0, prestige: 0, gems: 0, look: cleanLook(null, new Set()) };
    }
    return {
      coins: Math.max(0, Number(data.coins) || 0),
      prestige: Math.max(0, Math.floor(Number(data.prestige) || 0)),
      gems: Math.max(0, Math.floor(Number(data.gems) || 0)),
      look: cleanLook(data.look, ownedCosmetics(data)),
    };
  } catch (error) {
    return { coins: 0, prestige: 0, gems: 0, look: cleanLook(null, new Set()) };
  }
}

async function handleLeaderboard(request, env) {
  const url = new URL(request.url);
  const sort = url.searchParams.get("sort") === "rebirths" ? "rebirths" : "coins";
  const who = normalizeName(url.searchParams.get("name") || "");
  const cacheKey = sort + "|" + who;
  const now = Date.now();
  if (boardCache.key === cacheKey && now - boardCache.at < BOARD_CACHE_MS) {
    const cached = new Response(JSON.stringify(boardCache.payload), {
      headers: {
        "content-type": "application/json; charset=utf-8",
        "cache-control": "public, max-age=30",
      },
    });
    return cached;
  }

  // Bez ORDER BY baza oddawała dowolne 100 kont, więc ranking pokazywał
  // przypadkowych graczy zamiast najlepszych.
  const order = sort === "rebirths" ? "u.rebirths DESC, u.coins DESC" : "u.coins DESC, u.rebirths DESC";
  const result = await env.DB.prepare(
    `SELECT u.name AS name, u.display AS display, u.coins AS coins, u.rebirths AS rebirths,
            u.updated AS updated, u.created AS created, s.data AS save
     FROM users u LEFT JOIN saves s ON s.user_id = u.id
     WHERE u.updated > 0 ORDER BY ${order}, u.name ASC LIMIT 100`,
  ).all();
  const handles = (result.results || []).map((row) => row.name);
  const badges = await badgeMap(env);
  const rows = (result.results || []).map((row) => {
    const stats = statsFromSave(row.save);
    const coins = Number(row.coins) || 0;
    const rebirths = Number(row.rebirths) || 0;
    return {
      name: row.display,
      coins: coins > 0 ? coins : stats.coins,
      rebirths: rebirths > 0 ? rebirths : stats.prestige,
      updated: Number(row.updated) || 0,
      created: Number(row.created) || 0,
      badges: badges.get(row.name) || [],
      look: stats.look,
    };
  });
  rows.sort((left, right) => {
    const first = sort === "rebirths" ? right.rebirths - left.rebirths : right.coins - left.coins;
    const second = sort === "rebirths" ? right.coins - left.coins : right.rebirths - left.rebirths;
    return first || second || String(left.name).localeCompare(String(right.name));
  });
  const players = rows.map((row, index) => ({ rank: index + 1, ...row }));

  let me = null;
  if (who) {
    // Najpierw szukamy siebie na pobranej liście — wtedy pozycja zgadza się
    // co do jednego z tym, co widać w tabeli (wcześniej liczyła się z kolumny
    // w bazie, więc stare konta miały inne miejsce niż na liście).
    const position = handles.indexOf(who);
    if (position >= 0) {
      const row = players[position];
      me = {
        rank: position + 1,
        name: row.name,
        coins: row.coins,
        rebirths: row.rebirths,
        created: row.created,
        updated: row.updated,
        badges: row.badges,
        look: row.look,
      };
    }
  }
  if (who && !me) {
    const row = await env.DB.prepare(
      `SELECT u.display AS display, u.coins AS coins, u.rebirths AS rebirths,
              u.created AS created, u.updated AS updated, s.data AS save
       FROM users u LEFT JOIN saves s ON s.user_id = u.id WHERE u.name = ?`,
    )
      .bind(who)
      .first();
    if (row) {
      const stats = statsFromSave(row.save);
      const coins = Number(row.coins) || 0 || stats.coins;
      const rebirths = Number(row.rebirths) || 0 || stats.prestige;
      const column = sort === "rebirths" ? "rebirths" : "coins";
      const value = sort === "rebirths" ? rebirths : coins;
      const better = await env.DB.prepare(
        `SELECT COUNT(*) AS ahead FROM users WHERE updated > 0 AND ${column} > ?`,
      )
        .bind(value)
        .first();
      me = {
        rank: Number(better?.ahead || 0) + 1,
        name: row.display,
        coins,
        rebirths,
        created: Number(row.created) || 0,
        updated: Number(row.updated) || 0,
        badges: badges.get(who) || [],
        look: stats.look,
      };
    }
  }

  const totalRow = await env.DB.prepare(
    "SELECT COUNT(*) AS total FROM users WHERE updated > 0",
  ).first();
  const payload = {
    sort,
    generated: Math.floor(now / 1000),
    total: Number(totalRow?.total || 0) || players.length,
    players,
    me,
  };
  boardCache = { key: cacheKey, at: now, payload };
  return new Response(JSON.stringify(payload), {
    headers: {
      "content-type": "application/json; charset=utf-8",
      // odpowiedź zawiera „me” konkretnego gracza, więc nie może iść do wspólnego cache
      "cache-control": who ? "private, max-age=30" : "public, max-age=30",
    },
  });
}

async function handleProfile(request, env) {
  const name = normalizeName(new URL(request.url).searchParams.get("name") || "");
  if (!name) return json({ error: "bad_name" }, 400);
  const row = await env.DB.prepare(
    `SELECT u.id, u.name, u.display, u.created, u.coins, u.rebirths, u.updated, s.data
     FROM users u LEFT JOIN saves s ON s.user_id = u.id WHERE u.name = ?`,
  )
    .bind(name)
    .first();
  if (!row) return json({ error: "no_user" }, 404);
  let save = null;
  try {
    save = row.data ? JSON.parse(row.data) : null;
  } catch (error) {
    save = null;
  }
  const badges = await badgeMap(env);
  const stats = save && typeof save === "object" ? save : {};
  const worlds = Array.isArray(stats.worlds) ? stats.worlds.length : 0;
  const achievements = Array.isArray(stats.achievements) ? stats.achievements.length : 0;
  const saveStats = statsFromSave(row.data);
  return json({
    name: row.name,
    display: row.display,
    created: Number(row.created) || 0,
    updated: Number(row.updated) || 0,
    coins: Number(row.coins) || saveStats.coins,
    rebirths: Number(row.rebirths) || saveStats.prestige,
    gems: saveStats.gems,
    look: saveStats.look,
    badges: badges.get(row.name) || [],
    stats: {
      clicks: Math.floor(Number(stats.clicks) || 0),
      playtime: Math.max(0, Number(stats.playtime) || 0),
      worlds,
      achievements,
      total_earned: Math.max(0, Number(stats.total_earned) || 0),
    },
  });
}

// --- kody twórców ---------------------------------------------------------
// Kod od twórcy daje graczowi bonus w grze, a jego użycie trafia do panelu
// admina. W przyszłości ten sam kod ma dawać -10% w sklepie, dlatego bonus
// i zniżka siedzą w jednej kolumnie `discount`.
const CODE_LIMIT = 8;
const CODE_WINDOW_SECONDS = 600;
const CODE_KEEP = 5000;

function normalizeCreatorCode(text) {
  // myślniki i spacje nie mają znaczenia: "aurum-2026" = "AURUM2026"
  return String(text || "")
    .toUpperCase()
    .replace(/[^A-Z0-9]/g, "")
    .slice(0, 24);
}

async function handleRedeemCode(request, env) {
  const user = await authUser(request, env);
  if (!user) return json({ error: "bad_token" }, 401);

  const body = await readJson(request);
  const code = normalizeCreatorCode(body.code);
  if (code.length < 3) return json({ error: "code_invalid" }, 400);

  const now = Math.floor(Date.now() / 1000);
  const key = "code:" + reportClientKey(request);
  const limit = await env.DB.prepare("SELECT count, reset FROM creator_limits WHERE key = ?")
    .bind(key)
    .first();
  if (limit && Number(limit.reset) > now && Number(limit.count) >= CODE_LIMIT) {
    const wait = Math.max(1, Number(limit.reset) - now);
    const response = json({ error: "too_many", retry_after: wait }, 429);
    response.headers.set("retry-after", String(wait));
    return response;
  }
  await env.DB.prepare(
    "INSERT INTO creator_limits (key, count, reset) VALUES (?, 1, ?) " +
      "ON CONFLICT(key) DO UPDATE SET " +
      "count = CASE WHEN creator_limits.reset <= ? THEN 1 ELSE creator_limits.count + 1 END, " +
      "reset = CASE WHEN creator_limits.reset <= ? THEN ? ELSE creator_limits.reset END",
  )
    .bind(key, now + CODE_WINDOW_SECONDS, now, now, now + CODE_WINDOW_SECONDS)
    .run();

  const row = await env.DB.prepare(
    "SELECT code, discount, minutes, active FROM creator_codes WHERE code = ?",
  )
    .bind(code)
    .first();
  if (!row) return json({ error: "code_invalid" }, 404);
  if (!Number(row.active)) return json({ error: "code_invalid" }, 404);

  // Jedno konto = jeden kod twórcy na zawsze: drugi kod nie może dać bonusu.
  const anyUse = await env.DB.prepare(
    "SELECT code FROM creator_uses WHERE user_id = ? ORDER BY id DESC LIMIT 1",
  )
    .bind(user.id)
    .first();
  if (anyUse) return json({ error: "code_already", code: anyUse.code }, 409);

  const used = await env.DB.prepare("SELECT id FROM creator_uses WHERE code = ? AND user_id = ?")
    .bind(code, user.id)
    .first();
  if (used) return json({ error: "code_used" }, 409);

  const discount = Math.max(0, Math.min(50, Math.round(Number(row.discount) || 10)));
  const minutes = Math.max(1, Math.min(7 * 24 * 60, Number(row.minutes) || 10));
  await env.DB.batch([
    env.DB.prepare(
      "INSERT INTO creator_uses (code, user_id, name, display, created, version) VALUES (?, ?, ?, ?, ?, ?)",
    ).bind(code, user.id, user.name, user.display, now, String(body.version || "").slice(0, 24)),
    env.DB.prepare(
      "DELETE FROM creator_uses WHERE id <= (SELECT id FROM creator_uses ORDER BY id DESC LIMIT 1 OFFSET ?)",
    ).bind(CODE_KEEP),
  ]);
  return json({ ok: true, code: row.code, tap_percent: discount, shop_percent: discount, minutes });
}

// --- panel administratora ---

async function handleAdmin(request, env, route) {
  const expected = String(env.ADMIN_KEY || "");
  if (expected.length < ADMIN_MIN_KEY_LENGTH) return json({ error: "admin_off" }, 503);
  const given = request.headers.get("x-admin-key") || "";
  if (!sameText(given, expected)) return json({ error: "admin_key" }, 401);

  if (route === "users" && request.method === "GET") {
    const result = await env.DB.prepare(
      `SELECT u.id, u.name, u.display, u.secret, u.created, u.last_seen, u.coins, u.rebirths,
              s.saved_at, s.rev, length(s.data) AS size
       FROM users u LEFT JOIN saves s ON s.user_id = u.id ORDER BY u.name`,
    ).all();
    const badges = await badgeMap(env);
    const users = [];
    for (const row of result.results || []) {
      users.push({
        name: row.name,
        display: row.display,
        created: row.created,
        last_seen: row.last_seen,
        coins: Number(row.coins) || 0,
        rebirths: Number(row.rebirths) || 0,
        badges: badges.get(row.name) || [],
        saved_at: row.saved_at,
        rev: row.rev,
        size: row.size,
        password: await openPassword(env, row.secret, row.id),
        has_password: Boolean(row.secret),
      });
    }
    return json({ users, badges: BADGES });
  }

  if (route === "badge" && request.method === "POST") {
    const body = await readJson(request);
    const name = normalizeName(String(body.name || ""));
    const badge = String(body.badge || "");
    if (!name) return json({ error: "bad_name" }, 400);
    if (!BADGES.includes(badge)) return json({ error: "bad_badge" }, 400);
    const user = await env.DB.prepare("SELECT id FROM users WHERE name = ?").bind(name).first();
    if (!user) return json({ error: "no_user" }, 404);
    if (body.on === false) {
      await env.DB.prepare("DELETE FROM badges WHERE user_id = ? AND badge = ?").bind(user.id, badge).run();
    } else {
      await env.DB.prepare(
        "INSERT INTO badges (user_id, badge, granted) VALUES (?, ?, ?) ON CONFLICT(user_id, badge) DO NOTHING",
      )
        .bind(user.id, badge, Math.floor(Date.now() / 1000))
        .run();
    }
    boardCache = { key: "", at: 0, payload: null };
    return json({ ok: true, badges: (await badgeMap(env)).get(name) || [] });
  }

  if (route === "save" && request.method === "GET") {
    const name = normalizeName(new URL(request.url).searchParams.get("name") || "");
    if (!name) return json({ error: "bad_name" }, 400);
    const row = await env.DB.prepare(
      `SELECT u.id, u.display, u.secret, u.created, u.last_seen, s.data, s.saved_at, s.rev
       FROM users u LEFT JOIN saves s ON s.user_id = u.id WHERE u.name = ?`,
    )
      .bind(name)
      .first();
    if (!row) return json({ error: "no_user" }, 404);
    let save = null;
    try {
      save = row.data ? JSON.parse(row.data) : null;
    } catch (error) {
      save = null;
    }
    return json({
      user: {
        name: row.display,
        password: await openPassword(env, row.secret, row.id),
        created: row.created,
        last_seen: row.last_seen,
      },
      save,
      saved_at: row.saved_at || 0,
      rev: row.rev || 0,
    });
  }

  if (route === "codes" && request.method === "GET") {
    const codes = await env.DB.prepare(
      `SELECT c.code, c.note, c.discount, c.minutes, c.active, c.created,
              (SELECT COUNT(*) FROM creator_uses u WHERE u.code = c.code) AS uses
       FROM creator_codes c ORDER BY c.created DESC, c.code`,
    ).all();
    const uses = await env.DB.prepare(
      "SELECT id, code, name, display, created FROM creator_uses ORDER BY id DESC LIMIT 100",
    ).all();
    return json({ codes: codes.results || [], uses: uses.results || [] });
  }

  if (route === "codes" && request.method === "POST") {
    const body = await readJson(request);
    const action = String(body.action || "create");
    const code = normalizeCreatorCode(body.code);
    if (!code) return json({ error: "bad_code" }, 400);

    if (action === "create") {
      const note = String(body.note || "").trim().slice(0, 60);
      const discount = Math.max(0, Math.min(50, Math.round(Number(body.discount) || 10)));
      const minutes = Math.max(1, Math.min(7 * 24 * 60, Math.round(Number(body.minutes) || 10)));
      await env.DB.prepare(
        "INSERT INTO creator_codes (code, note, discount, minutes, active, created) " +
          "VALUES (?, ?, ?, ?, 1, ?) ON CONFLICT(code) DO UPDATE SET " +
          "note = excluded.note, discount = excluded.discount, " +
          "minutes = excluded.minutes, active = 1",
      )
        .bind(code, note, discount, minutes, Math.floor(Date.now() / 1000))
        .run();
      return json({ ok: true, code });
    }

    if (action === "toggle") {
      const active = body.active === true ? 1 : 0;
      await env.DB.prepare("UPDATE creator_codes SET active = ? WHERE code = ?")
        .bind(active, code)
        .run();
      return json({ ok: true, active: Boolean(active) });
    }

    if (action === "delete") {
      await env.DB.batch([
        env.DB.prepare("DELETE FROM creator_codes WHERE code = ?").bind(code),
        env.DB.prepare("DELETE FROM creator_uses WHERE code = ?").bind(code),
      ]);
      return json({ ok: true });
    }

    return json({ error: "bad_action" }, 400);
  }

  if (route === "reports" && request.method === "GET") {
    const result = await env.DB.prepare(
      "SELECT id, created, version, platform, message, actions FROM reports ORDER BY id DESC LIMIT 50",
    ).all();
    return json({ reports: result.results || [] });
  }

  if (route === "export" && request.method === "GET") {
    const result = await env.DB.prepare(
      `SELECT u.id, u.name, u.display, u.secret, u.created, u.last_seen, s.data, s.saved_at, s.rev
       FROM users u LEFT JOIN saves s ON s.user_id = u.id ORDER BY u.name`,
    ).all();
    const accounts = await Promise.all((result.results || []).map(async (row) => {
      let save = null;
      try {
        save = row.data ? JSON.parse(row.data) : null;
      } catch (error) {
        save = null;
      }
      return {
        name: row.name,
        display: row.display,
        password: await openPassword(env, row.secret, row.id),
        created: row.created,
        last_seen: row.last_seen,
        saved_at: row.saved_at || 0,
        rev: row.rev || 0,
        save,
      };
    }));
    return json({ exported: Math.floor(Date.now() / 1000), accounts });
  }

  // dopisanie monet, gemów i kosmetyków do zapisu gracza (panel admina)
  if (route === "grant" && request.method === "POST") {
    const body = await readJson(request);
    const name = normalizeName(String(body.name || ""));
    if (!name) return json({ error: "bad_name" }, 400);
    const coins = Math.max(0, Math.min(1e15, Math.floor(Number(body.coins) || 0)));
    const gems = Math.max(0, Math.min(1_000_000_000, Math.floor(Number(body.gems) || 0)));
    const wanted = (Array.isArray(body.cosmetics) ? body.cosmetics : [])
      .filter((id) => typeof id === "string" && COSMETIC_IDS.has(id));
    if (!Number.isFinite(coins) || !Number.isFinite(gems) || (!coins && !gems && !wanted.length)) {
      return json({ error: "nothing" }, 400);
    }
    const user = await env.DB.prepare("SELECT id, name FROM users WHERE name = ?").bind(name).first();
    if (!user) return json({ error: "no_user" }, 404);
    const row = await env.DB.prepare("SELECT data, rev FROM saves WHERE user_id = ?")
      .bind(user.id)
      .first();
    let save = {};
    if (row) {
      try {
        save = JSON.parse(row.data) || {};
      } catch (error) {
        save = {};
      }
    }
    if (!save || typeof save !== "object" || Array.isArray(save)) save = {};
    const now = Math.floor(Date.now() / 1000);
    save.coins = Math.max(0, Number(save.coins) || 0) + coins;
    // dopisane monety liczą się jak zarobione, inaczej anty-cheat odbiłby
    // pierwszy prawdziwy zapis gracza po prezencie
    save.total_earned = Math.max(0, Number(save.total_earned) || 0) + coins;
    save.gems = Math.max(0, Math.floor(Number(save.gems) || 0)) + gems;
    const owned = Array.isArray(save.owned_cosmetics)
      ? save.owned_cosmetics.filter((id) => typeof id === "string")
      : [];
    for (const id of wanted) if (!owned.includes(id)) owned.push(id);
    save.owned_cosmetics = owned;
    const data = JSON.stringify(save);
    if (enc(data).length > SAVE_LIMIT) return json({ error: "too_large" }, 413);
    const rev = (Number(row && row.rev) || 0) + 1;
    await env.DB.batch([
      env.DB.prepare(
        "INSERT INTO saves (user_id, data, saved_at, rev, updated) VALUES (?, ?, ?, ?, ?) " +
          "ON CONFLICT(user_id) DO UPDATE SET data = excluded.data, " +
          "saved_at = excluded.saved_at, rev = excluded.rev, updated = excluded.updated",
      ).bind(user.id, data, now, rev, now),
      env.DB.prepare("UPDATE users SET coins = ?, updated = ? WHERE id = ?").bind(
        save.coins,
        now,
        user.id,
      ),
    ]);
    boardCache = { key: "", at: 0, payload: null };
    return json({
      ok: true,
      coins: save.coins,
      gems: save.gems,
      owned: owned.length,
      granted: wanted,
      rev,
    });
  }

  // nadanie kosmetykow wszystkim kontom naraz (okienko kosmetyku w panelu)
  if (route === "grantall" && request.method === "POST") {
    const body = await readJson(request);
    const wanted = (Array.isArray(body.cosmetics) ? body.cosmetics : [])
      .filter((id) => typeof id === "string" && COSMETIC_IDS.has(id));
    if (!wanted.length) return json({ error: "nothing" }, 400);
    const list = await env.DB.prepare("SELECT id, name FROM users").all();
    const now = Math.floor(Date.now() / 1000);
    let accounts = 0;
    let added = 0;
    for (const user of list.results || []) {
      const row = await env.DB.prepare("SELECT data, rev FROM saves WHERE user_id = ?")
        .bind(user.id)
        .first();
      let save = {};
      if (row) {
        try {
          save = JSON.parse(row.data) || {};
        } catch (error) {
          save = {};
        }
      }
      if (!save || typeof save !== "object" || Array.isArray(save)) save = {};
      const owned = Array.isArray(save.owned_cosmetics)
        ? save.owned_cosmetics.filter((id) => typeof id === "string")
        : [];
      const before = owned.length;
      for (const id of wanted) if (!owned.includes(id)) owned.push(id);
      save.owned_cosmetics = owned;
      const data = JSON.stringify(save);
      if (enc(data).length > SAVE_LIMIT) continue;
      const rev = (Number(row && row.rev) || 0) + 1;
      await env.DB.prepare(
        "INSERT INTO saves (user_id, data, saved_at, rev, updated) VALUES (?, ?, ?, ?, ?) " +
          "ON CONFLICT(user_id) DO UPDATE SET data = excluded.data, " +
          "saved_at = excluded.saved_at, rev = excluded.rev, updated = excluded.updated",
      )
        .bind(user.id, data, now, rev, now)
        .run();
      accounts += 1;
      added += owned.length - before;
    }
    boardCache = { key: "", at: 0, payload: null };
    return json({ ok: true, accounts, added, granted: wanted });
  }

  if (route === "delete" && request.method === "POST") {
    const body = await readJson(request);
    const name = normalizeName(String(body.name || ""));
    if (!name) return json({ error: "bad_name" }, 400);
    const user = await env.DB.prepare("SELECT id FROM users WHERE name = ?").bind(name).first();
    if (!user) return json({ error: "no_user" }, 404);
    await env.DB.batch([
      env.DB.prepare("DELETE FROM saves WHERE user_id = ?").bind(user.id),
      env.DB.prepare("DELETE FROM tokens WHERE user_id = ?").bind(user.id),
      env.DB.prepare("DELETE FROM users WHERE id = ?").bind(user.id),
    ]);
    return json({ ok: true });
  }

  return json({ error: "not_found" }, 404);
}

const HOME_HTML = `<!doctype html>
<html lang="pl"><head><meta charset="utf-8"><title>Aurumfall — serwer kont</title>
<style>body{margin:0;font-family:Segoe UI,system-ui,sans-serif;background:#0a0f1a;color:#e9edff;padding:32px}
h1{font-size:20px}p{color:#8b96bb;font-size:14px;line-height:1.6}a{color:#ffe08a}</style></head>
<body><h1>Serwer kont Aurumfall</h1>
<p>Ten adres obsługuje wyłącznie grę: rejestrację, logowanie i kopię zapisu.<br>
Panel z bazą kont: <a href="/admin">/admin</a></p></body></html>`;

const ADMIN_HTML = `<!doctype html>
<html lang="pl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Konta — Aurumfall</title>
<style>
body{margin:0;font-family:Segoe UI,system-ui,sans-serif;background:#0a0f1a;color:#e9edff;padding:26px}
h1{font-size:20px;margin:0 0 4px}
p.hint{color:#8b96bb;font-size:13px;margin:0 0 18px;line-height:1.5}
.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:14px}
input{background:#16213a;border:1px solid #1d2a45;color:#e9edff;padding:8px 10px;border-radius:6px;font-size:14px}
button{background:#1d2b49;color:#ffe08a;border:1px solid #2a3b60;padding:8px 12px;border-radius:6px;font-size:13px;cursor:pointer;margin-right:4px}
button:hover{background:#243252}
button.danger{color:#ff9a9a}
table{border-collapse:collapse;width:100%;font-size:13px}
th,td{text-align:left;padding:8px;border-bottom:1px solid #16213a;vertical-align:top}
th{color:#8b96bb;font-weight:600}
pre{background:#111a2b;border:1px solid #1d2a45;padding:12px;border-radius:8px;overflow:auto;max-height:440px;font-size:12px}
#msg{color:#ff9a9a;font-size:13px;min-height:18px;margin-bottom:10px}
.muted{color:#8b96bb}
.badge{background:#16213a;border:1px solid #2a3b60;color:#8b96bb;padding:3px 8px;border-radius:20px;font-size:12px;margin:0 4px 4px 0;cursor:pointer}
.badge.on{background:#3b2f12;border-color:#b08a2a;color:#ffe08a;font-weight:600}
.chips{display:flex;flex-wrap:wrap;gap:4px;margin-top:8px}
.chips .badge{margin:0}
.tabs{display:flex;flex-wrap:wrap;gap:6px;margin:14px 0 0}
.tab{background:#111a2b;border:1px solid #1d2a45;color:#8b96bb;padding:6px 11px;border-radius:6px;font-size:12px;margin:0;cursor:pointer}
.tab:hover{background:#16213a}
.tab.on{background:#3b2f12;border-color:#b08a2a;color:#ffe08a;font-weight:600}
.tabs.sub{margin-top:8px}
.tabs.sub .tab{font-size:11px;padding:4px 9px}
.cards{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}
.cos{width:88px;margin:0;padding:6px;display:flex;flex-direction:column;align-items:center;gap:4px;
  background:#111a2b;border:1px solid #1d2a45;border-radius:10px;color:#8b96bb;font-size:11px;font-weight:400}
.cos:hover{background:#16213a;border-color:#2a3b60}
.cos.on{background:#3b2f12;border-color:#b08a2a;color:#ffe08a;font-weight:600}
.cos img{width:56px;height:56px;object-fit:contain;border-radius:8px;
  background:radial-gradient(circle at 50% 40%,#1d2b49,#0d1424)}
.cos span{line-height:1.2;text-align:center;word-break:break-word}
.cosGroup{width:100%;margin-top:12px}
.cosGroupLabel{font-size:11px;letter-spacing:.04em;text-transform:uppercase;color:#c7d1ee;margin-bottom:6px}
.cosGroup .cards{margin-top:0}
.modal{position:fixed;inset:0;z-index:50;display:flex;align-items:center;justify-content:center;
  background:rgba(4,8,16,.72);padding:16px}
.modal.hidden{display:none}
.sheet{width:min(340px,94vw);background:#101a2c;border:1px solid #24345a;border-radius:14px;
  padding:18px;box-shadow:0 18px 50px rgba(0,0,0,.55)}
.sheet img{display:block;width:96px;height:96px;object-fit:contain;margin:0 auto 10px;border-radius:10px;
  background:radial-gradient(circle at 50% 40%,#1d2b49,#0d1424)}
.sheet h3{margin:0;font-size:16px;text-align:center;color:#ffe08a}
.sheet .kind{text-align:center;font-size:11px;color:#8b96bb;margin:2px 0 10px}
.sheet .close{width:100%;margin:6px 0 0}
.progress{font-size:12px;color:#c7d1ee;line-height:1.5}
h2{font-size:16px;margin:24px 0 6px;color:#ffe08a}
</style></head>
<body>
<h1>Konta Aurumfall</h1>
<p class="hint">Hasła pokazują się odszyfrowane z kopii AES-GCM (klucz pochodzi z ADMIN_KEY).<br>
Konta założone przed tą zmianą pokażą hasło po pierwszym zalogowaniu.</p>
<div class="row">
  <input id="key" type="password" placeholder="Klucz administratora" size="36" autocomplete="off">
  <button id="load">Pokaż konta</button>
  <button id="export">Pobierz wszystko (JSON)</button>
  <button id="reports">Raporty błędów</button>
  <button id="codesButton">Kody twórców</button>
</div>
<div id="msg"></div>
<table>
  <thead><tr><th>Konto</th><th>Hasło</th><th>Postęp</th><th>Odznaki</th><th>Utworzone</th><th>Ostatnio</th><th>Akcje</th></tr></thead>
  <tbody id="rows"></tbody>
</table>
<section id="grant">
  <h2>Dodaj zasoby</h2>
  <p class="hint">Dopisuje monety, gemy i kosmetyki do zapisu na koncie. Gracz zobaczy je
  po wczytaniu zapisu z konta — gra robi to przy starcie, a przycisk «Dodaj» w wierszu
  podpowiada nazwę konta.</p>
  <div class="row">
    <input id="grantName" placeholder="Konto (nazwa)" size="18" autocomplete="off">
    <input id="grantCoins" type="number" min="0" step="1000" placeholder="Monety" style="width:140px">
    <input id="grantGems" type="number" min="0" step="1" placeholder="Gemy" style="width:110px">
    <button id="grantSend">Dodaj</button>
  </div>
  <div class="row" style="margin-top:10px">
    <button id="cosAll">Dodaj wszystko</button>
    <span id="cosCount" class="muted"></span>
  </div>
  <div class="tabs" id="cosTabs"></div>
  <div class="tabs sub" id="cosEvents"></div>
  <p class="hint" id="cosEmpty" hidden></p>
  <div id="grantCosmetics" class="cards"></div>
  <div class="modal hidden" id="cosModal">
    <div class="sheet">
      <img id="cosModalImg" alt="">
      <h3 id="cosModalName"></h3>
      <div class="kind" id="cosModalKind"></div>
      <div id="cosModalInfo" class="muted" style="font-size:12px;margin-bottom:8px;text-align:center"></div>
      <div class="row"><button id="cosModalPick">Zaznacz do dodania</button></div>
      <div class="row">
        <input id="cosModalAccount" placeholder="Nazwa konta" size="14" autocomplete="off">
        <button id="cosModalOne">Daj temu kontu</button>
      </div>
      <div class="row">
        <button id="cosModalAll">Daj każdemu kontu</button>
        <button id="cosModalCopy">Kopiuj ID</button>
      </div>
      <button class="close danger" id="cosModalClose">Zamknij</button>
    </div>
  </div>
</section>
<section id="codes" hidden>
  <h2>Kody twórców</h2>
  <p class="hint">Każde użycie kodu w grze trafia na tę listę. Kod daje graczowi
  +10% do kliknięć na pierwsze 10 minut (pola bonusu i czasu można zmienić),
  a w przyszłości ten sam bonus ma dawać -10% w sklepie.</p>
  <div class="row">
    <input id="codeValue" placeholder="KOD (np. AURUM2026)" size="20" maxlength="24" autocomplete="off">
    <input id="codeNote" placeholder="Opis (np. kanał YouTube)" size="26" maxlength="60" autocomplete="off">
    <input id="codeBonus" type="number" value="10" min="0" max="50" style="width:74px" title="Bonus w procentach">
    <input id="codeMinutes" type="number" value="10" min="1" max="10080" style="width:84px" title="Czas w minutach">
    <button id="codeCreate">Dodaj kod</button>
  </div>
  <table>
    <thead><tr><th>Kod</th><th>Opis</th><th>Użycia</th><th>Bonus</th><th>Utworzony</th><th>Akcje</th></tr></thead>
    <tbody id="codeRows"></tbody>
  </table>
  <h2>Ostatnie użycia</h2>
  <table>
    <thead><tr><th>Konto</th><th>Kod</th><th>Kiedy</th></tr></thead>
    <tbody id="codeUses"></tbody>
  </table>
</section>
<pre id="view" hidden></pre>
<script>
var keyInput = document.getElementById("key");
var msg = document.getElementById("msg");
var rows = document.getElementById("rows");
var view = document.getElementById("view");
keyInput.value = sessionStorage.getItem("adminKey") || "";

function escapeHtml(text) {
  return String(text == null ? "" : text).replace(/[&<>"']/g, function (ch) {
    return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch];
  });
}
function stamp(seconds) {
  if (!seconds) return "—";
  return new Date(Number(seconds) * 1000).toLocaleString("pl-PL");
}
function headers() { return { "x-admin-key": keyInput.value }; }

async function load() {
  msg.textContent = "";
  sessionStorage.setItem("adminKey", keyInput.value);
  var res = await fetch("/admin/api/users", { headers: headers() });
  var data = await res.json();
  rows.innerHTML = "";
  if (!res.ok) {
    msg.textContent = data.error === "admin_off"
      ? "Serwer nie ma ustawionego klucza administratora."
      : "Zły klucz administratora.";
    return;
  }
  if (!data.users.length) {
    msg.textContent = "Brak kont — jeszcze nikt się nie zarejestrował.";
    return;
  }
  var labels = { owner: "Owner", og: "OG", partner: "Partner", beta: "Beta Tester" };
  data.users.forEach(function (user) {
    var tr = document.createElement("tr");
    tr.innerHTML =
      "<td><b>" + escapeHtml(user.display) + "</b><br><span class='muted'>" + escapeHtml(user.name) + "</span></td>" +
      "<td>" + (user.password
        ? "<code>" + escapeHtml(user.password) + "</code>"
        : (user.has_password
          ? "<span class='muted'>nie odszyfrowano</span>"
          : "<span class='muted'>po zalogowaniu</span>")) + "</td>" +
      "<td><span class='progress'>" + formatCoins(user.coins) + " monet<br>" +
        user.rebirths + " rebirthów</span></td>" +
      "<td class='badgecell'></td>" +
      "<td>" + stamp(user.created) + "</td>" +
      "<td>" + stamp(user.last_seen) + "</td>";
    var cell = tr.querySelector(".badgecell");
    (data.badges || ["owner", "og", "beta"]).forEach(function (badge) {
      var button = document.createElement("button");
      button.className = "badge" + ((user.badges || []).indexOf(badge) >= 0 ? " on" : "");
      button.textContent = labels[badge] || badge;
      button.onclick = function () { toggleBadge(user.name, badge, button); };
      cell.appendChild(button);
    });
    var actions = document.createElement("td");
    var give = document.createElement("button");
    give.textContent = "Dodaj";
    give.onclick = function () {
      document.getElementById("grantName").value = user.name;
      document.getElementById("grant").scrollIntoView({ behavior: "smooth", block: "start" });
    };
    var show = document.createElement("button");
    show.textContent = "Zapis";
    show.onclick = function () { showSave(user.name); };
    var del = document.createElement("button");
    del.textContent = "Usuń";
    del.className = "danger";
    del.onclick = function () { remove(user.name); };
    actions.appendChild(give);
    actions.appendChild(show);
    actions.appendChild(del);
    tr.appendChild(actions);
    rows.appendChild(tr);
  });
}

async function toggleBadge(name, badge, button) {
  var on = button.className.indexOf("on") < 0;
  var res = await fetch("/admin/api/badge", {
    method: "POST",
    headers: Object.assign({ "content-type": "application/json" }, headers()),
    body: JSON.stringify({ name: name, badge: badge, on: on }),
  });
  if (!res.ok) { msg.textContent = "Nie udało się zmienić odznaki."; return; }
  button.className = "badge" + (on ? " on" : "");
}

function formatCoins(value) {
  var number = Number(value) || 0;
  if (number >= 1e15) return (number / 1e15).toFixed(1).replace(".", ",") + " bld";
  if (number >= 1e12) return (number / 1e12).toFixed(1).replace(".", ",") + " bln";
  if (number >= 1e9) return (number / 1e9).toFixed(1).replace(".", ",") + " mld";
  if (number >= 1e6) return (number / 1e6).toFixed(1).replace(".", ",") + " mln";
  if (number >= 1e3) return (number / 1e3).toFixed(1).replace(".", ",") + " tys.";
  return String(Math.floor(number));
}

async function showSave(name) {
  var res = await fetch("/admin/api/save?name=" + encodeURIComponent(name), { headers: headers() });
  var data = await res.json();
  view.hidden = false;
  view.textContent = res.ok ? JSON.stringify(data, null, 2) : "Błąd: " + data.error;
}

async function remove(name) {
  if (!confirm("Usunąć konto " + name + " razem z jego zapisem?")) return;
  var res = await fetch("/admin/api/delete", {
    method: "POST",
    headers: Object.assign({ "content-type": "application/json" }, headers()),
    body: JSON.stringify({ name: name }),
  });
  if (!res.ok) { msg.textContent = "Nie udało się usunąć konta."; return; }
  load();
}

var cosmeticGroups = ${JSON.stringify(COSMETIC_GROUPS)};
// kategoria kazdego id: po niej budujemy sciezke do obrazka
var cosmeticKind = {};
var cosmeticKindLabel = {
  avatar: "Portret", overlay: "Nakładka", held: "Trzymane",
  aura: "Aura", pet: "Maskotka", bg: "Tło awatara",
};
cosmeticGroups.forEach(function (group) {
  if (group.kind === "limited") return;
  group.items.forEach(function (id) {
    if (!cosmeticKind[id]) cosmeticKind[id] = group.kind;
  });
});
var cosmeticAll = Object.keys(cosmeticKind);
// wybrane id trzymamy poza DOM, zeby przelaczanie zakladek ich nie gubilo
var cosmeticPick = {};
var cosmeticTab = cosmeticGroups[0].kind;
var cosmeticEvent = "";
var cosmeticFocus = "";

function cosmeticImage(id) {
  var kind = cosmeticKind[id];
  if (kind === "avatar") return "/cosmetics/avatar_" + id + ".png";
  if (kind === "overlay") return "/cosmetics/overlay_" + id + ".png";
  if (kind === "held") return "/cosmetics/held_" + id + ".png";
  if (kind === "aura") return "/cosmetics/aura_" + id + ".png";
  if (kind === "pet") return "/cosmetics/pet_" + id + ".png";
  if (kind === "bg") return "/cosmetics/avatar_bg_" + id + "_0.png";
  return "";
}

function paintCosmeticCount() {
  var count = cosmeticAll.filter(function (id) { return !!cosmeticPick[id]; }).length;
  document.getElementById("cosCount").textContent =
    count ? count + " z " + cosmeticAll.length + " wybranych" : "";
  document.getElementById("cosAll").textContent =
    count === cosmeticAll.length ? "Odznacz wszystko" : "Dodaj wszystko";
}

function cosmeticCard(id) {
  var card = document.createElement("button");
  card.className = "cos" + (cosmeticPick[id] ? " on" : "");
  var img = document.createElement("img");
  img.src = cosmeticImage(id);
  img.alt = "";
  var name = document.createElement("span");
  name.textContent = id;
  card.appendChild(img);
  card.appendChild(name);
  card.onclick = function () { openCosmetic(id); };
  return card;
}

function paintCosmeticTabs() {
  var tabs = document.getElementById("cosTabs");
  var eventsRow = document.getElementById("cosEvents");
  var holder = document.getElementById("grantCosmetics");
  var empty = document.getElementById("cosEmpty");
  tabs.innerHTML = "";
  eventsRow.innerHTML = "";
  holder.innerHTML = "";
  empty.hidden = true;
  cosmeticGroups.forEach(function (group) {
    var tab = document.createElement("button");
    tab.className = "tab" + (group.kind === cosmeticTab ? " on" : "");
    tab.textContent = group.label;
    tab.onclick = function () {
      cosmeticTab = group.kind;
      cosmeticEvent = "";
      paintCosmeticTabs();
    };
    tabs.appendChild(tab);
  });
  var current = cosmeticGroups.filter(function (group) {
    return group.kind === cosmeticTab;
  })[0];
  var items = current.items;
  if (current.kind === "limited") {
    var events = current.events || [];
    if (!events.length) {
      empty.hidden = false;
      empty.textContent = "Brak eventów - lista jest pusta. Eventy dodajesz w LIMITED_EVENTS w sync_server/index.js.";
    } else {
      var chosen = events.filter(function (event) { return event.id === cosmeticEvent; })[0];
      if (!chosen) chosen = events[0];
      cosmeticEvent = chosen.id;
      events.forEach(function (event) {
        var chip = document.createElement("button");
        chip.className = "tab" + (event.id === cosmeticEvent ? " on" : "");
        chip.textContent = event.label;
        chip.onclick = function () {
          cosmeticEvent = event.id;
          paintCosmeticTabs();
        };
        eventsRow.appendChild(chip);
      });
      items = chosen.items || [];
      if (!items.length) {
        empty.hidden = false;
        empty.textContent = "Ten event nie ma jeszcze przedmiotów.";
      }
    }
  }
  if (current.kind === "limited" && items.length) {
    // w zakladce Limitowane kazdy rodzaj kosmetyku ma wlasna sekcje
    cosmeticGroups.forEach(function (group) {
      if (group.kind === "limited") return;
      var part = items.filter(function (id) { return cosmeticKind[id] === group.kind; });
      if (!part.length) return;
      var block = document.createElement("div");
      block.className = "cosGroup";
      var label = document.createElement("div");
      label.className = "cosGroupLabel";
      label.textContent = group.label;
      var row = document.createElement("div");
      row.className = "cards";
      part.forEach(function (id) { row.appendChild(cosmeticCard(id)); });
      block.appendChild(label);
      block.appendChild(row);
      holder.appendChild(block);
    });
  } else {
    items.forEach(function (id) { holder.appendChild(cosmeticCard(id)); });
  }
  paintCosmeticCount();
}

function cosmeticStatus(text) {
  msg.textContent = text || "";
  document.getElementById("cosModalInfo").textContent = text || "";
}

function openCosmetic(id) {
  cosmeticFocus = id;
  document.getElementById("cosModalImg").src = cosmeticImage(id);
  document.getElementById("cosModalImg").alt = id;
  document.getElementById("cosModalName").textContent = id;
  document.getElementById("cosModalKind").textContent =
    cosmeticKindLabel[cosmeticKind[id]] || "Kosmetyk";
  cosmeticStatus("");
  document.getElementById("cosModalPick").textContent =
    cosmeticPick[id] ? "Usuń z zaznaczonych" : "Zaznacz do dodania";
  var account = document.getElementById("cosModalAccount");
  if (!account.value) account.value = document.getElementById("grantName").value.trim();
  document.getElementById("cosModal").classList.remove("hidden");
}

function closeCosmetic() {
  document.getElementById("cosModal").classList.add("hidden");
  cosmeticFocus = "";
}

document.getElementById("cosModalPick").onclick = function () {
  if (!cosmeticFocus) return;
  if (cosmeticPick[cosmeticFocus]) delete cosmeticPick[cosmeticFocus];
  else cosmeticPick[cosmeticFocus] = true;
  paintCosmeticTabs();
  document.getElementById("cosModalPick").textContent =
    cosmeticPick[cosmeticFocus] ? "Usuń z zaznaczonych" : "Zaznacz do dodania";
};

document.getElementById("cosModalOne").onclick = async function () {
  if (!cosmeticFocus) return;
  var name = document.getElementById("cosModalAccount").value.trim();
  if (!name) { cosmeticStatus("Wpisz nazwę konta."); return; }
  cosmeticStatus("Dodaję...");
  var res = await fetch("/admin/api/grant", {
    method: "POST",
    headers: Object.assign({ "content-type": "application/json" }, headers()),
    body: JSON.stringify({ name: name, cosmetics: [cosmeticFocus] }),
  });
  var data = await res.json();
  if (!res.ok) {
    cosmeticStatus(data.error === "no_user"
      ? "Nie ma takiego konta."
      : "Nie udało się dodać (" + (data.error || res.status) + ").");
    return;
  }
  cosmeticStatus("Dodano " + cosmeticFocus + " do konta " + name + ".");
  load();
};

document.getElementById("cosModalAll").onclick = async function () {
  if (!cosmeticFocus) return;
  if (!confirm("Dodać " + cosmeticFocus + " do wszystkich kont?")) return;
  cosmeticStatus("Dodaję do wszystkich kont...");
  var res = await fetch("/admin/api/grantall", {
    method: "POST",
    headers: Object.assign({ "content-type": "application/json" }, headers()),
    body: JSON.stringify({ cosmetics: [cosmeticFocus] }),
  });
  var data = await res.json();
  if (!res.ok) {
    cosmeticStatus("Nie udało się dodać (" + (data.error || res.status) + ").");
    return;
  }
  cosmeticStatus("Dodano " + cosmeticFocus + " do " + data.accounts + " kont.");
  load();
};

document.getElementById("cosModalCopy").onclick = function () {
  if (!cosmeticFocus) return;
  if (navigator.clipboard) navigator.clipboard.writeText(cosmeticFocus);
  cosmeticStatus("Skopiowano id: " + cosmeticFocus);
};

document.getElementById("cosModalClose").onclick = closeCosmetic;
document.getElementById("cosModal").onclick = function (event) {
  if (event.target === this) closeCosmetic();
};
document.addEventListener("keydown", function (event) {
  if (event.key === "Escape") closeCosmetic();
});

paintCosmeticTabs();

document.getElementById("cosAll").onclick = function () {
  var everything = cosmeticAll.every(function (id) { return !!cosmeticPick[id]; });
  cosmeticPick = {};
  if (!everything) cosmeticAll.forEach(function (id) { cosmeticPick[id] = true; });
  paintCosmeticTabs();
};

async function grant() {
  var name = document.getElementById("grantName").value.trim();
  var coins = Number(document.getElementById("grantCoins").value) || 0;
  var gems = Number(document.getElementById("grantGems").value) || 0;
  var picked = cosmeticAll.filter(function (id) { return !!cosmeticPick[id]; });
  if (!name) { msg.textContent = "Wpisz nazwę konta."; return; }
  if (coins <= 0 && gems <= 0 && !picked.length) {
    msg.textContent = "Nic nie wybrano — podaj monety, gemy albo kosmetyk.";
    return;
  }
  msg.textContent = "";
  var res = await fetch("/admin/api/grant", {
    method: "POST",
    headers: Object.assign({ "content-type": "application/json" }, headers()),
    body: JSON.stringify({ name: name, coins: coins, gems: gems, cosmetics: picked }),
  });
  var data = await res.json();
  if (!res.ok) {
    msg.textContent = data.error === "no_user"
      ? "Nie ma takiego konta."
      : "Nie udało się dodać (" + (data.error || res.status) + ").";
    return;
  }
  document.getElementById("grantCoins").value = "";
  document.getElementById("grantGems").value = "";
  cosmeticPick = {};
  paintCosmeticTabs();
  alert(
    "Dodano do " + name + ": " + formatCoins(data.coins) +
    " monet, " + data.gems + " gemów, " + data.owned + " kosmetyków.",
  );
  load();
}

async function exportAll() {
  var res = await fetch("/admin/api/export", { headers: headers() });
  if (!res.ok) { msg.textContent = "Eksport nie udał się (klucz?)."; return; }
  var text = await res.text();
  var blob = new Blob([text], { type: "application/json" });
  var link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = "aurumfall-konta.json";
  link.click();
  URL.revokeObjectURL(link.href);
}

async function loadCodes() {
  var res = await fetch("/admin/api/codes", { headers: headers() });
  var data = await res.json();
  var rowsEl = document.getElementById("codeRows");
  var usesEl = document.getElementById("codeUses");
  rowsEl.innerHTML = "";
  usesEl.innerHTML = "";
  if (!res.ok) { msg.textContent = "Nie udało się pobrać kodów (klucz?)."; return; }
  if (!data.codes.length) {
    rowsEl.innerHTML = "<tr><td colspan='6' class='muted'>Brak kodów — dodaj pierwszy powyżej.</td></tr>";
  }
  data.codes.forEach(function (item) {
    var tr = document.createElement("tr");
    tr.innerHTML =
      "<td><b>" + escapeHtml(item.code) + "</b>" +
        (Number(item.active) ? "" : " <span class='muted'>(wyłączony)</span>") + "</td>" +
      "<td>" + escapeHtml(item.note || "—") + "</td>" +
      "<td>" + Number(item.uses || 0) + "</td>" +
      "<td>+" + Number(item.discount || 0) + "% / " + Number(item.minutes || 0) + " min</td>" +
      "<td>" + stamp(item.created) + "</td>";
    var cell = document.createElement("td");
    var toggle = document.createElement("button");
    toggle.textContent = Number(item.active) ? "Wyłącz" : "Włącz";
    toggle.onclick = function () { toggleCode(item.code, !Number(item.active)); };
    var del = document.createElement("button");
    del.textContent = "Usuń";
    del.className = "danger";
    del.onclick = function () { deleteCode(item.code); };
    cell.appendChild(toggle);
    cell.appendChild(del);
    tr.appendChild(cell);
    rowsEl.appendChild(tr);
  });
  if (!data.uses.length) {
    usesEl.innerHTML = "<tr><td colspan='3' class='muted'>Nikt jeszcze nie użył żadnego kodu.</td></tr>";
  }
  data.uses.forEach(function (use) {
    var tr = document.createElement("tr");
    tr.innerHTML =
      "<td><b>" + escapeHtml(use.display) + "</b> <span class='muted'>" + escapeHtml(use.name) + "</span></td>" +
      "<td>" + escapeHtml(use.code) + "</td>" +
      "<td>" + stamp(use.created) + "</td>";
    usesEl.appendChild(tr);
  });
}

async function createCode() {
  var code = document.getElementById("codeValue").value.trim();
  if (code.length < 3) { msg.textContent = "Kod musi mieć co najmniej 3 znaki."; return; }
  var res = await fetch("/admin/api/codes", {
    method: "POST",
    headers: Object.assign({ "content-type": "application/json" }, headers()),
    body: JSON.stringify({
      action: "create",
      code: code,
      note: document.getElementById("codeNote").value,
      discount: Number(document.getElementById("codeBonus").value),
      minutes: Number(document.getElementById("codeMinutes").value),
    }),
  });
  if (!res.ok) { msg.textContent = "Nie udało się dodać kodu."; return; }
  msg.textContent = "";
  document.getElementById("codeValue").value = "";
  document.getElementById("codeNote").value = "";
  loadCodes();
}

async function toggleCode(code, active) {
  var res = await fetch("/admin/api/codes", {
    method: "POST",
    headers: Object.assign({ "content-type": "application/json" }, headers()),
    body: JSON.stringify({ action: "toggle", code: code, active: active }),
  });
  if (!res.ok) { msg.textContent = "Nie udało się zmienić kodu."; return; }
  loadCodes();
}

async function deleteCode(code) {
  if (!confirm("Usunąć kod " + code + " razem z historią jego użyć?")) return;
  var res = await fetch("/admin/api/codes", {
    method: "POST",
    headers: Object.assign({ "content-type": "application/json" }, headers()),
    body: JSON.stringify({ action: "delete", code: code }),
  });
  if (!res.ok) { msg.textContent = "Nie udało się usunąć kodu."; return; }
  loadCodes();
}

function showCodes() {
  sessionStorage.setItem("adminKey", keyInput.value);
  var section = document.getElementById("codes");
  section.hidden = false;
  loadCodes();
  section.scrollIntoView({ behavior: "smooth", block: "start" });
}

async function showReports() {
  var res = await fetch("/admin/api/reports", { headers: headers() });
  var data = await res.json();
  view.hidden = false;
  view.textContent = res.ok ? JSON.stringify(data.reports, null, 2) : "Błąd: " + data.error;
}

document.getElementById("reports").onclick = showReports;
document.getElementById("codesButton").onclick = showCodes;
document.getElementById("codeCreate").onclick = createCode;
document.getElementById("grantSend").onclick = grant;
document.getElementById("load").onclick = load;
document.getElementById("export").onclick = exportAll;
keyInput.addEventListener("keydown", function (event) { if (event.key === "Enter") load(); });
</script>
</body></html>`;

// Funkcje czyste wystawione na potrzeby testów (test_server.js).
export { checkSave, estimateIncome, dayKey, dayBefore, currentEvents, eventCoinMultiplier };

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const path = url.pathname.replace(/\/+$/, "") || "/";
    try {
      await ensureSchema(env);
      if (path === "/" || path === "/index.html") return html(HOME_HTML);
      if (path === "/admin") return html(ADMIN_HTML);
      if (path === "/api/health") return json({ ok: true, version: SERVER_VERSION });
      if (path === "/api/register" && request.method === "POST") return await handleRegister(request, env);
      if (path === "/api/login" && request.method === "POST") return await handleLogin(request, env);
      if (path === "/api/logout" && request.method === "POST") return await handleLogout(request, env);
      if (path === "/api/report" && request.method === "POST") return await handleReport(request, env);
      if (path === "/api/events" && request.method === "GET") return handleEvents();
      if (path === "/api/recover" && request.method === "POST") return await handleRecover(request, env);
      if (path === "/api/recovery" && request.method === "POST") return await handleNewRecovery(request, env);
      if (path === "/api/save" && request.method === "POST") return await handlePush(request, env);
      if (path === "/api/save" && request.method === "GET") return await handlePull(request, env);
      if (path === "/api/leaderboard" && request.method === "GET") return await handleLeaderboard(request, env);
      if (path === "/api/profile" && request.method === "GET") return await handleProfile(request, env);
      if (path === "/api/daily" && request.method === "POST") return await handleDaily(request, env);
      if (path === "/api/snapshots" && request.method === "GET") return await handleSnapshots(request, env);
      if (path === "/api/snapshots" && request.method === "POST") return await handleSnapshots(request, env);
      if (path === "/api/code" && request.method === "POST") return await handleRedeemCode(request, env);
      if (path.startsWith("/admin/api/")) return await handleAdmin(request, env, path.slice("/admin/api/".length));
      if (env.ASSETS) return await env.ASSETS.fetch(request);
      return json({ error: "not_found" }, 404);
    } catch (error) {
      const reason = String((error && error.message) || "");
      if (reason === "too_large") return json({ error: "too_large" }, 413);
      if (reason === "bad_json") return json({ error: "bad_json" }, 400);
      return json({ error: "server_error" }, 500);
    }
  },
};
