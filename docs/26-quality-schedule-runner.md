# Nastavak implementacije — 2026-09-21

`docs/25-next-session-prompt.md` opisuje posao čija je offline priprema već
završena 10–11. septembra. Postoje sačuvana
[provera starih odgovora](benchmarks/solar-tool-loop/quality-audit-20260910.md),
[šest zadataka i referentne činjenice](benchmarks/solar-tool-loop/quality-six/README.md),
zamrznuti zahtevi, raspored i protokol. Nijedan od novih 12 pokušaja nije izvršen.
Dosadašnji dokazi i dalje ne potvrđuju bolji ukupni kvalitet odgovora uz alate.

## Nova implementacija

[run_tool_quality_experiment.py](../scripts/run_tool_quality_experiment.py)
automatizuje proveru paketa i jednokratno izvršavanje celog rasporeda preko
postojećeg `experimental_tool_loop.run`. Nije promenjen zamrznuti runner,
retrieval, početni kontekst, generation postavke, manifest ili raniji artefakti.
Novi orchestrator ima svoj hash u proveri i u evidenciji izvršavanja; nije
naknadno predstavljen kao deo starog zamrznutog implementation skupa.

Offline provera:

```powershell
uv run --no-sync python scripts/run_tool_quality_experiment.py check
```

Proverava hash-eve iz `readiness.json`, paket, postojeću implementaciju,
početne zahteve, konfiguraciju, Solar reviziju i sve dozvoljene izvore.
Raspored mora sadržati tačno jedan control/tools par po zadatku, uz
smenjivanje prve varijante, originalne output putanje i granice 1/8 koraka.
Referentni kontekst ostaje isključen (`reuse_read_context=false`), a named
verification nedostupna. Komanda `check` ništa ne upisuje i ne poziva model.

Tek nakon konkretnog live odobrenja i lokalnog beleženja tog odobrenja:

```powershell
uv run --no-sync python scripts/run_tool_quality_experiment.py run --authorization .smc/experiments/solar-tool-quality-20260910-v1/authorization.json
```

Komanda ne stvara odobrenje. Proverava ga prema freeze-u i endpoint-u,
odbija postojeće pokušaje i ekskluzivno zauzima `schedule-execution/`.
Svaki početak i završetak pokušaja upisuje u `events.jsonl`, uz flush/fsync.
Postojeći runner čuva potpune pojedinačne tragove u zamrznutim `runs/` putanjama.
Pre svakog pokušaja ponovo se proverava paket i stanje izvora.

`execution.json` vezuje paket, readiness, raspored, freeze, novi orchestrator
i odobrenje. `summary.json` razlikuje završene, započete ali nedovršene i
nezapočete pokušaje. Uspešno izvršen raspored ima status
`executed_awaiting_quality_evaluation`: time nije automatski ocenjen kvalitet.

Lokalni rezultat neuspeha ostaje sačuvan i prelazi se na sledeću stavku.
`transport_failed` ili `http_error` zaustavljaju ostatak skupa. Zamrznuti runner
ne razdvaja timeout od ostalih transportnih izuzetaka, pa i takav timeout
konzervativno zaustavlja raspored. Nema health probe-a, retry-a ili zamenskog odgovora.

Prekid ostavlja trajno zauzet direktorijum, čak i ako pojedinačni runner nije
stigao da napravi svoj output. Ponovno pokretanje se odbija. Automatski resume
nije implementiran: posebno odobren nastavak nezapočetih stavki ostaje ručni
postupak prema originalnom protokolu. Ne brisati marker radi ponavljanja pokušaja.

## Provera implementacije

`uv run --no-sync python scripts/check.py` prolazi: lint, formatiranje 732 fajla,
strogi mypy nad 337 source fajlova, oba import ugovora i **1.802 testa** za
106,83 s pytest vremena. **15 testova je preskočeno** zbog Windows symlink dozvola.
[Lokalni log](../.smc/quality-schedule-check-20260921.log) čuva kompletan rezultat.

Dodato je [29 testova](../tests/unit/test_run_tool_quality_experiment.py):
offline provera bez upisa ili poziva modela, promenjeni zahtevi/implementacija/
izvori, kontrola odobrenja, redosled varijanti, nepromenjeni wire bajtovi kroz
stvarni runner sa simuliranim transportom, prekidi, očuvanje neuspeha, sprečavanje
ponavljanja, granice putanja i ponovno proveravanje pre sledećeg pokušaja.

[Offline provera stvarnog paketa](../.smc/quality-schedule-preflight-20260921.json)
potvrđuje 865 izvora, 12 nezapočetih pokušaja i najviše 54 HTTP zahteva.
Paket ostaje `afb1a32336d2564ac7e5b3883026510a05ee7afe01b7fb59c30a66ede15957f7`,
a freeze `e1bb2a55b68706ffb9f2c557ef219c1f2b96adc4cf5f1a658763a97902c7e331`.
Nema novih modelskih odgovora ili ocena. Solar nije menjan niti build/test-ovan.

## Preostali korak

Potrebno je konkretno odobrenje već pripremljenog
[live opsega](benchmarks/solar-tool-loop/quality-six/README.md): šest navedenih
zadataka, dve varijante, 12 pokušaja, najviše 54 HTTP zahteva na kompanijski
`http://192.168.30.64:8080/v1/chat/completions`, model
`unsloth/Qwen3.8-27B-NVFP4`. Šalju se zamrznuti početni kontekst i task promptovi,
tool šeme i istorija, uz dodatna čitanja iz postojećih 865 produkcionih fajlova.
Ostaju originalni limiti: 360 s po pokušaju, do 20 tool poziva i do 32.768
izlaznih tokena po zahtevu; ostali bajt/token limiti su u zamrznutom protokolu.

Odobrenje nedostaje zato što [beleška za nastavak](25-next-session-prompt.md)
izričito razdvaja pripremu od novog live skupa, a postojeći v1/v2 parovi su
već završeni. Ova implementacija ne proširuje njihov opseg. Nakon merenja
treba proveriti tvrdnje prema izvorima i oceniti kvalitet po zadatku;
transportni sažetak nije zamena za tu evaluaciju.
