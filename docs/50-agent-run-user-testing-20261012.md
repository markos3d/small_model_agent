# Samostalno izvršen korisnički krug — 12. oktobar 2026.

Korisnički krug je pokrenut kroz stvarni `uv run --no-sync smc` proces, bez zamena
modela ili bootstrap-a. Prva četiri zadatka pokrivaju ponovni CSV import, promenu
kompanije tokom upisa praga, prihod `null`/nula i validaciju host adrese. Svaki tok
uključuje sačuvani rezultat, JSON i terminalski pregled sesije, kao i odbijanje
prepisivanja postojećeg izlaza. Ukupno je izvršeno 17 komandi u tom prolazu.

Sva četiri plana su strukturno validna, njihove sesije sadrže isti rezultat i
citacije odgovaraju ponuđenim izvorima. Svih četiri ostaju
`blocked_missing_evidence`; ovo nije potvrda ispravnosti svih zaključaka.

## Otkrivena i popravljena CLI greška

Prazan zadatak je vraćao opštu grešku `planning_failed`. I ispravan zadatak sa
spoljnim razmacima padao je pre planiranja: bootstrap je prosleđivao tekst
klasifikatoru koji zahteva neprazan tekst bez spoljnih razmaka.

Bootstrap sada prvo uklanja spoljne razmake, a prazan unos odbija sa
`invalid_request` i konkretnom porukom, pre pristupa projektu. Četiri regresiona
slučaja proveravaju tri prazna unosa i stvarni tok init → analyze → prepare za
normalan zadatak sa razmacima. Pre popravke sva četiri slučaja su padala.

Stvarne CLI provere dodatno pokrivaju nepostojeću sesiju, pogrešan budžet,
nepostojeći simbol, pripremu i identičan pripremljeni kontekst sa i bez spoljnih
razmaka. Peti modelski poziv nakon popravke koristi zadatak sa razmacima: sačuvani
zadatak je normalizovan i dobijen je validan blokiran plan.

## Sadržinska ograničenja iz ovog kruga

- Import: tačno je prepoznato neposredno čišćenje lokalnog fajla pri submit-u.
  Prvi odgovor tvrdi ponašanje backend-a citirajući frontend import deklaracije;
  ti redovi ne dokazuju tvrdnju. Izvoz je pogrešno nazvan „Izvezi”.
- Kompanije: odgovor razlikuje write mergeMap od read switchMap, ali ne rešava
  A–B–A i vlasništvo ishoda. Osvežavanje trenutne kompanije samo po sebi ne znači
  da su podaci prethodne kompanije upisani u novi prikaz.
- Prihod: razlikovanje nule i null rupa je prepoznato. Tačan readout marker i
  renderovanje treba dokazati telom formatter-a i izvršenjem interfejsa;
  poziv formatter-a ne dokazuje njegov izlaz.
- Host: pronađene su konkretne razlike između dva formulara. Backend provera
  i svi potrošači ostaju nepotvrđeni. Neki odgovori na srpske zadatke ipak su na
  engleskom.
- Ponovni import nakon popravke: razlikuje pickFile od submit-a, ali hipoteza
  o ponovnom slanju ne dokazuje zadržavanje fajla bez ponovnog biranja. Prazan niz
  grešaka nije jednoznačan dokaz odsustva server response body-ja.

Zaustavljanje test pokretača na trećem zadatku bilo je posledica njegove provere
UTF-8 BOM-a: produkcioni čitač namerno koristi `utf-8-sig`. Provera je usklađena
sa tim pravilom i nastavljena uz sačuvane rezultate. Prvobitni pokretač i neuspešne
granične provere su sačuvani. Nepostojeći `hostnameOrIpValidator` je odvojen od
stvarnog simbola `hostValidator`; greška bez dokaza za prvi je očekivana.

Izvorni rezultati i auditi su u `.smc/experiments/user-journeys-20261012/`.
Prva četiri modelska rezultata pripadaju verziji pre ove male bootstrap popravke;
peti i završne granične provere pripadaju novoj verziji. Raniji ZIP paketi i
ljudske ocene ostaju neizmenjeni. Solar izvorni kod i konfiguracija nisu menjani.

Završne provere prolaze: **1.959 testova**, 15 Windows preskakanja, lint, format,
stroga provera tipova i oba arhitektonska ugovora. Log je
`.smc/user-journeys-check-20261012.log`; vezani audit je
`.smc/experiments/user-journeys-20261012/final-audit.json`.

Ovo je testiranje SMC terminalskog proizvoda. Lokalno nisu pronađeni Solar web
serveri na uobičajenim aplikacionim portovima; nije izvršeno testiranje Solar
interfejsa, poslovnih endpoint-a ili upisivanje u Solar bazu.
