# Paket za korisničko testiranje — 2026-10-12

Za aktuelnu implementaciju koristiti [novi vodič](49-quality-user-testing-20261012.md)
i `.smc/user-testing-quality-20261012.zip`: 24 validna zapisa (23 + odvojeno ponavljanje),
uz sadržinske ispravke i jasno blokirane implementacione predloge. Ostatak ove stranice
opisuje sačuvani prethodni paket.

Najnovije [dorade pouzdanosti](48-autonomous-quality-20261012.md) vezuju citate za ponuđene
linije i blokiraju implementacione korake dok nedostaju dokazi. Kod prolazi 1.955 testova;
za interni server preporučen je `--maximum-tokens 65536` uz lexical odlomke. Sirovi model
predlozi ostaju neprovereni; aktuelni prikaz za takve slučajeve daje istraživanje. Stari ZIP
ispod ostaje prethodni snimak i ne predstavlja ove nove live rezultate.

Aktuelni kod uključuje [očuvanje dokaza tokom dodatne pretrage](47-balanced-followup-evidence-20261012.md)
i prolazi 1.942 testa uz 15 Windows preskakanja. Ta dorada čuva citirane početne fajlove uz nove
pogotke, ali ne potvrđuje sadržinsku pouzdanost modela. ZIP ispod ostaje prethodni snimak;
komande pokrenute iz aktuelnog checkout-a koriste novu implementaciju.

Naknadno je dodata [eksperimentalna opcija za tela metoda](46-source-excerpt-experiments-20261012.md).
Ona je podrazumevano isključena; konačni kod prolazi 1.938 testova uz 15 Windows preskakanja.
ZIP opisan ispod ostaje sačuvan snimak prethodne evaluacije, sa tadašnjim test logom.

Kanonska AI evaluacija i sadržinska provera svih 24 aktuelna live plana su završene.
Kod prolazi prethodno završene pune provere: 1.931 test, 15 Windows preskakanja i 192
neizmenjene kanonske pripreme. Aktuelni model daje 13 planova sa ispravnim formatom/citatima
i 11 odbijenih rezultata; ispravni citati ne potvrđuju ispravnost zaključaka.

Lokalni paket je `.smc/user-testing-20261012/`, a arhiva
`.smc/user-testing-20261012.zip`. `manifest.json` sadrži SHA-256 svih uključenih fajlova.
Paket čuva originalne kanonske odgovore, odvojene AI izveštaje, 24 završna live odgovora,
njihove statuse i ocene, proverene Solar izvore i protokol. Izvoz live odgovora je skraćen
za pregled i sadrži hash originalnog kompletnog `plan.json`; ne zamenjuje originalni artefakt.
Ljudske liste su uključene neizmenjene, sa svih 576 ocena praznim.

## Pokretanje

Komande pokreni u PowerShell-u iz SMC projekta. Izolovani Solar checkout već ima indeks
i konfiguraciju internog servera koji je korišćen za evaluaciju:

```powershell
Set-Location C:/workspace/small_model_agent
$evaluationProject = 'C:/workspace/small_model_agent/.smc/workspaces/solar-phase5-20261008'
uv run --no-sync smc doctor $evaluationProject --format json
```

`doctor` proverava lokalnu konfiguraciju i bazu; ne proverava dostupnost model servera.
Pri završnom pregledu vratio je `healthy: true`. Model endpoint je
`http://192.168.30.62:8080`, a model `unsloth/Qwen3.8-27B-NVFP4`.
Konfiguracija se nalazi u `$evaluationProject/.smc/config.yaml`.

Za novi zadatak prvo pogledaj izbor konteksta bez poziva modela:

```powershell
$testTask = 'Proveri kako ThresholdRuleResolver razdvaja enabled, numerički prag i ruleId kada device override ima enabled=false i threshold=null, a plant i company imaju različite brojeve. Navedi konkretne izvore, postojeće ponašanje i samo opravdane testove. Ne menjaj fajlove.'
uv run --no-sync smc plan $testTask --project $evaluationProject --prepare-only --format json
```

Za novi live rezultat koristi novo ime fajla i iste eksplicitne limite:

```powershell
$testOutput = Join-Path $evaluationProject ('.smc/user-test-' + [guid]::NewGuid().ToString('N') + '.json')
uv run --no-sync smc plan $testTask --project $evaluationProject --maximum-tokens 32768 --maximum-output 8192 --evidence-rounds 2 --repair-attempts 1 --no-thinking --output $testOutput --format json
uv run --no-sync smc sessions list --project $evaluationProject
```

Za pregled kopiraj vraćeni ID sesije:

```powershell
$testSessionId = 'ID_IZ_REZULTATA'
uv run --no-sync smc review $testSessionId --project $evaluationProject --format json
```

Izvezeni JSON ostaje dostupan i posle isteka sesije. Planning sesije imaju ograničen rok,
pa za stare evaluacione rezultate koristi fajlove iz paketa. Posle sopstvenih izmena Solar
koda ili prelaska na drugu granu pokreni `uv run --no-sync smc analyze $evaluationProject`.

## Predloženi prvi pregled

| Slučaj | Šta proveriti |
| --- | --- |
| `threshold-inheritance-audit` | Device false/null zadržava false i device ruleId, broj nasleđuje od plant; nema nove logike na klijentu. |
| `power-curve-live-tail` | Dopuna samo tekućeg kW bucket-a u poluotvorenom prozoru; pravi 0 ostaje, kWh nema live dopunu. |
| `availability-window-audit` | Denominator su očekivani poll slotovi, ne broj aktivnih postrojenja; silent 0 i absent null se razlikuju. |
| `price-import-retry-file` | Model razlikuje native picker reset od neposrednog pražnjenja File signala u submit; ne kvari izbor istog fajla. |
| `period-series-budget-dst` | Razlikuje inkluzivne datume od ekskluzivnog kraja, 92/100 DST slotove i poravnanje nedelja; ne pravi neograničenu listu radi zaštite budžeta. |
| `energy-price-company-switch` | A-to-B-to-A, završetak starog zahteva, toast/reload i dijalog/file peek imaju jasno vlasništvo. |

Otvori `live-plans/<task-id>.json` iz paketa: `answer_available` pokazuje da li je rezultat
prošao strukturu/citate. `raw_answer` čuva isporučeni tekst i kod odbijenog rezultata;
`ai_review` zasebno navodi greške i predloge korekcije. AI ukupna ocena /20 nema prag prolaza.

Za povratne informacije koristi `feedback-template.md`: slučaj, sačuvani rezultat ili sesija,
očekivano ponašanje, šta ti smeta i šta želiš da promenimo. Najkorisnije su konkretne razlike
u izboru koda, tačnosti, dužini plana, nepotrebnim izmenama i toku rada. Ne treba ponavljati
svih 96 benchmark poziva da bi počeo da koristiš i procenjuješ SMC.

## Šta je završeno i šta čeka tvoj pregled

Implementirani opšti popravci uključuju live pretragu, ograničen kontekst sa stvarnim
brojevima redova, evidenciju sesija i popravku izlaznog budžeta za repair. Eksperiment sa
dodatnim fragmentima citata je odbačen i vraćen nakon slabijeg live rezultata.

Za sledeće unapređenje SMC-a preporuka je izbor celovitih relevantnih tela metoda unutar
budžeta, uz nezavisne test primere i odvojeno merenje. U ovoj evaluaciji nije uvedena nova
neproverena heuristika niti promenjen Solar kod. Nalazi za Solar su konkretne preporuke
u [završnom live izveštaju](44-live-semantic-review-20261012.md).

Ljudska Phase 5 prihvatljivost, vreme korekcije i uporediv serving provenance ostaju otvoreni.
AI evaluacija ih ne popunjava umesto tebe. Opcioni Redis i ranije izdvojena proširenja nisu
deo završenog obima implementacije. Detaljniji tokovi su u
[korisničkom manualu](21-korisnicki-manual.md).
