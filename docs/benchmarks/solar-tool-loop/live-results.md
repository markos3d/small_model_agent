# Live par na kompanijskom Qwen serveru — 2026-09-09

Obe varijante zadatka `threshold-inheritance-audit` završile su konačnim odgovorom.
**Stvarni model je koristio alate kroz pet koraka i dobio svih 14 rezultata sa
odgovarajućim `tool_call_id`.** Ovo potvrđuje kompatibilnost petlje sa tim serverom;
ne predstavlja ocenu ispravnosti konačnih preporuka.

| Merenje | Sa alatima | Kontrola bez alata |
| --- | ---: | ---: |
| Ishod | `completed` | `completed` |
| Modelski zahtevi | 5 | 1 |
| Pozivi alata | 14 | 0 |
| Vreme petlje | 93,657 s | 75,515 s |
| Zbir API prompt tokena | 109.930 | 12.779 |
| Zbir API completion tokena | 7.337 | 8.869 |
| Zbir API tokena | 117.267 | 21.648 |
| Najveći pojedinačni prompt | 31.489 tokena | 12.779 tokena |
| Zbir bajtova zahteva | 422.949 | 50.106 |
| Znakovi konačnog odgovora | 8.306 | 9.818 |
| Greške alata / timeout | 0 / 0 | 0 / 0 |

API usage je potpun za svih šest odgovora. Brojevi uključuju ponovljeno slanje
istorije i konteksta; nisu broj jedinstvenih izvornih tokena. Varijanta sa alatima
potrošila je oko 5,42 puta više zbirnih API tokena i trajala 18,142 s duže. Ovo je
jedan sekvencijalni par, bez ponavljanja, obrnutog redosleda ili kontrole cache-a,
pa odnos vremena nije opšti benchmark performansi. Broj completion tokena takođe
nije mera dužine vidljivog odgovora jer je thinking uključen.

## Šta je model stvarno uradio

1. Zatražio je simbole `AlarmScanService` i `ThresholdConfigDTO`, pretragu
   `inheritedThreshold` i dva obrasca putanja.
2. Posle vraćenih rezultata zatražio je još dve pretrage putanja, pa pročitao
   `src/main/java/com/synsoft/service/dto/alarm/ThresholdConfigDTO.java` i prvih
   najviše 120 linija `src/main/java/com/synsoft/service/alarm/AlarmScanService.java`.
3. Zatražio je pretrage `resolveForDevice` i `EffectiveThreshold`, uz obrazac test fajlova.
4. Zatražio je još jedan obrazac test putanja i pretragu `displayName`.
5. Završio je odgovorom sa objašnjenjem nasleđivanja i predlogom regresionih testova.

Ukupno: `find_symbol` × 2, `search_code` × 4, `read_file` × 2, `find_files` × 6.
Svih šest pretraga putanja vratilo je prazan skup. To nisu greške izvršavanja:
pozivi su tražili test/SQL putanje van dostupnog produkcionog indeksa. Prazan skup
ne dokazuje odsustvo tih fajlova u celom repozitorijumu. Nijedan poziv nije proširio
dozvoljeni skup. Model nije pozvao `inspect_graph`; njegov pozitivan rezultat
ostaje potvrđen offline probom. Nije izvršena nijedna Solar test/build komanda.

Četrnaest ID-eva je jedinstveno. Za svaki je provereno da rezultat odgovara
strukturisanom pozivu i da je njegova tačna tool poruka prisutna u narednom zahtevu.
Svaki modelski zahtev dobio je stvarne šeme pet podržanih alata u varijanti sa alatima;
kontrolni zahtev nema `tools` ili `tool_choice`. Nije izvršavan tekstualni markup.

## Ovlašćenje, konfiguracija i dokazi

Posle ranijeg automatskog odbijanja, korisnik je izričito odobrio
[konkretan zahtev](live-approval-request.md): „odobravam, to su qwen lokalni modeli
na kompanijskom serveru“. Izvršeno je samo odobreno poređenje, redom alati pa kontrola.
Ostala dva zamrznuta zadatka nisu pozvana. Nije bilo retry-a ili server promena.

Endpoint je `http://192.168.30.64:8080/v1/chat/completions`. Svih šest odgovora
prijavilo je model `unsloth/Qwen3.8-27B-NVFP4` i fingerprint
`vllm-0.23.0-15be9ce2`; time nije nezavisno potvrđena revizija weights-a.
Obe varijante koriste temperature 0, thinking, maksimalno 32.768 izlaznih tokena
i vremenski limit 360 sekundi. Nijedan limit nije dosegnut.

[Mašinski čitljiv izveštaj](live-comparison.json) sadrži pojedinačne pozive,
argumente, brojeve rezultata, statistiku i SHA-256 svakog sačuvanog artefakta.
Tačni lokalni dokazi su u:

```text
.smc/experiments/solar-tool-loop-20260909-v1/
  authorization.json
  authorization-provenance.json
  run-tools-threshold-inheritance/{run.json,events.jsonl,result.json,answer.md}
  run-control-threshold-inheritance/{run.json,events.jsonl,result.json,answer.md}
```

Početni wire bajtovi obe varijante identični su svom zamrznutom zahtevu.
`events.jsonl` i događaji u `result.json` potpuno se poklapaju. Provereni su zbir
bajtova, zbir usage-a, šest zamrznutih zahteva, 14 implementacionih hash-eva i
nepromenjenost repozitorijuma, snapshot-a i manifesta 865 dozvoljenih izvora.
Solar revizija ostaje `6574cd7c7bc06782aca6427982f6bccce65df740`.
Ponovo je potvrđeno svih 12 starih pilot zahteva i 21 linked-context zahtev.
Stari trace-ovi, timeout rezultati, freeze status i ocene nisu prepisivani.

Tokom live nastavka nisu menjani implementacija ili testovi; prethodna kompletna
provera iste zamrznute implementacije ostaje **1.749 prolazi, 15 preskočeno**.
Testovi nisu ponovo pokretani radi dokumentacionih izmena. Nema novih AI ili
ljudskih ocena, tvrdnje o boljem kvalitetu odgovora, commit-a, push-a ili PR-a.
