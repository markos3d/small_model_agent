# SMC — korisnički manual

SMC koristiš iz terminala. Čita izabrani projekat, pronalazi relevantan kod i pravila,
pa priprema kontekst za lokalni Qwen model. Model može da predloži plan ili izmenu.
Prikaz predloga, primena izmene i testiranje su odvojeni koraci.

Za početak ti je dovoljan tok **analyze → plan → review**. `smc plan` koristi tokenizer
model servera; zaseban lokalni benchmark tokenizer potreban je za kanonski D.

## 1. Odakle se pokreće

Primeri su za PowerShell i postojeće direktorijume:

| Direktorijum | Namena |
| --- | --- |
| `C:/workspace/small_model_agent` | SMC aplikacija; ovde pokrećeš `uv run smc ...` |
| `C:/workspace/qwen-worktree` | Projekat koji SMC analizira |
| `C:/workspace/qwen-worktree/.smc` | Konfiguracija, indeks i sačuvane sesije ciljnog projekta |

Otvori terminal i postavi direktorijume:

```powershell
Set-Location C:/workspace/small_model_agent
$targetProject = 'C:/workspace/qwen-worktree'
uv run smc --help
```

Za novu instalaciju potrebni su Python 3.12 ili noviji, `uv` i Git. Zavisnosti ovog
projekta postavljaš komandom `uv sync --extra dev`. SMC ne pokreće vLLM server.

## 2. Priprema projekta

Za novi ciljni projekat pokreni:

```powershell
uv run smc init $targetProject
uv run smc analyze $targetProject
uv run smc doctor $targetProject
```

`init` pravi potrebne direktorijume i baze; postojeći konfiguracioni fajl čuva.
`analyze` skenira kod i osvežava lokalni indeks. `doctor` proverava lokalnu konfiguraciju
i skladište. Uspešan `doctor` nije potvrda da je model server dostupan.

`doctor` posebno prikazuje konfiguraciju LLM-a, embeddings/reranker servisa, MCP veza
i primene izmena. Upozorava kada su servisi podešeni, ali ih `lexical` pretraga ne
koristi, ili kada je primena izmena uključena bez `execution.test_commands`.
Upozorenja sadrže predlog podešavanja i ne menjaju izlazni kod u grešku. Provera
ne poziva mrežu, model ni test komande; `passed` za servis znači validnu konfiguraciju.

Postojeći `qwen-worktree` već je inicijalizovan. Za svakodnevni rad uglavnom je dovoljno
ponovo pokrenuti `analyze` posle promena koda ili prelaska na drugu granu.

Model se podešava u `$targetProject/.smc/config.yaml`. Sledeći blok prikazuje postojeće
endpoint vrednosti; pri izmeni sačuvaj ostale konfiguracione sekcije:

```yaml
benchmark:
  runner:
    base_url: http://192.168.30.62:8080
    served_model_id: unsloth/Qwen3.8-27B-NVFP4
    request_timeout_ms: 180000
```

`base_url` je koren servera, bez `/v1`. Računar mora imati mrežni pristup serveru.
Naziv sekcije je trenutno `benchmark.runner`, a koriste je i `plan` i `execute`.

## 3. Prvi koristan zadatak

```powershell
uv run smc analyze $targetProject
uv run smc plan 'Objasni kako se računa availability elektrane. Proveri POLL_INTERVAL_SECONDS, duplirana očitavanja i period pre puštanja elektrane u rad. Navedi konkretne simbole i predloži regresione testove.' --project $targetProject
```

SMC bira kod i primenljive instrukcije, proverava veličinu konteksta i poziva model.
Dobijaš predlog i, kada je čuvanje sesija uključeno, ID sesije. Komanda ne primenjuje
izmene i ne izvršava predložene testove.

Dobro zadat zahtev sadrži ponašanje koje želiš, oblast projekta i bitne granice. Na primer:

> Predloži prikaz greške pri neuspelom čuvanju alarmnog praga. Sačuvaj ponovno učitavanje
> serverskih podataka i razliku između prazne liste i nedostupnih podataka. Navedi fajlove,
> korake i testove; označi šta iz dostavljenog koda ne možeš da zaključiš.

Pri pregledu proveri da li model opisuje stvarni kod, da li predlaže potrebne izmene i
da li jasno razlikuje činjenice od pretpostavki. Ispravan citat ne dokazuje ispravan zaključak.

## 4. Sačuvaj i ponovo otvori rezultat

Za trajan JSON fajl koristi novo ime:

```powershell
$resultFile = Join-Path $targetProject ('.smc/reports/plan-' + [guid]::NewGuid().ToString('N') + '.json')
uv run smc plan 'Istraži nasleđivanje alarmnih pragova u ThresholdRuleResolver.' --project $targetProject --output $resultFile
uv run smc sessions list --project $targetProject
```

Za ponovno čitanje postavi ID koji je aplikacija vratila:

```powershell
$sessionId = 'OVDE_UNESI_ID_SESIJE'
uv run smc review $sessionId --project $targetProject
uv run smc review $sessionId --project $targetProject --format json
```

`--output` odbija prepisivanje postojećeg fajla. Relativna output putanja računa se od
direktorijuma terminala, pa je u primerima sastavljena puna putanja.

Uspešne planning sesije imaju rok od 24 sata, neuspešne 72 sata. Istekle zapise uklanja
eksplicitna komanda `uv run smc sessions clean --project $targetProject`; nema pozadinskog
brisanja. Izvezeni JSON fajl nije obuhvaćen tim čišćenjem. Patch sesije sa aktivnim
oporavkom imaju dodatnu zaštitu od brisanja.

## 5. Rad bez model servera

```powershell
uv run smc plan 'Istraži ThresholdRuleResolver i nasleđivanje pragova.' --project $targetProject --prepare-only --format json
```

Ovo proverava izbor izvornog koda i priprema poruke bez mrežnih poziva. Ne dobijaš odgovor
modela, a stvarni token budžet još nije proveren. Korisno je da pregledaš šta bi bilo poslato.

## 6. Kontrolisane izmene — eksperimentalno

Za ovaj tok potreban je Git projekat sa commit-om i čistim radnim stablom, uz izuzetak
generisanog `.smc` sadržaja. Sačuvaj postojeći rad pre probe. Počni malom izmenom u
izolovanom radnom checkout-u.

Prvo traži predlog nad tačno navedenim postojećim tracked fajlom. Zameni putanju i zadatak
stvarnim vrednostima; ponovi `--allow-path` za dodatne fajlove:

```powershell
uv run smc execute 'OPIS KONKRETNE MALE IZMENE' --project $targetProject --allow-path src/putanja/do/fajla.ts
```

Zatim postavi dobijeni ID i pregledaj diff:

```powershell
$patchSessionId = 'OVDE_UNESI_PATCH_SESSION_ID'
uv run smc review $patchSessionId --project $targetProject
```

Samo `execute` ne menja izvorne fajlove. Za primenu moraš uključiti `execution.enabled`
u konfiguraciji ciljnog projekta i podesiti stvarne test komande. Podrazumevana vrednost
ostaje `false`.

Test komande se zadaju kao liste izvršnog programa i argumenata, u `execution.test_commands`.
Koristi proverenu komandu za taj projekat. Na Windows-u `.cmd` i `.bat` ulazi nisu podržani;
potreban je odgovarajući izvršni program. Primer konfiguracije i puna pravila su u
[vodiču za kontrolisano izvršavanje](18-controlled-execution.md).

Posle pregleda i namernog uključivanja primene:

```powershell
uv run smc patches apply $patchSessionId --project $targetProject
uv run smc review $patchSessionId --project $targetProject
```

`apply` primenjuje patch i pokreće konfigurisane testove. Bez test komandi rezultat je
`not_run`, što nije potvrda ispravnosti. Test programi rade sa tvojim lokalnim ovlašćenjima.

Izaberi jedan završetak:

```powershell
# Vrati originalne bajtove:
uv run smc patches rollback $patchSessionId --project $targetProject

# Ili zadrži prihvaćenu izmenu i završi sesiju:
uv run smc patches finalize $patchSessionId --project $targetProject
```

`finalize` ukida mogućnost rollback-a kroz tu sesiju. Nijedna od ovih komandi ne pravi
Git commit. Ako je neko naknadno menjao patch fajl, rollback odbija da prepiše taj rad.
Ako vidiš `recovery_required`, sačuvaj sesiju i pregledaj konflikt prema execution vodiču.

Trenutno su podržane izmene 1–8 postojećih malih UTF-8 fajlova. Kreiranje, brisanje,
preimenovanje, binarni fajlovi i autonomni krug popravki nisu deo ovog toka.

## 7. Pravila projekta i odobreni primeri

Planer čita root i primenljive dublje `AGENTS.md` instrukcije, kao i povezane scoped
instrukcije. Za dodatno znanje i obrasce koristi postojeće direktorijume iz konfiguracije:

```powershell
uv run smc knowledge list $targetProject
uv run smc knowledge validate $targetProject
uv run smc patterns list $targetProject
uv run smc patterns validate $targetProject
```

Knowledge i pattern fajlovi imaju propisanu strukturu. Detalji su u
[vodiču za knowledge i patterns](04-knowledge-and-patterns.md).
Za izbor approved pattern-a planer traži podešene task intents i stack verzije.
Embedding i reranker su dodatni servisi; nisu neophodni za prvi pokušaj planiranja.

## 8. Benchmark: kako merimo da li SMC pomaže

Benchmark izvršava isti skup zadataka na četiri načina:

| Baseline | Šta model dobija |
| --- | --- |
| A — `user_prompt_only` | Samo korisnički zadatak |
| B — `agents_md` | Zadatak i root `AGENTS.md` |
| C — `manually_selected_files` | Zadatak i eksplicitno izabrane fajlove; u tehničkom pilotu birao ih je asistent |
| D — `smc_context_packet` | Zadatak i kanonski SMC kontekst |

To je evaluacioni postupak. Ne moraš ga pokretati svaki put kada koristiš `plan`.
Trenutni kanonski D i `smc context` traže zaseban, tačno određen lokalni tokenizer.
`plan` koristi noviji live tok, uključujući drugačiji retrieval; njihovi rezultati nisu
međusobno zamenljivi.

Izvršena su [tri pilot zadatka](benchmarks/solar-pilot/README.md), u dva A–D ponavljanja:
**24 pokušaja, 20 odgovora i 4 timeout-a**. Svih šest B odgovora pokušava da pozove
nedostupne alate; to nije rešen zadatak. Dva dodatna, odvojena pokušaja sa timeout-om
od 360 sekundi uspela su. [Rezultati i ograničenja](22-solar-technical-pilot-results.md)
jasno odvajaju tehnički uspeh, asistentsku analizu i još nepopunjene ljudske ocene.

Zadaci i C fajlovi su asistentski pripremljeni, a prihvatanje kao human-curated benchmark
još nedostaje. Asistent može da vodi tehničko izvršavanje bez čekanja tvoje kuracije.
Pripremljeno je i [24 kandidata za proširenje](benchmarks/solar-expansion/README.md),
sa uspešnih 192 offline provera; ti zadaci još nisu generisani na modelu.

Propisani tokenizer je preuzet i proveren. Za ovu instalaciju
nalazi se u `C:/workspace/small_model_agent/.smc/tokenizer-audit/provisioned-qwen35.json`.
Za novu instalaciju, u postojećem direktorijumu izaberi novo ime fajla i pokreni:

```powershell
uv run python scripts/provision_benchmark_tokenizer.py C:/models/tokenizer.json
```

Komanda preuzima samo tačno određen javni tokenizer, proverava hash i odbija prepisivanje.
Za novi tehnički eksperiment, uz jasno zabeleženo poreklo zadataka i izbora, redosled je:

1. `benchmark preflight` — lokalna provera sva četiri ulaza i njihove ponovljivosti.
2. `benchmark run` za A i `benchmark run-contextual` za B, C i D.
3. `benchmark report-metrics` — tehnički rezultati sačuvanih pokušaja.
4. Izvoz scoring sheet-ova i ljudsko ocenjivanje odgovora.
5. Ponavljanje sa novim run ID-jevima i poređenje rezultata.

Za sačuvane ulaze i kontrolu istih poruka koristi `scripts/benchmark_pilot.py` prema
[vodiču pilota](22-solar-technical-pilot-results.md). Prvo pregledaj poruke i fiksiraj
konfiguraciju. Za sledeći ceo eksperiment postavi `request_timeout_ms: 360000` u sekciji
`benchmark.runner` za sve baseline-e; pilot je pokazao odgovore duže od 180 sekundi. Promena timeout-a
znači novi eksperiment, ne dopunjavanje starih rezultata. Postojeća konfiguracija ostaje 180000.

[Kompletne benchmark komande i ljudsko ocenjivanje](20-benchmark-preflight-and-pilot.md)
nalaze se u posebnom vodiču. `preflight` ne poziva model. Njegov uspeh ne potvrđuje
ispravnost budućeg odgovora niti dostupnost model servera.

## 9. Kada nešto ne uspe

| Simptom | Sledeći korak |
| --- | --- |
| Konfiguracija ili indeks nedostaje | Proveri ciljni direktorijum, pa `init`, `analyze`, `doctor` |
| Izvorni fajl se promenio od skeniranja | Ponovo `analyze`, pa ponovi zadatak |
| Model nije dostupan | Proveri mrežu/VPN i server; za lokalni pregled koristi `--prepare-only` |
| Benchmark timeout posle 180 s | Sačuvaj neuspeh; novi eksperiment sa istim porukama i unapred fiksiranim dužim timeout-om može razlikovati spor odgovor od trajnog kvara |
| Odgovor sadrži `<tool_call>` | Kanonski benchmark nema alate; tekst nije izvršen i takav odgovor treba označiti pri pregledu |
| `tokenizer_required` u benchmarku | Potreban je propisani tokenizer za D; običan `plan` ga ne zahteva |
| Tokenizer digest ne odgovara | Proveri poreklo artefakta; drugi tokenizer zahteva verzionisanu migraciju |
| `context_budget_exceeded` | Uporedi prikazane token brojeve; smanji kontekst ili pre eksperimenta uskladi plan sa kapacitetom servera i rezervom za odgovor |
| `repository_revision_mismatch` | Suite i checkout moraju odgovarati istom commit-u; ne menjaj reviziju naslepo |
| `repository_not_clean` | Pregledaj `git status` i sačuvaj postojeće izmene pre benchmarka/patch probe |
| Output fajl već postoji | Izaberi novo ime za `--output` |
| `generation_budget_exhausted` ili `finish_reason=length` | Odgovor je nepotpun; smanji obim zadatka ili eksplicitno promeni output budžet/thinking režim |
| Odgovor nema valjanu šemu/citate | Pregledaj JSON; po potrebi koristi `--repair-attempts 1`, koji dozvoljava jedan dodatni pokušaj |
| `recovery_required` | Ne briši sesiju; pregledaj diff i recovery pravila pre rollback-a |

Za tačne opcije koristi `uv run smc NAZIV_KOMANDE --help`. U PowerShell-u izlazni status
poslednje komande vidiš preko `$LASTEXITCODE`; nula znači uspeh komande, ne nužno dobar
model odgovor. Sačuvani benchmark run može sadržati neuspele model pokušaje.

## 10. Šta ti sada treba da uradiš

Za svakodnevno isprobavanje pokreni primer iz poglavlja 3 i proceni da li je plan koristan.
Za ljudski pregled otvori lokalnu stranicu:

```powershell
Start-Process 'C:/workspace/small_model_agent/.smc/experiments/solar-technical-pilot-20260907-v2/human-review/index.html'
```

Otvori jedan zadatak/odgovor. Proveri da li rešava zahtev, koje tvrdnje su tačne,
šta treba ispraviti i koliko aktivnog vremena za to treba. Ako oblast ne poznaješ,
ostavi ocene prazne. Ne moraš unapred da pripremaš fajlove ili znaš benchmark metodologiju.
Stranica daje konkretna pitanja; odgovarajući `sheet.json` prima šest ljudskih ocena 0–4,
a `human-notes.json` je za beleške i izmereno vreme. Pregled nije slep jer je baseline vidljiv.

Tehnički posao oko pripreme dokumenata, izvršavanja i izveštaja može da vodi
asistent. Tvoje ljudske ocene ne može da zameni sopstvenim ocenama. Ako neku oblast ne
poznaješ dovoljno za proveru, označi to ili uključi kolegu koji je poznaje.

## 11. Koliko je ostalo do kraja

Osnovni runtime već postoji: indeksiranje, planiranje, znanje/pattern integracija, ograničeni
alati, sesije, benchmark infrastruktura i eksperimentalne kontrolisane izmene.
Kompletna provera 2026-09-08: **1.629 testova prošlo, 14 preskočeno** zbog
Windows symlink privilegija, uz uspešne lint, format, strict mypy i import provere.
Testovi su trajali 88,34 s. Dodato je 19 regresionih testova za zaštitu pilot zahteva,
čuvanje neuspeha i bezbedan izvoz pregleda bez automatskog ocenjivanja.

Do validiranog MVP-a ostaju tri veće etape:

1. **Potvrditi uslove eksperimenta.** Tokenizer i ponovljivost A–D ulaza su rešeni.
   Ostaju potvrda porekla učitanog modela i jasno ograničenje zaključaka na kanonski D,
   koji koristi drugačiji izbor konteksta od live planera.
2. **Izvršiti reprezentativan benchmark.** Tehnički pilot je završen, a 24 kandidata
   pripremljena. Ostaju poslovno prihvatanje skupa i veći uporedivi A–D eksperimenti.
3. **Proceniti rezultate i doraditi runtime.** Prikupiti ljudske ocene, vreme korekcije i
   merenja kvaliteta konteksta, pa popraviti nedostatke koje eksperiment pokaže.

Veličina treće etape još nije poznata, zato procenat završenosti ili datum završetka ne bi
imali dobru osnovu. Za upotrebu `plan` možeš da počneš sada. Za tvrdnju da alat pouzdano
štedi vreme još nam trebaju stvarni rezultati.

Redis, širi MCP protokoli, ID-based `explain-context`, pisanje/odobravanje pattern-a i
naprednije autonomno izvršavanje ostaju odvojene buduće mogućnosti. Nisu svi obavezni za
ovaj MVP. Aktuelni tehnički status je u [preostalom radu](16-remaining-implementation.md).
