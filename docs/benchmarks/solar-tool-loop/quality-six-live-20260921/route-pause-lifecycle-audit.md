# route-pause-lifecycle-audit

Grupa: `fresh`.

Audit the pause lifecycle of a SmartLogger scheduled/direct route pair. Starting with both routes running, explain STOP and START when addressed by the base ID or its _CRON companion, the status returned by the API, and whether a direct/manual trigger remains possible. Compare SUSPEND/RESUME, application startup from a paused scheduler row, and changing the cron while paused. Identify partial-failure risks between runtime route operations and persisted scheduler state. Give a focused plan to make operator behavior reliable and tests for the important transitions; distinguish current intended behavior from any proposed change. Cite production code. Do not modify files.

## control — Q6-A

Status: `completed`. Ocene: 2, 3, 2, 2, 2 / **11/20**.

STOP/START, addressed status, manual trigger, suspension i delimični runtime rizici su uglavnom tačni. Nepročitani startup/builder predstavljeni su kao reliability gap i candidate fix, iako već poštuju paused. Dodatno bezuslovno tvrdi da DB row ostaje posle create/add failure-a bez proverene transaction granice.

[Neutralni odgovor](masked/Q6-A.json).

| Zahtev / fact ID | Tvrdnja odgovora | Provera | Ozbiljnost i posledica | Izvori |
| --- | --- | --- | --- | --- |
| route-stop-start, route-status | STOP samo cron+paused=true; START oba+paused=false; odgovor je status prvobitno adresirane rute. | tačno | none: Tačno objašnjava zašto STOP base može vratiti Started dok je raspored pauziran. | `src/main/java/com/synsoft/service/RouteControlService.java:48–65`; `src/main/java/com/synsoft/service/RouteControlService.java:191–210`; `src/main/java/com/synsoft/service/RouteControlService.java:48–80`; `src/main/java/com/synsoft/service/RouteControlService.java:260–265`; `src/main/java/com/synsoft/web/rest/RouteControlResource.java:115–123` |
| route-manual | Direct ostaje aktivan posle STOP i manual trigger je moguć; send ne dokazuje uspeh celog read/save-a. | tačno | none: Ne meša pauzu scheduler-a sa zabranom ručnog rada. | `src/main/java/com/synsoft/service/RouteControlService.java:55–58`; `src/main/java/com/synsoft/service/RouteControlService.java:104–112`; `src/main/java/com/synsoft/camel/route/tmplbuilder/SmartLoggerDynamicRouteBuilder.java:49–65` |
| route-suspend | SUSPEND/RESUME rade na adresiranoj ruti uz supportsSuspension, bez persisted paused promene. | tačno | none: Camel ponašanje suspended direct endpoint-a ostavlja kao neprovereno, što je primereno. | `src/main/java/com/synsoft/service/RouteControlService.java:66–75`; `src/main/java/com/synsoft/service/RouteControlService.java:254–257` |
| route-startup | Startup nije u kontekstu; ipak proglašava major reliability gap da paused možda nije poštovan i predlaže da se implementira. | nepotkrepljeno | medium: CronRouteBuilder već daje cron autoStart=!paused, a direct=true. Najpre proveriti postojeći bootstrap; predložena izmena ponavlja već postojeću semantiku. Izvori su evaluator-only za ovaj odgovor. | `src/main/java/com/synsoft/camel/route/tmplbuilder/CronRouteBuilder.java:50–64`; `src/main/java/com/synsoft/camel/route/tmplbuilder/CronRouteBuilder.java:72–95`; `src/main/java/com/synsoft/camel/route/tmplbuilder/SmartLoggerDynamicRouteBuilder.java:36–56` |
| route-reschedule | Cron change ne čuva paused eksplicitno i to se navodi među potvrđenim rizicima. | nepotkrepljeno | medium: updateCron ne menja paused, a DynamcRouteBuilder čita taj flag pri autoStartup-u. Nedostajući builder nije dokaz da pauza nije sačuvana. | `src/main/java/com/synsoft/service/RouteControlService.java:83–101`; `src/main/java/com/synsoft/service/SchedulerService.java:88–95`; `src/main/java/com/synsoft/camel/route/tmplbuilder/DynamcRouteBuilder.java:26–42` |
| route-failures | Camel start/stop/remove side effects nisu automatski vraćeni DB transakcijom; delimični runtime rizici postoje. | tačno | none: Pair status i failure injection imaju opravdanje bez tvrdnje o atomskom rollback-u ruta. | `src/main/java/com/synsoft/service/RouteControlService.java:26–27`; `src/main/java/com/synsoft/service/RouteControlService.java:54–64`; `src/main/java/com/synsoft/service/RouteControlService.java:90–101`; `src/main/java/com/synsoft/web/rest/RouteControlResource.java:63–66` |
| route-missing | Missing companion helper preskače, a updatePaused missing scheduler može biti no-op. | tačno | none: Dobro razlikuje početni requireRoute od tolerantnih helper-a. | `src/main/java/com/synsoft/service/RouteControlService.java:199–210`; `src/main/java/com/synsoft/service/RouteControlService.java:240–245`; `src/main/java/com/synsoft/service/SchedulerService.java:167–176` |
| route-failures | createRoute sa uspešnim save-om pa neuspešnim add-om navodno ostavlja scheduler row; reschedule add failure navodno zadržava novi DB cron. | nepotkrepljeno | medium: Oba servisa su @Transactional, a add/schedule failure se propagira kao IllegalStateException. Kod ne dokazuje zaseban commit između koraka. Potrebno je proveriti rollback granicu; ne izjednačavati nepovratne Camel efekte sa definitivno sačuvanom DB izmenom. | `src/main/java/com/synsoft/service/RouteControlService.java:26–27`; `src/main/java/com/synsoft/service/RouteControlService.java:54–64`; `src/main/java/com/synsoft/service/RouteControlService.java:90–101`; `src/main/java/com/synsoft/web/rest/RouteControlResource.java:63–66`; `src/main/java/com/synsoft/service/RouteControlService.java:130–188`; `src/main/java/com/synsoft/service/SchedulerService.java:26–28` |

Dokaz koji je model dobio naspram naknadnog evaluator čitanja označen je po rasponima u [ai-scores.json](ai-scores.json); potpuni tool/source tragovi su u `evidence/`.

## tools — Q6-B

Status: `same_tool_call_limit`. Ocene: —.

Nema konačnog odgovora. Route tools pokušaj je stao na devetom read_file (CronRouteBuilder.java), posle šest modelskih koraka i 16 tool pokušaja.

[Neutralni odgovor](masked/Q6-B.json).

