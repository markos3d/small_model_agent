# Pripremljen opseg v3 provere referenci

Status: **offline pripremljeno; nije odobreno niti izvršeno**. Izmena i provere su
završene. Ovaj dokument čini eventualni naredni poziv konkretnim; ne predstavlja
preporuku da se opcija uključi podrazumevano. Offline ušteda je samo 1,61% na v2
putanji, a razumevanje referenci od strane modela ostaje neprovereno.

Ako se odobri, izvršiti jedan par `threshold-inheritance-audit`, prvo tools pa
control, bez retry-a ili drugih zadataka:

- `POST http://192.168.30.64:8080/v1/chat/completions`, model
  `unsloth/Qwen3.8-27B-NVFP4`, ranije potvrđen kompanijski endpoint.
- Paket `.smc/experiments/solar-tool-loop-20260909-v3/`, [freeze](freeze-v3.json)
  SHA-256 `f1803b60cd807227647e50ebbedde14fdaa3324e7773bfd39af2585fa4ba11de`.
- Isti početni tools/control task sadržaji kao v2, sa njihovim hash-evima u freeze-u;
  isti vlasnički Solar kontekst, task i 865 dozvoljenih izvora na HEAD-u
  `6574cd7c7bc06782aca6427982f6bccce65df740` u `C:/workspace/qwen-worktree`.
- Dinamički rezultat čitanja može biti referenca na identične linije iz ranije
  poruke. Izvorni sadržaj ostaje u prethodnoj poruci i lokalnom tragu. Ostali alati
  šalju iste vrste putanja, isečaka, simbola i veza. Nema novih izvora ili write alata.
- Do 8 modelskih tools zahteva, 20 tool poziva i 1 kontrolni zahtev; 360 s po
  varijanti i najviše 360.000 ms po HTTP zahtevu, ograničeno preostalim vremenom.
  Temperature 0, thinking true, max_tokens 32.768. Ostali neizmenjeni bajt/token
  limiti su u freeze-u. Nema Solar test/build operacija.
- Sačuvati nove `run-tools-threshold-inheritance/` i
  `run-control-threshold-inheritance/` direktorijume u v3 paketu; ne menjati v1/v2
  zahteve, odgovore, timeout dokaze ili ocene.

Pre ocenjivanja primeniti istih pet kriterijuma 0–4 iz AI protokola. Pored enabled,
numeric, ruleId, deletion/default i display semantike proveriti da li model koristi
reference, ponavlja isto čitanje zbog reference ili pogrešno prijavljuje odsustvo
dokaza. Zabeležiti i ranije greške o scan/re-raise uslovima. Broj poziva, vreme,
API usage i tačni bajtovi odvojeni su od kvaliteta. Oznake su poznate evaluatoru,
redosled nije randomizovan, pa jedan par ne dokazuje uzročni efekat.

Prethodna odobrenja v1/v2 odnose se na već završene konkretne parove i freeze-ove.
`authorization-request.json` u v3 paketu je neaktivni predlog. Nakon zasebne
konkretne potvrde sačuvati njeno poreklo i authorization.json vezan za ovaj freeze.

Komande za taj odobreni korak:

```powershell
uv run --no-sync python scripts/experimental_tool_loop.py run --frozen .smc/experiments/solar-tool-loop-20260909-v3 --task threshold-inheritance-audit --mode tools --authorization .smc/experiments/solar-tool-loop-20260909-v3/authorization.json --output .smc/experiments/solar-tool-loop-20260909-v3/run-tools-threshold-inheritance
uv run --no-sync python scripts/experimental_tool_loop.py run --frozen .smc/experiments/solar-tool-loop-20260909-v3 --task threshold-inheritance-audit --mode control --authorization .smc/experiments/solar-tool-loop-20260909-v3/authorization.json --output .smc/experiments/solar-tool-loop-20260909-v3/run-control-threshold-inheritance
```
