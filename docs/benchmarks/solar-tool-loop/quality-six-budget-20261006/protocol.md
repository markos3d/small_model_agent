# Protokol kandidata sa rezervacijom odgovora

Ovaj novi, neodobren live skup ponavlja svih šest prethodno merenih zadataka
sa novom tools petljom. Primenjuje neizmenjene kriterijume i pravila
[prethodnog protokola](../quality-six/protocol.md), uz sledeće eksplicitne dopune.
Stari protokol je istorijski izvor; opseg ovog skupa je u novom
[README-u](README.md), `schedule.json` i `freeze.json`.

## Poređenje i granice zaključka

Kontrola je bajt-identična ranijoj kontroli, uključujući generacione postavke.
Tools zadržava isti početni kontekst, task prompt, šeme i postojeći GUIDANCE;
dodaje poruku o budžetu, rezervaciju poslednjeg zahteva i konzervativni prelaz
na odgovor pri ukupnom ili per-tool limitu. To je celina eksperimentalnog
tretmana. `reuse_read_context=false`; limiti nisu povećani.

Svi zadaci i prethodni rezultati poznati su pri pripremi kandidata. Tri oznake
`fresh` iz istorijskog `tasks.json` više ne predstavljaju neviđen skup. Prikazati
rezultate pojedinačno i po istorijskom poreklu, bez tvrdnje o generalizaciji.
Novo upareno merenje kontrole i tools petlje je glavno poređenje. Poređenje
novih i starih tools odgovora je opisno: vreme, serving stanje i stohastičnost
nisu kontrolisani samim istim promptom. Nema ponavljanja ili statističkog dokaza.

## Izvršavanje

Tačno 12 serijskih pokušaja iz rasporeda; do 54 HTTP zahteva i 120 governor
poziva. Novi IP istog kompanijskog servera, isti served model, produkcioni izvori i sve granice navedene
su u freeze-u i README-u. Osmi tools zahtev, ili raniji zahtev nakon iscrpljenja
broja poziva, šalje se sa `tool_choice=none`. Model koji ipak traži alate u
tom koraku dobija terminalni `tools_disabled`; nema zamenskog odgovora.

Izvorne/protokolske greške i drugi hard limiti ostaju terminalni. Rezervacija
koraka ne garantuje raspoložive tokene, bajtove ili vreme. `finalization` može
postojati i kada sledeći zahtev blokira lokalni limit; brojati stvarne request
događaje odvojeno. API token prag nije nezavisna serving-template procena.

Nema health probe-a, retry-a, paralelnog izvršavanja, automatskog resume-a ili
menjanja freeze-a. Lokalni neuspeh ostaje sačuvan; transport/http failure ili
preflight greška zaustavljaju ostatak. Eventualni nastavak nezapočetih stavki
traži zasebno odobrenje. Nema Solar write/build/test rada ili novih izvora.

## Tačan obračun tragova

Proveriti originalne `run.json`, `events.jsonl`, `result.json`, izvršni manifest,
odobrenje i freeze hash-eve. [Audit skripta](../../../../scripts/audit_tool_trace.py)
čita lokalni `result.json` i susedni `events.jsonl`, bez mrežnog rada:

```powershell
uv run --no-sync python scripts/audit_tool_trace.py PUTANJA_DO_POKUSAJA/result.json
```

- `tool_call` i `calls` broje governor pokušaje, uključujući odbijene pozive;
  uspeh je samo governor trace sa `reason=completed`.
- `tool_call_skipped` je zaseban broj. Njegov `tool_result` ima
  `governor_trace=null`, `executed=false` i razlog; ne pripisivati mu izvršavanje,
  pročitane izvore ili potrošnju governor poziva.
- Broj svih `tool_result` događaja zato može premašiti `calls`. Svaki ID mora
  imati tačno jedan odgovarajući rezultat pre sledećeg request-a. Svaki poslati
  zahtev mora sadržati sve prethodne tool poruke sa neizmenjenim sadržajem.
- Zasebno navesti nameru finalizacije i stvarno poslati završni zahtev. Njegov
  `tool_choice` mora biti `none`. Završavanje protokola nije dokaz tačnosti.

Na terminalnoj grešci može ostati nezatvoren batch u lokalnom rezultatu;
takvu istoriju ne slati dalje. Audit ne zahteva izmišljene rezultate terminalno
odbijenih, neobrađenih ID-eva. Neizvršen poziv nije dokaz da putanja ne postoji.

## Evaluacija

Pre novih odgovora zamrznuti su `expected-facts.json` i postojeća
`reference-clarifications.md`: weather skip-set nije univerzalna garancija
nepromenjene istorije, a Camel runtime efekti ne dokazuju međukorake DB commit-a.
Te dopune su evaluator-only. Ne ubacivati ih u request ili naknadni retrieval.

Za svaki konačan odgovor proveriti tvrdnje prema source putanjama i redovima,
sa statusom tačno/netačno/nepotkrepljeno/izostavljeno, ozbiljnošću i praktičnom
posledicom. Odvojiti početni dokaz, stvarno izvršeni tool dokaz i evaluator
dokaz. Pribavljen izvor nije dokaz da ga model razume.

Primeniti correctness, coverage, grounding, feasibility i risk_awareness,
svaki 0–4. To su opisne AI ocene, bez ljudskih scoring sheets. Neuspeh bez
konačnog odgovora dobija null ocene; konačan neupotrebljiv zahtev za nedostupnim
alatima dobija nule; delimičan odgovor ocenjuje se po dostavljenom radu.
Maskirani pregled koristi postojeći `review-map.json`; evaluator zna istoriju,
pa pregled nije nezavisno slep. Ne ocenjuje se privatno rezonovanje.

Prikazati završene odgovore, svih pet ocena, dobit/gubitak konkretnih činjenica,
ozbiljne greške i neizmerene pokušaje. Trošak, vreme, usage i bajtovi su
sekundarni; ne izmišljati novčanu cenu. Bolja stopa završavanja sama po sebi
ne potvrđuje bolju tačnost. Ako bolji kvalitet nije potvrđen, reći to direktno.


IP adresa servera je po korisnikovoj poruci promenjena sa `192.168.30.64` na `192.168.30.62`. Novi freeze koristi novu adresu; istorijski paketi i Solar konfiguracija ostaju sačuvani. Request payload, model ID i limiti ostaju isti. Identitet težina i serving stanje nisu nezavisno potvrđeni.
