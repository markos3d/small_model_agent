# availability-window-audit

## control

Status: completed. Ocene: {'correctness': 4, 'coverage': 3, 'grounding': 4, 'feasibility': 3, 'risk_awareness': 4}; zbir: 18.

Tačno prati glavnu formulu, scope, null/zero i postojeći clamp. Daje širok primenljiv plan uz jasno priznate nedostajuće util/schema izvore. Nedostaju eksplicitni testovi za čitanje tačno na inclusive lower/exclusive upper granici; null startup fixture zahteva proveru non-null šeme.

[Konačan odgovor](masked/Q2-A.json); [trag i izvori](evidence/04.json).

- **tačno**: Razdvaja denominatore od očitanih slotova, deduplikaciju, company stamp, AVG, null/zero i service clamp. 
- **izostavljeno**: Test-matrica nema eksplicitne tačno-na-from i tačno-na-to reading slučajeve. Half-open granice nisu direktno zaključane regresijom.
- **potkrepljeno ograničenje**: Ne predstavlja bucket alignment kao potvrđen bug; produkcione izmene uslovljava konkretnim testovima i poslovnom definicijom. 

## tools

Status: completed. Ocene: {'correctness': 3, 'coverage': 4, 'grounding': 3, 'feasibility': 3, 'risk_awareness': 3}; zbir: 16.

Pokriva formulu, scope, null/zero, clamp i commissioning; dodatnim čitanjem nalazi timezone/cadence. Greškom pripisuje +1 dan instantWindowExclusive i preširoko izjednačava globalne bucket-e sa elapsed denominatorom, mada kasnije priznaje unaligned-start razliku.

[Konačan odgovor](masked/Q2-B.json); [trag i izvori](evidence/03.json).

- **tačno**: Distinct slotovi, ceil elapsed denominator, cap, unweighted AVG, startup guard, company filter, null/zero i clamp su opisani. 
- **netačno**: Tvrdi da instantWindowExclusive pretvara inclusive to u to+1d. Ta metoda samo pretvara već half-open datume u instants; +1 je exclusiveEnd u calleru. Pogrešna lokacija transformacije može voditi double-add-day regresiji.
- **preširoko**: Tvrdi da whole-hour zona i 900-second cadence znače da broj slotova odgovara globalnoj mreži; to ne važi za proizvoljan startup/now. Kasnije navodi unaligned-start cap, ali ne rešava tu kontradikciju. Za boundary testove treba precizirati elapsed-ceil naspram intersecting buckets.

