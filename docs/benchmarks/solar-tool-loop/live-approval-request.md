# Konkretan zahtev i naknadno live odobrenje

Automatska kontrola odobrenja prvobitno je odbila pokretanje live probe pre kreiranja procesa.
Navela je da opšte korisničko odobrenje ne identifikuje dovoljno konkretno osetljivi
payload i privatni endpoint. Nije bilo prenosa podataka, modelskog odgovora ili
timeout-a u tom pokušaju. Nije pokušano zaobilaženje odbijanja.

Predložena operacija je **jedan par** za `threshold-inheritance-audit`: prvo varijanta
sa alatima, zatim neizmenjena kontrola bez alata. Ostala dva zadatka ostaju zamrznuta
za kasnije; nisu deo ovog konkretnog predloženog pokretanja.

- Destinacija: `POST http://192.168.30.64:8080/v1/chat/completions`.
- Model: `unsloth/Qwen3.8-27B-NVFP4`; identitet weights revizije ostaje deployment obaveza.
- Freeze: [freeze.json](freeze.json), SHA-256
  `944c15a6484834a53e96f517340894a6ff959254b08a4e34c7411a77f9a99aef`.
- Lokalni paket: `.smc/experiments/solar-tool-loop-20260909-v1/`.
- Početni payload-i: `tools-threshold-inheritance-audit.json` i
  `control-threshold-inheritance-audit.json`, sa hash-evima u freeze-u. Sadrže
  postojeći linked kontekst i originalni zadatak; varijanta sa alatima dodatno
  sadrži tačne šeme i prilagođenu instrukciju izvršavanja.
- Dinamički payload: rezultati najviše 20 read-only poziva nad zamrznutim skupom
  **865 podobnih produkcionih Solar fajlova**, uz putanje, isečke, simbole i veze.
  Svaka naredna poruka sadrži prethodnu istoriju. Tačne putanje i hash-evi su u
  lokalnom `source-manifest.json`; hash tog manifesta po kanonskom JSON kodiranju je
  `c2645848669d1660c7110d2eebe7a7e0a42aa02097fb5abea4f443811c71d319`.
- Odobreni root: `C:/workspace/qwen-worktree`; revizija
  `6574cd7c7bc06782aca6427982f6bccce65df740`. Nema write alata ili Solar test/build operacija.
- Najviše osam modelskih zahteva sa alatima i jedan kontrolni zahtev; svaka
  varijanta najviše 360 sekundi po pravilima opisanim u izveštaju. Nema retry-a.
- Tačni zahtevi/odgovori i rezultati čuvaju se u dva nova lokalna `run-*` direktorijuma.
  Stari eksperimenti i ocene ostaju nepromenjeni.

Rizik koji odobrenje pokriva jeste slanje navedenog vlasničkog izvornog sadržaja
tom serveru. Pre slanja se ponovo proveravaju svi zamrznuti hash-evi. Pripremljeni
`authorization-request.json` je predlog potvrde ovog opsega, **nije dokaz odobrenog
live izvršavanja**. Posle izričitog korisničkog odobrenja može se sačuvati zaseban
`authorization.json`.

## Naknadno izričito odobrenje

Korisnik je na ovaj konkretan zahtev odgovorio: „odobravam, to su qwen lokalni modeli
na kompanijskom serveru“. Time je odobren gore opisani par, endpoint i opseg podataka.
Ponovo su provereni freeze, svih šest početnih zahteva i svih 14 implementacionih
hash-eva, pa je sačuvan zaseban `authorization.json` uz tačnu poruku i opseg u
`authorization-provenance.json`. Prethodni `authorization-request.json` ostaje
sačuvan kao predlog. Automatska kontrola je prihvatila pokretanje sa novim izričitim
odobrenjem. Stvarni koraci i ishodi opisani su u [live izveštaju](live-results.md).
