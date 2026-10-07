# Kandidat sa rezervisanim završnim korakom — 2026-10-06

Offline priprema novog skupa; **live zahtevi nisu odobreni niti poslati**.
Implementacija je `experimental_repository_tool_loop_v2`, opisana u
[belešci 28](../../../28-budget-finalization.md). Prethodno merenje ostaje
6/6 konačnih odgovora za kontrolu i 1/6 za tools. Novi offline dokazi
ne pokazuju poboljšanje kvaliteta modelskih odgovora.

## Konkretan opseg za odobrenje

| Zadatak | Redosled |
| --- | --- |
| threshold-inheritance-audit | control → tools |
| availability-window-audit | tools → control |
| threshold-write-failure-state | control → tools |
| weather-forecast-history-audit | tools → control |
| role-privilege-refresh-audit | control → tools |
| route-pause-lifecycle-audit | tools → control |

**12 novih pokušaja, najviše 54 HTTP zahteva**, serijski, bez retry-a.
Odredište je kompanijski `http://192.168.30.62:8080/v1/chat/completions`,
model `unsloth/Qwen3.8-27B-NVFP4`. Kontrola ima jedan zahtev bez alata;
tools najviše osam zahteva i 20 governor poziva, najviše osam istog alata.
`reuse_read_context=false`. Ukupno najviše 120 governor poziva.

Šalju se zamrznuti task promptovi, zajednički početni produkcioni kontekst,
protokolske poruke, tool šeme i istorija. Tools dobija novu poruku o budžetu
i sme dodatno čitati samo isti manifest od **865 produkcionih fajlova**.
Svaki završni zahtev dobija sve prethodne rezultate, uključujući poruke o
preskočenim pozivima. Evaluator činjenice, ocene, test/SQL izvori i dopuna
referenci nisu model payload.

Ostaju limiti 360 s po pokušaju, 32.768 izlaznih tokena po zahtevu,
1 MiB po zahtevu, 4 MiB kumulativnih zahteva, 2 MiB po odgovoru,
128 KiB po tool rezultatu i prag nastavka 524.288 prijavljenih API tokena.
Nominalni zbir attempt budžeta je 72 minuta plus lokalni overhead.
Rezervacija završnog koraka ne rezerviše dodatne tokene, bajtove ili vreme.

Solar ostaje read-only na `6574cd7c7bc06782aca6427982f6bccce65df740`;
nema njegovog write/build/test rada, proširenja indeksa ili named verification.
Ne postoje novi health probe, model odgovor ili ocena. Commit/push/PR nisu deo opsega.

**Novo odobrenje je obavezno prema [promptu 29](../../../29-next-session-prompt.md):**
„Pre slanja modelskih zahteva potrebno je zasebno odobrenje tog novog opsega.“
Prethodno odobrenje odnosilo se na već završene pokušaje. Ovo nije skill
ograničenje niti automatsko odbijanje pristupa endpoint-u.

## Ulazi i provera

Svi kontrolni request bajtovi, zadaci, redosled, početni izvori, konfiguracija
i limiti preuzeti su bez promene iz ranijeg paketa. Jedina promena početnog
tools JSON-a jeste dodatna budžetska poruka. Retrieval nije ponavljan.
**Svih šest pitanja sada je prethodno mereno.** Istorijske cohort oznake u
`tasks.json` služe poreklu; oznaka `fresh` ne znači nov, neviđen zadatak u ovom skupu.
Početni role kontekst ostaje frontend-only; ne dopunjava se naknadno.

- [Freeze](freeze.json), [paket](package.json) i [readiness](readiness.json)
  vezuju nove request/implementation hash-eve, protokol, raspored i dokaze provere.
- [Validacija](validation.json) proverava tačne kontrole, izolaciju promene,
  izvore i očuvanje prethodnih artefakata; [preflight](preflight.json) potvrđuje
  12 nezapočetih pokušaja i granicu od 54 zahteva.
- [Trace validacija](trace-validation.json) koristi simulirani transport i
  stvarnu petlju/governor. Ne predstavlja live rezultat.
- [Arhiva kandidata](candidate-code.zip) i [manifest](candidate-code-manifest.json)
  čuvaju source, scripts, tests/fixtures i dependency fajlove pre merenja.
- [Protokol](protocol.md), [reference](expected-facts.json) i
  [dopuna referenci](reference-clarifications.md) zamrznuti su pre novih odgovora.

Puni zahtevi su u `.smc/experiments/solar-tool-quality-budget-20261006-v1/frozen/`.
`authorization-request.json` je neodobren predlog; `authorization.json` ne postoji.
Stari paket i njegov freeze nisu ažurirani; odbijanje novog koda je očekivano.

```powershell
uv run --no-sync python scripts/run_tool_quality_experiment.py check --package docs/benchmarks/solar-tool-loop/quality-six-budget-20261006
```

Tek nakon korisnikovog odobrenja ovog opsega, zabeležiti ga lokalno uz
package/schedule/freeze hash-eve i napraviti odgovarajući `authorization.json`.
Tada je komanda za ceo raspored:

```powershell
uv run --no-sync python scripts/run_tool_quality_experiment.py run --package docs/benchmarks/solar-tool-loop/quality-six-budget-20261006 --authorization .smc/experiments/solar-tool-quality-budget-20261006-v1/authorization.json
```

Preflight odbija promene zamrznutih fajlova; runner odbija već započet skup.
Ne regenerisati hash-eve, ne brisati execution marker i ne ponavljati pokušaje.
Posle izvršavanja proveriti tragove, konačne source tvrdnje i svih pet AI
rubričkih ocena po zadatku. Transportni sažetak nije konačna evaluacija.


IP adresa servera je po korisnikovoj poruci promenjena sa `192.168.30.64` na `192.168.30.62`. Novi freeze koristi novu adresu; istorijski paketi i Solar konfiguracija ostaju sačuvani. Request payload, model ID i limiti ostaju isti. Identitet težina i serving stanje nisu nezavisno potvrđeni.
