# Nastavak posle pripreme kandidata — 2026-10-06

Korisnik je tražio nastavak i javio da Qwen server sada ima IP `192.168.30.62`.
Pročitane su beleške 28–29 i dovršena zasebna offline priprema.

Novi paket je [quality-six-budget-20261006](benchmarks/solar-tool-loop/quality-six-budget-20261006/README.md).
Koristi `http://192.168.30.62:8080` i `unsloth/Qwen3.8-27B-NVFP4`.
Freeze: `712a5049b35cb55b130569852177eed6f73bf2a65e321a4a8a80298bcfe6a7e9`.
Paket: `75d741ac39640680faab04f10c98691e42742646b5e9a748e23c81d09b21258d`.

Pripremna skripta prima eksplicitan `--base-url`; validacija dozvoljava samo
tu deklarisanu promenu endpointa, uz ranije implementiranu budžetsku poruku.
Model, timeout, generacione postavke, izvori, kontrolni payload i limiti ostaju isti.
Novi testovi proveravaju i odbijanje nedozvoljene promene endpoint konfiguracije.

`uv run --no-sync python scripts/check.py` prolazi: **1.850 testova**, 15 Windows
symlink preskakanja, lint/format/mypy i oba import ugovora.
Log: `.smc/budget-candidate-check-20261006.log`; pytest vreme 106,92 s.
Simulirani tragovi potvrđuju dva izvršena i dva preskočena poziva, sva četiri
rezultata u završnom zahtevu, i tačan obračun pri uspehu i transportnoj grešci.

Priprema potvrđuje 601 neizmenjen istorijski artefakt, 865 neizmenjenih izvora
i arhivu 747 fajlova kandidata. Offline preflight prolazi: 12 nezapočetih
pokušaja, najviše 54 HTTP zahteva. Model nije pozivan; dostupnost nove adrese,
serving stanje i identitet težina nisu provereni. Nema novih ocena kvaliteta.

Solar `C:/workspace/qwen-worktree` ostaje read-only na prethodnoj reviziji.
Njegov `.smc/config.yaml` još sadrži istorijsku adresu `.64`, jer njegov hash
pripada izvornom eksperimentu. Novi eksperiment uzima endpoint iz svog novog
freeze-a, pa taj config ne određuje njegov mrežni cilj. Dokumentacioni primeri
u vodiču 15 i manualu 21 koriste `.62`. Stari freeze i rezultati nisu prepisani.

Sledeći korak je konkretno odobrenje novog live opsega prema belešci 29:
šest zadataka × control/tools, 12 pokušaja, do 54 zahteva na `.62:8080`, uz
dinamička read-only čitanja iz zamrznutog manifesta. `authorization-request.json`
je pripremljen u `.smc/experiments/solar-tool-quality-budget-20261006-v1/`;
`authorization.json` nije napravljen. Posle odobrenja sačuvati njegovo poreklo,
izvršiti raspored i proveriti tragove i kvalitet prema zamrznutom protokolu.
Ne regenerisati paket ili hash-eve. Commit/push/PR nisu rađeni.
