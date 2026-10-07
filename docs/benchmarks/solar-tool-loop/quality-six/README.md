# Šest zadataka — spremno za odobrenje

**Kvalitet još nije dokazan boljim.** [Ponovna provera istorijskih odgovora](../quality-audit-20260910.md)
potvrđuje glavno nasleđivanje u svim odgovorima, ali i ozbiljne greške u
tools i kontrolnim odgovorima. Pripremljen je novi, neizvršen eksperiment.

## Konkretan live opseg za odobrenje

| Zadatak | Grupa | Redosled unutar para |
| --- | --- | --- |
| threshold-inheritance-audit | Već korišćen za razvoj petlje | control → tools |
| availability-window-audit | Stari A–D pilot | tools → control |
| threshold-write-failure-state | Stari A–D pilot | control → tools |
| weather-forecast-history-audit | Nov: weather/forecast istorija | tools → control |
| role-privilege-refresh-audit | Nov: role/cache/JWT | control → tools |
| route-pause-lifecycle-audit | Nov: runtime/persistirana pauza | tools → control |

Jedan pokušaj po ćeliji/varijanti: **12 pokušaja, najviše 54 HTTP zahteva**,
bez ponavljanja. Šalju se tačni zamrznuti promptovi, zajednički početni
produkcioni kontekst, generacione/protokolske poruke i šeme; tools sme da
čita dodatni sadržaj samo iz istog manifesta **865 produkcionih fajlova**.
U sledećim zahtevima šalje se i prethodna istorija razgovora/rezultata.
Referentne činjenice, ocene i evaluator-only test/SQL izvori nisu payload.

Odredište je kompanijski
`http://192.168.30.64:8080/v1/chat/completions`, model
`unsloth/Qwen3.8-27B-NVFP4`. Tools ima `reuse_read_context=false`,
najviše 8 koraka i 20 tool poziva; kontrola jedan korak bez alata.
Obe varijante: 360 s po pokušaju, najviše 32.768 izlaznih tokena po
zahtevu, 1 MiB po zahtevu, 4 MiB kumulativnih zahteva, 2 MiB po odgovoru,
128 KiB po rezultatu alata; prag nastavka 524.288 prijavljenih API tokena.
Dodatni limiti i ograničenja njihovog merenja su u [protokolu](protocol.md).
Maksimum je 120 repository tool poziva i nominalno 72 minuta attempt budžeta.

Solar ostaje samo za čitanje. Nema write/build/test, širenja indeksa,
ponavljanja, commit-a, push-a ili PR-a. Posebna v3 false/true opcija nije
uključena. U trenutku pripreme nije poslat nijedan live zahtev, čak ni health probe.

Odobrenje je potrebno zato što [uputstvo za nastavak](../../../25-next-session-prompt.md)
izričito kaže: „Ovaj prompt traži pripremu evaluacije i nije dodatno odobrenje
novog live skupa.“ Ranija v1/v2 odobrenja potrošena su na njihove završene parove.
Ovo nije novi zahtev zbog skill pravila ili nove automatske zabrane slanja.

## Dokazi i ponovljivost

- [tasks.json](tasks.json): tačni promptovi i oznake prethodne upotrebe.
- [expected-facts.json](expected-facts.json): činjenice/uslovi, ozbiljne greške,
  zahtevi pokrivenosti i test plan pre odgovora; samo za evaluaciju.
- [evaluator-sources.json](evaluator-sources.json): sirovi hash-evi referentnih
  izvora i oznake njihove podobnosti modelu.
- [freeze.json](freeze.json): originalni format postojećeg runner-a,
  konfiguracija, šeme kroz request hash-eve, endpoint, source i implementation hash-evi.
- [package.json](package.json): dodatno vezuje protokol, činjenice, redosled,
  mapiranje i sve početne zahteve, plus kompletan Python src/scripts hash skup.
- [schedule.json](schedule.json): tačan redosled i nove output putanje;
  [review-map.json](review-map.json): odvojeno neutralno mapiranje za pregled.
- [validation.json](validation.json): offline provere šest parova, stvarni
  retrieval i očuvanje 476 prethodnih artefakata.
- `readiness.json`: naknadni sažetak testova i ponovne verifikacije freeze-a;
  to je dodatni dokaz, ne zamena prethodnog paketa.

Lokalni puni ulazi su u
`.smc/experiments/solar-tool-quality-20260910-v1/frozen/`; početni controls
u susednom `controls/`. `authorization-request.json` je samo neodobren
predlog za tačan freeze; `authorization.json` još ne postoji.

Pripremu je izvršila [offline skripta](../../../../scripts/prepare_tool_quality_experiment.py),
koja odbija postojeći izlaz. Stare tri kontrole ostaju bajt-identične starim
zahtevima. Za nova pitanja koristi isti linked retrieval sa 10 fajlova;
ne koristi evaluator činjenice niti predložene seed putanje. Rezultat ne
menjamo nakon pregleda početnih pogodaka: role zadatak je dobio frontend
administraciju bez ključnog backend/JWT dokaza. To je zabeleženo ograničenje
početnog konteksta i važna okolnost za tumačenje para. Ne opravdava netačne
tvrdnje kontrole; njeno eksplicitno priznanje nedostajućih izvora je validno.

Po odobrenju prvo proveriti sve `package.files_sha256`,
`package.implementation_sha256` i `readiness` hash-eve i ponovno proveriti
Solar HEAD, source manifest i konfiguraciju. Ako se razlikuju, prekinuti i
napraviti novu pripremu; ne regenerisati payload usred merenja. Tek tada
napraviti lokalnu `authorization.json` iz konkretnog odobrenog opsega i
zabeležiti korisničko odobrenje odvojeno uz schedule/package hash.
Runner potvrda vezuje freeze; obaveza praćenja tačno 12 stavki dodatno je
definisana protokolom/schedule-om, nije zaštita ugrađena u legacy authority format.

Za svaku nezapočetu stavku redom koristiti postojeći runner (primer prve):

```powershell
uv run --no-sync python scripts/experimental_tool_loop.py run --frozen .smc/experiments/solar-tool-quality-20260910-v1/frozen --task threshold-inheritance-audit --mode control --authorization .smc/experiments/solar-tool-quality-20260910-v1/authorization.json --output .smc/experiments/solar-tool-quality-20260910-v1/runs/01-threshold-inheritance-audit-control
```

Oceniti konačne tekstove i source tvrdnje do per-task izveštaja prema
protokolu; sačuvati i neuspehe. Nemoj završiti samo transportnom statistikom.
Predlog i ova offline provera ne daju novi odgovor na pitanje da li su alati
poboljšali kvalitet: preostaje odobreno stvarno merenje i njegova evaluacija.
