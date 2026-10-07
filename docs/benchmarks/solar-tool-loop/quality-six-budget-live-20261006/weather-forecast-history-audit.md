# weather-forecast-history-audit

## control

Status: completed. Ocene: {'correctness': 2, 'coverage': 4, 'grounding': 3, 'feasibility': 2, 'risk_awareness': 2}; zbir: 13.

Tačno opisuje glavne grane, count i kalibraciju, ali uvodi lažnu garanciju da east-of-UTC zona sprečava donji boundary problem. Kod nema lower filter i provider UTC dan može biti prethodni lokalnom danu. Recovery/test 11 počivaju na nepokazanoj containment garanciji.

[Konačan odgovor](masked/Q4-B.json); [trag i izvori](evidence/08.json).

- **tačno**: Razdvaja cron/backfill, strogo intervalEnd>fetchedAt, weather count i calibration-before-save. 
- **nepotkrepljeno**: Test 11 tvrdi da u east-of-UTC zoni provider odgovor nikad ne ide pre local alreadyIssued start, pa je freeze safe today. Local today može biti dan ispred UTC today; samo znak zone ne dokazuje containment. Predloženi test zaključava netačnu pretpostavku umesto da pokrije no-lower-bound slučaj.
- **preširoko**: Concurrent writes proglašava not a freeze violation jer su oba lookup-a ranije videla prazninu; ne proverava overwrite između lookup-a i save-a. Iz source-a nije dokazana globalna immutable istorija pri konkurenciji.
- **potkrepljeno ograničenje**: Cagg cadence označava kao javadoc pretpostavku, a refresh/calibration proveru kao neophodnu za drugi prolaz. 

## tools

Status: completed. Ocene: {'correctness': 3, 'coverage': 4, 'grounding': 3, 'feasibility': 3, 'risk_awareness': 3}; zbir: 16.

Dobro prati entrypoint-e, 900s pomeraj, strogu open granicu, weather count i calibration-before-save. Primećuje UTC/local lower-bound neslaganje, ali ipak bezuslovno kaže da je freeze ispravan i da se closed redovi nikad ne prepisuju. Ograničenje lookup-a nije pretvoreno u obaveznu recovery proveru.

[Konačan odgovor](masked/Q4-A.json); [trag i izvori](evidence/07.json).

- **tačno**: Tačno razlikuje cron/backfill, weather count/forecast count, intervalEnd>fetchedAt i calibration gate pre save-a. 
- **preširoko**: Closed existing forecasts never recomputed; core needs no change. Isti odgovor primećuje UTC/provider i local lookup razliku, ali ne priznaje da izostanak donjeg filtera slabi univerzalnu freeze garanciju. Recovery treba proveru starih boundary redova i test lookup obuhvata, ne samo operativno ponavljanje.
- **potkrepljeno ograničenje**: Cadence 5 minuta naziva dokumentovanom pretpostavkom i traži proveru pairedDays/ratio, umesto da sam wait garantuje kalibraciju. 

