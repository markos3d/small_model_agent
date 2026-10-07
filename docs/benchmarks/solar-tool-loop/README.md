# Eksperimentalna petlja sa alatima — 2026-09-09

`experimental_repository_tool_loop_v1` je zaseban runner sa više koraka. Koristi
postojeće `RepositoryTools`, `ToolGovernor`, `build_runtime_tools`, indeksirane
fingerprint-e i HTTP transport interfejs. Kanonski A–D runner-i, njihov jednokratni
protokol, stari zahtevi, trace-ovi, timeout rezultati i ocene ostaju nepromenjeni.
Live planner ostaje zaseban tok; ovo nije promena podrazumevanog retrieval-a.

## Dostupne operacije

| Alat | Argumenti i ponašanje |
| --- | --- |
| `find_files` | `pattern`: obrazac za indeksirane produkcione putanje, do 100 rezultata; case-sensitive `fnmatch`, `*` prelazi `/` |
| `search_code` | `query`: do 200 znakova; postojeća pretraga sadržaja po terminima, šest rangiranih pogodaka sa isečcima |
| `read_file` | `path`, `start_line` od 1, `maximum_lines` od 1 do 200; podrazumevano 90 linija |
| `find_symbol` | `query`: indeksirani simboli/putanje, do 100 stavki |
| `inspect_graph` | `query`: indeksirane veze izabranih simbola/putanja, do 100 veza |
| `run_verification` | Opciono: samo ime operaterski konfigurisane test/build komande u zasebno uključenom SMC workspace-u |

Model dobija šeme generisane iz istih Pydantic modela koje governor koristi za
validaciju. Eksperimentalni repository režim ne uključuje spoljne MCP alate,
knowledge/pattern alate ili shell. Test/build opcija zahteva SMC `pyproject.toml`,
`execution.enabled: true`, neprazan `execution.test_commands` i eksplicitni
`--verification-workspace`. Argumente procesa određuje konfiguracija, nikada model.
Ponovo se koriste `GitPatchWorkspace.verify`, OS lock, ograničen izlaz, timeout i
čišćenje procesnog stabla. To su poverljive lokalne komande, ne OS sandbox; mogu
napraviti build izlaze. Opcija nije uključena u Solar eksperimentu.

## Protokol i ograničenja

Petlja prihvata samo strukturisani `tool_calls` niz sa `type=function`, jedinstvenim
nepraznim ID-evima i JSON objektom argumenata. Dupli JSON ključevi, NaN, nepoznati
alati, pogrešni tipovi i dodatni argumenti odbijaju se. Tekstualni `<tool_call>` i
stari `function_call` protokol nisu izvršivi; dobijaju eksplicitan razlog završetka.
Rezultat ide u poruku `role=tool` sa tačnim `tool_call_id`. Instrukcija runner-a
označava rezultate kao nepouzdane podatke. Tekst rezultata se nikad ne parsira kao
naredni poziv. Prva greška završava petlju uz zadržan dokaz; nema automatskog retry-a.

Zamrznuti limiti: osam modelskih koraka, 20 poziva, osam poziva istog alata, dva
identična poziva, četiri neuspeha u governor-u, 360 sekundi po petlji/fazi, 131.072
UTF-8 bajta rezultata alata, 2.097.152 bajta HTTP odgovora, 1.048.576 bajtova celog
serijalizovanog zahteva i 4.194.304 kumulativnih bajtova zahteva. Zbir prijavljenih
API tokena zaustavlja nastavak na 524.288; pojedinačni izlaz najviše 32.768 tokena.
Kontrola ima iste generacione postavke i vreme, jedan korak i nijedan alat.

Kontekst se proverava pre svakog slanja, uključujući šeme, sve poruke i rezultate.
Ovo je tačno brojanje bajtova, **ne dokaz uklapanja serving chat template-a u tokene**.
API token limit se proverava po završenom odgovoru: jedan zahtev može preći preostali
prag. Ako transport ne vrati validan usage, potrošnja tog pokušaja je nepoznata,
ranija potrošnja ostaje sačuvana, a `usage_complete=false`.

Ukupno vreme se proverava pre i posle sinhronih operacija; preostalo vreme ograničava
HTTP timeout. To nije preemptivno prekidanje Python handler-a: već započeto lokalno
čitanje/komanda završava se ili dostiže sopstveni timeout pre završetka petlje.
HTTP timeout je timeout transporta. Prva verzija nije izolovani izvršni proces sa
tvrdom CPU/memorijskom kvotom.

Putanje moraju pripadati indeksiranom, podobnom fajlu u odobrenom root-u. Sibling
artefakt koji nije podoban isključuje ceo fajl. Odbijaju se traversal, apsolutne i
Windows alternativne putanje, symlink/junction komponente, specijalni fajlovi,
promenjeni fingerprint-i i nova isključenja iz `.gitignore`/`.smcignore`. Ponovo se
proveravaju i izvori iza vraćenih simbola/veza. Zaštita pretpostavlja lokalni
workspace bez neprijateljskog procesa koji istovremeno menja filesystem putanje;
nije zamena za OS izolaciju. Graf je postojeći indeks, ne dokaz konkretnog poziva metode.

## Zamrzavanje i izvršavanje

```powershell
uv run --no-sync python scripts/experimental_tool_loop.py prepare --project C:/workspace/qwen-worktree --controls .smc/experiments/solar-linked-context-20260909-v1 --output .smc/experiments/solar-tool-loop-20260909-v1
```

Priprema je offline. Za sva tri zadatka čuva originalne `linked-no-tools` kontrolne
bajtove i zasebne početne zahteve sa alatima. Zadržava kontekst, korisnički zadatak
i generacione postavke; zamenjuje samo eksplicitnu instrukciju bez alata i dodaje
stvarne definicije. Freeze vezuje konfiguraciju, limite, šeme, zahteve, implementaciju,
reviziju, snapshot i manifest 865 dozvoljenih produkcionih fajlova po SHA-256.
Solar HEAD je potvrđen kao `6574cd7c7bc06782aca6427982f6bccce65df740`.

Izvršavanje ponovo proverava freeze, izvore, šeme i tačno lokalno ovlašćenje pre
mrežnog poziva. Ovlašćenje je eksplicitna lokalna potvrda opsega, ne autentifikovani
identitet operatera. Korisničku poruku „odobravam ti da uradis sve onako kako ti
smatras da je najbolje“ automatska kontrola nije prihvatila kao dovoljno konkretno
odobrenje slanja Solar izvora na navedeni endpoint. Pokretanje je odbijeno pre
kreiranja procesa; **u tom pokušaju nije bilo live zahteva, odgovora ni novog timeout-a**.
Pripremljena lokalna potvrda preimenovana je u `authorization-request.json`.
Zatim je korisnik izričito odobrio konkretan endpoint i sadržaj, potvrdivši da je to
kompanijski Qwen server. [Odobrenje i njegov opseg](live-approval-request.md) su
zabeleženi, a jedan par je uspešno izvršen; detalji su u [live izveštaju](live-results.md).

```powershell
uv run --no-sync python scripts/experimental_tool_loop.py run --frozen .smc/experiments/solar-tool-loop-20260909-v1 --task threshold-inheritance-audit --mode tools --authorization .smc/experiments/solar-tool-loop-20260909-v1/authorization.json --output .smc/experiments/solar-tool-loop-20260909-v1/run-tools-threshold-inheritance
```

`--mode control` koristi originalne kontrolne bajtove bez alata. Svako izvršavanje
zahteva nov izlazni direktorijum. `events.jsonl` se dopisuje i `fsync`-uje pre
zahteva/operacije i posle odgovora/rezultata, pa ostaje trag i pri prekidu procesa.
`run.json` vezuje task, mode, freeze i ovlašćenje; `result.json` sadrži konačan trag,
budžete i razlog završetka. Ne postoji upis u kanonsku benchmark bazu ili scoring.
Preveliki odgovori/rezultati se ne čuvaju u celosti; odbijanje ostaje evidentirano.

## Dokazi i rezultati

Simulirani transport prolazi kompletnu petlju: `search_code({query: "Invoice"})`
→ rezultat `c1` → `read_file({path: "src/Invoice.java", maximum_lines: 1})`
→ rezultat `c2` → konačan odgovor sa citatom `src/Invoice.java:1`.
Pozivi koriste stvarni governor i repository alate, a HTTP transport je lažan.
Imenovana verifikacija je dodatno testirana stvarnim lokalnim Python procesom na
privremenom test repozitorijumu. To nije testiranje SMC/Solar koda stvarnim modelom.

Tačan primer tri koraka je u [simulated-loop.json](simulated-loop.json).
Posebna [offline proba na stvarnim Solar izvorima](offline-solar-smoke.json)
završila je **šest koraka i pet poziva za 4,81 s**: `find_files` je vratio jednu
putanju, `search_code` tri pogotka, `read_file` 30 linija `AlarmThresholdService.java`,
`find_symbol` dva simbola, a `inspect_graph` 13 veza za `alarms.component`.
Transport i završni tekst ove probe su simulirani; token usage je izričito sintetički.
Stvarni su filesystem, indeks, provere i rezultati alata. Tačne poruke i rezultati
čuvaju se lokalno u `offline-solar-smoke/events.jsonl` i `result.json` unutar novog
eksperimenta; verzionisani sažetak vezuje oba fajla SHA-256 hash-evima.

Ciljani testovi: **136 prolazi, jedan preskočen**. Završna komanda
`uv run --no-sync python scripts/check.py`: **1.749 prolazi, 15 preskočeno** zbog
Windows symlink dozvola, za 114,54 s. Lint, formatiranje, mypy i oba import ugovora
prolaze. Novi symlink/junction testovi sa simuliranim oznakama prolaze i bez tih
dozvola; stvarni novi symlink test je preskočen. Dodato je 76 test-slučajeva, od
kojih 75 prolazi i jedan je preskočen. [Dokaz offline provere](validation.json) vezuje log,
freeze i stare zahteve. Nije bilo commit-a, push-a, PR-a ili izmena Solar koda.

**Naknadno je stvarnim modelom potvrđena kompletna petlja** za
`threshold-inheritance-audit`: pet modelskih koraka, 14 uspešnih poziva alata i
konačan odgovor za 93,66 s. Kontrola bez alata završila je za 75,51 s. Live su
pozvani `find_symbol`, `search_code`, `read_file` i `find_files`; šest poziva
`find_files` vratilo je prazan skup. `inspect_graph` i opciona verifikacija ostaju
provereni samo offline. [Live poređenje](live-comparison.json) vezuje stvarne
tragove, API usage i proveru svih ID-eva. Ostala dva zadatka nisu pokrenuta.

Freeze zadržava originalni status `offline_not_run` kao dokaz trenutka pripreme;
naknadna izvršavanja imaju odvojene artefakte. Nema novih AI ili ljudskih ocena,
niti dokaza da su alati poboljšali kvalitet odgovora. Implementacija se tokom live
nastavka nije menjala; gore navedeni testovi su prethodna kompletna provera iste
zamrznute implementacije, ne novo pokretanje testova. Pet ranije zabeleženih
retrieval regresija ostaje otvoreno.
