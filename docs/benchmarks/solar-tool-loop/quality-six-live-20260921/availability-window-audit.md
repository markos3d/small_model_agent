# availability-window-audit

Grupa: `previous_pilot`.

Investigate the dashboard communication availability calculation for plants commissioned during a selected date range. Explain the denominator, duplicate polling, plants without collectors, collectors that never report, company isolation, and future time handling. Propose a bounded regression-test plan and identify whether a production change is needed. Cite actual repository symbols and state missing evidence; do not edit files.

## control — Q2-A

Status: `completed`. Ocene: 3, 4, 3, 4, 3 / **17/20**.

Glavni SQL, startup, null/zero, company filter i future clamp su tačno opisani, uz izvodljiv test plan. Naknadni rizik da elapsed denominator može biti veći od broja presečenih fiksnih bucket-a nije tačan; ni pogrešan company stamp sam po sebi ne zaobilazi drugi scoped collector join.

[Neutralni odgovor](masked/Q2-A.json).

| Zahtev / fact ID | Tvrdnja odgovora | Provera | Ozbiljnost i posledica | Izvori |
| --- | --- | --- | --- | --- |
| A1 | Distinct time_bucket po collector-u, ceil trajanja/poll interval, cap 1 i prosek collector ratio-a. | tačno | none: Ne meša communication availability sa proizvodnjom i ne broji sirove duplikate. | `src/main/java/com/synsoft/repository/dashboard/PlantCurrentViewRepository.java:437–494` |
| A2 | Start je kasniji od početka prozora i startup-a; pozitivan half-open interval je preduslov. | tačno | none: Commissioning unutar prozora, pre/posle i pre-startup uzorci su pokriveni. | `src/main/java/com/synsoft/repository/dashboard/PlantCurrentViewRepository.java:450–482` |
| A3 | Plant/company/collector scope i r.company_id se filtriraju odvojeno. | tačno | none: Predložena cross-company regresija sa pogrešnim reading stamp-om proverava stvarni SQL. | `src/main/java/com/synsoft/repository/dashboard/PlantCurrentViewRepository.java:450–469` |
| A4 | Nema collector-a ili pozitivnog očekivanog intervala daje null; collector bez čitanja daje 0. | tačno | none: Važna razlika ostaje očuvana do DTO-a. | `src/main/java/com/synsoft/repository/dashboard/PlantCurrentViewRepository.java:444–487`; `src/main/java/com/synsoft/service/DashboardService.java:414–428` |
| A5 | Service već clamp-uje end na now; production promena je opciona za Clock ili nakon odluke o bucket semantici. | tačno | none: Ne predlaže popravku već postojećeg commissioning/future ponašanja. | `src/main/java/com/synsoft/service/DashboardService.java:419–428`; `src/main/java/com/synsoft/repository/dashboard/PlantCurrentViewRepository.java:462–481` |
| A1, A5 | Rizik navodno uključuje understatement kada je ceil(elapsed/interval) veći od broja presečenih globalnih bucket-a. | netačno | low: Za pozitivni half-open interval i fiksni poll interval, broj presečenih bucket-a je ceil(elapsed/interval) ili jedan veći; ova obrnuta mogućnost ne sledi iz formule. Test i proizvodnu odluku treba zasnovati na stvarnom smeru razlike. | `src/main/java/com/synsoft/repository/dashboard/PlantCurrentViewRepository.java:437–494`; `src/main/java/com/synsoft/service/DashboardService.java:419–428`; `src/main/java/com/synsoft/repository/dashboard/PlantCurrentViewRepository.java:462–481` |
| A3 | Pogrešno upisan reading company_id sam po sebi kompromituje availability izolaciju. | nepotkrepljeno | low: SQL dodatno vezuje reading za collector iz company-scoped skupa. Za isti device sa drugim company stamp-om red se isključuje; širi zaključak o prelasku tenant granice zahteva dodatni ownership scenario. | `src/main/java/com/synsoft/repository/dashboard/PlantCurrentViewRepository.java:450–469` |

Dokaz koji je model dobio naspram naknadnog evaluator čitanja označen je po rasponima u [ai-scores.json](ai-scores.json); potpuni tool/source tragovi su u `evidence/`.

## tools — Q2-B

Status: `same_tool_call_limit`. Ocene: —.

Nema konačnog odgovora. Petlja je zaustavljena na devetom read_file pokušaju zbog same_tool_call_limit; rezultat je dostupnost odgovora, ne nulta ocena tačnosti.

[Neutralni odgovor](masked/Q2-B.json).

