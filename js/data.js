export const SITE_URL = "https://trzepak48.github.io/aurumfall/";
export const API_BASE = "https://klikacz-monet-konta-lp5gcm.freebuff.site";
export const DOWNLOAD_URL = "https://github.com/Trzepak48/aurumfall/releases/latest/download/Aurumfall-Setup.exe";
export const RELEASES_URL = "https://github.com/Trzepak48/aurumfall/releases";
export const RELEASES_API = "https://api.github.com/repos/Trzepak48/aurumfall/releases?per_page=8";
export const DISCORD_URL = "https://discord.gg/j5yNeBjNDJ";
export const TIKTOK_URL = "https://www.tiktok.com/@aurumfall";
export const FALLBACK_VERSION = "3.0.0";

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
    id: "aurum", mult: 160, cost: 3_000_000_000_000_000_000_000_000, rebirths: 22,
    name: { pl: "Aurumfall", en: "Aurumfall" },
    desc: { pl: "Koniec znanej mapy — tu spada samo złoto.", en: "The end of the known map — pure gold falls here." },
  },
  {
    id: "venus", mult: 220, cost: 1.2e28, rebirths: 25,
    name: { pl: "Wenus", en: "Venus" },
    desc: { pl: "Gorące chmury kwasu siarkowego.", en: "Hot clouds of sulfuric acid." },
  },
  {
    id: "jupiter", mult: 300, cost: 5e31, rebirths: 27, featured: true,
    name: { pl: "Jowisz", en: "Jupiter" },
    desc: { pl: "Wielka czerwona plama i huragany.", en: "The Great Red Spot and hurricanes." },
  },
  {
    id: "mercury", mult: 410, cost: 2.5e35, rebirths: 29,
    name: { pl: "Merkury", en: "Mercury" },
    desc: { pl: "Kratery bez powietrza.", en: "Craters with no air." },
  },
  {
    id: "uranus", mult: 560, cost: 1.5e39, rebirths: 31,
    name: { pl: "Uran", en: "Uranus" },
    desc: { pl: "Lodowy olbrzym leżący na boku.", en: "An ice giant lying on its side." },
  },
  {
    id: "neptune", mult: 760, cost: 1e40, rebirths: 33,
    name: { pl: "Neptun", en: "Neptune" },
    desc: { pl: "Najszybsze wiatry w układzie.", en: "The fastest winds in the system." },
  },
  {
    id: "pluto", mult: 1020, cost: 8e40, rebirths: 35,
    name: { pl: "Pluton", en: "Pluto" },
    desc: { pl: "Mały, lodowy i zapomniany.", en: "Small, icy and forgotten." },
  },
  {
    id: "pulsar", mult: 1380, cost: 7e41, rebirths: 37,
    name: { pl: "Pulsar", en: "Pulsar" },
    desc: { pl: "Obracająca się latarnia światła.", en: "A spinning lighthouse of light." },
  },
  {
    id: "supernova", mult: 1860, cost: 8e42, rebirths: 39, featured: true,
    name: { pl: "Supernowa", en: "Supernova" },
    desc: { pl: "Ostatni błysk przed ciszą.", en: "The final flash before silence." },
  },
  {
    id: "blackstar", mult: 2500, cost: 1e44, rebirths: 41,
    name: { pl: "Czarna Gwiazda", en: "Black Star" },
    desc: { pl: "Gwiazda, której nie widać.", en: "A star you cannot see." },
  },
  {
    id: "timedim", mult: 3350, cost: 1.5e45, rebirths: 43,
    name: { pl: "Wymiar Czasu", en: "Time Dimension" },
    desc: { pl: "Tu czas płynie do tyłu.", en: "Here time flows backwards." },
  },
  {
    id: "lightdim", mult: 4500, cost: 2.5e46, rebirths: 45,
    name: { pl: "Wymiar Światła", en: "Light Dimension" },
    desc: { pl: "Czysta prędkość światła.", en: "Pure speed of light." },
  },
  {
    id: "darkdim", mult: 6000, cost: 5e47, rebirths: 47,
    name: { pl: "Wymiar Ciemności", en: "Dark Dimension" },
    desc: { pl: "Ciemność, która myśli.", en: "Darkness that thinks." },
  },
  {
    id: "forgotten", mult: 8000, cost: 1.2e49, rebirths: 49,
    name: { pl: "Zapomniany Wymiar", en: "Forgotten Dimension" },
    desc: { pl: "Świat, który ktoś wymazał.", en: "A world somebody erased." },
  },
  {
    id: "infinity", mult: 10800, cost: 3e50, rebirths: 51, featured: true,
    name: { pl: "Nieskończoność", en: "Infinity" },
    desc: { pl: "Krawędź wszystkiego.", en: "The edge of everything." },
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
  { id: "clicks_50k", rarity: "common", name: { pl: "Niezmordowany", en: "Unstoppable" }, desc: { pl: "50 tys. kliknięć", en: "50k clicks" } },
  { id: "clicks_250k", rarity: "rare", name: { pl: "Legenda kliku", en: "Click legend" }, desc: { pl: "250 tys. kliknięć", en: "250k clicks" } },
  { id: "earn_100t", rarity: "rare", name: { pl: "Trylioner", en: "Trillionaire" }, desc: { pl: "Zarób 100 bln monet łącznie", en: "Earn 100T coins in total" } },
  { id: "earn_10q", rarity: "mythic", name: { pl: "Władca liczb", en: "Number lord" }, desc: { pl: "Zarób 10 trilionów monet łącznie", en: "Earn 10Q coins in total" } },
  { id: "run_10b", rarity: "common", name: { pl: "Złota fala", en: "Golden wave" }, desc: { pl: "Zarób 10 mld w jednym życiu", en: "Earn 10B in one life" } },
  { id: "run_10t", rarity: "mythic", name: { pl: "Kometa", en: "Comet" }, desc: { pl: "Zarób 10 bln w jednym życiu", en: "Earn 10T in one life" } },
  { id: "buy_300", rarity: "common", name: { pl: "Konglomerat", en: "Conglomerate" }, desc: { pl: "Kup 300 ulepszeń", en: "Buy 300 upgrades" } },
  { id: "buy_600", rarity: "rare", name: { pl: "Korporacja", en: "Corporation" }, desc: { pl: "Kup 600 ulepszeń", en: "Buy 600 upgrades" } },
  { id: "cps_1t", rarity: "rare", name: { pl: "Silnik kwantowy", en: "Quantum engine" }, desc: { pl: "1 bln monet na sekundę", en: "1T coins per second" } },
  { id: "cps_100t", rarity: "mythic", name: { pl: "Fala grawitacyjna", en: "Gravity wave" }, desc: { pl: "100 bln monet na sekundę", en: "100T coins per second" } },
  { id: "boost_10", rarity: "common", name: { pl: "Szałowiec", en: "Frenzy master" }, desc: { pl: "Użyj szału 10 razy", en: "Use the frenzy 10 times" } },
  { id: "boost_50", rarity: "rare", name: { pl: "Ogień w palcach", en: "Fire in fingers" }, desc: { pl: "Użyj szału 50 razy", en: "Use the frenzy 50 times" } },
  { id: "golden_10", rarity: "common", name: { pl: "Złoty ślad", en: "Golden trail" }, desc: { pl: "Zbierz 10 złotych monet", en: "Collect 10 golden coins" } },
  { id: "golden_100", rarity: "rare", name: { pl: "Łowca komet", en: "Comet hunter" }, desc: { pl: "Zbierz 100 złotych monet", en: "Collect 100 golden coins" } },
  { id: "prestige_10", rarity: "rare", name: { pl: "Dziesięciokrotne życie", en: "Ten lives" }, desc: { pl: "Zdobądź 10 pkt prestiżu łącznie", en: "Reach 10 rebirth points in total" } },
  { id: "prestige_50", rarity: "mythic", name: { pl: "Feniks", en: "Phoenix" }, desc: { pl: "Zdobądź 50 pkt prestiżu łącznie", en: "Reach 50 rebirth points in total" } },
  { id: "rebirth_lives_5", rarity: "common", name: { pl: "Pięć żyć", en: "Five lives" }, desc: { pl: "Wykonaj 5 rebirthów", en: "Complete 5 rebirths" } },
  { id: "rebirth_lives_20", rarity: "mythic", name: { pl: "Stary duszek", en: "Old soul" }, desc: { pl: "Wykonaj 20 rebirthów", en: "Complete 20 rebirths" } },
  { id: "playtime_1h", rarity: "common", name: { pl: "Pierwsza godzina", en: "First hour" }, desc: { pl: "Graaj przez godzinę", en: "Play for an hour" } },
  { id: "playtime_10h", rarity: "mythic", name: { pl: "Dedykacja", en: "Dedication" }, desc: { pl: "Graaj przez 10 godzin", en: "Play for 10 hours" } },
  { id: "streak_3", rarity: "common", name: { pl: "Rutyna", en: "Routine" }, desc: { pl: "3 dni nagrody dziennej z rzędu", en: "3-day daily streak" } },
  { id: "streak_30", rarity: "mythic", name: { pl: "Miesiąc z Aurumfall", en: "A month in Aurumfall" }, desc: { pl: "30 dni nagrody dziennej z rzędu", en: "30-day daily streak" } },
  { id: "gems_100", rarity: "common", name: { pl: "Kolekcjoner gemów", en: "Gem collector" }, desc: { pl: "Miej 100 gemów", en: "Have 100 gems" } },
  { id: "gems_1000", rarity: "mythic", name: { pl: "Skarbiec", en: "Treasure vault" }, desc: { pl: "Miej 1000 gemów", en: "Have 1000 gems" } },
  { id: "levels_100", rarity: "common", name: { pl: "Weteran inwestycji", en: "Investment veteran" }, desc: { pl: "Suma poziomów ulepszeń: 100", en: "Total upgrade levels: 100" } },
  { id: "levels_500", rarity: "mythic", name: { pl: "Deweloper", en: "Developer" }, desc: { pl: "Suma poziomów ulepszeń: 500", en: "Total upgrade levels: 500" } },
  { id: "worlds_10", rarity: "common", name: { pl: "Odkrywca Wenus", en: "Venus explorer" }, desc: { pl: "Kup 12 światów", en: "Buy 12 worlds" } },
  { id: "worlds_15", rarity: "rare", name: { pl: "Gwiezdny podróżnik", en: "Star traveller" }, desc: { pl: "Kup 15 światów", en: "Buy 15 worlds" } },
  { id: "worlds_20", rarity: "rare", name: { pl: "Bywalec wymiarów", en: "Dimension regular" }, desc: { pl: "Kup 20 światów", en: "Buy 20 worlds" } },
  { id: "worlds_25", rarity: "mythic", name: { pl: "Władca nieskończoności", en: "Lord of infinity" }, desc: { pl: "Kup wszystkie światy", en: "Buy every world" } },
  { id: "venus", rarity: "common", name: { pl: "Gorący debiut", en: "Hot debut" }, desc: { pl: "Kup Wenus", en: "Buy Venus" } },
  { id: "neptune", rarity: "common", name: { pl: "Niebieska głębia", en: "Blue deep" }, desc: { pl: "Kup Neptuna", en: "Buy Neptune" } },
  { id: "pulsar", rarity: "common", name: { pl: "Cichy rachunek", en: "Silent reckoning" }, desc: { pl: "Kup Pulsar", en: "Buy the Pulsar" } },
  { id: "blackstar", rarity: "common", name: { pl: "Zimny ogień", en: "Cold fire" }, desc: { pl: "Kup Czarną Gwiazdę", en: "Buy the Black Star" } },
  { id: "timedim", rarity: "common", name: { pl: "Wczoraj jutra", en: "Yesterday of tomorrow" }, desc: { pl: "Kup Wymiar Czasu", en: "Buy the Time Dimension" } },
  { id: "infinity", rarity: "common", name: { pl: "Krawędź wszystkiego", en: "Edge of everything" }, desc: { pl: "Kup Nieskończoność", en: "Buy Infinity" } },
  { id: "quests_25", rarity: "rare", name: { pl: "Archiwista", en: "Archivist" }, desc: { pl: "Ukończ 25 questów", en: "Complete 25 quests" } },
  { id: "quests_all", rarity: "mythic", name: { pl: "Kronikarz", en: "Chronicler" }, desc: { pl: "Ukończ wszystkie questy", en: "Complete every quest" } },
  { id: "ach_40", rarity: "rare", name: { pl: "Wytrwałość", en: "Persistence" }, desc: { pl: "Odblokuj 40 osiągnięć", en: "Unlock 40 achievements" } },
  { id: "ach_60", rarity: "mythic", name: { pl: "Legenda Aurumfall", en: "Aurumfall legend" }, desc: { pl: "Odblokuj 60 osiągnięć", en: "Unlock 60 achievements" } },
  { id: "cosmic_first", rarity: "common", name: { pl: "Pierwszy kontakt", en: "First contact" }, desc: { pl: "Znajdź pierwszą anomalię w Kosmosie", en: "Find the first Cosmos anomaly" } },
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
  { key: "combo", icon: "bolt" },
  { key: "expeditions", icon: "planet" },
  { key: "anomalies", icon: "star" },
];

export const BADGES = ["owner", "creator", "og", "partner", "beta"];
