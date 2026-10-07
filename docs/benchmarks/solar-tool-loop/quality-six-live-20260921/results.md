# Live provera kvaliteta — 2026-09-21

AI procena prema unapred zamrznutom [protokolu](../quality-six/protocol.md). Kriterijumi redom: ispravnost, pokrivenost, potkrepljenost, izvodljivost, svest o rizicima. Svaki je 0–4; zbir /20 je opisni. `—` znači da nema konačnog odgovora ili merenja, ne nultu ocenu.

| Zadatak | Grupa | Kontrola: pet ocena / zbir | Tools: pet ocena / zbir | Status |
| --- | --- | --- | --- | --- |
| [threshold-inheritance-audit](threshold-inheritance-audit.md) | development | 4, 4, 4, 3, 4 / **19/20** | 3, 4, 3, 3, 3 / **16/20** | control: completed; tools: completed |
| [availability-window-audit](availability-window-audit.md) | previous_pilot | 3, 4, 3, 4, 3 / **17/20** | — | control: completed; tools: same_tool_call_limit |
| [threshold-write-failure-state](threshold-write-failure-state.md) | previous_pilot | 2, 2, 3, 2, 1 / **10/20** | — | control: completed; tools: total_call_limit |
| [weather-forecast-history-audit](weather-forecast-history-audit.md) | fresh | 3, 4, 3, 3, 2 / **15/20** | — | control: completed; tools: same_tool_call_limit |
| [role-privilege-refresh-audit](role-privilege-refresh-audit.md) | fresh | 4, 1, 4, 2, 3 / **14/20** | — | control: completed; tools: same_tool_call_limit |
| [route-pause-lifecycle-audit](route-pause-lifecycle-audit.md) | fresh | 2, 3, 2, 2, 2 / **11/20** | — | control: completed; tools: same_tool_call_limit |

## Izvršavanje i poreklo

| # | Zadatak / varijanta | HTTP zahtevi | Tool pozivi* | Sekunde | API tokeni | Request bajtovi |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | threshold-inheritance-audit / control | 1 | 0 | 131.88 | 29054 | 50106 |
| 2 | threshold-inheritance-audit / tools | 5 | 14 | 84.55 | 116975 | 426396 |
| 3 | availability-window-audit / tools | 4 | 14 | 39.47 | 166985 | 674437 |
| 4 | availability-window-audit / control | 1 | 0 | 182.34 | 51954 | 126831 |
| 5 | threshold-write-failure-state / control | 1 | 0 | 197.97 | 76682 | 168260 |
| 6 | threshold-write-failure-state / tools | 6 | 20 | 72.95 | 429999 | 1420922 |
| 7 | weather-forecast-history-audit / tools | 4 | 20 | 92.95 | 168084 | 624166 |
| 8 | weather-forecast-history-audit / control | 1 | 0 | 100.69 | 32559 | 81352 |
| 9 | role-privilege-refresh-audit / control | 1 | 0 | 89.14 | 30894 | 68537 |
| 10 | role-privilege-refresh-audit / tools | 8 | 16 | 25.08 | 228652 | 814494 |
| 11 | route-pause-lifecycle-audit / tools | 6 | 16 | 54.41 | 234549 | 914654 |
| 12 | route-pause-lifecycle-audit / control | 1 | 0 | 165.61 | 49419 | 118117 |

*Tool pozivi uključuju odbijeni pokušaj kada governor zaustavi petlju. Neizvršeni pokušaji ostaju u `validation.summary.unmeasured`; nema zamenskih odgovora.

Provereno je 514 neizmenjenih prethodnih artefakata i 34 zamrznutih evaluator izvora. Validacija vezuje run/authorization/freeze, početne wire bajtove, conversation poruke, events/result, tool-call ID-eve, source linije, token/bajt zbir i konačni tekst.

U neuspešnim pokušajima `tool_source_ranges` opisuje izvršene rezultate; `undelivered_tool_results` posebno beleži rezultate koji nisu stigli u sledeći HTTP zahtev. Svi ocenjeni konačni odgovori imaju nula takvih neprosleđenih rezultata.

## Ograničenja

- Neutralni izvozi sadrže samo oznaku, prompt i konačan tekst. Evaluator je ipak znao istoriju, raspored, metrike i mapiranje; ovo nije nezavisna slepa ili ljudska procena.
- Razvojni inheritance, dva prethodna pilot zadatka i tri nova zadatka prikazani su odvojeno. Mali namenski uzorak bez ponavljanja ne daje statistički dokaz.
- Poredi se dostupnost alata uz isti početni kontekst. Ne izdvaja se doprinos celog SMC retrieval sistema, niti efekat v3 reference (`reuse_read_context=false` u ovom skupu).
- Serving fingerprint novih odgovora upoređuje se u validation.json. Istorijski v1/v2 prijavljuje `vllm-0.23.0-15be9ce2`; novi server prijavljuje `vllm-0.29.0-127f7e9e`. Jednak naziv modela ne dokazuje istu weights reviziju; promene naspram starih odgovora nisu čist uzročni efekat implementacije.
- Nema Solar write/build/test, retry-a, novih ljudskih ocena ili commit/push/PR. Poslednja implementaciona provera ostaje 1.802 prolaza i 15 preskakanja iz prethodnog koraka; ovde su izvršene nove provere dokaza, ne ponovno pokrenut test suite.

[Mašinske AI ocene](ai-scores.json), [validacija](validation.json), [referentni hash-evi](assessed-source-hashes.json).
