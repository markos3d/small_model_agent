# Povezani dokazi — offline eksperiment, 2026-09-09

Implementirana je opt-in varijanta `experimental_lexical_linked_context_v1`.
Na tri poznata pilot zadatka obuhvata svih **8/8 minimalno traženih putanja**, prema
ranijih **4/8**, i uklanja duplirane sadržaje. Na širem skupu rezultat je mešovit:
**20/36 → 21/36**, uz pet zadataka sa izgubljenim pogotkom. Zato ovo nije preporuka
da varijanta zameni podrazumevani retrieval, niti dokaz boljeg kvaliteta odgovora.
Nije pozvan model i nisu dodeljivane nove AI ili ljudske ocene odgovora.

## Uzrok i implementacija

Reprodukcija nad neizmenjenim indeksom vratila je stare leksičke putanje, uključujući
dva ponavljanja frontend sadržaja. Dijagnostička komanda
`uv run --no-sync python scripts/probe_context_links.py` pala je na proveri jedinstvenih
putanja; privremeni dijagnostički fajl uklonjen je nakon dodavanja trajnih regresija.

- Kanonski Phase 4 bira artefakte, a više artefakata može predstavljati isti fajl.
  Full-file plan i serializer opravdano čuvaju svaku takvu stavku, pa se sadržaj ponavlja.
- Phase 4 retrieval dobija artefakte bez indeksiranih veza. Leksički pogodak zato ne
  povlači automatski svog pozivaoca, događaje ili komponentu.
- Java parser čuva import podatke, ali povezivanje repozitorijuma nije pravilo opšte
  Java `imports` veze. Novi `java_import_relationships.py` povezuje nedvosmislene
  eksplicitne importe preko postojećih package/symbol metapodataka, uključujući
  vlasnika statičkog člana. Wildcard i dvosmisleni importi ostaju nerazrešeni.
  Veze se ponovo računaju i pri ponovnoj upotrebi parse cache-a.

Nova aplikaciona funkcija `prepare_linked_repository_context` koristi postojeći
Phase 4 leksički generator, rang i hard filter. Grupisanje po putanji čuva sve
simbolske reference, uz samo jednu kopiju izvornog teksta. Ceo fajl se isključuje
ako bilo koji njegov artefakt nije podoban; isto pravilo važi za proširenje grafa.

Početni skup čine prvih deset jedinstvenih leksičkih putanja. Povezani čvor dobija
podršku zbirnom recipročnom vrednošću njihovih rangova. Najpodržaniji pozivalac ili
zavisnost služi kao dodatni početni čvor. Proširenje ide najviše dva koraka preko
`imports`, `injects`, `uses_template` i `uses_style`; direktni template/style
komponente na drugom koraku može zauzeti treći. Red prvenstva čuva originalne
leksičke pogodke i direktne template/style veze. Konačni limit je deset fajlova.
Nema Solar imena, expected-evidence lista ili pravila po task ID-u u retrieval kodu.

Prva probna varijanta koja je širila samo prvi leksički pogodak pogoršala je backend
pokrivenost. Sačuvana je kao lokalni `probe1`, a konačna pravila proverena su pre
merenja svih 24 zadatka. Poznati pilot je korišćen tokom razvoja i nije holdout.

## Granica i poređenje

Ovo je zaseban tok zasnovan na Phase 4 leksičkom retrieval-u; ne menja kanonski
`canonical_context_json` serializer, A–D runner ugovore ili noviji live planner.
Produkcioni indeks na budućoj analizi dobija dodatne Java veze. Za ovo poređenje
postojeći Solar parse cache ponovo je povezan samo u memoriji: **921 → 1.726 veza**.
Solar izvorni kod, indeks, stari request-ovi, trace-ovi i scoring sheet-ovi nisu menjani.

Provereni HEAD: `6574cd7c7bc06782aca6427982f6bccce65df740`; verzionisani fajlovi cilja
su čisti, uz postojeći neverzionisani `.smc/` direktorijum. Svih 12 starih zamrznutih
zahteva provereno je prema SHA-256, a tri ponovo
pripremljena kanonska D zahteva identična su starim bajtovima.

| Zadatak | Jedinstveni fajlovi pre → posle | Duple stavke pre → posle | Tražene putanje pre → posle | Tokeni konteksta pre → posle |
| --- | ---: | ---: | ---: | ---: |
| availability-window-audit | 10 → 10 | 0 → 0 | 1/2 → 2/2 | 51.310 → 30.688 |
| threshold-inheritance-audit | 10 → 10 | 0 → 0 | 2/3 → 3/3 | 30.018 → 12.578 |
| threshold-write-failure-state | 8 → 10 | 2 → 0 | 1/3 → 3/3 | 44.764 → 51.816 |

Važne nove putanje:

- `src/main/java/com/synsoft/service/DashboardService.java`, uz zadržan
  `src/main/java/com/synsoft/repository/dashboard/PlantCurrentViewRepository.java`.
- `src/main/java/com/synsoft/service/AlarmThresholdService.java`, uz zadržane
  `ThresholdMetric.java` i `ThresholdRuleResolver.java`.
- `src/main/webapp/app/entities/alarms/store/alarms.events.ts`,
  `src/main/webapp/app/entities/alarms/alarms.component.ts` i njegov HTML,
  `src/main/webapp/app/entities/alarms/components/alarms-thresholds/alarms-thresholds.component.ts`
  i njegov HTML/SCSS, uz `alarms.store.ts`.

Sve početne i konačne putanje, isključenja i pojedinačni budžeti nalaze se u
[pilot-comparison.json](pilot-comparison.json). Minimalni required-path pogodak nije
dokaz potpune pokrivenosti: `TimeSeriesUtil.java` i frontend `alarms-page.model.ts`
nisu u konačnim odgovarajućim paketima. Import veza nije dokaz konkretnog poziva metode.

Budžet prozora ostaje 131.072, rezerva izlaza 32.768, a kontekst maksimalno 98.304.
Zadržana je postojeća alokacija za izvorni sadržaj od 36.373 procenjena tokena
(`ceil(UTF-8 bytes / 4)` po jedinstvenom fajlu). Nova potrošnja te alokacije iznosi
26.051 / 8.725 / 33.008. Tačan serijalizovani eksperimentalni kontekst dodatno se
proverava lokalnim zamrznutim Qwen3.5 tokenizerom. To nisu serving Qwen3.8 prompt tokeni
i nije provereno uklapanje serverovog chat template-a. Frontend paket je veći, iako
nema duplikata. Tokeni nisu mera kvaliteta.

Sačuvane obavezne instrukcije, arhitektura, odobreni obrasci i output contract dolaze
iz kanonske pripreme. Nova reprezentacija ne prenosi stare warning odluke o izboru
artefakata kao da važe i za novi izbor; budžetska isključenja su u novom izveštaju.

## Širi skup i ograničenja

[expansion-comparison.json](expansion-comparison.json) beleži svih 24 zadatka,
uključujući tri poznata. Jedinstvene task/path stavke rastu 219 → 240, a duplikati
nestaju 19 → 0. Svako izvršavanje je ponovljeno sa obrnutim redom artefakata i veza;
rezultati su identični. Nijedan paket ne prelazi budžete. Zadate forbidden-path
liste ne daju pogodak; prazne liste proširenog skupa ostaju neprocenjen obuhvat.

Pored tri pilot poboljšanja, dobijen je po jedan pogodak na
`price-import-keyboard-focus` i `threshold-endpoint-scope`. Po jedan pogodak izgubljen
je na `active-alarm-ack-failure`, `energy-price-company-switch`,
`price-import-retry-file`, `price-open-tail-correction` i `report-series-alignment`.
Preostalih 14 zadataka ima isti broj minimalnih pogodaka. Samo među 21 zadatkom van
pilota rezultat je **16/28 → 13/28**; nisu nezavisan holdout niti dokaz generalizacije.

Graf i dalje može favorizovati široko povezanu zavisnost i potisnuti koristan leksički
pogodak. Fiksni limit, nerazrešeni alias/wildcard importi, nedostatak pravog call grafa
i cena velikih full-file dokaza ograničavaju rezultat. Sledeći retrieval rad treba
da proveri očuvanje više nezavisnih relevantnih grupa i izbor manjih odlomaka na
unapred odvojenim zadacima, pre bilo kakvog uključivanja ove varijante kao default-a.

## Prioritet 2: zamrznuta varijanta bez alata

`scripts/compare_linked_context.py` ne šalje mrežne zahteve. Za pilot čuva 21 zahtev:
tri kanonska D radi poređenja, tri linked D, tri linked D sa dodatnom instrukcijom,
i 12 originalnih A–D sa istom instrukcijom. Time se promena retrieval-a može porediti
odvojeno od promene instrukcija. Originalne korisničke poruke i generation parametri
ostaju identični. Nova system poruka neposredno pre user poruke eksplicitno kaže da
nema izvršavanja alata, da treba završiti odgovor iz dostupnog konteksta i označiti
nepoznanice. Kod ne tumači niti izvršava tekstualne `<tool_call>` odgovore.

Lokalni konačni paketi su:

- `.smc/experiments/solar-linked-context-20260909-v1/`
- `.smc/experiments/solar-linked-expansion-20260909-v2/`

Svaki ima zaseban `freeze.json`, predlog novih run ID prefiksa, SHA-256 zahteva,
implementacije, tokenizera, suite/plan dokumenata, snapshota i ponovo povezanog grafa.
Konfiguracija beleži jednak timeout od 360.000 ms za buduće varijante, ali status
ostaje `offline_not_run`. [pilot-freeze.json](pilot-freeze.json) sadrži metadata kopiju.
Ovi eksperimenti ne ulaze u kanonske stare trace-ove, niti ih postojeći kanonski
runner sme proglasiti starim A–D izvršavanjima. Novi live transport i ovlašćenje za
tačan sadržaj/endpoint ostaju van ovog offline kruga.

Za ponavljanje, uz novi izlazni direktorijum:

```powershell
uv run --no-sync python scripts/compare_linked_context.py --project C:/workspace/qwen-worktree --bundle .smc/experiments/solar-technical-pilot-20260907-v2 --tokenizer .smc/tokenizer-audit/provisioned-qwen35.json --output .smc/experiments/solar-linked-context-new-run --reference .smc/experiments/solar-technical-pilot-20260907-v2
```

## Provere

Dodato je 18 testova za Java import lanac, dvosmislenost i cache brisanje, integraciju
parsera i selekcije, frontend component/template/event veze, objedinjene simbolske
reference, nedozvoljene sibling artefakte, cikluse, determinističnost, nepovezan graf,
budžete, greške čitanja i tačne tool-free poruke. Ciljani testovi prolaze.

Kompletna provera: `uv run --no-sync python scripts/check.py` — **1.674 prolaze,
14 preskočeno** zbog Windows symlink dozvola, za 91,35 sekundi. Lint, formatiranje,
mypy i oba import ugovora prolaze.

## Zašto Grep, Glob i Bash nisu izvršeni

Stari B odgovor sadrži tekstualne zahteve za ove alate. Kanonski runner šalje jedan
chat-completion zahtev i nema definicije tih alata, izvršavanje ili povratnu poruku
sa rezultatima. Nedostajala je agent petlja u runner-u; to ne znači da OS nema shell
ili pretragu. Današnji Windows sandbox je odvojeno odbio pokretanje terminala sa
`Access is denied`; autorizovano pokretanje van sandboxa omogućilo je lokalni rad.

Za repository agenta korisno je kasnije izložiti kontrolisanu pretragu/čitanje, a
izvršavanje komandi samo kroz odgovarajuće limite i proverene operacije. To zahteva
poseban protokol, validaciju argumenata, ograničenje putanja, timeout/output budžete
i vraćanje rezultata modelu. Ne rešava se uključivanjem naziva `Grep/Glob/Bash` u prompt
niti izvršavanjem shell teksta koji model vrati. Ova sesija priprema varijantu bez alata.
