# Solar pilot — AI evaluacija

Procena je završena 2026-09-08 nad postojećim pilotom od tri zadatka. **Relevantni
izvorni fajlovi poboljšavaju upotrebljivost odgovora u ovom uzorku, ali veći SMC paket
nije dao najbolji odgovor na dva backend zadatka koja možemo direktno porediti.**
Frontend odgovor sa SMC kontekstom sadrži grešku u predloženom redosledu RxJS operatora.

Ovo su obrazložene AI ocene, ne ljudske ocene i ne nezavisna slepa evaluacija.
Prethodni zbirni rezultati već su bili poznati evaluatoru. Nije bilo novih poziva
lokalnog modela, izmena Solar izvornog koda niti popunjavanja ljudskih scoring sheet-ova.

## Rezultati

Svaki kriterijum nosi 0–4 poena: tačnost, pokrivenost zadatka, oslonac u kodu,
izvodljivost i prepoznavanje rizika. Zbir /20 je opisna ocena bez praga prihvatanja.

| Zadatak | A: samo prompt | B: AGENTS.md | C: odabrani fajlovi | D: SMC kontekst |
| --- | ---: | ---: | ---: | ---: |
| Dostupnost elektrane u vremenskom intervalu | — timeout | 0/20 | 18/20 | 17/20 |
| Nasleđivanje alarmnih pragova | 9/20 | 0/20 | 18/20 | 15/20 |
| Povratna informacija posle neuspelog upisa | 9/20 | 0/20 | — timeout | 11/20 |

C izbor je pripremio asistent; nije nezavisan ljudski izbor. Sva sačuvana ponavljanja
istog odgovora su identična: 24 pokušaja daju 20 odgovora, odnosno **10 različitih
odgovora za ocenjivanje**, i četiri timeout-a. Ocena identičnog odgovora prikazana je
jednom, a JSON čuva oba run ID-a. Timeout ostaje neocenjen; nije nula kvaliteta.
Tri B odgovora jesu sačuvana, ali sadrže samo zahteve za alate koje runner ne izvršava.
Zato dobijaju nulu za isporučen odgovor, uprkos HTTP uspehu.

| Zadatak / baseline | Tačnost | Pokrivenost | Dokazi | Izvodljivost | Rizici | Pouzdanost procene |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Dostupnost / C | 3 | 4 | 4 | 3 | 4 | visoka |
| Dostupnost / D | 4 | 3 | 3 | 3 | 4 | visoka |
| Nasleđivanje / A | 1 | 2 | 1 | 2 | 3 | visoka |
| Nasleđivanje / C | 4 | 4 | 3 | 3 | 4 | visoka |
| Nasleđivanje / D | 4 | 3 | 3 | 2 | 3 | srednja |
| Neuspeo upis / A | 2 | 3 | 1 | 1 | 2 | srednja |
| Neuspeo upis / D | 2 | 3 | 2 | 2 | 2 | visoka |
| Svaki zadatak / B | 0 | 0 | 0 | 0 | 0 | visoka |

Na zajedničkim backend zadacima C ima 18 naspram D-ovih 17, odnosno 18 naspram 15.
To su subjektivne razlike jednog evaluatora na dva zadatka, ne statistički dokaz.
Ne računamo ukupnog pobednika prosekom različitih skupova dostupnih odgovora.

## Najvažniji nalazi i korigovani planovi

### 1. Dostupnost: testirati postojeću logiku, ne dodavati već postojeće zaštite

C pravilno povezuje `DashboardService.windowAvailability` sa
`PlantCurrentViewRepository.getPlantAvailability`. D dobro objašnjava SQL, ali ostavlja
proveru stvarnog pozivaoca za kasnije jer ga kontekst nije sadržao.

C ipak greši u konkretnom primeru datuma: uključivi period od 1. do 5. januara završava
se isključivim 6. januarom, a ne 5. januarom. To potvrđuje `TimeSeriesUtil.exclusiveEnd`.
Njegova sumnja na naivni tip datuma je legitimno označena kao nepoznanica, ali dodatni
pregled šeme pokazuje da je `startup_date` već `TIMESTAMPTZ`.

Korigovani plan:

1. Proširiti postojeće servisne testove za ograničavanje kraja intervala na sadašnji
   trenutak i očuvanje `null` vrednosti kada nema kolektora.
2. Dodati parametrizovane SQL testove za commissioning, duplirane polling intervale,
   neaktivne kolektore, tihe kolektore, više kolektora i tuđi `company_id` na očitavanju.
3. Eksplicitno utvrditi očekivanje za delimičan polling interval i globalno poravnate
   bucket-e. Tek potvrđeno odstupanje opravdava produkcionu promenu formule.

### 2. Nasleđivanje: enabled, broj i poreklo nisu ista odluka

A predlaže da efektivni numerički prag može biti `null` kada je metrika isključena.
Stvarni `ThresholdRuleResolver` uvek vraća broj: uređaj određuje `enabled=false` i
`ruleId`, dok prvi nenulti broj dolazi sa nivoa elektrane. C i D to objašnjavaju tačno.

C dodatno pronalazi stvarni `AlarmThresholdService.getThresholdConfig`/`toDto` put za
prikaz nasleđene vrednosti. D taj deo ostavlja nepotvrđenim i proširuje plan na mnogo
frontend provera. C-ov opcioni predlog novih polja za poreklo vrednosti takođe nije
neophodan za traženu regresionu proveru.

Korigovani plan:

1. Proširiti `ThresholdRuleResolverTest` za isključen device override sa `null` brojem,
   numeričkim plant/company override-ima i nezavisnim enabled/provenance očekivanjima.
2. Testirati brisanje uređajskog pravila, a posebno brisanje plant pravila dok
   uređajsko pravilo ostaje; proveriti fallback sve do različitih code default-a.
3. Servisnim testom proveriti da DTO zadržava raw `threshold=null`, a
   `effectiveThreshold` dobija broj iz pravog plant konteksta. Zadržati backend
   odgovornost za nasleđivanje; ne uvoditi novi frontend resolver.

### 3. Neuspeo upis: plan sa kontekstom i dalje zahteva popravku

D pravilno prepoznaje postojeći reload posle oba ishoda upisa i razliku `null`/`[]`.
Međutim, predlaže proveru zastarelog company ID-a **unutar** `switchMap`. Novi događaj
već tada otkazuje aktivno unutrašnje učitavanje. Kasni rezultat upisa kompanije A može
zato prekinuti učitavanje kompanije B, iako se za A na kraju vrati `EMPTY`.

To je reprodukovano stvarnim RxJS 7.8.1 operatorima u
[`switchmap-probe.cjs`](switchmap-probe.cjs):

| Redosled | Opaženi rezultat |
| --- | --- |
| `switchMap` pa provera kompanije | B učitavanje se otkazuje; B podatak nije isporučen |
| Provera kompanije pa `switchMap` | B podatak se isporučuje |

Ovo je izolovana provera predložene strukture, ne test implementirane izmene Solar aplikacije.
D takođe predlaže brisanje write greške posle uspešnog reload-a i pristupa običnim VM
poljima kao funkcijama. A bolje čuva write grešku, ali koristi izmišljene nazive i
drugačiju arhitekturu; njegov plan ne resetuje `saving` na promeni kompanije, a zastareli
završetak ga po sopstvenim pravilima takođe ne resetuje.

Korigovani plan:

1. Dodati company/operation identitet ishodima upisa i ignorisati zastarele ishode
   pre operatora koji otkazuje učitavanje. Istim pravilom obuhvatiti poruke korisniku.
2. Zadržati reload server stanja za uspeh i neuspeh aktuelne operacije; odvojeno čuvati
   write grešku dok je korisnik ne zatvori ili relevantna nova operacija ne zameni.
3. Proširiti `AlarmsThresholdsVm` i postojeći `[vm]` put kroz shell do presentational
   komponente. Ne pristupati `thresholdsVm.thresholds()`; koristiti stvarni oblik VM-a.
4. Retry čitanja odvojiti od ponovnog slanja mutacije. Posle reconciliation-a proveriti
   željeno stanje; stari toggle intent može preokrenuti novo stanje, a create sa
   nepoznatim ishodom ne treba slepo ponavljati.
5. U postojećem Vitest fajlu pokriti kasni A rezultat tokom B učitavanja, istovremene
   upise, trajanje poruke, oba ishoda reload-a i unavailable naspram empty prikaza.

## Šta ovo menja u prioritetima SMC-a

Prvo poboljšati izbor dokaza tako da uz relevantan simbol uključuje njegovog pozivaoca
i stvarni view/event ugovor. U ovom uzorku nedostaju `DashboardService`,
`AlarmThresholdService` i threshold komponenta/događaji. Proveriti i ukloniti duple
prikaze istog fajla u kontekstu, uz očuvanje pokrivenosti dokaza.

Zatim u **novom, zasebno označenom eksperimentu** proveriti instrukciju koja jasno
opisuje runner bez alata. Postojeći B rezultat se ne menja. Za sledeće generacije
koristiti isti unapred zamrznut timeout za sve baseline-e; dijagnostičke duže odgovore
ne prebacivati u stare timeout ćelije.

Veći eksperiment treba da koristi sveže zadatke i kriterijume zapisane pre generacije.
AI evaluacija je sada upotrebljiva za razvojne odluke; ova tri izložena zadatka nisu
dovoljna za zaključak o opštem kvalitetu ili završetku Phase 5.

## Dokazi i ponavljanje evaluacije

- [`protocol.md`](protocol.md): kriterijumi, prihvatljiva alternativna rešenja i ograničenja.
- [`assessment.json`](assessment.json): svaka pojedinačna ocena, obrazloženje, tačni
  citati odgovora, korekcije i 17 referenci na provereni kod sa hash vrednostima.
- [`results.json`](results.json): validirani zbirni rezultat i svi originalni run ID-evi.
- Lokalni `.smc/experiments/solar-ai-evaluation-20260908/packet.json` sadrži tačne
  odgovore bez baseline oznaka; `lineage.json` čuva odvojenu mapu porekla.

Novi skript ne ocenjuje samostalno i ne poziva model: priprema dokument za evaluatora,
a zatim proverava unete ocene. Odbija promenjene izvore/protokol, nedostajuće ili duple
ocene, izmišljene citate, nevažeće brojeve i kvalitet dodeljen nedostajućem odgovoru.
Postojeći izlazi se ne prepisuju.

```powershell
uv run python scripts/evaluate_pilot_answers.py prepare `
  .smc/experiments/solar-technical-pilot-20260907-v2 `
  docs/benchmarks/solar-ai-evaluation/protocol.md .smc/experiments/NEW-AI-REVIEW
# Evaluator fills assessment-template.json with explicit AI provenance and evidence.
uv run python scripts/evaluate_pilot_answers.py report `
  .smc/experiments/solar-technical-pilot-20260907-v2 `
  docs/benchmarks/solar-ai-evaluation/protocol.md `
  docs/benchmarks/solar-ai-evaluation/assessment.json .smc/experiments/NEW-AI-RESULT.json
node docs/benchmarks/solar-ai-evaluation/switchmap-probe.cjs PATH-TO-INSTALLED-RXJS
```

Sadržaj ciljnog checkout-a proveravan je prema commitu
`6574cd7c7bc06782aca6427982f6bccce65df740`. Testovi/build ciljne Java/Angular aplikacije
nisu pokretani; evaluacija razlikuje statičke nalaze od izvršene RxJS provere.

Završna provera SMC projekta: `uv run --no-sync python scripts/check.py` prolazi
(lint, formatiranje, mypy, oba import ugovora i **1.656 prošlih / 14 preskočenih**
testova). Novi evaluacioni alat ima 19 testova. Preskakanja su zbog nedostupnih
Windows symlink dozvola. Provereni su svi hash-evi 17 izvornih referenci i svih
144 ljudskih rubric polja ostalo je `null`.
