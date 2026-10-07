# Odluka posle šest uparenih zadataka

Live skup izvršen je 2026-09-21; source procena završena je 2026-09-22.
**Nije potvrđeno poboljšanje kvaliteta uz trenutnu tools petlju.** Kontrola je
dostavila konačan odgovor na svih šest zadataka; tools petlja na jednom.
Pet tools pokušaja završilo je na unapred zadatim limitima, bez odgovora.
To je problem završavanja rada, a ne pet nultih ocena tačnosti.

Izvršen je ceo odobreni raspored: **12 pokušaja, 39 HTTP zahteva**, bez retry-a,
timeout-a, zamenskih odgovora ili neizmerenih stavki. Svi HTTP odgovori prijavljuju
isti model `unsloth/Qwen3.8-27B-NVFP4` i fingerprint `vllm-0.29.0-127f7e9e`.
To ne potvrđuje nezavisno identitet težina modela.

## Rezultati po zadatku

| Grupa / zadatak | Kontrola, AI /20 | Tools, AI /20 | Bitan nalaz |
| --- | ---: | ---: | --- |
| Razvojni: inheritance | 19 | 16 | Oba tačno rešavaju glavno nasleđivanje. Tools dodatno razmatra scan, ali predlog clearing testa posle brisanja nema potrebne uslove. |
| Prethodni pilot: availability | 17 | — | Kontrola pokriva SQL, startup, null/zero i future clamp. Tools staje na devetom `read_file`. |
| Prethodni pilot: write failure | 10 | — | Kontrola ostavlja stale-success i opasan mutation-retry plan. Tools staje na ukupnom limitu 20 poziva. |
| Nov: weather history | 15 | — | Kontrola dobro razdvaja weather/forecast i kalibraciju, ali prebrzo proglašava UTC/local lower-bound edge bezazlenim. Tools staje na devetom `search_code`. |
| Nov: role/JWT | 14 | — | Kontrola pošteno priznaje frontend-only dokaz; backend audit ostaje nepokriven. Tools pribavlja ključne backend izvore, ali staje na devetom `read_file`. |
| Nov: route pause | 11 | — | Kontrola tačno opisuje STOP/START, ali predlaže startup/reschedule popravke koje već postoje i preuveličava dokaze o DB commit-u. Tools staje na devetom `read_file`. |

Pet pojedinačnih ocena, tvrdnje, tačni source rasponi, ozbiljnost i posledice su
u [detaljnim rezultatima](results.md) i per-task izveštajima koje oni povezuju.
Ocene su opisna AI procena, ne ljudska ili nezavisna slepa evaluacija. Nedostatak
izvora nije automatski netačan odgovor: role kontrola dobija visoku ocenu
ispravnosti ograničenja i nisku pokrivenost traženog backend audita.

Na tri nova zadatka tools ima **0/3 završena odgovora**, kontrola **3/3**.
Na prethodna dva pilota odnos je **0/2 prema 2/2**. Jedini par sa dva konačna
teksta jeste već korišćeni razvojni inheritance zadatak. Zato nema osnova za
prosečno poređenje kvaliteta šest parova ili zaključak o opštoj prednosti alata.
Nema identičnih konačnih tekstova unutar istog zadatka u ovom skupu.

## Šta objašnjava neuspehe

Runner ne rezerviše modelski korak za završni odgovor. Četiri pokušaja prekida
`same_tool_call_limit`, a jedan `total_call_limit`. Model bira dalju eksploraciju;
prva governor greška završava petlju. Poslednji rezultati i poruke o limitu
ponekad ostaju samo u lokalnom tragu jer nema sledećeg HTTP zahteva.

Role je najjasniji primer propuštene prilike: pročitani su RoleService,
TokenProvider, JWTFilter, DomainUserDetailsService i UserRepository. Oni daju
glavni odgovor o starom tokenu, koji kontroli nedostaje. Ipak, deveto čitanje
Access.java zaustavlja osmi modelski korak i konačan odgovor ne nastaje.
To je dokaz pribavljenog sadržaja, **ne dokaz da bi eventualni odgovor bio tačan**.

[Analiza tool budžeta](budget-analysis.json) pokazuje i ponavljanja:
availability ponovo čita 500 od 1.049 redova koji su već u početnom kontekstu;
route 268 od 587. Ali write-failure i weather padaju i bez takvog ponovljenog
`read_file` sadržaja. Samo uklanjanje duplikata ne rešava sve prekide.
V3 reference se ionako prave posle governor poziva i ne smanjuju broj poziva.

| Varijanta | Pokušaji / konačni odgovori | HTTP zahtevi | API tokeni | Request bajtovi |
| --- | ---: | ---: | ---: | ---: |
| Kontrola | 6 / 6 | 6 | 270.562 | 613.203 |
| Tools | 6 / 1 | 33 | 1.345.244 | 4.875.069 |

Tools ukupno beleži 100 tool pokušaja, uključujući četiri odbijena zbog
limita istog alata. Ovo nisu samo uspešni pozivi. Kraće trajanje prekinutih
pokušaja nije dokaz bolje efikasnosti. Cena endpoint-a nije poznata.

## Sledeća implementacija

Prioritet je **završavanje odgovora unutar postojećih limita**:

1. Rezervisati poslednji modelski korak za odgovor, bez dodatnog tool rada.
2. Prikazati preostali budžet i zaustaviti eksploraciju pre ukupnog ili
   per-tool limita; pravilno zatvoriti svaki već prihvaćeni tool-call ID.
3. Razlikovati iscrpljen budžet od nevalidnih argumenata, nedozvoljene putanje,
   promenjenog izvora i transportnog neuspeha. Zaštitne greške ne pretvarati u
   uspešan odgovor niti zaobići governor.
4. Offline testovima potvrditi završni odgovor na granici budžeta, batch pozive,
   očuvanje dokaza i neprekoračenje svih postojećih limita. Tek zaseban zamrznuti
   live kandidat može pokazati da to popravlja i tačnost odgovora.

Ovo je sledeći predlog, **nije već implementirano ili izmereno poboljšanje**.
Ne podizati limite niti uključivati `reuse_read_context` kao navodno rešenje na
osnovu ovog skupa. Ne menjati produkcioni retrieval na osnovu samog pada broja
praznih pretraga. Problemi u reasoning-u, poput stale-success ili pogrešnog
zaključka iz nepročitanog builder-a, zahtevaju posebnu proveru čak i kada petlja
počne pouzdano da završava.

## Dokazi i granice

- [Validation](validation.json) vezuje svih 12 originalnih tragova, 514
  neizmenjenih ranijih artefakata i 34 zamrznuta evaluator izvora.
- [AI scores](ai-scores.json) odvaja početne, dodatne tool i naknadno pročitane
  evaluator linije za svaku proverenu tvrdnju. Nema novih ljudskih ocena.
- `masked/` sadrži samo unapred zadatu oznaku, task prompt i finalni tekst.
  Evaluator je znao raspored, mapiranje, istoriju i metrike; maskiranje to ne poništava.
- [Dopuna granica referentnih činjenica](reference-clarifications.md) ostavlja
  originalni freeze netaknutim i beleži dve opasnosti prejakog tumačenja.
- Svi pokušaji ostaju u `.smc/experiments/solar-tool-quality-20260910-v1/runs/`;
  odobrenje i `schedule-execution/` čuvaju tačan opseg i redosled.
- Završna offline provera ponovo potvrđuje isti paket, reviziju i 865 izvora.
  Solar status ostaje samo `?? .smc/`; nije bilo Solar izmena/build/test-a.
- Server fingerprint se razlikuje od istorijskih v1/v2. Poređenje sa starim
  ocenama ne izdvaja uzročni efekat promene implementacije.

Prvobitni readiness/freeze dokumenti zadržavaju stanje trenutka pripreme.
Ovaj izveštaj beleži kasnije odobreno izvršavanje i njegov rezultat.
