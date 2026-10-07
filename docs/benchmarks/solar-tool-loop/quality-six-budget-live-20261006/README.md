# Rezultat merenja sa rezervisanim završnim korakom

Merenje je izvršeno 6. oktobra; evaluacija završena 7. oktobra 2026. Svih 12 pokušaja je izvršeno jednom, bez retry-a.

**Tools: 5/6 konačnih odgovora; kontrola: 6/6.** Prethodni tools rezultat bio je 1/6. To je poboljšanje završavanja, ali ne dokazuje opštu prednost kvaliteta niti uzročni efekat samo ove popravke.

Tools je potrošio 1.484.708 prijavljenih API tokena naspram 260.341 za kontrolu (**5,70×**), uz 1.052,77 s naspram 620,41 s (**1,70×**). Ukupno 40 HTTP zahteva, ispod odobrenog maksimuma 54. API tokeni uključuju ponovljeni kontekst i izlaz; nisu nezavisno serving-template prebrojavanje.

## Poređenje kvaliteta

Opisne AI ocene: correctness, coverage, grounding, feasibility, risk_awareness; svaka 0–4. Nema ljudskih ocena ili statističkog dokaza. Nedostajući odgovor ima null, ne nulu.

| Zadatak | Kontrola /20 | Tools /20 | Glavni nalaz |
| --- | ---: | ---: | --- |
| [threshold-inheritance-audit](threshold-inheritance-audit.md) | 17 | 14 | Oba rešavaju nasleđivanje; oba imaju greške u test-planu. |
| [availability-window-audit](availability-window-audit.md) | 18 | 16 | Oba razumeju SQL; tools pogrešno locira +1 dan transformaciju. |
| [threshold-write-failure-state](threshold-write-failure-state.md) | 11 | 13 | Tools nalazi postojeći toast obrazac; oba nepotpuno rešavaju konkurentne operacije. |
| [weather-forecast-history-audit](weather-forecast-history-audit.md) | 13 | 16 | Oba previše garantuju closed-history zaštitu; kontrola dodaje pogrešnu timezone garanciju. |
| [role-privilege-refresh-audit](role-privilege-refresh-audit.md) | 14 | — | Kontrola priznaje nedostajući backend; tools nema konačan odgovor. |
| [route-pause-lifecycle-audit](route-pause-lifecycle-audit.md) | 8 | 15 | Tools nalazi postojeću paused podršku; kontrola je pogrešno proglašava nepostojećom. |

Na pet parova sa oba odgovora tools ima višu opisnu ocenu u tri, nižu u dva. Šesti tools pokušaj nije dao odgovor. To nije osnova za tvrdnju da je skuplja tools varijanta opšte bolja.

## Šta je konkretno napredovalo

- Rezervisani završni korak je zaista poslat u pokušajima 2 i 10; drugi je dobio prazan odgovor. Ostali tools pokušaji završili su ranije.
- Nema završetaka zbog ukupnog/per-tool broja poziva u ovom skupu. Broj preskočenih poziva prikazan je u completion.json; audit proverava njihov odvojen obračun.
- Svi tragovi čuvaju prethodne tool rezultate; provereni su početni wire bajtovi, odgovori, usage, source linije i poreklo odobrenja.

## Preostali neuspeh

Role tools pokušaj: osmi zahtev sa tool_choice=none dobio je finish_reason=stop, ali content je samo whitespace i nema tool_calls. Runner ga je ispravno odbio kao unsupported_protocol. Interno rezonovanje nije predstavljeno kao odgovor niti ocenjivano. Nije bilo retry-a.

## Odluka i sledeći praktičan korak

Završiti ovu implementacionu iteraciju. Ne preporučujem opštu podrazumevanu upotrebu tools petlje na osnovu ovog skupa: skuplja je, a kvalitet ostaje mešovit. Najbolji dokaz koristi je pronalaženje ključnih fajlova koji nedostaju početnom kontekstu (route zadatak).

Sledeća provera treba da bude jedan stvaran mali korisnički zadatak i pregled upotrebljivog diff-a, uz merenje vremena do prihvatljivog rezultata. To je preporuka, nije započet novi run ili proširenje odobrenja. Prvo treba odabrati konkretan zadatak. Bez novog benchmark okvira, retraining-a ili povećanja limita.

## Trošak i izvršavanje

| Varijanta | Odgovori | HTTP | Tool pozivi | API tokeni | Sekunde |
| --- | ---: | ---: | ---: | ---: | ---: |
| control | 6/6 | 6 | 0 | 260341 | 620.41 |
| tools | 5/6 | 34 | 78 | 1484708 | 1052.77 |

## Ograničenja i dokazi

Provereno je 641 neizmenjenih prethodnih artefakata i 34 zamrznutih evaluator izvora. Solar izvorni kod nije menjan, build/test nije pokretan. Merenje koristi novu IP adresu 192.168.30.62.

Server fingerprint: ['vllm-0.29.0-tp2-fd783108']. Prethodni skup je prijavljivao vllm-0.29.0-127f7e9e; novi runtime je drugačiji. Isti model ID ne potvrđuje istu reviziju težina. Pre/posle poređenje zato nije kontrolisan uzročni eksperiment.

Poslednja puna implementaciona provera: 1.850 prolaza i 15 Windows symlink preskakanja. U ovoj fazi izvršene su provere merenja i izveštaja; runner nije menjan.

[Mašinske ocene](ai-scores.json), [validacija tragova](validation.json), [završna provera](completion.json), [zamrznuti protokol](../quality-six-budget-20261006/protocol.md).
