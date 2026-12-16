/* Cosmos Academy — Mechanics Reference (poziom gracza).
   Treść pochodzi z cosmic.py. Sekrety: tylko ogólne mechaniki, bez rozwiązań. */

import { getLang } from "./i18n.js";
import { escapeHtml, icon } from "./ui.js";

const L = (pl, en) => ({ pl, en });
const pick = (value) => {
  if (typeof value === "string") return value;
  if (!value || typeof value !== "object") return "";
  return value[getLang()] ?? value.pl ?? value.en ?? "";
};

const UI = {
  back: L("Wróć na stronę główną", "Back to the home page"),
  eyebrow: L("Cosmos Academy", "Cosmos Academy"),
  title: L("Mechanics Reference — Technical Database", "Mechanics Reference — Technical Database"),
  subtitle: L(
    "Kompletny opis mechanik warstwy Kosmos: co robi każdy parametr, jakie ma granice i jak czytać wyniki eksperymentów. Bez gotowych rozwiązań sekretów.",
    "A complete description of the Cosmos layer: what each parameter does, its limits, and how to read experiment results. No ready-made secret solutions.",
  ),
  rule: L("ZASADA: TEACH THE MECHANICS, NOT THE SECRET SOLUTIONS.", "RULE: TEACH THE MECHANICS, NOT THE SECRET SOLUTIONS."),
  source: L(
    "Źródło: kod gry (cosmic.py, cosmic_ui.py). Każdy wpis ma znacznik VERIFIED albo NOT VERIFIED.",
    "Source: the game code (cosmic.py, cosmic_ui.py). Every entry carries a VERIFIED or NOT VERIFIED mark.",
  ),
  verified: L("VERIFIED", "VERIFIED"),
  notVerified: L("NOT VERIFIED", "NOT VERIFIED"),
  example: L("PRZYKŁAD EDUKACYJNY", "EDUCATIONAL EXAMPLE"),
  meaning: L("Co oznacza", "What it means"),
  how: L("Jak działa", "How it works"),
  range: L("Zakres", "Range"),
  limits: L("Ograniczenia", "Limits"),
  effects: L("Wpływ na inne parametry", "Effect on other parameters"),
  consequences: L("Możliwe konsekwencje", "Possible consequences"),
  reading: L("Jak czytać wynik", "How to read the result"),
  mistakes: L("Częste błędy", "Common mistakes"),
  paramsTitle: L("1. Parametry silnika", "1. Engine parameters"),
  paramsSub: L(
    "Wszystkie wartości poniżej pochodzą z kodu. Kolejność: od pojedynczego impulsu do całego układu.",
    "Every value below comes from the code. Order: from a single impulse to the whole configuration.",
  ),
  readingTitle: L("2. Jak czytać eksperyment", "2. How to read an experiment"),
  readingSub: L(
    "Silnik nie ocenia intencji. Zwraca stan układu i komunikat. Ten sam układ zawsze daje ten sam wynik.",
    "The engine does not judge intent. It returns the state of the configuration and a message. The same configuration always gives the same result.",
  ),
  anomaliesTitle: L("3. Anomalie", "3. Anomalies"),
  anomaliesSub: L(
    "Anomalia to czasowe zdarzenie w Obserwatorium. Ma własny czas trwania i własny wpływ na ekonomię.",
    "An anomaly is a timed event in the Observatory. It has its own duration and its own effect on the economy.",
  ),
  secretsTitle: L("4. Sekrety i ukryte światy", "4. Secrets and hidden worlds"),
  secretsSub: L(
    "Ta sekcja mówi, czym są sekrety i z jakimi mechanikami są powiązane. Nie podaje warunków odblokowania.",
    "This section says what the secrets are and which mechanics they relate to. It does not give unlock conditions.",
  ),
  axiomsTitle: L("5. Aksjomaty, fragmenty i artefakty", "5. Axioms, fragments and artifacts"),
  mistakesTitle: L("6. Najczęstsze błędy graczy", "6. The most common player mistakes"),
  examplesTitle: L("7. Przykłady edukacyjne", "7. Educational examples"),
  examplesSub: L(
    "Poniższe przykłady pokazują sposób myślenia, a nie reguły silnika. Nie są warunkami żadnego sekretu.",
    "The examples below show a way of thinking, not engine rules. They are not conditions of any secret.",
  ),
  protectedTitle: L("Co pozostaje ukryte", "What stays hidden"),
  protectedText: L(
    "Mechanics Reference nie podaje dokładnych kombinacji parametrów, gotowych wartości, pełnych sekwencji działań ani wewnętrznych warunków odblokowania. Te dane są dostępne wyłącznie w panelu twórcy gry.",
    "The Mechanics Reference does not give exact parameter combinations, ready values, full action sequences or internal unlock conditions. That data is available only in the game creator's panel.",
  ),
};

const PARAMS = [
  {
    id: "power",
    name: L("Power — suma sił", "Power — total force"),
    status: "verified",
    meaning: L(
      "Jedna liczba opisująca cały układ impulsów: suma sił ze znakiem.",
      "One number that describes the whole impulse configuration: the signed sum of strengths.",
    ),
    how: L(
      "Silnik dodaje siłę każdego impulsu z jego znakiem. Impuls +3 podnosi Power o 3, impuls −3 obniża o 3.",
      "The engine adds each impulse's strength with its sign. A +3 impulse raises Power by 3, a −3 impulse lowers it by 3.",
    ),
    range: L(
      "Od −99 do +99 przy pełnym silniku (11 impulsów × siła 9).",
      "From −99 to +99 with a full engine (11 impulses × strength 9).",
    ),
    limits: L(
      "Power nie jest zapisywane jako osobne pole. Silnik liczy je przy każdym odczycie.",
      "Power is not stored as a separate field. The engine calculates it on every read.",
    ),
    effects: L(
      "Zero jest warunkiem wejścia w stan zerowy, ale samo zero nie wystarcza. Liczy się też rozkład znaków w fazach.",
      "Zero is required for the null state, but zero alone is not enough. The distribution of signs across phases also counts.",
    ),
    consequences: L(
      "Dodatnie Power przechyla układ na plus. Ujemne na minus. Silnik pokazuje, ile brakuje do zera.",
      "Positive Power tilts the configuration to plus. Negative to minus. The engine shows how much is missing to zero.",
    ),
    reading: L(
      "Komunikat „Suma sił to +N. Do zera brakuje −N” oznacza, że brakuje impulsu o przeciwnym znaku i tej samej sile.",
      "The message “Total force is +N. To reach zero add −N” means you need an impulse with the opposite sign and the same strength.",
    ),
    mistakes: L(
      "Gracze dodają impulsy o losowych siłach i tracą rachubę. Zapisuj każdy impuls, zanim go dodasz.",
      "Players add impulses with random strengths and lose count. Write down each impulse before you add it.",
    ),
  },
  {
    id: "phase",
    name: L("Phase — faza", "Phase — phase"),
    status: "verified",
    meaning: L(
      "Miejsce impulsu w cyklu silnika. Faza grupuje impulsy, które mogą się nawzajem znosić.",
      "The place of an impulse in the engine cycle. A phase groups impulses that can cancel each other.",
    ),
    how: L(
      "Każdy impuls ma jedną fazę. Silnik liczy osobno plusy i minusy w każdej fazie.",
      "Each impulse has one phase. The engine counts pluses and minuses separately in each phase.",
    ),
    range: L("0–7. Osiem faz, numerowanych od zera.", "0–7. Eight phases, numbered from zero."),
    limits: L(
      "Faza jest liczbą całkowitą. Wartość spoza zakresu jest przycinana do 0–7 przy wczytaniu zapisu.",
      "A phase is a whole number. A value outside the range is clamped to 0–7 when the save loads.",
    ),
    effects: L(
      "Faza decyduje, czy plus i minus się znoszą. Dwie przeciwne siły w różnych fazach nie tworzą pary.",
      "The phase decides whether a plus and a minus cancel. Two opposite strengths in different phases do not form a pair.",
    ),
    consequences: L(
      "Układ może mieć Power równe zero i nadal nie być w stanie zerowym, jeśli fazy nie są zrównoważone.",
      "A configuration can have Power equal to zero and still not be in the null state if the phases are not balanced.",
    ),
    reading: L(
      "Komunikat „Suma sił to zero, ale fazy się nie równoważą” wskazuje dokładnie ten przypadek.",
      "The message “Force sums to zero, but phases are not balanced” points to exactly this case.",
    ),
    mistakes: L(
      "Gracze rozkładają parę na dwie różne fazy i oczekują zniesienia. Para działa tylko w jednej fazie.",
      "Players split a pair across two different phases and expect cancellation. A pair works only inside one phase.",
    ),
  },
  {
    id: "impulse",
    name: L("Impulse — impuls", "Impulse — impulse"),
    status: "verified",
    meaning: L(
      "Podstawowy element układu. Jeden impuls to cztery wartości: znak, siła, faza i pochodzenie.",
      "The basic element of a configuration. One impulse is four values: sign, strength, phase and origin.",
    ),
    how: L(
      "Impulsy dodajesz w Silniku. Silnik trzyma je na liście i liczy z nich cały stan.",
      "You add impulses in the Engine. The engine keeps them in a list and derives the whole state from them.",
    ),
    range: L("Od 0 do 11 impulsów naraz.", "From 0 to 11 impulses at once."),
    limits: L(
      "Po jedenastym impulsie silnik odpowiada „Silnik jest pełny”. Możesz usunąć ostatni impuls albo wyczyścić całą listę.",
      "After the eleventh impulse the engine answers “The engine is full”. You can remove the last impulse or clear the whole list.",
    ),
    effects: L(
      "Każdy impuls zmienia Power, rozkład faz i wszystkie testy układu.",
      "Every impulse changes Power, the phase distribution and every configuration test.",
    ),
    consequences: L(
      "Usunięcie impulsu natychmiast zmienia stan. Sekrety już odkryte zostają w zapisie.",
      "Removing an impulse changes the state at once. Secrets already discovered stay in the save.",
    ),
    reading: L(
      "Silnik pokazuje numer impulsu i jego wartości, np. „Impuls 3/11: +4 @ faza 2”.",
      "The engine shows the impulse number and its values, for example “Impulse 3/11: +4 @ phase 2”.",
    ),
    mistakes: L(
      "Gracze budują układ bez planu i nie wiedzą, który impuls usunąć. Usuwaj od końca listy.",
      "Players build a configuration without a plan and do not know which impulse to remove. Remove from the end of the list.",
    ),
  },
  {
    id: "strength",
    name: L("Strength — siła", "Strength — strength"),
    status: "verified",
    meaning: L("Wielkość impulsu, czyli ile wnosi do sumy sił.", "The size of an impulse, that is how much it adds to the total force."),
    how: L(
      "Siła jest mnożona przez znak i dodawana do Power. Dwa impulsy o tej samej sile i przeciwnych znakach znoszą się.",
      "Strength is multiplied by the sign and added to Power. Two impulses with the same strength and opposite signs cancel.",
    ),
    range: L("1–9. Dziewięć poziomów siły.", "1–9. Nine strength levels."),
    limits: L(
      "Siła jest liczbą całkowitą. Wartość poza zakresem jest przycinana do 1–9.",
      "Strength is a whole number. A value outside the range is clamped to 1–9.",
    ),
    effects: L(
      "Równa siła jest warunkiem pary. Różne siły w jednej fazie dają przesunięcie, nie zero.",
      "Equal strength is required for a pair. Different strengths in one phase give an offset, not zero.",
    ),
    consequences: L(
      "Para o różnych siłach zostawia resztę, którą trzeba domknąć innym impulsem.",
      "A pair with different strengths leaves a remainder that another impulse must close.",
    ),
    reading: L(
      "Jeśli w fazie zostaje +2, brakuje impulsu −2 w tej samej fazie.",
      "If +2 remains in a phase, an impulse of −2 in the same phase is missing.",
    ),
    mistakes: L(
      "Gracze mylą siłę z fazą i szukają pary w różnych miejscach. Para to ten sam numer fazy.",
      "Players confuse strength with phase and look for a pair in different places. A pair is the same phase number.",
    ),
  },
  {
    id: "sign",
    name: L("Sign — znak", "Sign — sign"),
    status: "verified",
    meaning: L("Kierunek impulsu: plus albo minus.", "The direction of an impulse: plus or minus."),
    how: L(
      "Znak decyduje, czy impuls dodaje, czy odejmuje. Silnik liczy plusy i minusy w każdej fazie osobno.",
      "The sign decides whether an impulse adds or subtracts. The engine counts pluses and minuses in each phase separately.",
    ),
    range: L("Dwie wartości: +1 i −1.", "Two values: +1 and −1."),
    limits: L("Nie ma znaku zerowego. Impuls zawsze coś wnosi.", "There is no zero sign. An impulse always contributes something."),
    effects: L(
      "Zmiana znaku zmienia Power o podwójną siłę impulsu i odwraca jego rolę w parze.",
      "Changing the sign changes Power by twice the impulse strength and reverses its role in a pair.",
    ),
    consequences: L(
      "Jeden zły znak potrafi rozbić cały układ. Silnik pokaże wtedy dodatnią lub ujemną sumę.",
      "One wrong sign can break the whole configuration. The engine then shows a positive or negative total.",
    ),
    reading: L(
      "Komunikat o brakującej sile mówi wprost, jakiego znaku potrzebujesz.",
      "The message about the missing strength says directly which sign you need.",
    ),
    mistakes: L(
      "Gracze dodają dwa plusy i liczą na zniesienie. Znoszą się tylko przeciwne znaki.",
      "Players add two pluses and expect cancellation. Only opposite signs cancel.",
    ),
  },
  {
    id: "origin",
    name: L("Origin — pochodzenie", "Origin — origin"),
    status: "verified",
    meaning: L(
      "Świat, z którego pochodzi impuls, albo brak pochodzenia w czasie.",
      "The world an impulse comes from, or no origin in time.",
    ),
    how: L(
      "Pochodzenie wybierasz z listy światów. Puste pole zapisuje się jako „none”, czyli brak pochodzenia.",
      "You pick the origin from the world list. An empty field is stored as “none”, that is no origin.",
    ),
    range: L(
      "Identyfikator jednego z jedenastu światów albo „none”.",
      "The identifier of one of the eleven worlds, or “none”.",
    ),
    limits: L(
      "Nieznany świat jest zamieniany na „none” przy dodaniu impulsu.",
      "An unknown world is replaced with “none” when the impulse is added.",
    ),
    effects: L(
      "Pochodzenie wpływa na testy, które porównują impulsy między światami. Nie zmienia Power ani fazy.",
      "Origin affects the tests that compare impulses between worlds. It does not change Power or phase.",
    ),
    consequences: L(
      "Dwa identyczne impulsy z różnych światów to inny przypadek niż dwa identyczne impulsy z tego samego świata.",
      "Two identical impulses from different worlds are a different case from two identical impulses from the same world.",
    ),
    reading: L(
      "Silnik pokazuje pochodzenie przy impulsie. „none” znaczy, że impuls nie ma początku w czasie.",
      "The engine shows the origin next to the impulse. “none” means the impulse has no beginning in time.",
    ),
    mistakes: L(
      "Gracze zostawiają puste pochodzenie przez przypadek i tracą kontrolę nad testami.",
      "Players leave the origin empty by accident and lose control over the tests.",
    ),
  },
  {
    id: "stability",
    name: L("Stability — stabilność układu", "Stability — configuration stability"),
    status: "verified",
    meaning: L(
      "Cztery nazwy stanu, które silnik zwraca dla całej konfiguracji.",
      "Four state names that the engine returns for the whole configuration.",
    ),
    how: L(
      "Silnik sprawdza kolejno: brak impulsów, stan zerowy, sumę zero, resztę. Wynik to „pusty”, „null”, „zrównoważony” albo „niestabilny”.",
      "The engine checks in order: no impulses, null state, zero total, the rest. The result is “empty”, “null”, “balanced” or “unstable”.",
    ),
    range: L("Cztery stany: pusty, null, zrównoważony, niestabilny.", "Four states: empty, null, balanced, unstable."),
    limits: L(
      "Stabilność nie jest zapisywana. To wynik obliczenia z aktualnej listy impulsów.",
      "Stability is not stored. It is a result calculated from the current impulse list.",
    ),
    effects: L(
      "Stan „null” jest warunkiem wejścia w dalsze mechaniki. Stan „zrównoważony” to suma zero bez pełnego zrównoważenia faz.",
      "The “null” state is required for the deeper mechanics. The “balanced” state is a zero total without full phase balance.",
    ),
    consequences: L(
      "Układ „zrównoważony” wygląda dobrze, ale nie otwiera tego, co otwiera „null”.",
      "A “balanced” configuration looks good but does not open what “null” opens.",
    ),
    reading: L(
      "Etykieta stanu w Silniku to najszybsza diagnoza. Najpierw doprowadź układ do „null”.",
      "The state label in the Engine is the fastest diagnosis. First bring the configuration to “null”.",
    ),
    mistakes: L(
      "Gracze uznają „zrównoważony” za sukces. To tylko połowa warunku.",
      "Players treat “balanced” as success. It is only half of the condition.",
    ),
  },
  {
    id: "null",
    name: L("Null state — stan zerowy", "Null state — null state"),
    status: "verified",
    meaning: L(
      "Stan, w którym suma sił wynosi zero, a każda użyta faza ma tyle samo plusów i minusów.",
      "A state where the total force is zero and every used phase has the same number of pluses and minuses.",
    ),
    how: L(
      "Silnik wymaga co najmniej dwóch impulsów, sumy zero i równej liczby znaków w każdej użytej fazie.",
      "The engine requires at least two impulses, a zero total and an equal number of signs in every used phase.",
    ),
    range: L("Stan tak albo nie. Nie ma wartości pośrednich.", "A yes or no state. There are no intermediate values."),
    limits: L(
      "Jeden impuls nigdy nie tworzy stanu zerowego, nawet gdy ma siłę zero — a siły zero nie ma.",
      "One impulse never creates the null state, even with zero strength — and there is no zero strength.",
    ),
    effects: L(
      "Stan zerowy odblokowuje dalsze testy: byty, konwergencję i skan głębokiego kosmosu.",
      "The null state unlocks deeper tests: entities, convergence and the deep space scan.",
    ),
    consequences: L(
      "Utrzymanie stanu zerowego liczy się w tle. Silnik zbiera ten czas jako licznik.",
      "Holding the null state is counted in the background. The engine collects that time as a counter.",
    ),
    reading: L(
      "Gdy widzisz „null”, układ jest gotowy. Nie zmieniaj go, jeśli chcesz użyć go w innym miejscu.",
      "When you see “null”, the configuration is ready. Do not change it if you want to use it elsewhere.",
    ),
    mistakes: L(
      "Gracze rozbijają stan zerowy, żeby „sprawdzić coś jeszcze”, i tracą gotowy układ.",
      "Players break the null state to “check one more thing” and lose a ready configuration.",
    ),
  },
  {
    id: "orphan",
    name: L("Orphan events — zdarzenia bez pochodzenia", "Orphan events — events with no origin"),
    status: "verified",
    meaning: L(
      "Impulsy, których pochodzenie to „none”. Nie mają początku w czasie ani w świecie.",
      "Impulses whose origin is “none”. They have no beginning in time or in a world.",
    ),
    how: L(
      "Pochodzenie „none” powstaje, gdy zostawisz puste pole albo wpiszesz nieznany świat.",
      "The “none” origin appears when you leave the field empty or enter an unknown world.",
    ),
    range: L("Od 0 do 11 takich impulsów.", "From 0 to 11 such impulses."),
    limits: L(
      "Pochodzenie „none” nie jest błędem. To pełnoprawna wartość używana przez testy silnika.",
      "The “none” origin is not an error. It is a valid value used by engine tests.",
    ),
    effects: L(
      "Liczba takich impulsów wpływa na testy, które liczą pochodzenia i porównują je między sobą.",
      "The number of such impulses affects the tests that count origins and compare them.",
    ),
    consequences: L(
      "Za dużo impulsów „none” utrudnia testy wymagające różnych pochodzeń.",
      "Too many “none” impulses make tests that need different origins harder.",
    ),
    reading: L(
      "Policz impulsy „none” przed eksperymentem. To najczęstsza przyczyna nieoczekiwanego wyniku.",
      "Count the “none” impulses before an experiment. This is the most common cause of an unexpected result.",
    ),
    mistakes: L(
      "Gracze nie wiedzą, ile mają impulsów „none”, i dziwią się, że test nie przechodzi.",
      "Players do not know how many “none” impulses they have and are surprised the test fails.",
    ),
  },
  {
    id: "anomalies",
    name: L("Anomalies — anomalie", "Anomalies — anomalies"),
    status: "verified",
    meaning: L(
      "Czasowe zdarzenia w Obserwatorium. Każde ma nazwę, czas trwania i wpływ na ekonomię.",
      "Timed events in the Observatory. Each has a name, a duration and an effect on the economy.",
    ),
    how: L(
      "Dyrektor anomalii wybiera zdarzenie deterministycznie, po czasie gry i postępie. Nie ma losowości w warunkach.",
      "The anomaly director picks an event deterministically, by playtime and progress. There is no randomness in the conditions.",
    ),
    range: L(
      "Sześć anomalii. Pięć podstawowych i jedna, która wymaga wszystkich pięciu.",
      "Six anomalies. Five base ones and one that requires all five.",
    ),
    limits: L(
      "Anomalia trwa od 110 do 180 sekund. Po tym czasie cichnie, a następna może pojawić się po przerwie.",
      "An anomaly lasts from 110 to 180 seconds. After that it fades, and the next one can appear after a gap.",
    ),
    effects: L(
      "Każda anomalia zmienia mnożnik dochodu, a część także mnożnik kliknięcia. Odwrócenie grawitacji obniża dochód pasywny.",
      "Each anomaly changes the income multiplier, and some also the click multiplier. Gravity Reversal lowers passive income.",
    ),
    consequences: L(
      "Nierozwiązana anomalia mija bez nagrody. Rozwiązana daje fragmenty, gemy i czasem artefakt.",
      "An unsolved anomaly passes without a reward. A solved one gives fragments, gems and sometimes an artifact.",
    ),
    reading: L(
      "Nazwa anomalii mówi, jaka mechanika jest potrzebna. Opis mówi, co jest nie tak z rzeczywistością.",
      "The anomaly name says which mechanic is needed. The description says what is wrong with reality.",
    ),
    mistakes: L(
      "Gracze czekają na „właściwą” anomalię zamiast rozwiązać tę, która trwa.",
      "Players wait for the “right” anomaly instead of solving the one that is running.",
    ),
  },
  {
    id: "entities",
    name: L("Entities — byty", "Entities — entities"),
    status: "verified",
    meaning: L(
      "Dziewięć istot w Bestiariuszu. Każda ma własny test konfiguracji i własny artefakt.",
      "Nine beings in the Bestiary. Each has its own configuration test and its own artifact.",
    ),
    how: L(
      "Byt pojawia się, gdy spełnisz jego warunek wejścia. Potem sprawdzasz układ w Bestiariuszu.",
      "An entity appears when you meet its entry condition. Then you test the configuration in the Bestiary.",
    ),
    range: L("Dziewięć bytów. Każdy ma trzy fazy odpowiedzi.", "Nine entities. Each has three response phases."),
    limits: L(
      "Byt zapamiętuje do dwunastu ostatnich układów. Powtórzony układ nie daje nowej informacji.",
      "An entity remembers up to twelve recent configurations. A repeated configuration gives no new information.",
    ),
    effects: L(
      "Pokonany byt daje cztery fragmenty, piętnaście gemów i artefakt. Artefakty zwiększają trwały bonus.",
      "A defeated entity gives four fragments, fifteen gems and an artifact. Artifacts increase the permanent bonus.",
    ),
    consequences: L(
      "Byt, którego nie pokonasz, zostaje w Bestiariuszu. Możesz wrócić do niego z innym układem.",
      "An entity you do not defeat stays in the Bestiary. You can return with another configuration.",
    ),
    reading: L(
      "Odpowiedź bytu zmienia się z każdą próbą. Trzecia odpowiedź jest najbliżej rozwiązania.",
      "The entity's response changes with every attempt. The third response is closest to the solution.",
    ),
    mistakes: L(
      "Gracze powtarzają ten sam układ i liczą na inną odpowiedź. Silnik jest deterministyczny.",
      "Players repeat the same configuration and expect a different answer. The engine is deterministic.",
    ),
  },
  {
    id: "secrets",
    name: L("Secrets — sekrety", "Secrets — secrets"),
    status: "verified",
    meaning: L(
      "Trzynaście ukrytych odkryć. Każde ma rzadkość i własny tytuł.",
      "Thirteen hidden discoveries. Each has a rarity and its own title.",
    ),
    how: L(
      "Silnik sprawdza warunki sekretów w tle, co pół sekundy. Odkrycie nie kasuje postępu.",
      "The engine checks secret conditions in the background, every half second. A discovery does not erase progress.",
    ),
    range: L(
      "Rzadkości: zwykłe, niezwykłe, rzadkie, epickie, legendarne, mityczne, zakazane.",
      "Rarities: common, uncommon, rare, epic, legendary, mythic, forbidden.",
    ),
    limits: L(
      "Sekret zostaje w zapisie na zawsze. Nie da się go stracić przez zmianę układu.",
      "A secret stays in the save forever. You cannot lose it by changing the configuration.",
    ),
    effects: L(
      "Sekret z tytułem daje dwa fragmenty, dwanaście gemów i tytuł. Jedenaste Prawo daje dodatkowe fragmenty.",
      "A secret with a title gives two fragments, twelve gems and a title. The 11th Law gives extra fragments.",
    ),
    consequences: L(
      "Sekrety są powiązane z anomaliami, silnikiem, światami i zachowaniem gracza.",
      "Secrets are linked to anomalies, the engine, worlds and player behaviour.",
    ),
    reading: L(
      "Komunikat „Ukryte odkrycie” pojawia się tylko raz. Zanotuj, co robiłeś wcześniej.",
      "The “Hidden discovery” message appears only once. Note what you did before it.",
    ),
    mistakes: L(
      "Gracze szukają sekretów wyłącznie w Silniku. Część zależy od czasu gry, świata i spokoju.",
      "Players look for secrets only in the Engine. Some depend on playtime, the world and stillness.",
    ),
  },
  {
    id: "axioms",
    name: L("Axioms — aksjomaty", "Axioms — axioms"),
    status: "verified",
    meaning: L(
      "Osiem twierdzeń o wszechświecie. Kupujesz je za fragmenty.",
      "Eight statements about the universe. You buy them with fragments.",
    ),
    how: L(
      "Aksjomat ma stałą cenę w fragmentach. Po kupnie zostaje w zapisie i daje trwały bonus.",
      "An axiom has a fixed fragment price. After purchase it stays in the save and gives a permanent bonus.",
    ),
    range: L("Osiem aksjomatów. Ceny rosną od 1 do 13 fragmentów.", "Eight axioms. Prices rise from 1 to 13 fragments."),
    limits: L(
      "Nie da się kupić aksjomatu drugi raz. Silnik odpowiada wtedy, że jest już znany.",
      "You cannot buy an axiom twice. The engine then says it is already known.",
    ),
    effects: L(
      "Każdy aksjomat dodaje 0,4% do trwałego bonusu. Bonus jest ograniczony do 10%.",
      "Each axiom adds 0.4% to the permanent bonus. The bonus is capped at 10%.",
    ),
    consequences: L(
      "Fragmenty wydane na aksjomat nie wracają. Wybierz kolejność świadomie.",
      "Fragments spent on an axiom do not come back. Choose the order with care.",
    ),
    reading: L(
      "Nazwa aksjomatu wskazuje mechanikę, której dotyczy. To wskazówka, nie rozwiązanie.",
      "The axiom name points to the mechanic it concerns. It is a hint, not a solution.",
    ),
    mistakes: L(
      "Gracze kupują aksjomaty bez planu i brakuje im fragmentów na kolejny.",
      "Players buy axioms without a plan and then lack fragments for the next one.",
    ),
  },
  {
    id: "fragments",
    name: L("Fragments — fragmenty", "Fragments — fragments"),
    status: "verified",
    meaning: L("Waluta warstwy Kosmos. Płacisz nią za aksjomaty.", "The currency of the Cosmos layer. You pay for axioms with it."),
    how: L(
      "Fragmenty zdobywasz za rozwiązane anomalie, pokonane byty i odkryte sekrety.",
      "You earn fragments for solved anomalies, defeated entities and discovered secrets.",
    ),
    range: L("Liczba całkowita, nigdy ujemna.", "A whole number, never negative."),
    limits: L("Nie da się zejść poniżej zera. Silnik pilnuje salda.", "You cannot go below zero. The engine guards the balance."),
    effects: L("Fragmenty są jedynym kosztem aksjomatów.", "Fragments are the only cost of axioms."),
    consequences: L(
      "Brak fragmentów blokuje zakup aksjomatu, ale nie blokuje eksperymentów.",
      "A lack of fragments blocks an axiom purchase, but not experiments.",
    ),
    reading: L(
      "Komunikat „Potrzeba N fragmentów” podaje dokładny brak.",
      "The message “Need N fragments” gives the exact shortage.",
    ),
    mistakes: L(
      "Gracze wydają wszystko na pierwszy aksjomat i nie mają zapasu.",
      "Players spend everything on the first axiom and keep no reserve.",
    ),
  },
  {
    id: "artifacts",
    name: L("Artifacts — artefakty", "Artifacts — artifacts"),
    status: "verified",
    meaning: L("Jedenaście przedmiotów zdobywanych za anomalie i byty.", "Eleven items earned from anomalies and entities."),
    how: L(
      "Artefakt trafia do Archiwum po rozwiązaniu zdarzenia albo pokonaniu bytu. Nie da się go zgubić.",
      "An artifact enters the Archive after an event is solved or an entity is defeated. It cannot be lost.",
    ),
    range: L("Jedenaście artefaktów.", "Eleven artifacts."),
    limits: L("Każdy artefakt zdobywasz tylko raz.", "You earn each artifact only once."),
    effects: L(
      "Każdy artefakt dodaje 0,6% do trwałego bonusu, do wspólnego limitu 10%.",
      "Each artifact adds 0.6% to the permanent bonus, up to the shared 10% cap.",
    ),
    consequences: L(
      "Artefakty działają stale, także po rebirthcie.",
      "Artifacts work permanently, also after a rebirth.",
    ),
    reading: L(
      "Opis artefaktu mówi, jakiej mechaniki dotyczy. To trop, nie instrukcja.",
      "The artifact description says which mechanic it concerns. It is a clue, not an instruction.",
    ),
    mistakes: L(
      "Gracze szukają artefaktów w sklepie. Zdobywa się je tylko w Kosmosie.",
      "Players look for artifacts in the shop. You earn them only in the Cosmos.",
    ),
  },
  {
    id: "scans",
    name: L("Scans — skany", "Scans — scans"),
    status: "verified",
    meaning: L("Licznik skanów głębokiego kosmosu w Obserwatorium.", "The counter of deep space scans in the Observatory."),
    how: L(
      "Każde naciśnięcie „Skanuj głęboki kosmos” zwiększa licznik o jeden. Skan jest darmowy.",
      "Each press of “Scan deep space” raises the counter by one. The scan is free.",
    ),
    range: L("Liczba całkowita, rośnie bez limitu.", "A whole number, it grows without a limit."),
    limits: L(
      "Skan jest niedostępny w czasie trwania anomalii. Licznik zostaje w zapisie.",
      "The scan is not available while an anomaly runs. The counter stays in the save.",
    ),
    effects: L(
      "Licznik jest zapisywany i sprawdzany razem ze stanem silnika.",
      "The counter is saved and checked together with the engine state.",
    ),
    consequences: L(
      "Skan bez gotowego układu nie daje nic poza komunikatem o ciszy.",
      "A scan without a ready configuration gives nothing but a message about silence.",
    ),
    reading: L(
      "Komunikat „Skan N: cisza” znaczy, że układ nie był gotowy. Cisza to informacja, nie błąd.",
      "The message “Scan N: silence” means the configuration was not ready. Silence is information, not an error.",
    ),
    mistakes: L(
      "Gracze skanują bez przygotowania i uznają, że mechanika nie działa.",
      "Players scan without preparation and decide the mechanic does not work.",
    ),
  },
  {
    id: "age",
    name: L("Age — wiek", "Age — age"),
    status: "not-verified",
    meaning: L(
      "W kodzie gry nie ma parametru „Age”. Nie ma go w zapisie, w silniku ani w interfejsie.",
      "The game code has no “Age” parameter. It is not in the save, the engine or the interface.",
    ),
    how: L(
      "NOT VERIFIED. Nie da się opisać działania, bo nie istnieje w kodzie.",
      "NOT VERIFIED. Its behaviour cannot be described because it does not exist in the code.",
    ),
    range: L("NOT VERIFIED.", "NOT VERIFIED."),
    limits: L("NOT VERIFIED.", "NOT VERIFIED."),
    effects: L(
      "Jedyny bliski mechanizm to czas gry i licznik bezczynności. To inne wartości.",
      "The only close mechanic is playtime and the idle counter. Those are different values.",
    ),
    consequences: L("NOT VERIFIED.", "NOT VERIFIED."),
    reading: L(
      "Jeśli spotkasz „Age” w opisie spoza gry, to nie jest mechanika Aurumfall.",
      "If you see “Age” in a description outside the game, it is not an Aurumfall mechanic.",
    ),
    mistakes: L(
      "Gracze mylą wiek z czasem gry. Czas gry jest widoczny w Statystykach.",
      "Players confuse age with playtime. Playtime is visible in Statistics.",
    ),
  },
  {
    id: "pressure",
    name: L("Pressure — ciśnienie", "Pressure — pressure"),
    status: "not-verified",
    meaning: L(
      "W kodzie gry nie ma parametru „Pressure”. Nie występuje w silniku ani w zapisie.",
      "The game code has no “Pressure” parameter. It does not appear in the engine or the save.",
    ),
    how: L("NOT VERIFIED.", "NOT VERIFIED."),
    range: L("NOT VERIFIED.", "NOT VERIFIED."),
    limits: L("NOT VERIFIED.", "NOT VERIFIED."),
    effects: L(
      "Najbliższe mechanizmy to suma sił i liczba impulsów. Żaden nie nazywa się ciśnieniem.",
      "The closest mechanics are total force and impulse count. Neither is called pressure.",
    ),
    consequences: L("NOT VERIFIED.", "NOT VERIFIED."),
    reading: L("NOT VERIFIED.", "NOT VERIFIED."),
    mistakes: L(
      "Gracze szukają ciśnienia w interfejsie i nie znajdują go, bo go nie ma.",
      "Players look for pressure in the interface and do not find it, because it is not there.",
    ),
  },
  {
    id: "collapse",
    name: L("Collapse — kolaps", "Collapse — collapse"),
    status: "not-verified",
    meaning: L(
      "W kodzie gry nie ma zdarzenia „Collapse”. Anomalia wygasa po czasie, ale nie ma kolapsu układu.",
      "The game code has no “Collapse” event. An anomaly fades after its time, but there is no configuration collapse.",
    ),
    how: L(
      "NOT VERIFIED. Układ impulsów nie ulega zniszczeniu. Możesz go zmieniać bez kary.",
      "NOT VERIFIED. The impulse configuration is not destroyed. You can change it without a penalty.",
    ),
    range: L("NOT VERIFIED.", "NOT VERIFIED."),
    limits: L("NOT VERIFIED.", "NOT VERIFIED."),
    effects: L(
      "Jedyny koniec to wygaśnięcie anomalii po czasie. Nie kasuje postępu.",
      "The only ending is an anomaly fading after its time. It does not erase progress.",
    ),
    consequences: L("NOT VERIFIED.", "NOT VERIFIED."),
    reading: L(
      "Komunikat „Anomalia cichnie” to wygaśnięcie, nie kolaps.",
      "The message “The anomaly fades” is an expiry, not a collapse.",
    ),
    mistakes: L(
      "Gracze boją się, że eksperyment zepsuje zapis. Nie zepsuje.",
      "Players fear an experiment will break the save. It will not.",
    ),
  },
];

const READING = [
  {
    title: L("Kolejność diagnozy", "Order of diagnosis"),
    text: L(
      "1. Policz impulsy. 2. Sprawdź Power. 3. Sprawdź fazy. 4. Sprawdź pochodzenia. 5. Dopiero potem testuj byt albo skanuj.",
      "1. Count the impulses. 2. Check Power. 3. Check the phases. 4. Check the origins. 5. Only then test an entity or scan.",
    ),
  },
  {
    title: L("Komunikaty o sumie", "Messages about the total"),
    text: L(
      "Silnik podaje dokładną brakującą wartość. To najszybsza wskazówka, ale nie mówi, w której fazie jej brakuje.",
      "The engine gives the exact missing value. It is the fastest clue, but it does not say in which phase it is missing.",
    ),
  },
  {
    title: L("Komunikaty o fazach", "Messages about phases"),
    text: L(
      "„Fazy się nie równoważą” znaczy, że w co najmniej jednej użytej fazie liczba plusów różni się od liczby minusów.",
      "“Phases are not balanced” means that in at least one used phase the number of pluses differs from the number of minuses.",
    ),
  },
  {
    title: L("Odpowiedzi bytów", "Entity responses"),
    text: L(
      "Byt odpowiada jednym zdaniem. Zdanie opisuje brakującą właściwość układu, nie gotowe rozwiązanie.",
      "An entity answers with one sentence. The sentence describes the missing property of the configuration, not a ready solution.",
    ),
  },
  {
    title: L("Powtarzalność", "Repeatability"),
    text: L(
      "Ten sam układ zawsze daje ten sam wynik. Jeśli wynik się zmienił, zmienił się układ albo stan gry.",
      "The same configuration always gives the same result. If the result changed, the configuration or the game state changed.",
    ),
  },
  {
    title: L("Cisza jako wynik", "Silence as a result"),
    text: L(
      "Cisza w Obserwatorium nie jest błędem. To informacja, że układ nie spełnił warunku.",
      "Silence in the Observatory is not an error. It means the configuration did not meet the condition.",
    ),
  },
];

const ANOMALIES = [
  {
    name: L("Umierający gwiazdozbiór", "The Dying Constellation"),
    time: "150 s",
    effect: L("Dochód ×1,06. Wymaga co najmniej dwóch światów.", "Income ×1.06. Needs at least two worlds."),
    hint: L(
      "Gwiazdy gasną w kolejności mnożników światów. Kolejność jest stała, nie losowa.",
      "The stars go out in the order of world multipliers. The order is fixed, not random.",
    ),
  },
  {
    name: L("Fałszywa supernowa", "The False Supernova"),
    time: "120 s",
    effect: L("Dochód ×1,08. Wymaga 150 kliknięć albo jednego rebirthu.", "Income ×1.08. Needs 150 clicks or one rebirth."),
    hint: L(
      "Początek kłamie. Jedna z odpowiedzi nie pochodzi z tego czasu.",
      "The origin lies. One of the answers does not come from this time.",
    ),
  },
  {
    name: L("Kosmiczna fala", "The Cosmic Tide"),
    time: "140 s",
    effect: L("Dochód ×1,14, kliknięcie ×1,05. Wymaga trzech światów.", "Income ×1.14, click ×1.05. Needs three worlds."),
    hint: L(
      "Fala przesuwa fazy. Trzy planety muszą wskazać tę samą fazę.",
      "The wave shifts phases. Three planets must point to the same phase.",
    ),
  },
  {
    name: L("Ostatni sygnał", "The Last Signal"),
    time: "140 s",
    effect: L("Dochód ×1,05. Wymaga czterech światów albo dwóch rebirthów.", "Income ×1.05. Needs four worlds or two rebirths."),
    hint: L(
      "Odstępy między transmisjami rosną w stałym rytmie. Ostatnia odpowiedź domyka wzór.",
      "The intervals between transmissions grow at a steady rate. The last answer closes the pattern.",
    ),
  },
  {
    name: L("Odwrócenie grawitacji", "Gravity Reversal"),
    time: "110 s",
    effect: L(
      "Dochód ×0,92, kliknięcie ×1,35. Wymaga świata Osobliwość albo trzech rebirthów.",
      "Income ×0.92, click ×1.35. Needs the Singularity world or three rebirths.",
    ),
    hint: L(
      "Orbity biegną wstecz. Impuls z Osobliwości zamyka zdarzenie.",
      "Orbits run backwards. An impulse from the Singularity closes the event.",
    ),
  },
  {
    name: L("Kosmiczna konwergencja", "The Cosmic Convergence"),
    time: "180 s",
    effect: L(
      "Dochód ×1,25, kliknięcie ×1,50. Wymaga pięciu rozwiązanych anomalii i stanu zerowego.",
      "Income ×1.25, click ×1.50. Needs five solved anomalies and the null state.",
    ),
    hint: L(
      "Wszystkie anomalie mówią naraz. Potrzebne są dwie zrównoważone fazy.",
      "Every anomaly speaks at once. Two balanced phases are needed.",
    ),
  },
];

const SECRETS = [
  {
    name: L("Pierwsze kliknięcie", "The First Click"),
    rarity: L("rzadkie", "rare"),
    link: L(
      "Powiązane z rebirthsem, kliknięciami, światem Ziemia i czasem gry.",
      "Linked to rebirth, clicks, the Earth world and playtime.",
    ),
  },
  {
    name: L("Cichy wszechświat", "The Silent Universe"),
    rarity: L("niezwykłe", "uncommon"),
    link: L("Powiązane z bezczynnością i czasem gry.", "Linked to idling and playtime."),
  },
  {
    name: L("Doskonałe zero", "The Perfect Zero"),
    rarity: L("epickie", "epic"),
    link: L("Powiązane z idealną parą impulsów.", "Linked to a perfect pair of impulses."),
  },
  {
    name: L("Widmowa planeta", "The Ghost Planet"),
    rarity: L("mityczne", "mythic"),
    link: L(
      "Powiązane z Planetą Zero i skanami. Wymaga wcześniejszego odkrycia Planety Zero.",
      "Linked to Planet Zero and scans. Requires Planet Zero to be discovered first.",
    ),
  },
  {
    name: L("Odwrócony wszechświat", "The Reversed Universe"),
    rarity: L("rzadkie", "rare"),
    link: L(
      "Powiązane z Odwróceniem grawitacji, światem Osobliwość i pochodzeniem impulsu.",
      "Linked to Gravity Reversal, the Singularity world and impulse origin.",
    ),
  },
  {
    name: L("Zapomniana gwiazda", "The Forgotten Star"),
    rarity: L("rzadkie", "rare"),
    link: L(
      "Powiązane z długim czasem gry, liczbą zakupów i poziomem ulepszenia.",
      "Linked to long playtime, purchase count and an upgrade level.",
    ),
  },
  {
    name: L("Niewidziana wiadomość", "The Unseen Message"),
    rarity: L("epickie", "epic"),
    link: L(
      "Powiązane z ciągiem znaków ukrytym w interfejsie. Kolejność wynika z mnożników światów.",
      "Linked to a glyph sequence hidden in the interface. The order comes from world multipliers.",
    ),
  },
  {
    name: L("Powtórzony moment", "The Repeated Moment"),
    rarity: L("epickie", "epic"),
    link: L(
      "Powiązane z powtórzonym podpisem postępu po rebirthcie.",
      "Linked to a repeated progress signature after a rebirth.",
    ),
  },
  {
    name: L("Ostatnia moneta", "The Last Coin"),
    rarity: L("epickie", "epic"),
    link: L(
      "Powiązane z zakupem, który zostawia dokładnie zero monet.",
      "Linked to a purchase that leaves exactly zero coins.",
    ),
  },
  {
    name: L("Obcy", "The Stranger"),
    rarity: L("rzadkie", "rare"),
    link: L("Powiązane z obiektem przechodzącym przez tło.", "Linked to an object crossing the background."),
  },
  {
    name: L("Obserwator w oczach", "The Watcher"),
    rarity: L("mityczne", "mythic"),
    link: L("Powiązane z okiem ukrytym w powierzchni świata.", "Linked to an eye hidden in a world's surface."),
  },
  {
    name: L("Zamknięta rzeczywistość", "The Locked Reality"),
    rarity: L("mityczne", "mythic"),
    link: L("Powiązane z zamkiem, który nie ma zamka.", "Linked to a lock that has no keyhole."),
  },
  {
    name: L("Jedenaste prawo", "The 11th Law"),
    rarity: L("zakazane", "forbidden"),
    link: L(
      "Powiązane z kilkoma wcześniejszymi sekretami i dwoma bytami. Wymaga Planety Zero.",
      "Linked to several earlier secrets and two entities. Requires Planet Zero.",
    ),
  },
];

const MISTAKES = [
  L(
    "Traktowanie „zrównoważony” jako pełnego stanu zerowego.",
    "Treating “balanced” as the full null state.",
  ),
  L(
    "Zmiana układu w trakcie testu bytu. Test czyta układ w chwili naciśnięcia.",
    "Changing the configuration during an entity test. The test reads the configuration at the moment you press.",
  ),
  L(
    "Skanowanie bez gotowego układu i uznanie ciszy za błąd.",
    "Scanning without a ready configuration and treating silence as an error.",
  ),
  L(
    "Mylenie siły z fazą. Para to ten sam numer fazy i ta sama siła.",
    "Confusing strength with phase. A pair is the same phase number and the same strength.",
  ),
  L(
    "Puste pochodzenie w impulsach, które miały pochodzić ze świata.",
    "An empty origin on impulses that were meant to come from a world.",
  ),
  L(
    "Czekanie na inną anomalię zamiast rozwiązania trwającej.",
    "Waiting for another anomaly instead of solving the running one.",
  ),
  L(
    "Szukanie parametrów Age, Pressure i Collapse, których nie ma w kodzie.",
    "Looking for Age, Pressure and Collapse parameters that are not in the code.",
  ),
];

const EXAMPLES = [
  {
    title: L("Para impulsów", "A pair of impulses"),
    text: L(
      "Dwa impulsy o tej samej sile, tej samej fazie i przeciwnych znakach dają Power zero i zrównoważoną fazę. To najmniejszy możliwy stan zerowy.",
      "Two impulses with the same strength, the same phase and opposite signs give Power zero and one balanced phase. This is the smallest possible null state.",
    ),
  },
  {
    title: L("Dwie fazy", "Two phases"),
    text: L(
      "Dwie niezależne pary w dwóch różnych fazach dają dwie zrównoważone fazy. To inny stan niż jedna para.",
      "Two independent pairs in two different phases give two balanced phases. This is a different state from one pair.",
    ),
  },
  {
    title: L("Reszta w fazie", "A remainder in a phase"),
    text: L(
      "Jeśli w fazie zostaje +2, dołóż −2 w tej samej fazie. Nie przenoś jej do innej fazy.",
      "If +2 remains in a phase, add −2 in the same phase. Do not move it to another phase.",
    ),
  },
  {
    title: L("Pochodzenie jako zmienna", "Origin as a variable"),
    text: L(
      "Skopiuj impuls i zmień tylko pochodzenie. Zobacz, czy test nadal przechodzi. To pokazuje, które testy patrzą na pochodzenie.",
      "Copy an impulse and change only the origin. See whether the test still passes. This shows which tests look at origin.",
    ),
  },
];

function statusBadge(status) {
  if (status === "not-verified") {
    return `<span class="academy-badge is-warn">${escapeHtml(pick(UI.notVerified))}</span>`;
  }
  return `<span class="academy-badge is-ok">${escapeHtml(pick(UI.verified))}</span>`;
}

function paramCard(item) {
  const rows = [
    [UI.meaning, item.meaning],
    [UI.how, item.how],
    [UI.range, item.range],
    [UI.limits, item.limits],
    [UI.effects, item.effects],
    [UI.consequences, item.consequences],
    [UI.reading, item.reading],
    [UI.mistakes, item.mistakes],
  ];
  return `<article class="academy-card${item.status === "not-verified" ? " is-unverified" : ""}" id="param-${item.id}">
    <header class="academy-card-head">
      <h3>${escapeHtml(pick(item.name))}</h3>
      ${statusBadge(item.status)}
    </header>
    <dl class="academy-facts">
      ${rows
        .map(
          ([label, value]) =>
            `<div><dt>${escapeHtml(pick(label))}</dt><dd>${escapeHtml(pick(value))}</dd></div>`,
        )
        .join("")}
    </dl>
  </article>`;
}

export function renderAcademyPage(container) {
  const params = PARAMS.map(paramCard).join("");
  const reading = READING.map(
    (row) => `<div class="academy-note"><strong>${escapeHtml(pick(row.title))}</strong><p>${escapeHtml(pick(row.text))}</p></div>`,
  ).join("");
  const anomalies = ANOMALIES.map(
    (row) => `<article class="academy-card">
      <header class="academy-card-head"><h3>${escapeHtml(pick(row.name))}</h3><span class="academy-badge">${escapeHtml(row.time)}</span></header>
      <p class="academy-line">${escapeHtml(pick(row.effect))}</p>
      <p class="academy-line is-dim">${escapeHtml(pick(row.hint))}</p>
    </article>`,
  ).join("");
  const secrets = SECRETS.map(
    (row) => `<div class="academy-secret">
      <div><strong>${escapeHtml(pick(row.name))}</strong><span class="academy-rarity">${escapeHtml(pick(row.rarity))}</span></div>
      <p>${escapeHtml(pick(row.link))}</p>
    </div>`,
  ).join("");
  const mistakes = MISTAKES.map((row) => `<li>${escapeHtml(pick(row))}</li>`).join("");
  const examples = EXAMPLES.map(
    (row) => `<article class="academy-card is-example">
      <header class="academy-card-head"><h3>${escapeHtml(pick(row.title))}</h3><span class="academy-badge is-example">${escapeHtml(pick(UI.example))}</span></header>
      <p class="academy-line">${escapeHtml(pick(row.text))}</p>
    </article>`,
  ).join("");

  container.innerHTML = `
    <div class="subpage-inner academy">
      <a class="page-back" href="#home">${icon("chevron-left")}<span>${escapeHtml(pick(UI.back))}</span></a>
      <header class="academy-hero">
        <p class="eyebrow">${escapeHtml(pick(UI.eyebrow))}</p>
        <h1>${escapeHtml(pick(UI.title))}</h1>
        <p class="academy-sub">${escapeHtml(pick(UI.subtitle))}</p>
        <p class="academy-rule">${escapeHtml(pick(UI.rule))}</p>
        <p class="academy-source">${escapeHtml(pick(UI.source))}</p>
      </header>

      <section class="academy-section">
        <header class="academy-section-head">
          <h2>${escapeHtml(pick(UI.paramsTitle))}</h2>
          <p>${escapeHtml(pick(UI.paramsSub))}</p>
        </header>
        <div class="academy-grid">${params}</div>
      </section>

      <section class="academy-section">
        <header class="academy-section-head">
          <h2>${escapeHtml(pick(UI.readingTitle))}</h2>
          <p>${escapeHtml(pick(UI.readingSub))}</p>
        </header>
        <div class="academy-notes">${reading}</div>
      </section>

      <section class="academy-section">
        <header class="academy-section-head">
          <h2>${escapeHtml(pick(UI.anomaliesTitle))}</h2>
          <p>${escapeHtml(pick(UI.anomaliesSub))}</p>
        </header>
        <div class="academy-grid">${anomalies}</div>
      </section>

      <section class="academy-section">
        <header class="academy-section-head">
          <h2>${escapeHtml(pick(UI.secretsTitle))}</h2>
          <p>${escapeHtml(pick(UI.secretsSub))}</p>
        </header>
        <div class="academy-secrets">${secrets}</div>
        <div class="academy-protected">
          <strong>${escapeHtml(pick(UI.protectedTitle))}</strong>
          <p>${escapeHtml(pick(UI.protectedText))}</p>
        </div>
      </section>

      <section class="academy-section">
        <header class="academy-section-head">
          <h2>${escapeHtml(pick(UI.mistakesTitle))}</h2>
        </header>
        <ul class="academy-list">${mistakes}</ul>
      </section>

      <section class="academy-section">
        <header class="academy-section-head">
          <h2>${escapeHtml(pick(UI.examplesTitle))}</h2>
          <p>${escapeHtml(pick(UI.examplesSub))}</p>
        </header>
        <div class="academy-grid">${examples}</div>
      </section>
    </div>`;
}
