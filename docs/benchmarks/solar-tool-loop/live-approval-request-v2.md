# Predlog jednog novog live para — v2

Status: **pripremljeno, nije izvršeno niti odobreno**. Offline implementacija,
evaluacija i kompletne provere su završene. Prethodno izričito odobrenje pokrilo je
jedan već završen v1 par, sa drugim freeze hash-em; zato ovaj novi par traži
zasebnu potvrdu. U ovoj sesiji nije pokušano novo live izvršavanje niti je za njega
dobijeno novo automatsko odbijanje.

Predlog: jedan par `threshold-inheritance-audit`, prvo tools v2 pa bajt-identična
kontrola bez alata. Porediti ga i sa sačuvanim istorijskim v1 parom. Nijedan drugi
task, ponavljanje ili retry nije deo opsega.

- Endpoint: `POST http://192.168.30.64:8080/v1/chat/completions`, kompanijski server
  prema ranijoj potvrdi korisnika; model `unsloth/Qwen3.8-27B-NVFP4`.
- [Freeze v2](freeze-v2.json), SHA-256
  `e9e766b853772cfaab0facb45bacc237e55b9c0583ce993890ca244c3a5e5d62`.
- Paket `.smc/experiments/solar-tool-loop-20260909-v2/`, tačni početni
  `tools-threshold-inheritance-audit.json` i `control-threshold-inheritance-audit.json`;
  njihovi SHA-256 su u freeze-u. Sadrže vlasnički Solar kontekst i originalni task.
- Solar root `C:/workspace/qwen-worktree`, HEAD
  `6574cd7c7bc06782aca6427982f6bccce65df740`; isti manifest 865 dozvoljenih fajlova,
  canonical SHA-256 `c2645848669d1660c7110d2eebe7a7e0a42aa02097fb5abea4f443811c71d319`.
- Dinamički sadržaj: putanje, isečci, simboli i veze iz tog skupa, do 20 read-only
  poziva; svaka naredna poruka prenosi prethodnu istoriju. Scope metapodaci su novi.
  Nema Solar write/build/test alata ili proširenja skupa na testove/migracije.
- Do 8 modelskih zahteva sa alatima i 1 kontrolni; po varijanti ukupno 360 s prema
  kooperativnim pravilima runtime-a, HTTP timeout najviše 360.000 ms i ograničen
  preostalim vremenom. Temperature 0, thinking uključen, max output 32.768 tokena.
- Ostali isti limiti: 8 poziva istog alata, 2 identična poziva, 131.072 bajta po
  tool rezultatu, 1.048.576 bajtova po zahtevu, 4.194.304 ukupnih request bajtova,
  2.097.152 response bajta i 524.288 kumulativnih API tokena uz proveru posle odgovora.
- Čuvanje tačnih novih tragova u `run-tools-threshold-inheritance/` i
  `run-control-threshold-inheritance/` unutar v2 paketa, sa run metapodacima,
  events, result i izvezenim odgovorom. Stari artefakti ostaju neizmenjeni.

Svrha je proveriti da li precizniji opis opsega smanjuje ponavljanje nedostupnih
pretraga i pogrešne tvrdnje o novim test fajlovima, uz očuvanu tačnost osnovnog
odgovora. Pratiti svih pet kriterijuma iz AI protokola; posebno evidentirati
grounding greške, prazne pozive i ispravnu upotrebu novog sadržaja. Broj poziva,
dužina, vreme i API usage ostaju odvojeni od ocena. Kontrola ponavlja iste bajtove
da bi se videla i varijacija njenog odgovora. Oznake ostaju poznate evaluatoru,
redosled nije randomizovan, a jedan par ne izoluje uzrok promene kvaliteta.

Operacija šalje gore opisani vlasnički sadržaj istom kompanijskom endpoint-u.
Svi freeze/source hash-evi proveravaju se pre slanja. `authorization-request.json`
je samo predlog; nakon konkretne potvrde korisnika treba sačuvati potvrdu i njeno
poreklo, vezane za ovaj hash i samo ovaj par.

Po dobijanju potvrde, izvršne komande su:

```powershell
uv run --no-sync python scripts/experimental_tool_loop.py run --frozen .smc/experiments/solar-tool-loop-20260909-v2 --task threshold-inheritance-audit --mode tools --authorization .smc/experiments/solar-tool-loop-20260909-v2/authorization.json --output .smc/experiments/solar-tool-loop-20260909-v2/run-tools-threshold-inheritance
uv run --no-sync python scripts/experimental_tool_loop.py run --frozen .smc/experiments/solar-tool-loop-20260909-v2 --task threshold-inheritance-audit --mode control --authorization .smc/experiments/solar-tool-loop-20260909-v2/authorization.json --output .smc/experiments/solar-tool-loop-20260909-v2/run-control-threshold-inheritance
```
