# Prompt za nastavak posle live probe alata

Nastavi razvoj projekta `C:/workspace/small_model_agent`. Komuniciraj sa mnom na
srpskom. Uradi analizu, potrebnu implementaciju, testove i izveštaj; nemoj stati na
predlogu plana. Sačuvaj sve postojeće izmene u radnom stablu. Commit, push i PR nisu
deo zahteva.

## Prvo pročitaj

- `git status` i dostupna uputstva repozitorijuma.
- `docs/benchmarks/solar-tool-loop/README.md`, `live-results.md` i
  `live-comparison.json` iz istog direktorijuma.
- `CONTEXT.md` i relevantne ADR dokumente, posebno ADR-0002, ADR-0045 i ADR-0054.
- Za AI procenu pročitaj `docs/benchmarks/solar-ai-evaluation/protocol.md`.
  Za retrieval izmene pročitaj `docs/benchmarks/solar-linked-context/README.md`.

## Trenutno stanje i dokazi

Implementiran je zaseban `experimental_repository_tool_loop_v1` koji šalje stvarne
šeme, prihvata strukturisane `tool_calls`, izvršava ih kroz `ToolGovernor`, vraća
rezultate sa tačnim `tool_call_id` i nastavlja do odgovora ili ograničenja.
Kanonski A–D runner-i i kontrolna varijanta bez alata ostaju odvojeni.

Read-only alati su `find_files`, `search_code`, `read_file`, `find_symbol` i
`inspect_graph`. Opciono imenovano `run_verification` postoji za posebno uključen
SMC workspace; nije uključeno za Solar. Ponovo su upotrebljeni postojeći runtime
interfejsi, indeks, fingerprint provere i izvršni sloj.

**Live podrška za alate već je potvrđena.** Na kompanijskom endpoint-u
`http://192.168.30.64:8080/v1/chat/completions`, sa modelom
`unsloth/Qwen3.8-27B-NVFP4`, izvršen je jedan par za `threshold-inheritance-audit`:

| Varijanta | Koraci | Pozivi alata | Vreme | Zbir API tokena |
| --- | ---: | ---: | ---: | ---: |
| Sa alatima | 5 | 14 | 93,657 s | 117.267 |
| Bez alata | 1 | 0 | 75,515 s | 21.648 |

Obe su završile konačnim odgovorom, bez grešaka ili timeout-a. Svih 14 rezultata
pravilno je prosleđeno modelu. Pozvani su `find_symbol` × 2, `search_code` × 4,
`read_file` × 2 i `find_files` × 6. Svih šest pretraga putanja vratilo je prazan
skup, uglavnom za testove i SQL koji nisu dostupni u produkcionom indeksu.
`inspect_graph` ima pozitivnu offline proveru, ali nije pozvan u live paru.

Tačni dokazi su u `.smc/experiments/solar-tool-loop-20260909-v1/`:

- `freeze.json`, `source-manifest.json`, početni `tools-*.json` i `control-*.json`;
- `run-tools-threshold-inheritance/` i `run-control-threshold-inheritance/`, svaki
  sa `run.json`, `events.jsonl`, `result.json` i `answer.md`;
- `authorization.json` i `authorization-provenance.json`.

Manifest obuhvata 865 podobnih produkcionih fajlova. Početni zahtevi i izvori
provereni su hash-evima. Zamrznuti parovi za `availability-window-audit` i
`threshold-write-failure-state` još nisu izvršeni. Originalni freeze zadržava
`offline_not_run` kao stanje pripreme; stvarne ishode nose odvojeni run artefakti.

Poslednja kompletna provera implementacije: **1.749 testova prolazi, 15 preskočeno**
zbog Windows symlink dozvola; lint, formatiranje, mypy i oba import ugovora prolaze.
To je istorijski rezultat, ne nova provera narednih izmena.

## Glavni cilj: utvrdi vrednost alata i popravi potvrđene slabosti

### 1. Proceni postojeći live par prema izvornim dokazima

Proveri poreklo i hash-eve oba odgovora, zatim ih proceni prema istoj rubrici:
ispravnost, pokrivenost, potkrepljenost dokazima, izvodljivost i svest o rizicima.
Koristi postojeći AI protokol gde odgovara; eventualna prilagođavanja zabeleži pre
dodeljivanja ocena. Obeleži procenu kao retrospektivnu AI evaluaciju, sa poznatim
baseline oznakama i ograničenjem jednog para. Ljudske scoring sheet-ove ostavi odvojene.

Za svaku značajnu razliku proveri relevantan Solar izvor i zabeleži putanju/linije,
zaključak i neizvesnost. Utvrdi da li su dodatni rezultati alata doneli dokaz koji
kontrola nije imala i da li je taj dokaz pravilno upotrebljen u odgovoru. Razdvoji
kvalitet odgovora od transportnog uspeha, broja tokena i dužine teksta.

Završetak ove stavke: sačuvano poređenje oba odgovora, ocene sa obrazloženjem,
konkretne greške ili nedostajući dokazi, i zaključak šta ovaj par podržava, a šta
ostaje neprovereno. Za to nije potreban novi model poziv; AI evaluaciju uradi prema
repozitorijumu bez čekanja ljudskih ocena.

### 2. Implementiraj najmanje opšte poboljšanje koje nalazi opravdavaju

Pregledaj svih 14 poziva i njihov doprinos odgovoru. Posebno proveri zašto model
ponavlja pretrage za nedostupan opseg i da li opis alata/rezultata jasno razlikuje
„nema pogodaka u dozvoljenom indeksu“ od „fajl ne postoji u repozitorijumu“.
Razmotri preciznije informacije o opsegu, ograničenjima i nepotpunosti rezultata,
uz očuvanje postojeće kontrole pristupa.

Izaberi izmenu na osnovu dokaza, dodaj regresiju koja reprodukuje problem i potvrdi
ponašanje posle izmene. Za simulirane pozive navedi da ne dokazuju kako će stvarni
model birati alate. Smanjenje tokena prihvati samo uz očuvanje potrebnih dokaza.
Promenu dostupnog skupa fajlova tretiraj kao zasebnu odluku i novi eksperiment,
a ne kao prečicu za šest praznih rezultata. Izbegni pravila vezana za Solar task ID-eve.

Polazne tačke:

- `src/smc/application/experimental_tool_runner.py`;
- `src/smc/application/repository_tools.py` i `tool_governor.py`;
- `src/smc/adapters/filesystem/guarded_planning_source.py`;
- `src/smc/adapters/runners/experimental_tool_model.py`;
- `src/smc/bootstrap.py` i `scripts/experimental_tool_loop.py`.

Ako nalazi ne opravdavaju promenu ponašanja, sačuvaj proverljivo obrazloženje i
pripremi sledeći eksperiment umesto proizvoljne optimizacije. Poznata ograničenja
ostaju vidljiva: kontekst je ograničen bajtovima, API token prag proverava se posle
odgovora, a ukupno vreme kooperativno oko sinhronih operacija. Za njih pogledaj
detalje u tool-loop README-u; ne predstavljaj ih kao tvrdu OS izolaciju.

### 3. Pripremi sledeće poređenje i završi provere

Za promenjeno ponašanje napravi nov verzionisan freeze sa tačnim porukama, šemama,
konfiguracijom, limitima i hash-evima implementacije. Kontrolu bez alata zadrži za
poređenje. Stare zahteve, trace-ove, timeout rezultate i ocene sačuvaj neizmenjene.
Pripremi konkretan izvršni opseg koji proverava nalaz, uz isti timeout i jasno
navedene razlike između varijanti.

Pokreni ciljane testove izmenjenog ponašanja i kanonskih ugovora, pa:

```text
uv run --no-sync python scripts/check.py
```

Sačuvaj kratak izveštaj: AI poređenje postojećeg para, šta je promenjeno i zašto,
pre/posle dokaz, rezultate provera, novi freeze i preostala ograničenja. Jasno
razdvoji stvarne modelske rezultate od simuliranog transporta i offline merenja.

## Granice i ovlašćenja

Solar `C:/workspace/qwen-worktree` koristi samo za čitanje; očekivani commit je
`6574cd7c7bc06782aca6427982f6bccce65df740`. Proveri reviziju pre poređenja.
Predmet implementacije je SMC. Tekstualni `<tool_call>` i običan shell tekst iz
odgovora nisu izvršivi; zadrži strukturisan protokol i postojeći kontrolni sloj.

Korisnik je potvrdio da navedeni endpoint pripada kompaniji i izričito odobrio
već izvršeni konkretni par. Pre eventualnog novog live poziva pročitaj
`docs/benchmarks/solar-tool-loop/live-approval-request.md` i sačuvano poreklo
odobrenja. Primeni postojeće ovlašćenje gde zaista pokriva tačan endpoint, sadržaj
i opseg; odobrenje jednog završenog para nije automatski neograničen novi benchmark.
Ako novi opseg nije pokriven, završi sav offline rad i pripremi konkretan zahtev
za odobrenje. Implementaciju ne blokiraj čekanjem live testa.

`experimental_lexical_linked_context_v1` i dalje nije podrazumevani retrieval:
pilot ima 8/8 minimalnih putanja bez duplikata, ali širi skup ima pet regresija.
Live uspeh petlje ne rešava te regresije niti dokazuje bolji kvalitet odgovora.
