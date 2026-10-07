# Rezervisan završni odgovor — 2026-09-22

Nastavak [beleške 27](27-next-session-prompt.md) implementira offline kandidat
posle [šest uparenih live zadataka](benchmarks/solar-tool-loop/quality-six-live-20260921/README.md).
Raniji rezultat ostaje 6/6 odgovora za kontrolu i 1/6 za tools; novi kandidat
još nije meren na modelu. Nema novih ocena kvaliteta.

## Ponašanje kandidata

`experimental_repository_tool_loop_v2` rezerviše poslednji dozvoljeni modelski
zahtev za konačan odgovor. Uz `max_steps=8`, osmi zahtev ima `tool_choice=none`.
Uz jedan dozvoljeni zahtev, odmah se traži odgovor iz početnog konteksta.
Runner odbija tool pozive koje model ipak vrati u završnom koraku.

Tools zahtevi dobijaju posebnu sistemsku poruku sa brojem preostalih modelskih
zahteva (uključujući tekući), ukupnih tool poziva i poziva svakog vidljivog alata.
Poruka se osvežava na istom mestu; izvorni kontekst, korisnički zadatak i već
primljeni tool rezultati ostaju sačuvani. Početni tools wire format je zato nov;
kontrolni zahtev ostaje nepromenjen. Freeze rekonstrukcija početnog zahteva
je idempotentna, a već zamrznuti bajtovi šalju se tačno kako su sačuvani.

Kada je dostignut ukupan limit ili limit bilo kog korišćenog alata, sledeći
zahtev traži odgovor. Politika je namerno konzervativna: završava istraživanje
i kada drugi alati još imaju preostale pozive. Limiti nisu povećani.

Ako batch zahteva više poziva nego što je preostalo, dozvoljeni početak prolazi
kroz governor. Prvi poziv koji bi prekoračio broj poziva i ostatak batch-a dobijaju
uparene tool poruke sa `executed=false` i razlogom. Nijedan njihov handler se
ne pokreće. Sledeći, završni modelski zahtev dobija i poslednji uspešan rezultat
i sve te poruke, bez otvorenih tool-call ID-eva. Preskočeni pozivi se beleže kao
`tool_call_skipped`; nisu deo `calls` ili governor tragova. Njihov `tool_result`
ima `governor_trace=null`. `finalization` beleži razlog prelaza na odgovor.

Governor izlaže read-only stanje broja poziva i proveru vidljivosti/šeme bez
izvršavanja. Ta provera ne potvrđuje postojanje, dozvoljenost putanje ili hash
izvora preskočenog poziva, niti se takav poziv prikazuje kao uspeh. Stvarno
izvršavanje i dalje mora proći kroz `governor.call` i postojeće source zaštite.

## Granice oporavka

Prelaz na odgovor služi iscrpljenju ukupnog/per-tool broja poziva i rezervaciji
poslednjeg koraka. Ne hvata proizvoljne governor greške kao signal za oporavak.
Nevalidna šema ili nedozvoljen alat u preskočenom repu takođe zaustavljaju
pokušaj; JSON i ID validacija celog batch-a prethode izvršavanju.

Promenjen ili nedostupan izvor, nedozvoljena izvršena putanja, identično ili
naizmenično ponavljanje, prevelik rezultat, phase timeout, nevalidan usage,
transportna i protokolska greška ostaju terminalni. Neuspešan završni zahtev
ne dobija retry ili zamenski odgovor.

Postojeće provere vremena, veličine konteksta/zahteva/odgovora i prijavljenih
API tokena važe i za završni korak. Rezervacija koraka ne rezerviše dodatne
bajtove, tokene ili vreme i ne garantuje završetak ako oni ranije nestanu.
API usage se i dalje saznaje nakon odgovora servera; ova promena ne uvodi
nezavisno prebrojavanje budućeg prompta niti garantuje server-side token cap.
`reuse_read_context` ostaje isključen po podrazumevanim postavkama; njegove
reference i dalje prolaze kroz governor i troše pozive.

## Reprodukcija prethodne verzije

Pre izmene koda sačuvana je
[arhiva prethodne implementacije](benchmarks/solar-tool-loop/budget-finalization-v1/measured-code-20260922.zip)
sa 743 source/script/test/fixture i dependency fajla.
[Manifest](benchmarks/solar-tool-loop/budget-finalization-v1/measured-code-manifest.json)
vezuje arhivu, svaki fajl i originalni freeze. Svih 14 direktno zamrznutih
implementacionih fajlova provereno je pre izmene. Arhiva sadrži i neizmenjene
test fixture fajlove potrebne za reprodukciju.

Za reprodukciju raspakovati arhivu u zaseban direktorijum i koristiti njen
`pyproject.toml`/`uv.lock`; ne prepisivati aktivni workspace. Stari live tragovi,
odobrenja, freeze, reference i ocene ostaju na originalnim putanjama.
Originalni live preflight treba da odbije novi kod zbog promenjenih hash-eva.
Ne ažurirati stare hash-eve da bi prihvatili ovaj kandidat.

## Provere i sledeći korak

Regresioni testovi koriste simulirani transport i stvarni runner/governor.
Obuhvataju rezervaciju koraka, tačne podrazumevane limite 8/20/8, predug i
mešovit batch, uparivanje ID-eva, poslednji prosleđeni dokaz, tačne wire bajtove,
evidenciju potrošnje, source/protocol greške i postojeće hard limite.
Početna reprodukcija imala je pet očekivanih padova pre izmene implementacije.

Kompletna provera `uv run --no-sync python scripts/check.py` prolazi: lint,
formatiranje 744 fajla, strogi mypy nad 337 source fajlova, oba import ugovora
i **1.827 testova** za 114,32 s pytest vremena. **15 testova je preskočeno**
zbog Windows symlink dozvola. Dodato je 25 regresionih slučajeva.
[Log](../.smc/budget-finalization-check-20260922.log) čuva kompletan rezultat.

[Validacija kandidata](benchmarks/solar-tool-loop/budget-finalization-v1/validation.json)
potvrđuje svih 346 implementacionih hash-eva starog paketa u arhivi, 32 neizmenjena
fajla originalnog paketa i 36 neizmenjenih run/events/result fajlova za 12 pokušaja.
Stari preflight sada očekivano odbija kandidat sa
`frozen_file_changed: src/smc/application/experimental_tool_runner.py`.

Sledeći empirijski korak je priprema zasebnog freeze-a i konkretnog opsega za
novo live merenje. Postojeće odobrenje pokrivalo je samo 12 već završenih pokušaja.
Offline uspeh potvrđuje upravljanje petljom; ne dokazuje kvalitet budućeg
modelskog odgovora. Solar ostaje read-only; commit/push/PR nisu rađeni.
