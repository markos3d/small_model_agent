# Prompt za nastavak rada na SMC-u

Nastavi razvoj projekta `C:/workspace/small_model_agent`. Želim da autonomno popraviš
konkretne probleme koje je pokazala AI evaluacija lokalnog modela. Uradi implementaciju,
provere i izveštaj; nemoj stati na predlogu plana. Komuniciraj sa mnom na srpskom.

## Početno stanje

Prvo pročitaj `git status`, uputstva repozitorijuma i
`docs/benchmarks/solar-ai-evaluation/README.md`. Zatim pročitaj
`docs/benchmarks/solar-ai-evaluation/protocol.md` i relevantne delove `assessment.json`.
Za arhitektonske ugovore konsultuj `CONTEXT.md` i odgovarajuće dokumente u `docs/adr/`.

Radno stablo sadrži mnogo postojećih izmena i novih fajlova iz prethodnih sesija.
Sačuvaj ih i nastavi od trenutnog stanja; nisu sve izmene tvoje. Poslednja kompletna
provera 2026-09-08: **1.656 testova prolazi, 14 preskočeno** zbog Windows symlink dozvola;
lint, formatiranje, mypy i import pravila prolaze. To je istorijski rezultat, ne zamena
za proveru novih izmena.

Već završeno:

- Skener obrađuje Windows junction linkove, sprečava cikluse, preskače specijalne fajlove
  i ograničava čitanje ako fajl poraste; dodato osam test-slučajeva.
- `scripts/evaluate_pilot_answers.py` priprema paket odgovora bez baseline oznaka i
  validira ručno unete AI procene. Sam ne poziva model niti automatski dodeljuje ocene.
  Ima 19 testova za poreklo, hash-eve, duplikate, ocene, citate i nedostajuće odgovore.
- AI evaluacija sa obrazloženjima i korigovanim planovima nalazi se u
  `docs/benchmarks/solar-ai-evaluation/`. Odvojena je od kanonskih ljudskih ocena.

## Nalazi koji određuju sledeći posao

Postojeći Solar pilot ima tri zadatka × četiri baseline-a × dva ponavljanja: 24 pokušaja,
20 odgovora, 10 različitih odgovora i četiri timeout-a. Ponavljanja istih odgovora su
identična; nisu nezavisni uzorci kvaliteta. Ovo je retrospektivna procena asistenta koji
je već video zbirne rezultate, ne slepi test.

| Zadatak | A: prompt | B: AGENTS.md | C: asistentski izbor fajlova | D: SMC |
| --- | ---: | ---: | ---: | ---: |
| availability-window-audit | timeout | 0/20 | 18/20 | 17/20 |
| threshold-inheritance-audit | 9/20 | 0/20 | 18/20 | 15/20 |
| threshold-write-failure-state | 9/20 | 0/20 | timeout | 11/20 |

D-ovom kontekstu nedostaju važni dokazi: `DashboardService.windowAvailability`,
`AlarmThresholdService` i threshold komponenta/događaji. D ponavlja i sadržaj dva
frontend fajla. Veći broj tokena nije obezbedio potpuniji odgovor.

B odgovori su tekstualni `<tool_call>` zahtevi za `Grep`, `Glob` i `Bash`. Kanonski
benchmark runner šalje jedan chat-completion zahtev; nema izvršavanje alata ni povratnu
poruku sa rezultatima. Ti zahtevi nisu izvršeni. To je nesklad između očekivanja modela
i runner-a, ne dokaz da operativni sistem nema shell ili alat za pretragu.

U D frontend planu potvrđena je i pogrešna preporuka: provera kompanije unutar
`switchMap` već otkazuje aktivni zahtev druge kompanije. Izolovani dokaz je
`docs/benchmarks/solar-ai-evaluation/switchmap-probe.cjs`. Ovo je greška odgovora modela;
Solar aplikacija nije menjana tokom evaluacije.

## Prioritet 1: poboljšati izbor i prikaz povezanih dokaza

1. Reprodukuj nepotpunu pokrivenost i ponovljeni sadržaj iz postojećeg offline konteksta.
   Utvrdi uzrok u izboru kandidata, povezivanju artefakata ili serijalizaciji. Zapiši
   početne putanje, broj jedinstvenih fajlova i potrošnju tokena pre izmene.
2. Implementiraj najmanju opštu ispravku: uz relevantan simbol uključi potrebnog
   pozivaoca ili povezani service/event/view ugovor koristeći postojeće indeksirane
   veze i budžete. Isti izvorni sadržaj prikaži jednom, uz očuvanje korisnih simbolskih
   referenci. Ne hardkodiraj Solar nazive, zadatke ili expected-evidence liste u retrieval.
3. Dodaj regresione testove na postojećim ili malim novim fixture-ima za backend
   pozivni lanac, frontend component/template/event vezu i duplikate sadržaja. Proveri
   da zadržavaš budžete, determinističnost i isključivanje nepodobnih artefakata.
4. Uporedi stari i novi offline rezultat na tri poznata zadatka. Proveri ponašanje i na
   drugim zadacima/fixture-ima; poznati pilot nije holdout.

Polazne tačke za istraživanje, ne unapred izabrana mesta za izmene:

- `src/smc/application/run_repository_context_input_pipeline.py`
- `src/smc/application/select_repository_context_inputs.py`
- `src/smc/application/plan_repository_evidence_representations.py`
- `src/smc/application/serialize_repository_evidence.py`
- `src/smc/application/prepare_smc_context_baseline_input.py`
- `src/smc/bootstrap.py`

**Važna granica:** kanonski D koristi Phase 4 lexical/full-file pipeline. Noviji live
planner u `src/smc/application/plan_repository_task.py` ima drugačiji retrieval.
Jasno navedi koji tok menjaš i kako verzioniraš novi eksperiment. Sačuvaj stare trace-ove,
zamrznute request-ove i ocene; drugačiji input ne prikazuj kao isto staro izvršavanje.

## Prioritet 2: eksplicitno uskladiti eksperimentalni runner i instrukcije

Posle retrieval ispravke pripremi zasebno označenu eksperimentalnu varijantu koja jasno
kaže modelu da nema alate i da treba da završi odgovor iz datog konteksta, uz navedene
nepoznanice. Sačuvaj postojeće kanonske A–D ugovore. Proveri serijalizovane poruke i
pripremi novu zamrznutu konfiguraciju za poređenje.

Prava podrška za alate je odvojena funkcionalnost: zahteva definicije alata, validaciju
argumenata, ograničenja pristupa, izvršavanje i vraćanje rezultata modelu. Ne izvršavaj
proizvoljan shell tekst pronađen u odgovoru kao prečicu za ovu varijantu.

Ovaj krug može da se završi lokalnom implementacijom i offline proverama. Ako pokrećeš
novi live benchmark, prvo utvrdi važeće ovlašćenje za tačan endpoint i sadržaj, zamrzni
nove zahteve i koristi nove run ID-eve i jednak timeout za sve poređene baseline-e.
Rezultate zasebnih dijagnostika ne ubacuj u stare timeout ćelije.

## Podaci i granice rada

Solar izvorni kod koristi samo za čitanje i proveru dokaza:
`C:/workspace/qwen-worktree`, očekivani commit
`6574cd7c7bc06782aca6427982f6bccce65df740`. Proveri reviziju pre poređenja.
Predmet ovog posla je SMC, ne implementacija poslovnih izmena u Solar aplikaciji.

Tačni stari ulazi i odgovori:
`.smc/experiments/solar-technical-pilot-20260907-v2/`.
AI paket i mapa porekla: `.smc/experiments/solar-ai-evaluation-20260908/`.
Za proširenje zadataka konsultuj `docs/benchmarks/solar-expansion/README.md`.
Za postojeći freeze/run proces pročitaj `scripts/benchmark_pilot.py` i
`docs/22-solar-technical-pilot-results.md` pre korišćenja.

Moja preferencija je AI evaluacija prema dokazima iz repozitorijuma, uz izvršive provere
gde su moguće. Nemoj blokirati razvojnu evaluaciju čekanjem mojih ljudskih ocena.
Rezultate označi kao AI procenu; ljudski scoring sheet-ovi i njihovo poreklo ostaju
odvojeni. Ocena meri ispravnost i upotrebljivost, ne sličnost tvom referentnom odgovoru.

## Završetak

Pokreni odgovarajuće ciljane testove, pa `uv run --no-sync python scripts/check.py`.
Prikaži konkretan pre/posle rezultat retrieval-a: uključene putanje, duplikate,
budžet i uticaj na pokrivenost. Ako nije bilo novih modelskih odgovora, poboljšanje
retrieval-a označi kao offline rezultat, bez tvrdnje da je kvalitet odgovora porastao.
Sačuvaj kratak izveštaj i preostala ograničenja. Commit, push i PR nisu deo ovog zahteva.
