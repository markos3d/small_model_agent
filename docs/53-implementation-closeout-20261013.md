# Završetak dogovorene implementacije — 13. oktobar 2026.

Dogovoreni obim SMC runtime implementacije kroz fazu 8 je završen. Projekat je
spreman za kontrolisano korisničko testiranje. Ljudska Phase 5 evaluacija i
semantička prihvatljivost modelskih odgovora ostaju odvojene otvorene stavke;
one nisu dodatni kod koji agent može da završi popunjavanjem ocena.

## Završne dorade i dokazi

- Ciljani dohvat sada prepoznaje top-level TypeScript konstante i arrow funkcije,
  kao i inicijalizovane Java field deklaracije. Tražene konstante se ne gube kada
  se iz istog fajla izdvoji telo metode.
- Uz imenovanu deklaraciju može dohvatiti imenovane reference iz istog već
  proverenog fajla: najviše dva koraka i 400 redova. To je pomoć pri dohvatu,
  ne dokaz runtime call graph-a. Postojeći budžeti, eligibility i fingerprint
  provere važe; nijedan novi spoljašnji izvor nije uveden.
- Izvršen je stvarni tok model preview → apply → configured tests → independent
  check → review → rollback. Originalni bajtovi i Git HEAD test repozitorijuma
  vraćeni su identično. Zakrpa je menjala samo eksplicitno dopušteni fajl.
- Posebno je potvrđen neuspešan konfigurisan test: CLI vraća grešku, zakrpa se
  automatski vraća, a sačuvana sesija sadrži neuspeh i tačan izveštaj.
- Novi Solar read-only plan vidi `NO_DATA`, `QTY_DECIMALS`, `fmtNum` i ceo formatter
  kontekst. Procena svih nalaza je potpuna. Status je `unverified_proposal`,
  što ne znači odobrenje. Hipoteza o univerzalnom obliku `0.00 RSD` i dalje
  zanemaruje aktivni locale, a QTY/RATIO preciznosti ne treba poistovećivati
  samo zato što obe konstante trenutno imaju vrednost 2.

Sve primene zakrpa izvršene su samo u novom sintetičkom repozitorijumu pod `.smc`.
Njegov početni Git commit je test fixture za proveru HEAD kontinuiteta. SMC i
Solar izvorni repozitorijumi nisu commitovani, niti je bilo push-a ili objavljivanja.

## Konačne provere i paket

`python scripts/check.py` prolazi lint, format, stroge tipove, oba arhitektonska
ugovora i **1.991 test**, uz 15 Windows preskakanja zbog symlink privilegija.
Log je `.smc/implementation-closeout-check-20261013.log`.

Izgrađen je `smc_runtime-0.1.0-py3-none-any.whl`. Svih 342 Python modula i sve
SQL migracije u njemu odgovaraju trenutnom izvoru. Wheel je instaliran u izolovani
target, a njegov import, `--help` i offline priprema plana su prošli. Ta provera
koristi postojeće projektne zavisnosti; ne tvrdi potpuno novu offline instalaciju.
Prvi build pokušaj sa podrazumevanim TLS trust store-om nije prošao; ponavljanje
sa sistemskim pouzdanim sertifikatima jeste, bez isključivanja TLS provere.

Paket za predaju je `.smc/implementation-release-20261013.zip`, uz isti
direktorijum raspakovanog sadržaja. Sadrži wheel, aktuelne vodiče, završne
rezultate, test log, audit i manifest sa SHA-256 otiscima. Raniji test ZIP paketi,
svi eksperimentalni neuspehi i ljudski scoring listovi ostaju neizmenjeni.

## Korišćenje

U postojećem workspace-u:

```powershell
Set-Location C:/workspace/small_model_agent
uv run --no-sync smc --help
uv run --no-sync smc doctor C:/workspace/small_model_agent/.smc/workspaces/solar-phase5-20261008 --format json
uv run --no-sync smc plan "Objasni fmtRsdOpt, fmtNum, NO_DATA i QTY_DECIMALS" --project C:/workspace/small_model_agent/.smc/experiments/implementation-closeout-20261013/profile --format json
```

Poslednji primer koristi sačuvani 64k lexical profil sa opcionim auditorom.
U svom projektu profil podesiti u `.smc/config.yaml`; eksplicitni CLI parametri
imaju prednost. Auditor je podrazumevano isključen i njegov `supported` rezultat
ne predstavlja semantički dokaz. Za sačuvanu sesiju koristiti `smc review ID`.

Primena zakrpa u drugim projektima ostaje eksplicitna i podrazumevano isključena.
Pre primene pregledati diff i podesiti sopstvene proverene test komande.

Detalji: [aktuelni obim](16-remaining-implementation.md),
[CLI i konfiguracija](09-cli-and-configuration.md),
[kontrolisana primena](18-controlled-execution.md),
[profili i provera tvrdnji](51-planning-improvements-20261013.md),
[popravka procene](52-claim-assessment-repair-20261013.md).
