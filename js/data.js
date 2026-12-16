export const SITE_URL = "https://trzepak48.github.io/aurumfall/";
export const API_BASE = "https://klikacz-monet-konta-lp5gcm.freebuff.site";
export const DOWNLOAD_URL = "https://github.com/Trzepak48/aurumfall/releases/latest/download/Aurumfall-Setup.exe";
export const RELEASES_URL = "https://github.com/Trzepak48/aurumfall/releases";
export const RELEASES_API = "https://api.github.com/repos/Trzepak48/aurumfall/releases?per_page=8";
export const DISCORD_URL = "https://discord.gg/j5yNeBjNDJ";
export const TIKTOK_URL = "https://www.tiktok.com/@aurumfall";
export const FALLBACK_VERSION = "2.9.10";

export const WORLDS = [
  {
    id: "earth", mult: 1, cost: 0, rebirths: 0,
    name: { pl: "Ziemia", en: "Earth" },
    desc: { pl: "Spokojny start, bez bonusu.", en: "A calm start, no bonus." },
  },
  {
    id: "moon", mult: 2, cost: 20_000, rebirths: 0,
    name: { pl: "Księżyc", en: "Moon" },
    desc: { pl: "Srebrny pył i niższa grawitacja.", en: "Silver dust and lower gravity." },
  },
  {
    id: "mars", mult: 4, cost: 250_000, rebirths: 0,
    name: { pl: "Mars", en: "Mars" },
    desc: { pl: "Rdzawe pustynie i czerwony pył.", en: "Rusty deserts and red dust." },
  },
  {
    id: "saturn", mult: 7, cost: 5_000_000, rebirths: 1, featured: true,
    name: { pl: "Saturn", en: "Saturn" },
    desc: { pl: "Pierścienie z lodu i światła.", en: "Rings of ice and light." },
  },
  {
    id: "galaxy", mult: 12, cost: 350_000_000, rebirths: 3,
    name: { pl: "Galaktyka", en: "Galaxy" },
    desc: { pl: "Monety krążą jak gwiazdy.", en: "Coins orbit like stars." },
  },
  {
    id: "nebula", mult: 20, cost: 9_000_000_000_000, rebirths: 6,
    name: { pl: "Mgławica", en: "Nebula" },
    desc: { pl: "Kolorowe gazy i młode gwiazdy.", en: "Colorful gases and young stars." },
  },
  {
    id: "quasar", mult: 32, cost: 10_000_000_000_000_000, rebirths: 9,
    name: { pl: "Kwazar", en: "Quasar" },
    desc: { pl: "Więcej światła niż w całej galaktyce.", en: "More light than a whole galaxy." },
  },
  {
    id: "void", mult: 50, cost: 50_000_000_000_000_000, rebirths: 12, featured: true,
    name: { pl: "Pustka", en: "Void" },
    desc: { pl: "Kraniec mapy. Tu monety ważą najwięcej.", en: "The edge of the map. Coins weigh the most here." },
  },
  {
    id: "singularity", mult: 75, cost: 2_000_000_000_000_000_000, rebirths: 15,
    name: { pl: "Osobliwość", en: "Singularity" },
    desc: { pl: "Światło nie ma tu dokąd uciec.", en: "Light has nowhere left to run." },
  },
  {
    id: "dream", mult: 110, cost: 8_000_000_000_000_000_000_000, rebirths: 18,
    name: { pl: "Sen", en: "Dream" },
    desc: { pl: "Monety z mgły i wspomnień.", en: "Coins made of mist and memories." },
  },
  {
    id: "aurum", mult: 160, cost: 3_000_000_000_000_000_000_000_000, rebirths: 22, featured: true,
    name: { pl: "Aurumfall", en: "Aurumfall" },
    desc: { pl: "Ostatni świat — tu spada samo złoto.", en: "The last world — pure gold falls here." },
  },
];

export const ACHIEVEMENTS = [
  { id: "first_click", rarity: "common", name: { pl: "Pierwsza moneta", en: "First coin" }, desc: { pl: "Kliknij monetę", en: "Click the coin" } },
  { id: "clicks_100", rarity: "common", name: { pl: "Rozgrzewka", en: "Warm-up" }, desc: { pl: "100 kliknięć", en: "100 clicks" } },
  { id: "clicks_1000", rarity: "uncommon", name: { pl: "Palce ze stali", en: "Steel fingers" }, desc: { pl: "1000 kliknięć", en: "1 000 clicks" } },
  { id: "clicks_10000", rarity: "rare", name: { pl: "Klikomaniak", en: "Click maniac" }, desc: { pl: "10 tys. kliknięć", en: "10k clicks" } },
  { id: "earn_1k", rarity: "common", name: { pl: "Zbieracz", en: "Collector" }, desc: { pl: "Zarób 1 tys. monet", en: "Earn 1k coins" } },
  { id: "earn_100k", rarity: "uncommon", name: { pl: "Bogacz", en: "Rich" }, desc: { pl: "Zarób 100 tys. monet", en: "Earn 100k coins" } },
  { id: "earn_10m", rarity: "rare", name: { pl: "Magnat", en: "Tycoon" }, desc: { pl: "Zarób 10 mln monet", en: "Earn 10M coins" } },
  { id: "earn_1b", rarity: "epic", name: { pl: "Władca monet", en: "Coin lord" }, desc: { pl: "Zarób 1 mld monet", en: "Earn 1B coins" } },
  { id: "earn_1t", rarity: "legendary", name: { pl: "Władca kosmosu", en: "Space lord" }, desc: { pl: "Zarób 1 bln monet", en: "Earn 1T coins" } },
  { id: "buy_10", rarity: "common", name: { pl: "Kupiec", en: "Merchant" }, desc: { pl: "Kup 10 ulepszeń", en: "Buy 10 upgrades" } },
  { id: "buy_50", rarity: "uncommon", name: { pl: "Inwestor", en: "Investor" }, desc: { pl: "Kup 50 ulepszeń", en: "Buy 50 upgrades" } },
  { id: "buy_150", rarity: "rare", name: { pl: "Imperium", en: "Empire" }, desc: { pl: "Kup 150 ulepszeń", en: "Buy 150 upgrades" } },
  { id: "cps_100", rarity: "common", name: { pl: "Automatyzacja", en: "Automation" }, desc: { pl: "100 monet na sekundę", en: "100 coins per second" } },
  { id: "cps_10k", rarity: "uncommon", name: { pl: "Fabrykant", en: "Manufacturer" }, desc: { pl: "10 tys. monet na sekundę", en: "10k coins per second" } },
  { id: "cps_1m", rarity: "rare", name: { pl: "Monetowa maszyna", en: "Money machine" }, desc: { pl: "1 mln monet na sekundę", en: "1M coins per second" } },
  { id: "cps_1b", rarity: "epic", name: { pl: "Reaktor monet", en: "Coin reactor" }, desc: { pl: "1 mld monet na sekundę", en: "1B coins per second" } },
  { id: "boost", rarity: "uncommon", name: { pl: "Szał", en: "Frenzy" }, desc: { pl: "Użyj szału klikania", en: "Use the click frenzy" } },
  { id: "prestige", rarity: "rare", name: { pl: "Odrodzenie", en: "Rebirth" }, desc: { pl: "Wykonaj pierwszy rebirth", en: "Do your first rebirth" } },
  { id: "worlds_3", rarity: "uncommon", name: { pl: "Podróżnik", en: "Traveller" }, desc: { pl: "Kup 3 światy", en: "Buy 3 worlds" } },
  { id: "worlds_6", rarity: "rare", name: { pl: "Dalsze horyzonty", en: "Further horizons" }, desc: { pl: "Kup 6 światów", en: "Buy 6 worlds" } },
  { id: "worlds_5", rarity: "mythic", name: { pl: "Zdobywca światów", en: "World conqueror" }, desc: { pl: "Kup wszystkie światy", en: "Buy every world" } },
  { id: "quests_10", rarity: "rare", name: { pl: "Łowca questów", en: "Quest hunter" }, desc: { pl: "Ukończ 10 questów", en: "Complete 10 quests" } },
];

export const GALLERY = [
  { src: { pl: "assets/img/gameplay-aurum.webp", en: "assets/img/gameplay-aurum-en.webp" }, key: "aurum", alt: { pl: "Świat Aurumfall w grze", en: "Aurumfall world in game" } },
  { src: { pl: "assets/img/gameplay-worlds.webp", en: "assets/img/gameplay-worlds-en.webp" }, key: "worlds", alt: { pl: "Mapa światów w grze", en: "World map in game" } },
  { src: { pl: "assets/img/gameplay-quests.webp", en: "assets/img/gameplay-quests-en.webp" }, key: "quests", alt: { pl: "Questy w grze", en: "Quests in game" } },
  { src: { pl: "assets/img/gameplay-daily.webp", en: "assets/img/gameplay-daily-en.webp" }, key: "daily", alt: { pl: "Nagroda dzienna w grze", en: "Daily reward in game" } },
  { src: { pl: "assets/img/gameplay-stats.webp", en: "assets/img/gameplay-stats-en.webp" }, key: "stats", alt: { pl: "Statystyki gracza w grze", en: "Player stats in game" } },
  { src: { pl: "assets/img/gameplay-cosmetics.webp", en: "assets/img/gameplay-cosmetics-en.webp" }, key: "cosmetics", alt: { pl: "Sklep kosmetyczny w grze", en: "Cosmetics shop in game" } },
];

export const TRAILER = {
  pl: { src: "assets/video/trailer-pl.mp4", poster: "assets/img/trailer-poster-pl.jpg" },
  en: { src: "assets/video/trailer-en.mp4", poster: "assets/img/trailer-poster-en.jpg" },
};

export const MECHANICS = [
  { key: "click", icon: "click" },
  { key: "upgrades", icon: "upgrade" },
  { key: "rebirth", icon: "rebirth" },
  { key: "worlds", icon: "planet" },
  { key: "golden", icon: "star" },
  { key: "quests", icon: "trophy" },
  { key: "daily", icon: "calendar" },
  { key: "cosmetics", icon: "sparkle" },
  { key: "cosmos", icon: "orbit" },
];

export const BADGES = ["owner", "creator", "og", "partner", "beta"];
